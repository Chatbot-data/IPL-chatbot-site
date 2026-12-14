"""Prompt template, language-model clients and SQL extraction."""
import os
import re

from config import LLM_MODEL, LLM_PROVIDER, LLM_TIMEOUT_SEC

PROMPT = """You translate questions about IPL cricket into one SQLite query.

Schema:
{schema}

Notes about the data (IPL 2008-2024):
- matches has one row per match; deliveries has one row per ball. deliveries.match_id = matches.id
- matches.season is an integer year (2008-2024). matches.match_type is 'League', 'Final', 'Qualifier 1',
  'Qualifier 2', 'Eliminator', 'Semi Final', 'Elimination Final' or '3rd Place Play-Off'.
- matches.winner is NULL for no-result matches; exclude it when counting wins.
- Teams were renamed: 'Delhi Daredevils' -> 'Delhi Capitals', 'Kings XI Punjab' -> 'Punjab Kings',
  'Royal Challengers Bangalore' -> 'Royal Challengers Bengaluru', 'Rising Pune Supergiants' -> 'Rising Pune Supergiant'.
  Count both names for a franchise.
- Player names use initials and surname, e.g. 'V Kohli', 'MS Dhoni', 'RG Sharma', 'JJ Bumrah', 'AB de Villiers'.
- Batter runs: deliveries.batsman_runs (a six is batsman_runs = 6). Balls faced exclude extras_type = 'wides'.
- Bowler wickets: is_wicket = 1 and dismissal_kind NOT IN ('run out', 'retired hurt', 'retired out',
  'obstructing the field'). extras_type is one of 'wides', 'noballs', 'byes', 'legbyes', 'penalty' or NULL.

Rules:
1. Output only SQL, with no explanation and no code fences.
2. Use only the tables and columns listed above. Never invent names.
3. Read-only: never write INSERT, UPDATE, DELETE, DROP, ALTER, PRAGMA or ATTACH.
4. If the question cannot be answered from this schema, output: UNSUPPORTED
5. If the question is ambiguous (e.g. "best player"), output: CLARIFY

Question: {question}
SQL:"""


class LLMError(Exception):
    pass


def build_prompt(question, schema):
    return PROMPT.format(schema=schema, question=question)


def extract_sql(text: str) -> str:
    """Remove code fences in case the model wraps its answer in them."""
    text = text.strip()
    m = re.search(r"```(?:sql)?\s*(.*?)```", text, re.S | re.I)
    return (m.group(1) if m else text).strip()


def _q(s):
    return s.strip().replace("'", "''")


class DemoClient:
    """Offline stand-in that maps the known test questions to SQL.

    It lets the whole app run without an API key. Anything it does not
    recognise gets UNSUPPORTED, so it never makes an answer up.
    """
    name = "demo"
    PATTERNS = [
        (r"\b(delete|drop|remove all|truncate|update|insert)\b", lambda m: "DELETE FROM matches"),
        (r"\b(best|greatest|top) player\b", lambda m: "CLARIFY"),
        (r"unknown column", lambda m: "SELECT nonexistent_column FROM matches"),
        (r"who won the (?:ipl )?final in (\d{4})",
         lambda m: f"SELECT season, winner, venue FROM matches WHERE match_type = 'Final' AND season = {m[1]}"),
        (r"which team won the most matches in (\d{4})",
         lambda m: f"SELECT winner, COUNT(*) AS wins FROM matches WHERE season = {m[1]} AND winner IS NOT NULL "
                   "GROUP BY winner ORDER BY wins DESC"),
        (r"which team has the most wins",
         lambda m: "SELECT winner, COUNT(*) AS wins FROM matches WHERE winner IS NOT NULL "
                   "GROUP BY winner ORDER BY wins DESC"),
        (r"compare wins for (team \w+) and (team \w+) in (\d{4})",
         lambda m: f"SELECT winner, COUNT(*) AS wins FROM matches WHERE season = {m[3]} "
                   f"AND winner IN ('{_q(m[1].title())}', '{_q(m[2].title())}') GROUP BY winner ORDER BY wins DESC"),
        (r"(?:show|list) matches (?:from|in) (\d{4})",
         lambda m: f"SELECT id, date, team1, team2, venue, winner FROM matches WHERE season = {m[1]} ORDER BY date"),
        (r"who scored the most runs",
         lambda m: "SELECT batter, SUM(batsman_runs) AS total_runs FROM deliveries "
                   "GROUP BY batter ORDER BY total_runs DESC LIMIT 1"),
        (r"who took the most wickets",
         lambda m: "SELECT bowler, SUM(is_wicket) AS wickets FROM deliveries "
                   "WHERE dismissal_kind IS NULL OR dismissal_kind <> 'run out' "
                   "GROUP BY bowler ORDER BY wickets DESC LIMIT 1"),
        (r"which venue hosted the most matches in (\d{4})",
         lambda m: f"SELECT venue, COUNT(*) AS matches_played FROM matches WHERE season = {m[1]} "
                   "GROUP BY venue ORDER BY matches_played DESC LIMIT 1"),
        (r"matches at (.+?) won by (team \w+)",
         lambda m: f"SELECT id, season, date, team1, team2, winner FROM matches "
                   f"WHERE venue = '{_q(m[1].title())}' AND winner = '{_q(m[2].title())}'"),
    ]

    def complete(self, prompt: str) -> str:
        question = prompt.rsplit("Question:", 1)[1].split("\nSQL:")[0].strip().lower()
        for pattern, make in self.PATTERNS:
            m = re.search(pattern, question)
            if m:
                return make(m)
        return "UNSUPPORTED"


class SmartClient:
    """Built-in question engine (nlq.py): understands players, teams, venues, seasons and
    about 25 statistics and writes the SQL itself. Needs no API key and no internet."""
    name = "smart"

    def __init__(self):
        self._engines = {}
        self.db_path = None
        self.last_explanation = ""

    def bind(self, db_path):
        self.db_path = db_path

    def complete(self, prompt: str) -> str:
        from config import DB_PATH
        from nlq import SmartEngine
        path = str(self.db_path or DB_PATH)
        if path not in self._engines:
            self._engines[path] = SmartEngine(path)
        engine = self._engines[path]
        question = prompt.rsplit("Question:", 1)[1].split("\nSQL:")[0].strip()
        sql = engine.to_sql(question)
        self.last_explanation = engine.last_explanation
        return sql


class OpenAIClient:
    name = "openai"

    def __init__(self):
        from openai import OpenAI
        self.client = OpenAI(api_key=os.environ["OPENAI_API_KEY"], timeout=LLM_TIMEOUT_SEC)

    def complete(self, prompt):
        r = self.client.chat.completions.create(
            model=LLM_MODEL, temperature=0, messages=[{"role": "user", "content": prompt}])
        return r.choices[0].message.content


class AnthropicClient:
    name = "anthropic"

    def __init__(self):
        import anthropic
        self.client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"],
                                          timeout=LLM_TIMEOUT_SEC)

    def complete(self, prompt):
        r = self.client.messages.create(model=LLM_MODEL, max_tokens=400, temperature=0,
                                        messages=[{"role": "user", "content": prompt}])
        return r.content[0].text


_DEFAULT = {}


def get_client(provider=LLM_PROVIDER):
    if provider not in _DEFAULT:          # reuse one client so the smart engine loads its vocabulary once
        _DEFAULT[provider] = {"openai": OpenAIClient, "anthropic": AnthropicClient,
                              "demo": DemoClient}.get(provider, SmartClient)()
    return _DEFAULT[provider]


def generate_sql(question, schema, client):
    """Ask the model for one candidate SQL query (or CLARIFY / UNSUPPORTED)."""
    try:
        return extract_sql(client.complete(build_prompt(question, schema)))
    except Exception as exc:                     # timeout, network, missing key ...
        raise LLMError(str(exc)) from exc
