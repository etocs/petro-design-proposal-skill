"""Generate a data-first, explicitly incomplete competition blueprint.

No geological, financial or engineering value is invented. Use --demo only to
generate the old illustrative full-book sample, never for project conclusions.
"""
import argparse
import json
from pathlib import Path
import sys

# A question checklist rather than a fixed page/figure quota. Details remain
# in references/structure-comprehensive.md and structure-single.md.
GENERAL = [
    ("总论", ["赛题范围与设计目标", "资料与数据卡", "方案总体技术路线", "核心指标与跨专业接口", "关键风险及未决事项"]),
    ("油气藏工程方案", ["地质特征与资料评价", "储层与流体性质", "储量评价", "地质建模与数值模拟", "开发方式比选", "井型井网与参数优化", "产能预测与方案优选"]),
    ("钻完井工程方案", ["设计输入与地质风险", "井身结构与井眼轨迹", "钻具与钻井液方案", "固井及井控校核", "进度与投资"]),
    ("采油气工程方案", ["设计输入与接口", "完井与管柱", "储层改造与返排", "生产制度与节点分析", "流动保障与动态管理", "工程投资"]),
    ("地面工程方案", ["设计边界与规模", "集输管网", "站场与处理工艺", "污水及配套工程", "总图布置与工程量", "地面投资"]),
    ("HSE与经济评价", ["风险与环保约束", "投资与成本", "经济评价", "不确定性与敏感性", "实施建议"]),
]

SINGLE = {
    "reservoir": ("油气藏工程", GENERAL[1][1]),
    "drilling": ("钻完井工程", GENERAL[2][1]),
    "production": ("采油气工程", GENERAL[3][1]),
    "surface": ("地面工程", GENERAL[4][1]),
}

# Shared facts are deliberately missing until supplied or derived from evidence.
FACTS = {
    "block": ("区块名称", ""),
    "reservoir_pressure": ("原始地层压力", "MPa"),
    "reservoir_temperature": ("地层温度", "℃"),
    "reservoir_depth": ("设计层位垂深", "m"),
    "geologic_reserves": ("地质储量", "10⁸ m³"),
    "recoverable_reserves": ("可采储量", "10⁸ m³"),
    "well_count": ("设计井数", "口"),
    "well_depth": ("设计井深", "m"),
    "single_well_rate": ("单井设计日产量", "m³/d"),
    "peak_rate": ("设计峰值日产量", "m³/d"),
    "wellhead_pressure": ("设计井口压力", "MPa"),
    "processing_capacity": ("地面设计处理规模", "m³/d"),
    "total_investment": ("总投资", "万元"),
    "irr": ("内部收益率", "%"),
}

SINGLE_FACTS = {
    "reservoir": {"block", "reservoir_pressure", "reservoir_temperature", "reservoir_depth",
                  "geologic_reserves", "recoverable_reserves", "well_count", "single_well_rate", "peak_rate"},
    "drilling": {"block", "reservoir_pressure", "reservoir_temperature", "reservoir_depth",
                 "well_count", "well_depth", "total_investment"},
    "production": {"block", "reservoir_pressure", "reservoir_temperature", "well_count",
                   "well_depth", "single_well_rate", "peak_rate", "wellhead_pressure", "total_investment"},
    "surface": {"block", "well_count", "peak_rate", "wellhead_pressure", "processing_capacity", "total_investment"},
}

def default_card(category="comprehensive"):
    return {key: {"label": label, "value": None, "unit": unit,
                  "status": "missing", "source": ""}
            for key, (label, unit) in FACTS.items()
            if category == "comprehensive" or key in SINGLE_FACTS[category]}

def make_section(title):
    return {"title": title, "blocks": [
        {"type": "callout", "title": "待补充", "text":
         "列出本节的资料依据、计算方法、比选或校核结果、结论与上下游接口。缺失数据保留未决，不填示例数值。"}]}

def build(category="comprehensive", title="", supplied=None):
    if category != "comprehensive" and category not in SINGLE:
        raise ValueError("未知组别: " + category)
    card = default_card(category)
    if supplied is not None:
        if not isinstance(supplied, dict):
            raise ValueError("数据卡必须为对象")
        for key, fact in supplied.items():
            if not isinstance(fact, dict):
                raise ValueError("数据卡 %s 必须为对象" % key)
            card[key] = dict(card.get(key, {}), **fact)
    if category == "comprehensive":
        outline = GENERAL
        group = "综合组"
    else:
        name, sections = SINGLE[category]
        outline = [("设计依据与接口", ["赛题范围与设计目标", "资料与数据卡", "上游输入及下游输出"])]
        outline.extend((section, ["输入与依据", "方法与结果", "结论与接口"])
                       for section in sections)
        outline.append(("投资、风险与结论", ["投资与不确定性", "方案结论"]))
        group = "单项组（%s）" % name
    chapters = [{"title": heading, "sections": [make_section(s) for s in sections]}
                for heading, sections in outline]
    first_sections = chapters[0]["sections"]
    first_sections[1]["blocks"].append({
        "type": "table", "key": "data_card", "caption": "跨专业参数数据卡",
        "header": ["参数", "取值与单位", "来源 / 状态"],
        "rows": [[fact.get("label", key), "[[data:%s]]" % key,
                  "[[data:%s:status]]；[[data:%s:source]]" % (key, key)] for key, fact in card.items()],
        "note": "缺失项不得当作设计值。取值、状态和文献位置维护在 blueprint.json 的 data_card 中。",
        "source": "本蓝图 data_card",
    })
    return {
        "meta": {"category": group, "title": title or "待补充：参赛方案名称",
                 "competition": "", "document_status": "draft",
                 "numbering": "dot", "toc_depth": 3, "figdir": "figs", "reuse_figs": False},
        "summary": ["待补充：根据已核实结果总结方案目标、主要设计决策、指标和风险。"],
        "keywords": "",
        "data_card": card,
        "chapters": chapters,
        "appendix": [{"letter": "A", "title": "附录A 计算与来源记录",
                      "sections": [make_section("计算过程"), make_section("资料与审查记录")]}],
        "references": [],
    }

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", "--output", default="blueprint.json")
    ap.add_argument("--category", choices=["comprehensive", *SINGLE], default="comprehensive")
    ap.add_argument("--title", default="")
    ap.add_argument("--data-card", type=Path, help="包含已核实数据和来源的 JSON 对象")
    ap.add_argument("--demo", action="store_true", help="仅使用虚构数据测试排版")
    args = ap.parse_args(argv)
    try:
        if args.demo:
            if args.data_card or args.title or args.category != "comprehensive":
                ap.error("--demo 不可与 --data-card、--title 或单项组并用")
            from demo_fullbook import build as demo_build
            spec = demo_build()
        else:
            supplied = json.loads(args.data_card.read_text(encoding="utf-8-sig")) if args.data_card else None
            spec = build(args.category, args.title, supplied)
        Path(args.output).write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2
    print("OK: %s | %d 章 | %s（非提交成稿）" % (
        args.output, len(spec["chapters"]), spec["meta"]["document_status"]))
    return 0

if __name__ == "__main__":
    sys.exit(main())
