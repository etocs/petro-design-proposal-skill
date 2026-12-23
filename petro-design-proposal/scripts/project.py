#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Safe, data-first proposal workflow; Python 3.8+.

init and validate use the standard library. build loads the existing Word and
figure engine only after preflight has succeeded.
"""
import argparse
import ast
import copy
import json
from functools import lru_cache
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile

SCRIPT_DIR = Path(__file__).resolve().parent
FACT_RE = re.compile(r"\[\[(fact|value|unit):([A-Za-z0-9_-]+)\]\]")
REF_RE = re.compile(r"\[\[(fig|tab|eq):([A-Za-z0-9_-]+)\]\]")
KEY_RE = re.compile(r"[A-Za-z0-9_-]+")
PLACEHOLDER = re.compile(r"待填写|待补充|待核实|待确定|待计算|待提供|待验证|TODO|FIXME", re.I)
CONTENT_TYPES = {"p", "quote", "bullets", "fig", "table", "eq", "callout"}
ALL_TYPES = CONTENT_TYPES | {"h3", "h4", "pagebreak"}
STATES = {"missing", "provided", "calculated", "assumed", "not-applicable"}
FACT_FIELDS = (
    ("block", "区块及目的层", "", "all"),
    ("objective", "任务目标及交付要求", "", "all"),
    ("well_count", "设计井数", "口", "all"),
    ("well_depth", "设计井深（注明测深或垂深）", "m", "all"),
    ("production", "产量（注明单井/全区及工况）", "m³/d", "all"),
    ("pressure", "压力（注明测点和压力类型）", "MPa", "all"),
    ("investment", "投资（注明范围和基准年）", "万元", "all"),
    ("temperature", "温度（注明测点）", "℃", "all"),
    ("reservoir_area", "含油气面积", "km²", "reservoir"),
    ("net_thickness", "有效厚度", "m", "reservoir"),
    ("porosity", "平均孔隙度", "%", "reservoir"),
    ("recoverable", "可采储量", "m³", "reservoir"),
    ("well_target", "井位与靶点", "", "drilling"),
    ("pressure_window", "压力窗口及其适用井段", "", "drilling"),
    ("fluid_properties", "流体性质及参考条件", "", "production"),
    ("wellhead_pressure", "井口压力及工况", "MPa", "production"),
    ("processing_capacity", "设计处理规模", "m³/d", "surface"),
    ("product_spec", "产品及外输要求", "", "surface"),
)
# These are planning prompts, not engineering decisions or official requirements.
DISCIPLINES = {
    "reservoir": ("油气藏工程", (
        ("资料与地质特征", ["资料清单与质量", "地质特征", "流体与温压系统"]),
        ("储量与模型评价", ["储量及参数取值", "地质模型与不确定性", "数值模拟及历史拟合适用性"]),
        ("开发方案设计", ["开发方式比选", "井型井网与井距", "单井产能与配产", "方案预测与风险"]),
    )),
    "drilling": ("钻完井工程", (
        ("工程地质与设计条件", ["地质风险与邻井资料", "工程约束及压力窗口"]),
        ("钻完井设计与验证", ["井身结构与强度", "井眼轨迹与防碰", "钻具与水力参数", "钻井液与固井", "井控及风险"]),
        ("实施方案", ["进度、资源与成本", "工厂化或批量施工适用性"]),
    )),
    "production": ("采油气工程", (
        ("采出系统输入与边界", ["流体性质与井况", "上下游接口"]),
        ("完井与生产工艺", ["完井方式与管柱", "射孔与储层改造适用性", "生产工艺与配产", "井筒流动及节点分析"]),
        ("运行及风险", ["腐蚀、结垢及流动保障", "监测管理与投资"]),
    )),
    "surface": ("地面工程", (
        ("地面设计边界", ["设计规模及原料", "产品规格与外输约束"]),
        ("集输及处理系统", ["集输管网与校核", "站场及处理流程比选", "污水及配套系统"]),
        ("布置及实施", ["站址与总平面", "工程量与投资"]),
    )),
}
CATEGORY = {"comprehensive": "综合组",
            **{key: "单项组 · " + value[0] for key, value in DISCIPLINES.items()}}


def json_read(path):
    with path.open(encoding="utf-8-sig") as f:
        return json.load(f, parse_constant=lambda s: (_ for _ in ()).throw(ValueError("非法常量 " + s)))


def json_write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def chapter(title, sections):
    return {"title": title, "sections": [{"title": name, "blocks": []} for name in sections]}


def scaffold(category, title):
    disciplines = list(DISCIPLINES) if category == "comprehensive" else [category]
    chapters = [chapter("设计依据与目标", ["任务要求及边界", "资料来源与缺口", "需要验证的关键决策"])]
    for key in disciplines:
        label, groups = DISCIPLINES[key]
        if category == "comprehensive":
            chapters.append(chapter(label + "方案", [item for _, items in groups for item in items]))
        else:
            chapters.extend(chapter(name, items) for name, items in groups)
    chapters.append(chapter("实施、HSE与经济评价", ["参数接口与实施计划", "风险及控制措施", "投资与评价", "不确定性及限制", "结论与建议"]))
    facts = {key: {"label": label, "value": None, "unit": unit, "status": "missing",
                   "source": "", "basis": "", "required": domain == "all" or domain in disciplines}
             for key, label, unit, domain in FACT_FIELDS if domain == "all" or domain in disciplines}
    return {
        "meta": {"title": title, "competition": "全国石油工程设计大赛", "category": CATEGORY[category],
                 "numbering": "dot", "toc_depth": 3, "figdir": "figs", "reuse_figs": False,
                 "team_no": "", "unit": "", "team_name": "", "leader": "", "date": ""},
        "summary": [], "keywords": "", "chapters": chapters,
        "appendix": [{"letter": "A", "title": "附录A  计算与核验记录",
                      "sections": [{"title": "输入、方法及复核", "blocks": []}]}],
        "references": [],
    }, {"schema_version": 1, "facts": facts}


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def scalar(value):
    return (isinstance(value, str) and bool(value.strip())) or (
        isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value))


@lru_cache(maxsize=1)
def plot_signatures():
    """Discover supported figure parameters without importing heavy plotting libraries."""
    registry = {}
    for filename, variable, synthetic in (("figkit.py", "FIG_TYPES", False),
                                          ("simkit.py", "SIM_TYPES", True)):
        tree = ast.parse((SCRIPT_DIR / filename).read_text(encoding="utf-8"))
        funcs = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
        for node in tree.body:
            if not isinstance(node, ast.Assign) or not any(isinstance(t, ast.Name) and t.id == variable for t in node.targets):
                continue
            for key, name in zip(node.value.keys, node.value.values):
                args = funcs[name.id].args
                positional = [a.arg for a in args.args]
                required = set(positional[:len(positional) - len(args.defaults)]) - {"path"}
                allowed = (set(positional) | {a.arg for a in args.kwonlyargs}) - {"path"}
                registry[ast.literal_eval(key)] = (allowed, required, synthetic)
    return registry


class Preflight:
    def __init__(self, root, strict=False):
        self.root = root
        self.strict = strict
        self.errors = []
        self.warnings = []
        self.used_facts = set()
        self.targets = {}
        self.refs = []
        self.facts = {}
        self.figdir = 'figs'

    def err(self, path, msg):
        self.errors.append({"path": path, "message": msg})

    def pending(self, path, msg):
        if self.strict:
            self.err(path, msg)
        else:
            self.warnings.append({"path": path, "message": msg})

    def objects(self, value, path):
        if not isinstance(value, list):
            self.err(path, "应为数组")
            return
        for i, obj in enumerate(value):
            where = f"{path}[{i}]"
            if isinstance(obj, dict):
                yield obj, where
            else:
                self.err(where, "应为对象")

    def local_path(self, value, path, must_exist=False):
        if not nonempty(value):
            self.err(path, "应为非空项目相对路径")
            return
        try:
            raw = Path(value)
            dest = (self.root / raw).resolve()
            if (raw.is_absolute() or Path(value.replace("\\", "/")).is_absolute() or ":" in value
                    or ".." in Path(value.replace("\\", "/")).parts or dest == self.root or self.root not in dest.parents):
                raise ValueError()
            if must_exist and not dest.is_file():
                self.err(path, "项目内文件不存在：" + value)
        except (OSError, ValueError):
            self.err(path, "路径必须位于项目目录内，不允许绝对路径或跨目录跳转")

    def load_facts(self, card):
        if not isinstance(card, dict) or card.get("schema_version") != 1 or not isinstance(card.get("facts"), dict):
            self.err("data-card.json", "需包含 schema_version: 1 与 facts 对象")
            return
        self.facts = card["facts"]
        for key, entry in self.facts.items():
            path = f"facts.{key}"
            if not KEY_RE.fullmatch(key) or not isinstance(entry, dict):
                self.err(path, "事实 key 只能含字母/数字/下划线/连字符；条目应为对象")
                continue
            status = entry.get("status")
            if not isinstance(status, str) or status not in STATES:
                self.err(path + ".status", "状态无效")
                continue
            if not isinstance(entry.get("unit"), str):
                self.err(path + ".unit", "须明确单位，文字型条目用空字符串")
            if not isinstance(entry.get("required", False), bool):
                self.err(path + ".required", "应为 true 或 false")
            if status == "missing":
                if entry.get("value") is not None:
                    self.err(path + ".value", "missing 条目不可持有数值，请核实状态")
                if entry.get("required"):
                    self.pending(path, "关键事实缺失")
            elif status == "not-applicable":
                if not nonempty(entry.get("basis")):
                    self.err(path + ".basis", "不适用必须说明依据")
                if entry.get("value") is not None:
                    self.err(path + ".value", "不适用条目不可持有数值")
            else:
                if not scalar(entry.get("value")):
                    self.err(path + ".value", "必须提供非空文字或有限数值")
                if not nonempty(entry.get("source")):
                    self.err(path + ".source", "注明来源（文件、页码、表号、公式或可复核记录）")
                if status in {"calculated", "assumed"} and not nonempty(entry.get("basis")):
                    self.err(path + ".basis", "计算或假设需注明方法、依据及限制")

    def compile_text(self, value, path, references=True):
        if not isinstance(value, str):
            return value
        def fact(match):
            role, key = match.groups()
            self.used_facts.add(key)
            entry = self.facts.get(key)
            if not isinstance(entry, dict):
                self.err(path, f"未知事实 {key}")
                return "【未定义事实：" + key + "】"
            if entry.get("status") in ("missing", "not-applicable") or not scalar(entry.get("value")):
                self.pending(path, f"事实 {key} 无可引用的值")
                return "【待填写：" + key + "】"
            val = str(entry["value"])
            unit = str(entry.get("unit", ""))
            if role == "unit":
                return unit
            val = val if role == "value" else (val + " " + unit).strip()
            return val + ("（假设）" if entry.get("status") == "assumed" else "")
        value = FACT_RE.sub(fact, value)
        if references:
            for match in REF_RE.finditer(value):
                self.refs.append((*match.groups(), path))
        elif REF_RE.search(value):
            self.err(path, "此位置不支持图、表、公式引用；请移至正文或题注")
        if "[[" in REF_RE.sub("", value):
            self.err(path, "存在不完整的引用或不支持的引用语法")
        if PLACEHOLDER.search(value):
            self.pending(path, "存在待办占位内容")
        return value

    def compile_field(self, value, path, references=True):
        if isinstance(value, list):
            return [self.compile_field(item, f"{path}[{i}]", references) for i, item in enumerate(value)]
        return self.compile_text(value, path, references)

    def compile_params(self, value, path):
        """Whole [[value:key]] tokens preserve numeric type for plotting arrays."""
        if isinstance(value, list):
            return [self.compile_params(v, f"{path}[{i}]") for i, v in enumerate(value)]
        if isinstance(value, dict):
            return {k: self.compile_params(v, path + "." + k) for k, v in value.items()}
        if isinstance(value, str):
            match = FACT_RE.fullmatch(value)
            if match and match[1] == "value":
                key = match[2]
                self.used_facts.add(key)
                entry = self.facts.get(key)
                if (not isinstance(entry, dict) or entry.get("status") not in ("provided", "calculated", "assumed")
                        or not scalar(entry.get("value"))):
                    self.err(path, f"绘图参数事实 {key} 缺失，补齐后再生成图")
                    return None
                return entry["value"]
            return self.compile_text(value, path, references=False)
        return value

    def validate_block(self, b, path):
        kind = b.get("type")
        if not isinstance(kind, str) or kind not in ALL_TYPES:
            self.err(path + ".type", "未知 block 类型")
            return
        if kind in {"fig", "table", "eq"}:
            key = b.get("key")
            token = ("tab" if kind == "table" else kind, key) if isinstance(key, str) else None
            if not token or not KEY_RE.fullmatch(key):
                self.err(path + ".key", "key 必须可引用")
            elif token in self.targets:
                self.err(path + ".key", "重复 key，首次定义：" + self.targets[token])
            else:
                self.targets[token] = path
        if kind in {"p", "quote", "eq", "callout"} and not nonempty(b.get("text")):
            self.err(path + ".text", "正文或公式不能为空")
        if kind in {"h3", "h4"} and not nonempty(b.get("title")):
            self.err(path + ".title", "标题不能为空")
        if kind == "bullets" and (not isinstance(b.get("items"), list) or not b["items"]
                                  or not all(nonempty(s) for s in b["items"])):
            self.err(path + ".items", "应为非空文本数组")
        if kind in {"fig", "table"}:
            if not nonempty(b.get("caption")):
                self.err(path + ".caption", "题注不能为空")
            if not nonempty(b.get("source")):
                self.pending(path + ".source", "需提供表或图的数据来源")
            else:
                note = b.get("note", "")
                if not isinstance(note, str):
                    self.err(path + ".note", "应为文字")
                else:
                    b["note"] = (note + "；" if note else "") + "数据来源：" + b["source"]
        if kind == "fig":
            has_file = nonempty(b.get("path"))
            has_params = isinstance(b.get("params"), dict) and bool(b["params"])
            if has_file == has_params:
                self.err(path, "图必须且只能选 path 或 params")
            if has_file:
                self.local_path(b["path"], path + ".path", must_exist=True)
            if has_params:
                if isinstance(b.get("key"), str) and KEY_RE.fullmatch(b["key"]) and isinstance(self.figdir, str):
                    self.local_path(str(Path(self.figdir) / (b["key"] + ".png")), path + ".generated_path")
                facts_in_params = {key for _, key in FACT_RE.findall(json.dumps(b["params"], ensure_ascii=False))}
                b["params"] = self.compile_params(b["params"], path + ".params")
                assumed = [key for key in sorted(facts_in_params)
                           if isinstance(self.facts.get(key), dict) and self.facts[key].get("status") == "assumed"]
                if assumed and isinstance(b.get("note", ""), str):
                    b["note"] = (b.get("note", "") + "；" if b.get("note") else "") + "图中含假设参数：" + "、".join(assumed)
                plot_type = b["params"].get("type")
                schema = plot_signatures().get(plot_type) if isinstance(plot_type, str) else None
                if not schema:
                    self.err(path + ".params.type", "不支持的绘图类型")
                else:
                    allowed, required, synthetic = schema
                    supplied = set(b["params"]) - {"type"}
                    for name in sorted(required - supplied):
                        self.err(path + ".params." + name, "缺少必需的绘图参数")
                    for name in sorted(supplied - allowed):
                        self.err(path + ".params." + name, "绘图器不支持此参数；不能静默丢弃")
                    if synthetic and b.get("origin") != "schematic":
                        self.err(path + ".origin", "simkit 仅提供合成示意，不得标注实测或真实模拟结果；真实结果请使用外部 path")
            # 模拟示意图与真实数模必须区分。严格交付禁止假冒实测。
            if b.get("origin") not in {"observed", "calculated", "schematic"}:
                self.pending(path + ".origin", "图件必须标明 observed / calculated / schematic")
            if b.get("origin") == "schematic" and nonempty(b.get("caption")):
                b["caption"] = "【示意图】" + b["caption"]
            width = b.get("width", 14)
            if not isinstance(width, (int, float)) or isinstance(width, bool) or not 0 < width <= 15:
                self.err(path + ".width", "图宽须在 (0, 15] cm")
        if kind == "table":
            header, rows = b.get("header"), b.get("rows")
            if not isinstance(header, list) or not header or not all(nonempty(h) for h in header):
                self.err(path + ".header", "表头须为非空文本数组")
            elif not isinstance(rows, list) or not rows:
                self.err(path + ".rows", "表格必须有数据行")
            else:
                for i, row in enumerate(rows):
                    if not isinstance(row, list) or len(row) != len(header) or not all(scalar(x) for x in row):
                        self.err(f"{path}.rows[{i}]", f"须有 {len(header)} 个非空文字或有限数值单元格")
                widths = b.get("widths")
                if widths is not None and (not isinstance(widths, list) or len(widths) != len(header)
                                           or not all(isinstance(w, (int, float)) and not isinstance(w, bool)
                                                      and math.isfinite(w) and w > 0 for w in widths)):
                    self.err(path + ".widths", "列宽须为与表头等长的正数数组")
        for name in ("text", "title", "items", "caption", "header", "rows", "note"):
            if name in b:
                b[name] = self.compile_field(b[name], path + "." + name, references=kind not in {"eq", "h3", "h4"})

    def validate_node(self, node, path, section=False):
        if not nonempty(node.get("title")):
            self.err(path + ".title", "标题不能为空")
        else:
            node["title"] = self.compile_text(node["title"], path + ".title", references=False)
        blocks = list(self.objects(node.get("blocks", []), path + ".blocks"))
        for b, where in blocks:
            self.validate_block(b, where)
        sections = list(self.objects(node.get("sections", []), path + ".sections")) if not section else []
        if section and node.get("sections"):
            self.err(path + ".sections", "装配器不支持在二级节下面再嵌套 sections")
        for sec, where in sections:
            self.validate_node(sec, where, section=True)
        if not sections and not any(isinstance(b.get("type"), str) and b["type"] in CONTENT_TYPES for b, _ in blocks):
            self.pending(path, "尚无实际正文、计算或图表内容")

    def run(self, blue, card):
        self.load_facts(card)
        spec = copy.deepcopy(blue)
        if not isinstance(spec, dict):
            self.err("$", "蓝图应为对象")
            return None
        meta = spec.get("meta")
        if not isinstance(meta, dict):
            self.err("$.meta", "应为对象")
        else:
            for name in ("title", "category"):
                if not nonempty(meta.get(name)):
                    self.err("$.meta." + name, "必须填写")
            if meta.get("numbering", "dot") not in ("dot", "hyphen"):
                self.err("$.meta.numbering", "编号只支持 dot 或 hyphen")
            toc = meta.get("toc_depth", 3)
            if not isinstance(toc, int) or isinstance(toc, bool) or not 1 <= toc <= 3:
                self.err("$.meta.toc_depth", "目录层级须为 1–3")
            self.figdir = meta.get("figdir", "figs")
            self.local_path(self.figdir, "$.meta.figdir")
            if self.strict and meta.get("demo"):
                self.err("$.meta.demo", "示例项目不可作为正式交付")
            for key, text in meta.items():
                if isinstance(text, str) and key != "figdir":
                    meta[key] = self.compile_text(text, "$.meta." + key, references=False)
            # 旧版图缓存按 key 重用，会静默复用旧参数生成的图，工作流始终重绘。
            meta["reuse_figs"] = False
        summary = spec.get("summary", [])
        if not isinstance(summary, list) or not all(nonempty(x) for x in summary):
            self.err("$.summary", "应为非空文本的数组")
        elif not summary:
            self.pending("$.summary", "作品说明未填写")
        else:
            spec["summary"] = self.compile_field(summary, "$.summary", references=False)
        chapters = list(self.objects(spec.get("chapters"), "$.chapters"))
        if not chapters:
            self.err("$.chapters", "至少一章正文")
        for chap, path in chapters:
            if chap.get("appendix"):
                self.err(path + ".appendix", "附录应位于顶层 appendix")
            self.validate_node(chap, path)
        letters = set()
        for ap, path in self.objects(spec.get("appendix", []), "$.appendix"):
            letter = ap.get("letter")
            if not isinstance(letter, str) or not re.fullmatch("[A-Z]", letter) or letter in letters:
                self.err(path + ".letter", "附录编号须为唯一大写字母 A–Z")
            else:
                letters.add(letter)
            self.validate_node(ap, path)
        refs = spec.get("references", [])
        if not isinstance(refs, list) or not all(nonempty(x) for x in refs):
            self.err("$.references", "应为文献文本数组")
        elif not refs:
            self.pending("$.references", "待补充实际引用的文献或设计依据")
        for kind, key, path in self.refs:
            if (kind, key) not in self.targets:
                self.err(path, f"未定义交叉引用 [[{kind}:{key}]]")
        return spec

    def report(self):
        return {"mode": "strict" if self.strict else "draft", "passed": not self.errors,
                "errors": self.errors, "warnings": self.warnings,
                "facts_used": sorted(self.used_facts)}


def load_project(root, strict):
    checker = Preflight(root, strict)
    spec = checker.run(json_read(root / "blueprint.json"), json_read(root / "data-card.json"))
    return checker, spec


def command_init(args):
    root = args.project.resolve()
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        raise ValueError("项目目录非空；为保护既有文件，请使用空目录。")
    root.mkdir(parents=True, exist_ok=True)
    blueprint, card = scaffold(args.category, args.title)
    json_write(root / "blueprint.json", blueprint)
    json_write(root / "data-card.json", card)
    print(f"已初始化 {root}（{CATEGORY[args.category]}），未注入任何工程示例数值。")
    return 0


def command_validate(args):
    checker, _ = load_project(args.project.resolve(), args.strict)
    print(json.dumps(checker.report(), ensure_ascii=False, indent=2))
    return 0 if not checker.errors else 1


def command_build(args):
    root = args.project.resolve()
    checker, spec = load_project(root, not args.draft)
    print(json.dumps(checker.report(), ensure_ascii=False, indent=2), flush=True)
    if checker.errors:
        return 1
    out = (args.output or (root / ("draft.docx" if args.draft else "proposal.docx"))).resolve()
    if out.suffix.lower() != ".docx":
        raise ValueError("输出文件必须以 .docx 结尾")
    if out.exists():
        raise ValueError("输出文件已存在；请使用不同文件名，避免覆盖原稿")
    if not out.parent.is_dir():
        raise ValueError("输出目录不存在")
    if args.draft:
        spec["meta"]["title"] = "【草稿·未经工程核验】" + spec["meta"]["title"]
        spec["meta"]["draft"] = True
        spec["summary"].insert(0, "本稿含未完成资料与工程核验事项，不得直接提交。")
    # Avoid stale data-bearing artifacts from a previous failing run.
    qa_path = out.with_suffix(".qa.json")
    if qa_path.exists():
        raise ValueError("质检报告已存在；请使用不同输出文件名")
    from build_docx import Builder
    with tempfile.TemporaryDirectory(prefix=".build-", dir=out.parent) as tmp:
        work_doc = str(Path(tmp) / "proposal.docx")
        Builder(spec, str(root), work_doc).render(work_doc)
        results = {}
        for name in ("check_docx", "check_style"):
            res = subprocess.run([sys.executable, str(SCRIPT_DIR / (name + ".py")), work_doc],
                                 capture_output=True, text=True, errors="replace")
            results[name] = {"exit_code": res.returncode, "report": res.stdout, "stderr": res.stderr}
        blocked = not args.draft and any(r["exit_code"] for r in results.values())
        if not blocked:
            # Exclusive creation avoids replacing a file created after validation.
            with out.open("xb") as f:
                f.write(Path(work_doc).read_bytes())
        with qa_path.open("x", encoding="utf-8") as f:
            json.dump({"preflight": checker.report(), "automated_checks": results,
                       "document_released": not blocked,
                       "manual_review": "pending: 工程数据、标准版本、计算、Word/PDF 目录与页面须人工复核"},
                      f, ensure_ascii=False, indent=2)
            f.write("\n")
        if blocked:
            print(f"自动质检未通过，未发布 Word；查看 {qa_path}", file=sys.stderr)
            return 1
    print(f"已生成 {'草稿' if args.draft else '待人工核验稿'}：{out}\n质检：{qa_path}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="创建项目蓝图和事实卡（无模拟数值）")
    init.add_argument("project", type=Path)
    init.add_argument("--category", choices=CATEGORY, required=True)
    init.add_argument("--title", required=True)
    init.set_defaults(run=command_init)
    validate = sub.add_parser("validate", help="预检事实、蓝图结构和引用，不生成 Word")
    validate.add_argument("project", type=Path)
    validate.add_argument("--strict", action="store_true")
    validate.set_defaults(run=command_validate)
    build = sub.add_parser("build", help="预检→Word→自动质检；默认严格模式")
    build.add_argument("project", type=Path)
    build.add_argument("--draft", action="store_true")
    build.add_argument("-o", "--output", type=Path)
    build.set_defaults(run=command_build)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except (OSError, ValueError, TypeError, KeyError, IndexError, ImportError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
