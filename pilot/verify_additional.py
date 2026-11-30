"""Check the added producer mappings against their source reports."""

import base64
from collections import Counter
import hashlib
import json
from xml.etree import ElementTree as ET

from adapters import ODAR, XML, XVRL, qualified
from binding import from_xml
from finding_evidence import source_finding
from layered import json_as_native, layered, run_validity
from mustang import mustang
from native_roundtrip import mustang_native
from render_matrix import summary_report
from validation_duration import DURATION, native_duration
from vocabulary import CHECK_EVIDENCE_NAMES, LAYERED_NAMES

NS = {"x": XVRL, "o": ODAR}
PHORM_DIGESTS = {
    "phorm-envelope": "24e0bab3917f7424f194738a9d6af31689048ade2df474fc9a6d4fd36b4bfa3c",
    "phorm-interrupted": "8b64c929237511c5a37b6314f52bd6de24325cfabfa8fb43eec117b3e8a98de5",
}


def expect(condition, reason):
    if not condition:
        raise ValueError(reason)


def validity(root):
    return root.find("x:digest", NS).attrib["valid"]


def native_name(name):
    return name.removeprefix(qualified(ODAR, ""))


def fields(element, excluded=(), mapping=None):
    rows = []
    for child in element:
        attrs = dict(child.attrib)
        name = native_name(child.tag)
        if name not in excluded:
            label = name if mapping is None else mapping[name]
            value, attrs = native_duration(child) if child.tag == DURATION else (child.text, attrs)
            rows.append((label, attrs, fields(child, mapping=mapping) if len(child) else value))
    return rows


def verify_duration_scope(parent, scope, encoding):
    for node in parent.findall(DURATION):
        expect((node.get("scope"), node.get("origin"), node.get("sourceEncoding")) ==
               (scope, "reported", encoding), "Duration scope or provenance changed")
        if encoding == "implicit-ms":
            expect(node.get("unit") == "ms", "Implicit duration unit changed")


def verify_layers(native, root):
    header = root.find("x:metadata/x:supplemental", NS)
    verify_duration_scope(header.find("o:runEvidence", NS), "run", "implicit-ms")
    optional = {"sourceEvidence": "validationSource", "ruleset": "ves"}
    root_fields = ("runEvidence", "serviceInvocation", "documentDetection")
    mapped = sum((fields(entry) for entry in header if native_name(entry.tag) in root_fields), [])
    source_meta = fields(native, ("result", *optional.values()), LAYERED_NAMES)
    expect(sorted(mapped, key=lambda row: row[0]) == sorted(source_meta, key=lambda row: row[0]),
           "Layered run or service metadata changed")
    for target_name, source_name in optional.items():
        source = native.find(source_name)
        target = header.find("o:" + target_name, NS)
        if source is None:
            expect(target is None, f"Invented source field {source_name}")
        else:
            expect(fields(source, mapping=LAYERED_NAMES) == fields(target), f"Layered report {source_name} changed")

    for order, (layer, mapped_report) in enumerate(zip(
        native.findall("result"), root.findall("x:report", NS), strict=True
    ), 1):
        check = mapped_report.find(".//o:check", NS)
        verify_duration_scope(check, "check", "implicit-ms")
        expect(check.get("order") == str(order), "Check ordering changed")
        expect(fields(layer, ("item",), LAYERED_NAMES) == fields(check), "Layered check state or artifact changed")
        for item, finding in zip(layer.findall("item"), mapped_report.findall("x:detection", NS), strict=True):
            expect(fields(item, mapping=LAYERED_NAMES) == fields(source_finding(finding)),
                   "Layered diagnostic content changed")
            expect(finding.findtext("x:message", namespaces=NS) == item.findtext("errorText")
                   and finding.get("code") == item.findtext("errorID"),
                   "Layered core message or identifier changed")
            expect(finding.get("severity") == {"ERROR": "error", "WARN": "warning", "SUCCESS": "info"}[
                item.findtext("errorLevel")], "Layered core severity changed")
            location = item.find("errorLocationObj")
            if location is not None:
                core = finding.find("x:location", NS)
                expect(core.get("href") == location.findtext("resource")
                       and core.get("line") == location.findtext("line")
                       and core.get("column") == location.findtext("col"), "Core location changed")


def verify_phive(source, profile, native_json):
    native = ET.fromstring(source)
    json_native = json_as_native(native_json)
    expect(fields(native) == fields(json_native), "Native phive XML and JSON differ")
    root = ET.fromstring(profile)
    verify_layers(native, root)
    record = root.find("x:metadata/x:supplemental/o:artifactHash", NS)
    payload = base64.b64decode(native.findtext("validationSource/payloadBase64"), validate=True)
    representation = root.find("x:metadata/x:supplemental/o:artifact[@role='reported-representation']", NS)
    expect(representation.get("parentRef") == "input"
           and record.attrib == {"subjectRefs": "reported-source", "algorithm": "sha-256", "origin": "computed"}
           and record.text == hashlib.sha256(payload).hexdigest(), "phive reported representation hash changed")
    native.find("validationSource/partialSource").text = "true"
    partial = ET.fromstring(layered(ET.tostring(native), "phive"))
    expect(partial.find(".//o:artifactHash", NS) is None, "A partial source produced a complete input hash")
    expect(from_xml(layered(native_json, "phive", "json")) == from_xml(profile),
           "The two native phive bindings produced different ODAR semantics")
    expect(validity(root) == "false" and len(root.findall(".//x:detection", NS)) == 1,
           "Expected one failed XSD finding")
    # A focused policy check for a source success flag with a known unclear layer.
    native.find("success").text = "true"
    expect(run_validity(native, ["valid", "unclear"]) == "undetermined",
           "An unclear layer must not become a successful report")


def verify_phorm(source, profile, case):
    native = ET.fromstring(source)
    root = ET.fromstring(profile)
    verify_layers(native, root)
    expect(root.find(".//o:httpStatus", NS) is None, "Invented HTTP response metadata")
    if case == "envelope":
        expect(validity(root) == "false", "Envelope mismatch conformance changed")
        expect(native.findtext("SenderID").endswith(":ODAR-DEMO-PAYLOAD-SENDER")
               and native.findtext("ReceiverID").endswith(":ODAR-DEMO-PAYLOAD-RECEIVER"),
               "SBDH fixture must use clearly synthetic endpoints")
        expect(root.findtext(".//o:documentDetection/o:requestedRulesetSelector", namespaces=NS).endswith(":latest-active")
               and root.findtext(".//o:ruleset/o:rulesetIdentifier", namespaces=NS).endswith(":2025.11"),
               "phorm selector and resolved ruleset were conflated")
        checks = root.findall(".//o:check", NS)
        expect([check.get("subjectRefs") for check in checks] == ["input payload", "payload",
                                                                   "payload", "payload"],
               "Envelope/payload check relationships changed")
        expect([validity(item) for item in root.findall("x:report", NS)] ==
               ["false", "true", "true", "true"], "Passing payload layers or failed envelope were lost")
    else:
        expect(validity(root) == "partial", "Interrupted run no longer reports limited coverage")
        reports = root.findall("x:report", NS)
        expect([validity(item) for item in reports] == ["false", "undetermined"],
               "Failed and skipped layers were conflated")
        expect(root.findtext(".//o:executionException/o:exceptionStackTrace", namespaces=NS) ==
               native.findtext("result/item/exception/stackTrace"), "Diagnostic stack text changed")


def verify_mustang_pdf_tool_hint(native, root):
    hint_path = ".//o:checkScope[@name='pdf']/o:checkEvidence/o:pdfGenerationToolHint"
    expected = native.findtext("pdf/info/signature")
    expect(root.findtext(hint_path, namespaces=NS) == expected, "Mustang PDF generation tool hint changed")
    expect(root.find(".//o:signatureResult", NS) is None, "Mustang PDF generator hint became a signature result")


def verify_mustang(source, profile, case):
    native = ET.fromstring(source)
    root = ET.fromstring(profile)
    verify_mustang_pdf_tool_hint(native, root)
    expect(all("mustang" not in node.tag.rsplit("}", 1)[-1].casefold() for node in root.iter()),
           "Producer names belong in metadata values, never in report element names")
    run = root.find(".//o:runEvidence", NS)
    expect(all(run.get(name) == value for name, value in native.attrib.items()),
           "Mustang run fields changed")
    expect(run.get("sourceStatus") == native.find("summary").get("status"),
           "Mustang source outcome changed")
    expected_scopes = {name for name in ("pdf", "xml") if native.find(name) is not None}
    if native.find("messages") is not None:
        expected_scopes.add("run")
    reports = root.findall("x:report", NS)
    scopes = {}
    for report in reports:
        scope = report.find(".//o:checkScope", NS)
        name = scope.attrib["name"]
        expect(name not in scopes, "Duplicate Mustang scope")
        scopes[name] = report
        section = native if name == "run" else native.find(name)
        expect(scope.get("sourceStatus") == section.find("summary").attrib["status"],
               "Mustang scoped producer status changed")
        native_info = section.find("info")
        if native_info is not None:
            mapped_info = scope.find("o:checkEvidence", NS)
            verify_duration_scope(mapped_info, "run" if name == "run" else "check", "unit-attribute")
            expect(fields(native_info, mapping=CHECK_EVIDENCE_NAMES) == fields(mapped_info), "Mustang info changed")
            for original, mapped in zip(native_info.findall("duration"), mapped_info.findall(DURATION), strict=True):
                expect(original.get("unit") == mapped.get("unit"), "Mustang duration unit changed")
        if name == "pdf":
            expect((section.text or "").strip() ==
                   (scope.findtext("o:embeddedReport", namespaces=NS) or ""), "veraPDF text changed")
        expected = section.findall("messages/*")
        actual = report.findall("x:detection", NS)
        for original, mapped in zip(expected, actual, strict=True):
            data = mapped.find(".//o:findingEvidence", NS)
            expect(original.tag == data.get("sourceLevel")
                   and original.text == mapped.findtext("x:message", namespaces=NS)
                   and all(data.get(key) == value for key, value in original.attrib.items()),
                   "Mustang source finding changed")
            expect(mapped.get("code") is None and mapped.get(qualified(XML, "id")) is not None,
                   "Mustang occurrence must have an ID without inventing a structured rule ID")
            expect(mapped.get("severity") == {"notice": "info", "warning": "warning",
                                               "error": "error", "exception": "error"}[original.tag],
                   "Mustang core severity changed")
    expect(set(scopes) == expected_scopes, "Mustang reporting scopes changed")
    if case == "hybrid":
        expect(run.get("sourceStatus") == "valid" and validity(root) == "false",
               "Mustang aggregate claim was conflated with failed carrier")
        expect((validity(scopes["pdf"]), validity(scopes["xml"])) == ("false", "true"),
               "Hybrid scoped conformance changed")
        legacy = scopes["pdf"].find(".//o:pdfGenerationToolHint", NS)
        legacy.tag = qualified(ODAR, "signatureResult")
        restored = ET.fromstring(mustang_native(ET.tostring(root)))
        expect(restored.findtext("pdf/info/signature") == native.findtext("pdf/info/signature"),
               "Legacy ODAR generator hint could not be exported to Mustang XML")
    elif case == "xml":
        expect(validity(root) == "true" and set(scopes) == {"xml"},
               "Standalone XML should have no inferred carrier result")
    else:
        expect(validity(root) == "partial" and "xml" not in scopes
               and run.get("payloadCoverage") == "no-xml-section", "Unreported payload coverage changed")
        expect(scopes["run"].findtext("x:detection/x:message", namespaces=NS) ==
               "XML could not be extracted", "Mustang extraction diagnostic lost")


def verify_mustang_embedded_mrr(source, profile, case):
    native = ET.fromstring(source)
    root = ET.fromstring(profile)
    verify_mustang_pdf_tool_hint(native, root)
    expect(case["document"] == native.get("filename")
           and case["sha256"] == "30b44b5ba1a0b38b8871c9bde2154bb3bdebc7b4a6f43d4579a5d46bf5634957",
           "The Phorm comparison uses a different input PDF")
    scopes = {report.find(".//o:checkScope", NS).get("name"): report
              for report in root.findall("x:report", NS)}
    for scope, status, digest in (("pdf", "invalid", "false"), ("xml", "valid", "true")):
        expect(scopes[scope].find(".//o:checkScope", NS).get("sourceStatus") == status
               and validity(scopes[scope]) == digest, f"Mustang {scope} status changed")
    expect(root.find(".//o:runEvidence", NS).get("sourceStatus") == "valid"
           and validity(root) == "false", "Mustang root assertion or derived digest changed")

    pdf = scopes["pdf"]
    validator = pdf.find("x:metadata/x:validator", NS)
    expect(validator.attrib == {"name": "veraPDF", "version": "1.30.4"}, "Embedded veraPDF version changed")
    target = pdf.find(".//o:conformanceTarget", NS)
    expect(target.get("documentRef") == "input" and target.get("isCompliant") == "false",
           "Embedded veraPDF target changed")
    rule, = target.findall("o:ruleResults/o:rule", NS)
    shared_code = "ISO 19005-3:2012:6.2.4.3:2"
    phorm_code = "VERAPDF-6.2.4.3-2"
    rule_fields = ("specification", "clause", "testNumber")
    expect(":".join(rule.get(field) for field in rule_fields) == shared_code
           and rule.get("failedChecks") == "5", "Embedded veraPDF rule identity or failure count changed")
    raw_paths = [node.text for node in native.findall("pdf/report/jobs/job/validationReport/details/rule/check/context")]
    expect(len(raw_paths) == len(set(raw_paths)) == 5, "Expected five distinct native PDF object paths")

    mustang_findings = []
    for detection in pdf.findall("x:detection", NS):
        check = detection.find("x:supplemental/o:check", NS)
        expect(check.get("ruleRef") == rule.get(qualified(XML, "id")) and check.get("documentRef") == "input",
               "Embedded detection lost its rule or PDF artifact reference")
        location, = detection.findall(".//o:objectLocation", NS)
        mustang_findings.append({
            "code": detection.get("code"), "severity": detection.get("severity"),
            "message": detection.findtext("x:message", namespaces=NS), "location": location.get("path"),
        })
    mustang_run = {
        "validator": "Mustang", "version": native.find("xml/info/validator").get("version"),
        "findings": mustang_findings,
    }
    phorm_run, = [run for run in case["runs"] if run["validator"] == "phorm"]
    for run, expected_code in ((mustang_run, shared_code), (phorm_run, phorm_code)):
        expect({finding["code"] for finding in run["findings"]} == {expected_code},
               f"Unexpected native rule code for {run['validator']}")
        summary = ET.fromstring(summary_report(case, run, "pdf"))
        detection, = summary.findall("x:detection", NS)
        expect(detection.get("code") == shared_code, f"Incorrect shared PDF/A rule for {run['validator']}")
        evidence = detection.findall("x:supplemental/o:findingEvidence", NS)
        mapped_paths = [entry.findtext("o:reportedLocation", namespaces=NS) for entry in evidence]
        expect(Counter(mapped_paths) == Counter(raw_paths), f"PDF object paths differ for {run['validator']}")
        if run is phorm_run:
            expect(all(entry.findtext("o:producerRuleIdentifier", namespaces=NS) == phorm_code
                       for entry in evidence), "Phorm source rule alias was lost")


def verify_additional(fixtures, output, write_pair):
    names = []
    for name, adapter, check in (
        ("phive-xsd", lambda data: layered(data, "phive"),
         lambda source, profile: verify_phive(source, profile, (fixtures / "phive-xsd.json").read_bytes())),
        ("phorm-envelope", lambda data: layered(data, "phorm"),
         lambda source, profile: verify_phorm(source, profile, "envelope")),
        ("phorm-interrupted", lambda data: layered(data, "phorm"),
         lambda source, profile: verify_phorm(source, profile, "interrupted")),
        ("mustang-hybrid", mustang, lambda source, profile: verify_mustang(source, profile, "hybrid")),
        ("mustang-xml", mustang, lambda source, profile: verify_mustang(source, profile, "xml")),
        ("mustang-unavailable-payload", mustang,
         lambda source, profile: verify_mustang(source, profile, "unavailable-payload")),
    ):
        source = (fixtures / f"{name}.xml").read_bytes()
        if name in PHORM_DIGESTS:
            expect(hashlib.sha256(source).hexdigest() == PHORM_DIGESTS[name],
                   f"Upstream fixture changed: {name}")
        rebuilt = write_pair(output, name, adapter(source))
        check(source, rebuilt)
        names.append(name)
        print(f"{name}: XML/JSON match, source assertions verified, digest={validity(ET.fromstring(rebuilt))}")
    name = "mustang-hybrid-embedded-mrr"
    source = (fixtures / f"{name}.xml").read_bytes()
    rebuilt = write_pair(output, name, mustang(source))
    matrix = fixtures / "shared-schematron" / "renderer-matrix.json"
    verify_mustang_embedded_mrr(source, rebuilt, json.loads(matrix.read_bytes())["pdf"])
    names.append(name)
    print(f"{name}: separate statuses, one shared PDF/A rule and all five Phorm object paths verified")
    return names
