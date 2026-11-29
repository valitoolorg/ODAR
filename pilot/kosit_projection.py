"""Project the shared findings of the synthetic valitool report to KoSIT CVR."""

from copy import deepcopy
from hashlib import sha256
from xml.etree import ElementTree as ET

from adapters import CVR, qualified, source_tree, xv
from kosit_roundtrip import INFO_RULE, carry_finding_evidence, carry_source_evidence, carry_unmapped_findings
from report_version import read_report
from shared_schematron import NS, ROOT_LOCATION, RULE, SCHEMA, projection_bindings

SHARED_SEVERITIES = {RULE: "error", INFO_RULE: "info"}
SCHEMATRON_NS = "http://purl.oclc.org/dsdl/schematron"

ET.register_namespace("cvr", CVR)


def model_notice(kind, subject, text, *bindings):
    terms = projection_bindings()
    return {"kind": kind, "subject": subject, "text": text,
            "modelIds": [terms[binding].identifier for binding in bindings]}


def stage(root, name, timestamp):
    report = xv(root, "report")
    metadata = xv(report, "metadata")
    xv(metadata, "timestamp", text=timestamp)
    xv(metadata, "creator", {"name": name})
    return report, metadata


def project_kosit(source, document, *, allow_scoped_decision=False, carry_return_evidence=False):
    """Return a projected CVR and structured notices, or policy gaps without a CVR."""
    root = read_report(source)
    meta = root.find("x:metadata", NS)
    filename = meta.find("x:document", NS).attrib["href"]
    digest = sha256(document).hexdigest()
    hashes = meta.findall("x:supplemental/o:artifactHash[@subjectRefs='input']", NS)
    if not any(item.get("algorithm") == "sha-256" and item.text == digest for item in hashes):
        raise ValueError("The valitool ODAR report represents different document bytes")
    source_tree(document)
    xml, = [child for child in root.findall("x:report", NS)
            if child.find("x:metadata/x:supplemental/o:checkScope[@kind='xml']", NS) is not None]
    profile = root.findtext(".//o:checkScope/o:detectedProfileIdentifier", namespaces=NS)
    if profile != "DE-X-3p0p0-UI":
        raise ValueError("Expected the mapped XRechnung UBL profile")
    findings = xml.findall("x:detection", NS)
    selected = [item for item in findings if item.get("code") in SHARED_SEVERITIES]
    if (len(selected) != len(SHARED_SEVERITIES)
            or {item.get("code"): item.get("severity") for item in selected} != SHARED_SEVERITIES):
        raise ValueError("Expected both mapped findings in the tested scope")
    failed = next(item for item in selected if item.get("code") == RULE)
    if failed.find("x:location", NS).get("xpath") != ROOT_LOCATION:
        raise ValueError("The failed rule does not locate the expected UBL root")

    notices = [
        model_notice("Target policy", "Conformance scope",
                     "The projected rules leave overall KoSIT conformance inconclusive.",
                     "xvrl:digest/@valid", "odar:checkScope"),
        model_notice("Target policy", "Acceptance recommendation",
                     "The export policy supplies EVALUATE_FURTHER for the limited check scope.",
                     "odar:policyAssessmentCode"),
    ]
    if not allow_scoped_decision:
        return None, notices

    output = ET.Element(root.tag, {qualified(CVR, "status"): "COMPLETED",
                                   qualified(CVR, "conformant"): "false"})
    metadata = xv(output, "metadata")
    timestamp = meta.findtext("x:timestamp", namespaces=NS)
    xv(metadata, "timestamp", text=timestamp)
    validator = meta.find("x:validator", NS)
    version = meta.findtext(".//o:xmlEngineVersion", namespaces=NS)
    xv(metadata, "validator", {"name": validator.attrib["name"], "version": version})
    xv(metadata, "document", {"href": filename})
    xv(metadata, "supplemental", {"role": "odar-projection"},
       "ODAR projection of two selected valitool findings. Stage timestamps use the source run timestamp.")

    if carry_return_evidence:
        carry_source_evidence(root, metadata)
        carry_unmapped_findings(metadata, [item for item in findings if item not in selected])

    parsed, _ = stage(output, "parse-document", timestamp)
    detection = xv(parsed, "detection")
    context = xv(detection, "context")
    ET.SubElement(context, qualified(CVR, "hash"), {qualified(CVR, "algorithm"): "SHA-256"}).text = digest
    xv(parsed, "digest", {"valid": "true"})

    applied, applied_meta = stage(output, "apply-rules", timestamp)
    xv(applied_meta, "schema", {"href": SCHEMA, "schematypens": SCHEMATRON_NS, qualified(CVR, "phase"): "#ALL"})
    for source_finding in selected:
        finding = xv(applied, "detection", {key: source_finding.attrib[key] for key in ("code", "severity")})
        for message in source_finding.findall("x:message", NS):
            finding.append(deepcopy(message))
        for location in source_finding.findall("x:location", NS):
            xv(finding, "context").append(deepcopy(location))
        if carry_return_evidence:
            carry_finding_evidence(source_finding, finding)
    xv(applied, "digest", {"valid": "false", "error-count": "1", "error-codes": RULE, "worst": "error"})

    conformance, _ = stage(output, "compute-conformance", timestamp)
    finding = xv(conformance, "detection", {qualified(CVR, "conformance"): "INCONCLUSIVE",
                                             qualified(CVR, "target-id"): SCHEMA})
    xv(finding, "message", text="Overall target conformance remains inconclusive after projecting two rules.")
    xv(conformance, "digest", {"valid": "true"})
    decision, _ = stage(output, "decision-recommendation", timestamp)
    finding = xv(decision, "detection", {qualified(CVR, "decision"): "EVALUATE_FURTHER"})
    xv(finding, "message", text="Evaluate the complete target scenario before deciding on the document.")
    xv(decision, "digest", {"valid": "true"})

    for index, finding in enumerate(findings, 1):
        if finding not in selected:
            label = finding.get("code") or f"Uncoded finding {index}"
            notices.append(model_notice("Outside mapped rules", label,
                                         ("This source finding travels as source evidence without adding a CVR rule result."
                                          if carry_return_evidence else
                                          "This source finding remains in ODAR outside the tested CVR projection."),
                                         "xvrl:detection", "xvrl:detection/@code"))
    notices.extend((
        model_notice("ODAR evidence retained", "Source result and check flags",
                     ("The source outcome code travels as provenance. Other source validity flags stay in ODAR."
                      if carry_return_evidence else
                      "The valitool outcome code, validity flags and detection evidence stay in the original ODAR report."),
                     "odar:primaryValidationOutcomeCode", "odar:producerValidity", "odar:checkScope"),
        model_notice("ODAR evidence retained", "Document and party data",
                     ("The extension carries the required document metadata; additional party identifiers stay in ODAR."
                      if carry_return_evidence else
                      "The scoped CVR carries the input identity. Business document and party data stay in ODAR."),
                     "odar:reportMetadataEvidence", "odar:identifiers"),
        model_notice("ODAR evidence retained", "Finding classifications and related terms",
                     ("Native classifications and related terms travel as named evidence for the source findings."
                      if carry_return_evidence else
                      "Native category, diagnostic number, profile and business term references stay in ODAR."),
                     "odar:findingEvidence", "odar:producerFindingCategoryCode",
                     "odar:producerDiagnosticCode", "odar:relatedTerms"),
        model_notice("Source location absent", "BR-DE-TMP-32",
                     "The valitool finding has no locator. The projected finding leaves it absent.",
                     "xvrl:detection/@code", "xvrl:location"),
    ))
    ET.indent(output)
    return ET.tostring(output, encoding="utf-8", xml_declaration=True), notices
