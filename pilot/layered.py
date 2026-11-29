"""Map the native phive and phorm result-layer contracts to XVRL."""

import base64
import hashlib
import json
from xml.etree import ElementTree as ET

from finding_evidence import consolidate_finding
from validation_duration import record_duration
from vocabulary import LAYERED_NAMES, PDF_CONTEXT_FORMAT
from adapters import ODAR, XML, XVRL, artifact_hash, check_children, object_locations, od, qualified, report_bytes, source_tree, xv


def fields(*names):
    return dict.fromkeys(names)


RUN = fields("validationDateTime", "success", "interrupted", "mostSevereErrorLevel", "durationMS")
SOURCE = fields("sourceTypeID", "systemID", "partialSource", "payloadBase64")
RULESET = {
    **fields("vesid", "name", "deprecated"),
    "status": fields("lastModification", "type", "displayName", "validFrom", "validTo",
                     "deprecationReason", "replacementVesid"),
}
CHECK = fields("success", "validity", "artifactType", "artifactPathType", "artifactPath", "durationMS")
FINDING = {
    **fields("errorDateTime", "errorLevel", "errorID", "errorFieldName", "errorLocation",
             "errorText", "test"),
    "errorLocationObj": fields("resource", "line", "col"),
    "exception": fields("class", "message", "stackTrace"),
}
INVOCATION = fields("invocationDateTime", "invocationDurationMillis")
DETECTION = fields(
    "SyntaxID", "SyntaxVersion", "SenderID", "ReceiverID", "DocTypeID", "ProcessID",
    "CustomizationID", "BusinessDocumentID", "SenderName", "SenderCountryCode", "ReceiverName",
    "ReceiverCountryCode", "VESID", "ProfileName", "Flag", "Wrapper",
)
RESULT_DIGEST = {"valid": "true", "invalid": "false", "skipped": "undetermined", "unclear": "undetermined"}
LEVELS = {"SUCCESS": "info", "WARN": "warning", "ERROR": "error"}
SCHEMAS = {"xsd": "XSD", "schematron-xslt": "Schematron"}


def json_as_native(source):
    """Read the phive JSON serializer's objects and ordered result/item lists."""
    def append(parent, values):
        for name, value in values.items():
            if name in {"results", "items"}:
                if not isinstance(value, list):
                    raise ValueError(f"Expected a native array at {name}")
                for record in value:
                    append(ET.SubElement(parent, {"results": "result", "items": "item"}[name]), record)
            elif isinstance(value, dict):
                append(ET.SubElement(parent, name), value)
            elif isinstance(value, (str, bool, int)):
                ET.SubElement(parent, name).text = str(value).lower() if isinstance(value, bool) else str(value)
            else:
                raise ValueError(f"Unsupported native phive JSON field {name}")

    native = ET.Element("validationResults")
    append(native, json.loads(source))
    return native


def record(parent, name, source, shape):
    """Write a named producer record whose advertised fields are explicitly mapped."""
    target = od(parent, name)
    for child in source:
        if child.tag not in shape:
            continue
        subshape = shape[child.tag]
        if child.attrib or (subshape is None and len(child)):
            raise ValueError(f"Unmapped structure at {child.tag}")
        if child.tag == "durationMS":
            record_duration(target, child, "run" if shape is RUN else "check", "implicit-ms")
        elif subshape is None:
            od(target, LAYERED_NAMES[child.tag], text=child.text)
        else:
            check_children(child, subshape)
            record(target, LAYERED_NAMES[child.tag], child, subshape)
    return target


def run_validity(native, layers):
    if native.findtext("interrupted") == "true" or "skipped" in layers:
        return "partial"
    if "unclear" in layers or not layers:
        return "undetermined"
    if "invalid" in layers:
        return "false"
    return "true" if native.findtext("success") == "true" else "undetermined"


def layer_finding(report, detail, occurrence, *, pdf_carrier=False):
    check_children(detail, FINDING)
    attributes = {
        "severity": LEVELS[detail.findtext("errorLevel")],
        qualified(XML, "id"): occurrence,
    }
    code = detail.findtext("errorID")
    if code:
        attributes["code"] = code
    detection = xv(report, "detection", attributes)
    location = detail.find("errorLocationObj")
    if location is not None:
        attrs = {}
        resource = location.findtext("resource")
        if resource:
            attrs["href"] = resource
        for tag, key in (("line", "line"), ("col", "column")):
            value = location.findtext(tag)
            if value is not None and int(value) > 0:
                attrs[key] = str(int(value))
        if attrs:
            xv(detection, "location", attrs)
    if detail.find("errorText") is not None:
        xv(detection, "message", text=detail.findtext("errorText"))
    supplemental = xv(detection, "supplemental")
    evidence = record(supplemental, "findingEvidence", detail, FINDING)
    path = detail.findtext("errorFieldName") or ""
    object_path = pdf_carrier and (code or "").startswith("VERAPDF-") and (path == "root" or path.startswith("root/"))
    if object_path:
        locations = object_locations(supplemental, PDF_CONTEXT_FORMAT, "occurrence")
        od(locations, "objectLocation", {"path": path})
    consolidate_finding(detection, evidence, same_message=True, same_rule=True, same_object_path=object_path)


def layered(source, producer, source_format="xml"):
    native = json_as_native(source) if source_format == "json" else source_tree(source)
    if native.tag != "validationResults":
        raise ValueError("Expected a native phive or phorm validationResults report")
    common = {"validationSource", "ves", "result"} | RUN.keys()
    service = INVOCATION.keys() | DETECTION.keys() if producer == "phorm" else set()
    check_children(native, common | service)
    root = ET.Element(qualified(XVRL, "reports"))
    metadata = xv(root, "metadata")
    if native.find("validationDateTime") is not None:
        xv(metadata, "timestamp", text=native.findtext("validationDateTime"))
    xv(metadata, "validator", {"name": producer})
    document_attributes = {qualified(XML, "id"): "input"}
    system_id = native.findtext("validationSource/systemID")
    if system_id:
        document_attributes["href"] = system_id
    xv(metadata, "document", document_attributes)
    supplemental = xv(metadata, "supplemental")
    record(supplemental, "runEvidence", native, RUN)
    for source_key, name, shape in (("validationSource", "sourceEvidence", SOURCE),
                                    ("ves", "ruleset", RULESET)):
        entry = native.find(source_key)
        if entry is not None:
            check_children(entry, shape)
            record(supplemental, name, entry, shape)
    if producer == "phorm":
        record(supplemental, "serviceInvocation", native, INVOCATION)
        if any(entry.tag in DETECTION for entry in native):
            record(supplemental, "documentDetection", native, DETECTION)
    wrapped = native.findtext("Wrapper") == "SBDH"
    if wrapped:
        od(supplemental, "artifact", {qualified(XML, "id"): "payload",
                                     "parentRef": "input", "role": "wrapped-xml"})

    payload = native.findtext("validationSource/payloadBase64")
    if payload and native.findtext("validationSource/partialSource") == "false":
        od(supplemental, "artifact", {qualified(XML, "id"): "reported-source",
                                     "parentRef": "input", "role": "reported-representation"})
        artifact_hash(supplemental, "reported-source", "sha-256",
                      hashlib.sha256(base64.b64decode(payload, validate=True)).hexdigest(), "computed")

    layers = []
    for order, result in enumerate(native.findall("result"), 1):
        check_children(result, CHECK.keys() | {"item"})
        validity = result.findtext("validity")
        layers.append(validity)
        report = xv(root, "report")
        per_check = xv(report, "metadata")
        kind = result.findtext("artifactType")
        path = result.findtext("artifactPath")
        if kind in SCHEMAS and path:
            xv(per_check, "schema", {"href": path, "language": SCHEMAS[kind]})
        check = record(xv(per_check, "supplemental"), "check", result, CHECK)
        check.set("order", str(order))
        subjects = "input"
        if wrapped:
            subjects = "input payload" if kind == "peppol-sbdh" else "payload"
        check.set("subjectRefs", subjects)
        for occurrence, detail in enumerate(result.findall("item"), 1):
            layer_finding(report, detail, f"check-{order}-finding-{occurrence}",
                          pdf_carrier=kind == "pdf-hybrid-carrier")
        xv(report, "digest", {"valid": RESULT_DIGEST[validity]})
    xv(root, "digest", {"valid": run_validity(native, layers)})
    return report_bytes(root)
