# -*- coding: utf-8 -*-
"""render_check — 用本机 Word 更新目录并导出 PDF，再渲染页面为 PNG 供目视检查。

用法:
    python render_check.py 方案.docx --pages 1-6,10
仅支持 Windows + Microsoft Word。
"""
import argparse
import glob
import os
import subprocess
import sys


def to_pdf(docx_path, pdf_path):
    import win32com.client as win32
    word = win32.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    doc = None
    try:
        doc = word.Documents.Open(os.path.abspath(docx_path), ReadOnly=False)
        try:
            doc.Fields.Update()
        except Exception:
            pass
        try:
            if doc.TablesOfContents.Count:
                doc.TablesOfContents(1).Update()
        except Exception:
            pass
        doc.SaveAs(os.path.abspath(pdf_path), FileFormat=17)
        pages = doc.ComputeStatistics(2)  # wdStatisticPages
    finally:
        if doc is not None:
            try:
                doc.Close(SaveChanges=False)
            except Exception:
                pass
        try:
            word.Quit()
        except Exception:
            pass
    return pages


def parse_pages(s, total):
    if not s:
        return list(range(1, min(total, 6) + 1))
    out = []
    for part in s.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-")
            out.extend(range(int(a), int(b) + 1))
        elif part:
            out.append(int(part))
    return [p for p in out if 1 <= p <= total]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("docx")
    ap.add_argument("--pdf", default=None)
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--pages", default=None)
    ap.add_argument("--dpi", default="110")
    args = ap.parse_args()

    docx_path = os.path.abspath(args.docx)
    stem = os.path.splitext(docx_path)[0]
    pdf_path = args.pdf or stem + ".pdf"
    outdir = args.outdir or os.path.join(os.path.dirname(docx_path), "_pages")
    os.makedirs(outdir, exist_ok=True)

    pages = to_pdf(docx_path, pdf_path)
    print("PDF: %s (%d pages)" % (pdf_path, pages))

    pdftoppm = None
    for c in ("pdftoppm", "pdftoppm.exe"):
        try:
            subprocess.run([c, "-v"], capture_output=True)
            pdftoppm = c
            break
        except Exception:
            continue
    if not pdftoppm:
        print("WARN: 未找到 pdftoppm，跳过页面截图")
        return

    for p in parse_pages(args.pages, pages):
        prefix = os.path.join(outdir, "p%02d" % p)
        subprocess.run([pdftoppm, "-f", str(p), "-l", str(p), "-r", args.dpi,
                        "-png", "-singlefile", pdf_path, prefix], check=False)
    imgs = sorted(glob.glob(os.path.join(outdir, "p*.png")))
    print("PNG: %d 张 -> %s" % (len(imgs), outdir))
    for i in imgs:
        print("  " + i)


if __name__ == "__main__":
    sys.exit(main())
