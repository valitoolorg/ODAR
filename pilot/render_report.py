"""Render ODAR findings with the same markup for every validator."""

import argparse
from html import escape
from pathlib import Path

from binding import to_xml
import json
from report_version import ODAR, XVRL, read_report

NS = {"x": XVRL, "o": ODAR}
SEVERITY = {"error": "Error", "fatal-error": "Fatal error", "warning": "Warning",
            "info": "Information", "unspecified": "Unspecified"}


def render_location_set(location_set):
    if location_set is None:
        return ""
    info = []
    if location_set.get("failedChecks") is not None:
        info.append(f"{escape(location_set.get('failedChecks'))} failed checks")
    coverage = {"true": "Complete location coverage", "1": "Complete location coverage",
                "false": "Incomplete location coverage", "0": "Incomplete location coverage"}.get(
                    location_set.get("complete"))
    if coverage:
        info.append(coverage)
    locations = location_set.findall("o:objectLocation", NS)
    info.append(f"{len(locations)} supplied paths")
    paths = "".join(
        "<li><code>" + escape(node.attrib["path"]) + "</code>" + "".join(
            f"<p>{escape(field.text)}</p>" for field in node if field.text
        ) + "</li>" for node in locations
    )
    note = f"<p>{' · '.join(info)}</p>" if info else ""
    return f"<details><summary>Show object locations</summary>{note}<ul>{paths}</ul></details>"


def finding_row(finding, *, include_locations=False):
    message = finding.findtext("x:supplemental/o:ruleLabel", namespaces=NS) or " ".join(
        "".join(node.itertext()).strip() for node in finding.findall("x:message", NS)
    )
    location = finding.find("x:location", NS)
    locator = None
    if location is not None:
        locator = location.get("xpath") or location.get("jsonpointer") or location.get("href")
        if location.get("jsonpointer") == "":
            locator = "Document root"
        if location.get("line") and not location.get("xpath"):
            coordinates = "Line " + location.get("line")
            if location.get("column"):
                coordinates += ", column " + location.get("column")
            locator = f"{locator} · {coordinates}" if locator else coordinates
    if not locator:
        evidence = finding.find("x:supplemental/o:findingEvidence", NS)
        if evidence is not None:
            locator = evidence.get("location")
    severity = SEVERITY.get(finding.get("severity"))
    rows = []
    for key, value in (("Severity", severity), ("Rule", finding.get("code")), ("Location", locator)):
        if value:
            rows.append(f"<dt>{key}</dt><dd>{escape(value)}</dd>")
    detail = render_location_set(finding.find("x:supplemental/o:locationSet", NS)) if include_locations else ""
    return ('<li class="report-finding">' + (f"<p>{escape(message)}</p>" if message else "") +
            ("<dl>" + "".join(rows) + "</dl>" if rows else "") + detail + "</li>")


def render_report(source):
    root = read_report(source)
    metadata = root.find("x:metadata", NS)
    validator = metadata.find("x:validator", NS)
    tool = ""
    if validator is not None:
        tool = " ".join(value for value in (validator.get("name"), validator.get("version")) if value)
    groups = []
    for report in root.iter():
        findings = report.findall("x:detection", NS)
        if not findings:
            continue
        info = report.find("x:metadata/x:supplemental", NS)
        scope = None
        if info is not None:
            scope = next((node.get("kind") or node.get("name") for node in info
                          if node.tag in {f"{{{ODAR}}}scope", f"{{{ODAR}}}checkScope", f"{{{ODAR}}}check"}
                          and (node.get("kind") or node.get("name"))), None)
        label = {"xml": "XML", "pdf": "PDF", "embedding": "Embedding", "run": "Run diagnostics"}.get(scope)
        heading = f"<h3>{label}</h3>" if label else ""
        groups.append(heading + '<ul class="report-findings">' + "".join(finding_row(item, include_locations=True) for item in findings) + "</ul>")
    hashes = []
    for record in metadata.findall("x:supplemental/o:artifactHash", NS):
        if record.text:
            title = " · ".join(value for value in (record.get("subjectRefs"), record.get("algorithm"),
                                                  record.get("origin")) if value)
            hashes.append(f"<dt>{escape(title)}</dt><dd>{escape(record.text)}</dd>")
    details = ('<details><summary>Artifact hashes</summary><dl>' + "".join(hashes) + "</dl></details>") if hashes else ""
    embedded = "".join('<details><summary>Supplementary report</summary><pre>' + escape(node.text) +
                       "</pre></details>" for node in root.findall(".//o:embeddedReport", NS) if node.text)
    status = root.find("x:digest", NS)
    validity = {"true": "Passed", "false": "Failed", "partial": "Incomplete"}.get(
        status.get("valid") if status is not None else None)
    summary = f"<p><strong>Technical result</strong> {validity}</p>" if validity else ""
    return ("<article class=\"report-card\">" + (f"<h2>{escape(tool)}</h2>" if tool else "") + summary +
            ("".join(groups) if groups else "<p>No findings reported.</p>") + details + embedded + "</article>")


def read_binding(path):
    source = path.read_bytes()
    return to_xml(json.loads(source)) if path.suffix.lower() == ".json" else source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    from build_comparisons import PILOT, page

    css = (PILOT / "viewer" / "compare.css").read_text(encoding="utf-8")
    html = "<main><h1>ODAR report</h1>" + render_report(read_binding(args.report)) + "</main>"
    args.output.write_text(page("ODAR report", css, html, site_root=None), encoding="utf-8")


if __name__ == "__main__":
    main()
