"""Public entry-point and provenance regression tests."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from docx import Document

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "petro-design-proposal" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from blueprint_workflow import GROUPS, prepare, scaffold


def project():
    """Fictional test fixture, deliberately not a field engineering example."""
    return {
        "meta": {"mode": "project", "title": "接口资料测试", "competition": "测试",
                 "category": "单项组", "figdir": "figs"},
        "summary": ["本例仅用于软件验证。"], "summary_sources": ["input"],
        "sources": {"input": {"title": "测试输入", "locator": "fixture.csv:2"}},
        "parameters": {"well_count": {"value": 2, "unit": "口", "status": "confirmed", "source": "input"}},
        "chapters": [{"title": "测试章", "sections": [{"title": "记录", "sources": ["input"], "blocks": [
            {"type": "h3", "title": "一级小标题"},
            {"type": "p", "text": "清点数量 {{param:well_count}}。参见[[tab:data]]。"},
            {"type": "h3", "title": "二级小标题"},
            {"type": "table", "key": "data", "caption": "数据卡", "header": ["数量"],
             "rows": [["{{value:well_count}}"]]},
        ]}]}],
    }


class Workflow(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.work = Path(d.name)
        self.path = self.work / "blueprint.json"

    def cli(self, script, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                              capture_output=True, text=True, cwd=self.work)

    def write(self, spec):
        self.path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf8")

    def test_scaffold_all_groups(self):
        for kind, name in GROUPS.items():
            spec = scaffold(kind)
            self.assertEqual(spec["meta"]["category"], name)
            self.assertTrue(all(v["value"] is None for v in spec["parameters"].values()))
            self.assertTrue(all(not s["blocks"] for c in spec["chapters"] for s in c["sections"]))
            _, draft = prepare(spec, self.work)
            _, release = prepare(spec, self.work, release=True)
            self.assertFalse(draft["errors"])
            self.assertTrue(release["errors"])

    def test_fullbook_default_and_explicit_demo_dont_overwrite(self):
        res = self.cli("fullbook.py", "--group", "surface", "-o", self.path)
        self.assertEqual(res.returncode, 0, res.stderr)
        spec = json.loads(self.path.read_text(encoding="utf8"))
        self.assertEqual(spec["meta"]["mode"], "project")
        self.assertEqual(spec["meta"]["category"], GROUPS["surface"])
        self.assertNotIn("MX区块", self.path.read_text(encoding="utf8"))
        denied = self.cli("fullbook.py", "--demo", "-o", self.path)
        self.assertNotEqual(denied.returncode, 0)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf8")), spec)
        demo = self.work / "demo.json"
        res = self.cli("fullbook.py", "--demo", "-o", demo)
        self.assertEqual(res.returncode, 0, res.stderr)
        demo_spec = json.loads(demo.read_text(encoding="utf8"))
        self.assertEqual(demo_spec["meta"]["mode"], "demo")
        _, audit = prepare(demo_spec, self.work)
        self.assertFalse(audit["errors"], audit["errors"])

    def test_source_and_parameter_resolution_preserves_input(self):
        spec = project()
        raw = json.dumps(spec)
        resolved, report = prepare(spec, self.work, release=True)
        self.assertFalse(report["errors"], report["errors"])
        self.assertEqual(report["parameters_used"], ["well_count"])
        self.assertEqual(report["sources_used"], ["input"])
        self.assertEqual(resolved["chapters"][0]["sections"][0]["blocks"][3]["rows"], [[2]])
        self.assertIn("2 口", resolved["chapters"][0]["sections"][0]["blocks"][1]["text"])
        self.assertEqual(raw, json.dumps(spec))

    def test_release_cli_render_and_existing_output(self):
        self.write(project())
        res = self.cli("blueprint_workflow.py", "check", self.path, "--release")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertEqual(list(self.work.iterdir()), [self.path])
        out = self.work / "proposal.docx"
        res = self.cli("build_docx.py", self.path, "-o", out, "--release")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        doc = Document(out)
        texts = [p.text for p in doc.paragraphs]
        self.assertIn("清点数量 2 口。参见表1.1。", texts)
        self.assertIn("1.1.1  一级小标题", texts)
        self.assertIn("1.1.2  二级小标题", texts)
        self.assertEqual(doc.tables[-1].cell(1, 0).text, "2")
        self.assertTrue(any("fixture.csv:2" in t for t in texts))
        self.assertFalse(any("本参赛作品由团队成员独立完成" in t for t in texts))
        orig = out.read_bytes()
        self.assertNotEqual(self.cli("build_docx.py", self.path, "-o", out).returncode, 0)
        self.assertEqual(out.read_bytes(), orig)

    def test_draft_marker_and_no_false_declaration(self):
        self.write(project())
        out = self.work / "draft.docx"
        res = self.cli("build_docx.py", self.path, "-o", out)
        self.assertEqual(res.returncode, 0, res.stderr)
        doc = Document(out)
        self.assertIn("工作草稿", "\n".join(p.text for p in doc.paragraphs))
        self.assertNotIn("本参赛作品由团队成员独立完成", "\n".join(p.text for p in doc.paragraphs))

    def test_preflight_reports_bad_rows_refs_figure_before_writing(self):
        spec = project()
        section = spec["chapters"][0]["sections"][0]
        section["blocks"][3]["rows"] = [["a", "extra"]]
        section["blocks"] += [
            {"type": "p", "text": "{{param:unknown}}"},
            {"type": "fig", "key": "missing", "caption": "图", "path": "missing.png"},
            {"type": "fig", "key": "bad", "caption": "图", "params": {"type": "unknown"}},
        ]
        self.write(spec)
        out = self.work / "out.docx"
        res = self.cli("build_docx.py", self.path, "-o", out)
        self.assertNotEqual(res.returncode, 0)
        self.assertFalse(out.exists())
        self.assertFalse((self.work / "figs").exists())
        for word in ("列数", "未定义参数", "图片不存在", "未知图型"):
            self.assertIn(word, res.stderr)

    def test_release_demo_block_and_simulation_role(self):
        spec = project()
        spec["meta"]["mode"] = "demo"
        spec["chapters"][0]["sections"][0]["blocks"].append({
            "type": "fig", "key": "synthetic", "caption": "图",
            "params": {"type": "pressure_field"},
        })
        _, report = prepare(spec, self.work, release=True)
        self.assertTrue(any("演示" in e["message"] for e in report["errors"]))
        self.assertTrue(any("simkit" in e["message"] for e in report["errors"]))

    def test_null_parameters_and_invalid_shapes(self):
        spec = project()
        spec["parameters"]["well_count"].update(value=None, status="pending")
        _, report = prepare(spec, self.work, release=True)
        self.assertTrue(report["errors"])
        spec["chapters"] = [{"title": "X", "sections": [{"title": "Y", "blocks": [{"type": [], "items": None}]}]}]
        _, report = prepare(spec, self.work)
        self.assertTrue(report["errors"])

if __name__ == "__main__":
    unittest.main()
