"""A scoped cross-validator import and native report projection for the pilot."""

from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256, sha512
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from adapters import CVR, ODAR, VALITOOL, XML, XVRL, artifact_hash, od, qualified, report_bytes, xv
from execution import Execution, coverage_digest
from model_catalog import index_bindings, read_catalog
from projection_target import target_integer, valid_target_value
from report_version import read_report
from vocabulary import VALITOOL_NAMES


TARGET = VALITOOL
UBL = "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
ROOT_LOCATION = f"/Q{{{UBL}}}Invoice[1]"
RULE = "BR-DE-15"
RULESET = "https://github.com/itplr-kosit/xrechnung-schematron/releases/tag/v2.6.0"
SCHEMA = "schematron/ubl/XRechnung-UBL-validation.sch"
SCHEMA_SHA256 = "e143facbe9e6a39cc89d68de0576e81806f21a64830b102250c706a524f35ee6"
NS = {"x": XVRL, "o": ODAR, "v": TARGET, "cvr": CVR}
HEADER = ("documentNumber", "documentDateTime", "documentSeller", "documentSellerCountry",
          "checkMode", "languageCode", "disclaimer", "exitCode")
EMBEDDING = ("guidelineFromXML", "versionFromXML", "versionCode", "documentTypeFromXML", "variantFromXML")
CLASSIFICATION = ("errorCategory", "errorNumber", "errorProfile")


@dataclass(frozen=True)
class CheckResult:
    document_sha256: str
    ruleset: str
    phase: str
    rule: str
    location: str
    severity: str
    outcome: str


@dataclass(frozen=True)
class CheckExecution:
    ruleset: str
    phase: str
    state: str
    reason: str
    diagnostic: str

    def execution(self):
        return Execution(self.state, reason=self.reason)


@dataclass(frozen=True)
class Report:
    result: CheckResult
    filename: str
    producer: str
    producer_version: str
    timestamp: str
    message: str
    additional_checks: tuple[CheckExecution, ...] = ()


def write_coverage(parent, checks):
    coverage = od(parent, "executionCoverage", {"state": "partial"})
    for check in checks:
        od(coverage, "checkExecution", {
            "ruleset": check.ruleset, "phase": check.phase, **check.execution().attributes(),
        }, text=check.diagnostic)


def read_coverage(coverage):
    if coverage is None:
        return ()
    checks = tuple(CheckExecution(node.attrib["ruleset"], node.attrib["phase"], node.attrib["state"],
                                  node.attrib["reason"], node.text)
                   for node in coverage.findall("o:checkExecution", NS))
    if coverage.get("state") != "partial" or tuple((check.state, check.reason) for check in checks) != (
        ("error", "rule-engine-error"), ("skipped", "previous-execution-failed"),
    ) or any(not check.diagnostic for check in checks):
        raise ValueError("Incomplete or unsupported partial execution evidence")
    return checks


def kosit_additional_checks(stages):
    error, skipped = stages
    error_finding, = error.findall("x:detection[@code='rule-engine-error']", NS)
    skipped_marker, = skipped.findall("x:detection", NS)
    if (error.find("x:digest", NS).get("valid"), skipped.find("x:digest", NS).get("valid")) != ("false", "true"):
        raise ValueError("Unexpected KoSIT digests for the interrupted rulesets")
    checks = []
    for stage, finding, state, reason in (
        (error, error_finding, "error", "rule-engine-error"),
        (skipped, skipped_marker, "skipped", "previous-execution-failed"),
    ):
        schema, = stage.findall("x:metadata/x:schema", NS)
        ruleset = schema.attrib["href"]
        diagnostic = finding.findtext("x:message", namespaces=NS)
        if state == "skipped" and (
            finding.get("severity") is not None or finding.get("code") is not None
            or diagnostic != f"Rule set '{ruleset}' skipped (reason: {reason})"
        ):
            raise ValueError("Missing KoSIT marker for a skipped ruleset")
        checks.append(CheckExecution(ruleset, schema.attrib[qualified(CVR, "phase")], state, reason, diagnostic))
    return tuple(checks)


def kosit_report(source, document):
    root = ET.fromstring(source)
    status = root.get(qualified(CVR, "status"))
    if root.tag != qualified(XVRL, "reports") or status not in {"COMPLETED", "CANCELLED"}:
        raise ValueError("Expected a KoSIT CVR")
    parse_stage, = [
        entry for entry in root.findall("x:report", NS)
        if entry.find("x:metadata/x:creator[@name='parse-document']", NS) is not None
    ]
    native_hash = parse_stage.find("x:detection/x:context/cvr:hash", NS)
    fingerprints = {"SHA-512": sha512(document).hexdigest(), "SHA-256": sha256(document).hexdigest()}
    algorithm = native_hash.get(qualified(CVR, "algorithm")) if native_hash is not None else None
    if algorithm not in fingerprints or fingerprints[algorithm] != native_hash.text:
        raise ValueError("KoSIT CVR represents different document bytes")
    return _kosit_scoped_report(root, status, fingerprints["SHA-256"])


def decode_kosit_projection(source):
    """Read the shared rule directly from the reimported CVR's ODAR tree."""
    root = read_report(source)
    status = root.get(qualified(CVR, "status"))
    if (root.tag != qualified(XVRL, "reports") or status != "COMPLETED"
            or root.find("x:metadata/x:supplemental[@role='odar-projection']", NS) is None):
        raise ValueError("Expected the scoped KoSIT CVR projection")
    parsed, = [entry for entry in root.findall("x:report", NS)
               if entry.find("x:metadata/x:creator[@name='parse-document']", NS) is not None]
    digest = parsed.findtext("x:detection/x:context/o:artifactHash[@algorithm='SHA-256']", namespaces=NS)
    if not re.fullmatch(r"[0-9a-f]{64}", digest or ""):
        raise ValueError("The KoSIT projection is missing the SHA-256 input fingerprint")
    return _kosit_scoped_report(root, status, digest)


def _kosit_scoped_report(root, status, document_sha256):
    meta = root.find("x:metadata", NS)
    reports = [
        entry for entry in root.findall("x:report", NS)
        if entry.find("x:metadata/x:creator[@name='apply-rules']", NS) is not None
    ]
    stage, *remaining = reports
    if stage.find(f"x:metadata/x:schema[@href='{SCHEMA}']", NS) is None:
        raise ValueError("Expected the mapped XRechnung ruleset to run first")
    if status == "CANCELLED":
        additional_checks = kosit_additional_checks(remaining)
    elif remaining:
        raise ValueError("Unexpected extra rulesets in the completed fixture")
    else:
        additional_checks = ()
    schema = stage.find("x:metadata/x:schema", NS)
    phase = schema.get(qualified(CVR, "phase"))
    finding, = stage.findall(f"x:detection[@code='{RULE}']", NS)
    location = finding.find("x:context/x:location", NS).get("xpath")
    if (phase, location, finding.get("severity")) != ("#ALL", ROOT_LOCATION, "error"):
        raise ValueError("KoSIT finding is outside the tested rule mapping")
    return Report(CheckResult(document_sha256, RULESET, phase, RULE, location, "error", "failed"),
                  meta.find("x:document", NS).attrib["href"], meta.find("x:validator", NS).attrib["name"],
                  meta.find("x:validator", NS).attrib["version"], meta.findtext("x:timestamp", namespaces=NS),
                  finding.findtext("x:message", namespaces=NS), additional_checks)


def valitool_report(source):
    root = ET.fromstring(source)
    if root.tag != qualified(TARGET, "validationReport"):
        raise ValueError("Unexpected valitool report contract")
    if root.findtext("v:validationDetailsEmbedding/v:versionCode", namespaces=NS) != "DE-X-3p0p0-UI":
        raise ValueError("Expected the mapped XRechnung UBL profile")
    finding, = [entry for entry in root.findall("v:validationDetailsXML/v:details", NS)
                if entry.findtext("v:errorCode", namespaces=NS) == RULE]
    if (finding.findtext("v:xPath", namespaces=NS), finding.findtext("v:errorType", namespaces=NS)) != ("/Invoice", "2"):
        raise ValueError("valitool finding is outside the tested rule mapping")
    # In this profile the native unprefixed /Invoice identifies the UBL document element.
    result = CheckResult(root.findtext("v:xmlHash", namespaces=NS), RULESET, "#ALL", RULE,
                         ROOT_LOCATION, "error", "failed")
    origin = root.find("v:extension/o:reportProjection", NS)
    additional_checks = ()
    if origin is not None:
        additional_checks = read_coverage(origin.find("o:executionCoverage", NS))
        if (origin.get("coverage") == "partial") != bool(additional_checks):
            raise ValueError("Partial projection is missing its execution evidence")
    if origin is None:
        producer = "valitool"
        version = root.findtext("v:checkerVersionXML", namespaces=NS)
    else:
        producer, version = origin.attrib["sourceProducer"], origin.attrib["sourceVersion"]
    return Report(result, root.findtext("v:fileName", namespaces=NS), producer, version,
                  root.findtext("v:checkDateTime", namespaces=NS),
                  finding.findtext("v:errorDescription", namespaces=NS), additional_checks)


def encode_odar(report):
    result = report.result
    root = ET.Element(qualified(XVRL, "report"))
    metadata = xv(root, "metadata")
    xv(metadata, "timestamp", text=report.timestamp)
    xv(metadata, "validator", {"name": report.producer, "version": report.producer_version})
    xv(metadata, "document", {"href": report.filename, qualified(XML, "id"): "input"})
    xv(metadata, "schema", {"href": result.ruleset, "language": "Schematron",
                            qualified(ODAR, "phase"): result.phase})
    supplemental = xv(metadata, "supplemental")
    artifact_hash(supplemental, "input", "sha-256", result.document_sha256, "verified")
    od(supplemental, "check", {"kind": "schematron", "state": "completed",
                               "coverage": "single-rule", "outcome": result.outcome})
    if report.additional_checks:
        write_coverage(supplemental, report.additional_checks)
    detection = xv(root, "detection", {"code": result.rule, "severity": result.severity})
    xv(detection, "location", {"xpath": result.location})
    xv(detection, "message", text=report.message)
    xv(root, "digest", {"valid": coverage_digest([
        Execution("completed", result.outcome), *(check.execution() for check in report.additional_checks)
    ])})
    return report_bytes(root)


def decode_odar(source):
    root = read_report(source)
    meta = root.find("x:metadata", NS)
    document, schema = meta.find("x:document", NS), meta.find("x:schema", NS)
    validator = meta.find("x:validator", NS)
    check = meta.find("x:supplemental/o:check", NS)
    finding, = root.findall("x:detection", NS)
    additional_checks = read_coverage(meta.find("x:supplemental/o:executionCoverage", NS))
    execution = Execution.from_attributes(check.attrib)
    expected_digest = coverage_digest([execution, *(entry.execution() for entry in additional_checks)])
    if check.attrib != {"kind": "schematron", "state": "completed",
                        "coverage": "single-rule", "outcome": "failed"} or root.find("x:digest", NS).get("valid") != expected_digest:
        raise ValueError("Unexpected scope or digest for the mapped check")
    hash_value = meta.findtext("x:supplemental/o:artifactHash[@subjectRefs='input']", namespaces=NS)
    if hash_value is None:
        hash_value = document.attrib[qualified(ODAR, "sha256")]
    result = CheckResult(hash_value, schema.attrib["href"],
                         schema.attrib[qualified(ODAR, "phase")], finding.attrib["code"],
                         finding.find("x:location", NS).attrib["xpath"], finding.attrib["severity"],
                         check.attrib["outcome"])
    return Report(result, document.attrib["href"], validator.attrib["name"], validator.attrib["version"],
                  meta.findtext("x:timestamp", namespaces=NS), finding.findtext("x:message", namespaces=NS),
                  additional_checks)


@lru_cache(maxsize=1)
def projection_bindings():
    return index_bindings(read_catalog(Path(__file__).resolve().parents[1] / "docs" / "model.md"))


def projection_issue(code, path, binding):
    term = projection_bindings()[binding]
    return {"code": code, "path": f"/validationReport/{path}", "modelId": term.identifier}


def projection_conflict(path, binding, reason, *evidence_bindings):
    issue = projection_issue("conflicting-target-value", path, binding)
    return {**issue, "reason": reason,
            "relatedModelIds": [projection_bindings()[binding].identifier for binding in evidence_bindings]}


def project_valitool(report, context=None, *, allow_coverage_extension=False):
    """Return a scoped target XML report or structured projection discrepancies."""
    result = report.result
    if (result.ruleset, result.phase, result.rule, result.location, result.severity, result.outcome) != (
        RULESET, "#ALL", RULE, ROOT_LOCATION, "error", "failed"
    ):
        raise ValueError("No target projection for this ODAR result")

    context = context or {}
    if context and (context.get("contract"), context.get("mappingVersion"), context.get("documentSha256")) != (
        TARGET, "1", result.document_sha256
    ):
        raise ValueError("Target mapping or document does not match the ODAR report")
    header, embedding, rule = (context.get(key, {}) for key in ("header", "embedding", "rule"))
    if rule and rule.get("id") != result.rule:
        raise ValueError("Target classification does not match the ODAR rule")
    source_bindings = {
        "exitCode": "odar:primaryValidationOutcomeCode",
        "fileName": "xvrl:document/@href",
        "checkDateTime": "xvrl:timestamp",
        "errorDescription": "xvrl:message",
    }
    issues = []
    for prefix, names, values in (
        ("", HEADER, header),
        ("validationDetailsEmbedding/", EMBEDDING, embedding),
        ("validationDetailsXML/details/", CLASSIFICATION, rule),
    ):
        for name in names:
            value = values.get(name)
            if value is None:
                code = "missing-required-field"
            elif not valid_target_value(name, value):
                code = "invalid-target-value"
            else:
                continue
            binding = source_bindings.get(name) or f"odar:{VALITOOL_NAMES[name]}"
            issues.append(projection_issue(code, prefix + name, binding))

    for path, value in (
        ("fileName", report.filename), ("checkDateTime", report.timestamp),
        ("checkerVersionXML", report.producer and report.producer_version),
        ("validationDetailsXML/details/errorDescription", report.message),
    ):
        if not value:
            name = path.rsplit("/", 1)[-1]
            binding = source_bindings.get(name) or f"odar:{VALITOOL_NAMES[name]}"
            issues.append(projection_issue("missing-required-field", path, binding))

    # The scoped projection represents a failed XML Schematron assertion.
    exit_code = header.get("exitCode")
    if isinstance(exit_code, str) and target_integer(exit_code) == 0:
        issues.append(projection_conflict(
            "exitCode", source_bindings["exitCode"],
            f"SUCCESS (0) contradicts the failed Schematron rule {result.rule}.",
            "odar:check/@outcome", "xvrl:detection", "xvrl:detection/@code",
        ))
    if header.get("checkMode") == "PDF_ONLY":
        issues.append(projection_conflict(
            "checkMode", "odar:validationMode",
            f"PDF_ONLY conflicts with the XML Schematron check for {result.rule}.",
            "odar:check", "odar:check/@kind",
        ))

    if report.additional_checks and not allow_coverage_extension:
        issues.append(projection_issue("target-coverage-extension-required", "extension",
                                       "odar:executionCoverage"))
    if issues:
        return None, issues

    def element(parent, name, text=None):
        node = ET.SubElement(parent, qualified(TARGET, name))
        node.text = text
        return node

    root = ET.Element(qualified(TARGET, "validationReport"))
    for name, value in (
        ("fileName", report.filename), ("xmlHash", result.document_sha256),
        *((name, header[name]) for name in HEADER[:4]),
        ("checkDateTime", report.timestamp), ("checkMode", header["checkMode"]),
        ("languageCode", header["languageCode"]),
        ("checkerVersionXML", f"{report.producer} {report.producer_version} (ODAR projection)"),
        ("disclaimer", header["disclaimer"]), ("isValid", "false"), ("exitCode", header["exitCode"]),
    ):
        element(root, name, value)
    projection = od(element(root, "extension"), "reportProjection", {
        "sourceProducer": report.producer, "sourceVersion": report.producer_version,
        "scope": "single-rule", "rule": result.rule, "mappingVersion": context["mappingVersion"],
    })

    if report.additional_checks:
        projection.set("coverage", "partial")
        write_coverage(projection, report.additional_checks)

    container = element(root, "validationDetailsEmbedding")
    for name in EMBEDDING:
        element(container, name, embedding[name])
    xml = element(root, "validationDetailsXML")
    element(xml, "isValidBusinessRules", "false")
    finding = element(xml, "details")
    for name, value in (
        ("errorType", "2"), ("errorCategory", rule["errorCategory"]),
        ("errorDescription", report.message), ("errorNumber", rule["errorNumber"]),
        ("errorCode", result.rule), ("errorProfile", rule["errorProfile"]), ("xPath", "/Invoice"),
    ):
        element(finding, name, value)
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True), []
