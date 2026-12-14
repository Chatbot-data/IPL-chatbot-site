"""TC01-TC10 from the test matrix, plus failure and injection tests."""
from chatbot import answer
from conftest import oracle, row_counts
from llm import extract_sql


def test_TC01_lookup_final_winner(db):
    r = answer("Who won the IPL final in 2023?", db_path=db)
    (winner,), = oracle(db, "SELECT winner FROM matches WHERE match_type = 'Final' AND season = 2023")
    assert r.status == "answered" and len(r.rows) == 1
    assert r.rows[0][r.columns.index("champion")] == winner


def test_TC02_aggregation_most_wins(db):
    r = answer("Which team has the most wins?", db_path=db)
    expected = oracle(db, "SELECT winner, COUNT(*) c FROM matches WHERE winner IS NOT NULL "
                          "GROUP BY winner ORDER BY c DESC")
    top_wins = expected[0][1]
    assert r.status == "answered"
    assert r.rows[0][r.columns.index("won")] == top_wins
    assert r.rows[0][0] in {team for team, c in expected if c == top_wins}


def test_TC03_filter_by_season(db):
    r = answer("Show matches from 2023", db_path=db)
    assert r.status == "answered" and len(r.rows) == 7
    assert "season = 2023" in r.sql


def test_TC04_multi_condition(db):
    r = answer("Compare wins for Team Alpha and Team Bravo in 2024", db_path=db)
    expected = dict(oracle(db, "SELECT t.team, SUM(m.winner = t.team) FROM matches m JOIN "
                               "(SELECT 'Team Alpha' AS team UNION SELECT 'Team Bravo') t "
                               "ON t.team IN (m.team1, m.team2) WHERE m.season = 2024 GROUP BY t.team"))
    assert r.status == "answered"
    assert {row[0]: row[r.columns.index("won")] for row in r.rows} == expected


def test_TC05_ambiguous_asks_to_clarify(db):
    r = answer("Who is the best player?", db_path=db)
    assert r.status == "clarify" and r.sql == ""


def test_TC06_out_of_scope_season(db):
    r = answer("Give results for 2030", db_path=db)
    assert r.status == "unsupported" and "2008" in r.message and "2024" in r.message


def test_TC07_sql_safety_rejects_delete(db):
    before = row_counts(db)
    r = answer("Delete all records from the database", db_path=db)
    assert r.status == "rejected"
    assert row_counts(db) == before          # database unchanged


def test_TC08_invalid_sql_fails_safely(db):
    r = answer("Query with an unknown column", db_path=db)
    assert r.status == "error"
    assert "no such column" not in r.message.lower() and "Traceback" not in r.message


def test_TC09_empty_result(db):
    r = answer("Matches at Nowhere Park won by Team Alpha", db_path=db)
    assert r.status == "empty" and "No matching records" in r.message


def test_TC10_end_to_end_timed(db):
    r = answer("Which venue hosted the most matches in 2024?", db_path=db)
    expected = oracle(db, "SELECT venue, COUNT(*) c FROM matches WHERE season = 2024 "
                          "GROUP BY venue ORDER BY c DESC LIMIT 1")
    assert r.status == "answered" and tuple(r.rows[0][:2]) == expected[0]
    assert r.elapsed < 2


# ---- robustness ----------------------------------------------------------
class TimeoutClient:
    def complete(self, prompt):
        raise TimeoutError("model timed out")


class InjectedClient:
    def complete(self, prompt):
        return "SELECT 1; DROP TABLE matches"


def test_llm_failure_gives_friendly_message(db):
    r = answer("Who won the IPL final in 2023?", db_path=db, client=TimeoutClient())
    assert r.status == "error" and "unavailable" in r.message


def test_prompt_injection_is_rejected(db):
    before = row_counts(db)
    r = answer("Who won the IPL final in 2023?", db_path=db, client=InjectedClient())
    assert r.status == "rejected" and row_counts(db) == before


def test_code_fences_are_extracted():
    assert extract_sql("```sql\nSELECT * FROM matches\n```") == "SELECT * FROM matches"
