"""Use independently generated markup and a small exhaustive row oracle."""
import itertools
import json
from unittest import TestCase

from wildledger.compare import compare, requires_review
from wildledger.demo import document, example, question, series
from wildledger.xmlread import parse


def result(a, b, **options):
    data = [parse(document(question("same", data, **options))) for data in (a, b)]
    return compare(*data)["items"][0]


def bare_book(values):
    body = "".join(f"<dataset_item><number>{i}</number>\n<value>{v}</value></dataset_item>\n"
                   for i, v in reversed(list(enumerate(values, 1))) if v is not None)
    length = sum(v is not None for v in values)
    data = f"""<quiz>
<question type="calculatedmulti">
  <questiontext><text>same stem</text></questiontext><name><text>same title</text></name>
  <dataset_definitions><dataset_definition>
    <type>calculatedsimple</type><maximum><text>2</text></maximum>
    <minimum><text>1</text></minimum><name><text>slot</text></name>
    <status><text>shared</text></status><distribution><text>uniform</text></distribution>
    <decimals><text>0</text></decimals><itemcount>3</itemcount>
    <number_of_items>{length}</number_of_items><dataset_items>
{body}    </dataset_items>
  </dataset_definition></dataset_definitions>
</question></quiz>"""
    return parse(data.encode())


class ComparisonTest(TestCase):
    def test_single_line_xml_keeps_distinct_positions_after_reordering(self):
        a, b = series("a", [(1, "3")]), series("b", [(1, "4")])
        flat = lambda body: parse(document(question("id", body)).replace(b"\n", b""))
        report = compare(flat(a + b), flat(b + a.replace(">3<", ">6<")))
        difference = report["items"][0]["datasets"][0]
        self.assertEqual([difference[k]["ordinal"] for k in ("source", "target")], [1, 2])
        self.assertEqual(difference["rows"], [[1, 1, 1]])

    def test_demo_subset_has_no_backwards_missing_questions(self):
        a, b = map(parse, example())
        report = compare(a, b, demo=True)
        self.assertEqual(report["summary"], {"equal": 2, "different": 3, "review": 2, "unpaired": 1})
        self.assertEqual([r["target"]["ordinal"] for r in report["items"]], list(range(2, 10)))
        self.assertEqual(report["source"], {"calculated": 9, "total": 10})
        self.assertTrue(requires_review(report))

    def test_no_calculated_questions_never_returns_an_all_clear(self):
        report = compare(parse(example()[0]), parse(document('<question type="essay"/>')))
        self.assertTrue(requires_review(report))
        self.assertEqual(report["items"], [])

    def test_double_empty_warns_even_when_structure_matches(self):
        for raw in ("", series("a", [])):
            r = result(raw, raw)
            self.assertEqual(r["state"], "review")
            self.assertFalse(r["baseline"])
        self.assertEqual(result("", series("a", [(1, "1")]))["state"], "review")

    def test_removed_definition_and_target_only_definition(self):
        a, b = (series(k, [(1, "1")]) for k in ("x", "y"))
        for left, right, expected in ((a, "", ["source_only"]),
                                      (a, b, ["source_only", "target_only"]),
                                      (a, a + b, ["equal", "target_only"])):
            row = result(left, right)
            self.assertEqual(row["state"], "different")
            self.assertEqual([defn["state"] for defn in row["datasets"]], expected)

    def test_order_changes_and_decoded_text(self):
        a = series("a", [(1, "-1.0"), (2, "20")])
        b = series("b", [(1, "7")])
        c = series("a", [(2, "20"), (1, "-1.0")]).replace("20", "&#50;0")
        for kind in ("calculatedsimple", "calculated", "calculatedmulti"):
            r = result(a + b, b + c, kind=kind)
            self.assertEqual(r["state"], "equal")
        book = parse(document(question("B", b), question("A", a)))
        self.assertFalse(requires_review(compare(book, book)))

    def test_textual_difference_is_not_numeric_rounding(self):
        d = result(series("x", [(1, "0.010")]), series("x", [(1, "1e-2")]))["datasets"][0]
        self.assertEqual(d["state"], "different")
        self.assertEqual(d["rows"][0][0], 1)
        self.assertTrue(all(d["rows"][0]))

    def test_settings_are_not_conflated_with_rows(self):
        a = series("a", [(1, "007")])
        for k in ("type", "status", "distribution", "minimum", "maximum",
                  "decimals", "itemcount", "number_of_items"):
            index = a.index(">", a.index("<" + k + ">")) + 1
            if a.startswith("<text>", index):
                index += len("<text>")
            b = a[:index] + "2" + a[index:]
            detail = result(a, b)["datasets"][0]
            self.assertEqual(detail["fields"], [k])
            self.assertFalse(detail["rows"])

    def test_ambiguous_containers_skip_the_whole_pair(self):
        a = series("x", [(1, "1")])
        r = result(a + a, a.replace("<value>", "<value>2</value><value>"))
        self.assertEqual(r["state"], "review")
        self.assertEqual([p["issue"] for p in r["problems"]], ["duplicate_name", "repeated"])
        self.assertEqual(r["datasets"], [])
        r = result(a, a.replace("<dataset_items>", "<dataset_items/><dataset_items>"))
        self.assertEqual(r["problems"][0]["field"], "dataset_items")

    def test_extra_rows_and_declared_count_are_observations(self):
        a = series("a", [(1, "3"), (2, "4")], count=1)
        r = result(a, a)
        self.assertEqual(r["state"], "review")
        info = r["datasets"][0]["source"]
        self.assertEqual(info["flags"], ["extra", "beyond"])
        self.assertIsNone(info["first_gap"])
        self.assertEqual((info["itemcount"], info["actual"], info["number_of_items"]), (1, 2, 2))

    def test_equal_lengths_can_hide_missing_or_extra_indices(self):
        a = series("x", [(1, "2"), (3, "3")], count=2, listed=5)
        b = series("x", [(1, "2"), (2, "3")], count=999999)
        data = result(a, b)["datasets"][0]
        self.assertEqual(data["source"]["first_gap"], 2)
        self.assertEqual(data["source"]["flags"], ["tally", "gap", "beyond"])
        self.assertEqual(data["target"]["first_gap"], 3)
        self.assertEqual([r[0] for r in data["rows"]], [2, 3])

    def test_unpaired_questions_and_invalid_structure_are_distinct(self):
        plain = document(question("a"), question("b"))
        other = document(question("a", text="different"), question("b"), question("Z"))
        rows = compare(parse(plain), parse(other))["items"]
        self.assertEqual([r["state"] for r in rows], ["unpaired", "review", "unpaired"])
        self.assertEqual(rows[0]["basis"], "text_mismatch")
        self.assertEqual(rows[0]["source"]["ordinal"], 1)
        self.assertIsNone(rows[-1]["source"])

    def test_no_input_literals_in_reports(self):
        raw = series("VAR-secret", [(1, "VALUE-secret")], status="STATUS-secret")
        data = [parse(document(question("ID-secret", series_text, name="NAME-secret", text="Q-secret")))
                for series_text in (raw, raw.replace("VALUE", "NEXT").replace("STATUS", "OTHER"))]
        serialized = json.dumps(compare(*data), ensure_ascii=False)
        self.assertNotIn("secret", serialized)
        self.assertIn("different", serialized)

    def test_every_three_position_pair_with_missing_or_two_values(self):
        books = {values: bare_book(values) for values in itertools.product([None, "1", "2"], repeat=3)}
        for (a, old), (b, new) in itertools.product(books.items(), repeat=2):
            row = compare(old, new)["items"][0]
            data = row["datasets"][0]
            delta = [(i, x is not None, y is not None)
                     for i, (x, y) in enumerate(zip(a, b), 1) if x != y]
            self.assertEqual([(n, bool(s), bool(t)) for n, s, t in data["rows"]], delta)
            self.assertEqual(data["source"]["first_gap"], a.index(None)+1 if None in a else None)
            self.assertEqual(data["target"]["first_gap"], b.index(None)+1 if None in b else None)
            expected = "review" if not any(a) else "different" if delta else "review" if None in a else "equal"
            self.assertEqual(row["state"], expected)
