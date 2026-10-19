"""ARA_RAPOR.md dosyasını PDF'e çevirir (Python 'markdown' paketi + headless Chrome).

Kullanım:
    pip3 install markdown
    python3 docs/diagram/build_report_pdf.py
Çıktı: ARA_RAPOR.pdf
"""
import re
import subprocess
import tempfile
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[2]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

CSS = """
@page { size: A4; margin: 16mm 14mm; }
@page wide { size: A4 landscape; margin: 8mm; }
body { font-family: -apple-system, "Helvetica Neue", Arial, sans-serif; font-size: 10pt; line-height: 1.45; color: #111; }
h1 { font-size: 20pt; border-bottom: 2px solid #333; padding-bottom: 6px; }
h2 { font-size: 15pt; margin-top: 22px; border-bottom: 1px solid #bbb; padding-bottom: 3px; page-break-after: avoid; }
h3 { font-size: 12pt; margin-top: 16px; page-break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 8px 0 12px; font-size: 8.8pt; page-break-inside: auto; }
tr { page-break-inside: avoid; }
th, td { border: 1px solid #999; padding: 3px 6px; vertical-align: top; text-align: left; }
th { background: #eee; }
code { font-family: Menlo, monospace; font-size: 8.6pt; background: #f3f3f3; padding: 0 2px; }
blockquote { margin: 8px 0; padding: 4px 12px; border-left: 3px solid #999; color: #444; background: #f8f8f8; }
hr { border: 0; border-top: 1px solid #ccc; margin: 16px 0; }
.wide { page: wide; page-break-before: always; page-break-after: always; text-align: center; }
.wide img { max-width: 100%; max-height: 182mm; }
img { max-width: 100%; }
"""


def main():
    md = (ROOT / "ARA_RAPOR.md").read_text(encoding="utf-8")
    # PDF'te çalışmayan dosya bağlantılarını düz metne çevir
    md = re.sub(r"(?<!!)\[([^\]]+)\]\((?!http)[^)]+\)", r"\1", md)
    # diyagramları yatay sayfaya al
    md = re.sub(r"!\[([^\]]*)\]\((docs/[^)]+\.png)\)", r'<div class="wide"><img alt="\1" src="\2"></div>', md)
    # python-markdown tablo öncesinde boş satır ister
    lines, out = md.split("\n"), []
    for prev, cur in zip([""] + lines, lines):
        if cur.startswith("|") and prev and not prev.startswith("|"):
            out.append("")
        out.append(cur)
    md = "\n".join(out)
    body = markdown.markdown(md, extensions=["tables", "fenced_code", "md_in_html"])
    html = f'<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>WorkDesk Ara Rapor</title><style>{CSS}</style></head><body>{body}</body></html>'
    tmp = ROOT / "ARA_RAPOR.tmp.html"
    tmp.write_text(html, encoding="utf-8")
    try:
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={ROOT / 'ARA_RAPOR.pdf'}", tmp.as_uri()],
                       check=True, capture_output=True)
    finally:
        tmp.unlink(missing_ok=True)
    print("ARA_RAPOR.pdf yazıldı")


if __name__ == "__main__":
    main()
