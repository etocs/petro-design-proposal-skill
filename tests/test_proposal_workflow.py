"""Exercise actual public project CLI and preserve legacy refs tests."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from docx import Document

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "petro-design-proposal/scripts/proposal.py"
FULLBOOK = ROOT / "petro-design-proposal/scripts/fullbook.py"


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root / "project"

    def cli(self, *args, script=CLI):
        return subprocess.run([sys.executable, str(script), *map(str, args)],
                              capture_output=True, text=True, encoding="utf-8", cwd=self.root)

    def init(self, profile="surface"):
        res = self.cli("init", self.project, "--profile", profile, "--title", "测试项目")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def read(self, file):
        return json.loads((self.project / file).read_text(encoding="utf-8"))

    def save(self, file, obj):
        (self.project / file).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")

    def fully_filled(self):
        """A synthetic UAT fixture: test gate wiring, not a valid petroleum design."""
        self.init()
        card = self.read("data_card.json")
        for fact in card["parameters"]:
            fact.update(status="supplied", value=1, source="测试夹具（非赛题资料）")
        self.save("data_card.json", card)
        blueprint = self.read("blueprint.json")
        blueprint["meta"].update(competition="测试", date="测试日期")
        blueprint["summary"] = ["测试简介。"]
        blueprint["references"] = ["测试来源"]
        blueprint["appendix"] = []
        blueprint["chapters"] = [{"title": "测试", "sections": [{"title": "接口",
            "blocks": [{"type": "p", "text": "设施规模采用 [[data:production_target]]。"},
                       {"type": "table", "key": "kpi", "caption": "规模", "header": ["项目", "量"],
                        "rows": [["产量", "[[value:production_target]]"]], "evidence": ["production_target"]},
                       {"type": "p", "text": "参见[[tab:kpi]]。"}]}]}]
        self.save("blueprint.json", blueprint)
        return blueprint

    def test_init_all_profiles_and_no_overwrite(self):
        for i, profile in enumerate(("comprehensive", "reservoir", "drilling", "production", "surface")):
            self.project = self.root / str(i)
            self.init(profile)
            card = self.read("data_card.json")
            self.assertEqual(card["profile"], profile)
            self.assertTrue(all(row["status"] == "missing" and row["value"] is None for row in card["parameters"]))
            spec = self.read("blueprint.json")
            self.assertEqual(spec["meta"]["title"], "测试项目")
            self.assertNotIn("MX区块", json.dumps(spec, ensure_ascii=False))
            res = self.cli("init", self.project, "--title", "不要覆盖")
            self.assertEqual(res.returncode, 2)
            self.assertEqual(spec, self.read("blueprint.json"))

    def test_draft_and_submission_gate(self):
        self.init()
        draft = self.cli("validate", self.project)
        self.assertEqual(draft.returncode, 0, draft.stdout + draft.stderr)
        self.assertTrue(json.loads(draft.stdout)["warnings"])
        strict = self.cli("build", self.project, "--mode", "submission")
        self.assertEqual(strict.returncode, 1)
        self.assertFalse((self.project / "output").exists())
        self.assertIn("缺失", strict.stdout)

    def test_compile_and_build_e2e(self):
        self.fully_filled()
        check = self.cli("validate", self.project, "--mode", "submission")
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
        self.assertIn("production_target", json.loads(check.stdout)["used_parameters"])
        build = self.cli("build", self.project, "--mode", "submission")
        self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
        out = self.project / "output"
        result = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(result["ready_for_submission"])
        self.assertEqual(result["checks"], {"check_docx.py": 0, "check_style.py": 0})
        doc = Document(out / result["document"])
        self.assertTrue(any("设施规模采用 1 m³/d" in p.text for p in doc.paragraphs))
        self.assertTrue(any("待人工审校" in p.text for p in doc.paragraphs))
        self.assertEqual(doc.tables[-1].cell(1, 1).text, "1")
        before = (out / result["document"]).read_bytes()
        duplicate = self.cli("build", self.project, "--mode", "submission")
        self.assertEqual(duplicate.returncode, 2)
        self.assertEqual(before, (out / result["document"]).read_bytes())

    def test_structure_and_figure_errors(self):
        spec = self.fully_filled()
        blocks = spec["chapters"][0]["sections"][0]["blocks"]
        blocks += [{"type": "table", "key": "bad", "caption": "坏表", "header": ["a", "b"], "rows": [[1]]},
                   {"type": "fig", "key": "badfig", "caption": "坏图", "path": "../x.png"},
                   {"type": "fig", "key": "badparams", "caption": "坏参数", "params": {"type": "crossplot", "typo": 2}},
                   {"type": "p", "text": "[[data:unknown]]"}]
        self.save("blueprint.json", spec)
        result = self.cli("validate", self.project)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        problems = result.stdout
        self.assertIn("列", problems)
        self.assertIn("越出", problems)
        self.assertIn("数据键", problems)
        self.assertIn("missing a required argument", problems)

    def test_reject_synthetic_figures_in_submission(self):
        spec = self.fully_filled()
        spec["chapters"][0]["blocks"] = [{"type": "fig", "key": "model", "caption": "演示",
            "source": "测试夹具", "params": {"type": "pressure_field"}}]
        self.save("blueprint.json", spec)
        self.assertEqual(self.cli("validate", self.project).returncode, 0)
        result = self.cli("validate", self.project, "--mode", "submission")
        self.assertEqual(result.returncode, 1)
        self.assertIn("simkit", result.stdout)

    def test_duplicate_json_key_is_error(self):
        self.init()
        (self.project / "data_card.json").write_text('{"profile":"surface","profile":"reservoir"}', encoding="utf-8")
        result = self.cli("validate", self.project)
        self.assertEqual(result.returncode, 2)
        self.assertIn("重复 JSON 字段", result.stderr)

    def test_legacy_fullbook_outline_never_defaults_to_demo(self):
        out = self.root / "outline.json"
        run = self.cli("-o", out, script=FULLBOOK)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        content = out.read_text(encoding="utf-8")
        self.assertIn("待补充", content)
        self.assertNotIn("MX区块", content)
        self.assertNotIn("128", content)
        self.assertFalse(json.loads(content)["meta"].get("demo", False))


if __name__ == "__main__":
    unittest.main()
