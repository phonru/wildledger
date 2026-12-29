"""Project structural observations into a report with no question or dataset text."""
from __future__ import annotations

from .records import Dataset, Index, Unclear, definitions, pair
from .xmlread import Book, FIELDS

STATES = ("different", "review", "unpaired", "equal")


def describe(data: Dataset | None):
    if data is None:
        return None
    flags = []
    if not data.rows:
        flags.append("empty")
    if data.listed is not None and data.listed != len(data.rows):
        flags.append("tally")
    if data.count > 0 and data.listed is None:
        flags.append("no_tally")
    if len(data.rows) > data.count:
        flags.append("extra")
    # Iterate only over present keys, even if itemcount is very large.
    first = 1
    while first in data.rows:
        first += 1
    gap = first if first <= data.count else None
    if gap:
        flags.append("gap")
    if data.rows and max(data.rows) > data.count:
        flags.append("beyond")
    return {"line": data.line, "ordinal": data.ordinal,
            "itemcount": data.count, "number_of_items": data.listed,
            "actual": len(data.rows), "flags": flags, "first_gap": gap}


def difference(a: Dataset | None, b: Dataset | None) -> dict:
    """The order of the dataset, and the order of its rows, are immaterial."""
    origin = describe(a)
    target = describe(b)
    item = {"source": origin, "target": target, "fields": [], "rows": []}
    if not a or not b:
        item["state"] = "source_only" if a else "target_only"
        return item
    for field in FIELDS:
        left, right = a.settings[field], b.settings[field]
        if left.text != right.text:
            item["fields"].append(field)
    for field in ("itemcount", "number_of_items"):
        if origin[field] != target[field]:
            item["fields"].append(field)
    for number in sorted(a.rows.keys() | b.rows.keys()):
        left, right = a.rows.get(number), b.rows.get(number)
        if left and right and left.text == right.text:
            continue
        item["rows"].append([number, left.line if left else None, right.line if right else None])
    if item["rows"] or item["fields"]:
        item["state"] = "different"
    elif origin["flags"] or target["flags"]:
        item["state"] = "review"
    else:
        item["state"] = "equal"
    return item


def position(item):
    if item is None:
        return None
    return {"ordinal": item.question.ordinal, "line": item.question.node.line}


def problem(side: str, exc: Unclear) -> dict:
    return {"side": side, "line": exc.line, "issue": exc.code, "field": exc.field}


def inspect_question(q, source: Index, target: Index):
    original, basis = pair(q, source, target)
    entry = {"source": position(original), "target": position(q), "kind": q.question.kind,
             "basis": basis, "state": "unpaired", "problems": [], "datasets": [],
             "baseline": None, "source_count": None, "target_count": None}
    for side, item in (("source", original), ("target", q)):
        if item is not None and item.problem:
            entry["problems"].append(problem(side, item.problem))
    if basis not in ("id", "name"):
        return entry
    valid = {}
    for side, item in (("source", original), ("target", q)):
        try:
            valid[side] = definitions(item.question)
            entry[side+"_count"] = len(valid[side])
        except Unclear as exc:
            entry["problems"].append(problem(side, exc))
    if entry["problems"]:
        entry["state"] = "review"
        return entry
    a, b = valid["source"], valid["target"]
    # Iterate in source order; right-only names follow in target order.
    details = [difference(data, b.get(key)) for key, data in a.items()]
    details.extend(difference(None, data) for key, data in b.items() if key not in a)
    entry["datasets"] = details
    entry["baseline"] = any(data.rows for data in a.values())
    states = {d["state"] for d in details}
    if not entry["baseline"]:
        entry["state"] = "review"
    elif states & {"different", "source_only", "target_only"}:
        entry["state"] = "different"
    elif "review" in states:
        entry["state"] = "review"
    else:
        entry["state"] = "equal"
    return entry


def compare(original: Book, subset: Book, *, demo=False) -> dict:
    ref, sub = Index(original), Index(subset)
    items = [inspect_question(q, ref, sub) for q in sub.items]
    summary = {state: sum(item["state"] == state for item in items) for state in STATES}
    return {
        "format": "wildledger-1", "demo": demo,
        "scope": "saved_rows_and_settings_only", "versions_verified": False,
        "source": {"total": original.total, "calculated": len(ref.items)},
        "target": {"total": subset.total, "calculated": len(sub.items)},
        "summary": summary, "items": items,
    }


def requires_review(report):
    return not report["items"] or report["summary"]["equal"] != len(report["items"])
