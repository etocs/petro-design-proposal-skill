"""Export a proposal preview and render selected pages, without editing source."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

def to_pdf_word(docx_path, pdf_path):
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

def to_pdf_libreoffice(docx_path, pdf_path):
    office = shutil.which("libreoffice") or shutil.which("soffice")
    if not office:
        raise RuntimeError("未找到 LibreOffice/soffice")
    with tempfile.TemporaryDirectory() as tmp:
        area = Path(tmp)
        result = subprocess.run(
            [office, "-env:UserInstallation=" + (area / "profile").as_uri(),
             "--headless", "--convert-to", "pdf", "--outdir", str(area), str(docx_path)],
            capture_output=True, text=True, timeout=180)
        converted = area / (docx_path.stem + ".pdf")
        if result.returncode or not converted.is_file():
            raise RuntimeError("LibreOffice 导出失败：" + (result.stderr or result.stdout))
        shutil.copyfile(converted, pdf_path)

def count_pages(pdf_path):
    pdfinfo = shutil.which("pdfinfo")
    if not pdfinfo:
        raise RuntimeError("未找到 pdfinfo；请安装 Poppler")
    result = subprocess.run([pdfinfo, str(pdf_path)], capture_output=True, text=True, check=True)
    match = re.search(r"^Pages:\s*(\d+)", result.stdout, re.M)
    if not match or int(match[1]) < 1:
        raise RuntimeError("无法读取 PDF 的有效页数")
    return int(match[1])

def parse_pages(s, total):
    if not s:
        return list(range(1, min(total, 6) + 1))
    out = set()
    for part in s.split(","):
        part = part.strip()
        if not re.fullmatch(r"\d+(?:-\d+)?", part):
            raise ValueError("页码格式错误：" + part)
        nums = [int(n) for n in part.split("-")]
        a, b = nums[0], nums[-1]
        if not 1 <= a <= b <= total:
            raise ValueError("页码超出范围或区间逆序：" + part + "（总页数 %d）" % total)
        out.update(range(a, b + 1))
    return sorted(out)

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("docx")
    ap.add_argument("--pdf", default=None)
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--pages", default=None)
    ap.add_argument("--dpi", type=int, default=110)
    ap.add_argument("--backend", choices=("auto", "word", "libreoffice"), default="auto")
    args = ap.parse_args(argv)
    if not 36 <= args.dpi <= 300:
        ap.error("--dpi 必须在 36–300 之间")
    docx_path = Path(args.docx).resolve()
    pdf_path = Path(args.pdf).resolve() if args.pdf else docx_path.with_suffix(".pdf")
    outdir = Path(args.outdir).resolve() if args.outdir else docx_path.parent / "_pages"
    if not docx_path.is_file() or docx_path.suffix.lower() != ".docx":
        ap.error("请输入存在的 .docx 文件")
    if pdf_path == docx_path or pdf_path.suffix.lower() != ".pdf":
        ap.error("PDF 输出必须为不同于输入的 .pdf 文件")
    tool = shutil.which("pdftoppm")
    if not tool:
        ap.error("未找到 pdftoppm；请安装 Poppler")
    backend = args.backend
    if backend == "auto":
        backend = "word" if sys.platform == "win32" else "libreoffice"
    try:
        # Stage only the PDF; failed conversions do not replace an old preview.
        with tempfile.TemporaryDirectory() as tmp:
            staged = Path(tmp) / "preview.pdf"
            if backend == "word":
                to_pdf_word(docx_path, staged)
            else:
                to_pdf_libreoffice(docx_path, staged)
            pages = count_pages(staged)
            selected = parse_pages(args.pages, pages)
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(staged, pdf_path)
        print("PDF: %s (%d 页，%s)" % (pdf_path, pages, backend))
        if backend == "libreoffice":
            print("WARN: LibreOffice 为跨平台预览；目录域和分页可能与 Microsoft Word 有差异，提交前请用规定的 Word 环境复核。")
        outdir.mkdir(parents=True, exist_ok=True)
        generated = []
        for p in selected:
            prefix = outdir / ("p%03d" % p)
            subprocess.run([tool, "-f", str(p), "-l", str(p), "-r", str(args.dpi),
                            "-png", "-singlefile", str(pdf_path), str(prefix)], check=True)
            image = prefix.with_suffix(".png")
            if not image.is_file():
                raise RuntimeError("未生成页图：" + str(image))
            generated.append(image)
        print("PNG: 本次生成 %d 张" % len(generated))
        for image in generated:
            print("  " + str(image))
        return 0
    except (OSError, ValueError, RuntimeError, ImportError, subprocess.SubprocessError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
