# -*- coding: utf-8 -*-
"""Evidence-first blueprint preparation; no plotting or Word dependency."""
import ast
from functools import lru_cache
from copy import deepcopy
from math import isfinite
from pathlib import Path
import re

GROUPS = {"comprehensive": "综合组", "reservoir": "单项组（油气藏）",
          "drilling": "单项组（钻完井）", "production": "单项组（采油气）",
          "surface": "单项组（地面）"}
METRICS = {
    "block": ("区块名称", ""), "design_rate": ("设计日处理/产量规模", "m³/d"),
    "well_count": ("设计井数", "口"), "design_depth": ("代表井设计井深", "m"),
    "reservoir_pressure": ("代表层地层压力", "MPa"), "total_investment": ("总投资", "万元"),
    "plateau_years": ("稳产期", "a"), "recoverable_gas": ("可采天然气储量", "m³"),
}
# Core interfaces should be recorded even if the competition brief excludes them.
# A not_applicable status requires an explicit scope reason, not a guessed value.
STATUSES = {"provided", "calculated", "assumption", "missing", "not_applicable"}
BLOCKS = {"p", "bullets", "h3", "h4", "fig", "table", "eq", "callout", "pagebreak", "quote"}
DATA_RE = re.compile(r"\[\[data:([A-Za-z0-9_-]+)\]\]")
KEY_RE = re.compile(r"[A-Za-z0-9_-]+")
PLACEHOLDER = re.compile(r"待补数据|待补充|待完善|待核实|(?<![A-Za-z])(?:TODO|XXX)(?![A-Za-z])|【待")
SIM_TYPES = {"reservoir_model_3d", "property_section", "pressure_field", "saturation_field",
             "dfn", "fracture_geometry", "fracture_3d", "stress_borehole", "microseismic",
             "history_match", "flow_regime", "temperature_profile", "response_surface",
             "pvt_envelope", "network_pressure"}
FIG_TYPES = {"flowchart", "process_flow", "strat_column", "crossplot", "relative_perm",
             "pressure_window", "well_trajectory", "well_trajectory_3d", "casing_schematic",
             "gantt", "sensitivity", "bar_compare", "production_forecast", "ipr",
             "well_pattern", "network_topology", "profile_plot", "tornado", "cashflow",
             "risk_matrix", "radar", "histogram", "contour_map", "pie_breakdown"}


def empty_card():
    return {k: {"label": label, "unit": unit, "status": "missing", "value": None,
                "source": ""} for k, (label, unit) in METRICS.items()}


def filled_string(v):
    return isinstance(v, str) and bool(v.strip())


def value_valid(v):
    if isinstance(v, bool) or v is None:
        return False
    if isinstance(v, (int, float)):
        try:
            return isfinite(v)
        except OverflowError:
            return False
    if isinstance(v, str):
        return bool(v.strip())
    return isinstance(v, list) and bool(v) and all(value_valid(x) for x in v)


def card_report(card):
    errors, warnings = [], []
    if not isinstance(card, dict):
        return ["$.data: 应为对象"], warnings
    for key, item in card.items():
        where = "$.data." + str(key)
        if not KEY_RE.fullmatch(str(key)) or not isinstance(item, dict):
            errors.append(where + ": 应为合法 key 和数据项对象")
            continue
        status = item.get("status")
        if not isinstance(status, str) or status not in STATUSES:
            errors.append(where + ".status: 取值不合法")
            continue
        if not filled_string(item.get("label")) or not isinstance(item.get("unit"), str):
            errors.append(where + ": label 和 unit 为必填字符串")
        if status in ("missing", "not_applicable"):
            if item.get("value") is not None:
                errors.append(where + ".value: 缺失或不适用项不能填入数值")
            if status == "missing":
                warnings.append(where + ": 待补数据")
            elif not filled_string(item.get("reason")):
                errors.append(where + ".reason: 不适用必须说明边界理由")
            continue
        if not value_valid(item.get("value")):
            errors.append(where + ".value: 应为非空、有限的数值、字符串或数据数组")
        if not filled_string(item.get("source")):
            errors.append(where + ".source: 须指出赛题页码/表格、原始文件或计算记录")
        if status == "assumption" and not filled_string(item.get("reason")):
            errors.append(where + ".reason: 假设须解释适用依据和范围")
        if status == "calculated":
            if not filled_string(item.get("method")):
                errors.append(where + ".method: 计算值须说明方法")
            deps = item.get("inputs")
            if not isinstance(deps, list) or not deps or not all(filled_string(d) for d in deps):
                errors.append(where + ".inputs: 计算值须列出输入数据 key")
            else:
                for dep in deps:
                    if not isinstance(card.get(dep), dict) or card[dep].get("status") in ("missing", "not_applicable"):
                        errors.append(where + ".inputs: 输入数据缺失/不适用: " + dep)

    checked = set()
    def visit(k, stack):
        if k in stack:
            errors.append("$.data." + k + ": 计算依赖循环 " + " → ".join(stack + [k]))
            return
        if k in checked:
            return
        item = card.get(k)
        if isinstance(item, dict) and item.get("status") == "calculated":
            deps = item.get("inputs")
            if isinstance(deps, list):
                for d in deps:
                    if isinstance(d, str):
                        visit(d, stack + [k])
        checked.add(k)
    for key in card:
        visit(str(key), [])
    return errors, warnings


def metric_display(key, item):
    label = str(item.get("label") or key)
    status = item.get("status")
    if status == "missing":
        return "【待补数据：" + label + "】"
    if status == "not_applicable":
        return "不适用（" + str(item.get("reason", "")) + "）"
    value = item.get("value")
    if isinstance(value, list):
        value = "、".join(map(str, value))
    result = " ".join(str(x) for x in (value, item.get("unit")) if x not in ("", None))
    if status == "assumption":
        result += "（假设值）"
    return result


def _audit_appendix(spec, card):
    if not card:
        return
    used = {str(a.get("letter", "A")) for a in spec["appendix"] if isinstance(a, dict)}
    letters = (chr(n) for n in range(ord("A"), ord("Z")+1))
    letter = next((a for a in letters if a not in used), None)
    if letter is None:
        return
    labels = {"provided": "已提供", "calculated": "计算值", "assumption": "假设",
              "missing": "缺失", "not_applicable": "不适用"}
    rows = []
    for key, item in card.items():
        if not isinstance(item, dict):
            continue
        provenance = "；".join(str(item[k]) for k in ("source", "method", "reason") if item.get(k))
        if item.get("inputs") and isinstance(item["inputs"], list):
            provenance += "；输入：" + "、".join(map(str, item["inputs"]))
        try:
            status = labels.get(item.get("status"), "无效")
        except TypeError:
            status = "无效"
        rows.append([item.get("label", key), metric_display(key, item), status,
                     provenance or "—"])
    spec["appendix"].append({"letter": letter, "title": "附录%s  数据与依据" % letter,
                             "blocks": [{"type": "table", "key": "__project_data_audit",
                                         "caption": "项目数据卡与依据",
                                         "header": ["指标", "数值/单位", "状态", "资料定位/方法/理由"],
                                         "rows": rows, "widths": [3, 3, 2, 7]}]})


@lru_cache(maxsize=2)
def plot_signatures(module):
    """Read the repository's local plotting signature, without executing it."""
    file = Path(__file__).with_name(module + ".py")
    root = ast.parse(file.read_text(encoding="utf8"))
    signatures = {}
    for fn in root.body:
        if not isinstance(fn, ast.FunctionDef):
            continue
        pos = [a.arg for a in fn.args.posonlyargs + fn.args.args]
        kw = [a.arg for a in fn.args.kwonlyargs]
        required = set(pos[:len(pos) - len(fn.args.defaults)])
        required.update(a for a, default in zip(kw, fn.args.kw_defaults) if default is None)
        signatures[fn.name] = (set(pos + kw) - {"path"}, required - {"path"})
    return signatures


def plot_preflight(params, where):
    kind = params["type"]
    module = "simkit" if kind in SIM_TYPES else "figkit"
    try:
        allowed, required = plot_signatures(module)[kind]
    except (OSError, KeyError, SyntaxError) as exc:
        return [where + ": 无法解析图型参数规范：" + str(exc)]
    given = set(params) - {"type"}
    errors = []
    for key in sorted(required - given):
        errors.append(where + "." + key + ": 缺少绘图必需参数")
    for key in sorted(given - allowed):
        errors.append(where + "." + key + ": 图型不支持该参数")
    # Most frequent mismatched experiments; check lengths instead of guessing/padding.
    primary = {"crossplot": ("x", ("y",)), "relative_perm": ("sw", ("krw", "kro")),
               "pressure_window": ("depth", ("pore", "frac", "collapse", "mud")),
               "production_forecast": ("years", ("gas", "water")),
               "profile_plot": ("distance", ("pressure", "temperature")),
               "cashflow": ("years", ("net", "cumulative")),
               "ipr": ("pwf", ("q",))}.get(kind)
    if primary:
        key, others = primary
        x = params.get(key)
        if isinstance(x, list):
            for col in others:
                values = params.get(col)
                if values is not None and (not isinstance(values, list) or len(values) != len(x)):
                    errors.append(where + "." + col + ": 长度应与 " + key + " 一致")
    if kind in ("sensitivity", "bar_compare", "radar"):
        x = params.get("x" if kind == "sensitivity" else "categories")
        series = params.get("series")
        if not isinstance(x, list) or not isinstance(series, dict) or not series:
            errors.append(where + ": 必须提供非空系列和横轴数据")
        elif any(not isinstance(v, list) or len(v) != len(x) for v in series.values()):
            errors.append(where + ".series: 各系列长度应与横轴数据一致")
    return errors


def prepare_blueprint(original, base, submission=False, add_audit=True):
    """Return safe copy, structural errors and review warnings. Never writes files."""
    errors, warnings = [], []
    if not isinstance(original, dict):
        return {}, ["$: 蓝图应为对象"], []
    spec = deepcopy(original)
    meta = spec.setdefault("meta", {})
    if not isinstance(meta, dict):
        return spec, ["$.meta: 应为对象"], []
    mode = meta.get("mode", "legacy")
    project = mode == "project"
    if mode not in ("legacy", "project", "demo"):
        errors.append("$.meta.mode: 应为 legacy、project 或 demo")
    if submission and not project:
        errors.append("$.meta.mode: 提交模式仅接受有数据卡的 project 蓝图；演示/旧蓝图应迁移")
    card = spec.get("data", {})
    if project or "data" in spec:
        ce, cw = card_report(card)
        errors.extend(ce)
        (errors if submission else warnings).extend(cw)
    if not isinstance(card, dict):
        card = {}
    if project:
        for key in METRICS:
            if key not in card:
                (errors if submission else warnings).append("$.data." + key + ": 核心接口缺少数据项")
        if not isinstance(meta.get("group"), str) or meta["group"] not in GROUPS:
            errors.append("$.meta.group: 无效组别")
        elif meta.get("category") != GROUPS[meta["group"]]:
            errors.append("$.meta.category: 与 group 不一致")
        if not filled_string(meta.get("title")):
            errors.append("$.meta.title: 缺少题目")
        if meta.get("reuse_figs"):
            warnings.append("$.meta.reuse_figs: 项目模式始终重绘参数图，避免旧数据图污染新版本")
            meta["reuse_figs"] = False
        if not spec.get("summary"):
            (errors if submission else warnings).append("$.summary: 作品说明待编写")
    toc_depth = meta.get("toc_depth", 3)
    if isinstance(toc_depth, bool) or not isinstance(toc_depth, int) or not 1 <= toc_depth <= 4:
        errors.append("$.meta.toc_depth: 应为 1–4 的整数")
    if not isinstance(spec.get("summary", []), list) or not all(isinstance(x, str) for x in spec.get("summary", [])):
        errors.append("$.summary: 应为字符串数组")
    if not isinstance(spec.get("references", []), list) or not all(isinstance(x, str) for x in spec.get("references", [])):
        errors.append("$.references: 应为字符串数组")
    if meta.get("numbering", "dot") not in ("dot", "hyphen"):
        errors.append("$.meta.numbering: 必须为 dot 或 hyphen")

    base = Path(base).resolve()
    figdir = meta.get("figdir", "figs")
    if not filled_string(figdir):
        errors.append("$.meta.figdir: 应为相对目录")
    else:
        try:
            if Path(figdir).is_absolute() or not (base / figdir).resolve().is_relative_to(base):
                errors.append("$.meta.figdir: 不允许在蓝图所在目录以外自动写图")
        except AttributeError:  # Python 3.8
            try:
                (base / figdir).resolve().relative_to(base)
                if Path(figdir).is_absolute():
                    raise ValueError
            except ValueError:
                errors.append("$.meta.figdir: 不允许在蓝图所在目录以外自动写图")
        except OSError as exc:
            errors.append("$.meta.figdir: " + str(exc))

    def reference(key, where, raw=False):
        item = card.get(key)
        if not isinstance(item, dict):
            errors.append(where + ": 未定义的数据引用 " + key)
            return None if raw else "【未定义数据：" + key + "】"
        if raw:
            if item.get("status") not in ("provided", "calculated", "assumption") or not value_valid(item.get("value")):
                errors.append(where + ": 图表参数所需数据缺失或不适用：" + key)
                return None
            return deepcopy(item["value"])
        if submission and item.get("status") == "missing":
            errors.append(where + ": 引用缺失数据 " + key)
        return metric_display(key, item)

    def replace(v, where):
        if isinstance(v, str):
            new = DATA_RE.sub(lambda m: reference(m.group(1), where), v)
            if "[[data:" in new:
                errors.append(where + ": 数据引用语法不正确")
            if submission and PLACEHOLDER.search(new):
                errors.append(where + ": 存在未解决占位内容")
            return new
        if isinstance(v, list):
            return [replace(x, "%s[%d]" % (where, i)) for i, x in enumerate(v)]
        if isinstance(v, dict):
            if set(v) == {"$metric"}:
                if not isinstance(v["$metric"], str):
                    errors.append(where + ": $metric 应为数据 key 字符串")
                    return None
                return reference(v["$metric"], where, raw=True)
            return {k: replace(x, where + "." + k) for k, x in v.items()}
        return v

    # 不解析原始 data/source 路径、状态字段，避免来源文字被误判为正文。
    for key in ("summary", "keywords", "chapters", "appendix", "references"):
        if key in spec:
            spec[key] = replace(spec[key], "$." + key)
    if submission:
        for key, v in meta.items():
            if isinstance(v, str) and PLACEHOLDER.search(v):
                errors.append("$.meta." + key + ": 存在未解决占位内容")

    def array(obj, key, where):
        value = obj.get(key, [])
        if not isinstance(value, list):
            errors.append(where + "." + key + ": 应为数组")
            return []
        return value

    def blocks(obj, where):
        bs = array(obj, "blocks", where)
        for i, b in enumerate(bs):
            p = "%s.blocks[%d]" % (where, i)
            if not isinstance(b, dict):
                errors.append(p + ": 应为对象")
                continue
            typ = b.get("type")
            if not isinstance(typ, str) or typ not in BLOCKS:
                errors.append(p + ".type: 未知类型")
                continue
            required = {"p": "text", "quote": "text", "callout": "text", "eq": "text",
                        "h3": "title", "h4": "title", "fig": "caption", "table": "caption"}
            if typ in required and not filled_string(b.get(required[typ])):
                errors.append(p + "." + required[typ] + ": 应为非空字符串")
            if typ == "bullets" and (not isinstance(b.get("items"), list) or
                                      not all(filled_string(x) for x in b["items"])):
                errors.append(p + ".items: 应为字符串列表")
            if typ == "table":
                header, rows = array(b, "header", p), array(b, "rows", p)
                def scalar(v):
                    return v is not None and isinstance(v, (str, int, float, bool))
                if not header or not all(scalar(x) for x in header):
                    errors.append(p + ".header: 应为非空表头数组")
                for j, row in enumerate(rows):
                    if not isinstance(row, list) or len(row) != len(header) or not all(scalar(x) for x in row):
                        errors.append("%s.rows[%d]: 列数与表头不符或存在非单值单元格" % (p, j))
                widths = b.get("widths")
                if widths is not None and (not isinstance(widths, list) or len(widths) != len(header)
                                           or not all(isinstance(w, (int, float)) and not isinstance(w, bool)
                                                      and isfinite(w) and w > 0 for w in widths)):
                    errors.append(p + ".widths: 应为与表头等长的正数数组")
            if typ == "fig":
                path, params = b.get("path"), b.get("params")
                if bool(path) == bool(params):
                    errors.append(p + ": path 或 params 必须二选一")
                if path:
                    if not filled_string(path) or not (base / path).is_file():
                        errors.append(p + ".path: 图片文件不存在")
                if params:
                    if not isinstance(params, dict) or not filled_string(params.get("type")):
                        errors.append(p + ".params: 图型 type 缺失")
                    elif params["type"] not in SIM_TYPES | FIG_TYPES:
                        errors.append(p + ".params.type: 未实现的图型 " + params["type"])
                    elif project and params["type"] in SIM_TYPES:
                        notice = "该图型可能生成演示模拟场，真实结果应使用经核验的外部软件图件 path"
                        (errors if submission else warnings).append(p + ": " + notice)
                        b["note"] = str(b.get("note", "")) + "；示意图（非经验证数模输出）"
                    if project and isinstance(params, dict) and isinstance(params.get("type"), str) and params["type"] in SIM_TYPES | FIG_TYPES:
                        errors.extend(plot_preflight(params, p + ".params"))
                width = b.get("width", 14)
                if not isinstance(width, (int, float)) or isinstance(width, bool) or not isfinite(width) or width <= 0 or width > 15:
                    errors.append(p + ".width: 应为 0–15 cm 的正数")
            if project and typ in ("fig", "table"):
                source = b.get("source")
                if not filled_string(source):
                    (errors if submission else warnings).append(p + ".source: 图表来源待注明")
                else:
                    b["note"] = "；".join(str(x) for x in (b.get("note"), "来源：" + source) if x)
        return bs

    for group in ("chapters", "appendix"):
        arr = array(spec, group, "$")
        if group == "chapters" and not arr:
            errors.append("$.chapters: 至少需要一章")
        used_letters = set()
        for i, chap in enumerate(arr):
            p = "$.%s[%d]" % (group, i)
            if not isinstance(chap, dict):
                errors.append(p + ": 应为对象")
                continue
            if not filled_string(chap.get("title")) and (project or submission):
                errors.append(p + ".title: 缺少标题")
            if group == "appendix":
                letter = chap.get("letter", "A")
                if not isinstance(letter, str) or not re.fullmatch("[A-Z]", letter):
                    errors.append(p + ".letter: 应为 A–Z 的单个大写字母")
                elif letter in used_letters:
                    errors.append(p + ".letter: 附录字母重复")
                else:
                    used_letters.add(letter)
            blocks(chap, p)
            for j, sec in enumerate(array(chap, "sections", p)):
                q = "%s.sections[%d]" % (p, j)
                if not isinstance(sec, dict):
                    errors.append(q + ": 应为对象")
                    continue
                bs = blocks(sec, q)
                pending = project and sec.get("status") != "ready"
                if pending or project and not bs:
                    (errors if submission else warnings).append(q + ": 待编写/审核")
                    if not submission:
                        sec["blocks"] = list(bs) + [{"type": "callout", "title": "草稿",
                                                       "text": "尚未完成；请补齐数据、计算与论证后将 status 改为 ready。"}]
    if project and add_audit and not errors:
        spec.setdefault("appendix", [])
        _audit_appendix(spec, card)
    return spec, errors, warnings
