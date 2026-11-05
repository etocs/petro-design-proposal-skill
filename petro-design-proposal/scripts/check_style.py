# -*- coding: utf-8 -*-
"""check_style — 检查方案正文的“AI 腔”。

用法:
    python check_style.py 方案.docx
    python check_style.py 方案.docx --max 10
退出码 1 表示 AI 腔超标。
"""
import argparse
import re
import sys
from collections import Counter

from docx import Document

# 段首元叙述
STARTERS = [
    "本节", "本章", "针对", "综上", "首先", "其次", "最后",
    "从全生命周期", "从整体", "从技术", "从经济", "在技术", "在经济",
    "技术现状", "经济影响", "标准规范", "保障措施", "质量控制",
    "在方案比选", "在实施", "在资料", "在参数", "在风险",
]

# 典型模板句
PHRASES = [
    "本节依据", "本节采用", "采用.*方法", "五个维度", "全生命周期",
    "值得注意的是", "随着.*的发展", "在.*背景下", "不仅.*而且",
    "一方面.*另一方面", "综上所述", "由此可见", "总体而言",
    "为后续.*提供依据", "作为后续.*输入", "确保.*顺利实施",
    "具有重要的.*意义", "为.*奠定.*基础",
]

RE_STARTER = re.compile("^(" + "|".join(STARTERS) + ")")
RE_PHRASE = re.compile("(" + "|".join(PHRASES) + ")")


def body_paragraphs(doc):
    out = []
    for p in doc.paragraphs:
        t = p.text.strip()
        if not t:
            continue
        st = p.style.name if p.style is not None else ""
        if st.startswith("Heading") or st.startswith("Caption"):
            continue
        if len(t) < 20:
            continue
        if t.startswith("注：") or t.startswith("注:"):
            continue
        out.append(t)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("docx")
    ap.add_argument("--max", type=int, default=10, help="允许的 AI 腔段落数上限")
    args = ap.parse_args()

    doc = Document(args.docx)
    paras = body_paragraphs(doc)

    starter_hits = [(i, p) for i, p in enumerate(paras) if RE_STARTER.match(p)]
    phrase_hits = [(i, p) for i, p in enumerate(paras) if RE_PHRASE.search(p)]
    dup = Counter(paras)
    repeats = [(t, n) for t, n in dup.items() if n >= 3]

    n = max(len(paras), 1)
    print("正文段落: %d" % len(paras))
    print("段首元叙述: %d (%.1f%%)" % (len(starter_hits), 100.0 * len(starter_hits) / n))
    print("模板句命中: %d (%.1f%%)" % (len(phrase_hits), 100.0 * len(phrase_hits) / n))
    print("重复≥3次的段落: %d 种" % len(repeats))

    if starter_hits:
        print("\n段首问题（前 10 条）:")
        for i, p in starter_hits[:10]:
            print("  [%d] %s" % (i, p[:90]))
    if phrase_hits:
        print("\n模板句（前 10 条）:")
        for i, p in phrase_hits[:10]:
            print("  [%d] %s" % (i, p[:90]))
    if repeats:
        print("\n重复段落（前 10 条）:")
        for t, c in sorted(repeats, key=lambda x: -x[1])[:10]:
            print("  x%d  %s" % (c, t[:90]))

    score = len(starter_hits) + len(phrase_hits) + sum(c for _, c in repeats)
    print("\nAI 腔计数: %d（上限 %d）" % (score, args.max))
    return 1 if score > args.max else 0


if __name__ == "__main__":
    sys.exit(main())
