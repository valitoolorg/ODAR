"""Store source fields once when their shared finding representation is equivalent."""

from copy import deepcopy
from xml.etree import ElementTree as ET

from report_version import ODAR, XVRL
from vocabulary import PDF_CONTEXT_FORMAT

NS = {"x": XVRL, "o": ODAR}
SHARED_FIELDS = (
    ("producerFindingMessage", "sourceMessagePosition"),
    ("producerRuleIdentifier", "sourceRuleIdentifierPosition"),
    ("reportedFindingPath", "sourceObjectPathPosition"),
)


def shared_value(finding, field):
    if field == "producerRuleIdentifier":
        return finding.get("code")
    if field == "reportedFindingPath":
        locations = finding.find("x:supplemental/o:locationSet", NS)
        if locations is None or (locations.get("format"), locations.get("scope")) != (PDF_CONTEXT_FORMAT, "occurrence"):
            return None
        paths = locations.findall("o:objectLocation", NS)
        return paths[0].get("path") if len(paths) == 1 else None
    messages = finding.findall("x:message", NS)
    if len(messages) != 1 or len(messages[0]):
        return None
    return messages[0].text if messages[0].text is not None else ""


def consolidate_finding(finding, evidence, *, same_message=False, same_rule=False, same_object_path=False):
    """Reuse the core value only after the adapter establishes equivalent meaning."""
    allowed = dict(zip((field for field, _ in SHARED_FIELDS), (same_message, same_rule, same_object_path), strict=True))
    positions = dict(SHARED_FIELDS)
    for index, element in enumerate(list(evidence), 1):
        field = element.tag.removeprefix(f"{{{ODAR}}}")
        if (allowed.get(field) and not element.attrib and not len(element)
                and sum(node.tag == element.tag for node in evidence) == 1):
            value = shared_value(finding, field)
            if value is not None and value == (element.text or ""):
                evidence.remove(element)
                evidence.set(positions[field], str(index))


def source_finding(finding, *, role=None):
    """Expand references for a native return; explicit source values always remain explicit."""
    parts = finding.findall("x:supplemental", NS)
    matching = [part.find("o:findingEvidence", NS) for part in parts
                if role is None or part.get("role") == role]
    records = [record for record in matching if record is not None]
    if not records:
        return None
    evidence, = records
    restored = deepcopy(evidence)
    pending = []
    for field, marker in SHARED_FIELDS:
        position = restored.attrib.pop(marker, None)
        if position is None:
            continue
        tag = f"{{{ODAR}}}{field}"
        value = shared_value(finding, field)
        if value is None or restored.find(tag) is not None:
            raise ValueError(f"Unresolved or duplicate shared source value: {field}")
        pending.append((int(position), tag, value))

    used = set()
    for position, tag, value in sorted(pending):
        if position in used or not 1 <= position <= len(restored) + 1:
            raise ValueError("Invalid shared source value position")
        used.add(position)
        element = ET.Element(tag)
        element.text = value or None
        restored.insert(position - 1, element)
    return restored
