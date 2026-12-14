"""Grounded answer wording: describe the returned rows without adding facts."""


def _label(col):
    return col.replace("_", " ")


def _v(value):
    if isinstance(value, float):
        return f"{value:,.2f}".rstrip("0").rstrip(".")
    if isinstance(value, int) and abs(value) >= 10000:
        return f"{value:,}"
    return "—" if value is None else value


def describe(columns, rows, ranked=True):
    if not rows:
        return "No matching records were found in the available dataset."
    if len(rows) == 1 and len(columns) == 1:
        return f"**{_v(rows[0][0])}**"
    if len(rows) == 1:
        return ", ".join(f"{_label(c)}: **{_v(v)}**" for c, v in zip(columns, rows[0]))
    if not ranked:
        return f"Showing {len(rows)} row(s) from the database."
    first = rows[0]
    extra = ", ".join(f"{_label(c)}: {_v(v)}" for c, v in zip(columns[1:], first[1:]))
    head = f"Top result: **{_v(first[0])}**" + (f" ({extra})" if extra else "")
    return f"{head}. Showing {len(rows)} row(s) from the database."
