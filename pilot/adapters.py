"""Source-specific projections into the XVRL profile used by the pilot."""

from xml.dom import Node
from xml.etree import ElementTree as ET

from binding import parse_xml
from finding_evidence import consolidate_finding
from validation_duration import record_duration
from vocabulary import BATCH_NAMES, CALCULATION_GROUPS, LOCATION_NAMES, PDF_CONTEXT_FORMAT, RULE_NAMES, VALITOOL_NAMES
from rule_catalog import BUYER_REFERENCE, BUYER_REFERENCE_LABEL, BUYER_REFERENCE_XPATH
from report_version import ODAR, PROFILE_VERSION, VERSION_ATTRIBUTE, XVRL, require_supported_version

CVR = "urn:conformatron:cvr:draft"
VALITOOL = "urn:valitool.org:validationreport:2p17"
XML = "http://www.w3.org/XML/1998/namespace"
XMLNS = "http://www.w3.org/2000/xmlns/"
ET.register_namespace("", XVRL)
ET.register_namespace("odar", ODAR)


def qualified(namespace, name):
    return f"{{{namespace}}}{name}"


def xv(parent, name, attributes=None, text=None):
    element = ET.SubElement(parent, qualified(XVRL, name), attributes or {})
    element.text = text
    return element


def od(parent, name, attributes=None, text=None):
    element = ET.SubElement(parent, qualified(ODAR, name), attributes or {})
    element.text = text
    return element


def artifact_hash(parent, subject_ref, algorithm, value, origin):
    return od(parent, "artifactHash", {
        "subjectRefs": subject_ref, "algorithm": algorithm, "origin": origin,
    }, value.lower())


def direct(parent, namespace, name):
    return [child for child in parent.childNodes if child.nodeType == Node.ELEMENT_NODE
            and child.namespaceURI == namespace and child.localName == name]


def kosit(source, reverse=False):
    """Keep native CVR semantics and move extra tools to a legal extension point."""
    document = parse_xml(source)
    root = document.documentElement
    status = root.getAttributeNS(CVR, "status")
    if (root.namespaceURI, root.localName) != (XVRL, "reports") or status not in {
        "COMPLETED", "CANCELLED"
    }:
        raise ValueError("Expected a completed or cancelled KoSIT CVR")
    metadata = document.getElementsByTagNameNS(XVRL, "metadata")
    if reverse:
        require_supported_version(root.getAttributeNS(ODAR, "profileVersion"),
                                  root.getAttributeNS(ODAR, "requiredFeatures"))
        for entry in metadata:
            for wrapper in direct(entry, XVRL, "supplemental"):
                engines = direct(wrapper, ODAR, "additionalValidator")
                if len(engines) == 1 and wrapper.getAttribute("role") == "odar-additional-validator":
                    engine = document.renameNode(engines[0], XVRL, "validator")
                    entry.replaceChild(engine, wrapper)
        for record in list(document.getElementsByTagNameNS(ODAR, "artifactHash")):
            if record.getAttribute("origin") != "reported":
                continue
            algorithm = record.getAttribute("algorithm")
            record.removeAttribute("algorithm")
            record.removeAttribute("origin")
            restored = document.renameNode(record, CVR, "cvr:hash")
            restored.setAttributeNS(CVR, "cvr:algorithm", algorithm)
        digest, = direct(root, XVRL, "digest")
        root.removeChild(digest)
        root.removeAttributeNS(ODAR, "profileVersion")
        if root.hasAttributeNS(ODAR, "requiredFeatures"):
            root.removeAttributeNS(ODAR, "requiredFeatures")
        if not root.getElementsByTagNameNS(ODAR, "*"):
            root.removeAttributeNS(XMLNS, "odar")
    else:
        if (root.getAttributeNS(XMLNS, "odar") not in {"", ODAR}
                or root.hasAttributeNS(ODAR, "profileVersion") or direct(root, XVRL, "digest")):
            raise ValueError("Expected native CVR without ODAR report normalization")
        root.setAttributeNS(XMLNS, "xmlns:odar", ODAR)
        root.setAttributeNS(ODAR, "odar:profileVersion", PROFILE_VERSION)
        for entry in metadata:
            for engine in direct(entry, XVRL, "validator")[1:]:
                wrapper = document.createElementNS(XVRL, "supplemental")
                wrapper.setAttribute("role", "odar-additional-validator")
                entry.replaceChild(wrapper, engine)
                wrapper.appendChild(document.renameNode(engine, ODAR, "odar:additionalValidator"))
        for record in list(document.getElementsByTagNameNS(CVR, "hash")):
            algorithm = record.getAttributeNS(CVR, "algorithm")
            record.removeAttributeNS(CVR, "algorithm")
            normalized = document.renameNode(record, ODAR, "odar:artifactHash")
            normalized.setAttribute("algorithm", algorithm)
            normalized.setAttribute("origin", "reported")
        digest = document.createElementNS(XVRL, "digest")
        source_valid = root.getAttributeNS(CVR, "conformant")
        if source_valid not in {"true", "false"}:
            raise ValueError("Unexpected CVR conformance assertion")
        digest.setAttribute("valid", "partial" if status == "CANCELLED" else source_valid)
        root.appendChild(digest)
    return document.toxml(encoding="UTF-8")


def source_tree(source):
    return ET.fromstring(parse_xml(source).documentElement.toxml())


def check_children(element, allowed):
    unexpected = {child.tag for child in element} - set(allowed)
    if unexpected:
        raise ValueError(f"Unmapped children of {element.tag}: {sorted(unexpected)}")


def report_bytes(root):
    root.set(VERSION_ATTRIBUTE, PROFILE_VERSION)
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def verapdf(source):
    root = ET.Element(qualified(XVRL, "report"))
    metadata = xv(root, "metadata")
    valid, findings = add_verapdf_mrr(root, metadata, source_tree(source))
    xv(root, "digest", {"valid": valid, "error-count": str(findings)})
    return report_bytes(root)


def add_verapdf_mrr(report, metadata, native, document_ref=None):
    if native.tag != "report":
        raise ValueError("Expected a veraPDF MRR")
    check_children(native, {"buildInformation", "jobs", "batchSummary"})
    jobs = native.find("jobs")
    check_children(jobs, {"job"})
    job, = jobs
    check_children(job, {"item", "validationReport", "duration"})
    item = job.find("item")
    check_children(item, {"name"})
    filename = item.findtext("name")
    validation = job.find("validationReport")
    check_children(validation, {"details"})
    valid = validation.get("isCompliant")
    if validation.get("jobEndStatus") != "normal" or valid not in {"true", "false"}:
        raise ValueError("The pilot expects a completed veraPDF validation job")

    build = native.find("buildInformation")
    check_children(build, {"releaseDetails"})
    versions = {entry.get("id"): entry.get("version") for entry in build}
    version = versions.get("apps") or versions.get("core-jakarta")
    validator = xv(metadata, "validator", {"name": "veraPDF"})
    if version:
        validator.set("version", version)
    document = {"href": filename}
    if document_ref is None:
        document_ref = "document-1"
        document[qualified(XML, "id")] = document_ref
    xv(metadata, "document", document)
    xv(metadata, "schema", {"language": "x-pdfa"}, validation.attrib["profileName"])
    detail = xv(metadata, "supplemental")
    od(detail, "artifact", {**item.attrib, "ref": document_ref, "mediaType": "application/pdf"})
    builds = od(detail, "producerBuilds")
    for entry in build:
        od(builds, "build", entry.attrib)
    target = od(detail, "conformanceTarget", {**validation.attrib, "documentRef": document_ref})
    for duration in job.findall("duration"):
        check_children(duration, set())
        record_duration(target, duration, "target", "elapsed-clock")
    batch = native.find("batchSummary")
    check_children(batch, {"validationReports", "featureReports", "repairReports", "duration"})
    summary = od(detail, "batchSummary", batch.attrib)
    for entry in batch:
        if entry.tag == "duration":
            check_children(entry, set())
            record_duration(summary, entry, "batch", "elapsed-clock")
        else:
            od(summary, BATCH_NAMES[entry.tag], entry.attrib, entry.text)

    details = validation.find("details")
    check_children(details, {"rule"})
    rules = od(target, "ruleResults", details.attrib)
    findings = 0
    for rule_index, rule in enumerate(details, 1):
        check_children(rule, {"description", "object", "test", "check"})
        rule_id = f"rule-{rule_index}"
        entry = od(rules, "rule", {**rule.attrib, qualified(XML, "id"): rule_id})
        for name in ("description", "object", "test"):
            od(entry, RULE_NAMES[name], text=rule.findtext(name))
        code = ":".join(rule.attrib[key] for key in ("specification", "clause", "testNumber"))
        for check in rule.findall("check"):
            check_children(check, {"context", "errorMessage"})
            if check.get("status") != "failed":
                raise ValueError("Pilot veraPDF detections cover failed check occurrences")
            findings += 1
            detection = xv(report, "detection", {
                "severity": "error", "code": code, qualified(XML, "id"): f"finding-{findings}",
            })
            xv(detection, "location", {"href": filename})
            xv(detection, "message", text=check.findtext("errorMessage"))
            extra = xv(detection, "supplemental")
            od(extra, "check", {**check.attrib, "ruleRef": rule_id, "documentRef": document_ref})
            context = check.findtext("context")
            if context is not None:
                locations = object_locations(extra, PDF_CONTEXT_FORMAT, "occurrence")
                od(locations, "objectLocation", {"path": context})
    return valid, findings


def valitool_fields(parent, source, names):
    """Retain declared report properties and distinguish empty from missing values."""
    for field in source:
        name = field.tag.removeprefix(qualified(VALITOOL, ""))
        if name not in names:
            continue
        if len(field):
            raise ValueError(f"Expected scalar valitool field: {name}")
        od(parent, VALITOOL_NAMES[name], field.attrib, field.text)


HEADER = {
    "fileName", "documentNumber", "documentDateTime",
    "documentSeller", "documentSellerCountry", "documentBuyerCountry", "checkDateTime",
    "checkMode", "languageCode", "checkerVersionPDF", "checkerVersionXML", "disclaimer",
}
IDENTIFIERS = {
    "sellerID", "sellerVATID", "sellerTaxID", "buyerID", "invoicerID", "invoiceeID",
    "sellerElectronicAddress", "buyerElectronicAddress", "invoicerElectronicAddress",
    "invoiceeElectronicAddress",
}
SOURCE_OUTCOME = {"isValid", "assessmentCode"}
VALITOOL_OUTCOME_SCHEME = "urn:odar:code-list:valitool:validation-outcome"
SCOPES = {
    "validationDetailsPDF": {"isValid", "foundFlavour"},
    "validationDetailsEmbedding": {
        "isValidFileEmbedding", "isValidFilename", "isValidXMP", "canExtractXML",
        "guidelineFromXML", "versionFromXML", "versionCode", "documentTypeFromXML",
        "variantFromXML",
    },
    "validationDetailsXML": {
        "isValidXML", "hasWarnings", "isValidSchema", "isValidNamespaces", "isValidEncoding",
        "isValidCodelists", "isValidProfile", "isValidFormat", "isValidVAT",
        "isValidBusinessRules",
    },
}
FINDING = {
    "errorCounter", "errorType", "errorCategory", "errorDescription", "errorNumber",
    "errorCode", "ruleCategory", "vatAssessmentCode", "acceptanceImpact", "errorProfile",
    "lineNumber", "value", "nodeName", "attributeName", "xPath", "columnNumber",
    "errorTypeDE", "testID", "originalErrormessage", "originalTestmessage",
}
CALCULATION = {
    "calculationData": {"currency", "calculated", "stated", "difference", "tolerance",
                        "toleranceSource", "facturXContributions", "fact"},
    "fact": {"amount", "text", "count", "operand"},
    "operand": {"number", "code"},
}
SEVERITY = {"1": "warning", "2": "error", "3": "info"}
SBDH_CHECKS = {
    "VD-Valitool-171": "header-schema",
    "VD-Valitool-172": "document-id-consistency",
    "VD-Valitool-173": "process-id-consistency",
    "BR-SBDH-1": "billing-receiver",
    "BR-SBDH-2": "billing-sender",
    "BR-SBDH-3": "self-billing-receiver",
    "BR-SBDH-4": "self-billing-sender",
}
V = "{" + VALITOOL + "}"


def valitool_children(element, names):
    check_children(element, {V + name for name in names})


def require_empty_extension(element):
    extension = element.find(V + "extension")
    if extension is not None and (len(extension) or extension.attrib or (extension.text or "").strip()):
        raise ValueError("Non-empty valitool extensions need explicit mappings")


def calculation(parent, source):
    name = source.tag.removeprefix(V)
    entry = od(parent, CALCULATION_GROUPS[name], source.attrib)
    valitool_children(source, CALCULATION[name])
    valitool_fields(entry, source, CALCULATION[name] - CALCULATION.keys())
    for child in source:
        if child.tag.removeprefix(V) in CALCULATION:
            calculation(entry, child)


def object_locations(parent, path_format, scope, attributes=None):
    return od(parent, "locationSet", {"format": path_format, "scope": scope, "origin": "reported", **(attributes or {})})


def pdf_location_set(parent, native):
    valitool_children(native, {"errorLocation"})
    attributes = {}
    for key in ("failedChecks", "complete"):
        if key in native.attrib:
            attributes[key] = native.attrib[key]
    result = object_locations(parent, native.attrib["pathFormat"], "finding", attributes)
    for entry in native:
        valitool_children(entry, {"path", "additionalContext", "originalErrormessage"})
        path = entry.findtext(V + "path")
        if not path:
            raise ValueError("PDF object location is missing its path")
        location = od(result, "objectLocation", {"path": path})
        for source, name in LOCATION_NAMES.items():
            node = entry.find(V + source)
            if node is not None:
                od(location, name, text=node.text)


def valitool_detection(report, detail, occurrence, language, href, envelope_ref, profile, *, pdf=False):
    valitool_children(detail, FINDING | {"relatedBTList", "calculationData"} | ({"errorLocations"} if pdf else set()))
    code = detail.findtext(V + "errorCode")
    detection = xv(report, "detection", {
        "severity": SEVERITY[detail.findtext(V + "errorType")],
        "code": code,
        qualified(XML, "id"): occurrence,
    })
    location = {}
    for source_name, location_name in (("lineNumber", "line"), ("columnNumber", "column")):
        number = detail.findtext(V + source_name)
        if number and int(number) > 0:
            location[location_name] = str(int(number))
    shared_rule = (code == BUYER_REFERENCE and profile == "DE-X-3p0p0-UI"
                   and detail.findtext(V + "xPath") == "/Invoice")
    if shared_rule:
        location["xpath"] = BUYER_REFERENCE_XPATH
    if location:
        xv(detection, "location", {**location, "href": href})
    xv(detection, "message", {qualified(XML, "lang"): language},
       detail.findtext(V + "errorDescription"))
    supplemental = xv(detection, "supplemental")
    if shared_rule:
        od(supplemental, "ruleLabel", {qualified(XML, "lang"): "en"}, BUYER_REFERENCE_LABEL)
    values = od(supplemental, "findingEvidence")
    valitool_fields(values, detail, FINDING)
    consolidate_finding(detection, values, same_message=True, same_rule=True)
    locations = detail.find(V + "errorLocations")
    if locations is not None:
        pdf_location_set(supplemental, locations)
    if envelope_ref and code in SBDH_CHECKS:
        od(supplemental, "envelopeFinding", {
            "family": "sbdh", "kind": SBDH_CHECKS[code],
            "subjectRefs": envelope_ref if code == "VD-Valitool-171" else f"{envelope_ref} payload",
        })
    elif detail.findtext(V + "errorCategory") == "6000":
        od(supplemental, "envelopeFinding", {"kind": "transport-envelope"})
    related = detail.find(V + "relatedBTList")
    if related is not None:
        valitool_children(related, {"relatedBT"})
        valitool_fields(od(values, "relatedTerms"), related, {"relatedBT"})
    data = detail.find(V + "calculationData")
    if data is not None:
        calculation(values, data)


def valitool(source):
    native = source_tree(source)
    legacy = "{urn:valitool.org:validationreport:2p16}"
    contract = native.tag.split("}", 1)[0][1:]
    if native.tag == legacy + "validationReport":
        for element in native.iter():
            if element.tag.startswith(legacy):
                element.tag = V + element.tag[len(legacy):]
    if native.tag != V + "validationReport":
        raise ValueError("Expected a supported valitool report")
    valitool_children(native, HEADER | SOURCE_OUTCOME | SCOPES.keys() |
                     {"documentInfo", "extension", "profileOverride", "originalFileHash", "xmlHash", "exitCode"})
    require_empty_extension(native)
    root = ET.Element(qualified(XVRL, "reports"))
    metadata = xv(root, "metadata")
    xv(metadata, "timestamp", text=native.findtext(V + "checkDateTime"))
    xv(metadata, "validator", {"name": "valitool"})
    filename = native.findtext(V + "fileName")
    xv(metadata, "document", {"href": filename, qualified(XML, "id"): "input"})
    supplemental = xv(metadata, "supplemental")
    source_data = od(supplemental, "sourceReport", {"contract": contract})
    artifacts = od(source_data, "artifacts")
    wrapped_xml = any(field.text in SBDH_CHECKS for field in native.findall(
        f"{V}validationDetailsXML/{V}details/{V}errorCode"
    ))
    has_pdf = native.find(V + "validationDetailsPDF") is not None
    input_role = "sbd-envelope" if wrapped_xml and not has_pdf else "input"
    od(artifacts, "artifact", {"ref": "input", "role": input_role})
    override = native.find(V + "profileOverride")
    if override is not None:
        selection = od(source_data, "profileSelection")
        od(selection, "appliedProfile", text=override.text)
    extraction = native.findtext(f"{V}validationDetailsEmbedding/{V}canExtractXML")
    payload_ref = "input"
    payload_href = filename
    envelope_ref = None
    if wrapped_xml:
        payload_ref = "payload"
        envelope_ref = "envelope" if has_pdf else "input"
        if has_pdf:
            payload_href = "urn:example:odar:artifact:sbd-envelope"
            od(artifacts, "artifact", {qualified(XML, "id"): envelope_ref, "parentRef": "input",
                                      "href": payload_href, "role": "sbd-envelope"})
        od(artifacts, "artifact", {qualified(XML, "id"): payload_ref, "parentRef": envelope_ref,
                                  "role": "sbd-payload"})
    elif has_pdf:
        payload_ref = "payload"
        payload_href = "urn:example:odar:artifact:embedded-xml"
        od(artifacts, "artifact", {
            qualified(XML, "id"): payload_ref, "href": payload_href, "parentRef": "input",
            "role": "embedded-xml", "sourceExtraction": extraction,
            "presence": "confirmed" if extraction == "true" else "unconfirmed",
        })
    records = dict.fromkeys(
        (ref, value.strip().lower())
        for field, ref in (("originalFileHash", "input"), ("xmlHash", payload_ref))
        if (value := native.findtext(V + field)) and value.strip()
    )
    for ref, value in records:
        artifact_hash(supplemental, ref, "sha-256", value, "reported")
    valitool_fields(od(source_data, "reportMetadataEvidence"), native, HEADER)
    valitool_fields(od(source_data, "sourceOutcome"), native, SOURCE_OUTCOME)
    outcome_code = native.findtext(V + "exitCode")
    if outcome_code is not None:
        od(supplemental, "primaryValidationOutcomeCode", {"scheme": VALITOOL_OUTCOME_SCHEME}, outcome_code)
    identifiers = native.find(V + "documentInfo")
    if identifiers is not None:
        valitool_children(identifiers, IDENTIFIERS)
        valitool_fields(od(source_data, "identifiers"), identifiers, IDENTIFIERS)
    language = native.findtext(V + "languageCode")
    profile = native.findtext(f"{V}validationDetailsEmbedding/{V}versionCode")
    for name, fields in SCOPES.items():
        scope = native.find(V + name)
        if scope is None:
            continue
        valitool_children(scope, fields | {"extension", "details"})
        require_empty_extension(scope)
        report = xv(root, "report")
        metadata = xv(report, "metadata")
        references = {
            "validationDetailsPDF": "input",
            "validationDetailsEmbedding": f"input {envelope_ref or payload_ref}" if has_pdf else "input",
            "validationDetailsXML": payload_ref,
        }
        scope_data = od(xv(metadata, "supplemental"), "checkScope", {
            "name": name, "subjectRefs": references[name],
            "kind": {"validationDetailsPDF": "pdf", "validationDetailsEmbedding": "embedding",
                     "validationDetailsXML": "xml"}[name],
        })
        valitool_fields(scope_data, scope, fields)
        for index, detail in enumerate(scope.findall(V + "details"), 1):
            xml_scope = name == "validationDetailsXML"
            href = payload_href if xml_scope else filename
            valitool_detection(report, detail, f"{name}-{index}", language, href,
                               envelope_ref if xml_scope else None, profile if xml_scope else None,
                               pdf=name == "validationDetailsPDF")
        # Producer flags are preserved in the scope, without inferring coverage.
        xv(report, "digest", {"valid": "undetermined"})
    xv(root, "digest", {"valid": "undetermined"})
    return report_bytes(root)
