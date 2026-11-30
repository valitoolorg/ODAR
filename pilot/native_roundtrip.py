"""Reconstruct native report fixtures from their ODAR evidence for replay."""

import json
from xml.etree import ElementTree as ET

from adapters import ODAR, PDF_CONTEXT_FORMAT, VALITOOL, XML, qualified
from finding_evidence import source_finding
from layered import CHECK, DETECTION, FINDING, INVOCATION, RULESET, RUN, SOURCE
from report_version import read_report
from shared_schematron import NS
from validation_duration import DURATION, native_duration, single_native_duration
from vocabulary import BATCH_NAMES, CHECK_EVIDENCE_NAMES, LAYERED_NAMES, LOCATION_NAMES, RULE_NAMES


def add(parent, name, text=None, attributes=None):
    child = ET.SubElement(parent, name, attributes or {})
    child.text = text
    return child


def bytes_xml(root):
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def unrecord(parent, evidence, shape):
    if evidence is None:
        return
    names = {LAYERED_NAMES[name]: name for name in shape}
    if "durationMS" in shape:
        names["validationDurationMillis"] = "durationMS"
    for element in evidence:
        name = names[element.tag.removeprefix(qualified(ODAR, ""))]
        value, attributes = native_duration(element) if name == "durationMS" else (element.text, None)
        part = add(parent, name, value, attributes)
        if shape[name] is not None:
            unrecord(part, element, shape[name])
    if "durationMS" in shape:
        single_native_duration(parent, "durationMS")


def layered_native(source):
    root = read_report(source)
    meta = root.find("x:metadata/x:supplemental", NS)
    target = ET.Element("validationResults")
    for name, shape in (("documentDetection", DETECTION), ("serviceInvocation", INVOCATION), ("runEvidence", RUN)):
        unrecord(target, meta.find(f"o:{name}", NS), shape)
    for name, alias, shape in (("validationSource", "sourceEvidence", SOURCE), ("ves", "ruleset", RULESET)):
        evidence = meta.find(f"o:{alias}", NS)
        if evidence is not None:
            unrecord(add(target, name), evidence, shape)
    for report in root.findall("x:report", NS):
        layer = add(target, "result")
        unrecord(layer, report.find("x:metadata/x:supplemental/o:check", NS), CHECK)
        for detection in report.findall("x:detection", NS):
            unrecord(add(layer, "item"), source_finding(detection), FINDING)
        duration = layer.find("durationMS")
        if duration is not None:
            layer.remove(duration)
            layer.append(duration)
    return bytes_xml(target)


def phive_json(source):
    root = ET.fromstring(layered_native(source))

    def object_value(node):
        result = {}
        for child in node:
            name, value = child.tag, child.text
            if name in {"item", "result"}:
                result.setdefault({"item": "items", "result": "results"}[name], []).append(object_value(child))
            elif len(child):
                result[name] = object_value(child)
            elif name in {"partialSource", "deprecated", "interrupted"} or (name == "success" and node == root):
                result[name] = value == "true"
            elif name in {"durationMS", "line", "col"}:
                result[name] = int(value)
            else:
                result[name] = value or ""
        if node.tag == "validationResults":
            result.setdefault("results", [])
        if node.tag == "result":
            result.setdefault("items", [])
        return result

    return json.dumps(object_value(root), ensure_ascii=False).encode("utf-8")


def mustang_native(source):
    root = read_report(source)
    run = root.find("x:metadata/x:supplemental/o:runEvidence", NS)
    target = ET.Element("validation", {key: value for key, value in run.attrib.items()
                                       if key not in {"sourceStatus", "payloadCoverage"}})
    names = {alias: name for name, alias in CHECK_EVIDENCE_NAMES.items()}
    # Earlier Mustang ODAR captures stored the generator hint under this name.
    names["signatureResult"] = "signature"

    def info(parent, source):
        for node in source:
            if node.tag == qualified(ODAR, "signatureResult") and source.find("o:pdfGenerationToolHint", NS) is not None:
                continue
            name = names[node.tag.removeprefix(qualified(ODAR, ""))]
            value, attributes = native_duration(node) if node.tag == DURATION else (node.text, node.attrib)
            info(add(parent, name, value, attributes), node)
        single_native_duration(parent, "duration")

    for report in root.findall("x:report", NS):
        scope = report.find("x:metadata/x:supplemental/o:checkScope", NS)
        kind = scope.attrib["name"]
        section = target if kind == "run" else add(target, kind, scope.findtext("o:embeddedReport", namespaces=NS))
        mrr = report.find("x:metadata/x:supplemental[o:conformanceTarget]", NS) if kind == "pdf" else None
        if mrr is not None:
            section.append(restore_verapdf_mrr(report, mrr))
        details = scope.find("o:checkEvidence", NS)
        if details is not None:
            info(add(section, "info"), details)
        if scope.get("hasMessagesElement") == "true":
            messages = add(section, "messages")
            for finding in report.findall("x:detection", NS):
                if mrr is not None and finding.find("x:supplemental/o:check[@ruleRef]", NS) is not None:
                    continue
                evidence = finding.find("x:supplemental/o:findingEvidence", NS)
                add(messages, evidence.attrib["sourceLevel"], finding.findtext("x:message", namespaces=NS),
                    {key: value for key, value in evidence.attrib.items() if key not in {"sourceLevel", "locationKind"}})
        if kind != "run":
            add(section, "summary", attributes={"status": scope.attrib["sourceStatus"]})
    add(target, "summary", attributes={"status": run.attrib["sourceStatus"]})
    return bytes_xml(target)


def verapdf_native(source):
    root = read_report(source)
    return bytes_xml(restore_verapdf_mrr(root, root.find("x:metadata/x:supplemental", NS)))


def restore_verapdf_mrr(report, supplemental):
    meta = report.find("x:metadata", NS)
    target = ET.Element("report")
    builds = add(target, "buildInformation")
    for build in supplemental.findall("o:producerBuilds/o:build", NS):
        add(builds, "releaseDetails", attributes=build.attrib)
    job = add(add(target, "jobs"), "job")
    artifact = supplemental.find("o:artifact", NS)
    item = add(job, "item", attributes={key: value for key, value in artifact.attrib.items()
                                      if key not in {"ref", "mediaType"}})
    add(item, "name", meta.find("x:document", NS).attrib["href"])
    scope = supplemental.find("o:conformanceTarget", NS)
    validation = add(job, "validationReport", attributes={key: value for key, value in scope.attrib.items()
                                                         if key != "documentRef"})
    rules = scope.find("o:ruleResults", NS)
    details = add(validation, "details", attributes=rules.attrib)
    by_reference = {}
    for rule in rules:
        node = add(details, "rule", attributes={key: value for key, value in rule.attrib.items()
                                               if key != qualified(XML, "id")})
        for name, alias in RULE_NAMES.items():
            add(node, name, rule.findtext(f"o:{alias}", namespaces=NS))
        by_reference[rule.attrib[qualified(XML, "id")]] = node
    for detection in report.findall("x:detection", NS):
        check = detection.find("x:supplemental/o:check[@ruleRef]", NS)
        if check is None:
            continue
        node = add(by_reference[check.attrib["ruleRef"]], "check",
                   attributes={key: value for key, value in check.attrib.items()
                               if key not in {"ruleRef", "documentRef"}})
        locations = detection.find("x:supplemental/o:locationSet", NS)
        if locations is not None:
            if (locations.get("format"), locations.get("scope")) != (PDF_CONTEXT_FORMAT, "occurrence"):
                raise ValueError("Expected PDF context for one failed occurrence")
            object_location, = locations.findall("o:objectLocation", NS)
            add(node, "context", object_location.attrib["path"])
        else:
            document = detection.find("x:location", NS)
            if document is not None and qualified(ODAR, "pdf-context") in document.attrib:
                add(node, "context", document.attrib[qualified(ODAR, "pdf-context")])
        add(node, "errorMessage", detection.findtext("x:message", namespaces=NS))
    for duration in scope.findall("o:validationDuration", NS):
        add(job, "duration", *native_duration(duration))
    single_native_duration(job, "duration")
    batch = supplemental.find("o:batchSummary", NS)
    summary = add(target, "batchSummary", attributes=batch.attrib)
    names = {alias: name for name, alias in BATCH_NAMES.items()}
    for child in batch:
        value, attributes = native_duration(child) if child.tag == DURATION else (child.text, child.attrib)
        add(summary, names[child.tag.removeprefix(qualified(ODAR, ""))], value, attributes)
    single_native_duration(summary, "duration")
    return target


def valitool_pdf_locations(locations):
    """Restore the native PDF location block for a valitool rule finding."""
    if locations is None:
        return None
    if locations.get("scope", "finding") != "finding":
        raise ValueError("Expected PDF paths attached to a rule finding")
    names = {alias: native for native, alias in LOCATION_NAMES.items()}
    attributes = {"pathFormat": locations.attrib["format"]}
    attributes.update((key, locations.attrib[key]) for key in ("failedChecks", "complete") if key in locations.attrib)
    result = ET.Element(qualified(VALITOOL, "errorLocations"), attributes)
    for location in locations.findall("o:objectLocation", NS):
        entry = add(result, qualified(VALITOOL, "errorLocation"))
        add(entry, qualified(VALITOOL, "path"), location.attrib["path"])
        for field in location:
            add(entry, qualified(VALITOOL, names[field.tag.removeprefix(qualified(ODAR, ""))]), field.text)
    return result


def json_schema_native(source):
    root = read_report(source)
    meta = root.find("x:metadata", NS)
    schema = meta.find("x:schema", NS)
    coverage = meta.find("x:supplemental/o:executionCoverage", NS)
    native = {"validator": meta.find("x:validator", NS).attrib,
              "document": meta.find("x:document", NS).attrib["href"],
              "schema": {"href": schema.attrib["href"], "dialect": schema.attrib[qualified(ODAR, "dialect")]},
              "mode": coverage.attrib["mode"], "state": coverage.attrib["state"], "checks": []}
    for report in root.findall("x:report", NS):
        check = report.find("x:metadata/x:supplemental/o:check", NS)
        entry = {key: check.attrib[key] for key in ("instancePointer", "schemaPointer", "state")}
        if "reason" in check.attrib:
            entry["reason"] = check.attrib["reason"]
        if check.get("state") == "completed":
            entry["valid"] = check.get("outcome") == "passed"
            entry["findings"] = [
                {"keyword": detection.attrib["code"], "message": detection.findtext("x:message", namespaces=NS),
                 "instancePointer": detection.find("x:location", NS).attrib["jsonpointer"],
                 "schemaPointer": detection.find("x:supplemental/o:ruleLocation", NS).attrib["pointer"]}
                for detection in report.findall("x:detection", NS)
            ]
        native["checks"].append(entry)
    if native["state"] == "completed":
        native["valid"] = root.find("x:digest", NS).get("valid") == "true"
    return json.dumps(native, ensure_ascii=False).encode("utf-8")
