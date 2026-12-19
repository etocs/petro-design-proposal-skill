"""End-to-end tests for the public CLI; figures are not needed."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from docx import Document

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "petro-design-proposal/scripts/build_docx.py"
EXAMPLE = ROOT / "petro-design-proposal/assets/blueprint.example.json"


class References(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.bp = self.work / "blueprint.json"

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(CLI), str(self.bp), *args],
                              capture_output=True, text=True, cwd=self.work)

    def write(self, spec):
        self.bp.write_text(json.dumps(spec), encoding="utf8")

    def test_example_no_side_effects(self):
        self.bp.write_bytes(EXAMPLE.read_bytes())
        res = self.run_cli("--check-refs")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertTrue(json.loads(res.stdout)["references"])
        self.assertEqual(list(self.work.iterdir()), [self.bp])

    def test_forward_refs_appendix_and_render(self):
        self.write({"chapters": [{"title": "C", "sections": [{"title": "S", "blocks": [
            {"type": "p", "text": "参见[[eq:k]]、[[tab:k]]。"}]}],
            "blocks": [{"type": "table", "key": "k", "caption": "与[[eq:k]]对应",
                        "header": ["结果"], "rows": [["[[eq:k]]"]]}]}],
            "appendix": [{"letter": "B", "title": "附录B",
                          "blocks": [{"type": "eq", "key": "k", "text": "X=Y"}]}]})
        check = self.run_cli("--check-refs")
        self.assertEqual(check.returncode, 0, check.stdout)
        report = json.loads(check.stdout)
        self.assertEqual([item["uses"] for item in report["targets"]], [1, 3])
        self.assertEqual(report["references"], 4)
        out = self.work / "OK.docx"
        render = self.run_cli("-o", str(out))
        self.assertEqual(render.returncode, 0, render.stderr)
        doc = Document(out)
        paragraphs = [p.text for p in doc.paragraphs]
        self.assertIn("参见(B-1)、表1.1。", paragraphs)
        self.assertIn("表1.1  与(B-1)对应", paragraphs)
        self.assertEqual(doc.tables[-1].cell(1, 0).text, "(B-1)")

    def test_problems_are_collected(self):
        self.write({"chapters": [{"blocks": [{"type": "table", "key": "dup"},
            {"type": "table", "key": "dup"}, {"type": "fig", "key": "not valid"},
            {"type": "quote", "text": "[[eq:dup]] 和 [[fig:不完整"}]}]})
        res = self.run_cli("--check-refs")
        self.assertEqual(res.returncode, 1)
        errors = json.loads(res.stdout)["errors"]
        self.assertEqual(len(errors), 4)
        self.assertTrue(all("$.chapters[0].blocks[" in x for x in errors))

    def test_bad_json(self):
        self.bp.write_text("{")
        res = self.run_cli("--check-refs")
        self.assertEqual(res.returncode, 2)
        self.assertTrue(json.loads(res.stdout)["errors"])
