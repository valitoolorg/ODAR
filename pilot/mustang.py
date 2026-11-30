"""Map the scoped and aggregate results of Mustang validation XML."""

from xml.etree import ElementTree as ET

from validation_duration import record_duration
from vocabulary import CHECK_EVIDENCE_NAMES
from adapters import XML, XVRL, add_verapdf_mrr, check_children, od, qualified, report_bytes, source_tree, xv
from rule_catalog import (BUYER_REFERENCE, BUYER_REFERENCE_LABEL, BUYER_REFERENCE_TEST,
                          BUYER_REFERENCE_XPATH, XRECHNUNG_PROFILE)

LEVELS = {"notice": "info", "warning": "warning", "error": "error", "exception": "error"}
SCOPED_DIGEST = {"valid": "true", "invalid": "false"}
INFO_FIELDS = {"version", "profile", "validator", "rules", "duration", "signature"}


def add_info(parent, source):
    if source is None:
        return
    check_children(source, INFO_FIELDS)
    info = od(parent, "checkEvidence")
    for field in source:
        if field.tag == "rules":
            check_children(field, {"fired", "failed"})
            counts = od(info, "ruleCounts", field.attrib)
            for count in field:
                od(counts, CHECK_EVIDENCE_NAMES[count.tag], count.attrib, count.text)
        else:
            check_children(field, set())
            if field.tag == "duration":
                scope = "run" if parent.get("name") == "run" else "check"
                record_duration(info, field, scope, "unit-attribute")
            else:
                od(info, CHECK_EVIDENCE_NAMES[field.tag], field.attrib, field.text)


def add_findings(report, messages, scope, profile):
    if messages is None:
        return
    check_children(messages, LEVELS)
    for index, message in enumerate(messages, 1):
        check_children(message, set())
        detection = xv(report, "detection", {
            qualified(XML, "id"): f"{scope}-finding-{index}", "severity": LEVELS[message.tag],
        })
        shared_rule = (
            profile == XRECHNUNG_PROFILE and message.get("type") == "27"
            and message.get("location") == "/Invoice" and message.get("criterion") == BUYER_REFERENCE_TEST
            and f"[ID {BUYER_REFERENCE}]" in (message.text or "")
        )
        if shared_rule:
            detection.set("code", BUYER_REFERENCE)
            xv(detection, "location", {"xpath": BUYER_REFERENCE_XPATH})
        xv(detection, "message", text=message.text)
        supplemental = xv(detection, "supplemental")
        if shared_rule:
            od(supplemental, "ruleLabel", {qualified(XML, "lang"): "en"}, BUYER_REFERENCE_LABEL)
        evidence = od(supplemental, "findingEvidence",
                      {**message.attrib, "sourceLevel": message.tag})
        # The location can contain document namespace prefixes unavailable in this report.
        if "location" in message.attrib:
            evidence.set("locationKind", "source-xpath")


def scope_report(root, native, name, references):
    metadata = xv(root, "metadata")
    supplemental = xv(metadata, "supplemental")
    status = native.find("summary").attrib["status"]
    scope = od(supplemental, "checkScope", {"name": name, "subjectRefs": references,
                                             "sourceStatus": status})
    if native.find("messages") is not None:
        scope.set("hasMessagesElement", "true")
    add_info(scope, native.find("info"))
    validity = SCOPED_DIGEST[status]
    if name == "pdf":
        embedded = native.find("report")
        if embedded is not None:
            verapdf_validity, _ = add_verapdf_mrr(root, metadata, embedded, document_ref=references)
            if verapdf_validity == "false":
                validity = "false"
        elif native.text and native.text.strip():
            od(scope, "embeddedReport", {"representation": "producer-text"}, native.text.strip())
    add_findings(root, native.find("messages"), name, native.findtext("info/profile"))
    return validity


def mustang(source):
    native = source_tree(source)
    if native.tag != "validation":
        raise ValueError("Expected a Mustang validation report")
    check_children(native, {"pdf", "xml", "messages", "summary"})
    root = ET.Element(qualified(XVRL, "reports"))
    metadata = xv(root, "metadata")
    version = native.find("xml/info/validator")
    version_attributes = {} if version is None else {"version": version.attrib["version"]}
    xv(metadata, "validator", {"name": "Mustang", **version_attributes})
    xv(metadata, "document", {"href": native.attrib["filename"], qualified(XML, "id"): "input"})
    supplemental = xv(metadata, "supplemental")
    run = od(supplemental, "runEvidence", {
        **native.attrib, "sourceStatus": native.find("summary").attrib["status"],
    })
    pdf = native.find("pdf")
    xml = native.find("xml")
    if pdf is not None:
        run.set("payloadCoverage", "reported" if xml is not None else "no-xml-section")
        if xml is not None:
            od(supplemental, "artifact", {qualified(XML, "id"): "payload",
                                         "parentRef": "input", "role": "embedded-xml"})

    scope_validities = []
    for name, section in (("pdf", pdf), ("xml", xml)):
        if section is None:
            continue
        allowed = {"info", "messages", "summary"}
        if name == "pdf":
            allowed.add("report")
        check_children(section, allowed)
        report = xv(root, "report")
        references = "payload" if name == "xml" and pdf is not None else "input"
        validity = scope_report(report, section, name, references)
        scope_validities.append(validity)
        xv(report, "digest", {"valid": validity})
    if native.find("messages") is not None:
        report = xv(root, "report")
        scope_report(report, native, "run", "input")
        # Root diagnostics belong to the producer's report, not an extra validation method.
        xv(report, "digest", {"valid": "undetermined"})

    if pdf is not None and xml is None:
        validity = "partial"
    elif "false" in scope_validities:
        validity = "false"
    elif scope_validities and run.get("sourceStatus") == "valid":
        validity = "true"
    else:
        validity = "undetermined"
    xv(root, "digest", {"valid": validity})
    return report_bytes(root)
