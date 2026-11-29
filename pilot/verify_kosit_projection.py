"""Verify the valitool to KoSIT CVR projection and its ODAR reimport."""

from hashlib import sha256
import json
from xml.etree import ElementTree as ET

from adapters import CVR, kosit, qualified, valitool
from binding import from_xml
from kosit_projection import SHARED_SEVERITIES, project_kosit
from kosit_roundtrip import FINDING_ROLE, INFO_RULE, LEGACY_SOURCE_ROLE, SELECTED_SOURCE_ROLE, SOURCE_ROLE, project_valitool_from_cvr
from report_version import read_report
from shared_schematron import (
    CLASSIFICATION, EMBEDDING, HEADER, NS, RULE, SCHEMA, decode_kosit_projection, kosit_report,
    project_valitool, valitool_report,
)
from verify import require, validate, write_pair


def evidence(finding, location_path):
    return (
        finding.get("code"), finding.get("severity"),
        [(message.attrib, message.text) for message in finding.findall("x:message", NS)],
        [location.attrib for location in finding.findall(location_path, NS)],
    )


def verify_full_roundtrip(reimported_odar, data, source, expected_gaps, context, schema, output):
    from lxml import etree

    scoped = decode_kosit_projection(reimported_odar)
    require(scoped == kosit_report(source, data), "The ODAR read lost the scoped CVR evidence")
    blocked, gaps = project_valitool(scoped)
    require(blocked is None and gaps == expected_gaps and len(gaps) == 16,
            "The context-free final export lost or invented missing target values")
    (output / "full-roundtrip-discrepancies.json").write_text(
        json.dumps(gaps, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    target, issues = project_valitool(scoped, context)
    require(target is not None and not issues, "Control export with explicit target context failed")
    schema.assertValid(etree.fromstring(target))
    require(valitool_report(target) == scoped, "Control export and reimport lost the shared rule")
    native = ET.fromstring(target)
    finding, = native.findall("v:validationDetailsXML/v:details", NS)
    require(finding.findtext("v:errorCode", namespaces=NS) == scoped.result.rule
            and finding.findtext("v:errorDescription", namespaces=NS) == scoped.message
            and finding.findtext("v:xPath", namespaces=NS) == "/Invoice"
            and finding.find("v:lineNumber", NS) is None and finding.find("v:columnNumber", NS) is None,
            "Control export did not preserve the shared rule or changed the documented location scope")
    require(native.findtext("v:xmlHash", namespaces=NS) == scoped.result.document_sha256
            and native.findtext("v:exitCode", namespaces=NS) == "17",
            "Control export changed the fingerprint or explicit outcome policy")
    (output / "full-roundtrip-valitool-with-context.xml").write_bytes(target)
    print("Final valitool export without target context stopped with exactly 16 linked missing-field diagnoses.")
    print("The separate control passed the valitool XSD and reimported the shared rule with explicit context.")


def verify_carried_roundtrip(odar, document, native, expected_gaps, schema, args):
    from lxml import etree

    target, _ = project_kosit(odar, document, allow_scoped_decision=True, carry_return_evidence=True)
    cvr = args.output / "projected-kosit-cvr-with-evidence.xml"
    cvr.write_bytes(target)
    reimported = write_pair(args.output, "reverse-kosit-with-evidence-odar", kosit(target))
    checked = validate(args.jing, args.xvrl, [cvr, args.output / "reverse-kosit-with-evidence-odar.roundtrip.xml"])
    require(checked.returncode == 0, checked.stdout)
    require(from_xml(kosit(reimported, reverse=True)) == from_xml(target),
            "CVR and ODAR XML/JSON conversion altered the carried evidence")

    result, issues = project_valitool_from_cvr(reimported)
    require(result is not None and not issues, "In-band CVR evidence should satisfy the return export")
    schema.assertValid(etree.fromstring(result))
    original, restored = ET.fromstring(native), ET.fromstring(result)
    for prefix, names in (("", HEADER), ("v:validationDetailsEmbedding/", EMBEDDING),
                          ("v:validationDetailsXML/v:details/", CLASSIFICATION)):
        for name in names:
            if name != "exitCode":
                path = f"{prefix}v:{name}"
                require(restored.findtext(path, namespaces=NS) == original.findtext(path, namespaces=NS),
                        f"The carried valitool value changed at {path}")

    tree = read_report(reimported)
    source = tree.find(f"x:metadata/x:supplemental[@role='{SOURCE_ROLE}']", NS)
    original_outcome = source.find("o:primaryValidationOutcomeCode", NS)
    restored_outcome = restored.find("v:extension/o:reportProjection/o:sourceOutcome/o:primaryValidationOutcomeCode", NS)
    require(original_outcome.text == original.findtext("v:exitCode", namespaces=NS) == restored_outcome.text == "25"
            and original_outcome.attrib == restored_outcome.attrib
            and restored.findtext("v:exitCode", namespaces=NS) == "17",
            "Source outcome or scoped return policy changed")

    scoped = decode_kosit_projection(reimported)
    require(valitool_report(result) == scoped, "The context-free output lost the scoped rule or source provenance")
    ET.indent(original)
    ET.indent(restored)
    returned = restored.findall("v:validationDetailsXML/v:details", NS)
    original_details = original.findall("v:validationDetailsXML/v:details", NS)
    require(len(returned) == len(original_details) == 5 and
            [ET.tostring(item) for item in returned] == [ET.tostring(item) for item in original_details],
            "The final return changed the native finding order, fields or related-term evidence")
    original_info = original.find(f"v:validationDetailsXML/v:details[v:errorCode='{INFO_RULE}']", NS)
    returned_info = restored.find(f"v:validationDetailsXML/v:details[v:errorCode='{INFO_RULE}']", NS)
    require(all(returned_info.findtext(f"v:{name}", namespaces=NS) ==
                original_info.findtext(f"v:{name}", namespaces=NS) for name in CLASSIFICATION),
            "The informational finding lost its native classification")
    require([returned[0].findtext(f"v:{name}", namespaces=NS)
             for name in ("xPath", "lineNumber", "columnNumber")] == ["/Invoice", "76", "1"],
            "The returned error does not carry the source location")
    (args.output / "full-roundtrip-valitool-with-cvr-evidence.xml").write_bytes(result)

    # Compare the native findings through the regular adapter. The scoped read above checks projection provenance.
    restored.remove(restored.find("v:extension", NS))
    imported = read_report(valitool(ET.tostring(restored)))
    prior = read_report(odar)
    expected = [ET.canonicalize(ET.tostring(item)) for item in prior.findall(".//x:detection", NS)]
    actual = [ET.canonicalize(ET.tostring(item)) for item in imported.findall(".//x:detection", NS)]
    require(actual == expected, "The final valitool reimport changed a source detection or its evidence")

    source.set("role", LEGACY_SOURCE_ROLE)
    info = tree.find(f".//x:detection[@code='{INFO_RULE}']", NS)
    info.remove(info.find(f"x:supplemental[@role='{FINDING_ROLE}']", NS))
    legacy, issues = project_valitool_from_cvr(ET.tostring(tree))
    require(legacy is not None and not issues, "The earlier single-rule CVR extension stopped working")
    source.set("role", SELECTED_SOURCE_ROLE)
    require(project_valitool_from_cvr(ET.tostring(tree)) == (None, [
        {"code": "missing-required-field", "path": f"/validationReport/validationDetailsXML/details[2]/{name}",
         "modelId": model_id}
        for name, model_id in zip(CLASSIFICATION, ("BT-ODAR-212", "BT-ODAR-213", "BT-ODAR-223"), strict=True)
    ]), "Missing informational classifications were silently filled")

    header = source.find("o:sourceReport/o:reportMetadataEvidence", NS)
    header.remove(header.find("o:documentIdentifier", NS))
    blocked, issues = project_valitool_from_cvr(ET.tostring(tree))
    require(blocked is None and issues == [expected_gaps[0]] and issues[0]["modelId"] == "BT-ODAR-19",
            "Missing carried data was silently reconstructed from another source")
    tree.find("x:metadata", NS).remove(source)
    require(project_valitool_from_cvr(ET.tostring(tree)) == (None, expected_gaps),
            "The return still used carried values after removal of its primary extension")
    print("All 16 source values survived in the CVR extension; the valitool return export needed no external context.")
    print("All five original findings and their named evidence survived native return and ODAR reimport.")
    print("The scoped export uses code 17 and retains the original source code 25 as provenance.")


def verify_kosit_projection(fixtures, document, args, expected_gaps, target_context, schema):
    native = (fixtures / "valitool-native.xml").read_bytes()
    data = document.read_bytes()
    odar = write_pair(args.output, "reverse-valitool-odar", valitool(native))
    blocked, gaps = project_kosit(odar, data)
    require(blocked is None and [(item["kind"], item["modelIds"]) for item in gaps]
            == [("Target policy", ["BT-ODAR-181", "BG-ODAR-33"]), ("Target policy", ["BT-ODAR-41"])],
            "Missing target policy was not distinguished from loss in the applied mapping")
    try:
        project_kosit(odar, data + b"\n", allow_scoped_decision=True)
    except ValueError as error:
        require("different document bytes" in str(error), "Wrong document mismatch diagnosis")
    else:
        raise ValueError("KoSIT projection accepted different input bytes")

    target, notices = project_kosit(odar, data, allow_scoped_decision=True)
    require(target is not None, "The explicit scoped decision should enable CVR export")
    path = args.output / "projected-kosit-cvr.xml"
    path.write_bytes(target)
    (args.output / "kosit-projection-discrepancies.json").write_text(
        json.dumps(notices, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    normal = write_pair(args.output, "reverse-kosit-odar", kosit(target))
    paths = [path, *(args.output / f"reverse-{producer}-odar{suffix}.xml"
                    for producer in ("valitool", "kosit") for suffix in ("", ".roundtrip"))]
    checked = validate(args.jing, args.xvrl, paths)
    require(checked.returncode == 0, checked.stdout)
    require(from_xml(kosit(normal, reverse=True)) == from_xml(target), "CVR round trip changed the target tree")

    original = read_report(odar)
    reimported = read_report(normal)
    original_findings = original.findall(".//x:detection", NS)
    steps = {entry.find("x:metadata/x:creator", NS).get("name"): entry
             for entry in reimported.findall("x:report", NS)}
    result = steps["apply-rules"]
    expected = [evidence(item, "x:location") for item in original_findings
                if item.get("code") in SHARED_SEVERITIES]
    require([evidence(item, "x:context/x:location") for item in result.findall("x:detection", NS)] == expected,
            "CVR reimport changed explicitly mapped codes, severities, messages, languages or locations")
    scoped = kosit_report(target, data)
    require(scoped == valitool_report(native), "Scoped reimport changed the failed rule or run provenance")
    original_cvr = ET.fromstring((fixtures / "kosit-cvr.xml").read_bytes())
    original_stage = next(entry for entry in original_cvr.findall("x:report", NS)
                          if entry.find("x:metadata/x:creator[@name='apply-rules']", NS) is not None)
    require({item.get("code"): item.get("severity") for item in original_stage.findall("x:detection", NS)}
            == SHARED_SEVERITIES, "Native KoSIT reference does not support the selected mappings")
    require(result.find("x:metadata/x:schema", NS).get("href") == SCHEMA
            and result.find("x:digest", NS).get("valid") == "false", "Ruleset identity or digest changed")
    fingerprint = steps["parse-document"].find(".//o:artifactHash", NS)
    require(fingerprint.get("algorithm") == "SHA-256" and fingerprint.text == sha256(data).hexdigest(),
            "Verified input hash did not survive reimport")
    require(steps["compute-conformance"].find("x:detection", NS).get(qualified(CVR, "conformance"))
            == "INCONCLUSIVE" and steps["decision-recommendation"].find("x:detection", NS).get(
                qualified(CVR, "decision")) == "EVALUATE_FURTHER",
            "Partial mapping claimed full conformance or copied a native recommendation")
    expected_notices = [
        ("Conformance scope", ["BT-ODAR-181", "BG-ODAR-33"]),
        ("Acceptance recommendation", ["BT-ODAR-41"]),
        ("VD-Valitool-108", ["BG-ODAR-38", "BT-ODAR-185"]),
        ("VD-Valitool-71", ["BG-ODAR-38", "BT-ODAR-185"]),
        ("Uncoded finding 5", ["BG-ODAR-38", "BT-ODAR-185"]),
        ("Source result and check flags", ["BT-ODAR-43", "BT-ODAR-40", "BG-ODAR-33"]),
        ("Document and party data", ["BG-ODAR-11", "BG-ODAR-12"]),
        ("Finding classifications and related terms", ["BG-ODAR-44", "BT-ODAR-212", "BT-ODAR-213", "BG-ODAR-47"]),
        ("BR-DE-TMP-32", ["BT-ODAR-185", "BG-ODAR-39"]),
    ]
    require([(item["subject"], item["modelIds"]) for item in notices] == expected_notices,
            "Projection notices or model IDs do not match the verified fixture")
    print("The KoSIT CVR reimport retained two shared findings, source provenance and SHA-256.")
    print("Conformance and recommendation require explicit target policy; three findings remain outside the mapping.")
    verify_full_roundtrip(normal, data, target, expected_gaps, target_context, schema, args.output)
    verify_carried_roundtrip(odar, data, native, expected_gaps, schema, args)
