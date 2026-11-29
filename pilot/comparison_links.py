"""Field and scope correspondences for the supported pilot fixture mappings."""

from collections import defaultdict, deque

from vocabulary import matching_names
from adapters import ODAR, VALITOOL, XML, XVRL, qualified
from shared_schematron import RULE, SCHEMA

NS = {"x": XVRL, "o": ODAR, "v": VALITOOL, "xml": XML}


def name(node):
    return node.tag.split("}", 1)[-1]


class Links:
    def __init__(self):
        self.pairs = defaultdict(set)

    def add(self, original, *targets):
        if original is not None:
            self.pairs[original].update(target for target in targets if target is not None)

    def fields(self, original, target):
        """Match named records while respecting order for repeated fields."""
        if original is None or target is None:
            return
        self.add(original, target)
        slots = defaultdict(deque)
        for child in target:
            slots[name(child)].append(child)
        for child in original:
            original_name = name(child)
            labels = matching_names(original_name)
            for label in (original_name, *sorted(labels - {original_name})):
                if slots[label]:
                    self.fields(child, slots[label].popleft())
                    break

    def core_finding(self, original, finding, *, severity, code, message):
        self.add(original, finding)
        self.add(original.find(severity, NS), finding)
        self.add(original.find(code, NS), finding)
        self.add(original.find(message, NS), finding.find("x:message", NS))


def kosit_links(links, native, odar):
    if native.tag == qualified(XVRL, "validator") and odar.tag == qualified(XVRL, "supplemental"):
        odar = odar.find("o:additionalValidator", NS)
    links.add(native, odar)
    # The adapter appends the ODAR-only root digest after all original children.
    original_children = list(native)
    target_children = list(odar)
    if native.tag == qualified(XVRL, "reports"):
        target_children = target_children[:len(original_children)]
    for child, target in zip(original_children, target_children, strict=True):
        kosit_links(links, child, target)


def kosit_partial_links(links, native, odar):
    links.fields(native.find("x:metadata", NS), odar.find("x:metadata", NS))
    summary = odar.find("x:metadata/x:supplemental", NS)
    coverage = summary.find("o:executionCoverage", NS)
    links.add(native, coverage, odar.find("x:digest", NS))
    for stage in native.findall("x:report", NS):
        if stage.find("x:metadata/x:creator[@name='apply-rules']", NS) is None:
            continue
        schema = stage.find("x:metadata/x:schema", NS)
        if schema.attrib["href"] == SCHEMA:
            original = stage.find(f"x:detection[@code='{RULE}']", NS)
            detection = odar.find("x:detection", NS)
            links.add(stage, summary.find("o:check", NS), detection)
            links.add(schema, odar.find("x:metadata/x:schema", NS))
            links.add(original, detection)
            links.add(original.find("x:message", NS), detection.find("x:message", NS))
            links.add(original.find("x:context/x:location", NS), detection.find("x:location", NS))
        else:
            entry = coverage.find(f"o:checkExecution[@ruleset='{schema.attrib['href']}']", NS)
            for node in (stage, schema, stage.find("x:digest", NS), stage.find("x:detection", NS),
                         stage.find("x:detection/x:message", NS)):
                links.add(node, entry)


def valitool_links(links, native, odar):
    source = odar.find("x:metadata/x:supplemental/o:sourceReport", NS)
    for path in ("o:reportMetadataEvidence", "o:sourceOutcome"):
        links.fields(native, source.find(path, NS))
    links.add(native.find("v:profileOverride", NS), source.find("o:profileSelection/o:appliedProfile", NS))
    links.fields(native.find("v:documentInfo", NS), source.find("o:identifiers", NS))
    links.add(native.find("v:fileName", NS), odar.find("x:metadata/x:document", NS))
    links.add(native.find("v:exitCode", NS),
              odar.find("x:metadata/x:supplemental/o:primaryValidationOutcomeCode", NS))
    hashes = odar.findall("x:metadata/x:supplemental/o:artifactHash", NS)
    payload = source.find("o:artifacts/o:artifact[@xml:id='payload']", NS)
    payload_ref = "input" if payload is None else "payload"
    for field, ref in (("originalFileHash", "input"), ("xmlHash", payload_ref)):
        value = native.find(f"v:{field}", NS)
        if value is not None and value.text:
            links.add(value, *(record for record in hashes
                               if record.get("subjectRefs") == ref and record.text == value.text.strip().lower()))
    links.add(native.find("v:checkDateTime", NS), odar.find("x:metadata/x:timestamp", NS))
    for report in odar.findall("x:report", NS):
        scope = report.find("x:metadata/x:supplemental/o:checkScope", NS)
        original_scope = native.find("v:" + scope.attrib["name"], NS)
        links.fields(original_scope, scope)
        links.add(original_scope, report)
        for item, finding in zip(original_scope.findall("v:details", NS),
                                 report.findall("x:detection", NS), strict=True):
            data = finding.find("x:supplemental/o:findingEvidence", NS)
            links.fields(item, data)
            links.core_finding(item, finding, severity="v:errorType", code="v:errorCode",
                               message="v:errorDescription")
            location = finding.find("x:location", NS)
            for field in ("v:lineNumber", "v:columnNumber"):
                links.add(item.find(field, NS), location)
            locations = finding.find("x:supplemental/o:locationSet", NS)
            native_locations = item.find("v:errorLocations", NS)
            if native_locations is not None:
                links.add(native_locations, locations)
                for entry, mapped in zip(native_locations.findall("v:errorLocation", NS),
                                         locations.findall("o:objectLocation", NS), strict=True):
                    links.fields(entry, mapped)
                    links.add(entry.find("v:path", NS), mapped)
            related = item.find("v:relatedBTList", NS)
            links.fields(related, data.find("o:relatedTerms", NS))
            envelope = finding.find("x:supplemental/o:envelopeFinding", NS)
            links.add(item.find("v:errorCode", NS), envelope)
            links.add(item.find("v:errorCategory", NS), envelope)


def layered_links(links, native, odar):
    source = odar.find("x:metadata/x:supplemental", NS)
    for group in ("runEvidence", "serviceInvocation", "documentDetection"):
        links.fields(native, source.find("o:" + group, NS))
    links.fields(native.find("validationSource"), source.find("o:sourceEvidence", NS))
    links.add(native.find("validationSource/payloadBase64"), source.find("o:artifactHash", NS))
    links.fields(native.find("ves"), source.find("o:ruleset", NS))
    links.add(native.find("validationSource/systemID"), odar.find("x:metadata/x:document", NS))
    links.add(native.find("validationDateTime"), odar.find("x:metadata/x:timestamp", NS))
    links.add(native.find("Wrapper"), source.find("o:artifact[@role='wrapped-xml']", NS))
    for layer, report in zip(native.findall("result"), odar.findall("x:report", NS), strict=True):
        links.add(layer, report)
        links.fields(layer, report.find("x:metadata/x:supplemental/o:check", NS))
        schema = report.find("x:metadata/x:schema", NS)
        links.add(layer.find("artifactPath"), schema)
        links.add(layer.find("artifactType"), schema)
        links.add(layer.find("validity"), report.find("x:digest", NS))
        for item, finding in zip(layer.findall("item"), report.findall("x:detection", NS), strict=True):
            links.fields(item, finding.find("x:supplemental/o:findingEvidence", NS))
            links.core_finding(item, finding, severity="errorLevel", code="errorID", message="errorText")
            links.add(item.find("errorFieldName"),
                      finding.find("x:supplemental/o:locationSet/o:objectLocation", NS))
            original_location = item.find("errorLocationObj")
            mapped_location = finding.find("x:location", NS)
            if original_location is not None:
                links.add(original_location, mapped_location)
                for component in original_location:
                    links.add(component, mapped_location)


def mustang_links(links, native, odar):
    metadata = odar.find("x:metadata", NS)
    links.add(native, metadata.find("x:document", NS))
    links.add(native.find("summary"), metadata.find("x:supplemental/o:runEvidence", NS))
    for report in odar.findall("x:report", NS):
        scope = report.find("x:metadata/x:supplemental/o:checkScope", NS)
        section = scope.attrib["name"]
        original = native if section == "run" else native.find(section)
        if section != "run":
            links.add(original, report, scope)
            links.add(original.find("summary"), scope, report.find("x:digest", NS))
        links.fields(original.find("info"), scope.find("o:checkEvidence", NS))
        links.add(original.find("info/validator"), metadata.find("x:validator", NS))
        links.add(original, scope.find("o:embeddedReport", NS))
        links.add(original.find("messages"), report)
        for item, finding in zip(original.findall("messages/*"), report.findall("x:detection", NS), strict=True):
            links.add(item, finding, finding.find("x:message", NS),
                      finding.find("x:supplemental/o:findingEvidence", NS))


def verapdf_links(links, native, odar):
    metadata = odar.find("x:metadata", NS)
    extra = metadata.find("x:supplemental", NS)
    build = extra.find("o:producerBuilds", NS)
    links.add(native.find("buildInformation"), build)
    for release, mapped in zip(native.findall("buildInformation/releaseDetails"), build, strict=True):
        links.add(release, mapped)
        if release.get("id") == "apps":
            links.add(release, metadata.find("x:validator", NS))
    job = native.find("jobs/job")
    item = job.find("item")
    links.add(item, extra.find("o:artifact", NS))
    links.add(item.find("name"), metadata.find("x:document", NS))
    validation = job.find("validationReport")
    target = extra.find("o:conformanceTarget", NS)
    links.add(native.find("jobs"), target)
    links.add(job, target)
    links.add(validation, target, odar.find("x:digest", NS), metadata.find("x:schema", NS))
    links.fields(native.find("batchSummary"), extra.find("o:batchSummary", NS))
    links.add(job.find("duration"), target.find("o:validationDuration", NS))
    details = validation.find("details")
    rules = target.find("o:ruleResults", NS)
    links.add(details, rules)
    for rule, mapped in zip(details.findall("rule"), rules, strict=True):
        links.fields(rule, mapped)
    checks = details.findall("rule/check")
    for check, finding in zip(checks, odar.findall("x:detection", NS), strict=True):
        links.add(check, finding, finding.find("x:supplemental/o:check", NS))
        links.add(check.find("context"), finding.find("x:supplemental/o:locationSet/o:objectLocation", NS))
        links.add(check.find("errorMessage"), finding.find("x:message", NS))


def correspondences(producer, native, odar):
    links = Links()
    links.add(native, odar)
    mapper = {
        "valitool": valitool_links,
        "kosit": kosit_partial_links if odar.tag == qualified(XVRL, "report") else kosit_links,
        "phive": layered_links,
        "phorm": layered_links,
        "mustang": mustang_links,
        "verapdf": verapdf_links,
    }[producer]
    mapper(links, native, odar)
    return links.pairs
