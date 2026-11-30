"""Optional XVRL presentation export for reports with incomplete coverage."""

import argparse
from pathlib import Path
from xml.dom import Node

from adapters import XML, XVRL, qualified
from binding import parse_xml
from report_version import ODAR, read_report

NOTICE_CODE = "ODAR-COVERAGE-INCOMPLETE"
NOTICE_VOCABULARY = "urn:odar:presentation:notice-kind"


def append_xv(parent, name, *, attributes=None, text=None):
    doc = parent.ownerDocument
    tag = f"{parent.prefix}:{name}" if parent.prefix else name
    node = doc.createElementNS(XVRL, tag)
    for key, value in (attributes or {}).items():
        node.setAttribute(key, value)
    if text is not None:
        node.appendChild(doc.createTextNode(text))
    parent.appendChild(node)
    return node


def display_report(source, *, info_notice=False):
    root = read_report(source)
    digest = root.find(qualified(XVRL, "digest"))
    if digest is None or digest.get("valid") != "partial":
        return source

    steps = []
    for step in root.iter():
        if step.tag not in {qualified(ODAR, "check"), qualified(ODAR, "checkExecution"),
                            qualified(ODAR, "checkScope")}:
            continue
        state = step.get("state")
        if state not in {"skipped", "error"}:
            continue
        scope = step.get("ruleset") or step.get("schemaPointer") or step.get("kind") or "check"
        reason = f" ({step.get('reason')})" if step.get("reason") else ""
        description = f"{scope}: {state}{reason}"
        if description not in steps:
            steps.append(description)
    message = "Validation coverage is incomplete."
    if steps:
        message += " " + "; ".join(steps) + "."

    metadata = root.find(qualified(XVRL, "metadata"))
    lang = {qualified(XML, "lang"): "en"}
    has_summary = any(summary.text == message and summary.attrib == lang
                      for summary in metadata.findall(qualified(XVRL, "summary")))
    has_notice = any(
        node.get("code") == NOTICE_CODE
        and any(c.get("vocabulary") == NOTICE_VOCABULARY for c in node.findall(qualified(XVRL, "category")))
        for node in root.iter(qualified(XVRL, "detection"))
    )
    add_notice = info_notice and not has_notice
    if has_summary and not add_notice:
        return source

    # Preserve explicit namespace declarations used by lexical XPath and QName values.
    doc = parse_xml(source)
    report = doc.documentElement
    elements = [node for node in report.childNodes if node.nodeType == Node.ELEMENT_NODE]
    if not has_summary:
        meta = next(node for node in elements if node.namespaceURI == XVRL and node.localName == "metadata")
        append_xv(meta, "summary", text=message).setAttributeNS(XML, "xml:lang", "en")
    if add_notice:
        digest_node = next(node for node in elements if node.namespaceURI == XVRL and node.localName == "digest")
        destination = report
        if report.localName == "reports":
            destination = append_xv(report, "report")
            report.insertBefore(destination, digest_node)
            append_xv(destination, "metadata")
        note = append_xv(destination, "detection", attributes={"severity": "info", "code": NOTICE_CODE})
        append_xv(note, "category", attributes={"vocabulary": NOTICE_VOCABULARY}, text="execution-coverage")
        append_xv(note, "message", text=message).setAttributeNS(XML, "xml:lang", "en")
        if destination is report and elements[-1] is digest_node:
            report.insertBefore(note, digest_node)
        if digest_node.hasAttribute("info-count"):
            digest_node.setAttribute("info-count", str(int(digest_node.getAttribute("info-count")) + 1))
        if digest_node.hasAttribute("info-codes"):
            codes = digest_node.getAttribute("info-codes").split() + [NOTICE_CODE]
            digest_node.setAttribute("info-codes", " ".join(dict.fromkeys(codes)))
        if digest_node.getAttribute("worst") in {"nothing", "unspecified"}:
            digest_node.setAttribute("worst", "info")
    return doc.toxml(encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--info-notice", action="store_true")
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Choose a separate file for the presentation export.")
    args.output.write_bytes(display_report(args.input.read_bytes(), info_notice=args.info_notice))


if __name__ == "__main__":
    main()
