"""Evidence-first proposal preparation: no rendering dependencies.

Data validation can establish structure and traceability, not engineering truth,
competition compliance, or whether a human has actually approved a document.
"""
import argparse
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path

from blueprint_refs import crossref_report

GROUPS = {
    "comprehensive": "综合组",
    "reservoir": "单项组·油气藏工程",
    "drilling": "单项组·钻完井工程",
    "production": "单项组·采油气工程",
    "surface": "单项组·地面工程",
}
# Scaffolds intentionally contain no engineering claims or numerical assumptions.
COMPREHENSIVE = [
    ("总论", "赛题解读与设计目标|资料与边界条件|总体路线|各专业接口与主要指标|方案实施与创新"),
    ("油气藏工程", "资料与地质认识|流体与温压|储量及不确定性|建模与模拟|开发方式及候选方案|井网与产能|开发指标和风险"),
    ("钻完井工程", "设计输入与工程地质|难点与对策|井身结构与校核|轨迹与防碰|钻具与钻井液|固井与质量控制|井控与应急|进度与投资"),
    ("采油气工程", "输入条件与设计边界|完井与管柱|储层改造方案|生产工艺与节点分析|腐蚀结垢及风险|生产制度与投资"),
    ("地面工程", "设计依据与规模|集输管网|站场及处理工艺|水处理|配套工程|总图与工程量|投资"),
    ("HSE 与经济评价", "HSE与环境影响|风险与应急管理|工程投资|成本及现金流|经济与敏感性|结论与实施建议"),
]
SINGLE = {
    "reservoir": [("地质与流体认识", "资料|储层特征|流体与温压"), ("储量与建模", "计算依据|储量|模型"), ("开发方案", "候选方案|预测与比选|不确定性"), ("实施评价", "实施部署|风险|经济接口")],
    "drilling": [("工程地质条件", "地层及输入|工程风险"), ("井身与轨迹", "设计依据|井身结构|轨迹与校核"), ("钻固井设计", "钻具及流体|水力与固井|质量验证"), ("作业与投资评价", "井控与应急|进度|投资")],
    "production": [("井况与流体", "输入参数|设计边界"), ("完井与改造", "完井方式|候选方案|评价依据"), ("生产工艺", "生产能力|节点分析|生产制度"), ("完整性与投资", "腐蚀及风险|监测|投资")],
    "surface": [("设计规模与条件", "基础数据|设计规模"), ("集输与站场", "管网方案|工艺比选"), ("处理及配套", "气水处理|公用工程|自动化"), ("布置与投资", "总图及接口|工程量|HSE与投资")],
}
TOKEN = re.compile(r"\{\{(param|value):([A-Za-z0-9_-]+)\}\}")
ID = re.compile(r"[A-Za-z0-9_-]+\Z")
SIM_TYPES = {
    "reservoir_model_3d", "property_section", "pressure_field", "saturation_field",
    "dfn", "fracture_geometry", "fracture_3d", "stress_borehole", "microseismic",
    "history_match", "flow_regime", "temperature_profile", "response_surface",
    "pvt_envelope", "network_pressure",
}
FIG_TYPES = {
    "flowchart", "process_flow", "strat_column", "crossplot", "relative_perm",
    "pressure_window", "well_trajectory", "well_trajectory_3d", "casing_schematic",
    "gantt", "sensitivity", "bar_compare", "production_forecast", "ipr",
    "well_pattern", "network_topology", "profile_plot", "tornado", "cashflow",
    "risk_matrix", "radar", "histogram", "contour_map", "pie_breakdown",
}
BLOCK_TYPES = {"p", "quote", "bullets", "h3", "h4", "fig", "table", "eq", "pagebreak", "callout"}
CLAIMS = {"p", "quote", "bullets", "fig", "table", "eq", "callout"}


def scaffold(group="comprehensive", title="", competition=""):
    if group not in GROUPS:
        raise ValueError("未知组别: %s" % group)
    parts = COMPREHENSIVE if group == "comprehensive" else [
        ("设计依据与接口", "赛题及交付要求|资料清单与缺口|专业输入与输出"),
        *SINGLE[group],
    ]
    return {
        "schema_version": 2,
        "meta": {"mode": "project", "category": GROUPS[group], "title": title,
                 "competition": competition, "team_no": "", "date": "",
                 "numbering": "dot", "toc_depth": 3, "figdir": "figs", "reuse_figs": False},
        "sources": {},
        "parameters": {
            "well_count": {"value": None, "unit": "口", "status": "pending", "source": "", "basis": ""},
            "well_depth": {"value": None, "unit": "m", "status": "pending", "source": "", "basis": ""},
            "production": {"value": None, "unit": "", "status": "pending", "source": "", "basis": ""},
            "pressure": {"value": None, "unit": "MPa", "status": "pending", "source": "", "basis": ""},
            "investment": {"value": None, "unit": "", "status": "pending", "source": "", "basis": ""},
        },
        "summary": [],
        "summary_sources": [],
        "chapters": [{"title": ch, "sections": [{"title": sec, "blocks": []}
                    for sec in sections.split("|")]} for ch, sections in parts],
        "appendix": [{"letter": "A", "title": "附录A  计算与来源记录",
                      "sections": [{"title": "计算文件与复核记录", "blocks": []}]}],
        "references": [],
    }


def _scalar(value):
    return isinstance(value, (str, bool, int, float)) and not (
        isinstance(value, float) and not math.isfinite(value)
    )


def _nonempty(val):
    return isinstance(val, str) and bool(val.strip())


def _id(val):
    return isinstance(val, str) and bool(ID.fullmatch(val))


def _write_json(path, obj, overwrite=False):
    """Write a complete JSON file atomically; don't overwrite by default."""
    path = Path(path)
    if path.exists() and not overwrite:
        raise FileExistsError("%s 已存在；使用 --force 明确覆盖" % path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Temp sibling also enables atomic replacement on the same filesystem.
    fd, tmp = tempfile.mkstemp(prefix="." + path.name, suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write("\n")
        if overwrite:
            os.replace(tmp, path)
        else:
            # O_EXCL semantics without exposing partially written JSON.
            # os.link is available for ordinary local NTFS/POSIX filesystems.
            os.link(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def load(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f, parse_constant=lambda x: (_ for _ in ()).throw(ValueError("禁止非有限数: " + x)))


def prepare(spec, base_dir, *, release=False):
    """Return (resolved copy, audit report). The original remains unchanged."""
    errors, warnings = [], []
    used, evidence_usage = set(), set()
    parameter_uses, evidence_links = [], []
    def err(path, message):
        errors.append({"path": path, "message": message})
    def warn(path, message):
        warnings.append({"path": path, "message": message})
    def gate(path, message):
        (err if release else warn)(path, message)
    def mapping(value, path):
        if not isinstance(value, dict):
            err(path, "应为对象")
            return {}
        return value
    def sequence(value, path):
        if not isinstance(value, list):
            err(path, "应为数组")
            return []
        return value
    spec = mapping(spec, "$")
    meta = mapping(spec.get("meta", {}), "$.meta")
    mode = meta.get("mode", "legacy")
    if release and mode != "project":
        err("$.meta.mode", "正式候选稿必须为 project，演示/旧蓝图不能直接作为正式候选稿")
    if meta.get("numbering", "dot") not in ("dot", "hyphen"):
        err("$.meta.numbering", "只支持 dot 或 hyphen")
    depth = meta.get("toc_depth", 3)
    if not isinstance(depth, int) or isinstance(depth, bool) or not 1 <= depth <= 3:
        err("$.meta.toc_depth", "应为 1–3 的整数")
    for field in ("title", "competition", "category"):
        if field in meta and not isinstance(meta[field], str):
            err("$.meta." + field, "应为字符串")
        elif not _nonempty(meta.get(field)):
            gate("$.meta." + field, "尚未填写")
    for field in ("team_no", "unit", "team_name", "leader", "contact", "advisor", "advisor_contact", "date", "originality_statement", "cover_footer"):
        if field in meta and not isinstance(meta[field], str):
            err("$.meta." + field, "应为字符串")
    for i, value in enumerate(sequence(meta.get("team", []), "$.meta.team")):
        team = mapping(value, "$.meta.team[%d]" % i)
        if "name" in team and not isinstance(team["name"], str):
            err("$.meta.team[%d].name" % i, "应为字符串")
    figdir = meta.get("figdir", "figs")
    if not isinstance(figdir, str) or not figdir or Path(figdir).is_absolute() or ".." in Path(figdir).parts:
        err("$.meta.figdir", "应为蓝图目录内的相对路径")
    else:
        try:
            (Path(base_dir) / figdir).resolve().relative_to(Path(base_dir).resolve())
        except ValueError:
            err("$.meta.figdir", "目录不能通过链接跳出项目")
    sources = mapping(spec.get("sources", {}), "$.sources")
    for key, val in sources.items():
        path = "$.sources.%s" % key
        if not _id(key):
            err(path, "来源 ID 只能使用英文字母、数字、下划线和连字符")
        entry = mapping(val, path)
        if not _nonempty(entry.get("title")) or not _nonempty(entry.get("locator")):
            err(path, "来源应填写 title 与 locator（文件/页码、数据表/单元格、URL 或计算文件及版本）")
    def source_ids(raw, path):
        ids = sequence(raw, path)
        result = set()
        for i, key in enumerate(ids):
            if not _id(key) or key not in sources:
                err("%s[%d]" % (path, i), "未知或无效来源 ID")
            else:
                result.add(key)
                evidence_usage.add(key)
        return result
    parameters = mapping(spec.get("parameters", {}), "$.parameters")
    for key, val in parameters.items():
        path = "$.parameters.%s" % key
        if not _id(key):
            err(path, "参数 ID 格式不正确")
        entry = mapping(val, path)
        st = entry.get("status")
        if st not in ("confirmed", "calculated", "assumption", "pending", "not_applicable"):
            err(path, "status 应为 confirmed、calculated、assumption、pending 或 not_applicable")
        if st not in ("pending", "not_applicable") and (not _scalar(entry.get("value")) or isinstance(entry.get("value"), bool)):
            err(path, "有效参数必须有有限数值或字符串")
        if not isinstance(entry.get("unit", ""), str):
            err(path, "unit 应为字符串")
        if st in ("confirmed", "calculated", "assumption"):
            keysrc = entry.get("source")
            if not _id(keysrc) or keysrc not in sources:
                gate(path, "缺少有效来源 source")
            if st in ("calculated", "assumption") and not _nonempty(entry.get("basis")):
                gate(path, "计算值或假设值必须说明 basis")
        if st == "pending" and release:
            err(path, "未决参数必须填写或说明不适用")
        if st == "not_applicable" and not _nonempty(entry.get("basis")):
            gate(path, "不适用必须说明理由")
    def resolve(value, path):
        if isinstance(value, list):
            return [resolve(v, "%s[%d]" % (path, i)) for i, v in enumerate(value)]
        if isinstance(value, dict):
            return {k: resolve(v, "%s.%s" % (path, k)) for k, v in value.items()}
        if not isinstance(value, str):
            return value
        match = TOKEN.fullmatch(value)
        def replacement(m):
            kind, key = m.groups()
            used.add(key)
            parameter_uses.append({"path": path, "parameter": key, "kind": kind})
            if key not in parameters:
                err(path, "未定义参数 %s" % key)
                return "[未知参数:%s]" % key
            entry = parameters[key]
            if not isinstance(entry, dict):
                return "[无效参数:%s]" % key
            if entry.get("status") in ("pending", "not_applicable") or entry.get("value") is None:
                gate(path, "引用了无有效值的参数 %s" % key)
                if kind == "value":
                    err(path, "数值令牌必须有可用值")
                return "[待补:%s]" % key
            val = entry.get("value")
            src = entry.get("source")
            if _id(src) and src in sources:
                evidence_usage.add(src)
            if kind == "value":
                if not match:
                    err(path, "{{value:...}} 必须占据整个 JSON 值")
                return val
            value_text = str(val)
            unit = entry.get("unit")
            if isinstance(unit, str) and unit:
                value_text += " " + unit
            if entry.get("status") == "assumption":
                value_text += "（假设）"
            return value_text
        if match and match.group(1) == "value":
            return replacement(match)
        cleaned = TOKEN.sub(lambda m: str(replacement(m)), value)
        if "{{param:" in cleaned or "{{value:" in cleaned:
            err(path, "参数令牌语法不完整")
        return cleaned
    # Resolve only rendered/workflow fields, not the definitions or identifiers.
    resolved = dict(spec)
    for field in ("summary", "chapters", "appendix"):
        if field in spec:
            resolved[field] = resolve(spec[field], "$." + field)
    summary = sequence(resolved.get("summary", []), "$.summary")
    if not summary:
        gate("$.summary", "未填写作品说明")
    if any(not _nonempty(v) for v in summary):
        err("$.summary", "每段作品说明应为非空字符串")
    if summary and not source_ids(spec.get("summary_sources", []), "$.summary_sources"):
        gate("$.summary_sources", "作品说明需要列出来源")
    keywords = spec.get("keywords")
    if keywords is not None and not isinstance(keywords, str) and not (
        isinstance(keywords, list) and all(isinstance(v, str) for v in keywords)
    ):
        err("$.keywords", "应为字符串或字符串数组")
    for i, v in enumerate(sequence(spec.get("references", []), "$.references")):
        if not isinstance(v, str):
            err("$.references[%d]" % i, "应为字符串")

    def blocks(raw, path, inherited):
        count = 0
        for i, value in enumerate(sequence(raw, path)):
            here = "%s[%d]" % (path, i)
            b = mapping(value, here)
            typ = b.get("type")
            if not isinstance(typ, str) or typ not in BLOCK_TYPES:
                err(here, "未知 block 类型")
                continue
            evidence = inherited | source_ids(b.get("sources", []), here + ".sources")
            if typ in CLAIMS:
                count += 1
                evidence_links.append({"path": here, "sources": sorted(evidence)})
                if not evidence:
                    gate(here, "内容未关联来源；可在本节/本章或 block 的 sources 填 ID")
            def string(field):
                if not _nonempty(b.get(field)):
                    err(here + "." + field, "应为非空字符串")
            if typ in ("p", "quote", "eq", "callout"):
                string("text")
            if typ in ("h3", "h4"):
                string("title")
            if typ == "bullets":
                if not sequence(b.get("items", []), here + ".items") or not all(
                    _nonempty(v) for v in b.get("items", []) if isinstance(b.get("items"), list)
                ):
                    err(here + ".items", "必须有非空项目")
            if typ in ("fig", "table"):
                string("caption")
            if typ == "table":
                header = sequence(b.get("header", []), here + ".header")
                if not header or any(not _scalar(v) for v in header):
                    err(here + ".header", "必须有有效列名")
                rows = sequence(b.get("rows", []), here + ".rows")
                if not rows:
                    gate(here + ".rows", "没有数据行")
                for j, row in enumerate(rows):
                    row = sequence(row, "%s.rows[%d]" % (here, j))
                    if len(row) != len(header) or any(not _scalar(v) for v in row):
                        err("%s.rows[%d]" % (here, j), "单元格类型或列数与 header 不一致")
                if "widths" in b:
                    widths = sequence(b["widths"], here + ".widths")
                    if len(widths) != len(header) or any(
                        not isinstance(w, (float, int)) or isinstance(w, bool) or not math.isfinite(w) or w <= 0 for w in widths
                    ):
                        err(here + ".widths", "每列应有一个正的有限宽度")
            if typ == "fig":
                width = b.get("width", 14)
                if not isinstance(width, (float, int)) or isinstance(width, bool) or not math.isfinite(width) or not 0 < width <= 15:
                    err(here + ".width", "图宽应为 0–15 cm 范围内的正数")
                has_path = _nonempty(b.get("path"))
                has_params = isinstance(b.get("params"), dict)
                if has_path == has_params:
                    err(here, "必须且只能指定 path 或 params")
                elif has_path:
                    image = Path(base_dir) / b["path"]
                    if not image.is_file():
                        err(here + ".path", "图片不存在: %s" % b["path"])
                else:
                    plot = b["params"].get("type")
                    if not isinstance(plot, str) or plot not in FIG_TYPES | SIM_TYPES:
                        err(here + ".params.type", "未知图型")
                    elif plot in SIM_TYPES:
                        if b.get("role") != "illustration":
                            gate(here, "simkit 为示意图，不是实测/仿真软件结果；标注 role=illustration 或引用真实导出图")
                        elif release and not any("示意" in str(b.get(f, "")) for f in ("caption", "note")):
                            err(here, "示意图的题注或注释必须明确含“示意”")
            for field in ("note", "caption", "title"):
                if field in b and not (field == "note" and b[field] is None) and not isinstance(b[field], str):
                    err(here + "." + field, "应为字符串")
        return count

    total = 0
    letters = set()
    for group in ("chapters", "appendix"):
        seq = sequence(resolved.get(group, []), "$." + group)
        if group == "chapters" and not seq:
            err("$.chapters", "至少需一章")
        for i, raw in enumerate(seq):
            path = "$.%s[%d]" % (group, i)
            chap = mapping(raw, path)
            if group == "chapters" and chap.get("appendix"):
                err(path, "附录应放在顶层 appendix")
            if group == "appendix":
                letter = chap.get("letter", "A")
                if not isinstance(letter, str) or not re.fullmatch("[A-Z]", letter):
                    err(path + ".letter", "应为单个大写英文字母")
                elif letter in letters:
                    err(path + ".letter", "附录编号重复")
                else:
                    letters.add(letter)
            if not _nonempty(chap.get("title")):
                err(path + ".title", "章标题不能为空")
            ev = source_ids(chap.get("sources", []), path + ".sources")
            cnt = blocks(chap.get("blocks", []), path + ".blocks", ev)
            for j, raw_sec in enumerate(sequence(chap.get("sections", []), path + ".sections")):
                sp = "%s.sections[%d]" % (path, j)
                sec = mapping(raw_sec, sp)
                if not _nonempty(sec.get("title")):
                    err(sp + ".title", "节标题不能为空")
                n = blocks(sec.get("blocks", []), sp + ".blocks", ev | source_ids(sec.get("sources", []), sp + ".sources"))
                cnt += n
                if n == 0:
                    gate(sp, "空节：待写")
            if cnt == 0:
                gate(path, "空章：待写")
            total += cnt
    refs = crossref_report(resolved)
    for e in refs["errors"]:
        err("$", e)
    if release and not total:
        err("$", "没有可交付内容")
    return resolved, {
        "mode": mode, "release_candidate": release and not errors,
        "errors": errors, "warnings": warnings, "content_blocks": total,
        "parameters_used": sorted(used), "sources_used": sorted(evidence_usage),
        "parameter_uses": parameter_uses, "evidence_links": evidence_links,
        "cross_references": refs["references"],
        "limitations": "结构/参数引用/来源登记检查；不验证实际工程计算、来源真实性、赛事规则、PDF 页码或人工复核。",
    }


def main():
    ap = argparse.ArgumentParser(description="生成无虚构数据蓝图、检查结构与数据来源")
    sub = ap.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="初始化空项目蓝图")
    init.add_argument("--group", choices=GROUPS, default="comprehensive")
    init.add_argument("--title", default="")
    init.add_argument("--competition", default="")
    init.add_argument("-o", "--output", default="blueprint.json")
    init.add_argument("--force", action="store_true")
    chk = sub.add_parser("check", help="只读检查，可重定向 JSON 报告")
    chk.add_argument("blueprint")
    chk.add_argument("--release", action="store_true", help="正式候选稿的更严格门禁")
    args = ap.parse_args()
    try:
        if args.command == "init":
            _write_json(args.output, scaffold(args.group, args.title, args.competition), args.force)
            print("OK: %s (无示例工程参数，需填写来源与资料)" % args.output)
            return 0
        _, report = prepare(load(args.blueprint), Path(args.blueprint).resolve().parent, release=args.release)
    except (OSError, ValueError) as exc:
        if args.command == "check":
            print(json.dumps({"errors": [{"path": "$", "message": str(exc)}], "warnings": []}, ensure_ascii=False))
        else:
            print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
