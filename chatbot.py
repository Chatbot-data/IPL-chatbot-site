"""End-to-end pipeline: question -> scope check -> SQL -> validation -> read-only DB -> answer."""
import logging
import re
import time
from dataclasses import dataclass, field

import config
from database import QueryError, run_query, schema_description
from formatter import describe
from llm import LLMError, generate_sql, get_client
from validator import validate_sql

config.LOG_PATH.parent.mkdir(exist_ok=True)
log = logging.getLogger("ipl_chatbot")
if not log.handlers:
    _h = logging.FileHandler(config.LOG_PATH, encoding="utf-8")
    _h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    log.addHandler(_h)
    log.setLevel(logging.INFO)

YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")


@dataclass
class ChatResult:
    question: str
    status: str                 # answered | empty | clarify | unsupported | rejected | error
    message: str
    sql: str = ""
    columns: list = field(default_factory=list)
    rows: list = field(default_factory=list)
    elapsed: float = 0.0
    note: str = ""              # how the question was understood (smart engine)


def out_of_scope_years(question):
    return [int(y) for y in YEAR_RE.findall(question)
            if not config.FIRST_SEASON <= int(y) <= config.LAST_SEASON]


def answer(question, db_path=config.DB_PATH, client=None):
    start = time.perf_counter()

    def done(**kw):
        r = ChatResult(question=question, elapsed=time.perf_counter() - start, **kw)
        log.info("status=%s time=%.4fs sql=%r question=%r", r.status, r.elapsed, r.sql, question)
        return r

    bad = out_of_scope_years(question)
    if bad:
        return done(status="unsupported",
                    message=f"The dataset covers IPL seasons {config.FIRST_SEASON}–{config.LAST_SEASON}, "
                            f"so I can't answer about {bad[0]}.")
    client = client or get_client()
    if hasattr(client, "bind"):
        client.bind(db_path)
    try:
        raw = generate_sql(question, schema_description(db_path), client)
    except LLMError:
        log.exception("language model failure")
        return done(status="error", message="The language model is unavailable right now. "
                                            "Please try again in a moment.")
    if raw.upper().startswith("CLARIFY"):
        detail = raw.split(":", 1)[1].strip() if ":" in raw else ""
        return done(status="clarify", message=detail or "That question can be measured in several ways. "
                    "Do you mean most runs, most wickets or most player-of-the-match awards?")
    if raw.upper().startswith("UNSUPPORTED"):
        detail = raw.split(":", 1)[1].strip() if ":" in raw else ""
        return done(status="unsupported", message=detail or "I can't answer that from the IPL dataset. "
                    "Try a question about matches, teams, venues, runs or wickets.")
    note = getattr(client, "last_explanation", "")
    check = validate_sql(raw)
    if not check.ok:
        return done(status="rejected", sql=raw,
                    message=f"That request was blocked by the safety check ({check.reason}).")
    try:
        cols, rows = run_query(check.sql, db_path)
    except QueryError:
        log.exception("query failed")
        return done(status="error", sql=check.sql,
                    message="Sorry, I couldn't run a query for that question. Please try rephrasing it.")
    if not rows or all(v is None for v in rows[0]) and len(rows) == 1:
        return done(status="empty", sql=check.sql, columns=cols, rows=[], note=note,
                    message=describe(cols, []))
    ranked = not (cols and cols[0] in ("season", "date") and len(rows) > 1
                  and [r[0] for r in rows] == sorted(r[0] for r in rows))
    message = describe(cols, rows, ranked)
    if note:
        message = f"{note}. {message}" if not ranked or len(rows) == 1 else f"{note}: {message[0].lower()}{message[1:]}"
    return done(status="answered", sql=check.sql, columns=cols, rows=[list(r) for r in rows],
                note=note, message=message)
