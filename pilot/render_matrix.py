"""Project the recorded shared rules into comparable ODAR report summaries."""

from copy import deepcopy
from hashlib import sha256
from html import escape
import json
from xml.etree import ElementTree as ET

from adapters import XML, XVRL, artifact_hash, od, qualified, report_bytes, valitool, xv
from render_report import NS, finding_row, render_location_set
from vocabulary import SUMMARY_NAMES
from finding_evidence import consolidate_finding
from rule_catalog import BUYER_REFERENCE_LABEL


RULES = {
    "BR-DE-15": ("error", BUYER_REFERENCE_LABEL),
    "BR-DE-TMP-32": ("info", "The invoice should state a delivery date or an invoicing period."),
    "ISO 19005-3:2012:6.2.4.3:2": ("error", "DeviceRGB requires a suitable RGB output intent or DefaultRGB."),
}
PDF_CODE = "ISO 19005-3:2012:6.2.4.3:2"
PDF_CODES = {
    "valitool": "ISO_19005_3#6.2.4.3#2",
    "Mustang": PDF_CODE,
    "phorm": "VERAPDF-6.2.4.3-2",
    "veraPDF": PDF_CODE,
}
EXPECTED = {
    "xml": {tool: 2 for tool in ("valitool", "Mustang", "KoSIT", "phive", "phorm")},
    "pdf": {"valitool-compact": 1, "valitool-detailed": 1, "Mustang": 5, "phorm": 5, "veraPDF": 5},
}


def summary_report(case, run, kind):
    root = ET.Element(qualified(XVRL, "report"))
    meta = xv(root, "metadata")
    xv(meta, "validator", {"name": run["validator"], "version": run["version"]})
    xv(meta, "document", {"href": case["document"], qualified(XML, "id"): "input"})
    supplemental = xv(meta, "supplemental")
    artifact_hash(supplemental, "input", "sha-256", case["sha256"], "verified")
    od(supplemental, "checkScope", {"kind": kind, "subjectRefs": "input", "scope": "selected-rules"})
    codes = ("BR-DE-15", "BR-DE-TMP-32") if kind == "xml" else (PDF_CODE,)
    for code in codes:
        source_code = code if kind == "xml" else PDF_CODES[run["validator"]]
        records = [item for item in run["findings"] if item["code"] == source_code]
        level, label = RULES[code]
        if not records or any(item["severity"] != level for item in records):
            raise ValueError(f"{run['validator']} did not report {code} at the shared severity")
        detection = xv(root, "detection", {"code": code, "severity": level})
        xv(detection, "message", {qualified(XML, "lang"): "en"}, label)
        finding = xv(detection, "supplemental")
        if run.get("location_set") is not None:
            finding.append(deepcopy(run["location_set"]))
        for item in records:
            evidence = od(finding, "findingEvidence")
            for key, value in item.items():
                od(evidence, SUMMARY_NAMES[key], text=value)
            consolidate_finding(detection, evidence, same_rule=source_code == code)
    xv(root, "digest", {"valid": "false"})
    return report_bytes(root)


def valitool_pdf_run(fixtures, case, mode):
    source = (fixtures / f"valitool-pdf-{mode}.xml").read_bytes()
    root = ET.fromstring(valitool(source))
    carrier = root.find("x:metadata/x:supplemental/o:artifactHash[@subjectRefs='input']", NS)
    if carrier is None or carrier.text != case["sha256"]:
        raise ValueError(f"Wrong hybrid PDF for valitool {mode} report")
    code = PDF_CODES["valitool"]
    scope, = [report for report in root.findall("x:report", NS)
              if report.find("x:metadata/x:supplemental/o:checkScope[@kind='pdf']", NS) is not None]
    result, = scope.findall(f"x:detection[@code='{code}']", NS)
    location_set = result.find("x:supplemental/o:locationSet", NS)
    if (location_set is not None) != (mode == "detailed"):
        raise ValueError(f"Unexpected location coverage in valitool {mode} report")
    return {
        "validator": "valitool", "version": "3.26.10", "mode": mode, "location_set": location_set,
        "findings": [{"code": code, "severity": result.get("severity"), "message":
                      result.findtext("x:message", namespaces=NS)}],
    }


def run_key(run):
    return f"{run['validator']}-{run['mode']}" if "mode" in run else run["validator"]


def verify_matrix(fixtures):
    cases = json.loads((fixtures / "renderer-matrix.json").read_bytes())
    if sha256((fixtures / cases["xml"]["document"]).read_bytes()).hexdigest() != cases["xml"]["sha256"]:
        raise ValueError("The XML comparison refers to different input bytes")
    cases["pdf"]["runs"][:0] = [valitool_pdf_run(fixtures, cases["pdf"], mode)
                                  for mode in ("compact", "detailed")]
    outputs = {}
    for kind, expected in EXPECTED.items():
        case = cases[kind]
        if {run_key(run): len(run["findings"]) for run in case["runs"]} != expected:
            raise ValueError(f"Unexpected validator coverage or finding count for {kind}")
        equivalent = None
        pdf_locations = None
        summary = {}
        for run in case["runs"]:
            tool = run["validator"]
            payload = summary_report(case, run, kind)
            summary[run_key(run)] = payload
            root = ET.fromstring(payload)
            if root.find("x:metadata/x:validator", NS).get("name") != tool:
                raise ValueError("A comparison changed its producer attribution")
            detections = root.findall("x:detection", NS)
            for detection in detections:
                source_code = detection.get("code") if kind == "xml" else PDF_CODES[tool]
                entries = detection.findall("x:supplemental/o:findingEvidence", NS)
                source_messages = [item["message"] for item in run["findings"] if item["code"] == source_code]
                if [item.findtext("o:producerFindingMessage", namespaces=NS) for item in entries] != source_messages:
                    raise ValueError(f"{tool} source wording changed in the shared view")
                for entry in entries:
                    stored = entry.findtext("o:producerRuleIdentifier", namespaces=NS)
                    if source_code == detection.get("code"):
                        if stored is not None or entry.get("sourceRuleIdentifierPosition") is None:
                            raise ValueError(f"{tool} shared rule identifier was not consolidated")
                    elif stored != source_code or entry.get("sourceRuleIdentifierPosition") is not None:
                        raise ValueError(f"{tool} native rule alias was not preserved")
            rows = "".join(finding_row(item) for item in detections)
            if equivalent is not None and rows != equivalent:
                raise ValueError(f"Shared {kind} finding rows differ for {tool}")
            equivalent = rows
            if kind == "pdf" and tool != "valitool":
                locations = {item["location"] for item in run["findings"]}
                if len(locations) != 5 or (pdf_locations is not None and locations != pdf_locations):
                    raise ValueError(f"PDF/A object locations do not match for {tool}")
                pdf_locations = locations
        if kind == "pdf":
            compact, detailed = case["runs"][:2]
            if compact["findings"] != detailed["findings"]:
                raise ValueError("The valitool report mode changed the shared PDF/A rule finding")
            locations = detailed["location_set"]
            paths = [node.attrib["path"] for node in locations.findall("o:objectLocation", NS)]
            if (locations.attrib != {"format": "VERAPDF_CONTEXT", "scope": "finding", "origin": "reported",
                                     "failedChecks": "5", "complete": "true"}
                    or len(paths) != 5 or set(paths) != pdf_locations):
                raise ValueError("Detailed valitool report differs from the five reference object paths")
        outputs[kind] = equivalent, case, summary
    return outputs


def render_matrix(fixtures):
    fragments = []
    for kind, (rows, case, _) in verify_matrix(fixtures).items():
        heading = "XRechnung XML" if kind == "xml" else "PDF/A check on a hybrid invoice"
        counts = []
        for run in case["runs"]:
            count = len(run["findings"])
            details = ""
            if kind == "pdf":
                locations = [item["location"] for item in run["findings"] if "location" in item]
                if locations:
                    details = '<details><summary>Show object locations</summary><ul>' + "".join(
                        f"<li><code>{escape(location)}</code></li>" for location in locations
                    ) + "</ul></details>"
                else:
                    details = render_location_set(run.get("location_set")) or "Object locations omitted"
            mode = f" ({escape(run['mode'])})" if "mode" in run else ""
            counts.append(
                f"<tr><th scope=\"row\">{escape(run['validator'])} {escape(run['version'])}{mode}</th>"
                f"<td>{count}</td>" + (f"<td>{details}</td>" if kind == "pdf" else "") + "</tr>"
            )
        column = "<th>Scope details</th>" if kind == "pdf" else ""
        mode_note = (
            "<p><strong>valitool 3.26.10.</strong> Compact XML output shows one finding per rule. "
            "Detailed XML output shows the same rule finding with five object paths. "
            "Reported findings count the source records shown here. Failed checks count the reported evaluations "
            "inside one rule finding.</p>" if kind == "pdf" else ""
        )
        fragments.append(
            f"<section class=\"site-intro\"><h2>{heading}</h2><ul class=\"report-findings\">{rows}</ul>"
            f"<table><thead><tr><th>Validator</th><th>Reported findings</th>{column}</tr></thead>"
            f"<tbody>{''.join(counts)}</tbody></table>{mode_note}</section>"
        )
    return "".join(fragments)
