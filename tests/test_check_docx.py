import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from docx import Document


CHECK = Path(__file__).resolve().parents[1] / "petro-design-proposal/scripts/check_docx.py"


class CheckDocxTest(unittest.TestCase):
    def inspect(self, paragraphs, *flags):
        with tempfile.TemporaryDirectory() as tmp:
            doc = Document()
            for text, style in paragraphs:
                doc.add_paragraph(text, style=style)
            path = Path(tmp) / "方案.docx"
            doc.save(path)
            return subprocess.run([sys.executable, "-X", "utf8", str(CHECK), str(path), *flags],
                                  encoding="utf-8", capture_output=True)

    def test_duplicate_numbers_include_mixed_separators(self):
        result = self.inspect([("图1.1  首图", "Caption"), ("图1-1  另一图", "Caption"),
                               ("表A.1  附表", None), ("表A.1  附表", None)], "--json")
        self.assertEqual(result.returncode, 1, result.stderr)
        qa = json.loads(result.stdout)
        self.assertEqual(qa["counts"]["ERROR"], 2)
        self.assertEqual(sum("重复编号" in item["message"] for item in qa["items"]), 2)

    def test_sentence_at_paragraph_start_does_not_define_its_own_caption(self):
        result = self.inspect([("图1.1显示数据，另见表1-1。", None)], "--json")
        self.assertEqual(result.returncode, 1, result.stderr)
        qa = json.loads(result.stdout)
        self.assertEqual([item["where"] for item in qa["items"]], ["引用", "引用"])

    def test_text_output_and_valid_reference(self):
        result = self.inspect([("表1.1  参数", "Caption"), ("表1-1给出参数。", None)])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("汇总: ERROR 0", result.stdout)
