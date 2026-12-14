"""Parser-based validation of model-generated SQL (sqlglot).

Keyword searching was easy to get around (for example a second statement
hidden after a comment), so the SQL is parsed into a syntax tree and checked.
"""
from dataclasses import dataclass

import sqlglot
from sqlglot import exp

from config import ALLOWED_TABLES, BLOCKED_FUNCTIONS, MAX_ROWS


@dataclass
class ValidationResult:
    ok: bool
    sql: str = ""
    reason: str = ""


def validate_sql(sql: str) -> ValidationResult:
    if not sql or not sql.strip():
        return ValidationResult(False, reason="Empty")
    try:
        statements = [s for s in sqlglot.parse(sql, read="sqlite")
                      if s is not None and not isinstance(s, exp.Semicolon)]
    except sqlglot.errors.SqlglotError:
        return ValidationResult(False, reason="Invalid SQL syntax")
    if len(statements) != 1:
        return ValidationResult(False, reason="Only one statement is allowed")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union)):
        return ValidationResult(False, reason="Only SELECT queries are allowed")

    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    for t in tree.find_all(exp.Table):
        if t.name.lower() not in ALLOWED_TABLES | cte_names:
            return ValidationResult(False, reason=f"Table not allowed: {t.name}")
    for f in tree.find_all(exp.Func):
        name = (f.name if isinstance(f, exp.Anonymous) else f.sql_name()).lower()
        if name in BLOCKED_FUNCTIONS:
            return ValidationResult(False, reason=f"Function not allowed: {name}")

    if isinstance(tree, exp.Select) and not tree.args.get("limit"):
        tree = tree.limit(MAX_ROWS)                 # add a row limit automatically
    return ValidationResult(True, sql=tree.sql(dialect="sqlite"))
