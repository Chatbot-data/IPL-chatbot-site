"""Clean matches.csv and deliveries.csv, print a data-quality report and build ipl.db.

Works with the Kaggle IPL Complete Dataset (2008-2024) or with the synthetic
test data from data/generate_fixture.py.
"""
import sqlite3

import pandas as pd

from config import DATA_DIR, DB_PATH


def fix_season(value):
    """'2007/08' -> 2008, '2020/21' -> 2021, '2024' -> 2024."""
    s = str(value).strip()
    if "/" in s:
        start, end = s.split("/")
        return int(start[:2] + end[-2:])
    return int(float(s))


def clean_venue(name):
    """'Wankhede Stadium, Mumbai' and 'Wankhede Stadium' are the same ground."""
    if pd.isna(name):
        return name
    base = str(name).split(",")[0].strip()
    return {"M.Chinnaswamy Stadium": "M Chinnaswamy Stadium",
            "Punjab Cricket Association Stadium": "Punjab Cricket Association IS Bindra Stadium"}.get(base, base)


def clean(matches, deliveries):
    for df, cols in ((matches, ["team1", "team2", "winner", "toss_winner", "toss_decision", "venue", "city",
                                "player_of_match", "match_type", "result", "method", "super_over",
                                "umpire1", "umpire2"]),
                     (deliveries, ["batting_team", "bowling_team", "batter", "bowler", "non_striker",
                                   "player_dismissed", "dismissal_kind", "fielder", "extras_type"])):
        for c in cols:
            if c in df:
                df[c] = df[c].astype("string").str.strip().replace({"": pd.NA, "NA": pd.NA})
    # The Kaggle file labels some seasons '2007/08' or '2020/21'; the match date gives the real IPL season.
    dates = pd.to_datetime(matches["date"], errors="coerce")
    matches["season"] = dates.dt.year.where(dates.notna(), matches["season"].map(fix_season)).astype(int)
    matches["venue"] = matches["venue"].map(clean_venue)
    matches["city"] = matches["city"].replace({"Bangalore": "Bengaluru"})
    for c in ("result_margin", "target_runs", "target_overs"):
        matches[c] = pd.to_numeric(matches[c], errors="coerce")
    for c in ("inning", "over", "ball", "batsman_runs", "extra_runs", "total_runs", "is_wicket"):
        deliveries[c] = pd.to_numeric(deliveries[c], errors="coerce").fillna(0).astype(int)
    return matches, deliveries


def quality_report(matches, deliveries):
    report = []
    for name, df in (("matches", matches), ("deliveries", deliveries)):
        report.append(f"[{name}] rows={len(df)} columns={df.shape[1]}")
        key = ["winner", "result_margin"] if name == "matches" else ["batter", "bowler"]
        for c in key:
            report.append(f"  missing values: {c} = {int(df[c].isna().sum())}")
        report.append(f"  exact duplicate rows: {int(df.duplicated().sum())}")
    orphans = ~deliveries["match_id"].isin(matches["id"])
    report.append(f"[join] deliveries without a parent match: {int(orphans.sum())}")
    report.append(f"[scope] seasons loaded: {matches['season'].min()}-{matches['season'].max()}")
    return report


def read(data_dir, name):
    """Read name.csv, or name.csv.gz if only the compressed file exists."""
    path = data_dir / f"{name}.csv"
    if not path.exists():
        path = data_dir / f"{name}.csv.gz"
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def main(db_path=DB_PATH, data_dir=DATA_DIR):
    matches = read(data_dir, "matches")
    deliveries = read(data_dir, "deliveries")
    matches["id"] = pd.to_numeric(matches["id"]).astype(int)
    deliveries["match_id"] = pd.to_numeric(deliveries["match_id"]).astype(int)
    matches, deliveries = clean(matches, deliveries)
    for line in quality_report(matches, deliveries):
        print(line)
    matches = matches.drop_duplicates()
    deliveries = deliveries.drop_duplicates()
    with sqlite3.connect(db_path) as con:
        matches.to_sql("matches", con, if_exists="replace", index=False)
        deliveries.to_sql("deliveries", con, if_exists="replace", index=False)
        con.execute("CREATE INDEX IF NOT EXISTS ix_matches_season ON matches(season)")
        con.execute("CREATE INDEX IF NOT EXISTS ix_deliveries_match ON deliveries(match_id)")
        con.execute("CREATE INDEX IF NOT EXISTS ix_deliveries_batter ON deliveries(batter)")
    print(f"[load] database written to {db_path.name}")


if __name__ == "__main__":
    import sys
    if "--fixture" in sys.argv:                  # load the synthetic test data instead
        from config import FIXTURE_DIR
        main(data_dir=FIXTURE_DIR)
    else:
        main()
