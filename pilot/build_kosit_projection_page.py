"""Render the scoped valitool to KoSIT CVR projection and its differences."""

from html import escape
import json

from adapters import kosit, valitool
from binding import from_xml, to_json, to_xml
from build_comparisons import PILOT, page
from build_projection_page import discrepancy_table
from kosit_projection import project_kosit
from kosit_roundtrip import project_valitool_from_cvr
from model_catalog import read_catalog
from report_version import read_report
from shared_schematron import NS, decode_kosit_projection, project_valitool, valitool_report


def roundtrip(source):
    return to_xml(json.loads(to_json(from_xml(source))))


def build_kosit_projection_page(output, css):
    docs = PILOT.parent / "docs"
    fixtures = PILOT / "fixtures" / "shared-schematron"
    document = (fixtures / "odar-buyer-reference.xml").read_bytes()
    incoming = roundtrip(valitool((fixtures / "valitool-native.xml").read_bytes()))
    target, notices = project_kosit(incoming, document, allow_scoped_decision=True)
    terms = read_catalog(docs / "model.md")
    reimported_wire = roundtrip(kosit(target))
    scoped = decode_kosit_projection(reimported_wire)
    blocked, gaps = project_valitool(scoped)
    if blocked is not None or not gaps:
        raise ValueError("Expected the context-free round trip to stop at the final export")
    context = json.loads((fixtures / "target-context.json").read_bytes())
    control, issues = project_valitool(scoped, context)
    if control is None or issues or valitool_report(control) != scoped:
        raise ValueError("Expected an explicit-context control to preserve the scoped rule")
    extended_cvr, _ = project_kosit(incoming, document, allow_scoped_decision=True, carry_return_evidence=True)
    extended_wire = roundtrip(kosit(extended_cvr))
    returned, remaining = project_valitool_from_cvr(extended_wire)
    if returned is None or remaining or valitool_report(returned) != decode_kosit_projection(extended_wire):
        raise ValueError("The extended CVR should enable the return export without external context")
    reimported = read_report(reimported_wire)
    stage = next(report for report in reimported.findall("x:report", NS)
                 if report.find("x:metadata/x:creator", NS).get("name") == "apply-rules")
    findings = []
    for finding in stage.findall("x:detection", NS):
        location = finding.find("x:context/x:location", NS)
        path = location.get("xpath", "") if location is not None else "Unspecified in the source"
        message = finding.findtext("x:message", namespaces=NS)
        findings.append(
            f'<tr><td><code>{escape(finding.attrib["code"])}</code></td>'
            f'<td>{escape(finding.attrib["severity"])}</td><td>{escape(path)}</td>'
            f'<td>{escape(message)}</td></tr>'
        )
    rows = []
    for notice in notices:
        links = ", ".join(
            f'<a href="model.html#{terms[identifier].anchor}">{identifier}</a>'
            for identifier in notice["modelIds"]
        )
        rows.append(
            f'<tr><td>{escape(notice["kind"])}</td><td>{escape(notice["subject"])}</td>'
            f'<td>{escape(notice["text"])}</td><td>{links}</td></tr>'
        )

    body = (
        '<main><nav aria-label="Related pages"><a href="return-export.html">Export to valitool report</a>'
        '<a href="model.html">Semantic data model</a></nav><article class="site-intro">'
        '<h1>valitool report → ODAR → KoSIT CVR</h1>'
        '<p>The pilot converts the report on the same synthetic XRechnung invoice. '
        'It projects two selected findings. valitool remains the source validator. '
        'The CVR identifies this as a projection and records the source timestamp.</p>'
        '<h2>Retained after reimport</h2><p>The round trip preserves the document name and SHA-256 fingerprint, '
        'validator identity, source timestamp, mapped Schematron ruleset and phase, and the findings below. '
        'The stage digest retains the failure.</p>'
        '<div class="projection-scroll" role="region" tabindex="0" aria-label="Retained findings">'
        '<table id="reverse-retained"><thead><tr><th scope="col">Rule</th><th scope="col">Severity</th>'
        '<th scope="col">Location</th><th scope="col">Original message</th></tr></thead>'
        f'<tbody>{"".join(findings)}</tbody></table></div>'
        '<h2>Differences and target policy</h2><p>The export requires an explicit policy for the limited '
        'target scope. It records <code>INCONCLUSIVE</code> and <code>EVALUATE_FURTHER</code>.</p>'
        '<div class="projection-scroll" role="region" tabindex="0" aria-label="Projection differences">'
        '<table id="reverse-discrepancies"><thead><tr><th scope="col">Kind</th><th scope="col">Subject</th>'
        '<th scope="col">Difference</th><th scope="col">ODAR model</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
        f'<details><summary>Projected CVR XML</summary><pre><code>{escape(target.decode("utf-8"))}'
        '</code></pre></details>'
        '<section id="full-roundtrip"><h2>Full round trip back to a valitool report</h2>'
        '<p>The final exporter reads the reimported ODAR report alone. It can identify the document, '
        'the shared BR-DE-15 result, and its original source evidence. The target requires additional values, '
        'so this attempt produces no valitool XML.</p>'
        f'<h3>{len(gaps)} missing required target values</h3>{discrepancy_table(gaps, terms)}'
        '<h3>Control with explicit target context</h3>'
        '<p>With supplied target values the export returns BR-DE-15, its message, /Invoice and the SHA-256. '
        'The current valitool exporter covers one rule. The second '
        '<a href="model.html#bg-odar-38">finding (BG-ODAR-38)</a> and the optional '
        '<a href="model.html#bt-odar-193">line (BT-ODAR-193)</a> and '
        '<a href="model.html#bt-odar-194">column (BT-ODAR-194)</a> remain in the reimported ODAR. '
        'The explicit <a href="model.html#bt-odar-43">outcome policy (BT-ODAR-43)</a> supplies code 17. '
        'The original code 25 remains in the source report.</p>'
        '</section>'
        '<section id="cvr-return-evidence"><h2>Return export using evidence carried inside CVR</h2>'
        '<p>The CVR extension carries all 16 source values as named ODAR terms through the XML/JSON round trip. '
        'The final export uses the reimported report as its only input and produces a valitool report.</p>'
        '<p>All five original findings return in order with their source fields and additional evidence. '
        'The three outside the selected KoSIT rules travel as <a href="model.html#bg-odar-52">source findings (BG-ODAR-52)</a>. '
        'BR-DE-15 keeps its XPath, '
        '<a href="model.html#bt-odar-193">line 76 (BT-ODAR-193)</a> and '
        '<a href="model.html#bt-odar-194">column 1 (BT-ODAR-194)</a>. BR-DE-TMP-32 retains its original '
        'classification and has no <a href="model.html#bg-odar-39">source location (BG-ODAR-39)</a>.</p>'
        '<h3>Remaining differences</h3><ul id="carried-roundtrip-differences">'
        '<li>15 values return in their original fields. The '
        '<a href="model.html#bt-odar-43">outcome code (BT-ODAR-43)</a> is 17 for the scoped XML failure. '
        'The original code 25 travels in source outcome evidence with its '
        '<a href="model.html#bt-odar-44">code scheme (BT-ODAR-44)</a>.</li>'
        '<li>The CVR rules stage carries two selected rule results. The other three are '
        '<a href="model.html#bg-odar-52">source findings (BG-ODAR-52)</a>; they return to the valitool report '
        'with their <a href="model.html#bg-odar-47">related terms (BG-ODAR-47)</a> and other source evidence.</li>'
        '<li>Additional <a href="model.html#bg-odar-12">party identifiers (BG-ODAR-12)</a> and '
        '<a href="model.html#bg-odar-33">check flags (BG-ODAR-33)</a> remain in the initial ODAR report.</li></ul>'
        '<details><summary>CVR XML with in-band evidence</summary>'
        f'<pre><code>{escape(extended_cvr.decode("utf-8"))}</code></pre></details>'
        '<details><summary>valitool XML returned with no external context</summary>'
        f'<pre><code>{escape(returned.decode("utf-8"))}</code></pre></details>'
        '</section></article></main>'
    )
    style = "\n.projection-scroll, .projection-table, .site-intro pre { overflow-x: auto; }\n"
    output.write_text(page("valitool report to KoSIT CVR", css + style, body),
                      encoding="utf-8", newline="\n")
