"""Version gate for the ODAR profile carried by both wire bindings."""

from xml.etree import ElementTree as ET

from binding import parse_xml

XVRL = "http://www.xproc.org/ns/xvrl"
ODAR = "urn:example:odar:xvrl-pilot:0.1"
PROFILE_VERSION = "0.10.0"
SUPPORTED_PROFILE_VERSIONS = {"0.1.0", "0.2.0", "0.3.0", "0.4.0", "0.5.0", "0.6.0", "0.7.0", "0.8.0", "0.9.0", PROFILE_VERSION}
VERSION_ATTRIBUTE = f"{{{ODAR}}}profileVersion"
REQUIRED_FEATURES_ATTRIBUTE = f"{{{ODAR}}}requiredFeatures"


def require_supported_version(version, required_features=""):
    if not version:
        raise ValueError("ODAR profile version is missing")
    if version not in SUPPORTED_PROFILE_VERSIONS:
        raise ValueError(f"Unsupported ODAR profile version: {version}")
    if required_features.split():
        raise ValueError(f"Unsupported required ODAR features: {required_features}")


def read_report(source):
    """Read ODAR report semantics only after checking the profile marker."""
    root = ET.fromstring(parse_xml(source).documentElement.toxml())
    if root.tag not in {f"{{{XVRL}}}reports", f"{{{XVRL}}}report"}:
        raise ValueError("Expected an XVRL report or report group")
    require_supported_version(root.get(VERSION_ATTRIBUTE), root.get(REQUIRED_FEATURES_ATTRIBUTE, ""))
    return root
