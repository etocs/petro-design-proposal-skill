"""Public-CLI and data provenance tests; use isolated temporary directories."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from docx import Document

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "petro-design-proposal/scripts"
ASSET = ROOT / "petro-design-proposal/assets/blueprint.example.json"
sys.path.insert(0, str(SCRIPTS))
from proposal_workflow import preflight
from render_check import parse_pages


def valid_blueprint():
    return {
        "meta": {"stage": "final", "title": "验证用方案", "category": "综合组", "date": "2026年",
                 "unit": "测试单位", "team_no": "test", "reuse_figs": False},
        "facts": {"wells": {"value": 8, "unit": "口", "status": "given", "source": "测试资料 A 表1"}},
        "summary": ["设计[[fact:wells]]。"], "references": ["测试资料 A（测试夹具）"],
        "chapters": [{"title": "方案", "sections": [{"title": "选择", "blocks": [
            {"type": "h3", "title": "第一个子节"},
            {"type": "p", "text": "安排[[fact:wells]]井，详见[[tab:a]]。"},
            {"type": "table", "key": "a", "caption": "设计井数", "header": ["指标", "值"],
             "rows": [["井数", "[[fact:wells]]"]], "evidence": {"kind": "source", "source": "测试资料 A 表1"}},
            {"type": "h3", "title": "第二个子节"},
            {"type": "p", "text": "参数由数据卡维护。"}]}]}]}


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.source = self.work / "input.json"

    def invoke(self, script, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                              text=True, capture_output=True, cwd=self.work)

    def write(self, spec):
        self.source.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf8")

    def test_all_groups_clean_scaffold(self):
        for group in ("comprehensive", "reservoir", "drilling", "production", "surface"):
            with self.subTest(group=group):
                path = self.work / (group + ".json")
                res = self.invoke("fullbook.py", "--group", group, "--title", "真实题目待填写", "-o", path)
                self.assertEqual(res.returncode, 0, res.stderr)
                bp = json.loads(path.read_text(encoding="utf8"))
                self.assertEqual(bp["meta"]["stage"], "draft")
                self.assertTrue(all(v["value"] is None for v in bp["facts"].values()))
                self.assertNotIn("MX区块", path.read_text(encoding="utf8"))
                report = self.invoke("build_docx.py", path, "--preflight")
                self.assertEqual(report.returncode, 0, report.stdout + report.stderr)
                parsed = json.loads(report.stdout)
                self.assertGreater(parsed["facts"]["missing"], 0)
                self.assertEqual(parsed["counts"]["figures"], 0)
                self.assertNotEqual(self.invoke("fullbook.py", "--group", group, "-o", path).returncode, 0)
        self.assertFalse((self.work / "figs").exists())

    def test_final_fact_consistency_and_sources(self):
        self.write(valid_blueprint())
        pre = self.invoke("build_docx.py", self.source, "--preflight", "--final")
        self.assertEqual(pre.returncode, 0, pre.stdout + pre.stderr)
        self.assertEqual(list(self.work.iterdir()), [self.source])
        path = self.work / "out.docx"
        result = self.invoke("build_docx.py", self.source, "--final", "-o", path)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        doc = Document(path)
        text = [p.text for p in doc.paragraphs]
        self.assertIn("安排8 口井，详见表1.1。", text)
        self.assertIn("1.1.1  第一个子节", text)
        self.assertIn("1.1.2  第二个子节", text)
        self.assertTrue(any("测试资料 A 表1" in t for t in text))
        self.assertEqual(doc.tables[-1].cell(1, 1).text, "8 口")
        old = path.read_bytes()
        self.assertNotEqual(self.invoke("build_docx.py", self.source, "--final", "-o", path).returncode, 0)
        self.assertEqual(path.read_bytes(), old)

    def test_multiple_invalid_blocks_fail_before_writing(self):
        bp = valid_blueprint()
        blocks = bp["chapters"][0]["sections"][0]["blocks"]
        blocks[2]["rows"].append([1])
        blocks.append({"type": "fig", "key": "bad", "caption": "缺图", "path": "missing.png"})
        blocks.append({"type": "fig", "key": "bad2", "caption": "缺参数", "params": {"type": "relative_perm", "oops": 1}})
        blocks.append({"type": "p", "text": "[[fact:unknown]] [[eq:nope]]"})
        self.write(bp)
        r = self.invoke("build_docx.py", self.source, "--preflight", "--final")
        self.assertEqual(r.returncode, 1)
        paths = [x["path"] for x in json.loads(r.stdout)["errors"]]
        for expected in ("rows[1]", ".path", ".params.oops", ".text"):
            self.assertTrue(any(expected in p for p in paths), paths)
        r = self.invoke("build_docx.py", self.source, "--final", "-o", self.work / "bad.docx")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(list(self.work.iterdir()), [self.source])

    def test_typed_values_demonstrations_and_assumptions(self):
        bp = valid_blueprint()
        bp["facts"]["wells"].update(value=8, status="assumed", basis="仅用于测试")
        blocks = bp["chapters"][0]["sections"][0]["blocks"]
        blocks.append({"type": "fig", "key": "f", "caption": "测试图", "params": {"type": "microseismic", "events": {"$fact": "wells"}},
                       "evidence": {"kind": "source", "source": "测试"}})
        compiled, report = preflight(bp, self.work, final=True)
        self.assertEqual(compiled["chapters"][0]["sections"][0]["blocks"][-1]["params"]["events"], 8)
        self.assertIn("假设", compiled["summary"][0])
        self.assertTrue(any("simkit" in x["message"] for x in report["errors"]))
        blocks[-1]["evidence"]["kind"] = "schematic"
        blocks[-1]["caption"] = "微地震示意图"
        _, report = preflight(bp, self.work, final=True)
        self.assertEqual(report["errors"], [])
        self.assertIn("[[fact:wells]]", bp["summary"][0])

    def test_example_not_final(self):
        r = self.invoke("build_docx.py", ASSET, "--preflight", "--final")
        self.assertEqual(r.returncode, 1)
        self.assertTrue(any(x["path"] == "$.meta.stage" for x in json.loads(r.stdout)["errors"]))

    def test_page_selection(self):
        self.assertEqual(parse_pages("1-3,2,8", 8), [1, 2, 3, 8])
        for bad in ("0", "5-2", "x", "1,", "9"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_pages(bad, 8)

    def test_invalid_types_are_reported(self):
        bp = valid_blueprint()
        bp["facts"]["wells"]["status"] = []
        bp["chapters"][0]["sections"][0]["blocks"].append({"type": {}})
        _, report = preflight(bp, self.work, final=True)
        self.assertGreaterEqual(len(report["errors"]), 2)


if __name__ == "__main__":
    unittest.main()
