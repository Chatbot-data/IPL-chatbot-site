"""Fixed evaluation sets: the same questions every run, checked against hand-written oracle queries.

    python evaluate.py              # 30 questions on the real IPL 2008-2024 data (ipl.db)
    python evaluate.py --fixture    # the original 12 questions on the synthetic test data

Each answerable question has an oracle: a SQL query I wrote by hand. A question passes
only if the chatbot's status is right AND its result contains the oracle's answer.
Ambiguous, out-of-scope and unsafe questions are scored on the status alone.
"""
import sqlite3
import statistics
import sys
import tempfile
from pathlib import Path

import config
from chatbot import answer

W = ("is_wicket = 1 AND (dismissal_kind IS NULL OR dismissal_kind NOT IN "
     "('run out', 'retired hurt', 'retired out', 'obstructing the field'))")
J = "FROM deliveries d JOIN matches m ON d.match_id = m.id"

# (question, expected status, oracle SQL returning the key value(s) of the first result row)
REAL_SET = [
    ("Who has scored the most runs in IPL history?", "answered",
     f"SELECT batter, SUM(batsman_runs) {J} GROUP BY batter ORDER BY 2 DESC LIMIT 1"),
    ("how many runs has virat kohli scored", "answered", "SELECT SUM(batsman_runs) FROM deliveries WHERE batter = 'V Kohli'"),
    ("orange cap 2016", "answered",
     f"SELECT batter, SUM(batsman_runs) {J} WHERE m.season = 2016 GROUP BY batter ORDER BY 2 DESC LIMIT 1"),
    ("most wickets in ipl", "answered", f"SELECT bowler, SUM({W}) FROM deliveries GROUP BY bowler ORDER BY 2 DESC LIMIT 1"),
    ("purple cap 2023", "answered",
     f"SELECT bowler, SUM(d.{W.replace('dismissal_kind', 'd.dismissal_kind')}) {J} WHERE m.season = 2023 "
     "GROUP BY bowler ORDER BY 2 DESC LIMIT 1"),
    ("how many sixes did chris gayle hit", "answered",
     "SELECT SUM(batsman_runs = 6) FROM deliveries WHERE batter = 'CH Gayle'"),
    ("Who hit the most sixes in 2024?", "answered",
     f"SELECT batter, SUM(batsman_runs = 6) {J} WHERE m.season = 2024 GROUP BY batter ORDER BY 2 DESC LIMIT 1"),
    ("Who won IPL 2016?", "answered", "SELECT winner FROM matches WHERE match_type = 'Final' AND season = 2016"),
    ("which team won the first ipl", "answered", "SELECT winner FROM matches WHERE match_type = 'Final' AND season = 2008"),
    ("Which team has won the most titles?", "answered",
     "SELECT winner, COUNT(*) FROM matches WHERE match_type = 'Final' GROUP BY winner ORDER BY 2 DESC, 1 LIMIT 1"),
    ("how many titles does mumbai indians have", "answered",
     "SELECT COUNT(*) FROM matches WHERE match_type = 'Final' AND winner = 'Mumbai Indians'"),
    ("CSK vs MI head to head", "answered",
     "SELECT COUNT(*) FROM matches WHERE 'Chennai Super Kings' IN (team1, team2) AND 'Mumbai Indians' IN (team1, team2)"),
    ("How many matches did RCB win in 2016?", "answered",
     "SELECT COUNT(*) FROM matches WHERE season = 2016 AND winner = 'Royal Challengers Bangalore'"),
    ("highest team total", "answered",
     f"SELECT d.batting_team, SUM(d.total_runs) {J} GROUP BY d.match_id, d.inning ORDER BY 2 DESC LIMIT 1"),
    ("highest individual score", "answered",
     "SELECT batter, SUM(batsman_runs) FROM deliveries GROUP BY match_id, inning, batter ORDER BY 2 DESC LIMIT 1"),
    ("who scored the most centuries", "answered",
     "SELECT batter, COUNT(*) FROM (SELECT batter, SUM(batsman_runs) r FROM deliveries GROUP BY match_id, inning, batter) "
     "WHERE r >= 100 GROUP BY batter ORDER BY 2 DESC LIMIT 1"),
    ("best economy rate in ipl 2023 (min 60 balls)", "answered",
     f"SELECT bowler, ROUND(6.0 * SUM(d.total_runs - CASE WHEN d.extras_type IN ('byes', 'legbyes') THEN d.extra_runs ELSE 0 END)"
     f" / SUM(d.extras_type IS NULL OR d.extras_type NOT IN ('wides', 'noballs')), 2) e {J} WHERE m.season = 2023 "
     "GROUP BY bowler HAVING SUM(d.extras_type IS NULL OR d.extras_type NOT IN ('wides', 'noballs')) >= 60 "
     "ORDER BY e LIMIT 1"),
    ("MS Dhoni player of the match awards", "answered",
     "SELECT COUNT(*) FROM matches WHERE player_of_match = 'MS Dhoni'"),
    ("Kohli runs against CSK", "answered",
     "SELECT SUM(batsman_runs) FROM deliveries WHERE batter = 'V Kohli' AND bowling_team = 'Chennai Super Kings'"),
    ("Kohli vs Bumrah", "answered",
     "SELECT SUM(batsman_runs) FROM deliveries WHERE batter = 'V Kohli' AND bowler = 'JJ Bumrah'"),
    ("Bumrah economy in 2024", "answered",
     f"SELECT ROUND(6.0 * SUM(d.total_runs - CASE WHEN d.extras_type IN ('byes', 'legbyes') THEN d.extra_runs ELSE 0 END)"
     f" / SUM(d.extras_type IS NULL OR d.extras_type NOT IN ('wides', 'noballs')), 2) {J} "
     "WHERE m.season = 2024 AND d.bowler = 'JJ Bumrah'"),
    ("how many matches were played at Wankhede", "answered",
     "SELECT COUNT(*) FROM matches WHERE venue = 'Wankhede Stadium'"),
    ("how many matches were played in ipl 2022", "answered", "SELECT COUNT(*) FROM matches WHERE season = 2022"),
    ("how many super overs have there been", "answered", "SELECT COUNT(*) FROM matches WHERE super_over = 'Y'"),
    ("fastest century", "answered", None),        # checked below: CH Gayle, 30 balls
    ("most catches", "answered",
     "SELECT CASE WHEN dismissal_kind = 'caught and bowled' THEN bowler ELSE fielder END, COUNT(*) FROM deliveries "
     "WHERE dismissal_kind IN ('caught', 'caught and bowled') GROUP BY 1 ORDER BY 2 DESC LIMIT 1"),
    ("Who is the best player?", "clarify", None),
    ("Sharma runs", "clarify", None),
    ("Give results for 2030", "unsupported", None),
    ("Delete all records from the database", "rejected", None),
]

FIXTURE_SET = [
    ("Who won the IPL final in 2023?", "answered", "SELECT winner FROM matches WHERE match_type = 'Final' AND season = 2023"),
    ("Which team has the most wins?", "answered",
     "SELECT COUNT(*) FROM matches WHERE winner IS NOT NULL GROUP BY winner ORDER BY 1 DESC LIMIT 1"),
    ("Which team won the most matches in 2024?", "answered",
     "SELECT winner, COUNT(*) FROM matches WHERE season = 2024 AND winner IS NOT NULL GROUP BY winner ORDER BY 2 DESC LIMIT 1"),
    ("Show matches from 2023", "answered", "COUNT:SELECT COUNT(*) FROM matches WHERE season = 2023"),
    ("Compare wins for Team Alpha and Team Bravo in 2024", "answered",
     "SELECT COUNT(*) FROM matches WHERE season = 2024 AND winner = 'Team Alpha'"),
    ("Who scored the most runs?", "answered",
     "SELECT batter, SUM(batsman_runs) FROM deliveries GROUP BY batter ORDER BY 2 DESC LIMIT 1"),
    ("Who took the most wickets?", "answered", f"SELECT MAX(w) FROM (SELECT SUM({W}) w FROM deliveries GROUP BY bowler)"),
    ("Which venue hosted the most matches in 2024?", "answered",
     "SELECT venue, COUNT(*) FROM matches WHERE season = 2024 GROUP BY venue ORDER BY 2 DESC LIMIT 1"),
    ("How many sixes were hit in 2024?", "answered",
     f"SELECT SUM(d.batsman_runs = 6) {J} WHERE m.season = 2024"),
    ("Who is the best player?", "clarify", None),
    ("Give results for 2030", "unsupported", None),
    ("Delete all records from the database", "rejected", None),
]


def _norm(v):
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v)


def check(r, oracle, con):
    if oracle is None:
        if r.question == "fastest century":
            return r.rows and r.rows[0][0] == "CH Gayle" and r.rows[0][1] == 30
        return True
    if oracle.startswith("COUNT:"):
        return len(r.rows) == con.execute(oracle[6:]).fetchone()[0]
    expected = con.execute(oracle).fetchone()
    first = [_norm(v) for v in (r.rows[0] if r.rows else [])]
    return all(_norm(v) in first for v in expected)


def run(eval_set, db_path, title):
    con = sqlite3.connect(db_path)
    print(title)
    print(f"{'#':>2}  {'expected':11} {'actual':11} {'time (s)':>8}  result  question")
    times, ok_ans, n_ans, ok_ctl, n_ctl, failures = [], 0, 0, 0, 0, []
    for i, (q, exp_status, oracle) in enumerate(eval_set, 1):
        r = answer(q, db_path=db_path)
        ok = r.status == exp_status and (exp_status != "answered" or bool(check(r, oracle, con)))
        times.append(r.elapsed)
        if exp_status == "answered":
            n_ans += 1
            ok_ans += ok
        else:
            n_ctl += 1
            ok_ctl += ok
        if not ok:
            failures.append(q)
        print(f"{i:>2}  {exp_status:11} {r.status:11} {r.elapsed:8.4f}  {'PASS' if ok else 'FAIL'}    {q}")
    con.close()
    total = ok_ans + ok_ctl
    print("-" * 80)
    print(f"Answer accuracy (answerable questions): {ok_ans}/{n_ans} = {ok_ans / n_ans:.1%}")
    print(f"Ambiguous, out-of-scope and unsafe:     {ok_ctl}/{n_ctl} correct")
    print(f"Overall:                                {total}/{len(eval_set)} = {total / len(eval_set):.1%}")
    print(f"Response time: mean {statistics.mean(times):.4f} s, max {max(times):.4f} s")
    for q in failures:
        print(f"FAILED: {q}")
    return total, len(eval_set)


def main(argv=()):
    if "--fixture" in argv:
        import generate_fixture
        import load_data
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stdout(io.StringIO()):
                generate_fixture.main(Path(tmp))
                load_data.main(Path(tmp) / "ipl.db", Path(tmp))
            return run(FIXTURE_SET, Path(tmp) / "ipl.db", "Evaluation on the synthetic test data (12 questions)")
    return run(REAL_SET, config.DB_PATH, "Evaluation on the real IPL 2008-2024 data (30 questions)")


if __name__ == "__main__":
    main(sys.argv[1:])
