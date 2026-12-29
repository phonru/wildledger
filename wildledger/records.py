"""Read only unambiguous fields. Never let a later value overwrite an earlier one."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import re

from .xmlread import Book, FIELDS, Node, Question


class Unclear(Exception):
    def __init__(self, code: str, field: str, line: int):
        super().__init__(code, field, line)
        self.code = code
        self.field = field
        self.line = line


def plain(node: Node, tag: str):
    if node.unexpected:
        raise Unclear("unexpected", tag, node.unexpected)


def one(parent: Node, tag: str, *, optional=False) -> Node | None:
    group = parent.all(tag)
    if len(group) > 1:
        raise Unclear("repeated", tag, group[1].line)
    if not group:
        if optional:
            return None
        raise Unclear("absent", tag, parent.line)
    plain(group[0], tag)
    return group[0]


def leaf(parent: Node, tag: str, *, nested=False) -> Node:
    field = one(parent, tag)
    if nested:
        field = one(field, "text")
    if not field.text.strip():
        raise Unclear("blank", tag, field.line)
    return field


def integer(node: Node, tag: str) -> int:
    text = node.text.strip()
    if not re.fullmatch("[0-9]{1,6}", text) or (tag == "number" and int(text) == 0):
        raise Unclear("index", tag, node.line)
    return int(text)


@dataclass(slots=True)
class Dataset:
    line: int
    ordinal: int
    settings: dict[str, Node]
    count: int
    listed: int | None
    rows: dict[int, Node]


def definitions(question: Question) -> dict[str, Dataset]:
    result = {}
    q = question.node
    plain(q, "question")
    container = one(q, "dataset_definitions", optional=True)
    if container is None:
        return result
    for ordinal, entry in enumerate(container.all("dataset_definition"), 1):
        plain(entry, "dataset_definition")
        key = leaf(entry, "name", nested=True).text
        if key in result:
            raise Unclear("duplicate_name", "dataset_definition", entry.line)
        fields = {k: leaf(entry, k, nested=k != "type") for k in FIELDS}
        count = integer(one(entry, "itemcount"), "itemcount")
        total = one(entry, "number_of_items", optional=True)
        listed = None if total is None else integer(total, "number_of_items")
        rows = {}
        group = one(entry, "dataset_items", optional=True)
        for item in group.all("dataset_item") if group else ():
            plain(item, "dataset_item")
            number = integer(one(item, "number"), "number")
            if number in rows:
                raise Unclear("duplicate_number", "number", item.line)
            rows[number] = leaf(item, "value")
        result[key] = Dataset(entry.line, ordinal, fields, count, listed, rows)
    return result


@dataclass(slots=True)
class Identity:
    question: Question
    name: str = ""
    identifier: str = ""
    stem: str = ""
    problem: Unclear | None = None


class Index:
    def __init__(self, book: Book):
        self.names = defaultdict(list)
        self.ids = defaultdict(list)
        self.items = []
        # Count single, readable keys even on a row with a malformed second key.
        # Otherwise a duplicate could incorrectly become a unique match.
        for question in book.questions:
            item = Identity(question)
            self.items.append(item)
            for key, dest in (("name", "name"), ("idnumber", "identifier"),
                              ("questiontext", "stem")):
                try:
                    if key == "idnumber":
                        tag = one(question.node, key, optional=True)
                        item.identifier = tag.text if tag and tag.text.strip() else ""
                    else:
                        setattr(item, dest, leaf(question.node, key, nested=True).text)
                except Unclear as issue:
                    item.problem = item.problem or issue
            for key, target in (("name", self.names), ("idnumber", self.ids)):
                strings = set()
                for node in question.node.all(key):
                    if key == "name":
                        strings.update(t.text for t in node.all("text") if t.text.strip())
                        if (node.unexpected or any(t.unexpected for t in node.all("text"))) and node.text.strip():
                            strings.update((node.text, node.text.strip()))
                    elif node.text.strip():
                        strings.add(node.text)
                        if node.unexpected:
                            strings.add(node.text.strip())
                for value in strings:
                    target[(question.kind, value)].append(item)


def pair(target: Identity, source: Index, subset: Index) -> tuple[Identity | None, str]:
    """A candidate is not evidence of the same question version."""
    if target.problem:
        return None, "target_identity"
    kind = target.question.kind
    item_key = (kind, target.identifier)
    label = (kind, target.name)
    candidates = source.ids.get(item_key, [])
    names = source.names.get(label, [])
    if target.identifier and (len(subset.ids[item_key]) != 1 or len(candidates) > 1):
        return None, "reused_id"
    if candidates:
        origin = candidates[0]
        basis = "id"
    else:
        if len(subset.names[label]) != 1 or len(names) > 1:
            return None, "reused_name"
        if not names:
            return None, "unmatched"
        origin = names[0]
        basis = "name"
        if origin.identifier and target.identifier:
            return None, "conflicting_id"
        if origin.identifier and len(source.ids[(kind, origin.identifier)]) != 1:
            return None, "reused_id"
        if origin.identifier and subset.ids.get((kind, origin.identifier)):
            return None, "claimed_id"
    if origin.problem:
        return origin, "source_identity"
    if origin.name != target.name or origin.stem != target.stem:
        return origin, "text_mismatch"
    return origin, basis
