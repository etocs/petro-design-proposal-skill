"""Tests of the real CLI: safe scaffold, intake, source reuse and release gate."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from docx import Document

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "petro-design-proposal" / "scripts"

class Workflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.bp = self.work / "blueprint.json"
        self.out = self.work / "proposal.docx"

    def run_cmd(self, script, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                              cwd=self.work, capture_output=True, text=True, encoding="utf8",
                              env=dict(os.environ, PYTHONUTF8="1"))

    def write(self, value):
        self.bp.write_text(json.dumps(value, ensure_ascii=False), encoding="utf8")

    def check(self, *args):
        return self.run_cmd("build_docx.py", self.bp, "--check", *args)

    def test_default_is_data_empty_and_not_final(self):
        result = self.run_cmd("fullbook.py", "-o", self.bp)
        self.assertEqual(result.returncode, 0, result.stderr)
        spec = json.loads(self.bp.read_text(encoding="utf8"))
        self.assertEqual(len(spec["chapters"]), 6)
        self.assertEqual(spec["meta"]["document_status"], "draft")
        self.assertTrue(all(fact["value"] is None for fact in spec["data_card"].values()))
        self.assertNotIn("MX区块", json.dumps(spec, ensure_ascii=False))
        check = self.check()
        self.assertEqual(check.returncode, 0, check.stdout)
        self.assertTrue(json.loads(check.stdout)["warnings"])
        self.assertEqual(list(self.work.iterdir()), [self.bp])
        release = self.check("--final")
        self.assertEqual(release.returncode, 1)
        self.assertTrue(json.loads(release.stdout)["errors"])

    def test_single_groups_and_data_card(self):
        supplied = self.work / "facts.json"
        supplied.write_text(json.dumps({
            "well_count": {"value": 7, "status": "verified", "source": "task.pdf p.2"}
        }), encoding="utf8")
        for category in ("reservoir", "drilling", "production", "surface"):
            result = self.run_cmd("fullbook.py", "--category", category,
                                  "--data-card", supplied, "-o", self.bp)
            self.assertEqual(result.returncode, 0, result.stderr)
            spec = json.loads(self.bp.read_text(encoding="utf8"))
            self.assertTrue(spec["meta"]["category"].startswith("单项组"))
            self.assertEqual(spec["data_card"]["well_count"]["value"], 7)
            self.assertEqual(self.check().returncode, 0)

    def test_error_report_and_no_partial_output(self):
        self.write({"meta": {"figdir": "../outside"},
                    "chapters": [{"title": "C", "blocks": [
                        {"type": "table", "key": "k", "header": ["a", "b"],
                         "rows": [[1]], "widths": [0, 1]},
                        {"type": "fig", "key": "f", "path": "missing.png"},
                        {"type": "p", "text": "[[data:unknown]]"},
                    ]}]})
        check = self.check()
        self.assertEqual(check.returncode, 1)
        report = json.loads(check.stdout)
        self.assertGreaterEqual(len(report["errors"]), 5)
        self.assertEqual(list(self.work.iterdir()), [self.bp])
        self.out.write_bytes(b"existing")
        bad = self.run_cmd("build_docx.py", self.bp, "-o", self.out)
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(self.out.read_bytes(), b"existing")

    def test_render_final_with_data_refs_and_h3(self):
        self.write({
            "meta": {"document_status": "final", "title": "最小方案测试"},
            "data_card": {"w": {"label": "井数", "value": 7, "unit": "口",
                                "status": "verified", "source": "task.pdf p.2"}},
            "summary": ["设计井数为 [[data:w]]。"],
            "references": ["task.pdf p.2"],
            "chapters": [{"title": "设计", "sections": [{"title": "参数", "blocks": [
                {"type": "h3", "title": "输入"},
                {"type": "p", "text": "设计井数 [[data:w]]。"},
                {"type": "h3", "title": "输出"},
                {"type": "table", "key": "t", "caption": "数据卡", "source": "task.pdf",
                 "header": ["值", "来源"], "rows": [["[[data:w]]", "[[data:w:source]]"]]},
            ]}]}],
        })
        checked = self.check("--final")
        self.assertEqual(checked.returncode, 0, checked.stdout)
        built = self.run_cmd("build_docx.py", self.bp, "--final", "-o", self.out)
        self.assertEqual(built.returncode, 0, built.stderr)
        doc = Document(self.out)
        self.assertEqual(doc.core_properties.subject, "petro-design-proposal:final")
        headings = [p.text for p in doc.paragraphs if p.style.name == "Heading 3"]
        self.assertEqual(headings, ["1.1.1  输入", "1.1.2  输出"])
        self.assertIn("设计井数 7 口。", [p.text for p in doc.paragraphs])
        self.assertEqual(doc.tables[-1].cell(1, 0).text, "7 口")
        self.assertEqual(doc.tables[-1].cell(1, 1).text, "task.pdf p.2")

    def test_sim_generation_never_allowed_for_final(self):
        self.write({
            "meta": {"document_status": "final", "title": "测试"},
            "summary": ["已核实"], "references": ["资料"],
            "data_card": {"w": {"value": 2, "status": "calculated", "source": "计算表 1"}},
            "chapters": [{"title": "C", "blocks": [
                {"type": "fig", "key": "synthetic", "caption": "合成图", "source": "示例",
                 "params": {"type": "history_match"}}
            ]}]
        })
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("合成示意", result.stdout)

if __name__ == "__main__":
    unittest.main()
