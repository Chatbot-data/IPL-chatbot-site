"""The built-in question engine on the real IPL 2008-2024 data.

Every expected value comes from a hand-written oracle query, so these tests
check the engine's understanding of the question, not memorised numbers.
"""
import pytest

from chatbot import answer
from conftest import oracle

KOHLI_RUNS = "SELECT SUM(batsman_runs) FROM deliveries WHERE batter = 'V Kohli'"


def col(r, name):
    return r.rows[0][r.columns.index(name)]


@pytest.mark.parametrize("question", [
    "how many runs has virat kohli scored", "Kohli runs", "virat kohlii runs", "V Kohli total runs"])
def test_player_names_nicknames_and_typos(real_db, question):
    r = answer(question, db_path=real_db)
    assert r.status == "answered" and col(r, "runs") == oracle(real_db, KOHLI_RUNS)[0][0]


def test_most_runs_ranking(real_db):
    r = answer("Who has scored the most runs in IPL history?", db_path=real_db)
    top = oracle(real_db, "SELECT batter FROM deliveries GROUP BY batter ORDER BY SUM(batsman_runs) DESC LIMIT 1")
    assert r.rows[0][0] == top[0][0]


def test_season_filter_and_purple_cap(real_db):
    r = answer("who won the purple cap in 2022", db_path=real_db)
    top = oracle(real_db, "SELECT d.bowler, SUM(d.is_wicket = 1 AND d.dismissal_kind NOT IN ('run out', 'retired hurt', "
                          "'retired out', 'obstructing the field')) w FROM deliveries d JOIN matches m ON m.id = d.match_id "
                          "WHERE m.season = 2022 GROUP BY d.bowler ORDER BY w DESC LIMIT 1")
    assert r.rows[0][:2] == list(top[0])


def test_champion_uses_match_date_for_season(real_db):
    # the Kaggle file labels IPL 2020 as '2020/21'; the loader takes the season from the match date
    r = answer("Who won the IPL in 2020?", db_path=real_db)
    assert col(r, "champion") == "Mumbai Indians"


def test_franchise_renames_are_combined(real_db):
    r = answer("How many matches has Delhi played?", db_path=real_db)
    expected = oracle(real_db, "SELECT COUNT(*) FROM matches WHERE team1 IN ('Delhi Daredevils', 'Delhi Capitals') "
                               "OR team2 IN ('Delhi Daredevils', 'Delhi Capitals')")[0][0]
    assert col(r, "played") == expected


def test_titles_count(real_db):
    r = answer("how many titles does CSK have", db_path=real_db)
    expected = oracle(real_db, "SELECT COUNT(*) FROM matches WHERE match_type = 'Final' "
                               "AND winner = 'Chennai Super Kings'")[0][0]
    assert col(r, "titles") == expected


def test_head_to_head(real_db):
    r = answer("CSK vs MI head to head", db_path=real_db)
    played = oracle(real_db, "SELECT COUNT(*) FROM matches WHERE (team1 = 'Chennai Super Kings' AND team2 = "
                             "'Mumbai Indians') OR (team2 = 'Chennai Super Kings' AND team1 = 'Mumbai Indians')")[0][0]
    assert col(r, "played") == played


def test_batter_against_bowler(real_db):
    r = answer("Kohli vs Bumrah", db_path=real_db)
    runs = oracle(real_db, "SELECT SUM(batsman_runs) FROM deliveries WHERE batter = 'V Kohli' AND bowler = 'JJ Bumrah'")
    assert col(r, "runs") == runs[0][0]


def test_venue_alias(real_db):
    r = answer("how many matches were played at chepauk", db_path=real_db)
    expected = oracle(real_db, "SELECT COUNT(*) FROM matches WHERE venue = 'MA Chidambaram Stadium'")[0][0]
    assert r.rows[0][0] == expected


def test_top_n(real_db):
    r = answer("top 3 wicket takers", db_path=real_db)
    assert r.status == "answered" and len(r.rows) == 3


def test_ambiguous_surname_asks_which_player(real_db):
    r = answer("Sharma runs", db_path=real_db)
    assert r.status == "clarify" and "RG Sharma" in r.message


def test_not_an_ipl_question(real_db):
    r = answer("what is the weather in London", db_path=real_db)
    assert r.status == "unsupported" and "IPL" in r.message
