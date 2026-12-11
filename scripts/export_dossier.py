"""
Export docs/dossier/DOSSIER.md to DOSSIER.pdf (Final brief §3: "Submit DOSSIER.pdf, max 8 pages + appendices").

  python scripts/export_dossier.py              # -> docs/dossier/DOSSIER.html and DOSSIER.pdf (Chrome or Edge, headless)

Checks first that every generated number matches evidence/ (scripts/dossier_numbers.py), so a stale PDF cannot be
made. The Markdown subset used by the dossier (headings, paragraphs, lists, tables, **bold**, *italic*, `code`) is
converted here without extra packages; HTML comments are dropped. The page count is printed (limit: 8 + appendices).
"""

import html
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pfe import config  # noqa: E402

SRC = config.ROOT / "docs" / "dossier" / "DOSSIER.md"
CSS = """
@page { size: A4; margin: 16mm 15mm; }
body { font-family: "Segoe UI", Arial, sans-serif; font-size: 9.6pt; line-height: 1.38; color: #111; }
h1 { font-size: 16pt; margin: 0 0 4pt; } h2 { font-size: 12.5pt; margin: 12pt 0 4pt; border-bottom: 1px solid #ccc; }
h2.page { break-before: page; } p { margin: 3pt 0 5pt; } ul { margin: 2pt 0 5pt 14pt; padding: 0; }
table { border-collapse: collapse; margin: 4pt 0 6pt; font-size: 8.6pt; } th, td { border: 1px solid #bbb; padding: 2pt 5pt; }
th { background: #eef1f5; text-align: left; } td { text-align: right; } td:first-child { text-align: left; }
code { font-family: Consolas, monospace; font-size: 8.6pt; background: #f4f4f4; padding: 0 2px; }
"""
BREAK_BEFORE = ("D3.", "D6.")             # start these parts on a new page


def inline(text: str) -> str:
    t = html.escape(text, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*([^*]+)\*(?![\w*])", r"<i>\1</i>", t)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', t)
    return t


def to_html(md: str) -> str:
    md = re.sub(r"<!--.*?-->", "", md, flags=re.S)
    out, para, i = [], [], 0
    lines = md.splitlines()

    def flush():
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            flush()
        elif line.startswith("#"):
            flush()
            level = len(line) - len(line.lstrip("#"))
            text = line[level:].strip()
            cls = ' class="page"' if level == 2 and text.startswith(BREAK_BEFORE) else ""
            out.append(f"<h{level}{cls}>{inline(text)}</h{level}>")
        elif line.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            head, body = rows[0], [r for r in rows[1:] if not all(set(c) <= set("-: ") for c in r)]
            out.append("<table><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr>"
                       + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body)
                       + "</table>")
            continue
        elif re.match(r"^\s*[-*] ", line):
            flush()
            items = []
            while i < len(lines) and re.match(r"^\s*[-*] ", lines[i]):
                items.append(re.sub(r"^\s*[-*] ", "", lines[i]))
                i += 1
            out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>")
            continue
        else:
            para.append(line.strip())
        i += 1
    flush()
    return "\n".join(out)


def browser() -> str | None:
    for p in (shutil.which("chrome"), shutil.which("msedge"), r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", shutil.which("google-chrome"),
              shutil.which("chromium")):
        if p and Path(p).exists():
            return p
    return None


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    import importlib.util
    spec = importlib.util.spec_from_file_location("dossier_numbers", config.ROOT / "scripts" / "dossier_numbers.py")
    dn = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dn)
    if dn.main([]) != 0:
        print("refused: the dossier's numbers do not match evidence/ (run dossier_numbers.py --write)")
        return 1
    page = (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>DOSSIER</title><style>{CSS}</style>"
            f"</head><body>{to_html(SRC.read_text(encoding='utf-8'))}</body></html>")
    out_html, out_pdf = SRC.with_suffix(".html"), SRC.with_suffix(".pdf")
    out_html.write_text(page, encoding="utf-8")
    exe = browser()
    if not exe:
        print(f"wrote {out_html.name}; no Chrome/Edge found — open it in a browser and print to PDF")
        return 0
    subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={out_pdf}", out_html.resolve().as_uri()], check=True, capture_output=True, timeout=120)
    pages = len(re.findall(rb"/Type\s*/Page[^s]", out_pdf.read_bytes()))
    print(f"wrote {out_pdf.relative_to(config.ROOT)}: {pages} pages (limit: 8 + appendices; D6 is the appendix)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
