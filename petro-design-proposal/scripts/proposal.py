# -*- coding: utf-8 -*-
"""Project-oriented authoring, evidence preflight, and reproducible DOCX build."""
import argparse
import copy
import hashlib
import inspect
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
VERSION = 1
KEY = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
TOKEN = re.compile(r"\[\[(data|value):([A-Za-z][A-Za-z0-9_-]*)\]\]")
PLACEHOLDER = re.compile(r"TODO|待补充|待完善|待核实|待填写|待确认|XXX|？？|\[缺失:")
NUMERIC = re.compile(r"(?<![A-Za-z])\d+(?:\.\d+)?")
PROFILES = {
    "comprehensive": ("综合组", (
        ("总论", ("赛题约束与设计目标", "资料品质与不确定性", "总体方案与专业接口", "关键指标")),
        ("油气藏工程", ("地质储层与流体特征", "储量与模型", "开发方案比选", "井网、产能与生产预测")),
        ("钻完井工程", ("输入条件与工程风险", "井身结构与轨迹", "工艺比选与校核", "进度与投资")),
        ("采油气工程", ("输入边界与完井", "储层改造方案", "井筒与生产制度", "动态管理及投资")),
        ("地面工程", ("建设范围与设计规模", "集输方案比选", "处理与配套工程", "设备及工程量")),
        ("HSE与经济评价", ("风险与应急", "环境影响与措施", "投资与现金流", "敏感性与结论")),
    )),
    "reservoir": ("单项组·油气藏工程", (
        ("设计依据", ("赛题要求与边界", "资料质量与接口")),
        ("地质与流体", ("地质结构与储层", "PVT及温压条件")),
        ("储量与模型", ("储量评价", "模型与不确定性")),
        ("开发方案", ("开发方式比选", "井型井网优化")),
        ("产能与预测", ("单井产能及配产", "指标预测及敏感性")),
        ("优选与结论", ("经济与风险", "推荐方案及下游接口")),
    )),
    "drilling": ("单项组·钻完井工程", (
        ("设计依据", ("输入条件与接口", "工程地质及风险")),
        ("井身结构", ("井身结构方案比选", "强度与安全校核")),
        ("井眼轨迹", ("靶点与轨迹", "防碰与施工可行性")),
        ("钻井工程", ("钻具与钻井液选型", "水力与固井校核")),
        ("井控与作业", ("设备与应急", "进度与组织")),
        ("经济与结论", ("投资与风险", "推荐方案及接口")),
    )),
    "production": ("单项组·采油气工程", (
        ("设计依据", ("输入条件与接口", "井况与流体")),
        ("完井与管柱", ("方案比选", "管柱与校核")),
        ("储层改造", ("工艺比选", "设计结果与限制")),
        ("井筒与采集", ("节点分析", "生产制度与工艺")),
        ("生产管理", ("流动保障与监测", "动态调整与风险")),
        ("经济与结论", ("投资及评价", "推荐方案及接口")),
    )),
    "surface": ("单项组·地面工程", (
        ("设计依据", ("建设规模与边界", "流体与进站条件")),
        ("集输工程", ("管网方案比选", "水力热力及校核")),
        ("站场与处理", ("站场工艺与设备", "处理工艺与质量")),
        ("配套工程", ("总图与设施", "自控、环保与应急")),
        ("施工与管理", ("建设计划与风险", "工程量与运行")),
        ("经济与结论", ("投资及评价", "推荐方案及接口")),
    )),
}
# Only requirements capture common interfaces. No default numeric engineering values.
CORE_FACTS = (
    ("competition_scope", "赛题任务和范围", "—"),
    ("design_target", "设计目标及约束", "—"),
    ("design_basis", "设计依据与适用规范", "—"),
)
INTERFACES = {
    "reservoir": (("reservoir_pressure", "地层压力", "MPa"), ("reservoir_temperature", "地层温度", "℃"),
                  ("well_count", "井数", "口"), ("production_target", "设计产量及计量口径", "m³/d")),
    "drilling": (("well_count", "井数", "口"), ("well_depth", "井深及口径", "m"),
                 ("reservoir_pressure", "地层压力", "MPa"), ("wellhead_condition", "井口/完井交接条件", "—")),
    "production": (("well_count", "井数", "口"), ("well_depth", "井深及口径", "m"),
                   ("production_target", "设计产量及计量口径", "m³/d"), ("wellhead_condition", "井口/完井交接条件", "—")),
    "surface": (("production_target", "设计产量及计量口径", "m³/d"),
                ("wellhead_condition", "井口/完井交接条件", "—"), ("fluid_condition", "进站流体性质及条件", "—")),
}
COMMON_ECONOMIC = (("investment", "项目投资及范围、价格基准", "万元"),)
BLOCKS = {"p", "quote", "bullets", "h3", "h4", "fig", "table", "eq", "callout", "pagebreak"}


class InvalidInput(Exception):
    pass


def load_json(path):
    def pairs(values):
        out = {}
        for key, val in values:
            if key in out:
                raise InvalidInput(f"{path}: 重复 JSON 字段 {key}")
            out[key] = val
        return out

    def bad_constant(value):
        raise InvalidInput(f"{path}: 非有限数 {value}")

    try:
        with path.open("r", encoding="utf-8-sig") as f:
            return json.load(f, object_pairs_hook=pairs, parse_constant=bad_constant)
    except (OSError, ValueError) as exc:
        raise InvalidInput(f"{path}: {exc}") from exc


def write_json(path, value):
    with path.open("w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def outline(profile, title):
    category, chapters = PROFILES[profile]
    return {
        "schema_version": VERSION,
        "meta": {"title": title, "category": category, "competition": "", "short_title": "",
                 "unit": "", "team_name": "", "team_no": "", "date": "", "numbering": "dot",
                 "toc_depth": 3, "figdir": "figs"},
        "summary": ["待补充：主要设计目标、关键成果和推荐理由。"],
        "keywords": "",
        "chapters": [
            {"title": chapter, "sections": [
                {"title": section, "blocks": [{"type": "p", "text": f"待补充：{section}；据赛题材料完成论证并列明来源。"}]}
                for section in sections]}
            for chapter, sections in chapters
        ],
        "appendix": [{"letter": "A", "title": "附录A 关键计算与来源", "sections": [
            {"title": "计算明细及输入假设", "blocks": [{"type": "p", "text": "待补充：计算过程、版本及复核记录。"}]}
        ]}],
        "references": [],
    }


def fact_template(profile):
    rows = list(CORE_FACTS)
    applicable = INTERFACES.values() if profile == "comprehensive" else [INTERFACES[profile]]
    for values in applicable:
        rows.extend(values)
    rows.extend(COMMON_ECONOMIC)
    unique = {key: (label, unit) for key, label, unit in rows}
    return {"schema_version": VERSION, "profile": profile, "parameters": [
        {"key": key, "label": label, "value": None, "unit": unit, "status": "missing", "source": ""}
        for key, (label, unit) in unique.items()
    ]}


def init_project(directory, profile, title, demo=False):
    # Refuse to touch a nonempty directory, including old blueprints.
    if directory.exists() and (not directory.is_dir() or any(directory.iterdir())):
        raise InvalidInput(f"{directory}: 目录非空，不会覆盖已有项目")
    directory.mkdir(parents=True, exist_ok=True)
    spec = load_json(HERE.parent / "assets/blueprint.example.json") if demo else outline(profile, title)
    if demo:
        spec["meta"]["demo"] = True
    write_json(directory / "blueprint.json", spec)
    write_json(directory / "data_card.json", fact_template("comprehensive" if demo else profile))
    (directory / "sources").mkdir()
    return {"project": str(directory), "files": ["blueprint.json", "data_card.json", "sources/"],
            "demo": demo, "next": "编辑数据卡与蓝图，再运行 validate；不要把演示数字当赛题结果。"}


class Check:
    def __init__(self, mode):
        self.mode = mode
        self.errors = []
        self.warnings = []
        self.used = set()

    def error(self, path, msg):
        self.errors.append({"path": path, "message": msg})

    def warn(self, path, msg):
        self.warnings.append({"path": path, "message": msg})

    def gate(self, path, msg):
        (self.error if self.mode == "submission" else self.warn)(path, msg)

    def report(self):
        return {"mode": self.mode, "valid": not self.errors, "errors": self.errors,
                "warnings": self.warnings, "used_parameters": sorted(self.used)}


def as_list(node, field, path, check):
    v = node.get(field, [])
    if not isinstance(v, list):
        check.error(f"{path}.{field}", "应为数组")
        return []
    return v


def valid_value(v):
    if isinstance(v, bool):
        return False
    if isinstance(v, str):
        return bool(v.strip())
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v)


def load_facts(card, check):
    facts = {}
    if not isinstance(card, dict):
        check.error("data_card", "顶层应为对象")
        return facts
    if card.get("schema_version") != VERSION:
        check.error("data_card.schema_version", f"应为 {VERSION}")
    profile = card.get("profile")
    if not isinstance(profile, str) or profile not in PROFILES:
        check.error("data_card.profile", "未知组别")
    for i, entry in enumerate(as_list(card, "parameters", "data_card", check)):
        path = f"data_card.parameters[{i}]"
        if not isinstance(entry, dict):
            check.error(path, "应为对象")
            continue
        key = entry.get("key")
        if not isinstance(key, str) or not KEY.fullmatch(key):
            check.error(path + ".key", "应为字母开头的 ASCII 标识符")
            continue
        if key in facts:
            check.error(path + ".key", f"重复数据键 {key}")
            continue
        facts[key] = entry
        if not isinstance(entry.get("label"), str) or not entry["label"].strip():
            check.error(path + ".label", "需要中文标签或清晰名称")
        status = entry.get("status")
        if status not in ("missing", "supplied", "calculated", "assumption"):
            check.error(path + ".status", "必须为 missing/supplied/calculated/assumption")
        elif status == "missing":
            if entry.get("value") is not None:
                check.error(path + ".value", "missing 状态必须为 null")
            check.gate(path, f"参数 {key} 缺失，不能以默认值代替")
        else:
            if not valid_value(entry.get("value")):
                check.error(path + ".value", "应为非空文本或有限数字")
            if not isinstance(entry.get("source"), str) or not entry["source"].strip() or PLACEHOLDER.search(entry["source"]):
                check.gate(path + ".source", "填写可核查的资料页码、试验文件或计算过程")
            if status == "assumption" and entry.get("acknowledged") is not True:
                check.gate(path, "假设尚未由团队确认，补充分项论证或明确保留限制")
            if status == "calculated" and not str(entry.get("method", "")).strip():
                check.gate(path + ".method", "计算值需要方法和口径")
        if not isinstance(entry.get("unit"), str) or not entry["unit"].strip():
            check.error(path + ".unit", "注明单位；无量纲请写 —")
    if isinstance(profile, str) and profile in PROFILES:
        for required in fact_template(profile)["parameters"]:
            if required["key"] not in facts:
                check.gate("data_card.parameters", f"缺少接口参数 {required['key']}（{required['label']}）")
    return facts


def compile_value(value, facts, path, check):
    if isinstance(value, list):
        return [compile_value(v, facts, f"{path}[{i}]", check) for i, v in enumerate(value)]
    if isinstance(value, dict):
        return {k: compile_value(v, facts, f"{path}.{k}", check) for k, v in value.items()}
    if not isinstance(value, str):
        return value

    def resolve(match, raw=False):
        kind, key = match.groups()
        check.used.add(key)
        entry = facts.get(key)
        if entry is None:
            check.error(path, f"未知数据键 {key}")
            return f"[缺失:{key}]"
        val = entry.get("value")
        if entry.get("status") == "missing" or val is None:
            check.gate(path, f"引用的参数 {key} 尚缺失")
            return f"[缺失:{key}]"
        if kind == "value":
            return val if raw else str(val)
        unit = entry.get("unit")
        result = f"{val} {unit}" if unit not in ("", None, "—", "1") else str(val)
        if entry.get("status") == "assumption":
            result += "（假设）"
        return result

    whole = TOKEN.fullmatch(value)
    if whole and whole.group(1) == "value":
        return resolve(whole, raw=True)
    return TOKEN.sub(lambda match: str(resolve(match)), value)


def check_path(raw, root, path, check):
    if not isinstance(raw, str) or not raw.strip():
        check.error(path, "需要项目内相对文件路径")
        return
    candidate = Path(raw)
    if candidate.is_absolute():
        check.error(path, "绝对路径不可移植；请将文件放入项目 sources/")
        return
    try:
        resolved = (root / candidate).resolve()
        resolved.relative_to(root.resolve())
    except (OSError, ValueError):
        check.error(path, "文件路径越出项目目录")
        return
    if not resolved.is_file():
        check.error(path, f"文件不存在: {raw}")


def nonblank(val):
    return isinstance(val, str) and bool(val.strip())


def evidence(block, facts, path, check):
    keys = block.get("evidence", [])
    if not isinstance(keys, list) or any(not isinstance(k, str) for k in keys):
        check.error(path + ".evidence", "应为数据键字符串数组")
        keys = []
    keys = list(keys) + [m.group(2) for m in TOKEN.finditer(json.dumps(block, ensure_ascii=False))]
    for key in keys:
        check.used.add(key)
        if key not in facts:
            check.error(path, f"证据键不存在: {key}")
        elif facts[key].get("status") == "missing":
            check.gate(path, f"证据键 {key} 的数据仍缺失")
    source = block.get("source")
    if source is not None and not nonblank(source):
        check.error(path + ".source", "应为非空资料定位说明")
    if not keys and not nonblank(source):
        check.gate(path, "需 evidence 数据键或 source 原始资料定位，以便人工复核")


def block_validation(original, block, path, facts, root, check, kit_registry):
    typ = block.get("type")
    if not isinstance(typ, str) or typ not in BLOCKS:
        check.error(path + ".type", f"未知块类型 {typ!r}")
        return
    required = {"p": "text", "quote": "text", "h3": "title", "h4": "title", "eq": "text", "callout": "text"}
    if typ in required and not nonblank(block.get(required[typ])):
        check.error(path + "." + required[typ], "需要非空文本")
    if typ == "bullets":
        items = block.get("items")
        if not isinstance(items, list) or not items or any(not nonblank(v) for v in items):
            check.error(path + ".items", "需要非空文本数组")
    if typ in ("fig", "table", "eq"):
        evidence(original, facts, path, check)
        if typ != "eq" and not nonblank(block.get("caption")):
            check.error(path + ".caption", "需非空图题/表题")
    if typ == "table":
        header = block.get("header")
        rows = block.get("rows")
        if not isinstance(header, list) or not header or any(not nonblank(v) for v in header):
            check.error(path + ".header", "需非空列名数组")
        elif not isinstance(rows, list) or any(not isinstance(r, list) or len(r) != len(header) for r in rows):
            check.error(path + ".rows", f"每行必须与 {len(header)} 列表头一致")
        elif not rows:
            check.gate(path + ".rows", "空表没有数据")
        else:
            for i, row in enumerate(rows):
                if any(not valid_value(v) for v in row):
                    check.error(f"{path}.rows[{i}]", "表格值必须为非空文本或有限数；缺失请显式说明")
        widths = block.get("widths")
        if widths is not None and (not isinstance(widths, list) or not isinstance(header, list)
                                     or len(widths) != len(header)
                                     or any(not isinstance(w, (float, int)) or isinstance(w, bool) or not math.isfinite(w) or w <= 0 for w in widths)):
            check.error(path + ".widths", "宽度数组须与列数一致且每项为有限正数")
    if typ == "fig":
        width = block.get("width", 14)
        if not isinstance(width, (int, float)) or isinstance(width, bool) or not math.isfinite(width) or not 0 < width <= 15:
            check.error(path + ".width", "应为 (0, 15] cm")
        has_path = "path" in block
        has_params = "params" in block
        if has_path == has_params:
            check.error(path, "图必须且只能指定 path 或 params")
        elif has_path:
            check_path(block["path"], root, path + ".path", check)
        else:
            params = block["params"]
            if not isinstance(params, dict) or not isinstance(params.get("type"), str):
                check.error(path + ".params", "需要带 type 的对象")
            else:
                ftype = params["type"]
                fn, synthetic = kit_registry.get(ftype, (None, False))
                if fn is None:
                    check.error(path + ".params.type", f"未知图型 {ftype}")
                else:
                    if synthetic:
                        check.gate(path + ".params", "simkit 为演示示意图，不是数模结果；提交模式请使用经核查的软件输出图片 path")
                    args = {k: v for k, v in params.items() if k != "type"}
                    try:
                        inspect.signature(fn).bind("figure.png", **args)
                    except TypeError as exc:
                        check.error(path + ".params", str(exc))
                    if "[缺失:" in json.dumps(args, ensure_ascii=False):
                        check.error(path + ".params", "出图参数含缺失数据，请暂时移除该图块或补充数据")
    if typ in ("p", "quote", "callout", "bullets"):
        text = json.dumps({k: original.get(k) for k in ("text", "items", "title")}, ensure_ascii=False)
        if NUMERIC.search(text) or TOKEN.search(text) or "evidence" in original or "source" in original:
            evidence(original, facts, path, check)
    if PLACEHOLDER.search(json.dumps(block, ensure_ascii=False)):
        check.gate(path, "检测到未完成内容或占位符")


def validate(spec, card, root, mode):
    check = Check(mode)
    facts = load_facts(card, check)
    if not isinstance(spec, dict):
        check.error("blueprint", "顶层应为对象")
        return check.report(), spec
    meta = spec.get("meta")
    if not isinstance(meta, dict):
        check.error("blueprint.meta", "应为对象")
        meta = {}
    for field in ("title", "category", "competition", "short_title", "unit", "team_name", "team_no", "date", "leader", "contact", "advisor", "advisor_contact"):
        if field in meta and not isinstance(meta[field], str):
            check.error(f"blueprint.meta.{field}", "应为文本")
    if "team" in meta and (not isinstance(meta["team"], list) or any(not isinstance(t, dict) for t in meta["team"])):
        check.error("blueprint.meta.team", "应为成员对象数组")
    kw = spec.get("keywords", "")
    if not isinstance(kw, str) and (not isinstance(kw, list) or any(not isinstance(k, str) for k in kw)):
        check.error("blueprint.keywords", "应为文本或文本数组")
    if meta.get("demo"):
        check.gate("blueprint.meta.demo", "这是演示数据，只能用于草稿布局检查")
    if meta.get("reuse_figs"):
        check.warn("blueprint.meta.reuse_figs", "项目入口总是重新出图，避免旧图与新参数不一致")
    for field in ("title", "category", "competition", "date"):
        if not nonblank(meta.get(field)):
            check.gate(f"blueprint.meta.{field}", "待填写")
    if meta.get("numbering", "dot") not in ("dot", "hyphen"):
        check.error("blueprint.meta.numbering", "只允许 dot 或 hyphen")
    depth = meta.get("toc_depth", 3)
    if not isinstance(depth, int) or isinstance(depth, bool) or not 1 <= depth <= 3:
        check.error("blueprint.meta.toc_depth", "应为 1–3 的整数")
    if isinstance(card, dict) and isinstance(card.get("profile"), str) and card["profile"] in PROFILES and meta.get("category") != PROFILES[card["profile"]][0]:
        check.gate("blueprint.meta.category", "蓝图组别与 data_card.profile 不一致")
    compiled = compile_value(copy.deepcopy(spec), facts, "blueprint", check)
    summary = compiled.get("summary", [])
    if not isinstance(summary, list) or any(not isinstance(s, str) for s in summary):
        check.error("blueprint.summary", "作品简介须为文本数组")
    elif not summary or any(not nonblank(s) for s in summary):
        check.gate("blueprint.summary", "作品简介须为非空文本数组")
    elif any(PLACEHOLDER.search(s) for s in summary):
        check.gate("blueprint.summary", "作品简介仍包含占位内容")
    references = compiled.get("references", [])
    if not isinstance(references, list) or any(not nonblank(s) for s in references):
        check.error("blueprint.references", "参考文献须为文本数组")
    elif not references:
        check.gate("blueprint.references", "需要可复核的规范、文献或赛题资料记录")
    # Use existing registries to validate arguments before launching expensive renders.
    import figkit
    import simkit
    from build_docx import crossref_report
    reg = {k: (v, False) for k, v in figkit.FIG_TYPES.items()}
    reg.update({k: (v, True) for k, v in simkit.SIM_TYPES.items()})
    letters = set()
    for group in ("chapters", "appendix"):
        items = as_list(compiled, group, "blueprint", check)
        if group == "chapters" and not items:
            check.error("blueprint.chapters", "至少需要一章")
        for i, item in enumerate(items):
            path = f"blueprint.{group}[{i}]"
            if not isinstance(item, dict):
                check.error(path, "应为对象")
                continue
            if not nonblank(item.get("title")):
                check.error(path + ".title", "需章节标题")
            if group == "chapters" and item.get("appendix"):
                check.error(path + ".appendix", "附录请放顶层 appendix，避免被装配器跳过")
            if group == "appendix":
                letter = item.get("letter")
                if not isinstance(letter, str) or not re.fullmatch("[A-Z]", letter) or letter in letters:
                    check.error(path + ".letter", "附录字母必须唯一并为 A–Z")
                else:
                    letters.add(letter)
            sections = as_list(item, "sections", path, check)
            containers = []
            for j, section in enumerate(sections):
                where = f"{path}.sections[{j}]"
                if not isinstance(section, dict):
                    check.error(where, "应为对象")
                    continue
                if not nonblank(section.get("title")):
                    check.error(where + ".title", "需要节标题")
                raw_section = spec[group][i].get("sections", [])[j]
                containers.append((section, raw_section, where, True))
            containers.append((item, spec[group][i], path, not sections))
            for parent, raw_parent, where, required in containers:
                blocks = as_list(parent, "blocks", where, check)
                if required and not blocks:
                    check.gate(where, "空章或空节")
                for j, b in enumerate(blocks):
                    bp = f"{where}.blocks[{j}]"
                    if not isinstance(b, dict):
                        check.error(bp, "应为对象")
                        continue
                    # Validate both authored evidence references and compiled render values.
                    raw_block = raw_parent.get("blocks", [])[j]
                    block_validation(raw_block, b, bp, facts, root, check, reg)
    # Generic references check has its own structural guard.
    for message in crossref_report(compiled)["errors"]:
        check.error("blueprint.crossrefs", message)
    return check.report(), compiled


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_project(root, out, mode):
    if out.exists():
        raise InvalidInput(f"{out}: 输出目录已存在；为保护已有成果，指定新目录")
    paths = [root / "blueprint.json", root / "data_card.json"]
    spec, card = (load_json(p) for p in paths)
    report, compiled = validate(spec, card, root, mode)
    if not report["valid"]:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".proposal-", dir=out.parent))
    try:
        from build_docx import Builder
        compiled["meta"] = dict(compiled.get("meta", {}))
        compiled["meta"]["figdir"] = str(staging / "figs")
        compiled["meta"]["reuse_figs"] = False
        compiled["meta"]["draft_banner"] = (
            "演示/草稿 · 不可直接提交" if mode == "draft" else "自动装配完成 · 待人工审校")
        filename = "方案-草稿.docx" if mode == "draft" else "方案-待复核.docx"
        document = staging / filename
        Builder(compiled, str(root), str(document)).render(str(document))
        write_json(staging / "preflight.json", report)
        statuses = {}
        for script, name in (("check_docx.py", "qa_report.txt"), ("check_style.py", "style_report.txt")):
            proc = subprocess.run([sys.executable, str(HERE / script), str(document)],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
                                  errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            (staging / name).write_text(proc.stdout, encoding="utf-8")
            statuses[script] = proc.returncode
        manifest = {"mode": mode, "document": filename,
                    "source_sha256": {p.name: digest(p) for p in paths},
                    "output_sha256": digest(document), "checks": statuses,
                    "ready_for_submission": False,
                    "next": ["核对源数据、计算模型及专业接口", "核实适用赛事规范及引用",
                             "更新 Word 域与目录并检查页面", "由团队与指导教师确认"]}
        write_json(staging / "manifest.json", manifest)
        if out.exists():
            raise InvalidInput(f"{out}: 输出目录在构建期间已出现，不覆盖")
        staging.rename(out)
        print(json.dumps({"output": str(out), **manifest}, ensure_ascii=False, indent=2))
        # An intentionally incomplete draft may trigger prose heuristics, not a failed DOCX build.
        if mode == "draft":
            return 1 if statuses["check_docx.py"] else 0
        return 1 if any(statuses.values()) else 0
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def main(argv=None):
    parser = argparse.ArgumentParser(description="赛题数据驱动的方案项目工作流")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="生成无虚构数据的章节与数据卡模板")
    init.add_argument("project", type=Path)
    init.add_argument("--profile", choices=sorted(PROFILES), default="comprehensive")
    init.add_argument("--title", required=True)
    demo = commands.add_parser("demo", help="只为学习排版生成演示项目")
    demo.add_argument("project", type=Path)
    for name, help_text in (("validate", "蓝图、数据、来源、图表引用预检"),
                            ("build", "预检后装配 Word、输出质检与构建清单")):
        cmd = commands.add_parser(name, help=help_text)
        cmd.add_argument("project", type=Path)
        cmd.add_argument("--mode", choices=("draft", "submission"), default="draft")
        if name == "build":
            cmd.add_argument("--output", type=Path, help="新输出目录；默认 PROJECT/output")
    args = parser.parse_args(argv)
    root = args.project.resolve()
    try:
        if args.command in ("init", "demo"):
            result = init_project(root, getattr(args, "profile", "comprehensive"), getattr(args, "title", ""), args.command == "demo")
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == "validate":
            report, _ = validate(load_json(root / "blueprint.json"), load_json(root / "data_card.json"), root, args.mode)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0 if report["valid"] else 1
        out = args.output.resolve() if args.output is not None else root / "output"
        return build_project(root, out, args.mode)
    except (InvalidInput, ImportError, OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
