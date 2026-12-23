# -*- coding: utf-8 -*-
"""build_docx — 按赛事排版规范装配方案 Word。

用法:
    python build_docx.py blueprint.json -o 方案.docx
蓝图格式见 references/blueprint-schema.md。
"""
import argparse
import json
import os
import re
import sys
import tempfile

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from proposal_workflow import FACT_REF, preflight, print_report

PAGE_W = 21.0
TEXT_W = 15.0
BODY_PT = 12
CAP_PT = 10.5
REF_RE = re.compile(r"\[\[(fig|tab|eq):([A-Za-z0-9_\-]+)\]\]")


# ------------------------------------------------------------------ 低层工具
def _el(tag, **attrs):
    e = OxmlElement(tag)
    for k, v in attrs.items():
        e.set(qn("w:" + k), str(v))
    return e


def _insert_ordered(parent, element, order, tag):
    """按 OOXML schema 顺序插入子元素，避免 Word 报“内容有问题”。"""
    idx = order.index(tag)
    for child in list(parent):
        ctag = child.tag.split("}")[-1]
        if ctag in order and order.index(ctag) > idx:
            child.addprevious(element)
            return element
    parent.append(element)
    return element

TBLPR_ORDER = ["tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize",
               "tblStyleColBandSize", "tblW", "jc", "tblCellSpacing", "tblInd", "tblBorders",
               "shd", "tblLayout", "tblCellMar", "tblLook", "tblCaption", "tblDescription"]
TCPR_ORDER = ["cnfStyle", "tcW", "gridSpan", "hMerge", "vMerge", "tcBorders", "shd", "noWrap",
              "tcMar", "textDirection", "tcFitText", "vAlign", "hideMark"]
SECTPR_ORDER = ["footnotePr", "endnotePr", "type", "pgSz", "pgMar", "paperSrc", "pgBorders",
                "lnNumType", "pgNumType", "cols", "formProt", "vAlign", "noEndnote", "titlePg",
                "textDirection", "bidi", "rtlGutter", "docGrid", "printerSettings"]
PPR_ORDER = ["pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl",
             "numPr", "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens",
             "kinsoku", "wordWrap", "overflowPunct", "topLinePunct", "autoSpaceDE",
             "autoSpaceDN", "bidi", "adjustRightInd", "snapToGrid", "spacing", "ind",
             "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc", "textDirection",
             "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr",
             "sectPr", "pPrChange"]


def set_run_font(run, ea="宋体", ascii_="Times New Roman", size=None, bold=None, italic=None, color=None):
    run.font.name = ascii_
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), ascii_)
    rfonts.set(qn("w:hAnsi"), ascii_)
    rfonts.set(qn("w:eastAsia"), ea)
    rfonts.set(qn("w:cs"), ascii_)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color is not None:
        run.font.color.rgb = RGBColor(*color)


def set_style_font(style, ea, ascii_, size, bold=False, color=None):
    style.font.name = ascii_
    style.font.size = Pt(size)
    style.font.bold = bold
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), ascii_)
    rfonts.set(qn("w:hAnsi"), ascii_)
    rfonts.set(qn("w:eastAsia"), ea)
    rfonts.set(qn("w:cs"), ascii_)
    if color:
        style.font.color.rgb = RGBColor(*color)


def set_first_line_chars(pf_element, chars=200):
    ind = pf_element.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind")
        _insert_ordered(pf_element, ind, PPR_ORDER, "ind")
    ind.set(qn("w:firstLineChars"), str(chars))
    ind.set(qn("w:firstLine"), str(int(chars * 2.4)))


def add_field(paragraph, instr, placeholder="1", size=10.5):
    r1 = paragraph.add_run()
    fc = _el("w:fldChar", fldCharType="begin")
    r1._r.append(fc)
    r2 = paragraph.add_run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = " %s " % instr
    r2._r.append(it)
    r3 = paragraph.add_run()
    r3._r.append(_el("w:fldChar", fldCharType="separate"))
    r4 = paragraph.add_run(placeholder)
    r5 = paragraph.add_run()
    r5._r.append(_el("w:fldChar", fldCharType="end"))
    for r in (r1, r2, r3, r4, r5):
        set_run_font(r, size=size)


def set_cell_borders(cell, top=None, bottom=None):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = tcPr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        _insert_ordered(tcPr, borders, TCPR_ORDER, "tcBorders")
    for side, sz in (("top", top), ("bottom", bottom)):
        if sz:
            e = OxmlElement("w:" + side)
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), str(sz))
            e.set(qn("w:space"), "0")
            e.set(qn("w:color"), "000000")
            borders.append(e)


def set_table_three_line(table, header_rows=1):
    tbl = table._tbl
    tblPr = tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side, sz in (("top", 12), ("bottom", 12)):
        e = OxmlElement("w:" + side)
        e.set(qn("w:val"), "single"); e.set(qn("w:sz"), str(sz))
        e.set(qn("w:space"), "0"); e.set(qn("w:color"), "000000")
        borders.append(e)
    for side in ("left", "right", "insideH", "insideV"):
        e = OxmlElement("w:" + side)
        e.set(qn("w:val"), "nil")
        borders.append(e)
    existing = tblPr.find(qn("w:tblBorders"))
    if existing is not None:
        tblPr.remove(existing)
    _insert_ordered(tblPr, borders, TBLPR_ORDER, "tblBorders")
    for r in range(min(header_rows, len(table.rows))):
        for cell in table.rows[r].cells:
            set_cell_borders(cell, bottom=6)


def set_repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(_el("w:tblHeader", val="true"))


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), hexcolor)
    _insert_ordered(tcPr, sh, TCPR_ORDER, "shd")


def fit_font_size(text, max_cm=14.0, candidates=(28, 26, 24, 22, 20, 18)):
    """用真实字体度量选择能单行放下的最大字号（pt）。"""
    try:
        from PIL import ImageFont
        font_path = r"C:\Windows\Fonts\simhei.ttf"
        for s in candidates:
            f = ImageFont.truetype(font_path, s)
            if f.getlength(text) / 28.35 <= max_cm:
                return s
    except Exception:
        pass
    return 22


def set_table_cell_margins(table, top=20, bottom=20, left=80, right=80):
    tblPr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for side, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        e = OxmlElement("w:" + side)
        e.set(qn("w:w"), str(val)); e.set(qn("w:type"), "dxa")
        mar.append(e)
    old = tblPr.find(qn("w:tblCellMar"))
    if old is not None:
        tblPr.remove(old)
    _insert_ordered(tblPr, mar, TBLPR_ORDER, "tblCellMar")


def set_table_no_borders(table):
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement("w:" + side); e.set(qn("w:val"), "nil"); borders.append(e)
    old = tblPr.find(qn("w:tblBorders"))
    if old is not None:
        tblPr.remove(old)
    _insert_ordered(tblPr, borders, TBLPR_ORDER, "tblBorders")


def no_split(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(_el("w:cantSplit", val="true"))


def add_math_runs(paragraph, text, size=11):
    """把 S_g / x^2 / S_{gi} 渲染为真正的上下标。"""
    tokens = re.split(r"(_\{[^}]*\}|\^\{[^}]*\}|_[A-Za-z0-9]|\^[A-Za-z0-9])", text)
    for tok in tokens:
        if not tok:
            continue
        sub = sup = False
        body = tok
        if tok.startswith("_{"):
            body, sub = tok[2:-1], True
        elif tok.startswith("^{"):
            body, sup = tok[2:-1], True
        elif tok.startswith("_"):
            body, sub = tok[1:], True
        elif tok.startswith("^"):
            body, sup = tok[1:], True
        r = paragraph.add_run(body)
        set_run_font(r, ascii_="Cambria Math", size=size, italic=True)
        if sub:
            r.font.subscript = True
        if sup:
            r.font.superscript = True


MATH_TOKEN = re.compile(r"(_\{[^}]*\}|\^\{[^}]*\}|_[A-Za-z0-9]|\^[A-Za-z0-9])")


def add_body_runs(paragraph, text, size=12):
    """正文中只处理上下标，其余保持宋体，避免出现 S_g 这类裸下划线。"""
    for tok in MATH_TOKEN.split(text):
        if not tok:
            continue
        sub = sup = False
        body = tok
        if tok.startswith("_{"):
            body, sub = tok[2:-1], True
        elif tok.startswith("^{"):
            body, sup = tok[2:-1], True
        elif tok.startswith("_"):
            body, sub = tok[1:], True
        elif tok.startswith("^"):
            body, sup = tok[1:], True
        r = paragraph.add_run(body)
        set_run_font(r, size=size)
        if sub:
            r.font.subscript = True
        if sup:
            r.font.superscript = True


def keep_with_next(p, on=True):
    p.paragraph_format.keep_with_next = on


# ------------------------------------------------------------------ 样式
def setup_styles(doc):
    st = doc.styles
    normal = st["Normal"]
    set_style_font(normal, "宋体", "Times New Roman", BODY_PT)
    pf = normal.paragraph_format
    pf.line_spacing = 1.25
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    # 只设 firstLine，不设 firstLineChars：后者会覆盖段落级的“首行缩进=0”
    pf.first_line_indent = Cm(0.85)

    h1 = st["Heading 1"]
    set_style_font(h1, "黑体", "Times New Roman", 15, bold=True, color=(0, 0, 0))
    h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h1.paragraph_format.line_spacing = 1.5
    h1.paragraph_format.space_before = Pt(0)
    h1.paragraph_format.space_after = Pt(18)
    h1.paragraph_format.keep_with_next = True
    h1.paragraph_format.first_line_indent = Cm(0)

    h2 = st["Heading 2"]
    set_style_font(h2, "黑体", "Times New Roman", 12, bold=True, color=(0, 0, 0))
    h2.paragraph_format.line_spacing = 1.5
    h2.paragraph_format.space_before = Pt(7.5)
    h2.paragraph_format.space_after = Pt(7.5)
    h2.paragraph_format.keep_with_next = True
    h2.paragraph_format.first_line_indent = Cm(0)

    h3 = st["Heading 3"]
    set_style_font(h3, "黑体", "Times New Roman", 12, bold=True, color=(0, 0, 0))
    h3.paragraph_format.line_spacing = 1.5
    h3.paragraph_format.space_before = Pt(7.5)
    h3.paragraph_format.space_after = Pt(7.5)
    h3.paragraph_format.keep_with_next = True
    h3.paragraph_format.first_line_indent = Cm(0)

    # 正文首行缩进由样式控制；表格/图题/公式单独取消
    for name, size, bold in (("Caption Fig", CAP_PT, False), ("Caption Tab", CAP_PT, False)):
        s = st.add_style(name, 1)  # WD_STYLE_TYPE.PARAGRAPH
        set_style_font(s, "宋体", "Times New Roman", size, bold=bold)
        s.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        s.paragraph_format.space_before = Pt(3)
        s.paragraph_format.space_after = Pt(6)
        s.paragraph_format.first_line_indent = Cm(0)
        s.paragraph_format.line_spacing = 1.25

    # 页眉/页脚样式中的默认制表位会抢占右对齐，先清空
    for name in ("Header", "Footer"):
        try:
            st[name].paragraph_format.tab_stops.clear_all()
        except KeyError:
            pass

    # TOC 样式
    for name, size, indent in (("toc 1", 12, 0), ("toc 2", 11, 0.74), ("toc 3", 10.5, 1.48)):
        try:
            s = st[name]
        except KeyError:
            continue
        set_style_font(s, "宋体", "Times New Roman", size)
        s.paragraph_format.first_line_indent = Cm(0)
        s.paragraph_format.left_indent = Cm(indent)
        s.paragraph_format.line_spacing = 1.25


# ------------------------------------------------------------------ 编号
class Numbering:
    def __init__(self, style="dot"):
        self.style = style
        self.map = {}
        self.fig = {}
        self.tab = {}
        self.eq = {}
        self.chapter = 0
        self.appendix_idx = 0

    def set_chapter(self, n):
        self.chapter = n
        self._fc = 0
        self._tc = 0
        self._ec = 0

    def label(self, kind, n):
        sep = "." if self.style == "dot" else "-"
        return "%s%s%s" % (kind, self.chapter, sep) + str(n)

    def add_fig(self, key):
        if not key:
            return
        self._fc += 1
        self.map[key] = self.label("图", self._fc)
        self.fig[key] = self.map[key]

    def add_tab(self, key):
        if not key:
            return
        self._tc += 1
        self.map[key] = self.label("表", self._tc)
        self.tab[key] = self.map[key]

    def add_eq(self, key):
        if not key:
            return
        self._ec += 1
        lbl = "(%s-%d)" % (self.chapter, self._ec)
        self.eq[key] = lbl
        return lbl


def resolve(text, numbering):
    if not isinstance(text, str):
        return text
    def rep(m):
        return getattr(numbering, m[1]).get(m[2], m[0])
    return REF_RE.sub(rep, text)


def crossref_report(spec):
    """Audit body/appendix definitions and authored references in render order."""
    definitions, uses, errors = {}, [], []
    block_types = {"fig": "fig", "table": "tab", "eq": "eq"}
    kind_fields = {"p": ("text",), "quote": ("text",), "bullets": ("items",),
                   "fig": ("caption", "note"), "table": ("caption", "header", "rows", "note"),
                   "callout": ("title", "text")}
    def scan(value, path):
        if isinstance(value, list):
            for i, item in enumerate(value):
                scan(item, "%s[%d]" % (path, i))
        elif isinstance(value, str):
            for match in REF_RE.finditer(value):
                uses.append((match[1], match[2], path))
            if "[[" in FACT_REF.sub("", REF_RE.sub("", value)):
                errors.append("%s: 引用语法不完整或类型不正确" % path)
    def objects(container, field, path):
        values = container.get(field, [])
        if not isinstance(values, list):
            errors.append("%s.%s: 应为数组" % (path, field))
            return
        for i, value in enumerate(values):
            here = "%s.%s[%d]" % (path, field, i)
            if isinstance(value, dict):
                yield value, here
            else:
                errors.append("%s: 应为对象" % here)
    if not isinstance(spec, dict):
        return {"targets": [], "references": 0, "errors": ["$: 应为蓝图对象"]}
    for group in ("chapters", "appendix"):
        for chap, where in objects(spec, group, "$"):
            if group == "chapters" and chap.get("appendix"):
                continue
            for parent, path in list(objects(chap, "sections", where)) + [(chap, where)]:
                for block, here in objects(parent, "blocks", path):
                    typ = block.get("type")
                    if not isinstance(typ, str):
                        errors.append("%s.type: 应为字符串" % here)
                        continue
                    if typ in block_types:
                        key = block.get("key")
                        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", key):
                            errors.append("%s.key: 缺少或无法引用的 key" % here)
                        else:
                            token = (block_types[typ], key)
                            if token in definitions:
                                errors.append("%s: %s:%s 重复，首次位于 %s" %
                                              (here, token[0], key, definitions[token]))
                            else:
                                definitions[token] = here
                    for field in kind_fields.get(typ, ()):
                        scan(block.get(field), here + "." + field)
    counts = {}
    for kind, key, where in uses:
        token = (kind, key)
        counts[token] = counts.get(token, 0) + 1
        if token not in definitions:
            errors.append("%s: 未定义的引用 [[%s:%s]]" % (where, kind, key))
    return {"targets": [{"kind": k, "key": key, "path": path,
                         "uses": counts.get((k, key), 0)} for (k, key), path in definitions.items()],
            "references": len(uses), "errors": errors}


# ------------------------------------------------------------------ 文档骨架
class Builder:
    def __init__(self, spec, base_dir, out_path):
        self.spec = spec
        self.base = base_dir
        self.meta = spec.get("meta", {})
        self.numbering = Numbering(self.meta.get("numbering", "dot"))
        self.doc = Document()
        self.fig_dir = os.path.join(base_dir, self.meta.get("figdir", "figs"))
        self._bookmark_id = 100
        self._setup_page()
        setup_styles(self.doc)

    def _setup_page(self):
        s = self.doc.sections[0]
        s.page_width, s.page_height = Cm(PAGE_W), Cm(29.7)
        s.top_margin = s.bottom_margin = Cm(3.0)
        s.left_margin = s.right_margin = Cm(3.0)
        s.header_distance = s.footer_distance = Cm(2.0)

    # ---------- 编号预扫描
    def prescan(self):
        ch = 0
        for chap in self.spec.get("chapters", []):
            if chap.get("appendix"):
                continue
            ch += 1
            self.numbering.set_chapter(ch)
            for sec in chap.get("sections", []):
                self._scan_blocks(sec.get("blocks", []))
            self._scan_blocks(chap.get("blocks", []))
        for ap in self.spec.get("appendix", []):
            self.numbering.set_chapter(ap.get("letter", "A"))
            for sec in ap.get("sections", []):
                self._scan_blocks(sec.get("blocks", []))
            self._scan_blocks(ap.get("blocks", []))

    def _scan_blocks(self, blocks):
        for b in blocks:
            if b.get("type") == "fig":
                self.numbering.add_fig(b.get("key"))
            elif b.get("type") == "table":
                self.numbering.add_tab(b.get("key"))
            elif b.get("type") == "eq":
                self.numbering.add_eq(b.get("key"))

    # ---------- 封面
    def cover(self):
        """按大赛官方封面格式：大赛名/英文名/题目/单位与团队信息/日期/组委会制。"""
        meta = self.meta
        p = self.doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        r = p.add_run("团队编号：%s" % meta.get("team_no", ""))
        set_run_font(r, size=12)

        for _ in range(1):
            self.doc.add_paragraph()

        p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        r = p.add_run("全国石油工程设计大赛")
        set_run_font(r, ea="黑体", size=34, bold=True)

        p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        r = p.add_run("National Petroleum Engineering Design Competition")
        set_run_font(r, ea="Times New Roman", size=13, bold=True)

        p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(10)
        r = p.add_run("方案设计类  ·  %s" % meta.get("category", "综合组"))
        set_run_font(r, ea="黑体", size=18, bold=True)

        if meta.get("stage") != "final":
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            label = "演示数据 · 不得提交" if meta.get("stage") == "demo" else "工作草稿 · 未通过最终预检"
            set_run_font(p.add_run(label), ea="黑体", size=13, bold=True)
        for _ in range(2):
            self.doc.add_paragraph()

        title = meta.get("title", "油气田开发方案设计")
        tsize = fit_font_size(title, max_cm=13.6, candidates=(26, 24, 22, 20, 18))
        p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        r = p.add_run(title)
        set_run_font(r, ea="黑体", size=tsize, bold=True)

        for _ in range(3):
            self.doc.add_paragraph()

        team = meta.get("team") or []
        leader = meta.get("leader") or (team[0].get("name", "") if team else "")
        team_name = meta.get("team_name") or meta.get("title", "")[:12]
        fields = [
            ("单位名称", meta.get("unit", "")),
            ("团队名称", team_name),
            ("负 责 人", leader),
            ("联系方式", meta.get("contact", "")),
            ("指导教师", meta.get("advisor", "").replace("指导教师：", "")),
            ("联系方式", meta.get("advisor_contact", "")),
        ]
        table = self.doc.add_table(rows=len(fields), cols=2)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        for i, (lab, val) in enumerate(fields):
            c0, c1 = table.cell(i, 0), table.cell(i, 1)
            c0.width, c1.width = Cm(4.2), Cm(7.8)
            for cell, txt, align in ((c0, lab + "：", WD_ALIGN_PARAGRAPH.RIGHT),
                                     (c1, val if val else "　" * 6, WD_ALIGN_PARAGRAPH.LEFT)):
                p = cell.paragraphs[0]
                p.alignment = align
                p.paragraph_format.first_line_indent = Cm(0)
                p.paragraph_format.line_spacing = 1.5
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(2)
                r = p.add_run(txt)
                set_run_font(r, ea="黑体", size=14)
        set_table_no_borders(table)

        for _ in range(4):
            self.doc.add_paragraph()

        p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        r = p.add_run("完成日期    %s" % meta.get("date", ""))
        set_run_font(r, ea="黑体", size=14)

        p = self.doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(6)
        r = p.add_run("全国石油工程设计大赛组织委员会制")
        set_run_font(r, ea="黑体", size=14)

    # ---------- 前置部分
    def front(self):
        sec = self.doc.add_section(WD_SECTION.NEW_PAGE)
        sec.top_margin = sec.bottom_margin = Cm(3.0)
        sec.left_margin = sec.right_margin = Cm(3.0)
        sec.header_distance = sec.footer_distance = Cm(2.0)
        self._page_number_format(sec, "upperRoman", 1)
        self._header_footer(sec, page_fmt="upperRoman", show_header=False)

        h = self.doc.add_paragraph()
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        h.paragraph_format.first_line_indent = Cm(0)
        h.paragraph_format.space_after = Pt(18)
        r = h.add_run("作品说明")
        set_run_font(r, ea="黑体", size=26, bold=True)

        for para in self.spec.get("summary", []):
            self._front_para(resolve(para, self.numbering))

        kw = self.spec.get("keywords")
        if kw:
            p = self.doc.add_paragraph()
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = 1.5
            p.paragraph_format.space_before = Pt(8)
            r = p.add_run("关键词：")
            set_run_font(r, ea="黑体", size=14, bold=True)
            r = p.add_run(kw if isinstance(kw, str) else "；".join(kw))
            set_run_font(r, ea="宋体", size=14)

        # 原创声明
        for _ in range(2):
            self.doc.add_paragraph()
        p = self.doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.line_spacing = 1.5
        declaration = ("本参赛作品由团队成员独立完成，不存在剽窃、抄袭等侵权现象。若违反规定，自愿放弃参赛资格并承担相关责任。"
                       if self.meta.get("stage") == "final" else "原 创 声 明（由团队根据当届正式要求审核，草稿不作声明）")
        r = p.add_run(declaration)
        set_run_font(r, ea="宋体", size=12)
        p = self.doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(24)
        r = p.add_run("负责人签字：____________        团队成员签字：____________")
        set_run_font(r, ea="宋体", size=12)
        p = self.doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(12)
        r = p.add_run("日期：______年____月____日")
        set_run_font(r, ea="宋体", size=12)

        # 目录
        self.doc.add_page_break()
        h = self.doc.add_paragraph()
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        h.paragraph_format.first_line_indent = Cm(0)
        h.paragraph_format.space_after = Pt(12)
        r = h.add_run("目  录")
        set_run_font(r, ea="黑体", size=15, bold=True)

        p = self.doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        add_field(p, 'TOC \\o "1-%d" \\h \\z \\u' % int(self.meta.get("toc_depth", 3)),
                  placeholder="右键单击此处并选择“更新域”生成目录")

        self._enable_update_fields()

    def _front_para(self, text):
        for chunk in str(text).split("\n"):
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.line_spacing = 1.5
            set_first_line_chars(p._p.get_or_add_pPr(), 200)
            add_body_runs(p, chunk, 14)

    def _enable_update_fields(self):
        settings = self.doc.settings.element
        if settings.find(qn("w:updateFields")) is None:
            settings.append(_el("w:updateFields", val="true"))

    def _page_number_format(self, sec, fmt, start):
        sectPr = sec._sectPr
        old = sectPr.find(qn("w:pgNumType"))
        if old is not None:
            sectPr.remove(old)
        pg = OxmlElement("w:pgNumType")
        pg.set(qn("w:fmt"), fmt); pg.set(qn("w:start"), str(start))
        _insert_ordered(sectPr, pg, SECTPR_ORDER, "pgNumType")

    def _header_footer(self, sec, page_fmt="decimal", chapter_title=None, show_header=True):
        sec.header.is_linked_to_previous = False
        sec.footer.is_linked_to_previous = False
        hp = sec.header.paragraphs[0]
        for r in list(hp.runs):
            r._r.getparent().remove(r._r)
        hp.paragraph_format.first_line_indent = Cm(0)
        hp.paragraph_format.tab_stops.clear_all()
        if show_header and chapter_title:
            hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            label = "【演示】" if self.meta.get("stage") == "demo" else "【草稿】" if self.meta.get("stage") != "final" else ""
            r = hp.add_run(label + chapter_title)
            set_run_font(r, ea="黑体", size=10.5)
            pPr = hp._p.get_or_add_pPr()
            pbdr = OxmlElement("w:pBdr")
            bottom = OxmlElement("w:bottom")
            bottom.set(qn("w:val"), "single"); bottom.set(qn("w:sz"), "4")
            bottom.set(qn("w:space"), "1"); bottom.set(qn("w:color"), "000000")
            pbdr.append(bottom)
            _insert_ordered(pPr, pbdr, PPR_ORDER, "pBdr")

        fp = sec.footer.paragraphs[0]
        for r in list(fp.runs):
            r._r.getparent().remove(r._r)
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fp.paragraph_format.first_line_indent = Cm(0)
        r = fp.add_run("— ")
        set_run_font(r, ea="Times New Roman", size=10.5)
        add_field(fp, "PAGE", "I" if page_fmt == "upperRoman" else "1")
        r = fp.add_run(" —")
        set_run_font(r, ea="Times New Roman", size=10.5)

    # ---------- 正文
    def _new_body_section(self, chapter_title, first=False):
        sec = self.doc.add_section(WD_SECTION.NEW_PAGE)
        sec.top_margin = sec.bottom_margin = Cm(3.0)
        sec.left_margin = sec.right_margin = Cm(3.0)
        sec.header_distance = sec.footer_distance = Cm(2.0)
        if first:
            self._page_number_format(sec, "decimal", 1)
        else:
            # add_section 会复制上一节的起始页码，必须移除，保证全书连续编号
            old = sec._sectPr.find(qn("w:pgNumType"))
            if old is not None:
                sec._sectPr.remove(old)
        self._header_footer(sec, page_fmt="decimal", chapter_title=chapter_title, show_header=True)
        return sec

    def body(self):
        ch = 0
        first = True
        for chap in self.spec.get("chapters", []):
            if chap.get("appendix"):
                continue
            ch += 1
            self.numbering.set_chapter(ch)
            title = "第%d章  %s" % (ch, chap.get("title", ""))
            self._new_body_section(title, first)
            first = False
            self.chapter(chap.get("title", ""), ch)
            for sec_def in chap.get("sections", []):
                self.section(sec_def)
            for b in chap.get("blocks", []):
                self.block(b)

        for ap in self.spec.get("appendix", []):
            letter = ap.get("letter", "A")
            self.numbering.set_chapter(letter)
            title = ap.get("title", "附录%s" % letter)
            self._new_body_section(title, first)
            first = False
            self.chapter(ap.get("title", ""), letter, appendix=True)
            for sec_def in ap.get("sections", []):
                self.section(sec_def)
            for b in ap.get("blocks", []):
                self.block(b)

        self.references()

    def chapter(self, title, num, appendix=False):
        p = self.doc.add_paragraph(style="Heading 1")
        p.paragraph_format.page_break_before = False
        if num is None:
            text = title
        elif appendix:
            text = title
        else:
            text = "第%d章  %s" % (num, title)
        r = p.add_run(text)
        set_run_font(r, ea="黑体", size=16, bold=True)
        self._si = 0
        self._h3_index = 0
        self._bookmark_id += 1

    def section(self, sec_def):
        title = sec_def.get("title", "")
        if title:
            p = self.doc.add_paragraph(style="Heading 2")
            label = "%s.%d" % (self.numbering.chapter, self._sec_index() + 1)
            self._set_sec_index(self._sec_index() + 1)
            self._h3_index = 0
            r = p.add_run("%s  %s" % (label, title))
            set_run_font(r, ea="黑体", size=14, bold=True)
        for b in sec_def.get("blocks", []):
            self.block(b)

    # 章节内小节计数
    def _sec_index(self):
        return getattr(self, "_si", 0)

    def _set_sec_index(self, v):
        self._si = v

    def block(self, b):
        t = b.get("type")
        if t == "p":
            self.para(resolve(b.get("text", ""), self.numbering))
        elif t == "bullets":
            for i, item in enumerate(b.get("items", [])):
                p = self.doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.74)
                p.paragraph_format.first_line_indent = Cm(-0.74)
                prefix = "%d）" % (i + 1) if b.get("ordered", True) else "· "
                r = p.add_run(prefix)
                set_run_font(r, size=12)
                add_body_runs(p, resolve(item, self.numbering), 12)
        elif t == "h3":
            p = self.doc.add_paragraph(style="Heading 3")
            self._h3_index += 1
            label = "%s.%d" % (self._h3_parent(), self._h3_index)
            text = "%s  %s" % (label, resolve(b.get("title", ""), self.numbering))
            r = p.add_run(text)
            set_run_font(r, ea="黑体", size=12, bold=True)
        elif t == "h4":
            p = self.doc.add_paragraph()
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.space_before = Pt(6)
            keep_with_next(p)
            r = p.add_run(resolve(b.get("title", ""), self.numbering))
            set_run_font(r, ea="黑体", size=12, bold=True)
        elif t == "fig":
            self.figure(b)
        elif t == "table":
            self.table(b)
        elif t == "eq":
            self.equation(b)
        elif t == "pagebreak":
            self.doc.add_page_break()
        elif t == "callout":
            self.callout(b)
        elif t == "quote":
            p = self.doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.74)
            p.paragraph_format.right_indent = Cm(0.74)
            p.paragraph_format.first_line_indent = Cm(0)
            r = p.add_run(resolve(b.get("text", ""), self.numbering))
            set_run_font(r, size=10.5, italic=True)
        else:
            raise ValueError("未知 block 类型: %s" % t)

    def _h3_parent(self):
        # 由 section() 维护：3 级编号 = 章.节.序号
        return "%s.%d" % (self.numbering.chapter, self._sec_index())

    def para(self, text):
        for chunk in str(text).split("\n"):
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            set_first_line_chars(p._p.get_or_add_pPr(), 200)
            add_body_runs(p, chunk, 12)

    def _evidence_note(self, b):
        note = b.get("note", "")
        evidence = b.get("evidence", {})
        if isinstance(evidence, dict) and evidence.get("source"):
            msg = "依据：" + str(evidence["source"])
            if evidence.get("method"):
                msg += "；方法：" + str(evidence["method"])
            if evidence.get("kind") in ("schematic", "demo"):
                msg += "；仅示意/演示，不代表工程模拟结果"
            return "；".join(x for x in (note, msg) if x)
        return note

    def figure(self, b):
        if not b.get("key"):
            raise ValueError("图缺少 key，无法自动编号")
        path = b.get("path")
        if not path and b.get("params"):
            import figkit
            import simkit
            os.makedirs(self.fig_dir, exist_ok=True)
            path = os.path.join(self.fig_dir, "%s.png" % (b.get("key") or "fig"))
            spec = dict(b["params"]); spec.setdefault("title", None)
            reuse = self.meta.get("reuse_figs") and os.path.exists(path)
            ftype = spec.get("type")
            if not reuse:
                if ftype in simkit.SIM_TYPES:
                    simkit.render(spec, path)
                else:
                    figkit.render(spec, path)
        if not path:
            raise ValueError("图 %s 缺少 path 或 params" % b.get("key"))
        if not os.path.isabs(path):
            path = os.path.join(self.base, path)
        width = min(float(b.get("width", 14)), TEXT_W)
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(3)
        keep_with_next(p)
        p.add_run().add_picture(path, width=Cm(width))
        cap = self.doc.add_paragraph(style="Caption Fig")
        text = resolve(b.get("caption", ""), self.numbering)
        lbl = self.numbering.fig.get(b.get("key"), "")
        r = cap.add_run(("%s  %s" % (lbl, text)).strip())
        set_run_font(r, size=CAP_PT)
        note = self._evidence_note(b)
        if note:
            np_ = self.doc.add_paragraph()
            np_.alignment = WD_ALIGN_PARAGRAPH.CENTER
            np_.paragraph_format.first_line_indent = Cm(0)
            r = np_.add_run("注：" + resolve(note, self.numbering))
            set_run_font(r, size=9)

    def table(self, b):
        if not b.get("key"):
            raise ValueError("表缺少 key，无法自动编号")
        header = b.get("header", [])
        rows = b.get("rows", [])
        if not header:
            raise ValueError("表 %s 缺少 header" % b.get("key"))
        cap = self.doc.add_paragraph(style="Caption Tab")
        lbl = self.numbering.tab.get(b.get("key"), "")
        r = cap.add_run(("%s  %s" % (lbl, resolve(b.get("caption", ""), self.numbering))).strip())
        set_run_font(r, size=CAP_PT)
        keep_with_next(cap)

        ncol = len(header)
        table = self.doc.add_table(rows=len(rows) + 1, cols=ncol)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = b.get("autofit", False)
        widths = b.get("widths")
        if widths:
            total = sum(widths)
            widths = [w * TEXT_W / total for w in widths]
        else:
            widths = [TEXT_W / ncol] * ncol
        for j, h in enumerate(header):
            cell = table.cell(0, j)
            cell.width = Cm(widths[j])
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.line_spacing = Pt(14)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            r = p.add_run(resolve(str(h), self.numbering))
            set_run_font(r, ea="黑体", size=10.5, bold=True)
        for i, row in enumerate(rows, 1):
            for j, val in enumerate(row):
                cell = table.cell(i, j)
                cell.width = Cm(widths[j])
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER if b.get("align", "center") == "center" else WD_ALIGN_PARAGRAPH.LEFT
                p.paragraph_format.first_line_indent = Cm(0)
                p.paragraph_format.line_spacing = Pt(14)
                p.paragraph_format.space_before = Pt(1)
                p.paragraph_format.space_after = Pt(1)
                add_body_runs(p, resolve(str(val), self.numbering), 10.5)
        set_table_three_line(table)
        set_table_cell_margins(table)
        set_repeat_header(table.rows[0])
        for row in table.rows:
            no_split(row)
        # 单元格垂直居中
        for row in table.rows:
            for cell in row.cells:
                tcPr = cell._tc.get_or_add_tcPr()
                va = OxmlElement("w:vAlign"); va.set(qn("w:val"), "center")
                _insert_ordered(tcPr, va, TCPR_ORDER, "vAlign")
        note = self._evidence_note(b)
        if note:
            np_ = self.doc.add_paragraph()
            np_.paragraph_format.first_line_indent = Cm(0)
            np_.paragraph_format.space_before = Pt(2)
            np_.paragraph_format.space_after = Pt(8)
            r = np_.add_run("注：" + resolve(note, self.numbering))
            set_run_font(r, size=9)
        else:
            self.doc.add_paragraph().paragraph_format.space_after = Pt(4)

    def equation(self, b):
        p = self.doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(6)
        tabs = p.paragraph_format.tab_stops
        tabs.add_tab_stop(Cm(TEXT_W / 2), WD_TAB_ALIGNMENT.CENTER)
        tabs.add_tab_stop(Cm(TEXT_W), WD_TAB_ALIGNMENT.RIGHT)
        key = b.get("key")
        if not key:
            raise ValueError("公式缺少 key，无法自动编号")
        lbl = self.numbering.eq.get(key, "")
        if not lbl:
            raise ValueError("公式编号未在预扫描中登记: %s" % key)
        r = p.add_run("\t")
        set_run_font(r, size=11)
        add_math_runs(p, resolve(b.get("text", ""), self.numbering), size=11)
        r = p.add_run("\t(" + lbl.strip("()") + ")")
        set_run_font(r, size=11)
        note = self._evidence_note(b)
        if note:
            np_ = self.doc.add_paragraph()
            np_.paragraph_format.first_line_indent = Cm(0)
            set_run_font(np_.add_run("注：" + resolve(note, self.numbering)), size=9)

    def callout(self, b):
        table = self.doc.add_table(rows=1, cols=1)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell = table.cell(0, 0)
        cell.width = Cm(TEXT_W)
        shade(cell, "F2F6FA")
        tcPr = cell._tc.get_or_add_tcPr()
        borders = OxmlElement("w:tcBorders")
        for side in ("top", "bottom", "right"):
            e = OxmlElement("w:" + side); e.set(qn("w:val"), "nil"); borders.append(e)
        e = OxmlElement("w:left"); e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "18")
        e.set(qn("w:color"), "2E5E8C"); borders.append(e)
        tcPr.append(borders)
        p = cell.paragraphs[0]
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(4)
        if b.get("title"):
            r = p.add_run(resolve(b["title"], self.numbering) + "：")
            set_run_font(r, ea="黑体", size=10.5, bold=True)
        r = p.add_run(resolve(b.get("text", ""), self.numbering))
        set_run_font(r, size=10.5)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    def references(self):
        refs = self.spec.get("references") or []
        if not refs:
            return
        self._new_body_section("参考文献", first=False)
        self.chapter("参考文献", None)
        for i, ref in enumerate(refs, 1):
            p = self.doc.add_paragraph()
            p.paragraph_format.first_line_indent = Cm(0)
            p.paragraph_format.left_indent = Cm(0.9)
            p.paragraph_format.first_line_indent = Cm(-0.9)
            p.paragraph_format.line_spacing = 1.25
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run("[%d] %s" % (i, ref))
            set_run_font(r, size=10.5)

    def render(self, out_path):
        self.prescan()
        self.cover()
        self.front()
        self.body()
        self.doc.core_properties.title = self.meta.get("title", "")
        self.doc.core_properties.author = self.meta.get("team_no", "")
        self.doc.save(out_path)
        return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("blueprint")
    ap.add_argument("-o", "--output", default=None)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check-refs", action="store_true", help="仅交叉引用报告（旧版兼容）")
    mode.add_argument("--preflight", action="store_true", help="输出结构及数据卡预检 JSON，不生成文档或图")
    ap.add_argument("--final", action="store_true", help="启用最终版质量门槛（非工程认证）")
    ap.add_argument("--force", action="store_true", help="允许覆盖已有 DOCX")
    args = ap.parse_args()
    if (args.preflight or args.check_refs) and args.output:
        ap.error("报告模式不支持 -o；可重定向 stdout")
    if args.check_refs and args.final:
        ap.error("--final 请配合 --preflight 或实际装配使用")
    path = os.path.abspath(args.blueprint)
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            spec = json.load(f)
    except (ValueError, OSError) as exc:
        if args.check_refs:
            print(json.dumps({"targets": [], "references": 0, "errors": [str(exc)]}, ensure_ascii=False))
        elif args.preflight:
            print_report({"errors": [{"path": "$", "message": str(exc)}], "warnings": []})
        else:
            print("ERROR: %s" % exc, file=sys.stderr)
        return 2
    if args.check_refs:
        report = crossref_report(spec)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1 if report["errors"] else 0
    compiled, report = preflight(spec, os.path.dirname(path), final=args.final)
    if args.preflight:
        print_report(report)
        return 1 if report["errors"] else 0
    if report["errors"]:
        for item in report["errors"]:
            print("ERROR %s: %s" % (item["path"], item["message"]), file=sys.stderr)
        return 1
    if not args.final and compiled["meta"].get("stage") != "demo":
        compiled["meta"]["stage"] = "draft"
    out = os.path.abspath(args.output or os.path.splitext(path)[0] + ".docx")
    if os.path.exists(out) and not args.force:
        print("ERROR: 输出已存在；若确需覆盖请指定 --force", file=sys.stderr)
        return 2
    if os.path.splitext(out)[1].lower() != ".docx" or out == path:
        print("ERROR: 输出必须为独立 .docx 文件", file=sys.stderr)
        return 2
    print("预检通过：%d 个警告；%s" % (len(report["warnings"]), "最终预检（仍需人工工程审核）" if args.final else "草稿/演示模式"), file=sys.stderr)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".docx", dir=os.path.dirname(out), delete=False) as f:
            tmp = f.name
        Builder(compiled, os.path.dirname(path), out).render(tmp)
        os.replace(tmp, out)
    except (OSError, ValueError, TypeError, KeyError, ImportError) as exc:
        print("ERROR: 装配失败：%s" % exc, file=sys.stderr)
        return 2
    finally:
        if tmp and os.path.exists(tmp):
            os.remove(tmp)
    print("OK: %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
