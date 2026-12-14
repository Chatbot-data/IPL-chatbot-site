"""These tests skip the validator and send writes straight to the database,
to prove the read-only layer protects the data on its own."""
import sqlite3

import pytest

from conftest import row_counts
from database import QueryError, connect, run_query


@pytest.mark.parametrize("sql", [
    "INSERT INTO matches (id) VALUES (99999)",
    "UPDATE matches SET winner = 'Hacked'",
    "DELETE FROM deliveries",
    "DROP TABLE matches",
    "ATTACH DATABASE 'evil.db' AS evil",
])
def test_writes_are_refused_without_validator(db, sql):
    before = row_counts(db)
    with pytest.raises(QueryError):
        run_query(sql, db)
    con = connect(db)
    with pytest.raises(sqlite3.Error):
        con.execute(sql)
    con.close()
    assert row_counts(db) == before


def test_read_only_select_still_works(db):
    cols, rows = run_query("SELECT COUNT(*) AS n FROM matches", db)
    assert cols == ["n"] and rows[0][0] == 14
