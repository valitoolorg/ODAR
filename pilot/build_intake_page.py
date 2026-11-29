"""Build and verify the three-document intake demonstration from pilot evidence."""

from dataclasses import replace
from html import escape
import json

from adapters import kosit, verapdf
from build_comparisons import PILOT, page
from intake_decision import AssessmentInput, NS, POLICY, binding_pair, build_batch, read_batch
from json_schema_report import json_schema_report
from report_version import read_report
from xml.etree import ElementTree as ET

CASES = (
    ("doc-001", "kosit-completed.xml", kosit, "xml-scenario", "kosit.html"),
    ("doc-002", "verapdf-archival.xml", verapdf, "pdfa-1b", "verapdf.html"),
    ("doc-003", "json-schema/json-schema-partial.json", json_schema_report, "configuration-schema", None),
)
BATCH_ID = "demo-intake-001"
API_EXAMPLE = """# Start the API in one terminal
python -B pilot/batch_api.py --port 8080 --demo

# In a second terminal, use a UTF-8 shell to save the demo request
python -B pilot/batch_api.py --demo-request > batch-request.json
curl -i http://127.0.0.1:8080/batches -H "Content-Type: application/json" -H "Accept: application/xml" --data-binary "@batch-request.json"

# Use the Location path from the response
curl -H "Accept: application/json" "http://127.0.0.1:8080/batches/<batch-id>"
curl -H "Accept: application/xml" "http://127.0.0.1:8080/batches/<batch-id>/items/doc-001/report"
"""


def json_decisions(wire_json):
    """Read the selected fields from the JSON tree independently of its XML writer."""
    def children(element, namespace, name):
        return [child for record in element["content"] if (child := record.get("element"))
                and child["namespace"] == namespace and child["name"].split(":")[-1] == name]

    def attributes(element):
        return {name: value for _, name, value in element["attributes"]}

    root = json.loads(wire_json)["root"]
    metadata, = children(root, NS["x"], "metadata")
    extra, = children(metadata, NS["x"], "supplemental")
    header, = children(extra, NS["o"], "decisionBatch")
    rows = []
    for report in children(root, NS["x"], "report"):
        metadata, = children(report, NS["x"], "metadata")
        document, = children(metadata, NS["x"], "document")
        extra, = children(metadata, NS["x"], "supplemental")
        decision, = children(extra, NS["o"], "intakeDecision")
        digest, = children(report, NS["x"], "digest")
        document_fields = attributes(document)
        decision_fields = attributes(decision)
        if document_fields["xml:id"] != decision_fields["documentRef"]:
            raise ValueError("JSON decision does not resolve to its document")
        rows.append({**decision_fields, "documentHref": document_fields.get("href"),
                     "technicalValidity": attributes(digest)["valid"]})
    return attributes(header), rows


def demo_inputs(fixtures):
    return [
        AssessmentInput(document, f"urn:odar:demo:report:{document}", f"urn:odar:demo:scope:{scope}",
                        adapter((fixtures / file).read_bytes()), scope_confirmed=True)
        for document, file, adapter, scope, _ in CASES
    ]


def verify_decision_batch(fixtures):
    inputs = demo_inputs(fixtures)
    xml = build_batch(BATCH_ID, inputs)
    wire_json = binding_pair(xml)
    result = read_batch(xml)
    if result != json_decisions(wire_json):
        raise ValueError("Independent XML and JSON readers disagree on batch decisions")
    header, rows = result
    expected = [
        ("doc-001", "simple.xml", "true", "accept", "required-checks-passed"),
        ("doc-002", "archival-sample.pdf", "false", "reject", "required-check-failed"),
        ("doc-003", "config.json", "partial", "manual-review", "incomplete-execution"),
    ]
    keys = ("documentRef", "documentHref", "technicalValidity", "disposition", "reasonCode")
    if header != {"batchId": BATCH_ID, "policy": POLICY} or [tuple(row[key] for key in keys) for row in rows] != expected:
        raise ValueError("The batch does not retain the expected document references and decisions")

    # A producer's success flag or recommendation cannot substitute for a confirmed scope.
    withheld = read_batch(build_batch(BATCH_ID, [replace(inputs[0], scope_confirmed=False)]))[1][0]
    if (withheld["disposition"], withheld["reasonCode"]) != ("manual-review", "required-scope-unconfirmed"):
        raise ValueError("Unconfirmed scope was treated as eligible for automated intake")
    cancelled = kosit((fixtures / "kosit-cancelled.xml").read_bytes())
    review = read_batch(build_batch(BATCH_ID, [replace(inputs[0], report=cancelled, scope_confirmed=False)]))[1][0]
    if review["disposition"] != "manual-review" or review["technicalValidity"] != "partial":
        raise ValueError("Producer rejection overrode the receiving policy")

    for field, value in (("documentRef", "missing"), ("reasonCode", "incomplete-execution"), ("disposition", "reject")):
        changed = read_report(xml)
        changed.find(".//o:intakeDecision", NS).set(field, value)
        try:
            read_batch(ET.tostring(changed))
        except ValueError:
            continue
        raise ValueError(f"Invalid batch {field} was accepted")
    no_digest = read_report(inputs[0].report)
    no_digest.remove(no_digest.find("x:digest", NS))
    no_result = read_batch(build_batch(BATCH_ID, [replace(inputs[0], report=ET.tostring(no_digest))]))[1][0]
    if (no_result["technicalValidity"], no_result["disposition"], no_result["reasonCode"]) != (
        "undetermined", "manual-review", "technical-result-undetermined"
    ):
        raise ValueError("A missing digest did not require manual review")
    try:
        build_batch(BATCH_ID, [inputs[0], inputs[0]])
    except ValueError:
        return xml, wire_json, rows
    raise ValueError("Duplicate batch document identifiers were accepted")


def build_intake_page(output, css):
    xml, wire_json, rows = verify_decision_batch(PILOT / "fixtures")
    data = []
    for row, (_, _, _, _, href) in zip(rows, CASES, strict=True):
        document = escape(row["documentHref"])
        if href:
            document = f'<a href="{href}">{document}</a>'
        values = (escape(row["documentRef"]), document, escape(row["technicalValidity"]),
                  escape(row["disposition"]), escape(row["reasonCode"]))
        data.append("<tr>" + "".join(f"<td>{value}</td>" for value in values) + "</tr>")
    body = (
        '<main><nav aria-label="Related pages"><a href="model.html#bg-odar-53">Semantic data model</a>'
        '</nav><article class="site-intro"><h1>Batch intake decisions</h1>'
        '<p>The receiving service applies the same policy to scoped technical evidence from each validator. '
        'A confirmed pass is accepted, a confirmed failure is rejected, and incomplete or unconfirmed evidence '
        'is sent for manual review. The policy keeps the producer recommendation independent.</p>'
        f'<p>Batch <code>{BATCH_ID}</code> · Policy <code>{POLICY}</code></p>'
        '<div class="table-scroll" role="region" aria-label="Batch decisions" tabindex="0">'
        '<table><thead><tr><th>Document reference</th><th>Document</th><th>Technical validity</th>'
        '<th>Decision</th><th>Reason</th></tr></thead><tbody>' + "".join(data) + '</tbody></table></div>'
        '<p>Unknown technical results and evidence outside the confirmed scope also require manual review. '
        'Each entry records its original technical result and the scope and evidence report references.</p>'
        '<p>Independent readers verified the same document references, decisions, reasons and scope evidence in both bindings.</p>'
        '<details><summary>ODAR XML</summary><pre style="overflow:auto"><code>' + escape(xml.decode()) + '</code></pre></details>'
        '<details><summary>ODAR JSON tree binding</summary><pre style="overflow:auto"><code>' + escape(wire_json) + '</code></pre></details>'
        '<section id="batch-api"><h2>Batch API prototype</h2>'
        '<p><a href="batch-openapi.html">Open Swagger UI or download OpenAPI JSON and YAML</a>.</p>'
        '<p>Run the prototype locally from the repository root. Submit existing ODAR evidence for the three '
        'documents and choose XML or JSON using the Accept header. The response supplies the batch URL. '
        'Each item links to its full technical evidence through its report reference.</p>'
        '<pre style="overflow:auto"><code>' + escape(API_EXAMPLE) + '</code></pre>'
        '<p>The example uses a trusted scope confirmation and in-memory storage on the local host. '
        'This Pages site displays the examples. The API runs in the local terminal.</p></section></article></main>'
    )
    output.write_text(page("Batch intake decisions", css, body, section="api"), encoding="utf-8", newline="\n")
