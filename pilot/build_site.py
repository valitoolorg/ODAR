"""Build the same static ODAR site for private and public Git Pages."""

import argparse
from pathlib import Path
import re
import subprocess

from markdown_it import MarkdownIt

from build_comparisons import PILOT, build, page
from build_intake_page import build_intake_page
from build_kosit_projection_page import build_kosit_projection_page
from build_mapping_pages import build_mapping_pages
from build_projection_page import build_projection_page
from build_roundtrip_review import build_roundtrip_review
from openapi_ui import render_openapi
from render_demo import build_render_demo


def site_markdown():
    markdown = MarkdownIt("commonmark", {"html": False}).enable("table")
    markdown.renderer.rules.update({
        "table_open": lambda *_: '<div class="table-scroll" role="region" aria-label="Table" tabindex="0"><table>',
        "table_close": lambda *_: '</table></div>',
    })
    return markdown


def add_source_revision(output):
    source = PILOT.parent
    # The private Pages publisher stamps archives after building them.
    if not (source / ".git").exists():
        return
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=source, capture_output=True, text=True, check=True,
    )
    revision = result.stdout.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Expected a full Git commit ID")
    marker = f'<meta name="odar-source-revision" content="{revision}">\n</head>'
    pages = [*sorted(output.glob("*.html")), *sorted((output / "comparisons").glob("*.html"))]
    for path in pages:
        content = path.read_text(encoding="utf-8")
        path.write_text(content.replace("</head>", marker, 1), encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--gitea-introduction", action="store_true", help=argparse.SUPPRESS)
    output = parser.parse_args().output
    comparisons = output / "comparisons"
    build(comparisons)
    viewer = PILOT / "viewer"
    css = (viewer / "compare.css").read_text(encoding="utf-8")
    markdown = site_markdown()
    build_mapping_pages(comparisons, css, markdown)
    build_render_demo(comparisons / "shared-renderer.html", css)
    build_projection_page(comparisons / "return-export.html", css)
    build_kosit_projection_page(comparisons / "reverse-export.html", css)
    build_roundtrip_review(comparisons / "roundtrip-review.html", css)
    build_intake_page(comparisons / "batch-intake.html", css)
    (comparisons / "batch-openapi.html").write_text(render_openapi(), encoding="utf-8", newline="\n")
    reader = (PILOT.parent / "docs" / "xvrl-reader.md").read_text(encoding="utf-8")
    (comparisons / "xvrl-reader.html").write_text(
        page("Independent XVRL reader", css, f'<main class="index"><article class="site-intro">{markdown.render(reader)}</article></main>'),
        encoding="utf-8", newline="\n",
    )

    source = (PILOT.parent / "docs" / "introduction.md").read_text(encoding="utf-8")
    overview, marker, _ = source.partition("\n<!-- pages-intro-end -->")
    heading, _, content = overview.partition("\n")
    if not marker or not heading.startswith("# "):
        raise ValueError("Expected a heading and Pages introduction end marker")
    intro = (viewer / "introduction.html").read_text(encoding="utf-8")
    intro = intro.replace("<!-- introduction details -->", markdown.render(content))
    (output / "index.html").write_text(
        page("Open Document Assessment Report", css, intro, site_root="", section="overview"),
        encoding="utf-8", newline="\n",
    )
    site_information = (viewer / "site-information.html").read_text(encoding="utf-8")
    (output / "legal.html").write_text(
        page("Site information", css, site_information, site_root="", section=""),
        encoding="utf-8", newline="\n",
    )
    add_source_revision(output)
    print(f"Wrote the ODAR Pages site to {output.resolve()}")


if __name__ == "__main__":
    main()
