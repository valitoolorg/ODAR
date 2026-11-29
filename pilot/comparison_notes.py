"""Connect the comparison's XML sections to the maintained mapping rows."""

from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import re

from model_catalog import MODEL_ID

from adapters import CVR, ODAR, VALITOOL, XVRL


DOCS = Path(__file__).resolve().parents[1] / "docs"
NS = {"x": XVRL, "v": VALITOOL, "cvr": CVR, "o": ODAR}
CONCEPT = re.compile(r"`([A-Z]+-[0-9]+)`")
LAYERED = {
    "RUN-02": ("validationDateTime", "durationMS"),
    "RUN-03": ("success", "mostSevereErrorLevel"),
    "RUN-04": ("interrupted", "result/validity", "result/success"),
    "DOC-01": ("validationSource", "validationSource/systemID"),
    "DOC-03": ("validationSource/payloadBase64",),
    "CHK-01": ("result", "result/artifactType", "result/artifactPath", "result/durationMS"),
    "CHK-02": ("ves", "ves/vesid"),
    "CHK-04": ("ves/status",),
    "FND-01": ("result/item", "result/item/errorID"),
    "FND-02": ("result/item/errorLevel",),
    "FND-03": ("result/item/errorText", "result/item/errorDateTime"),
    "FND-04": ("result/item/errorLocationObj", "result/item/errorLocation", "result/item/errorFieldName"),
    "FND-05": ("result/item/test", "result/item/exception"),
}
SECTIONS = {
    "valitool": {
        "DOC-01": ("v:fileName", "v:documentNumber"),
        "DOC-02": ("v:documentInfo", "v:documentDateTime", "v:documentSeller"),
        "DOC-03": ("v:originalFileHash", "v:xmlHash"),
        "DOC-04": ("v:validationDetailsPDF", "v:validationDetailsEmbedding", "v:validationDetailsXML"),
        "RUN-01": ("v:checkerVersionPDF", "v:checkerVersionXML", "v:languageCode", "v:disclaimer"),
        "RUN-02": ("v:checkDateTime", "v:checkMode"),
        "RUN-03": ("v:isValid", "v:exitCode"),
        "CHK-02": (".//v:versionFromXML", ".//v:guidelineFromXML", ".//v:versionCode"),
        "CHK-03": ("v:profileOverride",),
        "CHK-07": (".//v:details[v:errorCategory='6000']",),
        "FND-01": (".//v:details", ".//v:errorCode", ".//v:testID"),
        "FND-02": (".//v:errorType", ".//v:errorCategory"),
        "FND-03": (".//v:errorDescription", ".//v:originalErrormessage", ".//v:originalTestmessage"),
        "FND-04": (".//v:lineNumber", ".//v:columnNumber", ".//v:xPath"),
        "FND-06": (".//v:relatedBTList", ".//v:details/v:value"),
        "FND-07": (".//v:calculationData",),
        "FND-08": (".//v:details[v:errorCategory='6000']/v:errorCategory",
                   ".//v:details[v:errorCategory='6000']/v:errorCode"),
        "DEC-01": ("v:assessmentCode",),
        "DEC-02": (".//v:acceptanceImpact", ".//v:vatAssessmentCode"),
    },
    "kosit": {
        "RUN-01": (".//x:validator",),
        "RUN-02": (".//x:timestamp",),
        "RUN-03": (".[@cvr:conformant]",),
        "RUN-04": (".[@cvr:status]", ".//x:digest"),
        "DOC-01": (".//x:document",),
        "DOC-03": (".//cvr:hash", ".//x:context"),
        "CHK-01": (".//x:report", ".//x:creator"),
        "CHK-02": (".//x:schema", ".//x:detection[@cvr:artifact-id]"),
        "CHK-05": (".//x:detection[@cvr:conformance]",),
        "FND-01": (".//x:detection[@code]",),
        "FND-02": (".//x:detection[@severity]",),
        "FND-04": (".//x:location",),
        "DEC-01": (".//x:detection[@cvr:decision]", ".//x:detection[@cvr:decision]/x:message"),
    },
    "phive": LAYERED,
    "phorm": {
        **LAYERED,
        "RUN-05": ("invocationDateTime", "invocationDurationMillis"),
        "DOC-02": ("SenderID", "ReceiverID", "SenderName", "ReceiverName", "BusinessDocumentID"),
        "DOC-04": ("Wrapper", "SyntaxID", "DocTypeID", "ProcessID", "CustomizationID", "ProfileName"),
        "CHK-03": ("VESID", "ves/vesid"),
        "CHK-07": ("result[artifactType='peppol-sbdh']", "result[artifactType='peppol-sbdh']/item"),
    },
    "mustang": {
        "DOC-01": (".[@filename]",),
        "DOC-04": ("pdf", "xml"),
        "RUN-01": (".//validator",),
        "RUN-02": (".[@datetime]", ".//duration"),
        "RUN-03": ("summary",),
        "RUN-04": ("messages/exception[@type='17']",),
        "CHK-02": ("xml/info/version", "xml/info/profile"),
        "CHK-05": ("pdf/summary", "xml/summary"),
        "CHK-06": (".//rules",),
        "CHK-08": ("pdf", "pdf/info/signature"),
        "FND-01": (".//messages/*",),
        "FND-02": (".//messages/*",),
        "FND-04": (".//messages/*",),
    },
    "verapdf": {
        "RUN-01": ("buildInformation", "buildInformation/releaseDetails"),
        "RUN-02": (".//duration",),
        "RUN-03": ("batchSummary",),
        "DOC-01": (".//item", ".//item/name"),
        "CHK-02": (".//validationReport", ".//rule"),
        "CHK-05": (".//validationReport",),
        "CHK-06": (".//details", ".//rule"),
        "FND-01": (".//check",),
        "FND-03": (".//errorMessage",),
        "FND-04": (".//context",),
        "FND-05": (".//rule/description", ".//rule/object", ".//rule/test"),
    },
}


def plain(value):
    value = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", value)
    return value.replace("`", "").replace("\\|", "|")


@lru_cache(maxsize=None)
def notes_for(producer):
    rows = {}
    mapping = (DOCS / "mappings" / f"{producer}.md").read_text(encoding="utf-8")
    for line in mapping.split("## Native report to ODAR", 1)[1].split("## ODAR to native report", 1)[0].splitlines():
        if not line.startswith("|"):
            continue
        cells = [part.strip() for part in re.split(r"(?<!\\)\|", line)[1:-1]]
        if not (len(cells) > 2 and (concept := CONCEPT.fullmatch(cells[2]))):
            continue
        if len(cells) != 10:
            raise ValueError(f"Unexpected {producer} mapping row for {concept[1]}")
        native, _, _, definitions, title, odar, _, _, _, remark = map(plain, cells)
        model_ids = re.findall(MODEL_ID, definitions)
        if native != "—":
            rows.setdefault(concept[1], {"title": title, "native": native, "odar": odar,
                                         "remark": remark, "modelIds": model_ids})
    return rows


@lru_cache(maxsize=1)
def odar_notes():
    model = (DOCS / "model.md").read_text(encoding="utf-8")
    version = model.split("## Versioning and compatibility", 1)[1].strip().splitlines()[0]
    interoperability = (DOCS / "interoperability.md").read_text(encoding="utf-8")
    coverage = next(line for line in interoperability.splitlines()
                    if line.startswith("Record the producer's own outcome"))
    return {
        "ODAR": {"title": "Versioning and compatibility", "odar": "@odar:profileVersion",
                 "remark": plain(version.removeprefix("- "))},
        "XVRL": {"title": "Digest and coverage", "odar": "xvrl:digest",
                 "remark": plain(coverage)},
    }


def section_notes(producer, native):
    notes = defaultdict(list)
    available = notes_for(producer)
    for concept, paths in SECTIONS[producer].items():
        if concept not in available:
            raise ValueError(f"Unknown {producer} mapping concept {concept}")
        for path in paths:
            for element in (native,) if path == "." else native.findall(path, NS):
                if concept not in notes[element]:
                    notes[element].append(concept)
    return notes
