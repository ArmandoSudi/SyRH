"""Build the PDFs of the user manuals and of the training plan, docs/manuels/*.pdf.

One manual per profile, in French, to print or to send (roadmap 9.7). Same style as the other
documents of the ARPTC (build_pdf.py), with the screenshots of docs/screenshots. Needs Google
Chrome. From the repository root:

    uv run --no-project --with markdown --with playwright --with pillow python docs/build_manuels.py

builds them all; pass file names to build only those, e.g. `... 4-social.md`.
"""

import html
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_pdf import DOCS, FOOTER, titre, to_html  # noqa: E402 -- beside this file
from images import webp  # noqa: E402 -- beside this file

MANUELS = DOCS / "manuels"

STYLE = """
h1::before { display: none; }
figure { margin: 0.7rem 0; break-inside: avoid; }
figure img {
  display: block; max-width: 100%; max-height: 78mm; border: 1px solid #e3e3dc;
  border-radius: 0.4rem;
}
figcaption { color: #66665f; font-size: 8.5pt; margin-top: 0.25rem; }
blockquote {
  margin: 0.7rem 0; padding: 0.45rem 0.8rem; background: #f4fbdc; border-left: 3px solid #c8f04e;
  break-inside: avoid;
}
pre {
  background: #f4f4f0; padding: 0.5rem 0.7rem; border-radius: 0.4rem; font-size: 8.5pt;
  break-inside: avoid;
}
table { break-inside: avoid; }
h2.feuille { break-before: page; }
pre code { background: none; padding: 0; }
td:empty { height: 1.9rem; }
"""


def figure(match: re.Match) -> str:
    """An image paragraph becomes a figure, its picture inline."""
    legende, source = match.group(1), match.group(2)
    return (
        f'<figure><img src="{webp((MANUELS / source).resolve())}" alt="{legende}">'
        f"<figcaption>{legende}</figcaption></figure>"
    )


def page_html(source: Path) -> str:
    texte = to_html(source)
    texte = re.sub(r'<p><img alt="([^"]*)" src="([^"]+)"\s*/?></p>', figure, texte)
    # The sheets to fill in start on their own page.
    texte = re.sub(r"<h2>(\d+\. La f(?:euille|iche) )", r'<h2 class="feuille">\1', texte)
    return texte.replace("</style>", f"{STYLE}</style>", 1)


def main(names: list[str]) -> None:
    sources = [MANUELS / Path(n).name for n in names] or sorted(MANUELS.glob("*.md"))
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page()
        for source in sources:
            cible = source.with_suffix(".pdf")
            page.set_content(page_html(source), wait_until="load")
            page.evaluate("document.fonts.ready")
            page.pdf(
                path=str(cible),
                format="A4",
                print_background=True,
                prefer_css_page_size=True,
                display_header_footer=True,
                header_template="<span></span>",
                footer_template=FOOTER.replace("{titre}", html.escape(titre(source.read_text()))),
                outline=True,
                tagged=True,
            )
            print(f"wrote {cible.relative_to(DOCS.parent)} ({cible.stat().st_size / 1e3:.0f} kB)")
        browser.close()


if __name__ == "__main__":
    main(sys.argv[1:])
