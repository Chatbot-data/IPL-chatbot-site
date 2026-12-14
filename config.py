"""Project settings: paths, dataset scope, safety limits and LLM settings."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR                          # real Kaggle IPL 2008-2024 data (matches.csv, deliveries.csv.gz)
FIXTURE_DIR = BASE_DIR / "fixture"           # synthetic test data (python generate_fixture.py)
DB_PATH = BASE_DIR / "ipl.db"
LOG_PATH = BASE_DIR / "logs" / "chatbot.log"

# Seasons covered by the Kaggle IPL Complete Dataset
FIRST_SEASON = 2008
LAST_SEASON = 2024

# Safety limits
MAX_ROWS = 200           # rows returned per query
QUERY_TIMEOUT_SEC = 5    # stop long-running queries
ALLOWED_TABLES = {"matches", "deliveries"}
BLOCKED_FUNCTIONS = {"load_extension", "readfile", "writefile", "edit", "fts3_tokenizer"}

# Question engine: smart (built-in, default, no key) | demo (fixed test patterns)
#                  | openai | anthropic (real language model, needs an API key)
# The API key is never written in the code; it is read from the environment.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "smart")
LLM_MODEL = os.getenv("LLM_MODEL", "")
LLM_TIMEOUT_SEC = 30
