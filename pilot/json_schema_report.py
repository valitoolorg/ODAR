"""Adapt the pilot's python-jsonschema capture envelope to the ODAR profile."""

import json
from xml.etree import ElementTree as ET

from adapters import ODAR, XML, XVRL, od, qualified, report_bytes, xv
from execution import Execution, coverage_digest


def json_schema_report(source):
    native = json.loads(source)
    root = ET.Element(qualified(XVRL, "reports"))
    metadata = xv(root, "metadata")
    xv(metadata, "validator", native["validator"])
    xv(metadata, "document", {qualified(XML, "id"): "input", "href": native["document"]})
    schema = native["schema"]
    xv(metadata, "schema", {"href": schema["href"], "language": "JSON", qualified(ODAR, "dialect"): schema["dialect"]})
    od(xv(metadata, "supplemental"), "executionCoverage", {
        "mode": native["mode"], "state": native["state"],
    })

    executions = []
    for order, check in enumerate(native["checks"], 1):
        outcome = {True: "passed", False: "failed", None: None}[check.get("valid")]
        execution = Execution(check["state"], outcome, check.get("reason"))
        executions.append(execution)
        report = xv(root, "report")
        scope = xv(xv(report, "metadata"), "supplemental")
        od(scope, "check", {
            "kind": "json-schema", "order": str(order), "subjectRefs": "input",
            **{key: check[key] for key in ("instancePointer", "schemaPointer")},
            **execution.attributes(),
        })
        for index, finding in enumerate(check.get("findings", []), 1):
            detection = xv(report, "detection", {
                qualified(XML, "id"): f"check-{order}-finding-{index}",
                "severity": "error",
                "code": finding["keyword"],
            })
            xv(detection, "location", {"href": native["document"], "jsonpointer": finding["instancePointer"]})
            xv(detection, "message", text=finding["message"])
            od(xv(detection, "supplemental"), "ruleLocation",
               {"href": schema["href"], "kind": "json-pointer", "pointer": finding["schemaPointer"]})
        xv(report, "digest", {"valid": execution.digest()})
    xv(root, "digest", {"valid": coverage_digest(executions)})
    return report_bytes(root)
