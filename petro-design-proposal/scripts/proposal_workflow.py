# -*- coding: utf-8 -*-
"""Pure-Python blueprint authoring and submission preflight.

Preflight performs deterministic structural and provenance checks, not an
engineering certification. It does not mutate source files or generate figures.
"""
import ast
import copy
import json
import math
import re
from pathlib import Path

KEY = re.compile(r"[A-Za-z0-9_-]+\Z")
FACT_REF = re.compile(r"\[\[fact:([A-Za-z0-9_-]+)\]\]")
OBJ_REF = re.compile(r"\[\[(fig|tab|eq):([A-Za-z0-9_-]+)\]\]")
PLACEHOLDER = re.compile(r"(?:\bTODO\b|待补充|待完善|待核实|【待[^】]*】|\bXXX\b)", re.I)
VALID_BLOCKS = {"p", "quote", "bullets", "h3", "h4", "fig", "table", "eq", "callout", "pagebreak"}
FACT_STATUS = {"given", "calculated", "assumed", "missing"}
EVIDENCE_STATUS = {"source", "calculated", "design", "schematic", "demo"}

GROUPS = {
    "comprehensive": ("综合组", None),
    "reservoir": ("单项组", "油气藏工程"),
    "drilling": ("单项组", "钻完井工程"),
    "production": ("单项组", "采油气工程"),
    "surface": ("单项组", "地面工程"),
}

SINGLE_SECTIONS = {
    "reservoir": [
        ("设计依据与接口", ["资料清单及质量", "边界条件与设计目标"]),
        ("地质与流体评价", ["构造与储层", "流体与温压", "气水关系与不确定性"]),
        ("储量评价与建模", ["储量参数及计算", "地质模型及验证"]),
        ("开发方式与数值模拟", ["模型输入与历史拟合", "开发方式及方案比选"]),
        ("井型井网与产能", ["井型井网优化", "单井产能与配产"]),
        ("开发指标与风险", ["产量与采收率预测", "敏感性及风险", "输出参数及接口"]),
    ],
    "drilling": [
        ("依据与接口", ["井位靶点与设计目标", "上下游边界条件"]),
        ("工程地质与风险", ["地层、三压力及温度", "复杂风险与对策"]),
        ("井身结构与轨迹", ["必封点与套管设计", "靶点轨迹及防碰", "套管强度校核"]),
        ("钻进与钻井液", ["钻具与钻头比选", "钻井液与密度窗口", "水力参数"]),
        ("固井与井控", ["固井与储层保护", "井控方案及安全校核"]),
        ("实施与投资", ["钻井部署及进度", "成本与敏感性", "输出参数及接口"]),
    ],
    "production": [
        ("依据与接口", ["流体、井况与产能边界", "设计目标及上下游接口"]),
        ("完井与射孔", ["完井方式比选", "管柱与材质校核", "射孔参数设计"]),
        ("储层改造", ["工艺筛选与参数依据", "裂缝设计及评价", "泵注与返排"]),
        ("采油采气工艺", ["节点分析与工作制度", "举升或排液方案", "运行边界及校核"]),
        ("生产保障", ["流动保障与防护", "监测、维护及应急"]),
        ("实施与投资", ["实施步骤及工程量", "成本与敏感性", "输出参数及接口"]),
    ],
    "surface": [
        ("依据与接口", ["设计范围与输入条件", "处理规模与设计目标"]),
        ("集输系统", ["拓扑与压力等级比选", "水力及热力计算", "管材及敷设"]),
        ("站场与处理", ["站场流程及设备选型", "油气水处理工艺", "产品指标校核"]),
        ("配套工程", ["污水处理及回注", "自控、供配电与消防", "防腐与安全"]),
        ("总图与实施", ["站址与总图布置", "施工进度及风险"]),
        ("投资与接口", ["工程量与投资估算", "方案敏感性及结论", "输出参数及接口"]),
    ],
}

CORE_FACTS = {
    "area": ("含油气面积", "km²"), "net_pay": ("有效厚度", "m"),
    "porosity": ("孔隙度", "%"), "reservoir_pressure": ("地层压力", "MPa"),
    "reservoir_temperature": ("地层温度", "℃"), "design_well_count": ("设计井数", "口"),
    "target_rate": ("设计产量", "m³/d"), "target_depth": ("目标垂深", "m"),
    "wellhead_pressure": ("井口压力", "MPa"), "capex": ("总投资", "万元"),
}
GROUP_FACTS = {
    "comprehensive": tuple(CORE_FACTS),
    "reservoir": ("area", "net_pay", "porosity", "reservoir_pressure", "reservoir_temperature", "design_well_count", "target_rate"),
    "drilling": ("target_depth", "reservoir_pressure", "reservoir_temperature", "design_well_count"),
    "production": ("target_depth", "reservoir_pressure", "reservoir_temperature", "target_rate", "wellhead_pressure"),
    "surface": ("target_rate", "wellhead_pressure", "capex"),
}


def scaffold(group, title=None, comprehensive=None):
    """Create an explicitly incomplete, data-free work plan."""
    category, specialty = GROUPS[group]
    if group == "comprehensive":
        tree = comprehensive or [
            ("总论", ["设计依据与目标", "总体方案与指标"]),
            ("油气藏工程", ["储量与开发方案", "井网及生产预测"]),
            ("钻完井工程", ["井身结构与钻进", "完井与井控"]),
            ("采油气工程", ["产能与生产制度", "储层改造与生产保障"]),
            ("地面工程", ["集输与处理", "公共工程及总图"]),
            ("HSE与经济评价", ["风险与应急", "投资与经济敏感性"]),
        ]
    else:
        tree = SINGLE_SECTIONS[group]
    facts = {}
    for key in GROUP_FACTS[group]:
        label, unit = CORE_FACTS[key]
        facts[key] = {"label": label, "value": None, "unit": unit, "status": "missing", "source": ""}
    return {
        "meta": {"stage": "draft", "category": category, "specialty": specialty or "",
                 "title": title or "油气田开发方案设计（待定题目）", "unit": "", "team_no": "",
                 "date": "", "numbering": "dot", "toc_depth": 3, "figdir": "figs", "reuse_figs": False},
        "facts": facts, "summary": [], "keywords": "",
        "chapters": [{"title": chap, "sections": [{"title": section, "blocks": []} for section in secs]} for chap, secs in tree],
        "appendix": [{"letter": "A", "title": "附录A  关键计算与输入输出记录", "sections": []}],
        "references": [],
    }


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _scalar(value):
    return value is None or isinstance(value, (str, bool)) or _number(value)


def _figure_registry():
    """Read the local registry/signatures without importing optional plot libraries."""
    registry = {}
    for filename, variable, synthetic in (("figkit.py", "FIG_TYPES", False), ("simkit.py", "SIM_TYPES", True)):
        mod = ast.parse(Path(__file__).with_name(filename).read_text(encoding="utf-8"))
        funcs = {n.name: n for n in mod.body if isinstance(n, ast.FunctionDef)}
        for n in mod.body:
            if not isinstance(n, ast.Assign) or not any(isinstance(t, ast.Name) and t.id == variable for t in n.targets):
                continue
            for key, value in zip(n.value.keys, n.value.values):
                func = funcs[value.id]
                pos = [a.arg for a in func.args.args]
                optional = len(func.args.defaults)
                # The destination argument is supplied by the builder, never authored.
                required = set(pos[1:len(pos)-optional] if optional else pos[1:])
                registry[key.value] = (set(pos[1:]), required, synthetic)
    return registry


def preflight(spec, base, final=False, check_files=True):
    """Return compiled blueprint and a report with machine-readable JSON paths."""
    result = {"mode": "final" if final else "draft", "errors": [], "warnings": [],
              "facts": {"total": 0, "used": 0, "missing": 0}, "counts": {"chapters": 0, "sections": 0,
                  "figures": 0, "tables": 0, "equations": 0}, "references": 0}
    def err(path, message):
        result["errors"].append({"path": path, "message": message})
    def warn(path, message):
        result["warnings"].append({"path": path, "message": message})
    def gate(path, message):
        (err if final else warn)(path, message)
    if not isinstance(spec, dict):
        err("$", "蓝图必须为 JSON 对象")
        return {}, result
    doc = copy.deepcopy(spec)
    meta = doc.get("meta", {})
    if not isinstance(meta, dict):
        err("$.meta", "必须为对象")
        meta = {}
    doc["meta"] = meta
    stage = meta.get("stage", "draft")
    if stage not in ("draft", "demo", "final"):
        err("$.meta.stage", "只能为 draft/demo/final")
    if final and stage != "final":
        err("$.meta.stage", "仅 meta.stage=final 的真实蓝图可进行最终预检")
    if not final and stage == "demo":
        warn("$.meta.stage", "演示数据不能作为正式工程成果")
    for k in ("title", "category", "specialty", "short_title", "competition", "unit", "team_no", "date", "advisor", "advisor_contact", "leader", "contact", "team_name"):
        if k in meta and not isinstance(meta[k], str):
            err("$.meta." + k, "必须为字符串")
    if "team" in meta and (not isinstance(meta["team"], list) or any(not isinstance(v, dict) for v in meta["team"])):
        err("$.meta.team", "必须为团队成员对象数组")
    if final:
        for k in ("title", "category", "unit", "team_no", "date"):
            if not _text(meta.get(k)):
                err("$.meta." + k, "最终版必须填写真实信息")
        if meta.get("category") not in ("综合组", "单项组"):
            err("$.meta.category", "应为 综合组 或 单项组")
        if meta.get("category") == "单项组" and meta.get("specialty") not in tuple(v[1] for v in GROUPS.values() if v[1]):
            err("$.meta.specialty", "单项组必须指定专业")
    if meta.get("numbering", "dot") not in ("dot", "hyphen"):
        err("$.meta.numbering", "只能为 dot 或 hyphen")
    if type(meta.get("toc_depth", 3)) is not int or not 1 <= meta.get("toc_depth", 3) <= 3:
        err("$.meta.toc_depth", "必须为 1–3")
    figdir = meta.get("figdir", "figs")
    if not _text(figdir) or Path(figdir).is_absolute() or ".." in Path(figdir).parts or figdir in (".", "") or "\\" in figdir or ":" in figdir:
        err("$.meta.figdir", "必须是蓝图目录下独立相对目录")
    elif base:
        p = (Path(base) / figdir).resolve()
        try:
            p.relative_to(Path(base).resolve())
        except ValueError:
            err("$.meta.figdir", "生成图路径不能超出蓝图目录")
    if type(meta.get("reuse_figs", False)) is not bool:
        err("$.meta.reuse_figs", "必须为布尔值")
    elif meta.get("reuse_figs"):
        gate("$.meta.reuse_figs", "可能复用过期图；最终预检需要关闭缓存")

    facts = doc.get("facts", {})
    if not isinstance(facts, dict):
        err("$.facts", "必须为对象，使用稳定 ID 作为键")
        facts = {}
    result["facts"]["total"] = len(facts)
    for key, record in facts.items():
        path = "$.facts." + str(key)
        if not KEY.fullmatch(key):
            err(path, "ID 仅允许英文字母、数字、下划线及短横线")
        if not isinstance(record, dict):
            err(path, "必须为对象")
            continue
        status = record.get("status")
        if not isinstance(status, str) or status not in FACT_STATUS:
            err(path + ".status", "必须为 given/calculated/assumed/missing")
        if status == "missing":
            result["facts"]["missing"] += 1
            if record.get("value") is not None:
                err(path + ".value", "missing 的值必须为 null")
            if record.get("required", True):
                gate(path, "必需的数据尚未确定")
        else:
            value = record.get("value")
            if not (_number(value) or _text(value)):
                err(path + ".value", "必须为有限数值或非空文本")
            if _number(value) and not _text(record.get("unit")):
                err(path + ".unit", "数值必须明确单位；无量纲用 1")
            if not _text(record.get("source")):
                gate(path + ".source", "必须给出可定位的来源或假设依据")
            if status == "calculated" and not _text(record.get("method")):
                gate(path + ".method", "计算值必须记录计算方法及输入")
            if status == "assumed" and not _text(record.get("basis")):
                gate(path + ".basis", "假设值必须说明假设依据")
    used_facts = set()

    def fact_lookup(key, path, display):
        used_facts.add(key)
        record = facts.get(key)
        if not isinstance(record, dict):
            err(path, "未定义数据卡引用: " + key)
            return "【待核实:" + key + "】" if display else None
        value = record.get("value")
        if record.get("status") == "missing" or value is None:
            gate(path, "引用的数据尚未确定: " + key)
            if not display:
                err(path, "绘图参数不能使用未确定的数据")
                return None
            return "【待核实:" + key + "】"
        if not display:
            return value
        unit = record.get("unit")
        suffix = "（假设）" if record.get("status") == "assumed" else ""
        text = str(value) + (" " + unit if _text(unit) and unit != "1" else "") + suffix
        return text

    def resolve_values(node, path, in_params=False):
        if isinstance(node, list):
            return [resolve_values(v, "%s[%d]" % (path, i), in_params) for i, v in enumerate(node)]
        if isinstance(node, dict):
            if "$fact" in node:
                if not in_params or set(node) != {"$fact"} or not isinstance(node["$fact"], str):
                    err(path, "{$fact:id} 仅允许作为独立绘图参数值")
                    return None
                return fact_lookup(node["$fact"], path, False)
            return {k: resolve_values(v, path + "." + k, in_params or k == "params") for k, v in node.items()}
        if isinstance(node, str):
            value = FACT_REF.sub(lambda m: fact_lookup(m[1], path, True), node)
            if "[[fact:" in value:
                err(path, "数据卡引用语法错误")
            if final and PLACEHOLDER.search(value):
                err(path, "存在未清理的占位文本")
            return value
        return node
    # Do not substitute or scan the registry itself: it is source metadata, not body text.
    for key in ("meta", "summary", "keywords", "chapters", "appendix", "references"):
        if key in doc:
            doc[key] = resolve_values(doc[key], "$." + key)
    result["facts"]["used"] = len(used_facts)
    result["facts"]["used_ids"] = sorted(used_facts)
    if final and not used_facts:
        err("$.facts", "最终版至少应使用一个数据卡参数；关键跨专业数值必须统一维护")
    if final and not doc.get("summary"):
        err("$.summary", "最终版必须填写作品说明")
    if final and not doc.get("references"):
        err("$.references", "最终版应有可核实参考文献或原始资料清单")
    for field in ("summary", "references"):
        v = doc.get(field, [])
        if not isinstance(v, list) or any(not _text(x) for x in v):
            err("$." + field, "必须为非空字符串组成的数组（草稿可为空数组）")

    registry = _figure_registry()
    defs, refs = {}, []
    appendix_letters = set()

    def obj_list(container, key, path):
        values = container.get(key, [])
        if not isinstance(values, list):
            err(path + "." + key, "必须为数组")
            return
        for i, value in enumerate(values):
            here = "%s.%s[%d]" % (path, key, i)
            if isinstance(value, dict):
                yield value, here
            else:
                err(here, "必须为对象")

    def scan_ref(v, path):
        if isinstance(v, list):
            for i, item in enumerate(v):
                scan_ref(item, "%s[%d]" % (path, i))
        elif isinstance(v, str):
            for m in OBJ_REF.finditer(v):
                refs.append(((m[1], m[2]), path))
            if "[[" in OBJ_REF.sub("", v):
                err(path, "引用语法错误或类型不支持")

    def evidence(block, path, synthetic=False):
        info = block.get("evidence")
        if not isinstance(info, dict):
            gate(path + ".evidence", "图、表、公式应记录来源或方法")
            return
        status = info.get("kind")
        if not isinstance(status, str) or status not in EVIDENCE_STATUS:
            err(path + ".evidence.kind", "应为 source/calculated/design/schematic/demo")
        if not _text(info.get("source")):
            gate(path + ".evidence.source", "应提供可定位来源或设计依据")
        if status == "calculated" and not _text(info.get("method")):
            gate(path + ".evidence.method", "应记录计算方法及输入")
        if status == "demo":
            gate(path + ".evidence.kind", "演示数据不得作为正式工程成果")
        if synthetic:
            if final and status != "schematic":
                err(path + ".params", "simkit 生成示意数据，不是工程模拟结果；真实结果须引用外部图文件")
            if status == "schematic" and "示意" not in str(block.get("caption", "")):
                gate(path + ".caption", "示意图标题必须明确标注‘示意’")

    def inspect_blocks(container, path):
        blocks = list(obj_list(container, "blocks", path))
        for block, here in blocks:
            typ = block.get("type")
            if not isinstance(typ, str) or typ not in VALID_BLOCKS:
                err(here + ".type", "未知或缺失的 block 类型")
                continue
            for field in ("text", "title", "items", "caption", "note", "header", "rows"):
                scan_ref(block.get(field), here + "." + field)
            if typ in ("fig", "table", "eq"):
                count = {"fig": "figures", "table": "tables", "eq": "equations"}[typ]
                result["counts"][count] += 1
                kind = "tab" if typ == "table" else typ
                key = block.get("key")
                if not isinstance(key, str) or not KEY.fullmatch(key):
                    err(here + ".key", "缺少有效唯一 key")
                elif (kind, key) in defs:
                    err(here + ".key", "%s:%s 已定义于 %s" % (kind, key, defs[(kind,key)]))
                else:
                    defs[(kind, key)] = here
            if typ in ("fig", "table") and not _text(block.get("caption")):
                err(here + ".caption", "图表题不能为空")
            if typ in ("p", "quote", "eq", "callout") and not _text(block.get("text")):
                err(here + ".text", "正文不能为空")
            if typ in ("h3", "h4") and not _text(block.get("title")):
                err(here + ".title", "标题不能为空")
            if typ == "bullets" and (not isinstance(block.get("items"), list) or any(not _text(x) for x in block["items"])):
                err(here + ".items", "必须为文本数组")
            if typ == "h3" and ".sections[" not in path:
                err(here, "三级标题应位于二级小节内")
            if typ == "fig":
                filepath, params = block.get("path"), block.get("params")
                synthetic = False
                if bool(filepath) == bool(params):
                    err(here, "图必须且只能提供 path 或 params")
                elif filepath:
                    if not _text(filepath):
                        err(here + ".path", "必须为本地文件路径")
                    elif check_files and not (Path(base) / filepath).is_file():
                        err(here + ".path", "图片文件不存在: " + filepath)
                elif params:
                    if not isinstance(params, dict):
                        err(here + ".params", "必须为图型参数对象")
                    else:
                        ftype = params.get("type")
                        if not isinstance(ftype, str) or ftype not in registry:
                            err(here + ".params.type", "未知图型: " + str(ftype))
                        else:
                            accepted, required, synthetic = registry[ftype]
                            fields = set(params) - {"type"}
                            for k in sorted(required - fields):
                                err(here + ".params." + k, "缺少图型必需参数")
                            for k in sorted(fields - accepted):
                                err(here + ".params." + k, "图型不支持该参数（避免静默忽略）")
                width = block.get("width", 14)
                if not _number(width) or not 0 < width <= 15:
                    err(here + ".width", "图片宽度必须在 0–15 cm 之间")
                if synthetic:
                    warn(here + ".params", "simkit 是示意绘图库，不代表实测或模拟器结果")
                evidence(block, here, synthetic)
            elif typ == "table":
                header, rows = block.get("header"), block.get("rows")
                if not isinstance(header, list) or not header or any(not _scalar(v) for v in header):
                    err(here + ".header", "必须为非空的一维数组")
                elif not isinstance(rows, list):
                    err(here + ".rows", "必须为二维数组")
                else:
                    for i, row in enumerate(rows):
                        if not isinstance(row, list) or len(row) != len(header) or any(not _scalar(v) for v in row):
                            err("%s.rows[%d]" % (here, i), "列数或单元格数据类型与表头不符")
                    if not rows:
                        gate(here + ".rows", "表格没有数据行")
                    widths = block.get("widths")
                    if widths is not None and (not isinstance(widths, list) or len(widths) != len(header) or any(not _number(v) or v <= 0 for v in widths)):
                        err(here + ".widths", "宽度必须是与表头同列数的正数数组")
                evidence(block, here)
            elif typ == "eq":
                evidence(block, here)
        return len(blocks)

    for field in ("chapters", "appendix"):
        for chap, where in obj_list(doc, field, "$"):
            if field == "chapters":
                if chap.get("appendix"):
                    err(where + ".appendix", "附录必须放入顶层 appendix，不应静默跳过章节")
                    continue
                result["counts"]["chapters"] += 1
            else:
                letter = chap.get("letter", "A")
                if not isinstance(letter, str) or not re.fullmatch("[A-Z]", letter) or letter in appendix_letters:
                    err(where + ".letter", "附录字母必须是唯一的大写 A–Z")
                else:
                    appendix_letters.add(letter)
            if not _text(chap.get("title")):
                gate(where + ".title", "章节标题不能为空")
            nblocks = 0
            for section, path in obj_list(chap, "sections", where):
                result["counts"]["sections"] += 1
                if not _text(section.get("title")):
                    gate(path + ".title", "小节标题不能为空")
                count = inspect_blocks(section, path)
                nblocks += count
                if not count:
                    gate(path + ".blocks", "小节尚无正文或图表")
            nblocks += inspect_blocks(chap, where)
            if not nblocks:
                gate(where, "章节尚无内容")
    if not result["counts"]["chapters"]:
        err("$.chapters", "必须至少有一章正文")
    for token, path in refs:
        if token not in defs:
            err(path, "未定义引用 [[%s:%s]]" % token)
    result["references"] = len(refs)
    return doc, result


def print_report(report):
    print(json.dumps(report, ensure_ascii=False, indent=2))
