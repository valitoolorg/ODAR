"""Run native-to-ODAR-to-native checks for representative report fixtures."""

from collections.abc import Callable
from dataclasses import dataclass
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from adapters import kosit, verapdf
from binding import from_xml, to_json, to_xml
from json_schema_report import json_schema_report
from layered import layered
from mustang import mustang
from native_roundtrip import json_schema_native, layered_native, mustang_native, phive_json, verapdf_native
from validation_duration import DURATION


@dataclass(frozen=True)
class Case:
    name: str
    validator: str
    format: str
    load: Callable[[bytes], bytes]
    export: Callable[[bytes], bytes]


def load_phive_xml(source):
    return layered(source, "phive")


def load_phive_json(source):
    return layered(source, "phive", "json")


def load_phorm(source):
    return layered(source, "phorm")


def restore_cvr(source):
    return kosit(source, reverse=True)


CASES = (
    *(Case(name, "KoSIT CVR", "xml", kosit, restore_cvr) for name in ("kosit-completed", "kosit-cancelled")),
    Case("phive-xsd", "phive", "xml", load_phive_xml, layered_native),
    Case("phive-xsd", "phive", "json", load_phive_json, phive_json),
    *(Case(name, "phorm", "xml", load_phorm, layered_native) for name in ("phorm-envelope", "phorm-interrupted", "three-way/phorm-pdf")),
    *(Case(name, "Mustang", "xml", mustang, mustang_native)
      for name in ("mustang-hybrid", "mustang-hybrid-embedded-mrr", "mustang-xml", "mustang-unavailable-payload")),
    Case("verapdf-archival", "veraPDF", "xml", verapdf, verapdf_native),
    *(Case(f"json-schema/{name}", "JSON Schema pilot envelope", "json", json_schema_report, json_schema_native)
      for name in ("json-schema-completed", "json-schema-partial")),
)


def xml_signature(root, *, unordered_header=False):
    children = list(root)
    if unordered_header:
        # The independent root fields do not have an order in the layered report model.
        # Python's stable sort retains the order of the repeated result elements.
        children.sort(key=lambda node: node.tag)
    text = root.text or ""
    if children:
        text = text.strip()
    return root.tag, root.attrib, text, [xml_signature(child) for child in children]


def run_roundtrips(fixtures, output=None):
    results = []
    for case in CASES:
        source = (fixtures / f"{case.name}.{case.format}").read_bytes()
        imported = case.load(source)
        if case.validator in {"KoSIT CVR", "JSON Schema pilot envelope"} and ET.fromstring(imported).find(f".//{DURATION}") is not None:
            raise ValueError(f"{case.name}: duration inferred from untimed source evidence")
        odar = from_xml(imported)
        transported = to_xml(json.loads(to_json(odar)))
        reconstructed = case.export(transported)
        if case.format == "json":
            equivalent = json.loads(source) == json.loads(reconstructed)
        elif case.validator == "KoSIT CVR":
            equivalent = from_xml(source) == from_xml(reconstructed)
        else:
            options = {"unordered_header": case.validator in {"phive", "phorm"}}
            equivalent = xml_signature(ET.fromstring(source), **options) == xml_signature(
                ET.fromstring(reconstructed), **options)
        if not equivalent:
            raise ValueError(f"{case.name}.{case.format}: native report evidence changed after export")
        if from_xml(case.load(reconstructed)) != odar:
            raise ValueError(f"{case.name}.{case.format}: ODAR semantics changed after reimport")
        if output is not None:
            (output / f"{Path(case.name).name}.native-roundtrip.{case.format}").write_bytes(reconstructed)
        results.append(case)
    return results
