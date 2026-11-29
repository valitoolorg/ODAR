"""Render the repository mappings with local links to the served semantic model."""

from pathlib import PurePosixPath
import posixpath
import re
from urllib.parse import urlsplit

from build_comparisons import PILOT, PRODUCERS, page


def build_mapping_pages(output, css, markdown):
    directory = PILOT.parent / "docs" / "mappings"
    routes = {"README.md": "mappings.html", "features.md": "mapping-features.html"}
    routes.update({f"{producer}.md": f"mapping-{producer}.html" for producer in PRODUCERS})
    link_targets = {**routes, "../model.md": "model.html", "../../pilot/shared-schematron.md": "return-export.html"}
    nav = (
        '<nav aria-label="Mapping navigation">'
        '<a href="mapping-features.html">Feature matrix</a><a href="mappings.html">All mappings</a><a href="model.html">Semantic data model</a>'
        '<a href="three-way.html">Three-way comparison</a></nav>'
    )
    for filename, route in routes.items():
        source = (directory / filename).read_text(encoding="utf-8")
        tokens = markdown.parse(source)
        title = tokens[1].content
        for index, token in enumerate(tokens):
            if token.type == "heading_open":
                text = tokens[index + 1].content.lower()
                token.attrSet("id", re.sub(r"[^a-z0-9]+", "-", text).strip("-"))
            for child in token.children or ():
                if child.type != "link_open":
                    continue
                href = urlsplit(child.attrGet("href"))
                if href.scheme or href.netloc or not href.path:
                    continue
                if (href.path, href.fragment) == ("../../pilot/shared-schematron.md", "reverse-projection-to-kosit-cvr"):
                    child.attrSet("href", "reverse-export.html")
                elif href.path in link_targets:
                    fragment = "#" + href.fragment if href.fragment else ""
                    child.attrSet("href", link_targets[href.path] + fragment)
                else:
                    repo_path = PurePosixPath(posixpath.normpath(f"docs/mappings/{href.path}"))
                    if repo_path.parts[0] == ".." or not (PILOT.parent / repo_path).is_file():
                        raise ValueError(f"Missing mapping link target in {filename}: {href.path}")
                    fragment = "#" + href.fragment if href.fragment else ""
                    child.attrSet("href", "https://github.com/valitoolorg/ODAR/blob/main/"
                                  + repo_path.as_posix() + fragment)
        rendered = markdown.renderer.render(tokens, markdown.options, {})
        body = f'<main>{nav}<article class="site-intro mapping-document">{rendered}</article></main>'
        (output / route).write_text(page(title, css, body, section="mappings"), encoding="utf-8", newline="\n")
