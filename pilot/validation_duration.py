"""Store elapsed validation measurements with their scope and source binding."""

import re
from xml.etree import ElementTree as ET

from report_version import ODAR

DURATION = f"{{{ODAR}}}validationDuration"
CLOCK_VALUE = re.compile(r"([0-9]+):([0-5][0-9]):([0-5][0-9])\.([0-9]{3})")


def record_duration(parent, native, scope, encoding):
    value = native.text
    attributes = {**native.attrib, "scope": scope, "origin": "reported", "sourceEncoding": encoding}
    if encoding == "implicit-ms":
        attributes["unit"] = "ms"
    elif encoding == "elapsed-clock" and (match := CLOCK_VALUE.fullmatch(value or "")):
        hours, minutes, seconds, milliseconds = map(int, match.groups())
        attributes.update(unit="ms", sourceLexicalValue=value)
        value = str(((hours * 60 + minutes) * 60 + seconds) * 1000 + milliseconds)
    for existing in parent.findall(DURATION):
        if existing.attrib == attributes and existing.text == value:
            return existing
    element = ET.SubElement(parent, DURATION, attributes)
    element.text = value
    return element


def native_duration(node):
    """Restore native value and attributes, including for earlier profile versions."""
    attributes = dict(node.attrib)
    attributes.pop("scope", None)
    attributes.pop("origin", None)
    encoding = attributes.pop("sourceEncoding", None)
    value = attributes.pop("sourceLexicalValue", node.text)
    if encoding in {"implicit-ms", "elapsed-clock"}:
        attributes.pop("unit", None)
    return value, attributes


def single_native_duration(parent, name):
    """Reject an ambiguous selection when the native field has only one slot."""
    if len(parent.findall(name)) > 1:
        raise ValueError(f"Multiple duration values for native field {name}")
