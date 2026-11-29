"""Check an actual valitool report with fewer locations than failed evaluations."""

from hashlib import sha256
import json
from xml.etree import ElementTree as ET

from adapters import ODAR, VALITOOL, XVRL, pdf_location_set, qualified, valitool, verapdf
from binding import from_xml, to_json, to_xml
from make_location_input import location_input
from native_roundtrip import valitool_pdf_locations, verapdf_native
from producer_roundtrips import xml_signature
from report_version import VERSION_ATTRIBUTE, read_report

CASE = "valitool-incomplete"
RULE = "ISO_19005_1#6.3.4#1"
NS = {"x": XVRL, "o": ODAR, "v": VALITOOL}


def verify_location_coverage(source, profile):
    native = ET.fromstring(source)
    result, = native.findall("v:validationDetailsPDF/v:details", NS)
    locations = result.find("v:errorLocations", NS)
    paths = [node.text for node in locations.findall("v:errorLocation/v:path", NS)]
    if (native.findtext("v:originalFileHash", namespaces=NS) != sha256(location_input()).hexdigest()
            or result.findtext("v:errorCode", namespaces=NS) != RULE
            or locations.attrib != {"pathFormat": "VERAPDF_CONTEXT", "failedChecks": "120", "complete": "false"}
            or len(paths) != 100 or len(set(paths)) != 100):
        raise ValueError("Unexpected native count, coverage, or input digest")

    root = read_report(profile)
    detection, = root.findall(f".//x:detection[@code='{RULE}']", NS)
    location_set = detection.find("x:supplemental/o:locationSet", NS)
    mapped_paths = [node.get("path") for node in location_set.findall("o:objectLocation", NS)]
    if (location_set.get("failedChecks"), location_set.get("complete"), mapped_paths) != ("120", "false", paths):
        raise ValueError("ODAR changed the failed evaluation count, coverage, or supplied paths")


def verify_pdf_location_replays(fixtures):
    sources = (fixtures / f"{CASE}.xml", *(fixtures / "shared-schematron" / f"valitool-pdf-{mode}.xml"
                                          for mode in ("detailed", "compact")))
    for file in sources:
        source = file.read_bytes()
        original = ET.fromstring(source).find("v:validationDetailsPDF/v:details/v:errorLocations", NS)
        transported = to_xml(json.loads(to_json(from_xml(valitool(source)))))
        root = read_report(transported)
        producer = root.find("x:metadata/x:validator", NS)
        mapped = root.find(".//x:detection/x:supplemental/o:locationSet", NS)
        restored = valitool_pdf_locations(mapped)
        if original is None:
            if mapped is not None or restored is not None:
                raise ValueError("Compact PDF replay invented paths or coverage")
            continue
        if (producer.get("name"), mapped.get("origin"), mapped.get("scope")) != ("valitool", "reported", "finding"):
            raise ValueError("PDF path provenance changed")
        if xml_signature(original) != xml_signature(restored):
            raise ValueError("Native PDF path block changed after XML/JSON and export")
        target = ET.Element("supplemental")
        pdf_location_set(target, restored)
        if xml_signature(mapped) != xml_signature(target[0]):
            raise ValueError("ODAR PDF path evidence changed after native reimport")

    # A repeated path can carry separate evidence. Missing count and completeness remain unknown.
    native = ET.fromstring(f'''<errorLocations xmlns="{VALITOOL}" pathFormat="VERAPDF_CONTEXT">
        <errorLocation><path>root/document[0]</path><additionalContext>first context</additionalContext></errorLocation>
        <errorLocation><path>root/document[0]</path><originalErrormessage>second message</originalErrormessage></errorLocation>
    </errorLocations>''')
    target = ET.Element("supplemental")
    pdf_location_set(target, native)
    rebuilt = ET.fromstring(to_xml(json.loads(to_json(from_xml(ET.tostring(target))))))
    if xml_signature(native) != xml_signature(valitool_pdf_locations(rebuilt[0])):
        raise ValueError("Duplicate paths, optional per-path evidence or absent coverage changed")

    # The earlier veraPDF binding remains readable and replays in the same native form.
    source = (fixtures / "verapdf-archival.xml").read_bytes()
    legacy = read_report(verapdf(source))
    legacy.set(VERSION_ATTRIBUTE, "0.8.0")
    for finding in legacy.findall("x:detection", NS):
        supplemental = finding.find("x:supplemental", NS)
        locations = supplemental.find("o:locationSet", NS)
        field = finding.find("x:location", NS)
        field.set(qualified(ODAR, "pdf-context"), locations.find("o:objectLocation", NS).attrib["path"])
        supplemental.remove(locations)
    restored = ET.fromstring(verapdf_native(ET.tostring(legacy)))
    if xml_signature(ET.fromstring(source)) != xml_signature(restored):
        raise ValueError("Legacy veraPDF object path did not survive native replay")
    return len(sources)
