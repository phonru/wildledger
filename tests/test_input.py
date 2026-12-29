import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from wildledger import xmlread
from wildledger.demo import document, example, question, series
from wildledger.records import Index, Unclear, definitions, pair
from wildledger.xmlread import InputError, parse, read


def item(text):
    return parse(document(text)).questions[0]


def match(original, subset, index=0):
    ref, sub = (Index(parse(document(*qs))) for qs in (original, subset))
    return pair(sub.items[index], ref, sub)[1]


class ReaderTest(TestCase):
    def test_real_lines_including_categories_and_multiline_cdata(self):
        node = question("中文", series("弧", [(1, "5<6 & 7")])).replace(
            "&lt;p&gt;虚构片段 {中文}&lt;/p&gt;", "<![CDATA[<p>\n{🍏}</p>]]>")
        extra = '<question type="category"/>\n<!-- comment -->'
        data = b"\xef\xbb\xbf" + document(extra, node).replace(b"\n", b"\r\n")
        book = parse(data)
        self.assertEqual(book.total, 2)
        self.assertEqual(book.questions[0].ordinal, 2)
        self.assertEqual(book.questions[0].node.line, 5)
        self.assertEqual(Index(book).items[0].stem, "<p>\n{🍏}</p>")
        saved = definitions(book.questions[0])["弧"].rows[1]
        self.assertEqual(saved.line, data.split(b"<value>")[0].count(b"\n") + 1)
        self.assertEqual(saved.text, "5<6 & 7")

    def test_ignore_answers_and_files_without_interpreting_markup(self):
        raw = question("A", text="<img src='xx'>").replace(
            "</questiontext>", '<file encoding="base64">ZGVtbw==</file></questiontext>').replace(
            "</question>", "<answer><text>1</text></answer></question>")
        self.assertEqual(match([raw], [question("A", text="<img src='xx'>")]), "id")

    def test_reject_invalid_encoding_dtd_namespaced_and_nested_input(self):
        for data in (b"\xff", b'<?xml version="1.0" encoding="ascii"?><quiz/>',
                     b'<!DOCTYPE quiz SYSTEM "file:///does-not-exist"><quiz/>',
                     b'<quiz xmlns="urn:other"/>', b"<notquiz/>", b"<quiz>extra</quiz>",
                     b"<quiz><question/></quiz>", b"<quiz><problem/></quiz>",
                     document(question("A", kind="calculatedX")),
                     document('<question type="shortanswer"><question/></question>'),
                     document(question("A", series("b", []), kind="other")),
                     b"<quiz></quiz>".decode().encode("utf-16")):
            with self.subTest(data=data), self.assertRaises(InputError):
                parse(data)

    def test_size_depth_and_count_limits(self):
        data = document(question("A", series("a", [(1, "1")])))
        limits = {"MAX_BYTES": len(data)-1, "MAX_NODES": 4, "MAX_DEPTH": 5,
                  "MAX_QUESTIONS": 0, "MAX_CALCULATED": 0,
                  "MAX_DEFINITIONS": 0, "MAX_ROWS": 0}
        for key, cap in limits.items():
            with self.subTest(key=key), patch.object(xmlread, key, cap), self.assertRaises(InputError):
                parse(data)

    def test_file_read_does_not_change_data_or_echo_paths_on_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "秘密.xml"
            file.write_bytes(example()[0])
            self.assertEqual(len(read(file).questions), 9)
            self.assertEqual(file.read_bytes(), example()[0])
            for where in (file.parent, file.with_suffix(".missing")):
                with self.assertRaises(InputError) as err:
                    read(where)
                self.assertNotIn("秘密", str(err.exception))

    def test_unknown_or_repeated_structure_does_not_silently_win(self):
        raw = question("A", series("a", [(1, "2")]))
        for old, replacement, code in (
            ("<dataset_definitions>", "<dataset_definitions/><dataset_definitions>", "repeated"),
            ("<value>", "<value>1</value><value>", "repeated"),
            ("<value>2</value>", "<value> </value>", "blank"),
            ("<dataset_items>", "<extra/><dataset_items>", "unexpected"),
            ("<number>1", "<number>0", "index"),
            ("<number>1", "<number>9999999", "index"),
            ("<itemcount>1</itemcount>", "", "absent"),
            ("<name><text>a", "<name><text><br/>a", "unexpected"),
        ):
            with self.subTest(code=code), self.assertRaises(Unclear) as err:
                definitions(item(raw.replace(old, replacement)))
            self.assertEqual(err.exception.code, code)

    def test_duplicate_definition_or_row_is_not_overwritten(self):
        a = series("a", [])
        for body, code in ((a + a, "duplicate_name"),
                           (series("a", [(1, "1"), ("01", "1")]), "duplicate_number")):
            with self.assertRaises(Unclear) as err:
                definitions(item(question("A", body)))
            self.assertEqual(err.exception.code, code)

    def test_zero_count_and_nonidentical_inner_type_are_supported(self):
        q = item(question("A", series("a", [], kind="calculatedsimple"), kind="calculatedmulti"))
        data = definitions(q)["a"]
        self.assertEqual((data.count, data.listed, data.rows), (0, None, {}))


class IdentityTest(TestCase):
    def test_id_already_used_cannot_be_claimed_by_name(self):
        raw = question("A", name="title", text="stem")
        blank = raw.replace("<idnumber>A</idnumber>", "")
        renamed = raw.replace("title", "changed")
        self.assertEqual(match([raw], [blank, renamed]), "claimed_id")
        self.assertEqual(match([raw], [renamed, blank], 1), "claimed_id")

    def test_malformed_key_blocks_an_apparent_unique_pair(self):
        raw = question("A", name="title", text="stem")
        blank = raw.replace("<idnumber>A</idnumber>", "")
        hidden = raw.replace("<idnumber>A", "<idnumber><text>A</text>")
        self.assertEqual(match([raw, hidden], [raw]), "reused_id")
        for name in ("title", "<other>title</other>", "<text><b>title</b></text>"):
            hidden = blank.replace("<text>title</text>", name)
            self.assertEqual(match([blank, hidden], [blank]), "reused_name")

    def test_unexpected_text_reports_the_first_bad_line(self):
        raw = question("A", series("a", [(1, "x")])).replace("<dataset_items>", "<dataset_items>\nBAD\n\n\n")
        line = document(raw).split(b"BAD")[0].count(b"\n") + 1
        with self.assertRaises(Unclear) as err:
            definitions(item(raw))
        self.assertEqual(err.exception.line, line)

    def test_nameless_duplicate_invalidates_a_seemingly_unique_id(self):
        a = question("X")
        broken = a.replace("<name>", "<name/><name>")
        self.assertEqual(match([a, broken], [a]), "reused_id")
        self.assertEqual(match([a], [broken]), "target_identity")
        self.assertEqual(match([broken], [a]), "source_identity")

    def test_id_conflict_and_reordered_labels(self):
        a = question("01")
        b = a.replace("<idnumber>01", "<idnumber>1")
        self.assertEqual(match([a], [b]), "conflicting_id")
        self.assertEqual(match([a], [question("01", text="new")]), "text_mismatch")
        self.assertEqual(match([a], [question("01", name="new")]), "text_mismatch")
        self.assertEqual(match([a, b], [b, a]), "id")

    def test_name_fallback_needs_unique_type_name_and_equal_text(self):
        a = question("A")
        plain = a.replace("<idnumber>A</idnumber>", "")
        self.assertEqual(match([a], [plain]), "name")
        self.assertEqual(match([plain], [a]), "name")
        self.assertEqual(match([a, a], [plain]), "reused_name")
        self.assertEqual(match([a], [plain, plain]), "reused_name")
        self.assertEqual(match([a], [plain.replace("calculated", "calculatedmulti")]), "unmatched")
        self.assertEqual(match([a], [plain.replace("虚构", "另一")]), "text_mismatch")

    def test_fictional_documents_are_reordered_subsets(self):
        origin, target = [Index(parse(data)) for data in example()]
        self.assertEqual([pair(q, origin, target)[1] for q in target.items], ["id"]*7 + ["unmatched"])
