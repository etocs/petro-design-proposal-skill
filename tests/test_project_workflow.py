"""Verify the user-facing project CLI without requiring proprietary software."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from docx import Document

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "petro-design-proposal" / "scripts" / "project.py"
DEMO = CLI.with_name("fullbook.py")


class Projects(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "case"

    def cli(self, *args):
        return subprocess.run([sys.executable, str(CLI), *map(str, args)],
                              capture_output=True, text=True)

    def init(self, category="comprehensive"):
        result = self.cli("init", self.root, "--category", category, "--title", "测试项目")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def read(self, name):
        return json.loads((self.root / name).read_text(encoding="utf8"))

    def write(self, name, value):
        (self.root / name).write_text(json.dumps(value, ensure_ascii=False), encoding="utf8")

    def test_all_categories_and_no_example_numbers(self):
        for category in ("comprehensive", "reservoir", "drilling", "production", "surface"):
            with self.subTest(category=category):
                self.root = self.root.parent / category
                self.init(category)
                card = self.read("data-card.json")
                self.assertTrue(card["facts"])
                self.assertTrue(all(f["value"] is None and f["status"] == "missing" for f in card["facts"].values()))
                blue = self.read("blueprint.json")
                self.assertTrue(blue["chapters"])
                self.assertTrue(all(not s["blocks"] for c in blue["chapters"] for s in c["sections"]))
                self.assertNotIn("MX区块", json.dumps(blue, ensure_ascii=False))

    def test_no_overwrite_and_validation_has_no_mutation(self):
        self.init()
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        res = self.cli("validate", self.root)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertTrue(json.loads(res.stdout)["warnings"])
        self.assertEqual(self.cli("init", self.root, "--category", "surface", "--title", "覆盖").returncode, 2)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})

    def test_strict_rejects_empty_and_draft_marked(self):
        self.init()
        res = self.cli("build", self.root)
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        self.assertFalse((self.root / "proposal.docx").exists())
        # A draft must be useful even before any project facts arrive.
        draft = self.cli("build", self.root, "--draft")
        self.assertEqual(draft.returncode, 0, draft.stdout + draft.stderr)
        document = Document(self.root / "draft.docx")
        text = "\n".join(p.text for p in document.paragraphs)
        self.assertIn("【草稿·未经工程核验】", text)
        self.assertIn("不得直接提交", text)
        self.assertNotIn("本参赛作品由团队成员独立完成", text)
        report = self.read("draft.qa.json")
        self.assertEqual(report["preflight"]["mode"], "draft")
        self.assertIn("check_docx", report["automated_checks"])

    def make_small_case(self):
        """A miniature artificial fixture, not a real project design."""
        self.root.mkdir()
        self.write("data-card.json", {"schema_version": 1, "facts": {
            "count": {"label": "井数", "value": 2, "unit": "口", "status": "provided",
                      "source": "测试夹具表1", "required": True},
            "cost": {"label": "投资", "value": 20, "unit": "万元", "status": "assumed",
                     "source": "测试夹具表2", "basis": "仅用于流程测试", "required": True},
        }})
        self.write("blueprint.json", {
            "meta": {"title": "测试夹具（非工程真值）", "category": "单项组 · 地面工程"},
            "summary": ["井数为 [[fact:count]]。"],
            "chapters": [{"title": "设计", "sections": [{"title": "接口", "blocks": [
                {"type": "h3", "title": "输入"},
                {"type": "p", "text": "井数 [[fact:count]]，投资 [[fact:cost]]；详见 [[tab:kpi]]。"},
                {"type": "table", "key": "kpi", "caption": "输入", "source": "测试夹具",
                 "header": ["参数", "数值"], "rows": [["井数", "[[fact:count]]"]]},
                {"type": "h3", "title": "输出"},
                {"type": "p", "text": "输出约束与测试输入一致。"},
            ]}]}],
            "references": ["测试夹具，不是外部标准"],
        })

    def test_strict_build_resolves_fact_and_ref(self):
        self.make_small_case()
        before = (self.root / "blueprint.json").read_bytes()
        valid = self.cli("validate", self.root, "--strict")
        self.assertEqual(valid.returncode, 0, valid.stdout + valid.stderr)
        self.assertEqual(json.loads(valid.stdout)["facts_used"], ["cost", "count"])
        build = self.cli("build", self.root)
        self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
        doc = Document(self.root / "proposal.docx")
        txt = "\n".join(p.text for p in doc.paragraphs)
        self.assertIn("井数 2 口，投资 20 万元（假设）；详见 表1.1。", txt)
        self.assertIn("1.1.1  输入", txt)
        self.assertIn("1.1.2  输出", txt)
        self.assertEqual(doc.tables[-1].cell(1, 1).text, "2 口")
        self.assertEqual(before, (self.root / "blueprint.json").read_bytes())
        self.assertTrue(self.read("proposal.qa.json")["document_released"])
        self.assertEqual(self.cli("build", self.root).returncode, 2)

    def test_detect_invalid_reference_and_ragged_table(self):
        self.make_small_case()
        blue = self.read("blueprint.json")
        blocks = blue["chapters"][0]["sections"][0]["blocks"]
        blocks[1]["text"] += "[[fact:unknown]][[fig:missing]]"
        blocks[2]["rows"].append(["ragged"])
        self.write("blueprint.json", blue)
        res = self.cli("validate", self.root, "--strict")
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        report = json.loads(res.stdout)
        self.assertTrue(any("未知事实" in e["message"] for e in report["errors"]))
        self.assertTrue(any("未定义交叉引用" in e["message"] for e in report["errors"]))
        self.assertTrue(any(".rows[1]" in e["path"] for e in report["errors"]))

    def test_synthetic_figure_must_be_schematic_and_no_unsupported_param(self):
        self.make_small_case()
        blue = self.read("blueprint.json")
        blocks = blue["chapters"][0]["sections"][0]["blocks"]
        blocks.append({"type": "fig", "key": "demo", "caption": "合成图", "source": "测试数据",
                       "origin": "calculated", "params": {"type": "history_match", "typo": True}})
        self.write("blueprint.json", blue)
        res = self.cli("validate", self.root, "--strict")
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        errors = json.loads(res.stdout)["errors"]
        self.assertTrue(any("simkit" in e["message"] for e in errors))
        self.assertTrue(any("不支持此参数" in e["message"] for e in errors))
        blocks[-1] = {"type": "fig", "key": "demo", "caption": "文件图", "source": "素材",
                      "origin": "observed", "path": "../private.png"}
        self.write("blueprint.json", blue)
        escaped = self.cli("validate", self.root, "--strict")
        self.assertEqual(escaped.returncode, 1)
        self.assertIn("路径必须位于项目目录内", escaped.stdout)

    def test_numeric_fact_drives_generated_figure(self):
        self.make_small_case()
        blue = self.read("blueprint.json")
        blue["chapters"][0]["sections"][0]["blocks"].append({
            "type": "fig", "key": "chart", "caption": "输入数量", "source": "测试夹具数据卡",
            "origin": "observed", "params": {"type": "bar_compare", "categories": ["A"],
                "series": {"Count": ["[[value:count]]"]}, "ylabel": "Count"}})
        self.write("blueprint.json", blue)
        check = self.cli("validate", self.root, "--strict")
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
        build = self.cli("build", self.root)
        self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
        self.assertTrue((self.root / "figs" / "chart.png").is_file())
        self.assertEqual(len(Document(self.root / "proposal.docx").inline_shapes), 1)

    def test_legacy_fullbook_requires_demo_flag(self):
        path = self.root.parent / "demo.json"
        denied = subprocess.run([sys.executable, str(DEMO), "-o", str(path)], capture_output=True, text=True)
        self.assertEqual(denied.returncode, 2)
        self.assertFalse(path.exists())
        permitted = subprocess.run([sys.executable, str(DEMO), "--demo", "-o", str(path)],
                                   capture_output=True, text=True)
        self.assertEqual(permitted.returncode, 0, permitted.stderr)
        data = json.loads(path.read_text(encoding="utf8"))
        self.assertTrue(data["meta"]["demo"])
        self.assertIn("合成演示", data["meta"]["title"])


if __name__ == "__main__":
    unittest.main()
