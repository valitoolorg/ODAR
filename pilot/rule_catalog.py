"""Reviewed rule identities used by the renderer proof."""

UBL_INVOICE = "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
XRECHNUNG_PROFILE = "urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0"
BUYER_REFERENCE = "BR-DE-15"
BUYER_REFERENCE_LABEL = "The invoice must contain a buyer reference (BT-10)."
BUYER_REFERENCE_XPATH = f"/Q{{{UBL_INVOICE}}}Invoice[1]"
BUYER_REFERENCE_TEST = "cbc:BuyerReference[boolean(normalize-space(.))]"
