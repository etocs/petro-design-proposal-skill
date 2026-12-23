# -*- coding: utf-8 -*-
"""check_docx — 方案成稿自动质检。

用法:
    python check_docx.py 方案.docx
退出码 1 表示存在 ERROR。
"""
import argparse
import os
import re
import sys

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Cm

FIG_RE = re.compile(r"^图\s*([0-9]+|[A-Z])\s*[.\-]\s*(\d+)")
TAB_RE = re.compile(r"^表\s*([0-9]+|[A-Z])\s*[.\-]\s*(\d+)")
REF_RE = re.compile(r"[（(]?\s*(图|表)\s*([0-9]+|[A-Z])\s*[.\-]\s*(\d+)")
EQ_RE = re.compile(r"^\((\d+|[A-Z])-(\d+)\)$")
H_RE = re.compile(r"^(?:第\s*(\d+)\s*章|附录\s*([A-Z]))\s*(.*)$")
H2_RE = re.compile(r"^(\d+|[A-Z])\.(\d+)\s")
H3_RE = re.compile(r"^(\d+|[A-Z])\.(\d+)\.(\d+)\s")


class Report:
    def __init__(self):
        self.items = []

    def add(self, level, where, msg):
        self.items.append((level, where, msg))

    def err(self, where, msg):
        self.add("ERROR", where, msg)

    def warn(self, where, msg):
        self.add("WARN", where, msg)

    def info(self, where, msg):
        self.add("INFO", where, msg)

    def dump(self):
        order = {"ERROR": 0, "WARN": 1, "INFO": 2}
        self.items.sort(key=lambda x: order[x[0]])
        n = {"ERROR": 0, "WARN": 0, "INFO": 0}
        for lv, where, msg in self.items:
            n[lv] += 1
            print("[%s] %s: %s" % (lv, where, msg))
        print("\n汇总: ERROR %d, WARN %d, INFO %d" % (n["ERROR"], n["WARN"], n["INFO"]))
        return n["ERROR"]


def para_text(p):
    return p.text.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("docx")
    ap.add_argument("--submission", action="store_true", help="占位或草稿标识按错误处理")
    ap.add_argument("--strict-density", action="store_true", help="无图章节按旧密度规则判定 ERROR")
    args = ap.parse_args()
    doc = Document(args.docx)
    rep = Report()

    # ---------- 遍历，记录章节、图表题、正文 ----------
    chapter = "0"
    chap_chars = {}
    chap_figs = {}
    chap_tabs = {}
    chap_sections = {}
    fig_caps, tab_caps, eq_nums = {}, {}, {}
    refs = []
    heading_levels = []
    unresolved = []
    placeholders = []
    body_no_indent = 0
    body_total = 0
    cur_section = None
    last_heading = None
    empty_sections = []

    marker = re.compile(r"TODO|待补数据|待补充|待完善|待核实|XXX|xxx|？？|草稿｜待审核|演示数据｜不得作为正式成果")
    unresolved_re = re.compile(r"\[\[(fig|tab|eq|data):")
    for idx, p in enumerate(doc.paragraphs):
        t = para_text(p)
        style = p.style.name if p.style is not None else ""
        if unresolved_re.search(t):
            unresolved.append(t[:60])
        if marker.search(t):
            placeholders.append(t[:60])

        if style == "Heading 1":
            m = H_RE.match(t)
            chapter = (m.group(1) or m.group(2) or "0") if m else chapter
            chap_chars.setdefault(chapter, 0)
            chap_figs.setdefault(chapter, 0)
            chap_tabs.setdefault(chapter, 0)
            chap_sections.setdefault(chapter, 0)
            if last_heading == "H1":
                empty_sections.append(t[:40])
            last_heading = "H1"
        elif style == "Heading 2":
            chap_sections[chapter] = chap_sections.get(chapter, 0) + 1
            m = H2_RE.match(t)
            if not m:
                rep.err("标题", "二级标题编号不规范: %s" % t[:40])
            else:
                if str(m.group(1)) != str(chapter):
                    rep.err("标题", "二级标题章号不符: %s（当前第%s章）" % (t[:30], chapter))
                if int(m.group(2)) != chap_sections[chapter]:
                    rep.warn("标题", "二级标题序号跳号: %s（应为 %s.%d）" % (t[:30], chapter, chap_sections[chapter]))
            last_heading = "H2"
        elif style == "Heading 3":
            m = H3_RE.match(t)
            if not m:
                rep.err("标题", "三级标题编号不规范: %s" % t[:40])
            last_heading = "H3"
        else:
            if t and style not in ("Caption Fig", "Caption Tab"):
                chap_chars[chapter] = chap_chars.get(chapter, 0) + len(t)
                last_heading = None
            if len(t) > 60 and style == "Normal":
                body_total += 1
                ind = p.paragraph_format.first_line_indent
                ind_el = p._p.pPr.find(qn("w:ind")) if p._p.pPr is not None else None
                flc = ind_el.get(qn("w:firstLineChars")) if ind_el is not None else None
                if not ind and flc in (None, "0"):
                    body_no_indent += 1

        m = FIG_RE.match(t)
        if m:
            key = (m.group(1), int(m.group(2)))
            fig_caps.setdefault(key, []).append(t[:50])
            chap_figs[chapter] = chap_figs.get(chapter, 0) + 1
        m = TAB_RE.match(t)
        if m:
            key = (m.group(1), int(m.group(2)))
            tab_caps.setdefault(key, []).append(t[:50])
            chap_tabs[chapter] = chap_tabs.get(chapter, 0) + 1

        for m in REF_RE.finditer(t):
            if FIG_RE.match(t) or TAB_RE.match(t):
                continue
            refs.append((m.group(1), m.group(2), int(m.group(3)), t[:50]))

    # Manual edits to existing Word tables can introduce missing refs/placeholders.
    # Scan only ordinary cells (generated tables do not merge cells).
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                t = cell.text
                if unresolved_re.search(t):
                    unresolved.append(t[:60])
                if marker.search(t):
                    placeholders.append(t[:60])
                for m in REF_RE.finditer(t):
                    refs.append((m.group(1), m.group(2), int(m.group(3)), t[:50]))

    # ---------- 图表编号连续性 ----------
    for label, caps in (("图", fig_caps), ("表", tab_caps)):
        by_ch = {}
        for (ch, n) in caps:
            by_ch.setdefault(ch, []).append(n)
        for ch, nums in by_ch.items():
            nums.sort()
            dup = sorted({x for x in nums if nums.count(x) > 1})
            if dup:
                rep.err("编号", "%s%s 章重复编号: %s" % (label, ch, dup))
            gaps = [i for i in range(1, max(nums) + 1) if i not in nums]
            if gaps:
                rep.err("编号", "%s%s 章缺号: %s" % (label, ch, gaps))

    # ---------- 引用存在性 ----------
    all_figs = set("%s.%d" % k for k in fig_caps) | set("%s-%d" % k for k in fig_caps)
    all_tabs = set("%s.%d" % k for k in tab_caps) | set("%s-%d" % k for k in tab_caps)
    for kind, ch, n, ctx in refs:
        pool = all_figs if kind == "图" else all_tabs
        if ("%s.%d" % (ch, n)) not in pool and ("%s-%d" % (ch, n)) not in pool:
            rep.err("引用", "正文引用%s%s.%s 不存在（%s）" % (kind, ch, n, ctx))

    # ---------- 公式编号 ----------
    for p in doc.paragraphs:
        for r in p.runs:
            m = re.fullmatch(r"\((\d+|[A-Z])-(\d+)\)", r.text.strip())
            if m:
                ch, n = m.group(1), int(m.group(2))
                eq_nums.setdefault(ch, []).append(n)
    for ch, nums in eq_nums.items():
        nums.sort()
        if [i for i in range(1, max(nums) + 1) if i not in nums]:
            rep.warn("公式", "第%s章公式编号不连续: %s" % (ch, nums))

    # ---------- 未解析标记 ----------
    if unresolved:
        rep.err("引用", "存在未解析的交叉引用 %d 处，如: %s" % (len(unresolved), unresolved[0]))
    if placeholders:
        (rep.err if args.submission else rep.warn)("内容", "存在占位符或草稿标识 %d 处，如: %s" % (len(placeholders), placeholders[0]))

    # ---------- 图片与表 ----------
    img_count = len(doc.inline_shapes)
    cap_count = sum(len(v) for v in fig_caps.values())
    if img_count != cap_count:
        rep.warn("图", "图片数(%d)与图题数(%d)不一致" % (img_count, cap_count))

    for i, shape in enumerate(doc.inline_shapes):
        w_cm = shape.width / 360000
        if w_cm > 15.2:
            rep.err("图", "第%d张图宽 %.1f cm，超出 15 cm 版心" % (i + 1, w_cm))

    # 只检查有“表x.x”题注的表（封面成员表、提示框不要求重复表头）
    captioned = set()
    last_p = None
    for child in doc.element.body.iterchildren():
        if child.tag == qn("w:p"):
            txt = "".join(n.text or "" for n in child.iter(qn("w:t"))).strip()
            last_p = txt
        elif child.tag == qn("w:tbl") and last_p and TAB_RE.match(last_p):
            captioned.add(child)

    for ti, table in enumerate(doc.tables):
        if table._tbl not in captioned:
            continue
        ncol = len(table.columns)
        for ri, row in enumerate(table.rows):
            if len(row.cells) != ncol:
                rep.err("表", "第%d个表第%d行列数不一致" % (ti + 1, ri + 1))
                break
        if ncol >= 2 and len(table.rows) >= 3:
            trPr = table.rows[0]._tr.trPr
            if trPr is None or trPr.find(qn("w:tblHeader")) is None:
                rep.warn("表", "第%d个表未设置跨页重复表头" % (ti + 1))

    # ---------- 章节密度 ----------
    for ch in sorted(chap_chars, key=lambda x: (len(x), x)):
        if ch == "0":
            continue
        chars = chap_chars.get(ch, 0)
        nf, nt = chap_figs.get(ch, 0), chap_tabs.get(ch, 0)
        if chars < 800:
            continue
        if nf == 0:
            (rep.err if args.strict_density else rep.warn)("图文", "第%s章没有插图（请核对本章论证是否实际需要插图）" % ch)
        elif chars / nf > 2600:
            rep.warn("图文", "第%s章平均 %.0f 字/图，低于“图文并茂”要求（建议≤2500）" % (ch, chars / nf))
        if nt == 0:
            rep.warn("图表", "第%s章没有表格" % ch)
        elif chars / nt > 3000:
            rep.warn("图表", "第%s章平均 %.0f 字/表，表格偏少" % (ch, chars / nt))

    # ---------- 标题层级 ----------
    if body_total and body_no_indent / body_total > 0.1:
        rep.warn("正文", "%d/%d 个正文段没有首行缩进" % (body_no_indent, body_total))

    # ---------- 空节 ----------
    if empty_sections:
        rep.warn("结构", "疑似空节/孤立标题 %d 处，如: %s" % (len(empty_sections), empty_sections[:3]))

    errs = rep.dump()
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
