"""Collect a narrow subset of Moodle XML. Preserve source lines, never expand DTDs."""
from __future__ import annotations

from dataclasses import dataclass, field
from io import StringIO
from pathlib import Path
from xml.parsers import expat

MAX_BYTES = 16 * 1024 * 1024
MAX_NODES = 280_000
MAX_DEPTH = 48
MAX_QUESTIONS = 12_000
MAX_CALCULATED = 2_000
MAX_DEFINITIONS = 6_000
MAX_ROWS = 60_000
TYPES = {"calculated", "calculatedsimple", "calculatedmulti"}
FIELDS = ("status", "type", "distribution", "minimum", "maximum", "decimals")
CHILDREN = {
    "question": {"name", "idnumber", "questiontext", "dataset_definitions"},
    "dataset_definitions": {"dataset_definition"},
    "dataset_definition": {"name", "itemcount", "number_of_items", "dataset_items", *FIELDS},
    "dataset_items": {"dataset_item"},
    "dataset_item": {"number", "value"},
    **{key: {"text"} for key in ("name", "questiontext", *FIELDS) if key != "type"},
}
PROTECTED = {"dataset_definitions", "dataset_definition", "dataset_items", "dataset_item"}


class InputError(ValueError):
    """Safe to display. Never include input strings or filenames in this exception."""


@dataclass(slots=True)
class Node:
    line: int
    text: str = ""
    children: dict[str, list[Node]] = field(default_factory=dict)
    unexpected: int = 0

    def all(self, tag: str) -> list[Node]:
        return self.children.get(tag, [])


@dataclass(slots=True)
class Question:
    ordinal: int
    kind: str
    node: Node


@dataclass(slots=True)
class Book:
    total: int = 0
    questions: list[Question] = field(default_factory=list)


def read(path: Path) -> Book:
    try:
        if not path.is_file():
            raise InputError("需要可读的常规 XML 文件。")
        with path.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
    except (OSError, ValueError) as exc:
        raise InputError("无法读取 XML 文件，请核对路径和权限。") from exc
    return parse(data)


def parse(data: bytes) -> Book:
    if len(data) > MAX_BYTES:
        raise InputError("单份 XML 超过 16 MiB，请缩小导出范围。")
    if b"\0" in data or data.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise InputError("只接受 UTF-8 XML。")
    parser = expat.ParserCreate(encoding="UTF-8")
    book = Book()
    stack: list[tuple[str, Node | None]] = []
    parts = StringIO()
    name_parts = StringIO()
    nodes = definitions = rows = 0
    current: Node | None = None

    def reject(message: str):
        raise InputError(f"第 {parser.CurrentLineNumber} 行，{message}")

    def doctype(*_):
        reject("不接受 DTD 或实体声明。")

    def declaration(version, encoding, _):
        if version != "1.0" or (encoding and encoding.lower() != "utf-8"):
            reject("只接受 UTF-8、XML 1.0。")

    def start(tag, attrs):
        nonlocal nodes, definitions, rows, current
        nodes += 1
        line = parser.CurrentLineNumber
        if nodes > MAX_NODES or len(stack) >= MAX_DEPTH:
            reject("元素数量或嵌套深度超出限制。")
        if ":" in tag or any(k == "xmlns" or k.startswith("xmlns:") for k in attrs):
            reject("不支持带命名空间的 XML。")
        child = None
        if not stack:
            if tag != "quiz":
                reject("根元素应为 quiz。")
        elif len(stack) == 1:
            if tag != "question" or not attrs.get("type", "").strip():
                reject("quiz 下应为带 type 的 question。")
            kind = attrs["type"]
            book.total += 1
            if book.total > MAX_QUESTIONS:
                reject("题目节点超过 12,000。")
            if kind in TYPES:
                if len(book.questions) >= MAX_CALCULATED:
                    reject("计算题超过 2,000 道。")
                child = current = Node(line)
                book.questions.append(Question(book.total, kind, child))
            elif "calculat" in kind.lower():
                reject("无法识别计算题的 type。")
        else:
            parent_tag, parent = stack[-1]
            if tag == "question":
                reject("不支持嵌套 question。")
            if parent is not None and tag in CHILDREN.get(parent_tag, ()):
                if tag == "dataset_definition":
                    definitions += 1
                    if definitions > MAX_DEFINITIONS:
                        reject("通配符定义超过 6,000 个。")
                if tag == "dataset_item":
                    rows += 1
                    if rows > MAX_ROWS:
                        reject("数据明细超过 60,000 行。")
                child = Node(line)
                parent.children.setdefault(tag, []).append(child)
            elif tag in PROTECTED:
                if current is None:
                    reject("非计算题中出现数据集结构，请核对题型。")
                current.unexpected = current.unexpected or line
            elif parent is not None and parent_tag != "question":
                if parent_tag != "questiontext" or tag != "file":
                    parent.unexpected = parent.unexpected or line
        stack.append((tag, child))

    def chars(value):
        tag, node = stack[-1]
        if len(stack) >= 3 and stack[2][0] == "name" and stack[2][1] is not None:
            name_parts.write(value)
        if tag == "quiz" and value.strip():
            reject("quiz 内有无法识别的文字。")
        if node is None:
            # Malformed markup can still conceal a second occurrence of an ID.
            # Keep its decoded characters for duplicate detection only.
            if len(stack) > 3 and stack[2][0] == "idnumber" and stack[2][1] is not None:
                parts.write(value)
            return
        if tag in CHILDREN:
            if value.strip():
                node.unexpected = node.unexpected or parser.CurrentLineNumber
        else:
            parts.write(value)

    def end(tag):
        nonlocal current, parts, name_parts
        _, node = stack.pop()
        if len(stack) == 2 and node is not None and tag == "name":
            node.text = name_parts.getvalue()
            name_parts = StringIO()
        if node is not None and tag not in CHILDREN:
            node.text = parts.getvalue()
            parts = StringIO()
        if tag == "question":
            current = None

    parser.XmlDeclHandler = declaration
    parser.StartDoctypeDeclHandler = doctype
    parser.ExternalEntityRefHandler = doctype
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = chars
    parser.buffer_text = False  # Unbuffered callbacks keep the offending line.
    try:
        parser.Parse(data, True)
    except expat.ExpatError as exc:
        raise InputError(f"第 {exc.lineno} 行，XML 语法或 UTF-8 编码有误。") from None
    return book
