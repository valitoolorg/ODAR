"""Build explicit semantic links for two validator formats and a shared ODAR view."""

import base64
from hashlib import sha256
import json
import re
from xml.etree import ElementTree as ET

from copy import deepcopy

from adapters import VALITOOL, qualified, report_bytes, source_tree, valitool
from layered import layered
from model_catalog import index_bindings
from render_report import NS
from build_comparisons import PILOT, flatten, page
from render_matrix import PDF_CODE, PDF_CODES, RULES, verify_matrix
from report_version import read_report

FIXTURES = PILOT / "fixtures"
SHARED = FIXTURES / "shared-schematron"
EXCERPTS = FIXTURES / "three-way"
RULE_IDS = re.compile(r"\[(BR-DE-15|BR-DE-TMP-32)\]")


def local(node):
    return node.tag.rsplit("}", 1)[-1]


def native_keys(node, rules, digest):
    tag, text = local(node), node.text or ""
    values = {local(child): child.text for child in node}
    rule = node.get("code") or values.get("errorCode") or values.get("errorID")
    if tag in {"error", "notice"} and (match := RULE_IDS.search(text)):
        rule = match[1]
    if tag == "rule":
        rule = ":".join(node.get(key, "") for key in ("specification", "clause", "testNumber"))
    if tag == "pdf" and "specification=ISO 19005-3:2012, clause=6.2.4.3, testNumber=2" in text:
        rule = PDF_CODE
    if rule in PDF_CODES.values():
        rule = PDF_CODE
    if rule in rules:
        yield f"rule:{rule}"
        if tag == "detection":
            yield f"rule-id:{rule}"
    if tag in {"errorCode", "errorID"}:
        rule_id = PDF_CODE if text in PDF_CODES.values() else text
        if rule_id in rules:
            yield f"rule-id:{rule_id}"
    if tag == "exitCode":
        yield "primary-outcome-code"
    if tag in {"path", "context", "errorFieldName"} and text.startswith("root/document["):
        yield f"path:{text}"
    if tag == "errorLocations" and node.get("failedChecks"):
        yield "locations"
        yield "failed-checks"
    if tag == "rule" and rule == PDF_CODE and node.get("failedChecks"):
        yield "failed-checks"
    if tag in {"originalFileHash", "xmlHash", "hash"} and text.strip().lower() == digest:
        yield "input-hash"
    if tag == "payloadBase64" and text:
        yield "reported-source-hash"


def odar_keys(node, rules):
    tag = local(node)
    if tag == "detection" and node.get("code") in rules:
        yield f"rule:{node.get('code')}"
        yield f"rule-id:{node.get('code')}"
    if tag == "primaryValidationOutcomeCode":
        yield "primary-outcome-code"
    if tag == "objectLocation":
        yield f"path:{node.attrib['path']}"
    if tag == "locationSet":
        yield "locations"
        if node.get("failedChecks"):
            yield "failed-checks"
    if tag == "artifactHash":
        subject = node.get("subjectRefs")
        if subject in {"input", "reported-source"}:
            yield f"{subject}-hash"


def document_locator(root, expected):
    """Identify only the source locator of the shared input document."""
    if root.tag == qualified(VALITOOL, "validationReport"):
        node, attribute = root.find(f"./{qualified(VALITOOL, 'fileName')}"), None
    elif root.tag == "validation":
        node, attribute = root, "filename"
    elif root.tag == "validationResults":
        node, attribute = root.find("validationSource/systemID"), None
    elif root.tag == "report":
        node, attribute = root.find("jobs/job/item/name"), None
    else:
        node, attribute = root.find("x:metadata/x:document", NS), "href"
    if node is None:
        return None, None
    value = node.get(attribute) if attribute else node.text
    if value != expected:
        return None, None
    return node, attribute


def pane(label, xml, tree, keys, document):
    rows, indexes, lines = flatten(tree, xml)
    document_node, document_attribute = document_locator(tree, document)
    for node, index in indexes.items():
        row = rows[index]
        row["keys"] = list(keys(node))
        if local(node) == "detection" and any(key.startswith("rule-id:") for key in row["keys"]):
            row["keyAttributes"] = {f"rule-id:{node.get('code')}": "code"}
        if local(node) == "objectLocation":
            row["keyAttributes"] = {f"path:{node.get('path')}": "path"}
        if node.get("failedChecks") is not None and "failed-checks" in row["keys"]:
            row.setdefault("keyAttributes", {})["failed-checks"] = "failedChecks"
        if node is document_node:
            row["keys"].append("document-locator")
            if document_attribute is not None:
                row.setdefault("keyAttributes", {})["document-locator"] = document_attribute
    return {"label": label, "rows": rows, "lines": lines}


def build_three_way(output, css, terms):
    bindings = index_bindings(terms)
    links = {
        "document-locator": ("xvrl:document", "xvrl:document/@href"),
        "rule": ("xvrl:detection",),
        "rule-id": ("xvrl:detection/@code",),
        "primary-outcome-code": ("odar:primaryValidationOutcomeCode",),
        "path": ("odar:objectLocation/@path",),
        "locations": ("odar:locationSet",),
        "failed-checks": ("odar:locationSet/@failedChecks",),
        "input-hash": ("odar:artifactHash", "odar:artifactHash/text()"),
        "reported-source-hash": ("odar:artifactHash/text()", "odar:representationBytes"),
    }
    definitions = {key: [{"id": bindings[path].identifier, "name": bindings[path].name,
                          "anchor": bindings[path].anchor} for path in paths]
                   for key, paths in links.items()}
    matrix = verify_matrix(SHARED)
    setups = (
        ("XRechnung XML", "xml", "valitool", (
            ("valitool report", SHARED / "valitool-native.xml"),
            ("phive", EXCERPTS / "phive-xml.xml"),
            ("KoSIT CVR", SHARED / "kosit-cvr.xml"),
            ("phorm", EXCERPTS / "phorm-xml.xml"),
            ("Mustang", SHARED / "mustang-native.xml"),
        )),
        ("Hybrid PDF", "pdf", "valitool-detailed", (
            ("valitool report (detailed)", SHARED / "valitool-pdf-detailed.xml"),
            ("veraPDF", EXCERPTS / "verapdf-pdf.xml"),
            ("phorm", EXCERPTS / "phorm-pdf.xml"),
            ("Mustang", FIXTURES / "mustang-hybrid.xml"),
            ("valitool report (compact)", SHARED / "valitool-pdf-compact.xml"),
        )),
    )
    cases = []
    for title, kind, baseline, formats in setups:
        _, case, reports = matrix[kind]
        rules = set(RULES) - {PDF_CODE} if kind == "xml" else {PDF_CODE}
        center_root = read_report(reports[baseline])
        if kind == "xml":
            phive = (EXCERPTS / "phive-xml.xml").read_bytes()
            native_payload = source_tree(phive).findtext("validationSource/payloadBase64")
            payload_hash = sha256(base64.b64decode(native_payload, validate=True)).hexdigest()
            if payload_hash == case["sha256"]:
                raise ValueError("Expected the phive representation to differ from the original XML bytes")
            source = read_report(layered(phive, "phive")).find("x:metadata/x:supplemental", NS)
            target = center_root.find("x:metadata/x:supplemental", NS)
            for element in ("o:artifact[@role='reported-representation']", "o:artifactHash"):
                target.append(deepcopy(source.find(element, NS)))
        baseline_native = read_report(valitool(formats[0][1].read_bytes()))
        code = baseline_native.find("x:metadata/x:supplemental/o:primaryValidationOutcomeCode", NS)
        center_root.find("x:metadata/x:supplemental", NS).append(deepcopy(code))
        document = case["document"]
        center = pane("ODAR XML", report_bytes(center_root), center_root, lambda node: odar_keys(node, rules), document)
        native = []
        for label, path in formats:
            xml = path.read_bytes()
            root = source_tree(xml)
            if label == "Mustang" and kind == "pdf":
                excerpt = ET.Element(root.tag, root.attrib)
                excerpt.append(root.find("pdf"))
                root = excerpt
                xml = ET.tostring(excerpt)
            native.append(pane(label, xml, root, lambda node: native_keys(node, rules, case["sha256"]), document))
        center_keys = {key for row in center["rows"] for key in row["keys"]}
        for report in (*native, center):
            for row in report["rows"]:
                for key in row["keys"]:
                    if key not in center_keys or key.split(":", 1)[0] not in definitions:
                        raise ValueError(f"{report['label']} mapping has no ODAR field or model term: {key}")
        expected_locators = {"valitool report", "KoSIT CVR", "phive", "Mustang", "ODAR XML"} if kind == "xml" else {
            "valitool report (detailed)", "valitool report (compact)", "Mustang", "ODAR XML",
        }
        for report in (*native, center):
            count = sum("document-locator" in row["keys"] for row in report["rows"])
            if report["label"] in expected_locators and count != 1:
                raise ValueError(f"{report['label']} has no unique locator for {document}")
        required_rule = "BR-DE-15" if kind == "xml" else PDF_CODE
        for report in (*native, center):
            if not any(f"rule:{required_rule}" in row["keys"] for row in report["rows"]):
                raise ValueError(f"{report['label']} does not show the shared rule")
        if kind == "xml":
            for report in (native[0], center, native[1]):
                for rule_id in sorted(rules):
                    key = f"rule-id:{rule_id}"
                    if sum(key in row["keys"] for row in report["rows"]) != 1:
                        raise ValueError(f"{report['label']} has no unique identifier field for {rule_id}")
        cases.append({"title": title, "native": native, "odar": center})
    data = json.dumps({"cases": cases, "definitions": definitions}, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    viewer = PILOT / "viewer"
    syntax = (viewer / "xml_syntax.js").read_text(encoding="utf-8")
    script = (viewer / "three_way.js").read_text(encoding="utf-8")
    style = (viewer / "three_way.css").read_text(encoding="utf-8")
    body = f"""
<main>
<nav aria-label="Related pages"><a href="index.html">All comparisons</a><a href="model.html">Semantic data model</a></nav>
<header class="intro"><div><h1>Compare two validators through ODAR</h1>
<p>Choose two native formats for the same document. Select a rule identifier, attribute or another marked XML entry to see the corresponding field in each format.</p>
<p>The middle column shows a shared ODAR view of the selected rules. The native columns show technical excerpts where needed. Matches use evidence in the selected reports. The viewer labels broader matches and highlights the related ODAR report when the shared view has no corresponding field.</p></div>
<label>Document <select id="case"></select></label></header>
<p id="selection" class="selection" role="status">Select a highlighted mapping entry.</p>
<p id="model-links" class="model-links" hidden></p>
<div class="panes three-way">
<section class="pane"><header><label>Validator format 1 <select id="left-format"></select></label></header>
<div id="left" class="tree" aria-label="Validator format 1 XML"></div></section>
<section class="pane"><header><h2>ODAR XML</h2></header>
<div id="odar" class="tree" aria-label="ODAR XML"></div></section>
<section class="pane"><header><label>Validator format 2 <select id="right-format"></select></label></header>
<div id="right" class="tree" aria-label="Validator format 2 XML"></div></section>
</div></main>
<script id="three-way-data" type="application/json">{data}</script>
<script>"use strict";\n{syntax}\n{script}</script>
"""
    output.write_text(page("Two validators through ODAR", css + style, body), encoding="utf-8", newline="\n")
