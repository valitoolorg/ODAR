"""Extract only the reviewed technical findings from the native comparison runs."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET


V = "{urn:valitool.org:validationreport:2p16}"
X = "{http://www.xproc.org/ns/xvrl}"
XML_RULES = ("BR-DE-15", "BR-DE-TMP-32")
PDF_RULE = "ISO 19005-3:2012:6.2.4.3:2"


def finding(code, severity, message, location=None):
    result = {"code": code, "severity": severity, "message": " ".join(message.split())}
    if location:
        result["location"] = location
    return result


def valitool_findings(root, pdf=False):
    section = V + ("validationDetailsPDF" if pdf else "validationDetailsXML")
    codes = {"ISO_19005_3#6.2.4.3#2"} if pdf else set(XML_RULES)
    return [
        finding(code, {"2": "error", "3": "info"}[item.findtext(V + "errorType")],
                item.findtext(V + "errorDescription").split("---This is the developer edition")[0],
                item.findtext(V + "xPath"))
        for item in root.findall(f"{section}/{V}details")
        if (code := item.findtext(V + "errorCode")) in codes
    ]


def layered_findings(root, pdf=False):
    codes = {"VERAPDF-6.2.4.3-2"} if pdf else set(XML_RULES)
    return [
        finding(code, {"ERROR": "error", "SUCCESS": "info"}[item.findtext("errorLevel")],
                item.findtext("errorText"), item.findtext("errorFieldName"))
        for stage in root.findall("result")
        if not pdf or stage.findtext("artifactPath") == "kaltblut/HybridValidator/PDF-A3"
        for item in stage.findall("item") if (code := item.findtext("errorID")) in codes
    ]


def mustang_xml(root):
    return [
        finding(code, {"error": "error", "notice": "info"}[item.tag], item.text, item.get("location"))
        for item in root.findall("xml/messages/*")
        for code in XML_RULES if f"[ID {code}]" in (item.text or "")
    ]


def mustang_pdf(root):
    # Match only the pinned PDF/A-3 rule's records in the captured Mustang text format.
    text = root.find("pdf").text
    if not text.startswith("ValidationResult [flavour=3u,"):
        raise ValueError("Unexpected Mustang PDF/A flavour")
    pattern = (r"TestAssertion \[ruleId=RuleId \[specification=ISO 19005-3:2012, "
               r"clause=6\.2\.4\.3, testNumber=2\], status=failed, message=(.*?), "
               r"location=Location \[level=CosDocument, context=(.*?)\], locationContext=")
    return [finding(PDF_RULE, "error", message, location)
            for message, location in re.findall(pattern, text)]


def kosit_xml(root):
    return [
        finding(item.attrib["code"], item.attrib["severity"], item.findtext(X + "message"),
                item.find(f"{X}context/{X}location").get("xpath"))
        for stage in root.findall(X + "report")
        if stage.find(f"{X}metadata/{X}creator[@name='apply-rules']") is not None
        for item in stage.findall(X + "detection") if item.get("code") in XML_RULES
    ]


def verapdf_pdf(root):
    validation = root.find("jobs/job/validationReport")
    if not validation.get("profileName", "").startswith("PDF/A-3u "):
        raise ValueError("Unexpected veraPDF profile")
    return [finding(PDF_RULE, "error", item.findtext("errorMessage"), item.findtext("context"))
            for rule in validation.findall("details/rule")
            if tuple(rule.get(key) for key in ("specification", "clause", "testNumber")) ==
            ("ISO 19005-3:2012", "6.2.4.3", "2")
            for item in rule.findall("check[@status='failed']")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native", type=Path)
    parser.add_argument("xml", type=Path)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    def load(name):
        return ET.parse(args.native / (name + ".xml")).getroot()

    def case(document, runs):
        return {
            "document": document.name,
            "sha256": sha256(document.read_bytes()).hexdigest(),
            "runs": [{"validator": name, "version": version, "findings": get(load(path))}
                     for name, version, path, get in runs],
        }

    cases = {
        "xml": case(args.xml, (
            ("valitool", "baseline", "valitool-xml", valitool_findings),
            ("Mustang", "2.26.0", "mustang-xml", mustang_xml),
            ("KoSIT", "2.0.0-tp3-SNAPSHOT", "kosit-odar-buyer-reference", kosit_xml),
            ("phive", "12.3.2", "phive", layered_findings),
            ("phorm", "2.2.17", "phorm-xml", layered_findings),
        )),
        "pdf": case(args.pdf, (
            ("Mustang", "2.26.0", "mustang-hybrid", mustang_pdf),
            ("phorm", "2.2.17", "phorm-hybrid", lambda root: layered_findings(root, pdf=True)),
            ("veraPDF", "1.30.2", "verapdf-hybrid", verapdf_pdf),
        )),
    }
    args.output.write_text(json.dumps(cases, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
