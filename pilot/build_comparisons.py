"""Build offline, bidirectional comparisons for the pilot's source fixtures."""

import argparse
from base64 import b64encode
import html
import json
from pathlib import Path
from xml.dom import Node
from xml.sax.saxutils import escape

from adapters import CVR, ODAR, VALITOOL, XML, XVRL, kosit, source_tree, valitool, verapdf
from binding import from_xml, parse_xml, to_json
from comparison_links import correspondences
from comparison_notes import notes_for, odar_notes, section_notes
from layered import layered
from mustang import mustang
from purchase_order import FIXTURE as ORDER_FIXTURE, RULE_DESCRIPTION, purchase_order_report
from report_version import PROFILE_VERSION, read_report
from shared_schematron import encode_odar, kosit_report

PILOT = Path(__file__).resolve().parent


def brand_image(name):
    data = (PILOT.parent / "assets" / name).read_bytes()
    return "data:image/png;base64," + b64encode(data).decode("ascii")


LOGO_URI = brand_image("odar-logo.png")
WORDMARK_URI = brand_image("odar-wordmark.png")
NAMESPACES = {XVRL: "xvrl", ODAR: "odar", CVR: "cvr", VALITOOL: "v", XML: "xml"}
PRODUCERS = {
    "valitool": ("valitool report", {
        "valitool-report": "Hybrid PDF and XML",
        "valitool-sbdh": "SBDH transport envelope",
        "valitool-override": "Explicit profile override",
        "valitool-incomplete": "Incomplete PDF object locations",
    }),
    "kosit": ("KoSIT CVR", {"kosit-completed": "Completed run", "kosit-cancelled": "Cancelled run",
                            "kosit-partial-cvr": "Rule failure and skipped ruleset"}),
    "phive": ("phive", {"phive-xsd": "Failed XSD check"}),
    "phorm": ("phorm", {"phorm-envelope": "SBDH envelope mismatch",
                       "phorm-interrupted": "Interrupted validation"}),
    "mustang": ("Mustang", {"mustang-hybrid": "Hybrid with conflicting status",
                           "mustang-xml": "Standalone XML",
                           "mustang-unavailable-payload": "Missing embedded XML"}),
    "verapdf": ("veraPDF", {"verapdf-archival": "Archival PDF/A-1b"}),
}


def display_name(name):
    if not name.startswith("{"):
        return name
    namespace, local = name[1:].split("}", 1)
    prefix = NAMESPACES.get(namespace)
    return f"{prefix}:{local}" if prefix else name


ATTRIBUTE_ESCAPES = {'"': "&quot;", "\t": "&#9;", "\n": "&#10;", "\r": "&#13;"}
TEXT_NODES = {Node.TEXT_NODE, Node.CDATA_SECTION_NODE}


def flatten(report, wire_xml):
    rows = []
    indexes = {}
    lines = []

    def render(element, dom, parent, depth, path):
        index = len(rows)
        indexes[element] = index
        rows.append({
            "parent": parent, "path": path, "name": display_name(element.tag), "links": [],
        })
        attributes = "".join(f' {attr.name}="{escape(attr.value, ATTRIBUTE_ESCAPES)}"'
                             for attr in dom.attributes.values())
        start = f"<{dom.tagName}{attributes}"
        end = f"</{dom.tagName}>"

        def line(value, level=depth):
            lines.append({"entry": index, "depth": level, "xml": value})

        if not dom.childNodes:
            line(start + "/>")
            return
        if all(child.nodeType in TEXT_NODES for child in dom.childNodes):
            text = "".join(child.data for child in dom.childNodes)
            line(start + ">" + escape(text, {"\r": "&#13;"}) + end)
            return

        line(start + ">")
        occurrences = {}
        children = iter(element)
        for node in dom.childNodes:
            if node.nodeType == Node.ELEMENT_NODE:
                child = next(children)
                name = display_name(child.tag)
                occurrences[name] = occurrences.get(name, 0) + 1
                render(child, node, index, depth + 1, f"{path}/{name}[{occurrences[name]}]")
            elif node.nodeType in TEXT_NODES:
                if node.data.strip():
                    line(escape(node.data.strip()), depth + 1)
            else:
                line(node.toxml(), depth + 1)
        line(end)

    render(report, parse_xml(wire_xml).documentElement, None, 0, "/" + display_name(report.tag))
    return rows, indexes, lines


FIELD_ATTRIBUTES = {
    "fileName": ("xvrl:document", "href"),
    "systemID": ("xvrl:document", "href"),
    "errorCode": ("xvrl:detection", "code"),
    "errorID": ("xvrl:detection", "code"),
    "errorType": ("xvrl:detection", "severity"),
    "errorLevel": ("xvrl:detection", "severity"),
    "lineNumber": ("xvrl:location", "line"),
    "columnNumber": ("xvrl:location", "column"),
    "path": ("odar:objectLocation", "path"),
}


def fixture_data(producer, stem, title):
    fixtures = PILOT / "fixtures"
    if stem == "kosit-partial-cvr":
        fixtures /= "shared-schematron"
    native = (fixtures / f"{stem}.xml").read_bytes()
    if stem == "kosit-partial-cvr":
        document = (fixtures / "odar-buyer-reference.xml").read_bytes()
        profile = encode_odar(kosit_report(native, document))
    elif producer in {"phive", "phorm"}:
        profile = layered(native, producer)
    else:
        profile = {"valitool": valitool, "kosit": kosit, "mustang": mustang,
                   "verapdf": verapdf}[producer](native)
    original = source_tree(native)
    odar = read_report(profile)
    left, left_ids, left_xml = flatten(original, native)
    right, right_ids, right_xml = flatten(odar, profile)
    right[right_ids[odar]]["notes"] = ["ODAR"]
    root_digest = odar.find(f"{{{XVRL}}}digest")
    if root_digest is not None:
        right[right_ids[root_digest]]["notes"] = ["XVRL"]
    annotations = section_notes(producer, original)
    for source, concepts in annotations.items():
        left[left_ids[source]]["notes"] = concepts
    for source, targets in correspondences(producer, original, odar).items():
        left_id = left_ids[source]
        for target in sorted(targets, key=right_ids.__getitem__):
            right_id = right_ids[target]
            left[left_id]["links"].append(right_id)
            right[right_id]["links"].append(left_id)
            target_name, attr = FIELD_ATTRIBUTES.get(
                display_name(source.tag).rsplit(":", 1)[-1], (None, None),
            )
            if display_name(target.tag) == target_name and attr in target.attrib:
                left[left_id].setdefault("targetAttributes", {})[right_id] = attr
                right[right_id].setdefault("attributeSources", {}).setdefault(attr, []).append(left_id)
            if source in annotations:
                concepts = right[right_id].setdefault("notes", [])
                concepts.extend(key for key in annotations[source] if key not in concepts)
    return {"title": title, "stem": stem, "source": left, "odar": right,
            "sourceLines": left_xml, "odarLines": right_xml,
            "mappingNotes": {**notes_for(producer), **odar_notes()},
            "sourceXml": native.decode("utf-8-sig"), "odarXml": profile.decode("utf-8")}


def navigation(current):
    links = ['<a href="index.html">All validators</a>']
    for key, (label, _) in PRODUCERS.items():
        active = ' aria-current="page"' if current == key else ""
        links.append(f'<a href="{key}.html"{active}>{html.escape(label)}</a>')
    return '<nav aria-label="Validators">' + "".join(links) + "</nav>"


def site_header(root, section):
    destinations = (
        ("overview", "Overview", "index.html"),
        ("comparisons", "Comparisons", "comparisons/index.html"),
        ("model", "Data model", "comparisons/model.html"),
        ("mappings", "Mappings", "comparisons/mappings.html"),
        ("api", "API", "comparisons/batch-openapi.html"),
    )
    links = []
    for key, label, path in destinations:
        current = ' aria-current="page"' if key == section else ""
        links.append(f'<a href="{root}{path}"{current}>{label}</a>')
    return (
        '<a class="skip-link" href="#main-content">Skip to content</a>'
        f'<header class="site-header"><div><a class="site-name" href="{root}index.html">'
        f'<img src="{LOGO_URI}" width="55" height="55" alt="">'
        f'<img src="{WORDMARK_URI}" width="128" height="32" alt="ODAR"></a>'
        f'<nav aria-label="Main navigation">{"".join(links)}</nav></div></header>'
    )


def page(title, css, body, *, site_root="../", section="comparisons"):
    pilot_link = ""
    if site_root is not None:
        body = site_header(site_root, section) + f'<div id="main-content" tabindex="-1">{body}</div>'
        pilot_link = f"""<a href="{site_root}comparisons/index.html">ODAR pilot</a>
<a href="{site_root}comparisons/model.html">Profile {PROFILE_VERSION}</a>
<a href="{site_root}legal.html#imprint">Imprint (Impressum)</a>
<a href="{site_root}legal.html#privacy">Privacy</a>
<span id="site-revision" hidden>Build <code></code></span>"""
    revision_script = """
<script>
(() => {
  const revision = document.querySelector('meta[name="odar-source-revision"]')?.content;
  const label = document.getElementById("site-revision");
  if (revision && /^[0-9a-f]{40}$/.test(revision)) {
    label.querySelector("code").textContent = revision.slice(0, 12);
    label.title = revision;
    label.hidden = false;
  }
})();
</script>""" if pilot_link else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} · ODAR</title>
<link rel="icon" type="image/png" href="{LOGO_URI}">
<style>{css}</style>
</head>
<body>{body}
<footer class="site-footer" aria-label="Project information">
{pilot_link}
<span>Copyright © 2026 valitool GmbH</span>
<a href="https://github.com/valitoolorg/ODAR/blob/main/LICENSE" rel="license">Apache License 2.0</a>
<a href="https://github.com/valitoolorg/ODAR/blob/main/NOTICE">Notices</a>
<a href="https://github.com/valitoolorg/ODAR">ODAR on GitHub</a>
</footer>{revision_script}
</body>
</html>
"""


def purchase_order_page(source, css, script):
    order = source_tree(source)
    wire = purchase_order_report(source)
    report = read_report(wire)
    left, left_ids, left_xml = flatten(order, source)
    right, right_ids, right_xml = flatten(report, wire)
    document = report.find(f"{{{XVRL}}}metadata/{{{XVRL}}}document")
    finding, = report.findall(f"{{{XVRL}}}detection")
    location = finding.find(f"{{{XVRL}}}location")
    message = finding.find(f"{{{XVRL}}}message")
    xpath = location.attrib["xpath"]
    line_path, _, _ = xpath.rpartition("/")
    line = order.find("." + line_path.removeprefix("/Order"))
    amount = order.find("." + xpath.removeprefix("/Order"))
    mapping_notes = {
        "Document": {
            "title": "Evaluated order", "native": "/Order",
            "odar": "xvrl:metadata/xvrl:document/@href", "modelIds": ["BT-ODAR-10"],
            "remark": "The document locator identifies the input. A line without a reported finding maps at document scope.",
        },
        "Finding": {
            "title": "Line amount check", "native": xpath,
            "odar": "xvrl:detection/xvrl:location/@xpath", "modelIds": ["BT-ODAR-195"],
            "remark": RULE_DESCRIPTION,
        },
    }
    for original, target, note, attribute in (
        (order, report, "Document", None),
        (order, document, "Document", "href"),
        (line, finding, "Finding", "code"),
        (amount, location, "Finding", "xpath"),
        (amount, message, "Finding", None),
    ):
        left_index, right_index = left_ids[original], right_ids[target]
        left[left_index]["links"].append(right_index)
        right[right_index]["links"].append(left_index)
        left[left_index]["notes"] = right[right_index]["notes"] = [note]
        if attribute:
            left[left_index].setdefault("targetAttributes", {})[right_index] = attribute
            right[right_index]["attributeSources"] = {attribute: [left_index]}

    label = "Line amount check"
    case = {
        "title": label, "stem": "purchase-order", "source": left, "odar": right,
        "sourceLines": left_xml, "odarLines": right_xml, "mappingNotes": mapping_notes,
        "sourceXml": source.decode("utf-8"), "odarXml": wire.decode("utf-8"),
    }
    intro = (
        f"{RULE_DESCRIPTION} Select an XML entry on either side to follow its mapping. "
        "The report has a finding for the second line."
    )
    extra = ('<details class="site-intro"><summary>ODAR JSON</summary><pre><code>'
             + html.escape(to_json(from_xml(wire))) + '</code></pre></details>')
    return comparison_page({"Purchase order": [case]}, "XML purchase order", css, script,
                           source_label="Original order XML", intro=intro, extra=extra)


def comparison_page(groups, title, css, script, producer=None, *, source_label="Original report",
                    intro="Choose an XML element to highlight its counterpart and read the mapping notes.", extra=""):
    cases = []
    options = []
    for label, group in groups.items():
        if producer is None:
            options.append(f'<optgroup label="{html.escape(label)}">')
        for case in group:
            options.append(f'<option value="{len(cases)}">{html.escape(case["title"])}</option>')
            cases.append(case)
        if producer is None:
            options.append("</optgroup>")
    data = json.dumps(cases, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    body = f"""
<main>
{navigation(producer) if producer else ""}
<header class="intro">
<div><h1>{html.escape(title)}</h1>
<p>{html.escape(intro)}</p></div>
<label for="case">Pilot case <select id="case">{"".join(options)}</select></label>
</header>
<div class="inspection">
<div id="selection" class="selection" role="status" aria-live="polite">Select a field or section.</div>
<section id="mapping-notes" class="mapping-notes" aria-labelledby="mapping-notes-title" hidden>
<h2 id="mapping-notes-title">Mapping notes</h2>
<div id="mapping-note-items" class="mapping-note-items"></div>
</section>
<div id="matches" class="matches"></div>
</div>
<div class="panes">
<section class="pane" aria-labelledby="source-title">
<header><h2 id="source-title">{html.escape(source_label)}</h2><button type="button" data-download="source">Save XML</button></header>
<div id="source" class="tree" aria-label="{html.escape(source_label)} entries"></div>
</section>
<section class="pane" aria-labelledby="odar-title">
<header><h2 id="odar-title">ODAR report <small>profile {PROFILE_VERSION}</small></h2>
<button type="button" data-download="odar">Save XML</button></header>
<div id="odar" class="tree" aria-label="ODAR report entries"></div>
</section>
</div>
{extra}
</main>
<script id="report-data" type="application/json">{data}</script>
<script>{script}</script>
"""
    return page(title, css, body)


def build(output):
    from build_model_page import build_model_page
    from build_three_way import build_three_way
    from model_catalog import check_mapping_links, read_catalog

    output.mkdir(parents=True, exist_ok=True)
    css = (PILOT / "viewer" / "compare.css").read_text(encoding="utf-8")
    syntax = (PILOT / "viewer" / "xml_syntax.js").read_text(encoding="utf-8")
    script = syntax + "\n" + (PILOT / "viewer" / "compare.js").read_text(encoding="utf-8")
    index = f"""<main class="index">
{navigation(None)}
<header class="intro"><div><h1>Explore the ODAR pilot</h1>
<p>Compare a validator's original XML report with the corresponding ODAR report.
Select either side to follow field and scope mappings.</p></div></header>
<ul class="cards">"""
    docs = PILOT.parent / "docs"
    terms = read_catalog(docs / "model.md")
    check_mapping_links(docs / "mappings", terms)
    build_model_page(output / "model.html", css, terms)
    order = (PILOT / "fixtures" / ORDER_FIXTURE).read_bytes()
    output.joinpath("purchase-order.html").write_text(
        purchase_order_page(order, css, script), encoding="utf-8", newline="\n",
    )
    build_three_way(output / "three-way.html", css, terms)
    groups = {}
    for producer, (label, fixtures) in PRODUCERS.items():
        cases = [fixture_data(producer, stem, title) for stem, title in fixtures.items()]
        groups[label] = cases
        output.joinpath(f"{producer}.html").write_text(
            comparison_page({label: cases}, f"{label} → ODAR", css, script, producer),
            encoding="utf-8", newline="\n")
        count = len(cases)
        index += (f'<li><a href="{producer}.html"><strong>{html.escape(label)}</strong>'
                  f'<span>{count} pilot {"case" if count == 1 else "cases"}</span></a></li>')
    index += ('<li><a href="purchase-order.html"><strong>XML purchase order</strong><span>Business rule result in XML and JSON</span></a></li>'
              '<li><a href="three-way.html"><strong>Two validators with ODAR in the middle</strong></a></li>'
              '<li><a href="model.html"><strong>Semantic data model</strong></a></li></ul></main>')
    output.joinpath("index.html").write_text(page("Report comparisons", css, index),
                                            encoding="utf-8", newline="\n")
    output.joinpath("odar-comparisons.html").write_text(
        comparison_page(groups, "ODAR report comparisons", css, script), encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output
    build(output)
    print(f"Wrote the overview, {len(PRODUCERS)} comparison pages, and standalone viewer to {output.resolve()}")


if __name__ == "__main__":
    main()
