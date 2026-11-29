"""Apply the versioned ODAR intake policy to evidence for individual documents."""

from dataclasses import dataclass
import json
import re
from xml.etree import ElementTree as ET

from adapters import XML, od, qualified, report_bytes, xv
from binding import from_xml, to_json, to_xml
from report_version import ODAR, XVRL, read_report

NS = {"x": XVRL, "o": ODAR}
POLICY = "urn:odar:policy:intake:1"
ID = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]*")
TECHNICAL_RESULTS = {"true", "false", "partial", "undetermined"}


@dataclass(frozen=True)
class AssessmentInput:
    document_id: str
    report_ref: str
    scope_ref: str
    report: bytes
    scope_confirmed: bool = False


def decide(validity, scope_confirmed):
    """Return the disposition and reason under the receiving service's policy."""
    if validity not in TECHNICAL_RESULTS:
        raise ValueError(f"Unknown technical validity: {validity}")
    if not scope_confirmed:
        return "manual-review", "required-scope-unconfirmed"
    return {
        "true": ("accept", "required-checks-passed"),
        "false": ("reject", "required-check-failed"),
        "partial": ("manual-review", "incomplete-execution"),
        "undetermined": ("manual-review", "technical-result-undetermined"),
    }[validity]


def build_batch(batch_id, inputs):
    if not batch_id:
        raise ValueError("A batch needs an identifier")
    root = ET.Element(qualified(XVRL, "reports"))
    od(xv(xv(root, "metadata"), "supplemental"), "decisionBatch", {"batchId": batch_id, "policy": POLICY})
    seen = set()
    for item in inputs:
        if not ID.fullmatch(item.document_id) or item.document_id in seen:
            raise ValueError(f"Invalid or duplicate document identifier: {item.document_id}")
        if not isinstance(item.scope_confirmed, bool):
            raise ValueError("Scope confirmation must be true or false")
        if not item.report_ref or not item.scope_ref:
            raise ValueError("Each input needs an evidence report reference and a required scope reference")
        source = read_report(item.report)
        documents = source.findall("x:metadata/x:document", NS)
        if len(documents) != 1:
            raise ValueError("An assessment input must identify exactly one document")
        source_digest = source.find("x:digest", NS)
        validity = "undetermined" if source_digest is None else source_digest.get("valid", "undetermined")
        disposition, reason = decide(validity, item.scope_confirmed)
        location = documents[0].get("href")
        document = {qualified(XML, "id"): item.document_id}
        if location is not None:
            document["href"] = location
        report = xv(root, "report")
        metadata = xv(report, "metadata")
        xv(metadata, "document", document)
        od(xv(metadata, "supplemental"), "intakeDecision", {
            "documentRef": item.document_id, "reportRef": item.report_ref, "scopeRef": item.scope_ref,
            "scopeConfirmed": str(item.scope_confirmed).lower(), "disposition": disposition, "reasonCode": reason,
        })
        xv(report, "digest", {"valid": validity})
        seen.add(item.document_id)
    if not seen:
        raise ValueError("A batch needs at least one document")
    return report_bytes(root)


def read_batch(source):
    """Read and validate the document references and policy outcome in batch XML."""
    root = read_report(source)
    header, = root.findall("x:metadata/x:supplemental/o:decisionBatch", NS)
    if root.tag != qualified(XVRL, "reports") or header.get("policy") != POLICY or not header.get("batchId"):
        raise ValueError("Expected an ODAR intake decision batch")
    rows = []
    seen = set()
    for report in root.findall("x:report", NS):
        metadata, = report.findall("x:metadata", NS)
        document, = metadata.findall("x:document", NS)
        decision, = metadata.findall("x:supplemental/o:intakeDecision", NS)
        digest, = report.findall("x:digest", NS)
        values = decision.attrib
        ref = document.get(qualified(XML, "id"), "")
        if not ID.fullmatch(ref) or ref in seen or values.get("documentRef") != ref:
            raise ValueError("Unresolved or duplicate batch document reference")
        if not values.get("reportRef") or not values.get("scopeRef") or values.get("scopeConfirmed") not in {"true", "false"}:
            raise ValueError("Missing or invalid intake decision provenance")
        validity = digest.get("valid")
        if (values.get("disposition"), values.get("reasonCode")) != decide(validity, values["scopeConfirmed"] == "true"):
            raise ValueError("Intake decision is inconsistent with the declared policy")
        rows.append({**values, "documentHref": document.get("href"), "technicalValidity": validity})
        seen.add(ref)
    if not rows:
        raise ValueError("A batch needs at least one document")
    return dict(header.attrib), rows


def binding_pair(xml):
    """Produce the existing lossless JSON binding after checking the policy and references."""
    json_text = to_json(from_xml(xml))
    rebuilt = to_xml(json.loads(json_text))
    if read_batch(xml) != read_batch(rebuilt):
        raise ValueError("Batch decisions changed in XML/JSON transport")
    return json_text
