# Small helper used by demo.js to call the project from the web page.
# It only runs the project's own files and returns their printed output.
import contextlib
import dataclasses
import io
import json
import os
import re
import runpy
import sys
import traceback

PROJECT = "/home/pyodide/ipl_chatbot"
os.chdir(PROJECT)
if PROJECT not in sys.path:
    sys.path.insert(0, PROJECT)


def _capture(fn):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            fn()
        except SystemExit:
            pass
        except Exception:
            traceback.print_exc()
    return buf.getvalue()


def run_script(path, shown_command, args=None):
    """Run a project script exactly like `python <path> [args]` and return its output."""
    def go():
        old = sys.argv
        sys.argv = [path] + list(args or [])
        try:
            runpy.run_path(path, run_name="__main__")
        finally:
            sys.argv = old
    out = f"$ {shown_command}\n" + _capture(go)
    _reset_engine()
    return out


def _reset_engine():
    """The question engine caches player and team names; reload them after the data changes."""
    try:
        import llm
        llm._DEFAULT.clear()
    except Exception:
        pass


class BrowserLLMClient:
    """Optional: a real language model called straight from this browser tab with the visitor's own key.

    The request goes only to the provider (Anthropic or OpenAI); the key is not stored anywhere.
    """

    def __init__(self, provider, key, model):
        self.provider, self.key = provider, key
        self.model = model or ("claude-haiku-5-5" if provider == "anthropic" else "gpt-4o-mini")
        self.name = provider

    def complete(self, prompt):
        from js import XMLHttpRequest
        xhr = XMLHttpRequest.new()
        if self.provider == "anthropic":
            xhr.open("POST", "https://api.anthropic.com/v1/messages", False)
            xhr.setRequestHeader("x-api-key", self.key)
            xhr.setRequestHeader("anthropic-version", "2023-06-01")
            xhr.setRequestHeader("anthropic-dangerous-direct-browser-access", "true")
            body = {"model": self.model, "max_tokens": 400, "temperature": 0,
                    "messages": [{"role": "user", "content": prompt}]}
        else:
            xhr.open("POST", "https://api.openai.com/v1/chat/completions", False)
            xhr.setRequestHeader("Authorization", "Bearer " + self.key)
            body = {"model": self.model, "temperature": 0, "messages": [{"role": "user", "content": prompt}]}
        xhr.setRequestHeader("content-type", "application/json")
        xhr.send(json.dumps(body))
        if xhr.status != 200:
            raise RuntimeError(f"{self.provider} API error {xhr.status}: {str(xhr.responseText)[:200]}")
        data = json.loads(str(xhr.responseText))
        if self.provider == "anthropic":
            return data["content"][0]["text"]
        return data["choices"][0]["message"]["content"]


def ask(question, engine="smart", key="", model=""):
    from chatbot import answer
    client = None
    if engine in ("anthropic", "openai"):
        if not key:
            return json.dumps({"question": question, "status": "error", "message": "Paste an API key first, "
                               "or switch back to the built-in engine.", "sql": "", "columns": [], "rows": [],
                               "elapsed": 0, "note": ""})
        client = BrowserLLMClient(engine, key, model)
    r = answer(question, client=client)
    return json.dumps(dataclasses.asdict(r), default=str)


def run_tests():
    import pytest
    out = _capture(lambda: pytest.main(["-v", "--capture=sys", "--color=no", "-p", "no:cacheprovider", "test_validator.py",
                                    "test_database.py", "test_pipeline.py", "test_real_data.py"]))
    _reset_engine()
    lines = [l for l in out.splitlines() if "::" in l or "passed" in l or "failed" in l or "error" in l.lower()]
    lines = [re.sub(r"\s+\[\s*\d+%\]$", "", l.replace("tests/", "")) for l in lines]
    return "$ pytest -v\n" + "\n".join(lines)


def read_log(n=15):
    path = os.path.join(PROJECT, "logs", "chatbot.log")
    if not os.path.exists(path):
        return "$ tail logs/chatbot.log\n(no requests logged yet: ask the chatbot a question first)"
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()[-n:]
    return f"$ tail -n {n} logs/chatbot.log\n" + "\n".join(lines)


def check_validator(sql):
    from validator import validate_sql
    r = validate_sql(sql)
    if r.ok:
        return f"validate_sql(...)\n  ok:  True\n  SQL that would run: {r.sql}"
    return f"validate_sql(...)\n  ok:  False\n  reason: {r.reason}\n  -> the query never reaches the database"


def check_database(sql):
    """Send the SQL straight to the read-only database, skipping the validator."""
    import sqlite3
    from config import DB_PATH
    from database import QueryError, run_query

    def counts():
        con = sqlite3.connect(DB_PATH)
        try:
            return {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("matches", "deliveries")}
        finally:
            con.close()

    before = counts()
    lines = ["run_query(...)   # validator skipped on purpose"]
    try:
        cols, rows = run_query(sql)
        lines.append(f"  allowed: returned {len(rows)} row(s), columns {cols}")
        for row in rows[:5]:
            lines.append(f"    {tuple(row)}")
    except QueryError as exc:
        lines.append(f"  refused by the read-only database: {exc}")
    after = counts()
    lines.append(f"  row counts before: {before}")
    lines.append(f"  row counts after:  {after}   {'(unchanged)' if before == after else '(CHANGED!)'}")
    return "\n".join(lines)
