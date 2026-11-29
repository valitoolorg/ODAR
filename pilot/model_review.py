"""Evidence and proposals for consolidating overlapping ODAR properties."""

from hashlib import sha256
import json
from xml.etree import ElementTree as ET

from adapters import report_bytes, valitool
from binding import from_xml, to_json, to_xml
from finding_evidence import consolidate_finding, source_finding
from layered import layered
from mustang import mustang
from native_roundtrip import layered_native
from report_version import VERSION_ATTRIBUTE, read_report
from validation_duration import DURATION, record_duration
from shared_schematron import NS

REVIEW = (
    ("Consolidated", "Finding text",
     "Equivalent native wording now uses the shared message once. A source position preserves provenance and "
     "native order. A generated summary or different engine message remains independent.",
     ("BT-ODAR-187", "BT-ODAR-216", "BT-ODAR-258", "BT-ODAR-217")),
    ("Consolidated", "Rule identifiers",
     "Equivalent native identifiers now use the shared identifier once within the same finding and ruleset. "
     "An explicit producer alias, a different scheme or an absent source identifier remains distinct.",
     ("BT-ODAR-185", "BT-ODAR-214", "BT-ODAR-259", "BT-ODAR-77")),
    ("Consolidated", "Validation duration",
     "One property represents elapsed validation time per run, check, target or batch. Identical observations "
     "for the same owner are stored once. Different values, units, scopes and source evidence survive XML/JSON "
     "transport. For example, veraPDF retains 650 ms for its target and 847 ms for the batch and restores both "
     "original clock values. Service invocation and HTTP timing describe separate intervals.",
     ("BT-ODAR-115", "BT-ODAR-116", "BT-ODAR-117", "BT-ODAR-118", "BT-ODAR-260", "BT-ODAR-261", "BT-ODAR-262", "BT-ODAR-263")),
    ("Consolidated", "PDF object context",
     "Individual occurrences and rule findings use the same typed PDF object path. The original format, "
     "reported origin and scope survive native replay. Failed evaluations and location coverage remain independent. "
     "The incomplete valitool report retains 120 failed evaluations, 100 supplied paths and explicit incomplete coverage.",
     ("BG-ODAR-41", "BT-ODAR-201", "BT-ODAR-204", "BT-ODAR-202", "BT-ODAR-203", "BT-ODAR-264", "BT-ODAR-265")),
    ("Keep both forms when they differ", "XPath and coordinates",
     "The source XPath /Invoice and the namespace-qualified locator carry different lexical values. "
     "One typed locator can carry both forms. Do not replace absent or source sentinel coordinates with inferred positions.",
     ("BT-ODAR-195", "BT-ODAR-227", "BT-ODAR-193", "BT-ODAR-194")),
    ("Keep distinct semantics", "Result, assertion and decision",
     "Mustang reports aggregate valid in the hybrid fixture while its PDF check fails. "
     "Keep technical outcomes, producer assertions and acceptance decisions distinct.",
     ("BT-ODAR-181", "BT-ODAR-40", "BT-ODAR-41", "BT-ODAR-136")),
    ("Keep distinct subjects", "Artifact and representation hashes",
     "The phive serializer's reported XML has different bytes from the original invoice. "
     "Both use the same digest type, scoped to the artifact actually hashed.",
     ("BG-ODAR-17", "BT-ODAR-54", "BT-ODAR-56")),
)


def verify_model_examples(fixtures):
    shared = fixtures / "shared-schematron"
    normalized = read_report(valitool((shared / "valitool-native.xml").read_bytes()))
    findings = normalized.findall(".//x:detection", NS)
    if len(findings) != 5:
        raise ValueError("Expected all five source findings")
    for entry in findings:
        embedded = entry.find("x:supplemental/o:findingEvidence", NS)
        restored = source_finding(entry)
        if (embedded.find("o:producerRuleIdentifier", NS) is not None
                or embedded.find("o:producerFindingMessage", NS) is not None
                or {key for key in embedded.attrib} != {"sourceMessagePosition", "sourceRuleIdentifierPosition"}
                or restored.findtext("o:producerFindingMessage", namespaces=NS) != entry.findtext("x:message", namespaces=NS)
                or restored.findtext("o:producerRuleIdentifier", namespaces=NS) != entry.get("code")):
            raise ValueError("Expected exactly one shared value with restorable source provenance")
    verify_distinct_source_values(fixtures)
    verify_duration_examples(fixtures)
    if findings[0].find("x:location", NS).get("xpath") == findings[0].findtext(".//o:reportedXPath", namespaces=NS):
        raise ValueError("Expected the source and normalized XPath to remain distinguishable")

    hybrid = read_report(mustang((fixtures / "mustang-hybrid.xml").read_bytes()))
    if (hybrid.find(".//o:runEvidence", NS).get("sourceStatus") != "valid"
            or hybrid.find("x:report/x:digest", NS).get("valid") != "false"):
        raise ValueError("The producer and PDF check outcomes must be tested as distinct facts")

    invoice = (shared / "odar-buyer-reference.xml").read_bytes()
    phive = read_report(layered((fixtures / "three-way/phive-xml.xml").read_bytes(), "phive"))
    digest = phive.find(".//o:artifactHash[@subjectRefs='reported-source']", NS)
    if digest is None or digest.text == sha256(invoice).hexdigest():
        raise ValueError("Expected the reported phive source to have a different fingerprint")


def verify_distinct_source_values(fixtures):
    root = read_report(layered((fixtures / "three-way/phive-xml.xml").read_bytes(), "phive"))
    finding = root.find(".//x:detection[@code='BR-DE-15']", NS)
    supplemental = finding.find("x:supplemental", NS)
    original = source_finding(finding)
    source_name = original.findtext("o:producerRuleIdentifier", namespaces=NS)
    source_message = original.findtext("o:producerFindingMessage", namespaces=NS)
    supplemental.remove(supplemental.find("o:findingEvidence", NS))
    supplemental.append(original)
    consolidate_finding(finding, original)
    if original.find("o:producerRuleIdentifier", NS) is None or original.find("o:producerFindingMessage", NS) is None:
        raise ValueError("Equal spelling alone must not collapse differing scopes or message roles")

    finding.set("code", "NORMALIZED-ALIAS")
    finding.find("x:message", NS).text = "Normalized wording"
    consolidate_finding(finding, original, same_message=True, same_rule=True)
    rebuilt = to_xml(json.loads(to_json(from_xml(report_bytes(root)))))
    imported = read_report(rebuilt)
    selected = imported.find(".//x:detection[@code='NORMALIZED-ALIAS']", NS)
    recorded = source_finding(selected)
    if (recorded.findtext("o:producerRuleIdentifier", namespaces=NS) != source_name
            or recorded.findtext("o:producerFindingMessage", namespaces=NS) != source_message
            or selected.findtext("x:message", namespaces=NS) != "Normalized wording"
            or imported.find("x:metadata/x:validator", NS).get("name") != "phive"):
        raise ValueError("ODAR XML/JSON transport changed a distinct source value or its provenance")
    native = ET.fromstring(layered_native(rebuilt))
    result = native.find(f"result/item[errorID='{source_name}']")
    if result is None or result.findtext("errorText") != source_message:
        raise ValueError("Native phive return replaced original values with normalized ones")



def verify_duration_examples(fixtures):
    native = ET.fromstring((fixtures / "phive-xsd.xml").read_bytes())
    root = read_report(layered(ET.tostring(native), "phive"))
    run = root.find(".//o:runEvidence", NS)
    check = root.find(".//o:check", NS)
    if run.findtext(DURATION) != "123" or check.findtext(DURATION) != "123":
        raise ValueError("Equal phive run and check times must retain their independent scopes")

    duplicate = ET.fromstring("<durationMS>123</durationMS>")
    if record_duration(check, duplicate, "check", "implicit-ms") is not check.find(DURATION):
        raise ValueError("Identical observations were not consolidated")
    record_duration(check, ET.fromstring("<durationMS>124</durationMS>"), "check", "implicit-ms")
    record_duration(check, ET.fromstring('<duration unit="s">123</duration>'), "check", "unit-attribute")
    record_duration(check, ET.fromstring('<duration unit="ms">123</duration>'), "check", "unit-attribute")
    record_duration(check, ET.fromstring('<duration unit="ms" start="100" finish="223">123</duration>'),
                    "check", "unit-attribute")
    record_duration(check, ET.fromstring("<duration>123</duration>"), "check", "unit-attribute")
    transport = to_xml(json.loads(to_json(from_xml(report_bytes(root)))))
    observations = read_report(transport).find(".//o:check", NS).findall(DURATION)
    signature = [(item.text, item.get("unit"), item.get("sourceEncoding"), item.get("start"),
                  item.get("finish"), item.get("scope"), item.get("origin")) for item in observations]
    if signature != [
        ("123", "ms", "implicit-ms", None, None, "check", "reported"),
        ("124", "ms", "implicit-ms", None, None, "check", "reported"),
        ("123", "s", "unit-attribute", None, None, "check", "reported"),
        ("123", "ms", "unit-attribute", None, None, "check", "reported"),
        ("123", "ms", "unit-attribute", "100", "223", "check", "reported"),
        ("123", None, "unit-attribute", None, None, "check", "reported"),
    ]:
        raise ValueError("Distinct elapsed observations or their provenance changed in XML/JSON transport")
    try:
        layered_native(transport)
    except ValueError as error:
        if str(error) != "Multiple duration values for native field durationMS":
            raise
    else:
        raise ValueError("A single-slot native timing field silently discarded measurements")

    legacy = read_report(layered(ET.tostring(native), "phive"))
    legacy.set(VERSION_ATTRIBUTE, "0.7.0")
    for duration in legacy.iter(DURATION):
        duration.tag += "Millis"
        duration.attrib.clear()
    restored = ET.fromstring(layered_native(ET.tostring(legacy)))
    if restored.findtext("durationMS") != "123" or restored.findtext("result/durationMS") != "123":
        raise ValueError("Legacy millisecond fields did not survive native export")

    shared = (fixtures / "shared-schematron/valitool-native.xml").read_bytes()
    if read_report(valitool(shared)).find(f".//{DURATION}") is not None:
        raise ValueError("valitool timestamp was misrepresented as an elapsed duration")
