"""Build A4 PDFs of the stakeholder documents in docs/, next to their Markdown source.

The documents to send to the ARPTC (the cahier des charges, the open questions): the same
text, checkboxes kept, the document's title and page numbers in the footer, bookmarks from
the headings, the SyRH font embedded. Needs Google Chrome. From the repository root:

    uv run --no-project --with markdown --with playwright python docs/build_pdf.py

builds every document of DOCUMENTS; pass file names to build only those, e.g.
`... docs/build_pdf.py questions-ouvertes.md`.
"""

import base64
import html
import re
import sys
from pathlib import Path

import markdown
from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parent
DOCUMENTS = ["cahier-des-charges-sirh-arptc.md", "questions-ouvertes.md"]
FONTS = DOCS.parent / "frontend/node_modules/@fontsource-variable/plus-jakarta-sans/files"


def font_faces() -> str:
    """The SyRH font, embedded; the PDF falls back to the system font without node_modules."""
    faces = []
    for subset, ranges in (
        ("latin", "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, "
                  "U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD"),
        ("latin-ext", "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, "
                      "U+1E00-1E9F, U+20A0-20AB, U+20AD-20C0, U+2113, U+2C60-2C7F, U+A720-A7FF"),
    ):  # fmt: skip
        path = FONTS / f"plus-jakarta-sans-{subset}-wght-normal.woff2"
        if path.exists():
            data = base64.b64encode(path.read_bytes()).decode()
            faces.append(
                "@font-face { font-family: 'Plus Jakarta Sans'; font-weight: 200 800;"
                f" src: url(data:font/woff2;base64,{data}) format('woff2');"
                f" unicode-range: {ranges}; }}"
            )
    return "\n".join(faces)


STYLE = """
@page { size: A4; margin: 18mm 16mm 20mm; }
* { box-sizing: border-box; }
body {
  margin: 0; color: #1b1b19;
  font: 10.5pt/1.5 "Plus Jakarta Sans", system-ui, -apple-system, "Segoe UI", sans-serif;
  -webkit-print-color-adjust: exact; print-color-adjust: exact;
}
h1 { font-size: 20pt; line-height: 1.2; letter-spacing: -0.02em; margin: 0 0 0.6rem; }
h1::before {
  content: "S"; display: inline-grid; place-items: center; width: 1.6em; height: 1.6em;
  margin-right: 0.5em; border-radius: 0.35em; background: #c8f04e; font-size: 0.7em;
  vertical-align: 0.15em;
}
h2 {
  font-size: 14pt; margin: 1.6rem 0 0.6rem; padding-top: 0.9rem;
  border-top: 1px solid #e3e3dc; break-after: avoid;
}
h3 { font-size: 11.5pt; margin: 1.1rem 0 0.4rem; break-after: avoid; }
p { margin: 0.4rem 0; }
ol { padding-left: 1.4rem; margin: 0.4rem 0; }
li { margin: 0.15rem 0; }
a { color: inherit; text-decoration: none; }
ul { padding-left: 1.2rem; margin: 0.4rem 0; }
ul.questions { list-style: none; padding-left: 0; }
ul.questions > li {
  position: relative; padding: 0.55rem 0 0.55rem 1.6rem; border-bottom: 1px solid #efefe9;
  break-inside: avoid;
}
ul.questions > li > ul { color: #4a4a44; font-size: 9.5pt; margin-top: 0.25rem; }
.case {
  position: absolute; left: 0; top: 0.75rem; width: 0.85rem; height: 0.85rem;
  border: 1.5px solid #66665f; border-radius: 0.2rem;
}
.case.cochee { background: #c8f04e; border-color: #1b1b19; }
.case.cochee::after {
  content: "✓"; position: absolute; inset: 0; display: grid; place-items: center;
  font-size: 0.7rem; font-weight: 800; line-height: 1;
}
table { width: 100%; border-collapse: collapse; margin: 0.8rem 0; font-size: 8.5pt; }
th, td { text-align: left; vertical-align: top; padding: 0.35rem 0.45rem; border-bottom: 1px solid #e3e3dc; }
th { color: #66665f; font-weight: 600; background: #f4f4f0; }
tr { break-inside: avoid; }
td.id { white-space: nowrap; font-weight: 600; }
thead { display: table-header-group; }
code { background: #efefe9; padding: 0 0.25rem; border-radius: 0.25rem; font-size: 0.92em; }
"""

FOOTER = """
<div style="width: 100%; font: 7.5pt system-ui, sans-serif; color: #66665f; padding: 0 16mm;
            display: flex; justify-content: space-between; gap: 2rem;">
  <span>{titre}</span>
  <span>Page <span class="pageNumber"></span> / <span class="totalPages"></span></span>
</div>
"""


def titre(source: str) -> str:
    """The document's first heading."""
    match = re.search(r"^# (.+)$", source, flags=re.MULTILINE)
    return match.group(1).strip() if match else "SyRH"


def to_html(path: Path) -> str:
    # The file nests its sub-bullets by two spaces, as GitHub reads them; Python-Markdown
    # wants four.
    source = re.sub(r"^  ( *)- ", r"    \1\1- ", path.read_text(), flags=re.MULTILINE)
    body = markdown.markdown(
        source, extensions=["tables", "sane_lists", "fenced_code"], output_format="html"
    )
    # Task-list checkboxes, which Python-Markdown leaves as text.
    body = re.sub(
        r"<li>(\s*<p>)?\[( |x|X)\]\s*",
        lambda m: f'<li>{m.group(1) or ""}<span class="case{" cochee" if m.group(2) != " " else ""}"'
        ' aria-hidden="true"></span>',
        body,
    )
    # Lists holding questions get the question layout.
    body = re.sub(r'<ul>(\s*<li>(?:\s*<p>)?<span class="case)', r'<ul class="questions">\1', body)
    # Links to other Markdown files mean nothing on paper: keep their text.
    body = re.sub(r'<a href="[^"]*\.md[^"]*">(.*?)</a>', r"\1", body)
    # Requirement IDs (CAR-10, SOC-M-05) stay on one line.
    body = re.sub(r"<td>([A-Z]{2,3}(?:-M)?-\d{2})</td>", r'<td class="id">\1</td>', body)
    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>{html.escape(titre(path.read_text()))}</title>
<style>{font_faces()}{STYLE}</style>
</head>
<body>
{body}
</body>
</html>
"""


def main(names: list[str]) -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page()
        for name in names or DOCUMENTS:
            source = DOCS / Path(name).name
            target = source.with_suffix(".pdf")
            page.set_content(to_html(source), wait_until="load")
            page.evaluate("document.fonts.ready")
            page.pdf(
                path=str(target),
                format="A4",
                print_background=True,
                prefer_css_page_size=True,
                display_header_footer=True,
                header_template="<span></span>",
                footer_template=FOOTER.replace("{titre}", html.escape(titre(source.read_text()))),
                outline=True,
                tagged=True,
            )
            print(f"wrote {target.relative_to(DOCS.parent)} ({target.stat().st_size / 1e3:.0f} kB)")
        browser.close()


if __name__ == "__main__":
    main(sys.argv[1:])
