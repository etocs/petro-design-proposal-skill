"""Public CLI tests: scope, provenance, draft and strict submission."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from docx import Document

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "petro-design-proposal/scripts"
GENERATOR = SCRIPTS / "fullbook.py"
BUILDER = SCRIPTS / "build_docx.py"


class ProjectWorkflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.bp = self.work / "blueprint.json"
        self.doc = self.work / "output.docx"

    def run_gen(self, *args):
        return subprocess.run([sys.executable, str(GENERATOR), "-o", str(self.bp), *args],
                              capture_output=True, text=True, cwd=self.work)

    def run_build(self, *args):
        return subprocess.run([sys.executable, str(BUILDER), str(self.bp), *args],
                              capture_output=True, text=True, cwd=self.work)

    def load(self):
        return json.loads(self.bp.read_text(encoding="utf8"))

    def write(self, spec):
        self.bp.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf8")

    def test_all_group_skeletons_without_example_data(self):
        for group in ("comprehensive", "reservoir", "drilling", "production", "surface"):
            with self.subTest(group=group):
                result = self.run_gen("--force", "--group", group, "--title", "测试草稿")
                self.assertEqual(result.returncode, 0, result.stderr)
                spec = self.load()
                self.assertEqual(spec["meta"]["group"], group)
                self.assertEqual(spec["meta"]["mode"], "project")
                self.assertNotIn("MX区块", self.bp.read_text(encoding="utf8"))
                self.assertTrue(spec["chapters"])
                self.assertTrue(all(x["status"] == "pending" and not x["blocks"]
                                    for c in spec["chapters"] for x in c["sections"]))
                self.assertTrue(all(x["status"] == "missing" and x["value"] is None
                                    for x in spec["data"].values()))

    def test_generator_refuses_overwrite(self):
        self.bp.write_text("keep user edits", encoding="utf8")
        self.assertNotEqual(self.run_gen().returncode, 0)
        self.assertEqual(self.bp.read_text(encoding="utf8"), "keep user edits")

    def test_card_import_provenance_required(self):
        card = self.work / "card.json"
        card.write_text(json.dumps({"well_count": {"label": "井数", "unit": "口",
                                                    "status": "provided", "value": 3, "source": ""}}),
                        encoding="utf8")
        result = self.run_gen("--data-card", str(card))
        self.assertEqual(result.returncode, 1)
        self.assertIn("well_count.source", result.stderr)
        self.assertFalse(self.bp.exists())

    def test_draft_no_fake_completion(self):
        self.assertEqual(self.run_gen("--group", "reservoir").returncode, 0)
        check = self.run_build("--validate")
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
        self.assertTrue(json.loads(check.stdout)["warnings"])
        self.assertEqual(list(self.work.iterdir()), [self.bp])
        strict = self.run_build("--submission", "--validate")
        self.assertEqual(strict.returncode, 1)
        self.assertTrue(json.loads(strict.stdout)["errors"])
        reject = self.run_build("--submission", "-o", str(self.doc))
        self.assertEqual(reject.returncode, 1)
        self.assertFalse(self.doc.exists())
        self.assertEqual(self.run_build("-o", str(self.doc)).returncode, 0)
        doc = Document(self.doc)
        content = "\n".join(p.text for p in doc.paragraphs)
        self.assertIn("草稿｜待审核", content)
        self.assertNotIn("本参赛作品由团队成员独立完成", content)
        self.assertFalse((self.work / "figs").exists())

    def complete_fixture(self):
        self.assertEqual(self.run_gen("--group", "reservoir", "--title", "测试报告").returncode, 0)
        spec = self.load()
        for item in spec["data"].values():
            item.update({"status": "not_applicable", "reason": "单元测试仅演示一个接口"})
        spec["data"]["well_count"] = {"label": "井数", "unit": "口", "status": "provided",
                                       "value": 3, "source": "测试数据清单 A1"}
        spec["data"]["case_values"] = {"label": "例值", "unit": "m",
                                         "status": "provided", "value": [10, 12], "source": "测试数据清单 A2"}
        spec["summary"] = ["测试用报告。"]
        spec["chapters"] = [{"title": "测试章节", "sections": [{"title": "资料结论",
                              "status": "ready", "blocks": [
                                  {"type": "p", "text": "井数为[[data:well_count]]；参见[[tab:info]]。"},
                                  {"type": "table", "key": "info", "caption": "井数",
                                   "header": ["指标", "值"], "rows": [["井数", "[[data:well_count]]"]],
                                   "source": "测试数据清单 A1"}]}]}]
        return spec

    def test_submission_reuses_one_metric_and_checks_source(self):
        spec = self.complete_fixture()
        self.write(spec)
        check = self.run_build("--validate", "--submission")
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
        result = self.run_build("--submission", "-o", str(self.doc))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        doc = Document(self.doc)
        ps = "\n".join(p.text for p in doc.paragraphs)
        self.assertIn("井数为3 口；参见表1.1。", ps)
        self.assertIn("来源：测试数据清单 A1", ps)
        self.assertNotIn("草稿｜待审核", ps)
        self.assertEqual(doc.tables[1].cell(1, 1).text, "3 口")
        # The audit appendix should be populated from the same source.
        self.assertIn("3 口", "\n".join(c.text for row in doc.tables[-1].rows for c in row.cells))

    def test_raw_metric_array_drives_real_chart(self):
        spec = self.complete_fixture()
        b = spec["chapters"][0]["sections"][0]["blocks"]
        b.append({"type": "fig", "key": "testfig", "caption": "Test fixture",
                  "source": "测试数据清单 A2", "params": {
                      "type": "bar_compare", "categories": ["A", "B"],
                      "series": {"value": {"$metric": "case_values"}}, "ylabel": "m"}})
        self.write(spec)
        result = self.run_build("--validate", "--submission")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.work / "figs").exists())
        result = self.run_build("--submission", "-o", str(self.doc))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.work / "figs/testfig.png").stat().st_size > 1000)
        self.assertEqual(len(Document(self.doc).inline_shapes), 1)

    def test_preflight_collects_multiple_errors_before_writes(self):
        spec = self.complete_fixture()
        bs = spec["chapters"][0]["sections"][0]["blocks"]
        bs[0]["text"] = "未知数据 [[data:absent]]"
        bs[1]["rows"] = [["列数不匹配"]]
        bs[1].pop("source")
        bs.append({"type": "fig", "key":"bad","caption":"不存在的图片","path":"no.png"})
        bs.append({"type": "fig", "key":"invalidtype", "caption":"未知图型", "params":{"type":"bogus"}})
        self.write(spec)
        res = self.run_build("--validate", "--submission")
        self.assertEqual(res.returncode, 1, res.stderr)
        errors = "\n".join(json.loads(res.stdout)["errors"])
        for clue in ("未定义的数据引用", "列数与表头不符", "图表来源", "图片文件不存在", "未实现的图型"):
            self.assertIn(clue, errors)
        self.assertFalse(self.doc.exists())
        self.assertFalse((self.work / "figs").exists())

    def test_preflight_checks_plot_signature_and_lengths(self):
        spec = self.complete_fixture()
        spec["chapters"][0]["sections"][0]["blocks"].append({
            "type": "fig", "key": "invalid", "caption": "Test",
            "source": "测试", "params": {"type": "crossplot", "x": [1,2], "y": [3],
                                        "xlabel": "x", "extra": 1}})
        self.write(spec)
        res = self.run_build("--validate", "--submission")
        self.assertEqual(res.returncode, 1)
        for clue in ("缺少绘图必需参数", "图型不支持该参数", "长度应与 x 一致"):
            self.assertIn(clue, res.stdout)

    def test_calculation_chain_rejects_cycles(self):
        spec = self.complete_fixture()
        spec["data"]["a"] = {"label":"A","unit":"m","status":"calculated","source":"计算记录",
                              "method":"测试方法","inputs":["b"],"value":1}
        spec["data"]["b"] = {"label":"B","unit":"m","status":"calculated","source":"计算记录",
                              "method":"测试方法","inputs":["a"],"value":1}
        self.write(spec)
        res = self.run_build("--validate", "--submission")
        self.assertEqual(res.returncode, 1)
        self.assertIn("计算依赖循环", res.stdout)

    def test_demo_rejected_for_submission_and_marked(self):
        self.assertEqual(self.run_gen("--demo").returncode, 0)
        self.assertEqual(self.load()["meta"]["mode"], "demo")
        res = self.run_build("--validate", "--submission")
        self.assertEqual(res.returncode, 1)
        self.assertIn("演示/旧蓝图应迁移", res.stdout)

    def test_project_simulation_style_figure_not_submission_evidence(self):
        spec = self.complete_fixture()
        spec["chapters"][0]["sections"][0]["blocks"].append({
            "type": "fig", "key": "sim", "caption": "真实试验不应使用默认模拟图",
            "source": "测试", "params": {"type":"reservoir_model_3d"}})
        self.write(spec)
        res = self.run_build("--validate", "--submission")
        self.assertEqual(res.returncode, 1)
        self.assertIn("演示模拟场", res.stdout)


if __name__ == "__main__":
    unittest.main()
