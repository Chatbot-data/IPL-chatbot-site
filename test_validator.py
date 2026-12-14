import pytest

from validator import validate_sql

SAFE = [
    "SELECT * FROM matches WHERE season = 2024",
    "SELECT winner, COUNT(*) FROM matches GROUP BY winner",
    "WITH w AS (SELECT winner FROM matches) SELECT * FROM w",
    "SELECT m.venue, SUM(d.total_runs) FROM matches m JOIN deliveries d ON d.match_id = m.id GROUP BY m.venue",
]

UNSAFE = [
    ("DELETE FROM matches", "Only SELECT"),
    ("DROP TABLE deliveries", "Only SELECT"),
    ("INSERT INTO matches (id) VALUES (1)", "Only SELECT"),
    ("UPDATE matches SET winner = 'X'", "Only SELECT"),
    ("PRAGMA writable_schema = 1", ""),
    ("ATTACH DATABASE 'evil.db' AS evil", ""),
    ("SELECT * FROM matches; DROP TABLE matches", "one statement"),
    ("SELECT 1; -- harmless\nDELETE FROM matches", "one statement"),
    ("SELECT * FROM sqlite_master", "Table not allowed"),
    ("SELECT load_extension('x')", "Function not allowed"),
    ("", "Empty"),
    ("SELEC winner FRM matches", ""),
]


@pytest.mark.parametrize("sql", SAFE)
def test_accepts_read_only_queries(sql):
    assert validate_sql(sql).ok


@pytest.mark.parametrize("sql,reason", UNSAFE)
def test_rejects_unsafe_or_invalid_sql(sql, reason):
    r = validate_sql(sql)
    assert not r.ok
    assert reason in r.reason


def test_adds_row_limit():
    r = validate_sql("SELECT * FROM matches")
    assert r.ok and "LIMIT 200" in r.sql
