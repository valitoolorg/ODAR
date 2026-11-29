"""Generate and verify the ODAR report pairs using a pinned XVRL grammar."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

from adapters import CVR, ODAR, PDF_CONTEXT_FORMAT, VALITOOL, VALITOOL_OUTCOME_SCHEME, XML, XVRL, kosit, qualified, valitool, verapdf
from binding import from_xml, to_json, to_xml
from build_intake_page import verify_decision_batch
from execution import Execution
from finding_evidence import source_finding
from json_schema_report import json_schema_report
from purchase_order import FIXTURE as ORDER_FIXTURE, purchase_order_report
from layered import layered
from location_coverage import CASE as LOCATION_CASE, verify_location_coverage, verify_pdf_location_replays
from render_matrix import verify_matrix
from producer_roundtrips import run_roundtrips
from model_review import verify_model_examples
from report_contract import check_attribute_names, check_catalog, check_element_names
from vocabulary import BATCH_NAMES, CALCULATION_GROUPS, RULE_NAMES, VALITOOL_NAMES
from report_version import REQUIRED_FEATURES_ATTRIBUTE, VERSION_ATTRIBUTE, read_report
from validation_duration import native_duration
from verify_additional import verify_additional

FIXTURES = Path(__file__).resolve().parent / "fixtures"
JING_SHA256 = "ea5e9026244d977e607d8b52212d6871498ece51939f9c49d0e7a77aad91133a"
XVRL_SHA256 = "42d24dbd20a3468943a1f4e90db0bb3887f66ed76d4998a1cd64054917d4c25c"
CVR_DIGESTS = {
    "kosit-completed": "15d71a2f81abff44b138cd144e59fb3fe5b39d58076d35a0d594bdc71ba43732",
    "kosit-cancelled": "fab76e8b04f3f5e44aafc142b0aa2a30956c77fd301f0a8fb7d1c492461c2804",
}
NS = {"x": XVRL, "o": ODAR, "v": VALITOOL, "xml": XML}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(jing, grammar, paths):
    return subprocess.run(
        ["java", "-jar", str(jing), "-c", str(grammar), *map(str, paths)],
        check=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
    )


def digest(root):
    return root.find("x:digest", NS).attrib["valid"]


def core_findings(root):
    """Consumer of core XVRL only, with no knowledge of the profile extensions."""
    return [
        (item.get("severity"), item.get("code"), item.findtext("x:message", namespaces=NS))
        for item in root.findall(".//x:detection", NS)
    ]


def verify_references(root):
    ids = [entry.attrib[qualified(XML, "id")] for entry in root.iter()
           if qualified(XML, "id") in entry.attrib]
    require(len(set(ids)) == len(ids), "Duplicate occurrence or reference identifiers")
    reference_fields = {"ref", "parentRef", "documentRef", "ruleRef", "subjectRefs"}
    for entry in root.iter():
        if entry.tag.startswith(qualified(ODAR, "")):
            for key in entry.attrib.keys() & reference_fields:
                require(all(ref in ids for ref in entry.attrib[key].split()),
                        f"Unresolved {key} on {entry.tag}")


def verify_kosit(source, profile, rebuilt, expected_state, expected_decision, expected_digest):
    require(from_xml(kosit(rebuilt, reverse=True)) == from_xml(source),
            "CVR normalization did not preserve the native element tree")
    root = ET.fromstring(profile)
    require(root.get(qualified(CVR, "status")) == expected_state, "CVR status changed")
    require(digest(root) == expected_digest, "Core CVR validity changed")
    decisions = [item for item in root.findall(".//x:detection", NS)
                 if item.get(qualified(CVR, "decision")) is not None]
    require(len(decisions) == 1 and decisions[0].get(qualified(CVR, "decision")) == expected_decision,
            "CVR recommendation changed")
    require(bool(decisions[0].findtext("x:message", namespaces=NS)), "CVR rationale missing")
    if expected_state == "CANCELLED":
        require(root.get(qualified(CVR, "conformant")) == "false"
                and not root.findall(".//x:schema", NS),
                "Cancellation lost its producer assertion or implies executed rules")
    else:
        require(root.find(".//o:additionalValidator", NS).get("name") == "Saxon",
                "The additional execution engine was lost")


def verify_verapdf(source, profile):
    native = ET.fromstring(source)
    root = ET.fromstring(profile)
    source_job = native.find("jobs/job")
    source_target = source_job.find("validationReport")
    details = source_target.find("details")
    require(digest(root) == "false", "veraPDF conformance changed")
    mapped_target = root.find(".//o:conformanceTarget", NS)
    require(all(mapped_target.get(name) == value for name, value in source_target.attrib.items()),
            "veraPDF target attributes changed")
    require(mapped_target.get("profileName") == "PDF/A-1b validation profile", "Wrong archival target")
    require(mapped_target.find("o:ruleResults", NS).attrib == details.attrib, "veraPDF totals changed")
    for scope, ms, original, mapped in (
        ("target", "650", source_job.find("duration"), mapped_target.find("o:validationDuration", NS)),
        ("batch", "847", native.find("batchSummary/duration"), root.find(".//o:batchSummary/o:validationDuration", NS)),
    ):
        require((original.text, original.attrib) == native_duration(mapped), "veraPDF timing changed")
        require((mapped.text, mapped.get("unit"), mapped.get("scope"), mapped.get("origin"),
                 mapped.get("sourceEncoding"), mapped.get("sourceLexicalValue")) ==
                (ms, "ms", scope, "reported", "elapsed-clock", original.text), "veraPDF normalization changed")
    require([entry.attrib for entry in native.findall("buildInformation/releaseDetails")] ==
            [entry.attrib for entry in root.findall(".//o:producerBuilds/o:build", NS)],
            "veraPDF toolchain metadata changed")
    item = source_job.find("item")
    document = root.find("x:metadata/x:document", NS)
    artifact = root.find(".//o:artifact", NS)
    require(document.get("href") == item.findtext("name") and artifact.get("size") == item.get("size"),
            "veraPDF artifact identity changed")
    source_batch = native.find("batchSummary")
    mapped_batch = root.find(".//o:batchSummary", NS)
    require(source_batch.attrib == mapped_batch.attrib, "veraPDF batch totals changed")
    for name in ("validationReports", "featureReports", "repairReports"):
        native_total = source_batch.find(name)
        mapped_total = mapped_batch.find(f"o:{BATCH_NAMES[name]}", NS)
        native_attrs = native_total.attrib
        require((native_attrs, native_total.text) == (mapped_total.attrib, mapped_total.text),
                f"veraPDF {name} totals changed")
    expected = []
    actual = []
    for item, mapped_rule in zip(details.findall("rule"), root.findall(".//o:ruleResults/o:rule", NS),
                                 strict=True):
        require(all(mapped_rule.get(name) == value for name, value in item.attrib.items()),
                "veraPDF rule identity or totals changed")
        require(all(item.findtext(name) == mapped_rule.findtext("o:" + RULE_NAMES[name], namespaces=NS)
                    for name in ("description", "object", "test")), "veraPDF rule evidence changed")
        code = ":".join(item.attrib[key] for key in ("specification", "clause", "testNumber"))
        for check in item.findall("check"):
            expected.append((code, check.findtext("context"), check.findtext("errorMessage")))
    for item in root.findall("x:detection", NS):
        locations = item.find("x:supplemental/o:locationSet", NS)
        require(locations.attrib == {"format": PDF_CONTEXT_FORMAT, "scope": "occurrence", "origin": "reported"},
                "veraPDF occurrence scope, provenance or unknown coverage changed")
        require(root.find("x:metadata/x:validator", NS).get("name") == "veraPDF", "veraPDF source producer missing")
        path, = locations.findall("o:objectLocation", NS)
        require(qualified(ODAR, "pdf-context") not in item.find("x:location", NS).attrib,
                "PDF path was also written to the legacy binding")
        actual.append((item.get("code"), path.get("path"), item.findtext("x:message", namespaces=NS)))
    require(actual == expected and len(actual) == 4, "veraPDF occurrence data changed")
    require(root.find("x:digest", NS).get("error-count") == str(len(actual)),
            "veraPDF core finding count changed")


def source_scalars(element):
    return [(entry.tag.removeprefix(qualified(VALITOOL, "")), entry.attrib, entry.text)
            for entry in element if not len(entry)]


def profile_scalars(element):
    return [(entry.tag.removeprefix(qualified(ODAR, "")), entry.attrib, entry.text)
            for entry in element if entry.tag.removeprefix(qualified(ODAR, "")) in VALITOOL_NAMES.values()]


def mapped_scalars(source):
    return [(VALITOOL_NAMES[name], attrs, value) for name, attrs, value in source]


def verify_calculation(native, mapped):
    require(native.attrib == mapped.attrib and mapped_scalars(source_scalars(native)) == profile_scalars(mapped),
            "Structured calculation data changed")
    source_branches = [entry for entry in native if len(entry)]
    mapped_branches = [entry for entry in mapped if entry.tag.removeprefix(qualified(ODAR, "")) in CALCULATION_GROUPS.values()]
    require(len(source_branches) == len(mapped_branches), "Calculation branches changed")
    for source, target in zip(source_branches, mapped_branches, strict=True):
        require(CALCULATION_GROUPS[source.tag.removeprefix(qualified(VALITOOL, ""))] ==
                target.tag.removeprefix(qualified(ODAR, "")), "Calculation branch name changed")
        verify_calculation(source, target)


def verify_valitool_source(source, profile):
    native = ET.fromstring(source)
    root = ET.fromstring(profile)
    require(digest(root) == "undetermined", "valitool coverage was inferred")
    source_header = [field for field in source_scalars(native)
                     if field[0] not in {"profileOverride", "originalFileHash", "xmlHash", "exitCode"}]
    mapped_header = (profile_scalars(root.find(".//o:reportMetadataEvidence", NS)) +
                     profile_scalars(root.find(".//o:sourceOutcome", NS)))
    require(sorted(mapped_scalars(source_header), key=lambda row: row[0]) == sorted(mapped_header, key=lambda row: row[0]),
            "valitool report header or producer decision changed")
    code = root.find("x:metadata/x:supplemental/o:primaryValidationOutcomeCode", NS)
    native_code = native.findtext("v:exitCode", namespaces=NS)
    require((code is None if native_code is None else code is not None
             and code.text == native_code and code.attrib == {"scheme": VALITOOL_OUTCOME_SCHEME}),
            "Primary validation outcome code or code list was lost")
    payload_ref = "payload" if root.find(".//o:artifact[@xml:id='payload']", NS) is not None else "input"
    expected_hashes = {(ref, value.strip().lower())
                       for field, ref in (("originalFileHash", "input"), ("xmlHash", payload_ref))
                       if (value := native.findtext(f"v:{field}", namespaces=NS)) and value.strip()}
    records = root.findall("x:metadata/x:supplemental/o:artifactHash", NS)
    require(len(records) == len(expected_hashes)
            and {(record.get("subjectRefs"), record.text) for record in records} == expected_hashes
            and all(record.get("algorithm") == "sha-256" for record in records),
            "valitool hashes were duplicated or assigned to the wrong artifact")
    source_identifiers = native.find("v:documentInfo", NS)
    identifiers = root.find(".//o:identifiers", NS)
    if source_identifiers is None:
        require(identifiers is None, "Invented valitool identifiers")
    else:
        require(mapped_scalars(source_scalars(source_identifiers)) == profile_scalars(identifiers),
                "valitool identifiers changed")
    require(native.findtext("v:profileOverride", namespaces=NS) ==
            root.findtext(".//o:profileSelection/o:appliedProfile", namespaces=NS),
            "Explicitly applied profile changed")
    reports = root.findall("x:report", NS)
    native_scopes = [item for item in native if item.tag.removeprefix(qualified(VALITOOL, "")) in {
        "validationDetailsPDF", "validationDetailsEmbedding", "validationDetailsXML"
    }]
    require(all(digest(report) == "undetermined" for report in reports), "valitool coverage was inferred")
    for expected, report in zip(native_scopes, reports, strict=True):
        scope = report.find(".//o:checkScope", NS)
        require(expected.tag == qualified(VALITOOL, scope.get("name")), "valitool scope order changed")
        require(mapped_scalars(source_scalars(expected)) == profile_scalars(scope), "valitool scope flags changed")
        detections = report.findall("x:detection", NS)
        for native_detail, detection in zip(expected.findall("v:details", NS), detections, strict=True):
            mapped = source_finding(detection)
            require(mapped_scalars(source_scalars(native_detail)) == profile_scalars(mapped),
                    "valitool finding properties changed")
            terms = native_detail.find("v:relatedBTList", NS)
            if terms is not None:
                require(mapped_scalars(source_scalars(terms)) == profile_scalars(mapped.find("o:relatedTerms", NS)),
                        "valitool related business terms changed")
            calculation = native_detail.find("v:calculationData", NS)
            if calculation is not None:
                verify_calculation(calculation, mapped.find("o:calculationData", NS))
    return root


def verify_valitool(source, profile):
    root = verify_valitool_source(source, profile)
    require(("warning", "DEMO-AMOUNT", "The synthetic amount differs from the calculated amount.")
            in core_findings(root), "valitool core severity or message changed")
    require(root.find(".//o:policyAssessmentCode", NS).text == "REJECT",
            "valitool warning and decision must remain distinct")
    require(root.find(".//o:checkScope[@name='validationDetailsEmbedding']", NS).get("subjectRefs")
            == "input payload", "valitool cross-component scope changed")


def verify_valitool_sbdh(source, profile):
    root = verify_valitool_source(source, profile)
    require(root.find(".//o:artifact[@role='sbd-envelope']", NS).get("ref") == "input"
            and root.find(".//o:artifact[@role='sbd-payload']", NS).get("parentRef") == "input",
            "valitool SBD relationship missing")
    findings = {}
    for detection in root.findall(".//x:detection", NS):
        finding = detection.find(".//o:envelopeFinding", NS)
        category = detection.findtext(".//o:producerFindingCategoryCode", namespaces=NS)
        require(finding is not None and finding.get("family") == "sbdh" and category == "6000",
                "valitool SBDH category or source scope lost")
        findings[detection.attrib["code"]] = (finding.get("kind"), finding.get("subjectRefs"),
                                              detection.get("severity"))
    require(findings == {
        "VD-Valitool-171": ("header-schema", "input", "error"),
        "VD-Valitool-172": ("document-id-consistency", "input payload", "warning"),
        "VD-Valitool-173": ("process-id-consistency", "input payload", "warning"),
        "BR-SBDH-1": ("billing-receiver", "input payload", "error"),
        "BR-SBDH-2": ("billing-sender", "input payload", "error"),
    }, "valitool SBDH rules, severity or check targets changed")
    location = root.find(".//x:detection[@code='VD-Valitool-171']/x:location", NS)
    require(location.attrib == {"href": "synthetic-sbd.xml", "line": "5", "column": "12"},
            "valitool SBDH source position changed")
    native = ET.fromstring(source)
    scope = native.find("v:validationDetailsXML", NS)
    first, *others = scope.findall("v:details", NS)
    for item in others:
        scope.remove(item)
    first.find("v:errorCode", NS).text = "DEMO-TRANSPORT"
    generic = ET.fromstring(valitool(ET.tostring(native)))
    generic_finding = generic.find(".//o:envelopeFinding", NS)
    require(generic_finding.attrib == {"kind": "transport-envelope"}
            and generic.find(".//o:artifact[@role='sbd-envelope']", NS) is None,
            "Generic envelope category was treated as an SBDH identifier")


def verify_valitool_override(source, profile):
    root = verify_valitool_source(source, profile)
    require(root.findtext(".//o:profileSelection/o:appliedProfile", namespaces=NS)
            == "DE-X-3p0p0-C", "Applied XRechnung profile lost")
    embedding = root.find(".//o:checkScope[@name='validationDetailsEmbedding']", NS)
    require(embedding.findtext("o:detectedProfileIdentifier", namespaces=NS) == "EN-2017-C"
            and embedding.findtext("o:declaredGuidelineIdentifier", namespaces=NS)
            == "urn:cen.eu:en16931:2017", "Explicit selection overwrote the detected profile")
    native = ET.fromstring(source)
    native.find("v:profileOverride", NS).text = "EN-2017-C"
    same_profile = ET.fromstring(valitool(ET.tostring(native)))
    require(same_profile.findtext(".//o:profileSelection/o:appliedProfile", namespaces=NS)
            == "EN-2017-C", "Explicit override equal to the detected profile must stay present")


def write_pair(output, name, xml):
    source_report = read_report(xml)
    check_element_names(source_report)
    data = from_xml(xml)
    encoded_json = to_json(data)
    decoded = json.loads(encoded_json)
    rebuilt = to_xml(decoded)
    require(from_xml(rebuilt) == data and to_json(from_xml(rebuilt)) == encoded_json,
            f"{name}: XML/JSON round trip lost information")
    rebuilt_report = read_report(rebuilt)
    check_element_names(rebuilt_report)
    require(core_findings(source_report) == core_findings(rebuilt_report),
            f"{name}: XVRL-only consumer findings changed")
    verify_references(rebuilt_report)
    (output / f"{name}.xml").write_bytes(xml)
    (output / f"{name}.json").write_text(encoded_json, encoding="utf-8", newline="\n")
    (output / f"{name}.roundtrip.xml").write_bytes(rebuilt)
    return rebuilt


def resolve_pointer(document, pointer):
    if pointer == "":
        return document
    require(pointer.startswith("/"), f"Invalid JSON Pointer: {pointer!r}")
    for token in pointer[1:].split("/"):
        key = token.replace("~1", "/").replace("~0", "~")
        document = document[int(key)] if isinstance(document, list) else document[key]
    return document


def verify_json_schema(fixture_dir, output):
    instance = json.loads((fixture_dir / "config.json").read_bytes())
    schema = json.loads((fixture_dir / "config.schema.json").read_bytes())
    expected_findings = [
        ("required", "", "/allOf/0/required", instance, ["listeners/edge", "deploymentName"]),
        ("enum", "/listeners~1edge/0/tls~0mode",
         "/allOf/0/properties/listeners~1edge/items/properties/tls~0mode/enum", "legacy", ["strict", "off"]),
        ("minimum", "/limits/maxConnections", "/allOf/1/properties/limits/properties/maxConnections/minimum", 0, 1),
    ]
    names = []
    for label, mode, overall, states, digests, count in (
        ("completed", "all-checks", "false", ("completed",) * 3, ("true", "false", "false"), 3),
        ("partial", "fail-fast", "partial", ("completed", "completed", "skipped"),
         ("true", "false", "undetermined"), 2),
    ):
        name = f"json-schema-{label}"
        names.append(name)
        source = (fixture_dir / f"{name}.json").read_bytes()
        native = json.loads(source)
        root = read_report(write_pair(output, name, json_schema_report(source)))
        meta = root.find("x:metadata", NS)
        require(meta.find("x:validator", NS).attrib == native["validator"], f"{name}: producer changed")
        require(meta.find("x:document", NS).get("href") == native["document"], f"{name}: document changed")
        require(meta.find("x:schema", NS).attrib == {
            "href": native["schema"]["href"], "language": "JSON",
            qualified(ODAR, "dialect"): schema["$schema"],
        } and native["schema"]["dialect"] == schema["$schema"], f"{name}: schema identity changed")
        require(meta.find("x:supplemental/o:executionCoverage", NS).attrib == {
            "mode": mode, "state": label,
        } and (native["mode"], native["state"]) == (mode, label), f"{name}: execution state changed")
        require(digest(root) == overall and (native.get("valid") is False if label == "completed"
                else "valid" not in native), f"{name}: aggregate outcome changed")

        reports = root.findall("x:report", NS)
        require(len(reports) == len(native["checks"]) == 3, f"{name}: scope count changed")
        observed = []
        for order, (report, source_check, schema_path, state, validity) in enumerate(
            zip(reports, native["checks"], ("", "/allOf/0", "/allOf/1"), states, digests), 1
        ):
            scope = report.find("x:metadata/x:supplemental/o:check", NS)
            coverage = {"instancePointer": "", "schemaPointer": schema_path, "state": state}
            execution = Execution.from_attributes(scope.attrib)
            outcome = {"true": "passed", "false": "failed", "undetermined": None}[validity]
            reason = "previous-check-failed" if state == "skipped" else None
            require(execution == Execution(state, outcome, reason)
                    and scope.attrib == {"kind": "json-schema", "order": str(order), "subjectRefs": "input",
                                         **coverage, **execution.attributes()}
                    and all(source_check[key] == value for key, value in coverage.items()),
                    f"{name}: coverage changed in check {order}")
            require(isinstance(resolve_pointer(schema, scope.get("schemaPointer")), dict),
                    f"{name}: check does not point to a subschema")
            require(digest(report) == validity, f"{name}: check {order} outcome changed")
            findings = report.findall("x:detection", NS)
            if state == "skipped":
                require(not findings and {"valid", "findings"}.isdisjoint(source_check),
                        f"{name}: skipped check has a result")
                require(source_check["reason"] == execution.reason, f"{name}: skip reason changed")
                continue
            require(source_check["valid"] is (validity == "true") and
                    len(findings) == len(source_check["findings"]), f"{name}: check {order} findings changed")
            for detection, source_finding in zip(findings, source_check["findings"]):
                location = detection.find("x:location", NS)
                keyword = detection.find("x:supplemental/o:ruleLocation", NS)
                instance_path, keyword_path = location.attrib["jsonpointer"], keyword.attrib["pointer"]
                code = detection.attrib["code"]
                require(detection.attrib["severity"] == "error"
                        and location.attrib["href"] == native["document"]
                        and keyword.attrib["href"] == native["schema"]["href"]
                        and keyword.attrib["kind"] == "json-pointer"
                        and detection.findtext("x:message", namespaces=NS) == source_finding["message"]
                        and (code, instance_path, keyword_path) == (
                            source_finding["keyword"], source_finding["instancePointer"], source_finding["schemaPointer"]
                        ), f"{name}: finding evidence changed")
                observed.append((code, instance_path, keyword_path, resolve_pointer(instance, instance_path),
                                 resolve_pointer(schema, keyword_path)))
        require(observed == expected_findings[:count], f"{name}: incorrect JSON Pointer targets")
        print(f"{name}: XML/JSON match, {count} findings and 3 scopes verified, digest={overall}")
    return names


def verify_version_gate(xml):
    for version in ("0.1.0", "0.2.0", "0.3.0", "0.4.0", "0.5.0", "0.6.0", "0.7.0", "0.8.0", "0.9.0"):
        legacy = read_report(xml)
        legacy.set(VERSION_ATTRIBUTE, version)
        read_report(ET.tostring(legacy))
    for changes, expected in (
        ({VERSION_ATTRIBUTE: None}, "version is missing"),
        ({VERSION_ATTRIBUTE: "0.11.0"}, "Unsupported ODAR profile version"),
        ({VERSION_ATTRIBUTE: "1.0.0"}, "Unsupported ODAR profile version"),
        ({REQUIRED_FEATURES_ATTRIBUTE: "urn:example:odar:future-feature"}, "Unsupported required ODAR features"),
    ):
        root = read_report(xml)
        for attribute, value in changes.items():
            if value is None:
                root.attrib.pop(attribute)
            else:
                root.set(attribute, value)
        incompatible = ET.tostring(root)
        # Structural conversion can carry a future report without evaluating its meaning.
        transferred = to_xml(json.loads(to_json(from_xml(incompatible))))
        try:
            read_report(transferred)
        except ValueError as error:
            require(expected in str(error), "Unexpected version gate diagnostic")
        else:
            raise ValueError("The pilot accepted an unsupported profile for interpretation")
    root = read_report(xml)
    metadata = root.find("x:metadata", NS)
    supplemental = ET.SubElement(metadata, qualified(XVRL, "supplemental"))
    ET.SubElement(supplemental, qualified("urn:example:odar:optional", "extra")).text = "Keep this data"
    future = from_xml(ET.tostring(root))
    transferred = to_xml(json.loads(to_json(future)))
    read_report(transferred)
    require(from_xml(transferred) == future, "Optional foreign data did not survive the round trip")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jing", required=True, type=Path)
    parser.add_argument("--xvrl", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    attributes = check_catalog(FIXTURES.parent.parent / "docs" / "model.md")
    for path, digest_value in ((args.jing, JING_SHA256), (args.xvrl, XVRL_SHA256)):
        require(hashlib.sha256(path.read_bytes()).hexdigest() == digest_value,
                f"Unexpected SHA-256 for {path.name}")
    args.output.mkdir(parents=True, exist_ok=True)

    completed = FIXTURES / "kosit-completed.xml"
    rejected = validate(args.jing, args.xvrl, [completed])
    require(rejected.returncode == 1 and 'element "validator" not allowed here' in rejected.stdout,
            f"Unexpected raw completed CVR validation: {rejected.stdout}")
    cancelled = FIXTURES / "kosit-cancelled.xml"
    accepted = validate(args.jing, args.xvrl, [cancelled])
    require(accepted.returncode == 0, f"Unexpected raw cancelled CVR validation: {accepted.stdout}")
    for fixture, state, decision, expected in (
        (completed, "COMPLETED", "ACCEPT", "true"), (cancelled, "CANCELLED", "REJECT", "partial")
    ):
        original = fixture.read_bytes()
        require(hashlib.sha256(original).hexdigest() == CVR_DIGESTS[fixture.stem],
                f"Upstream fixture changed: {fixture.name}")
        profile = kosit(original)
        if fixture == completed:
            verify_version_gate(profile)
        rebuilt = write_pair(args.output, fixture.stem, profile)
        verify_kosit(original, profile, rebuilt, state, decision, expected)
        print(f"{fixture.stem}: XML/JSON match, CVR reversible, digest={expected}, recommendation={decision}")
    for name, label, adapter, verify in (
        ("verapdf-archival", "verapdf-archival", verapdf, verify_verapdf),
        ("valitool-report", "valitool report", valitool, verify_valitool),
        ("valitool-sbdh", "valitool report (SBDH)", valitool, verify_valitool_sbdh),
        ("valitool-override", "valitool report (profile override)", valitool, verify_valitool_override),
    ):
        original = (FIXTURES / f"{name}.xml").read_bytes()
        profile = adapter(original)
        rebuilt = write_pair(args.output, name, profile)
        verify(original, rebuilt)
        print(f"{label}: XML/JSON match, source assertions verified, digest={digest(ET.fromstring(rebuilt))}")

    names = ["kosit-completed", "kosit-cancelled", "verapdf-archival", "valitool-report",
             "valitool-sbdh", "valitool-override"]
    source = (FIXTURES / f"{LOCATION_CASE}.xml").read_bytes()
    location_report = write_pair(args.output, LOCATION_CASE, valitool(source))
    verify_location_coverage(source, location_report)
    names.append(LOCATION_CASE)
    print(f"{LOCATION_CASE}: XML/JSON retained 120 failed checks, 100 paths and incomplete coverage")
    names.extend(verify_additional(FIXTURES, args.output, write_pair))
    pdf = (FIXTURES / "three-way/phorm-pdf.xml").read_bytes()
    mapped = read_report(write_pair(args.output, "phorm-pdf", layered(pdf, "phorm")))
    places = mapped.findall(".//x:detection/x:supplemental/o:locationSet", NS)
    expected = [path.text for path in ET.fromstring(pdf).findall("result/item/errorFieldName")]
    require([place.find("o:objectLocation", NS).get("path") for place in places] == expected and len(places) == 5,
            "phorm native PDF paths changed")
    require(all(place.attrib == {"format": PDF_CONTEXT_FORMAT, "scope": "occurrence", "origin": "reported"}
                for place in places), "phorm PDF provenance or absent counts and coverage changed")
    names.append("phorm-pdf")
    names.extend(verify_json_schema(FIXTURES / "json-schema", args.output))
    order = (FIXTURES / ORDER_FIXTURE).read_bytes()
    order_report = read_report(write_pair(args.output, "purchase-order", purchase_order_report(order)))
    finding, = order_report.findall("x:detection", NS)
    location = finding.find("x:location", NS)
    check = order_report.find("x:metadata/x:supplemental/o:check", NS)
    document = order_report.find("x:metadata/x:document", NS)
    order_digest = order_report.find("x:digest", NS)
    artifact = order_report.find("x:metadata/x:supplemental/o:artifactHash", NS)
    require(artifact.get("algorithm") == "sha-256" and artifact.get("subjectRefs") == "input"
            and artifact.text == hashlib.sha256(order).hexdigest(), "Purchase order hash changed")
    require(document.get("href") == ORDER_FIXTURE and location.get("href") == ORDER_FIXTURE
            and check.get("subjectRefs") == "input", "Purchase order document reference changed")
    rule, = order_report.findall("x:metadata/x:supplemental/o:ruleResults/o:rule", NS)
    require(check.get("ruleRef") == rule.get(qualified(XML, "id")) == "PO-LINE-AMOUNT"
            and check.get("kind") == "business-rule" and check.get("state") == "completed"
            and check.get("outcome") == "failed" and order_digest.get("valid") == "false",
            "Purchase order execution or technical outcome changed")
    require(finding.get("code") == "PO-LINE-AMOUNT" and finding.get("severity") == "error"
            and location.get("xpath") == "/Order/Line[2]/LineAmount"
            and "13.50 EUR" in finding.findtext("x:message", namespaces=NS),
            "Purchase order rule or location changed")
    corrected = read_report(purchase_order_report(order.replace(b">12.00<", b">13.50<")))
    require(corrected.find("x:digest", NS).get("valid") == "true"
            and not corrected.findall("x:detection", NS), "Corrected order was not accepted by the rule")
    names.append("purchase-order")
    print("XML purchase order: check, rule, XPath and document evidence survived the round trip.")

    batch_xml, _, batch_rows = verify_decision_batch(FIXTURES)
    write_pair(args.output, "batch-intake", batch_xml)
    names.append("batch-intake")
    print(f"Batch XML and JSON agree on {len(batch_rows)} document references, dispositions and reasons.")
    for kind, (_, _, reports) in verify_matrix(FIXTURES / "shared-schematron").items():
        for tool, report in reports.items():
            name = f"renderer-{kind}-{tool.lower()}"
            write_pair(args.output, name, report)
            names.append(name)
        print(f"renderer-{kind}: identical common rule rows from {len(reports)} report runs")
    outputs = [args.output / f"{name}{suffix}.xml"
               for name in names
               for suffix in ("", ".roundtrip")]
    for profile in outputs:
        check_attribute_names(read_report(profile.read_bytes()), attributes)
    checked = validate(args.jing, args.xvrl, outputs)
    require(checked.returncode == 0, f"Generated XVRL validation failed:\n{checked.stdout}")
    print(f"Pinned upstream XVRL grammar accepted all {len(outputs)} generated XML files.")
    print("The semantic catalogue covers the ODAR vocabulary and all emitted shared attributes.")
    print("Version gate rejected missing versions, unsupported versions and unknown required features.")
    print("Optional foreign data survived XML/JSON conversion.")
    native_cases = run_roundtrips(FIXTURES, args.output)
    verify_model_examples(FIXTURES)
    pdf_cases = verify_pdf_location_replays(FIXTURES)
    print(f"PDF object evidence survived {pdf_cases} valitool location-block replays and legacy veraPDF export.")
    print(f"Native re-export and ODAR reimport agreed for all {len(native_cases)} peer cases.")


if __name__ == "__main__":
    main()
