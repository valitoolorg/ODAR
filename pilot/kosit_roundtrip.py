"""Carry named source evidence through a CVR and reuse it for the scoped return export."""

from copy import deepcopy
from xml.etree import ElementTree as ET

from adapters import VALITOOL_OUTCOME_SCHEME, od, qualified, xv
from finding_evidence import source_finding as materialize_finding
from projection_target import target_integer, valid_target_value
from report_version import read_report
from shared_schematron import (
    CLASSIFICATION, EMBEDDING, HEADER, NS, RULE, TARGET, decode_kosit_projection, project_valitool, projection_issue,
)
from vocabulary import CALCULATION_GROUPS, VALITOOL_NAMES

LEGACY_SOURCE_ROLE = "odar-return-evidence"
SELECTED_SOURCE_ROLE = "odar-return-evidence-v2"
SOURCE_ROLE = "odar-return-evidence-v3"
INFO_RULE = "BR-DE-TMP-32"
FINDING_ROLE = "odar-return-finding"
HEADER_EVIDENCE = tuple(name for name in HEADER if name != "exitCode")
DETAIL_ORDER = (
    "errorCounter", "errorType", "errorCategory", "errorDescription", "errorNumber", "errorCode",
    "ruleCategory", "vatAssessmentCode", "acceptanceImpact", "calculationData", "errorProfile",
    "lineNumber", "value", "nodeName", "attributeName", "xPath", "columnNumber", "relatedBTList", "errorTypeDE",
)
REQUIRED_DETAIL = {"errorType", "errorCategory", "errorDescription", "errorNumber", "errorCode", "errorProfile"}
CALCULATION_ORDER = {
    "calculationData": ("currency", "calculated", "stated", "difference", "tolerance", "toleranceSource",
                        "facturXContributions", "fact"),
    "fact": ("amount", "text", "count", "operand"),
    "operand": ("number", "code"),
}


def copy_terms(source, target, names):
    for name in names:
        node = source.find(f"o:{VALITOOL_NAMES[name]}", NS)
        if node is not None:
            target.append(deepcopy(node))


def carry_source_evidence(root, metadata):
    original = root.find("x:metadata/x:supplemental", NS)
    source = original.find("o:sourceReport", NS)
    extension = xv(metadata, "supplemental", {"role": SOURCE_ROLE})
    report = od(extension, "sourceReport", {"contract": source.attrib["contract"]})
    copy_terms(source.find("o:reportMetadataEvidence", NS), od(report, "reportMetadataEvidence"), HEADER_EVIDENCE)
    outcome = original.find("o:primaryValidationOutcomeCode", NS)
    if outcome is not None:
        extension.append(deepcopy(outcome))
    embedding = root.find(".//o:checkScope[@kind='embedding']", NS)
    copy_terms(embedding, od(extension, "checkScope", {"kind": "embedding"}), EMBEDDING)


def carry_finding_evidence(source_finding, target_finding):
    details = xv(target_finding, "supplemental", {"role": FINDING_ROLE})
    details.append(deepcopy(source_finding.find("x:supplemental/o:findingEvidence", NS)))


def carry_unmapped_findings(metadata, findings):
    if not findings:
        return
    extension = xv(metadata, "supplemental", {"role": "odar-source-findings"})
    group = od(extension, "sourceFindings")
    for source in findings:
        group.append(materialize_finding(source))


def read_terms(parent, names):
    if parent is None:
        return {}
    return {name: element.text for name in names
            if (element := parent.find(f"o:{VALITOOL_NAMES[name]}", NS)) is not None}


def carried_finding_terms(finding):
    evidence = finding.find(f"x:supplemental[@role='{FINDING_ROLE}']/o:findingEvidence", NS)
    return read_terms(evidence, CLASSIFICATION)


def carried_context(root, scoped, extension):
    if extension is None:
        return None, None
    report = extension.find("o:sourceReport", NS)
    if report is None:
        raise ValueError("The CVR return evidence is missing its source report contract")
    header = read_terms(report.find("o:reportMetadataEvidence", NS), HEADER_EVIDENCE)
    outcome = extension.find("o:primaryValidationOutcomeCode", NS)
    if outcome is not None:
        if (outcome.get("scheme") != VALITOOL_OUTCOME_SCHEME
                or target_integer(outcome.text or "") not in {17, 25}):
            raise ValueError("The carried source outcome is outside the tested scoped return policy")
        # 25 is the source VAT outcome. The returned findings establish the XML rule failure.
        header["exitCode"] = "17"
    finding = root.find(f".//x:detection[@code='{RULE}']", NS)
    return {
        "contract": report.get("contract"),
        "documentSha256": scoped.result.document_sha256,
        "mappingVersion": "1",
        "header": header,
        "embedding": read_terms(extension.find("o:checkScope[@kind='embedding']", NS), EMBEDDING),
        "rule": {"id": RULE, **carried_finding_terms(finding)},
    }, outcome


def add_selected_findings(source, target):
    info = source.find(f".//x:detection[@code='{INFO_RULE}']", NS)
    if info is None or info.get("severity") != "info":
        raise ValueError("The selected informational finding is outside the tested return mapping")
    classification = carried_finding_terms(info)
    message = info.findtext("x:message", namespaces=NS)
    issues = []
    for field, value, binding in (
        *((name, classification.get(name), f"odar:{VALITOOL_NAMES[name]}") for name in CLASSIFICATION),
        ("errorDescription", message, "xvrl:message"),
    ):
        if not valid_target_value(field, value):
            code = "missing-required-field" if value is None else "invalid-target-value"
            issues.append(projection_issue(code, f"validationDetailsXML/details[2]/{field}", binding))
    if issues:
        return issues

    xml = target.find("v:validationDetailsXML", NS)
    failed = xml.find("v:details", NS)
    location = source.find(f".//x:detection[@code='{RULE}']/x:context/x:location", NS)
    xpath = failed.find("v:xPath", NS)
    if location is not None:
        if location.get("line") is not None:
            position = ET.Element(qualified(TARGET, "lineNumber"))
            position.text = location.get("line")
            failed.insert(list(failed).index(xpath), position)
        if location.get("column") is not None:
            ET.SubElement(failed, qualified(TARGET, "columnNumber")).text = location.get("column")

    finding = ET.SubElement(xml, qualified(TARGET, "details"))
    for name, value in (
        ("errorType", "3"), ("errorCategory", classification["errorCategory"]),
        ("errorDescription", message), ("errorNumber", classification["errorNumber"]),
        ("errorCode", INFO_RULE), ("errorProfile", classification["errorProfile"]),
    ):
        ET.SubElement(finding, qualified(TARGET, name)).text = value
    target.find("v:extension/o:reportProjection", NS).set("scope", "selected-rules")
    return []


def native_term(parent, native_name, value):
    ET.SubElement(parent, qualified(TARGET, native_name), value.attrib).text = value.text


def restore_calculation(parent, name, source):
    group = ET.SubElement(parent, qualified(TARGET, name), source.attrib)
    for term in CALCULATION_ORDER[name]:
        if term in CALCULATION_ORDER:
            for child in source.findall(f"o:{CALCULATION_GROUPS[term]}", NS):
                restore_calculation(group, term, child)
        else:
            value = source.find(f"o:{VALITOOL_NAMES[term]}", NS)
            if value is not None:
                native_term(group, term, value)


def restore_source_findings(source, target):
    evidence = [materialize_finding(node, role=FINDING_ROLE) for node in source.findall(".//x:detection", NS)]
    records = [node for node in evidence if node is not None]
    records.extend(source.findall(".//o:sourceFindings/o:findingEvidence", NS))
    def source_order(node):
        return int(node.findtext("o:producerFindingOrdinal", namespaces=NS))

    ordinals = [source_order(record) for record in records]
    if len(records) < 2 or len(set(ordinals)) != len(records):
        raise ValueError("Expected distinct source finding ordinals in the return evidence")

    xml = target.find("v:validationDetailsXML", NS)
    for finding in xml.findall("v:details", NS):
        xml.remove(finding)
    issues = []
    for index, record in enumerate(sorted(records, key=source_order), 1):
        finding = ET.SubElement(xml, qualified(TARGET, "details"))
        for name in DETAIL_ORDER:
            if name == "relatedBTList":
                related = record.find("o:relatedTerms", NS)
                if related is not None:
                    group = ET.SubElement(finding, qualified(TARGET, name), related.attrib)
                    for entry in related.findall("o:relatedBusinessTermIdentifier", NS):
                        native_term(group, "relatedBT", entry)
                continue
            if name == "calculationData":
                calculation = record.find("o:calculationData", NS)
                if calculation is not None:
                    restore_calculation(finding, name, calculation)
                continue
            binding = f"o:{VALITOOL_NAMES[name]}"
            node = record.find(binding, NS)
            if node is not None:
                native_term(finding, name, node)
            elif name in REQUIRED_DETAIL:
                issues.append(projection_issue("missing-required-field",
                                               f"validationDetailsXML/details[{index}]/{name}",
                                               f"odar:{VALITOOL_NAMES[name]}"))
    target.find("v:extension/o:reportProjection", NS).set("scope", "source-findings")
    return issues


def project_valitool_from_cvr(source):
    """Use the reimported ODAR report as the sole input to the return export."""
    scoped = decode_kosit_projection(source)
    source_root = read_report(source)
    extension = next((entry for entry in source_root.findall("x:metadata/x:supplemental", NS)
                      if entry.get("role") in {SOURCE_ROLE, SELECTED_SOURCE_ROLE, LEGACY_SOURCE_ROLE}), None)
    context, outcome = carried_context(source_root, scoped, extension)
    target, issues = project_valitool(scoped, context)
    if target is None or outcome is None:
        return target, issues
    root = ET.fromstring(target)
    role = extension.get("role")
    if role == SOURCE_ROLE:
        issues = restore_source_findings(source_root, root)
    elif role == SELECTED_SOURCE_ROLE:
        issues = add_selected_findings(source_root, root)
    if issues:
        return None, issues
    projection = root.find("v:extension/o:reportProjection", NS)
    od(projection, "sourceOutcome").append(deepcopy(outcome))
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True), issues
