"""Test database and independent 'oracle' queries.

Every expected answer is written as my own SQL query and run on a plain
connection, so the chatbot is always compared with a separate source of truth.
"""
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import generate_fixture  # noqa: E402
import load_data  # noqa: E402


@pytest.fixture(scope="session")
def db(tmp_path_factory):
    d = tmp_path_factory.mktemp("ipl")
    generate_fixture.main(d)
    path = d / "ipl.db"
    load_data.main(path, d)
    return path


def oracle(db, sql):
    con = sqlite3.connect(db)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


def row_counts(db):
    return {t: oracle(db, f"SELECT COUNT(*) FROM {t}")[0][0] for t in ("matches", "deliveries")}


@pytest.fixture(scope="session")
def real_db(tmp_path_factory):
    """The real Kaggle IPL 2008-2024 data shipped with the project (matches.csv, deliveries.csv.gz)."""
    path = tmp_path_factory.mktemp("real") / "ipl.db"
    load_data.main(path, ROOT)
    return path
