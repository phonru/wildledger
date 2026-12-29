"""Run a rebuilt zipapp from a clean directory without relying on the source tree."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
from unittest import TestCase
from zipfile import ZipFile

from build import build
from wildledger.demo import document, question, series


class ProgramTest(TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.program = cls.root / "核数页.pyz"
        build(cls.program)

    def program_run(self, *args, code=1):
        completed = subprocess.run([sys.executable, "-I", "-B", str(self.program), *map(str, args)],
                                   cwd=self.root, capture_output=True, timeout=15)
        self.assertEqual(completed.returncode, code, completed.stderr)
        self.assertNotIn(b"Traceback", completed.stderr)
        return (completed.stdout + completed.stderr).decode("utf-8")

    def test_repeat_build_and_demo_formats(self):
        alt = self.root / "second.pyz"
        build(alt)
        self.assertEqual(alt.read_bytes(), self.program.read_bytes())
        with ZipFile(self.program) as archive:
            self.assertIsNone(archive.testzip())
            self.assertIn("wildledger/viewer.js", archive.namelist())
        text = self.program_run("--demo")
        self.assertIn("待核实 2", text)
        json_result = json.loads(self.program_run("--demo", "--format", "json"))
        self.assertTrue(json_result["demo"])
        page = self.program_run("--demo", "--format", "html")
        self.assertIn("Content-Security-Policy", page)
        self.assertNotIn("~DATA~", page)
        self.assertNotIn("~SCRIPT~", page)

    def test_new_output_and_read_only_inputs(self):
        first, second = self.root / "参照 1.xml", self.root / "待查 2.xml"
        data = document(question("secret-title", series("secret-variable", [(1, "secret-value")])))
        first.write_bytes(data)
        second.write_bytes(data)
        for ext in ("json", "html", "txt"):
            new = self.root / ("result." + ext)
            self.program_run(first, second, "-o", new, code=0)
            output = new.read_bytes()
            self.assertNotIn(b"secret", output)
            self.assertNotIn(first.name.encode(), output)
            self.assertTrue(output)
            self.assertIn("未覆盖", self.program_run("--demo", "-o", new, code=2))
            self.assertEqual(new.read_bytes(), output)
        self.assertEqual(first.read_bytes(), data)
        self.assertEqual(second.read_bytes(), data)

    def test_argument_conflicts_and_bad_inputs(self):
        bad = self.root / "do-not-reveal.xml"
        bad.write_bytes(b"<quiz><do-not-reveal")
        for args in ([], ["--demo", bad], [bad, bad], ["--demo", "-o", "demo.xml"],
                     ["--demo", "-o", "a.txt", "--format", "html"], ["--demo", "--do-not-reveal"],
                     [bad, "missing.xml"], ["do-not-reveal", bad], ["--demo", "-o", "missing/test.html"]):
            with self.subTest(args=args):
                self.assertNotIn("do-not-reveal", self.program_run(*args, code=2))

    def test_alias_to_same_input_is_rejected(self):
        a, b = self.root / "first.xml", self.root / "hardlink.xml"
        a.write_bytes(document(question("note")))
        self.assertIn("同一文件", self.program_run(a, a.name, code=2))
        try:
            os.link(a, b)
        except OSError:
            # Some restricted filesystems permit relative paths but not new links.
            self.assertIn("同一文件", self.program_run(a, self.root / ".." / self.root.name / a.name, code=2))
        else:
            self.assertIn("同一文件", self.program_run(a, b, code=2))

    def test_unrecognized_question_set_requires_review(self):
        a, b = self.root / "one.xml", self.root / "two.xml"
        a.write_bytes(document(question("note")))
        b.write_bytes(document('<question type="essay"/>'))
        self.assertIn("没有支持的计算题", self.program_run(a, b))
