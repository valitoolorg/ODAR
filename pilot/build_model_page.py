"""Render the anchored catalogue for the static comparisons."""

from html import escape

from build_comparisons import PILOT, page
from model_catalog import MODEL_LINK


def build_model_page(output, css, terms):
    headers = ("ID", "Level", "Cardinality", "Business term", "Description", "Usage note",
               "Semantic data type", "XML binding")
    header = "".join(f"<th scope=\"col\">{value}</th>" for value in headers)
    rows = []
    by_anchor = {term.anchor: term for term in terms.values()}
    ordered = list(terms.values())
    for index, term in enumerate(ordered):
        references = [by_anchor[anchor] for _, anchor in MODEL_LINK.findall(term.usage)]
        group = term.identifier.startswith("BG-ODAR-")
        if group and not references and (index + 1 == len(ordered) or ordered[index + 1].level <= term.level):
            raise ValueError(f"Group {term.identifier} needs catalogue entries or reused definitions")
        usage = MODEL_LINK.sub(lambda match: f'<a href="#{match[2]}">{match[1]}</a>', escape(term.usage))
        values = (str(term.level), term.cardinality, term.name, term.description)
        cells = "".join(f"<td>{escape(value)}</td>" for value in values)
        binding = ", ".join(f"<code>{escape(value)}</code>" for value in term.bindings)
        group_class = ' class="business-group"' if group else ""
        toggle = '<button class="group-toggle" type="button" hidden></button>' if group else ""
        rows.append(f'<tr id="{term.anchor}" data-level="{term.level}"{group_class}>'
                    f'<th scope="row">{toggle}<a href="#{term.anchor}">{term.identifier}</a></th>'
                    f'{cells}<td>{usage}</td><td>{escape(term.datatype)}</td><td>{binding}</td></tr>')
        if group:
            for reference in references:
                rows.append(f'<tr data-level="{term.level + 1}" class="model-reference">'
                            f'<th scope="row"><a href="#{reference.anchor}">{reference.identifier}</a></th>'
                            f'<td>{term.level + 1}</td><td colspan="6">Reuses {escape(reference.name)}</td></tr>')
    style = """
.model-catalogue { overflow-x: auto; }
.model-catalogue th { text-align: left; }
.model-controls { margin: .8rem 0; }
.model-controls button { margin-inline-end: .45rem; }
.model-catalogue .group-toggle { margin-inline-end: .35rem; }
.model-catalogue tbody th { white-space: nowrap; }
.model-catalogue tr[hidden] { display: none; }
.model-catalogue .model-reference th { padding-inline-start: 1.5em; }
.model-catalogue .business-group > * {
  background: var(--accent-soft);
  border-top: 2px solid var(--accent);
}
.model-catalogue .business-group th,
.model-catalogue .business-group td:nth-child(4) { font-weight: 700; }
.model-catalogue tr:target > * { background: var(--match); }
.model-catalogue td { min-width: 5em; }
.model-catalogue td:nth-child(n+4) { min-width: 9em; }
"""
    script = (PILOT / "viewer" / "model.js").read_text(encoding="utf-8")
    body = (
        '<main><nav aria-label="Related pages"><a href="index.html">All comparisons</a>'
        '<a href="three-way.html">Three-way comparison</a></nav><article class="site-intro">'
        '<h1>ODAR semantic data model</h1>'
        '<p>Business groups (BG-ODAR) and terms (BT-ODAR) from the semantic catalogue. Cardinality applies '
        'within the enclosing group. An upper bound of n means no fixed limit.</p>'
        '<div class="model-controls" hidden><button type="button" data-expand>Expand all</button>'
        '<button type="button" data-collapse>Collapse groups</button></div>'
        '<div id="semantic-property-catalogue" class="model-catalogue" tabindex="0" role="region" '
        'aria-label="Semantic property catalogue">'
        f'<table><thead><tr>{header}</tr></thead><tbody>{"".join(rows)}</tbody></table></div></article></main>'
        f'<script>{script}</script>'
    )
    output.write_text(page("ODAR semantic data model", css + style, body, section="model"), encoding="utf-8", newline="\n")
