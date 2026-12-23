# -*- coding: utf-8 -*-
"""生成无示例工程结论的比赛蓝图。历史 MX 示例仅通过 --demo 使用。"""
import argparse
import json
from pathlib import Path
import sys

from project_workflow import GROUPS, METRICS, empty_card, card_report

# Each entry is (chapter, section titles). Scope can be reduced/increased per rules.
SINGLE = {
    "reservoir": [
        ("设计依据与接口", ["赛题目标与资料清单", "上游输入与下游输出"]),
        ("地质与储层评价", ["地层沉积构造", "物性、流体及不确定性"]),
        ("储量及模型", ["储量计算与验证", "三维模型与历史拟合"]),
        ("开发方式", ["候选方案与机理", "方案比选与风险"]),
        ("井网与配产", ["井型井网", "单井产能与预测", "参数敏感性"]),
        ("开发指标与经济边界", ["产量与采收率", "投资与结论"]),
    ],
    "drilling": [
        ("设计依据与接口", ["井位资料与设计边界", "地质风险及邻井资料"]),
        ("工程地质与难点", ["地层、三压力与温度", "难点及对策"]),
        ("井身结构", ["必封点及套管层次", "套管强度校核"]),
        ("井眼轨迹与钻具", ["靶点和造斜", "防碰及摩阻扭矩", "钻具与钻头"]),
        ("钻井液与水力", ["体系选择及保护", "水力参数与密度窗口"]),
        ("固井与井控", ["固井设计", "井控与HSE"]),
        ("工期与投资", ["施工组织与周期", "成本比选与结论"]),
    ],
    "production": [
        ("设计依据与接口", ["油藏与钻井输入", "流体与生产边界"]),
        ("完井与管柱", ["完井方式比选", "管柱设计与校核"]),
        ("射孔及储层改造", ["射孔参数", "改造方式与参数比选"]),
        ("生产工艺与井筒", ["产能及管柱匹配", "节点分析与节流", "排水或举升"]),
        ("生产保障", ["水合物、腐蚀与结垢", "监测、修井、HSE"]),
        ("投资与结论", ["成本与经济敏感性", "下游输出"]),
    ],
    "surface": [
        ("设计依据与接口", ["设计规模与边界", "流体条件及原始资料"]),
        ("集输管网", ["拓扑比选", "水力与热力计算", "材质、管径与敷设"]),
        ("站场与天然气处理", ["流程与设备选型", "气质处理及方案比选"]),
        ("水处理与配套工程", ["污水处理和回注", "自控供电消防防腐"]),
        ("总图与HSE", ["站址及总平面", "安全与环境评价"]),
        ("投资与结论", ["工程量、投资及敏感性", "运行接口及结论"]),
    ],
}


def pending(title, fig_candidates=None, table_candidates=None):
    section = {"title": title, "status": "pending", "blocks": []}
    if fig_candidates or table_candidates:
        section["evidence_plan"] = {
            "suggested_figures": list(fig_candidates or []),
            "suggested_tables": list(table_candidates or []),
            "question": "", "sources": [],
        }
    return section


def skeleton(group, title, data):
    if group == "comprehensive":
        # Only names and candidate types are used, never historical example facts.
        from demo_book import CH_TITLES, SECTIONS
        chapters = [{"title": CH_TITLES[i],
                     "sections": [pending(t, f, tab) for c, t, _facts, f, tab in SECTIONS if c == i]}
                    for i in range(1, 7)]
    else:
        chapters = [{"title": name, "sections": [pending(t) for t in titles]}
                    for name, titles in SINGLE[group]]
    return {"meta": {"mode": "project", "group": group, "category": GROUPS[group],
                     "title": title or "【待补题目】", "competition": "", "numbering": "dot",
                     "toc_depth": 3, "figdir": "figs", "reuse_figs": False},
            "data": data, "summary": [], "keywords": "", "chapters": chapters, "appendix": [],
            "references": []}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", "--output", default="blueprint_full.json")
    ap.add_argument("--group", choices=GROUPS, default="comprehensive")
    ap.add_argument("--title")
    ap.add_argument("--data-card", type=Path, help="导入 JSON 数据卡；生成后 blueprint.data 是权威数据")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--demo", action="store_true", help="生成旧 MX 示例（禁止作为正式成果）")
    group.add_argument("--write-card", action="store_true", help="只生成空白数据卡模板")
    ap.add_argument("--force", action="store_true", help="明确允许覆盖输出文件")
    args = ap.parse_args()
    if args.demo and args.data_card or args.write_card and args.data_card:
        ap.error("--data-card 仅适用于项目蓝图生成")
    path = Path(args.output)
    if path.exists() and not args.force:
        ap.error("%s 已存在，避免覆盖；如确需覆盖请使用 --force" % path)
    try:
        if args.demo:
            from demo_book import build
            spec = build()
        elif args.write_card:
            spec = empty_card()
        else:
            data = empty_card()
            if args.data_card:
                supplied = json.loads(args.data_card.read_text(encoding="utf-8-sig"))
                if not isinstance(supplied, dict):
                    raise ValueError("数据卡应为 JSON 对象")
                data.update(supplied)
            errors, warnings = card_report(data)
            if errors:
                for e in errors:
                    print("ERROR: " + e, file=sys.stderr)
                return 1
            spec = skeleton(args.group, args.title, data)
            if warnings:
                print("待补数据项：%d（保留为空，不编造）" % len(warnings))
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w" if args.force else "x", encoding="utf8") as f:
            json.dump(spec, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write("\n")
    except (OSError, ValueError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2
    mode = "数据卡" if args.write_card else ("演示数据，非赛题结论" if args.demo else "待完成项目草稿")
    print("OK: %s (%s)" % (path, mode))
    return 0


if __name__ == "__main__":
    sys.exit(main())
