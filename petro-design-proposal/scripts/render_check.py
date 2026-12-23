# -*- coding: utf-8 -*-
"""Export a DOCX to PDF and render requested pages for visual inspection.

Word is preferred on Windows. LibreOffice is an alternative visual reference;
its layout/TOC may differ from the competition's required Word environment.
The input DOCX is never overwritten. PDF and PNG output are verified.
"""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


def word_pdf(docx_path, pdf_path):
    import win32com.client as win32
    word = win32.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    doc = None
    try:
        doc = word.Documents.Open(str(docx_path), ReadOnly=True)
        doc.Fields.Update()
        for i in range(1, doc.TablesOfContents.Count + 1):
            doc.TablesOfContents(i).Update()
        doc.ExportAsFixedFormat(str(pdf_path), 17)
    finally:
        if doc is not None:
            doc.Close(SaveChanges=False)
        word.Quit()


def libreoffice_pdf(docx_path, pdf_path, soffice):
    with tempfile.TemporaryDirectory(prefix="petro-render-") as d:
        home = Path(d)
        result = subprocess.run([soffice, "-env:UserInstallation=" + (home / "profile").as_uri(),
                                 "--headless", "--convert-to", "pdf", "--outdir", str(home), str(docx_path)],
                                capture_output=True, text=True, timeout=300)
        generated = home / (docx_path.stem + ".pdf")
        if result.returncode or not generated.is_file() or not generated.stat().st_size:
            raise RuntimeError("LibreOffice PDF 导出失败：" + (result.stderr or result.stdout))
        shutil.copyfile(generated, pdf_path)


def pdf_pages(pdf_path):
    exe = shutil.which("pdfinfo")
    if not exe:
        raise RuntimeError("未安装 Poppler 的 pdfinfo；无法确认 PDF 页数")
    result = subprocess.run([exe, str(pdf_path)], capture_output=True, text=True, check=True,
                            timeout=60, env={**os.environ, "LC_ALL": "C"})
    match = re.search(r"^Pages:\s*(\d+)\s*$", result.stdout, re.M)
    if not match or int(match.group(1)) <= 0:
        raise RuntimeError("无法确认 PDF 页数")
    return int(match.group(1))


def parse_pages(spec, total):
    if not spec:
        return list(range(1, min(total, 6) + 1))
    out = set()
    for part in spec.split(","):
        match = re.fullmatch(r"\s*(\d+)(?:\s*-\s*(\d+))?\s*", part)
        if not match:
            raise ValueError("页码格式无效：%s" % part)
        start, end = int(match[1]), int(match[2] or match[1])
        if not 1 <= start <= end <= total:
            raise ValueError("页码超出范围或倒序：%s（共 %d 页）" % (part, total))
        out.update(range(start, end + 1))
    return sorted(out)


def main():
    ap = argparse.ArgumentParser(description="DOCX → PDF → 指定页面截图；不覆盖源 DOCX")
    ap.add_argument("docx")
    ap.add_argument("--pdf")
    ap.add_argument("--outdir")
    ap.add_argument("--pages")
    ap.add_argument("--dpi", type=int, default=110)
    ap.add_argument("--engine", choices=("auto", "word", "libreoffice"), default="auto")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    docx = Path(args.docx).resolve()
    pdf = Path(args.pdf).resolve() if args.pdf else docx.with_suffix(".pdf")
    outdir = Path(args.outdir).resolve() if args.outdir else docx.parent / "_pages"
    if not docx.is_file() or docx.suffix.lower() != ".docx":
        ap.error("源 DOCX 不存在或扩展名不正确")
    if pdf.suffix.lower() != ".pdf" or pdf == docx:
        ap.error("输出必须为独立 PDF 文件")
    if pdf.exists() and not args.force:
        ap.error("PDF 已存在，确需覆盖时指定 --force")
    if not 72 <= args.dpi <= 300:
        ap.error("DPI 必须在 72–300 之间")
    soffice = shutil.which("libreoffice") or shutil.which("soffice")
    renderer = shutil.which("pdftoppm")
    if not renderer or not shutil.which("pdfinfo"):
        ap.error("需要安装 Poppler（pdfinfo、pdftoppm）")
    engine = args.engine
    if engine == "auto":
        engine = "word" if sys.platform == "win32" else "libreoffice"
    if engine == "libreoffice" and not soffice:
        ap.error("未找到 LibreOffice/soffice；请安装后重试或在 Windows 上使用 --engine word")
    if engine == "word" and sys.platform != "win32":
        ap.error("Word COM 仅可在 Windows 上运行")
    try:
        with tempfile.TemporaryDirectory(prefix="petro-pdf-", dir=pdf.parent) as d:
            temp_pdf = Path(d) / "rendered.pdf"
            if engine == "word":
                word_pdf(docx, temp_pdf)
            else:
                libreoffice_pdf(docx, temp_pdf, soffice)
                print("WARN: LibreOffice 仅供辅助目视检查；最终提交前用赛事要求的 Word 环境复核目录与版式。", file=sys.stderr)
            if not temp_pdf.is_file() or not temp_pdf.stat().st_size:
                raise RuntimeError("PDF 导出结果为空")
            total = pdf_pages(temp_pdf)
            pages = parse_pages(args.pages, total)
            outdir.mkdir(parents=True, exist_ok=True)
            targets = [outdir / ("p%03d.png" % p) for p in pages]
            if not args.force and any(target.exists() for target in targets):
                raise RuntimeError("页面截图已存在；确需覆盖时指定 --force")
            with tempfile.TemporaryDirectory(prefix="petro-png-", dir=outdir) as t:
                for page, dest in zip(pages, targets):
                    prefix = Path(t) / dest.stem
                    subprocess.run([renderer, "-f", str(page), "-l", str(page), "-r", str(args.dpi),
                                    "-png", "-singlefile", str(temp_pdf), str(prefix)], check=True, timeout=90)
                    if not prefix.with_suffix(".png").is_file() or not prefix.with_suffix(".png").stat().st_size:
                        raise RuntimeError("第 %d 页截图未生成" % page)
                for dest in targets:
                    os.replace(Path(t) / dest.name, dest)
            os.replace(temp_pdf, pdf)
        print("PDF: %s（%d 页；%s）" % (pdf, total, engine))
        print("PNG: %d 张" % len(targets))
        for target in targets:
            print("  " + str(target))
        return 0
    except Exception as exc:
        print("ERROR: 页面渲染失败：%s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
