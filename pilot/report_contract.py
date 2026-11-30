"""Check that the pilot uses the documented, shared ODAR vocabulary."""

import re

from model_catalog import index_bindings, read_catalog
from report_version import ODAR, XVRL
from vocabulary import NATIVE_BINDINGS

ODAR_ELEMENTS = frozenset("""
    additionalValidator appliedProfile artifact artifactHash artifacts batchSummary build
    calculationData check checkExecution checkScope conformanceTarget decisionBatch documentDetection embeddedReport
    envelopeFinding executionCoverage findingEvidence identifiers intakeDecision locationSet objectLocation
    primaryValidationOutcomeCode producerBuilds profileSelection relatedTerms reportMetadataEvidence
    rule ruleLabel ruleLocation ruleResults ruleset runEvidence serviceInvocation sourceEvidence
    signatureResult sourceFindings sourceOutcome sourceReport validationDurationMillis
""".split()).union(*(binding.values() for binding in NATIVE_BINDINGS))

CVR_NAMESPACE = "urn:conformatron:cvr:draft"
BINDINGS = {ODAR: "odar", XVRL: "xvrl", "http://www.w3.org/XML/1998/namespace": "xml"}
ODAR_BINDING = re.compile(r"odar:([A-Za-z][A-Za-z0-9]*)")


def check_catalog(path):
    bindings = index_bindings(read_catalog(path))
    documented = {match[1] for binding in bindings if (match := ODAR_BINDING.fullmatch(binding))}
    attributes = {binding for binding in bindings if "/@" in binding}
    if ODAR_ELEMENTS != documented:
        raise ValueError(f"ODAR catalogue mismatch. Missing: {sorted(ODAR_ELEMENTS - documented)}. "
                         f"Unexpected: {sorted(documented - ODAR_ELEMENTS)}.")
    return attributes


def binding_name(expanded):
    if not expanded.startswith("{"):
        return expanded
    namespace, local = expanded[1:].split("}", 1)
    return f"{BINDINGS[namespace]}:{local}"


def check_attribute_names(report, documented):
    for element in report.iter():
        for attribute in element.attrib:
            if not attribute.startswith(f"{{{CVR_NAMESPACE}}}"):
                path = f"{binding_name(element.tag)}/@{binding_name(attribute)}"
                if path not in documented:
                    raise ValueError(f"Uncatalogued attribute: {path}")


def check_element_names(report):
    for element in report.iter():
        namespace, _, label = element.tag.lstrip("{").rpartition("}")
        if namespace == CVR_NAMESPACE:
            raise ValueError(f"Native CVR element in ODAR: {element.tag}")
        if namespace == ODAR and label not in ODAR_ELEMENTS:
            raise ValueError(f"Unrecognized ODAR element: {element.tag}")
