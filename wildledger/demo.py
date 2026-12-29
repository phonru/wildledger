"""Fictional XML fragments covering only the fields used for comparison."""
from xml.sax.saxutils import escape


def series(key, pairs, *, count=None, listed=None, status="private", kind="calculated"):
    count = len(pairs) if count is None else count
    items = ""
    if pairs or count:
        listed = len(pairs) if listed is None else listed
        body = "\n".join(
            f"        <dataset_item><number>{num}</number><value>{escape(value)}</value></dataset_item>"
            for num, value in pairs
        )
        items = (f"      <dataset_items>\n{body}\n      </dataset_items>\n"
                 f"      <number_of_items>{listed}</number_of_items>\n")
    return f"""    <dataset_definition>
      <status><text>{status}</text></status>
      <name><text>{escape(key)}</text></name>
      <type>{kind}</type>
      <distribution><text>uniform</text></distribution>
      <minimum><text>1</text></minimum>
      <maximum><text>99</text></maximum>
      <decimals><text>1</text></decimals>
      <itemcount>{count}</itemcount>
{items}    </dataset_definition>"""


def question(key, content="", *, kind="calculated", name=None, text=None):
    name = name if name is not None else "练习 " + key
    text = text if text is not None else "<p>虚构片段 {" + key + "}</p>"
    block = f"\n  <dataset_definitions>\n{content}\n  </dataset_definitions>" if content else ""
    return f"""<question type="{kind}">
  <name><text>{escape(name)}</text></name>
  <idnumber>{escape(key)}</idnumber>
  <questiontext format="html"><text>{escape(text)}</text></questiontext>{block}
</question>"""


def document(*questions):
    return ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<quiz>\n"
            + "\n".join(questions) + "\n</quiz>\n").encode("utf-8")


def example():
    cat = '<question type="category"><category><text>示例</text></category></question>'
    pairs = [(1, "12"), (2, "21"), (3, "36")]
    a = series("a", pairs)
    b = series("b", pairs, status="shared")
    original = document(
        cat, question("A", a), question("B", b), question("C", a + "\n" + b),
        question("D"), question("E", a), question("F", a), question("G", a),
        question("H", a), question("J", b),
    )
    subset = document(
        cat, question("A"),
        question("C", b + "\n" + series("a", [(3, "36"), (1, "12.0")], count=3)),
        question("D"), question("E", series("a", list(reversed(pairs)))),
        question("F", series("a", [(1, "12"), (1, "21"), (3, "36")])),
        question("B", series("b", pairs)), question("H", a), question("Z", b),
    )
    return original, subset
