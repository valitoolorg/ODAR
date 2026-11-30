"""Validate and display the synthetic purchase order in two ODAR bindings."""

from decimal import Decimal
from hashlib import sha256
from xml.etree import ElementTree as ET

from adapters import XML, XVRL, artifact_hash, od, qualified, report_bytes, xv
from execution import Execution

FIXTURE = "purchase-order.xml"
RULE = "PO-LINE-AMOUNT"
RULE_DESCRIPTION = "Each line amount must equal quantity multiplied by unit price."


def purchase_order_report(source):
    order = ET.fromstring(source)
    lines = order.findall("Line")
    if order.tag != "Order" or not lines:
        raise ValueError("Expected a demo order with at least one line")

    root = ET.Element(qualified(XVRL, "report"))
    metadata = xv(root, "metadata")
    xv(metadata, "validator", {"name": "ODAR purchase order demo"})
    xv(metadata, "document", {qualified(XML, "id"): "input", "href": FIXTURE})
    supplemental = xv(metadata, "supplemental")
    artifact_hash(supplemental, "input", "sha-256", sha256(source).hexdigest(), "verified")
    for index, line in enumerate(lines, 1):
        quantity = Decimal(line.findtext("Quantity"))
        price = Decimal(line.findtext("UnitPrice"))
        amount = Decimal(line.findtext("LineAmount"))
        expected = quantity * price
        if amount != expected:
            detection = xv(root, "detection", {"code": RULE, "severity": "error"})
            xv(detection, "location", {"href": FIXTURE, "xpath": f"/Order/Line[{index}]/LineAmount"})
            xv(detection, "message", text=f"Expected {expected:.2f} {order.attrib['currency']} from quantity × unit price, found {amount:.2f}.")
    failed = root.find(qualified(XVRL, "detection")) is not None
    execution = Execution("completed", "failed" if failed else "passed")
    rule = od(od(supplemental, "ruleResults"), "rule", {qualified(XML, "id"): RULE})
    od(rule, "ruleDescription", text=RULE_DESCRIPTION)
    od(supplemental, "check", {"kind": "business-rule", "ruleRef": RULE,
                               "subjectRefs": "input", **execution.attributes()})
    xv(root, "digest", {"valid": execution.digest()})
    return report_bytes(root)
