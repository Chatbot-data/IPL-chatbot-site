# Data

| File | What it is |
|---|---|
| `matches.csv` | One row per IPL match, 2008–2024 (1,095 matches) |
| `deliveries.csv.gz` | One row per ball (260,920 deliveries), gzip-compressed to keep it under GitHub's upload limit. `load_data.py` reads it directly; there is no need to unzip it. |
| `generate_fixture.py` | Writes a small synthetic test dataset with the same columns to `fixture/` |

**Source:** the Kaggle "IPL Complete Dataset (2008–2024)" (`matches.csv` and `deliveries.csv`), which is built from Cricsheet ball-by-ball data (cricsheet.org). The files here are unchanged copies; all cleaning happens in `load_data.py`.

Cleaning done by `load_data.py`:
- The season is taken from the match date. The Kaggle file labels some seasons `2007/08` or `2020/21`; the dates show the real IPL season (2008, 2020).
- Venue names are merged when they only differ by a city suffix ("Wankhede Stadium, Mumbai" → "Wankhede Stadium").
- "NA" and empty values become NULL.
