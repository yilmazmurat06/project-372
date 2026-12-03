"""Markdown raporu veya demo .txt dizinini PDF'e çevirir (Markdown + headless Chrome).

Kullanım:
    pip3 install markdown
    python3 docs/diagram/build_report_pdf.py
    python3 docs/diagram/build_report_pdf.py backend/REPORT.md --output output/pdf/MURAT_TEKNIK_RAPOR.pdf
    python3 docs/diagram/build_report_pdf.py backend/examples --output output/pdf/DEMO_MEVZUAT.pdf
Çıktı: ARA_RAPOR.pdf
"""
import argparse
import html
import re
import subprocess
import tempfile
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[2]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

CSS = """
@page { size: A4; margin: 16mm 14mm; @bottom-right { content: counter(page); font-size: 8pt; color: #666; } }
@page wide { size: A4 landscape; margin: 8mm; }
body { font-family: -apple-system, "Helvetica Neue", Arial, sans-serif; font-size: 10pt; line-height: 1.45; color: #111; }
h1 { font-size: 20pt; border-bottom: 2px solid #333; padding-bottom: 6px; }
h2 { font-size: 15pt; margin-top: 22px; border-bottom: 1px solid #bbb; padding-bottom: 3px; page-break-after: avoid; }
h3 { font-size: 12pt; margin-top: 16px; page-break-after: avoid; }
h4, h5 { break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 8px 0 12px; font-size: 8.8pt; page-break-inside: auto; }
tr { page-break-inside: avoid; }
th, td { border: 1px solid #999; padding: 3px 6px; vertical-align: top; text-align: left; overflow-wrap: normal; word-break: normal; hyphens: none; }
th { background: #eee; }
code { font-family: Menlo, monospace; font-size: 8.6pt; background: #f3f3f3; padding: 0 2px; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; break-inside: avoid; }
blockquote { margin: 8px 0; padding: 4px 12px; border-left: 3px solid #999; color: #444; background: #f8f8f8; }
hr { border: 0; border-top: 1px solid #ccc; margin: 16px 0; }
.wide { page: wide; page-break-before: always; page-break-after: always; text-align: center; }
.wide img { max-height: 182mm; }
img { max-width: 100%; max-height: 225mm; }
p:has(> img:only-child) { text-align: center; break-inside: avoid; }
p:has(> img:only-child):has(+ p > em:only-child) { break-after: avoid; }
.policy + .policy { break-before: page; }
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", default=ROOT / "docs/proje/ARA_RAPOR.md")
    parser.add_argument("--output", type=Path, default=ROOT / "ARA_RAPOR.pdf")
    args = parser.parse_args()
    source, output = args.source.resolve(), args.output.resolve()
    asset_dir = source if source.is_dir() else source.parent
    if source.is_dir():
        documents = []
        for path in sorted(source.glob("*.txt")):
            title, content = path.read_text(encoding="utf-8").split("\n", 1)
            documents.append('<div class="policy" markdown="1">\n\n# ' + title + '\n\n' + content + '\n\n</div>')
        if not documents:
            parser.error("Kaynak dizinde .txt dokümanı yok.")
        md = "\n\n".join(documents)
    else:
        md = source.read_text(encoding="utf-8")
    # PDF'te çalışmayan dosya bağlantılarını düz metne çevir
    md = re.sub(r"(?<!!)\[([^\]]+)\]\((?!http)[^)]+\)", r"\1", md)
    diagram_paths = {ROOT / "docs/eer.png", ROOT / "docs/sema.png"}

    def render_diagram(match):
        alt, path = match.groups()
        if (asset_dir / path).resolve() not in diagram_paths:
            return match.group(0)
        return f'<div class="wide"><img alt="{html.escape(alt)}" src="{html.escape(path)}"></div>'

    # Yalnızca EER ve ilişkisel şema diyagramları yatay sayfada basılır.
    md = re.sub(r"(?m)^!\[([^\]\n]*)\]\(([^)\n]+)\)[ \t]*$", render_diagram, md)
    # python-markdown tablo öncesinde boş satır ister
    lines, out = md.split("\n"), []
    for prev, cur in zip([""] + lines, lines):
        if cur.startswith("|") and prev and not prev.startswith("|"):
            out.append("")
        out.append(cur)
    md = "\n".join(out)
    body = markdown.markdown(md, extensions=["tables", "fenced_code", "md_in_html"])
    document = f'<!doctype html><html lang="tr"><head><meta charset="utf-8"><base href="{asset_dir.as_uri()}/"><title>{html.escape(source.stem)}</title><style>{CSS}</style></head><body>{body}</body></html>'
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="workdesk-pdf-") as directory:
        tmp = Path(directory) / "report.html"
        tmp.write_text(document, encoding="utf-8")
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={directory}/chrome", f"--print-to-pdf={output}", tmp.as_uri()],
                       check=True, capture_output=True)
    print(f"{output} yazıldı")


if __name__ == "__main__":
    main()
