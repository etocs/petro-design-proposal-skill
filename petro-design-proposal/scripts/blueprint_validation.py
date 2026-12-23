"""Pure blueprint intake, data-card expansion and structural checks.

Checks are deliberately independent of Word/matplotlib so the intake can run
on any Python installation. They do not establish engineering correctness.
"""
import copy
import math
import re
from pathlib import Path, PureWindowsPath

IDENT = re.compile(r"^[A-Za-z0-9_-]+$")
DATA_REF = re.compile(r"\[\[data:([A-Za-z0-9_-]+)(?::(source|status))?\]\]")
PENDING = re.compile(r"(待补充|待核实|待完善|\bTODO\b|\bXXX\b|？？)", re.I)
STATES = {"verified", "calculated", "assumed", "missing"}
BLOCK_TYPES = {"p", "quote", "bullets", "h3", "h4", "fig", "table", "eq", "callout", "pagebreak"}
SIM_TYPES = {"reservoir_model_3d", "property_section", "pressure_field", "saturation_field",
             "dfn", "fracture_geometry", "fracture_3d", "stress_borehole", "microseismic",
             "history_match", "flow_regime", "temperature_profile", "response_surface",
             "pvt_envelope", "network_pressure"}
FIG_TYPES = {"flowchart", "process_flow", "strat_column", "crossplot", "relative_perm",
             "pressure_window", "well_trajectory", "well_trajectory_3d", "casing_schematic",
             "gantt", "sensitivity", "bar_compare", "production_forecast", "ipr",
             "well_pattern", "network_topology", "profile_plot", "tornado", "cashflow",
             "risk_matrix", "radar", "histogram", "contour_map", "pie_breakdown"}
TEXT_FIELDS = {
    "p": ("text",), "quote": ("text",), "bullets": ("items",),
    "h3": ("title",), "h4": ("title",), "fig": ("caption", "note", "source"),
    "table": ("caption", "header", "rows", "note", "source"), "eq": ("text", "source"),
    "callout": ("title", "text"),
}

def nonempty(value):
    return isinstance(value, str) and bool(value.strip())

def number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))

def scalar(value):
    return isinstance(value, str) or number(value)

def objects(value, path, report):
    if not isinstance(value, list):
        report["errors"].append(path + ": 应为数组")
        return
    for i, obj in enumerate(value):
        pos = "%s[%d]" % (path, i)
        if not isinstance(obj, dict):
            report["errors"].append(pos + ": 应为对象")
        else:
            yield obj, pos

def expand_data_refs(spec, *, final=False):
    """Deep copy and substitute data refs in authored text, not figure params."""
    resolved = copy.deepcopy(spec)
    report = {"errors": [], "warnings": [], "used_data": {}}
    if not isinstance(resolved, dict):
        report["errors"].append("$: 应为蓝图对象")
        return resolved, report
    card = resolved.get("data_card", {})
    if not isinstance(card, dict):
        report["errors"].append("$.data_card: 应为对象")
        card = {}
    values, sources, states = {}, {}, {}
    if final and not card:
        report["errors"].append("$.data_card: 提交模式须提供关键参数及来源")
    for key, fact in card.items():
        where = "$.data_card." + key
        if not IDENT.fullmatch(key):
            report["errors"].append(where + ": key 仅允许英数字、下划线和连字符")
            continue
        if not isinstance(fact, dict):
            report["errors"].append(where + ": 应为对象")
            continue
        status = fact.get("status")
        value = fact.get("value")
        if not isinstance(status, str) or status not in STATES:
            report["errors"].append(where + ".status: 必须为 verified / calculated / assumed / missing")
            continue
        states[key] = {"verified": "已核实", "calculated": "已计算", "assumed": "假设", "missing": "未核实"}[status]
        sources[key] = fact.get("source") or fact.get("rationale") or "未提供"
        if not isinstance(sources[key], str):
            report["errors"].append(where + ".source: 应为字符串")
            sources[key] = "来源无效"
        label = fact.get("label") or key
        if not isinstance(label, str):
            report["errors"].append(where + ".label: 应为字符串")
            label = key
        unit = fact.get("unit", "")
        if not isinstance(unit, str):
            report["errors"].append(where + ".unit: 应为字符串")
            unit = ""
        if status == "missing":
            if value is not None:
                report["errors"].append(where + ".value: missing 状态应为 null")
            values[key] = ("【待核实：%s】" % label)
            if final:
                report["errors"].append(where + ": 提交模式不允许未核实数据")
            else:
                report["warnings"].append(where + ": 未核实数据")
        else:
            if not scalar(value) or (isinstance(value, str) and not value.strip()):
                report["errors"].append(where + ".value: 应为有限数值或非空字符串")
                continue
            if status in {"verified", "calculated"} and not nonempty(fact.get("source")):
                report["errors"].append(where + ".source: 请记录原始资料位置或具体计算依据")
            if status == "assumed" and not nonempty(fact.get("rationale")):
                report["errors"].append(where + ".rationale: 假设值须说明依据与不确定性")
            values[key] = str(value) + ((" " + unit) if unit else "") + ("（假设）" if status == "assumed" else "")

    def transform(value, where):
        if isinstance(value, list):
            return [transform(item, "%s[%d]" % (where, i)) for i, item in enumerate(value)]
        if not isinstance(value, str):
            return value
        def repl(match):
            key = match.group(1)
            report["used_data"][key] = report["used_data"].get(key, 0) + 1
            if key not in values:
                report["errors"].append(where + ": 未定义或无效的数据引用 " + match.group(0))
                return match.group(0)
            return {"source": sources, "status": states, None: values}[match.group(2)][key]
        text = DATA_REF.sub(repl, value)
        if "[[data:" in text and not DATA_REF.search(text):
            report["errors"].append(where + ": 数据引用格式错误")
        return text

    def fields(obj, names, where):
        for name in names:
            if name in obj:
                obj[name] = transform(obj[name], where + "." + name)

    meta = resolved.get("meta", {})
    if isinstance(meta, dict):
        fields(meta, ("title", "subtitle"), "$.meta")
    fields(resolved, ("summary", "keywords"), "$")
    for group in ("chapters", "appendix"):
        for chapter, where in objects(resolved.get(group, []), "$." + group, report):
            fields(chapter, ("title",), where)
            for section, pos in list(objects(chapter.get("sections", []), where + ".sections", report)) + [(chapter, where)]:
                fields(section, ("title",), pos)
                for block, here in objects(section.get("blocks", []), pos + ".blocks", report):
                    kind = block.get("type")
                    if isinstance(kind, str):
                        fields(block, TEXT_FIELDS.get(kind, ()), here)
    return resolved, report

def validate(spec, base_dir, *, final=False):
    """Return expanded blueprint, location-specific errors and warnings."""
    expanded, report = expand_data_refs(spec, final=final)
    if not isinstance(expanded, dict):
        return expanded, report
    def err(pos, desc):
        report["errors"].append(pos + ": " + desc)
    def warn(pos, desc):
        report["warnings"].append(pos + ": " + desc)
    def check_text(obj, key, pos, required=False):
        if required and not nonempty(obj.get(key)):
            err(pos + "." + key, "应为非空字符串")
        elif key in obj and obj[key] is not None and not isinstance(obj[key], str):
            err(pos + "." + key, "应为字符串")

    meta = expanded.get("meta", {})
    if not isinstance(meta, dict):
        err("$.meta", "应为对象")
        meta = {}
    status = meta.get("document_status")
    if status is not None and (not isinstance(status, str) or status not in {"draft", "demo", "final"}):
        err("$.meta.document_status", "应为 draft、demo 或 final")
    if status != "final":
        if final:
            err("$.meta.document_status", "提交模式需要明确标记 final，不接受 draft/demo/未声明")
        else:
            warn("$.meta.document_status", "仅生成工作稿，未经提交模式核验")
    if meta.get("numbering", "dot") not in ("dot", "hyphen"):
        err("$.meta.numbering", "应为 dot 或 hyphen")
    if "toc_depth" in meta and (type(meta["toc_depth"]) != int or not 1 <= meta["toc_depth"] <= 3):
        err("$.meta.toc_depth", "应为 1—3 的整数")
    if final:
        check_text(meta, "title", "$.meta", True)
        if meta.get("reuse_figs"):
            err("$.meta.reuse_figs", "提交模式禁止复用未验证的图缓存")
    figdir = meta.get("figdir", "figs")
    if not isinstance(figdir, str) or not figdir or Path(figdir).is_absolute() or PureWindowsPath(figdir).drive or ".." in Path(figdir.replace("\\", "/")).parts:
        err("$.meta.figdir", "应为蓝图所在目录内的相对路径")
    else:
        try:
            (Path(base_dir) / figdir).resolve().relative_to(Path(base_dir).resolve())
        except (ValueError, OSError):
            err("$.meta.figdir", "图件目录解析到蓝图目录之外")
    for field in ("summary", "references"):
        value = expanded.get(field, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            err("$." + field, "应为字符串数组")
    if final:
        if not expanded.get("summary"):
            err("$.summary", "提交模式缺少作品说明")
        if not expanded.get("references"):
            err("$.references", "提交模式缺少文献／资料来源")

    letters = set()
    chapter_count = 0
    for group in ("chapters", "appendix"):
        for chap, where in objects(expanded.get(group, []), "$." + group, report):
            if group == "appendix":
                letter = chap.get("letter", "A")
                if not isinstance(letter, str) or not re.fullmatch(r"[A-Z]", letter):
                    err(where + ".letter", "应为单个大写字母")
                elif letter in letters:
                    err(where + ".letter", "附录编号重复")
                else:
                    letters.add(letter)
            else:
                if chap.get("appendix"):
                    continue
                chapter_count += 1
            check_text(chap, "title", where, final)
            parents = list(objects(chap.get("sections", []), where + ".sections", report))
            if not parents and not chap.get("blocks"):
                (err if final else warn)(where, "章节尚无内容")
            for parent, pos in parents + [(chap, where)]:
                if parent is not chap:
                    check_text(parent, "title", pos, final)
                    if not parent.get("blocks"):
                        (err if final else warn)(pos, "小节尚无正文")
                for block, here in objects(parent.get("blocks", []), pos + ".blocks", report):
                    typ = block.get("type")
                    if not isinstance(typ, str) or typ not in BLOCK_TYPES:
                        err(here + ".type", "未知 block 类型: %r" % typ)
                        continue
                    if typ in {"p", "quote", "eq", "callout"}:
                        check_text(block, "text", here, True)
                    if typ in {"h3", "h4"}:
                        check_text(block, "title", here, True)
                    if typ == "bullets":
                        if not isinstance(block.get("items"), list) or not all(isinstance(x, str) for x in block["items"]):
                            err(here + ".items", "应为字符串数组")
                    if typ in {"fig", "table", "eq"}:
                        check_text(block, "source", here)
                        key = block.get("key")
                        if not isinstance(key, str) or not IDENT.fullmatch(key):
                            err(here + ".key", "应为英数字、下划线、连字符组成的唯一 key")
                        if final and not nonempty(block.get("source")):
                            err(here + ".source", "提交模式须记录数据、公式或图件来源")
                    if typ in {"fig", "table"}:
                        check_text(block, "caption", here, final)
                        check_text(block, "note", here)
                    if typ == "table":
                        head = block.get("header")
                        rows = block.get("rows", [])
                        if not isinstance(head, list) or not head or not all(scalar(x) for x in head):
                            err(here + ".header", "应为非空标量数组")
                            continue
                        n = len(head)
                        if not isinstance(rows, list):
                            err(here + ".rows", "应为数组")
                        else:
                            for i, row in enumerate(rows):
                                if not isinstance(row, list) or len(row) != n or not all(scalar(x) for x in row):
                                    err("%s.rows[%d]" % (here, i), "行数据必须含 %d 个标量单元格" % n)
                        widths = block.get("widths")
                        if widths is not None and (not isinstance(widths, list) or len(widths) != n or not all(number(x) and x > 0 for x in widths)):
                            err(here + ".widths", "应包含 %d 个正数" % n)
                    if typ == "fig":
                        width = block.get("width", 14)
                        if not number(width) or not 0 < width <= 15:
                            err(here + ".width", "应在 0–15 cm 之间")
                        path, params = block.get("path"), block.get("params")
                        if bool(path) == bool(params):
                            err(here, "图须指定且仅指定 path 或 params 其中之一")
                        elif path:
                            if not isinstance(path, str):
                                err(here + ".path", "应为字符串")
                            elif not (Path(base_dir) / path).is_file():
                                err(here + ".path", "图片文件不存在: " + path)
                        else:
                            ft = params.get("type") if isinstance(params, dict) else None
                            if not isinstance(ft, str) or ft not in FIG_TYPES | SIM_TYPES:
                                err(here + ".params.type", "未知图型")
                            elif ft in SIM_TYPES:
                                if final:
                                    err(here + ".params.type", "内置仿真图为合成示意，不得作为实际工程模拟成果提交；请引用真实结果图")
                                else:
                                    warn(here + ".params.type", "合成示意图，非实际模拟成果")
    if chapter_count == 0:
        err("$.chapters", "至少需要一个章")
    if final:
        def pending(value, pos):
            if isinstance(value, str) and PENDING.search(value):
                err(pos, "提交模式仍含未完成占位符")
            elif isinstance(value, list):
                for i, item in enumerate(value):
                    pending(item, "%s[%d]" % (pos, i))
            elif isinstance(value, dict):
                for key, item in value.items():
                    pending(item, pos + "." + key)
        pending(expanded, "$")
    report["errors"] = list(dict.fromkeys(report["errors"]))
    report["warnings"] = list(dict.fromkeys(report["warnings"]))
    return expanded, report
