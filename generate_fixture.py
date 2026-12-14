"""Create a small synthetic IPL dataset for testing.

The files have exactly the same columns as the Kaggle "IPL Complete Dataset
(2008-2024)", but the teams, players and results are fictional, so every test
has a known expected answer. 14 matches (7 in 2023, 7 in 2024) and 72
deliveries per match (2 innings x 6 overs x 6 balls) = 1,008 deliveries.

Run:  python generate_fixture.py      (writes fixture/)
Then: python load_data.py --fixture
"""
import csv
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "fixture"

MATCH_COLS = ["id", "season", "city", "date", "match_type", "player_of_match", "venue",
              "team1", "team2", "toss_winner", "toss_decision", "winner", "result",
              "result_margin", "target_runs", "target_overs", "super_over", "method",
              "umpire1", "umpire2"]
DELIVERY_COLS = ["match_id", "inning", "batting_team", "bowling_team", "over", "ball",
                 "batter", "bowler", "non_striker", "batsman_runs", "extra_runs",
                 "total_runs", "extras_type", "is_wicket", "player_dismissed",
                 "dismissal_kind", "fielder"]

TEAMS = ["Team Alpha", "Team Bravo", "Team Charlie", "Team Delta"]
VENUES = [("Alpha Oval", "Alphaville"), ("Bravo Park", "Bravotown"),
          ("Charlie Ground", "Charlieton"), ("Delta Stadium", "Deltapur")]

# (season, team1, team2, winner, venue index). Winners are fixed so tests know the answer.
FIXTURES = [
    (2023, "Team Alpha", "Team Bravo", "Team Alpha", 0),
    (2023, "Team Charlie", "Team Delta", "Team Delta", 2),
    (2023, "Team Alpha", "Team Charlie", "Team Alpha", 0),
    (2023, "Team Bravo", "Team Delta", "Team Bravo", 1),
    (2023, "Team Alpha", "Team Delta", "Team Delta", 3),
    (2023, "Team Bravo", "Team Charlie", "Team Charlie", 2),
    (2023, "Team Alpha", "Team Delta", "Team Alpha", 3),     # 2023 final
    (2024, "Team Bravo", "Team Alpha", "Team Bravo", 1),
    (2024, "Team Delta", "Team Charlie", "Team Delta", 3),
    (2024, "Team Bravo", "Team Charlie", "Team Bravo", 1),
    (2024, "Team Alpha", "Team Delta", "Team Delta", 1),
    (2024, "Team Charlie", "Team Alpha", "Team Charlie", 2),
    (2024, "Team Bravo", "Team Delta", "", 1),              # no result (edge case)
    (2024, "Team Bravo", "Team Charlie", "Team Bravo", 1),   # 2024 final
]


def players(team, role):
    return [f"{team.split()[1]} {role} {i}" for i in range(1, 7)]


def innings(rng, match_id, inning, bat, bowl):
    rows, batters, bowlers = [], players(bat, "Batter"), players(bowl, "Bowler")
    striker, other, next_in = 0, 1, 2
    for over in range(6):
        bowler = bowlers[over % 6]
        for ball in range(1, 7):
            runs = rng.choice([0, 0, 1, 1, 1, 2, 4, 6])
            extra = 1 if rng.random() < 0.05 else 0
            wicket = 1 if rng.random() < 0.06 and next_in < 6 else 0
            out = batters[striker] if wicket else ""
            rows.append([match_id, inning, bat, bowl, over, ball, batters[striker], bowler,
                         batters[other], 0 if wicket else runs, extra,
                         (0 if wicket else runs) + extra, "wides" if extra else "",
                         wicket, out, "caught" if wicket else "", "" ])
            if wicket:
                striker, next_in = next_in, next_in + 1
            elif runs % 2 == 1:
                striker, other = other, striker
        striker, other = other, striker
    return rows


def main(out_dir=OUT):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(7)
    matches, deliveries = [], []
    for n, (season, t1, t2, winner, v) in enumerate(FIXTURES, 1):
        match_id = 1000 + n
        venue, city = VENUES[v]
        final = n in (7, 14)
        day = (n - 1) % 7 * 5 + 1
        date = f"{season}-04-{day:02d}" if not final else f"{season}-05-28"
        no_result = winner == ""
        result, margin = ("no result", "") if no_result else rng.choice(
            [("runs", str(rng.randint(5, 40))), ("wickets", str(rng.randint(2, 8)))])
        pom = "" if no_result else f"{winner.split()[1]} Batter {rng.randint(1, 3)}"
        matches.append([match_id, season, city, date, "Final" if final else "League", pom,
                        venue, t1, t2, t1, rng.choice(["bat", "field"]), winner, result,
                        margin, "", "", "N", "", "Umpire One", "Umpire Two"])
        deliveries += innings(rng, match_id, 1, t1, t2)
        deliveries += innings(rng, match_id, 2, t2, t1)
    for name, cols, rows in (("matches.csv", MATCH_COLS, matches),
                             ("deliveries.csv", DELIVERY_COLS, deliveries)):
        with open(out_dir / name, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(rows)
    print(f"Wrote {len(matches)} matches and {len(deliveries)} deliveries to {out_dir.name}/")


if __name__ == "__main__":
    main()
