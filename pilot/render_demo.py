"""Build and check the shared renderer comparison from two real reports."""

from hashlib import sha256
from html import escape
from xml.etree import ElementTree as ET

from adapters import valitool
from binding import from_xml, to_xml
from build_comparisons import PILOT, page
from mustang import mustang
from location_coverage import CASE as LOCATION_CASE
from render_matrix import render_matrix
from render_report import NS, finding_row, render_report
from rule_catalog import BUYER_REFERENCE
from report_contract import check_element_names


def example_reports():
    fixtures = PILOT / "fixtures" / "shared-schematron"
    document = (fixtures / "odar-buyer-reference.xml").read_bytes()
    valitool_xml = valitool((fixtures / "valitool-native.xml").read_bytes())
    mustang_xml = mustang((fixtures / "mustang-native.xml").read_bytes())
    left, right = (ET.fromstring(report) for report in (valitool_xml, mustang_xml))
    for root in (left, right):
        check_element_names(root)
    if any(root.find("x:metadata/x:document", NS).get("href") != "odar-buyer-reference.xml"
           for root in (left, right)):
        raise ValueError("The captures report different filenames")
    hashes = left.findall("x:metadata/x:supplemental/o:artifactHash", NS)
    if len(hashes) != 1 or hashes[0].text != sha256(document).hexdigest():
        raise ValueError("The valitool renderer proof represents different input bytes")
    left_row, right_row = (
        finding_row(root.find(f".//x:detection[@code='{BUYER_REFERENCE}']", NS)) for root in (left, right)
    )
    if left_row != right_row:
        raise ValueError("The two shared findings did not produce identical HTML")
    if any(render_report(to_xml(from_xml(report))) != render_report(report)
           for report in (valitool_xml, mustang_xml)):
        raise ValueError("Rendered content changed across ODAR bindings")
    return valitool_xml, mustang_xml


def build_render_demo(output, css):
    reports = example_reports()
    contents = "".join(render_report(report) for report in reports)
    body = (
        '<main><nav><a href="../index.html">ODAR</a><a href="index.html">XML comparisons</a></nav>'
        '<header class="intro"><div><h1>Same invoice, same finding</h1>'
        '<p>Two validators checked the same synthetic XRechnung invoice. Compare the buyer reference '
        'finding (BR-DE-15) in both reports.</p></div></header>'
        f'<section aria-label="{escape("Validation reports")}" class="report-columns">{contents}</section>'
        '<section><h2>Shared rules across all applicable validators</h2>'
        '<p>Compare rule summaries first, then expand the PDF object locations where supplied.</p>'
        f'{render_matrix(PILOT / "fixtures" / "shared-schematron")}</section>'
        '<section><h2>Incomplete PDF object locations</h2>'
        '<p>valitool 3.26.10 checked a synthetic PDF with 120 unembedded font instances. '
        'The report supplies 100 object paths for the selected rule.</p>'
        f'{render_report(valitool((PILOT / "fixtures" / f"{LOCATION_CASE}.xml").read_bytes()))}'
        '</section></main>'
    )
    output.write_text(page("Shared report renderer", css, body), encoding="utf-8", newline="\n")
