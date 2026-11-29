"""Verify the captured KoSIT and valitool runs and the scoped projection."""

import argparse
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from projection_examples import (
    combined_target_context, conflicting_target_context, incomplete_target_context, invalid_target_context,
)
from projection_target import CODE_LIST_TYPES, target_code_lists
from shared_schematron import (
    NS, SCHEMA_SHA256, decode_odar, encode_odar, kosit_report, project_valitool, valitool_report,
)
from verify import FIXTURES, JING_SHA256, XVRL_SHA256, require, validate, write_pair
from verify_kosit_projection import verify_kosit_projection


TARGET_XSD_SHA256 = "b20c12bc1c73b1bd10a764907563f99d694a417665c82bf6ab7fd5aae2709a45"
COVERAGE_ISSUE = {
    "code": "target-coverage-extension-required",
    "path": "/validationReport/extension",
    "modelId": "BG-ODAR-30",
}


def check_hash(path, expected):
    require(sha256(path.read_bytes()).hexdigest() == expected, f"Unexpected contents for {path.name}")


def verify_partial(fixtures, document, context, args, contract):
    source = (fixtures / "kosit-partial-cvr.xml").read_bytes()
    partial = kosit_report(source, document.read_bytes())
    require(partial.result.rule == "BR-DE-15" and partial.result.outcome == "failed",
            "Interrupted run lost the evaluated rule failure")
    require([(check.ruleset, check.state, check.phase, check.reason) for check in partial.additional_checks] == [
        ("engine-error.xsl", "error", "#ALL", "rule-engine-error"),
        ("after-error.xsl", "skipped", "#ALL", "previous-execution-failed"),
    ], "Interrupted run did not distinguish the engine error and the skipped ruleset")

    rebuilt = write_pair(args.output, "from-kosit-partial", encode_odar(partial))
    imported = decode_odar(rebuilt)
    require(imported == partial, "ODAR XML/JSON round trip changed the partial run")
    checked = validate(args.jing, args.xvrl, [args.output / f"from-kosit-partial{suffix}.xml"
                                             for suffix in ("", ".roundtrip")])
    require(checked.returncode == 0, checked.stdout)

    target, issues = project_valitool(imported, context)
    require(target is None and issues == [COVERAGE_ISSUE],
            "Base contract projection silently dropped execution coverage")
    verify_combined_target_context(imported, context, args.output, contract)
    (args.output / "partial-base-discrepancies.json").write_text(
        json.dumps(issues, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    target, issues = project_valitool(imported, context, allow_coverage_extension=True)
    require(target is not None and not issues, "Extension-aware projection failed")
    from lxml import etree

    contract.assertValid(etree.fromstring(target))
    require(valitool_report(target) == imported, "Reimport changed partial coverage or the known finding")
    (args.output / "projected-valitool-partial.xml").write_bytes(target)

    root = ET.fromstring(target)
    require(root.findtext("v:validationDetailsXML/v:isValidBusinessRules", namespaces=NS) == "false"
            and [entry.findtext("v:errorCode", namespaces=NS)
                 for entry in root.findall("v:validationDetailsXML/v:details", NS)] == ["BR-DE-15"],
            "A skipped or errored ruleset was turned into a native rule finding")
    extension = root.find("v:extension", NS)
    projection = extension.find("o:reportProjection", NS)
    projection.remove(projection.find("o:executionCoverage", NS))
    try:
        valitool_report(ET.tostring(root))
    except ValueError as error:
        require("missing its execution evidence" in str(error), "Wrong error for missing partial evidence")
    else:
        raise ValueError("A marked partial projection without execution evidence was accepted")
    root.remove(extension)
    base = ET.tostring(root)
    contract.assertValid(etree.fromstring(base))
    restored_base = valitool_report(base)
    require(restored_base.result == partial.result and not restored_base.additional_checks,
            "Base fields should retain only the known rule outcome")
    print("Partial run round-tripped with the BR-DE-15 failure, engine error and skipped ruleset.")
    print("Base target fields retain the known rule failure. Lossless partial export requires the coverage extension.")


def verify_incomplete_context(imported, context, output):
    incomplete = incomplete_target_context(context)
    expected = [
        ("header", "exitCode", "/validationReport/exitCode", "BT-ODAR-43"),
        ("embedding", "versionCode", "/validationReport/validationDetailsEmbedding/versionCode", "BT-ODAR-159"),
        ("rule", "errorNumber", "/validationReport/validationDetailsXML/details/errorNumber", "BT-ODAR-213"),
    ]
    for index, (section, field, _, _) in enumerate(expected):
        target, issues = project_valitool(imported, incomplete)
        require(target is None and issues == [
            {"code": "missing-required-field", "path": path, "modelId": model_id}
            for _, _, path, model_id in expected[index:]
        ], f"Incomplete context reported the wrong fields before restoring {field}")
        if index == 0:
            (output / "incomplete-context-discrepancies.json").write_text(
                json.dumps(issues, indent=2) + "\n", encoding="utf-8", newline="\n"
            )
        incomplete[section][field] = context[section][field]
    require(incomplete == context, "Restoring the omitted fields changed other context values")
    target, issues = project_valitool(imported, incomplete)
    require(target is not None and not issues, "Export stayed blocked after restoring all omitted values")
    print("Incomplete target context reported exactly BT-ODAR-43, BT-ODAR-159 and BT-ODAR-213; restoring each removed its diagnostic.")


def verify_invalid_target_context(imported, context, output, xsd, schema, valid_target):
    xs = {"xs": "http://www.w3.org/2001/XMLSchema"}
    schema_tree = ET.parse(xsd)
    for field, typename in CODE_LIST_TYPES.items():
        facet_path = f".//xs:simpleType[@name='{typename}']/xs:restriction/xs:enumeration"
        expected = {node.attrib["value"] for node in schema_tree.findall(facet_path, xs)}
        require(expected and target_code_lists()[field] == expected, f"Target code list differs for {field}")

    mixed = invalid_target_context(context)
    target, issues = project_valitool(imported, mixed)
    expected = [
        ("missing-required-field", "/validationReport/documentNumber", "BT-ODAR-19"),
        ("invalid-target-value", "/validationReport/exitCode", "BT-ODAR-43"),
        ("invalid-target-value", "/validationReport/validationDetailsEmbedding/versionCode", "BT-ODAR-159"),
        ("invalid-target-value", "/validationReport/validationDetailsXML/details/errorNumber", "BT-ODAR-213"),
    ]
    require(target is None and [(issue["code"], issue["path"], issue["modelId"])
                                 for issue in issues] == expected,
            "Omitted and invalid target values were conflated or linked to the wrong model row")
    (output / "invalid-target-context-discrepancies.json").write_text(
        json.dumps(issues, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    from lxml import etree

    for section, locator, field, value, model_id in (
        ("header", "v:exitCode", "exitCode", mixed["header"]["exitCode"], "BT-ODAR-43"),
        ("embedding", "v:validationDetailsEmbedding/v:versionCode", "versionCode",
         mixed["embedding"]["versionCode"], "BT-ODAR-159"),
        ("rule", "v:validationDetailsXML/v:details/v:errorNumber", "errorNumber",
         mixed["rule"]["errorNumber"], "BT-ODAR-213"),
        ("rule", "v:validationDetailsXML/v:details/v:errorCategory", "errorCategory", "6010", "BT-ODAR-212"),
        ("rule", "v:validationDetailsXML/v:details/v:errorProfile", "errorProfile", "2147483648", "BT-ODAR-223"),
    ):
        invalid_xml = etree.fromstring(valid_target)
        invalid_xml.find(locator, namespaces=NS).text = value
        require(not schema.validate(invalid_xml), f"Target XSD accepted the invalid value for {field}")
        single = {**context, section: {**context[section], field: value}}
        target, single_issue = project_valitool(imported, single)
        require(target is None and len(single_issue) == 1 and single_issue[0]["modelId"] == model_id
                and single_issue[0]["code"] == "invalid-target-value",
                f"Exporter did not emit a dedicated invalid value diagnostic for {field}")

    blank = {**context, "header": {**context["header"], "exitCode": ""}}
    require(project_valitool(imported, blank)[1] == [
        {"code": "invalid-target-value", "path": "/validationReport/exitCode", "modelId": "BT-ODAR-43"},
    ], "A supplied blank value was treated as missing")
    print("A mixed target context reported one missing and three invalid values with the expected model IDs.")
    print("The native XSD independently rejected all invalid codes and the out-of-range integer.")


def verify_conflicting_target_context(imported, context, output, schema, valid_target):
    from lxml import etree

    conflicting = conflicting_target_context(context)
    target, issues = project_valitool(imported, conflicting)
    expected = [
        {"code": "conflicting-target-value", "path": "/validationReport/exitCode",
         "modelId": "BT-ODAR-43", "relatedModelIds": ["BT-ODAR-136", "BG-ODAR-38", "BT-ODAR-185"],
         "reason": "SUCCESS (0) contradicts the failed Schematron rule BR-DE-15."},
        {"code": "conflicting-target-value", "path": "/validationReport/checkMode",
         "modelId": "BT-ODAR-24", "relatedModelIds": ["BG-ODAR-32", "BT-ODAR-133"],
         "reason": "PDF_ONLY conflicts with the XML Schematron check for BR-DE-15."},
    ]
    require(target is None and issues == expected, "Wrong conflict diagnosis or semantic model links")
    (output / "conflicting-target-context-discrepancies.json").write_text(
        json.dumps(issues, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    counterexample = etree.fromstring(valid_target)
    for name in ("exitCode", "checkMode"):
        counterexample.find(f"v:{name}", namespaces=NS).text = conflicting["header"][name]
    schema.assertValid(counterexample)
    require(counterexample.findtext("v:isValid", namespaces=NS) == "false"
            and counterexample.findtext("v:validationDetailsXML/v:details/v:errorCode", namespaces=NS)
            == imported.result.rule, "The XSD counterexample lost the failed finding")

    for index, (field, value) in enumerate((("exitCode", " +00 "), ("checkMode", "PDF_ONLY"))):
        isolated = {**context, "header": {**context["header"], field: value}}
        isolated_xml = etree.fromstring(valid_target)
        isolated_xml.find(f"v:{field}", namespaces=NS).text = value
        schema.assertValid(isolated_xml)
        require(project_valitool(imported, isolated) == (None, [expected[index]]),
                f"A schema-valid {field} conflict failed the isolation test")
    print("The native XSD accepted the conflicting values. ODAR rejected each with linked result evidence.")


def verify_combined_target_context(imported, context, output, schema):
    from lxml import etree

    combined = combined_target_context(context)
    expected = [
        {"code": "missing-required-field", "path": "/validationReport/documentNumber", "modelId": "BT-ODAR-19"},
        {"code": "invalid-target-value", "path": "/validationReport/validationDetailsEmbedding/versionCode",
         "modelId": "BT-ODAR-159"},
        {"code": "invalid-target-value", "path": "/validationReport/validationDetailsXML/details/errorNumber",
         "modelId": "BT-ODAR-213"},
        {"code": "conflicting-target-value", "path": "/validationReport/exitCode", "modelId": "BT-ODAR-43",
         "relatedModelIds": ["BT-ODAR-136", "BG-ODAR-38", "BT-ODAR-185"],
         "reason": "SUCCESS (0) contradicts the failed Schematron rule BR-DE-15."},
    ]
    partial = bool(imported.additional_checks)
    coverage = [COVERAGE_ISSUE] if partial else []
    prefix = "partial-" if partial else ""
    corrections = (("header", "documentNumber"), ("embedding", "versionCode"), ("rule", "errorNumber"),
                   ("header", "exitCode"))
    for index, (section, field) in enumerate(corrections):
        target, issues = project_valitool(imported, combined)
        require(target is None and issues == expected[index:] + coverage,
                f"Combined export reported the wrong diagnoses before correcting {field}")
        if index == 0:
            (output / f"{prefix}combined-target-context-discrepancies.json").write_text(
                json.dumps(issues, indent=2) + "\n", encoding="utf-8", newline="\n"
            )
        if partial:
            require(project_valitool(imported, combined, allow_coverage_extension=True)
                    == (None, expected[index:]), "Coverage support changed a target value diagnosis")
        combined[section][field] = context[section][field]
    if partial:
        require(project_valitool(imported, combined) == (None, coverage),
                "Correcting the target values must leave the coverage requirement")
    target, issues = project_valitool(imported, combined, allow_coverage_extension=partial)
    require(target is not None and not issues, "Correcting all combined diagnoses should enable export")
    schema.assertValid(etree.fromstring(target))
    require(valitool_report(target) == imported, "Corrected export changed the scoped KoSIT result")
    run = "Interrupted" if partial else "Completed"
    print(f"{run} run reported one missing, two invalid and one conflicting value with exact model references.")
    if partial:
        print("BG-ODAR-30 remained independent and disappeared only when the coverage extension was enabled.")
    print("Each correction removed only its diagnosis. The corrected export passed XSD validation and reimport.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--jing", required=True, type=Path)
    parser.add_argument("--xvrl", required=True, type=Path)
    parser.add_argument("--valitool-xsd", required=True, type=Path)
    parser.add_argument("--schematron", type=Path, help="Verify the optional upstream rule artifact hash")
    args = parser.parse_args()

    for path, digest in ((args.jing, JING_SHA256), (args.xvrl, XVRL_SHA256),
                         (args.valitool_xsd, TARGET_XSD_SHA256)):
        check_hash(path, digest)
    if args.schematron:
        check_hash(args.schematron, SCHEMA_SHA256)

    fixtures = FIXTURES / "shared-schematron"
    document = fixtures / "odar-buyer-reference.xml"
    context = json.loads((fixtures / "target-context.json").read_bytes())
    check_hash(document, context["documentSha256"])
    origin = kosit_report((fixtures / "kosit-cvr.xml").read_bytes(), document.read_bytes())
    native_xml = (fixtures / "valitool-native.xml").read_bytes()
    native = valitool_report(native_xml)
    require(origin.result == native.result, "Independent native imports disagree on the shared check")
    require(origin.producer == "KoSIT Validator" and native.producer == "valitool",
            "Native reports did not come from different producers")
    require(origin.filename == native.filename == document.name, "Native reports identify different inputs")

    args.output.mkdir(parents=True, exist_ok=True)
    for name, report in (("from-kosit", origin), ("from-valitool", native)):
        decoded = decode_odar(write_pair(args.output, name, encode_odar(report)))
        require(decoded == report, f"{name}: ODAR XML/JSON round trip changed the semantic report")
    odar_paths = [args.output / f"{name}{suffix}.xml" for name in ("from-kosit", "from-valitool")
                  for suffix in ("", ".roundtrip")]
    validated = validate(args.jing, args.xvrl, odar_paths)
    require(validated.returncode == 0, validated.stdout)

    imported = decode_odar((args.output / "from-kosit.roundtrip.xml").read_bytes())
    target, discrepancies = project_valitool(imported)
    missing = {issue["path"].rsplit("/", 1)[1]: issue["modelId"] for issue in discrepancies}
    require(target is None and len(discrepancies) == 16 and missing == {
        "documentNumber": "BT-ODAR-19", "documentDateTime": "BT-ODAR-20", "documentSeller": "BT-ODAR-21",
        "documentSellerCountry": "BT-ODAR-22", "checkMode": "BT-ODAR-24", "languageCode": "BT-ODAR-25",
        "disclaimer": "BT-ODAR-28", "exitCode": "BT-ODAR-43", "guidelineFromXML": "BT-ODAR-158",
        "versionFromXML": "BT-ODAR-63", "versionCode": "BT-ODAR-159", "documentTypeFromXML": "BT-ODAR-160",
        "variantFromXML": "BT-ODAR-161", "errorCategory": "BT-ODAR-212", "errorNumber": "BT-ODAR-213",
        "errorProfile": "BT-ODAR-223",
    } and {issue["code"] for issue in discrepancies} == {"missing-required-field"},
        "The unassisted projection did not report the expected missing required fields and model IDs")
    stripped = replace(imported, filename="", timestamp="", producer_version="", message="")
    target, extra = project_valitool(stripped, context)
    require(target is None and {issue["path"]: issue["modelId"] for issue in extra} == {
        "/validationReport/fileName": "BT-ODAR-10",
        "/validationReport/checkDateTime": "BT-ODAR-3",
        "/validationReport/checkerVersionXML": "BT-ODAR-27",
        "/validationReport/validationDetailsXML/details/errorDescription": "BT-ODAR-187",
    }, "Missing report metadata or message received the wrong model reference")
    (args.output / "missing-fields.json").write_text(
        json.dumps(discrepancies, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    expected_target_gaps = discrepancies
    bad_context = {**context, "documentSha256": "0" * 64}
    try:
        project_valitool(imported, bad_context)
    except ValueError as error:
        require("does not match" in str(error), "Unexpected mismatch error")
    else:
        raise ValueError("Projection accepted context for a different document")

    verify_incomplete_context(imported, context, args.output)
    target, discrepancies = project_valitool(imported, context)
    require(target is not None and not discrepancies, "Projection with explicit context failed")

    from lxml import etree

    contract = etree.XMLSchema(etree.parse(str(args.valitool_xsd)))
    for mode in ("compact", "detailed"):
        contract.assertValid(etree.parse(str(fixtures / f"valitool-pdf-{mode}.xml")))
    for candidate in (native_xml, target):
        contract.assertValid(etree.fromstring(candidate))
    verify_invalid_target_context(imported, context, args.output, args.valitool_xsd, contract, target)
    verify_conflicting_target_context(imported, context, args.output, contract, target)
    verify_combined_target_context(imported, context, args.output, contract)

    target_root, native_root = (ET.fromstring(report) for report in (target, native_xml))
    require((target_root.findtext("v:exitCode", namespaces=NS),
             native_root.findtext("v:exitCode", namespaces=NS)) == ("17", "25"),
            "The scoped projection silently inherited the target producer's overall exit code")
    target_details = target_root.findall("v:validationDetailsXML/v:details", NS)
    target_finding, = target_details
    native_finding = next(item for item in native_root.findall("v:validationDetailsXML/v:details", NS)
                          if item.findtext("v:errorCode", namespaces=NS) == origin.result.rule)
    for name in ("errorCode", "errorCategory", "errorNumber", "errorProfile"):
        require(target_finding.findtext(f"v:{name}", namespaces=NS) ==
                native_finding.findtext(f"v:{name}", namespaces=NS), f"Target rule mapping differs for {name}")
    (args.output / "projected-valitool.xml").write_bytes(target)
    restored = valitool_report(target)
    require(restored == imported, "Target report reimport changed the scoped KoSIT result")
    target_root.remove(target_root.find("v:extension", NS))
    require(valitool_report(ET.tostring(target_root)).result == imported.result,
            "Shared check needs producer-specific provenance to survive the projection")
    print("KoSIT and valitool agree on the failed BR-DE-15 check for the same document and root element.")
    print("Both models survived ODAR XML/JSON conversion and all four XML files passed the pinned grammar.")
    print("Bare projection rejected with 16 missing required fields.")
    print("Scoped projection with explicit context passed the native XSD and reimported with equal semantics.")
    verify_partial(fixtures, document, context, args, contract)
    verify_kosit_projection(fixtures, document, args, expected_target_gaps, context, contract)


if __name__ == "__main__":
    main()
