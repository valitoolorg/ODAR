"""Check the batch OpenAPI description against real HTTP traffic and the ODAR XML grammar."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from jsonschema import Draft202012Validator
from openapi_spec_validator import validate as validate_openapi
import yaml

from batch_api import BatchServer, DEMO_BATCH_ID, MAX_REQUEST_BYTES
from binding import from_xml
from build_intake_page import json_decisions
from intake_decision import read_batch
from report_version import read_report
from verify import JING_SHA256, XVRL_SHA256, validate
from verify_batch_api import FIXTURES, request, require, verify_http

SPEC_PATH = Path(__file__).with_name("batch-openapi.json")


class Contract:
    def __init__(self):
        self.spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
        validate_openapi(self.spec)
        yaml_spec = yaml.safe_load(SPEC_PATH.with_suffix(".yaml").read_text(encoding="utf-8"))
        require(self.spec == yaml_spec, "The YAML and JSON OpenAPI contracts differ")
        self.xml_responses = set()
        self.checked_responses = set()

    def resolve(self, entry):
        if "$ref" not in entry:
            return entry
        target = self.spec
        for segment in entry["$ref"].removeprefix("#/").split("/"):
            target = target[segment]
        return target

    def check_schema(self, schema, value):
        validator = Draft202012Validator({**schema, "components": self.spec["components"]})
        validator.validate(value)

    def check_response(self, method, path, status, headers, body, *, request_body=None):
        route = next((template for template in self.spec["paths"] if re.fullmatch(
            re.sub(r"\\\{(\w+)\\\}", r"(?P<\1>[^/]+)", re.escape(template)), path
        )), None)
        require(route is not None, f"Undocumented path: {path}")
        definition = self.spec["paths"][route]
        operation = definition[method.lower()]
        segments = dict(zip(route.split("/"), path.split("/"), strict=True))
        for parameter in map(self.resolve, definition.get("parameters", [])):
            self.check_schema(parameter["schema"], segments["{" + parameter["name"] + "}"])
        response = self.resolve(operation["responses"][str(status)])
        for name, entry in response["headers"].items():
            field = self.resolve(entry)
            if name in headers or field["required"]:
                self.check_schema(field["schema"], headers.get(name))
        media_type = headers.get_content_type()
        schema = response["content"][media_type]["schema"]
        if media_type == "application/json":
            self.check_schema(schema, json.loads(body))
        else:
            self.check_schema(schema, body.decode("utf-8"))
            if schema["$ref"].endswith("/BatchXML"):
                read_batch(body)
            else:
                read_report(body)
            self.xml_responses.add(body)
        if request_body is not None and status == 201:
            self.check_schema(operation["requestBody"]["content"]["application/json"]["schema"], request_body)
        self.checked_responses.add((route, method.lower(), str(status), media_type))

    def check_coverage(self):
        expected = {
            (route, method, status, content_type)
            for route, item in self.spec["paths"].items() for method in ("get", "post") if method in item
            for status, definition in item[method]["responses"].items()
            for content_type in self.resolve(definition)["content"]
        }
        require(expected == self.checked_responses, f"Untested contract responses: {expected - self.checked_responses}")
        return len(expected)

    def check_grammar(self, jing, grammar):
        for path, expected in ((jing, JING_SHA256), (grammar, XVRL_SHA256)):
            require(sha256(path.read_bytes()).hexdigest() == expected, f"Unexpected SHA-256 for {path.name}")
        with TemporaryDirectory() as temp:
            files = []
            for index, body in enumerate(self.xml_responses, 1):
                path = Path(temp) / f"response-{index}.xml"
                path.write_bytes(body)
                files.append(path)
            require(files, "No XML responses were collected")
            checked = validate(jing, grammar, files)
            require(checked.returncode == 0, checked.stdout)
        return len(files)


def verify_examples(server, contract):
    port = server.server_port
    create = contract.spec["paths"]["/batches"]["post"]
    example = create["requestBody"]["content"]["application/json"]["examples"]["singleDocument"]["value"]
    status, headers, xml = request(port, "POST", "/batches", accept="application/xml", body=example,
                                   contract=contract)
    require(status == 201, "The OpenAPI request example was not accepted")
    header, rows = read_batch(xml)
    row, = rows
    require((row["documentRef"], row["disposition"], row["reasonCode"]) ==
            ("doc-001", "accept", "required-checks-passed"), "The OpenAPI example decision changed")

    responses = contract.spec["components"]["responses"]
    created_example = responses["BatchCreated"]["content"]["application/xml"]["examples"]["oneDocument"]["value"]
    require(read_batch(created_example.replace(DEMO_BATCH_ID, header["batchId"]).encode()) == (header, rows),
            "The documented creation example no longer matches the API")
    created_json = responses["BatchCreated"]["content"]["application/json"]["examples"]["oneDocument"]["value"]
    require(json_decisions(json.dumps(created_json).replace(DEMO_BATCH_ID, header["batchId"])) == (header, rows),
            "The documented creation JSON example no longer matches the API")

    route = contract.spec["paths"]["/batches/{batchId}/items/{documentId}/report"]["get"]
    report = contract.resolve(route["responses"]["200"])["content"]
    for media in ("application/json", "application/xml"):
        response_example = report[media]["examples"]["passingReport"]["value"]
        status, _, received = request(port, "GET", row["reportRef"], accept=media, contract=contract)
        received_tree = json.loads(received) if media == "application/json" else from_xml(received)
        example_tree = response_example if media == "application/json" else from_xml(response_example.encode("utf-8"))
        require(status == 200 and received_tree == example_tree, f"{media} evidence differs from its OpenAPI example")

    parameters = contract.spec["components"]["parameters"]
    demo_id = parameters["BatchId"]["schema"]["default"]
    demo_document = parameters["DocumentId"]["schema"]["default"]
    for path, response, example_name in (
        (f"/batches/{demo_id}", "BatchResult", "demoBatch"),
        (f"/batches/{demo_id}/items/{demo_document}/report", "EvidenceReport", "demoEvidence"),
    ):
        for media in ("application/json", "application/xml"):
            sample = responses[response]["content"][media]["examples"][example_name]["value"]
            status, _, received = request(port, "GET", path, accept=media, contract=contract)
            actual = json.loads(received) if media == "application/json" else received.decode()
            require(status == 200 and actual == sample, f"The prefilled {media} example differs from {path}")
    status, _, docs = request(port, "GET", "/docs", accept="text/html")
    require(status == 200 and b"SwaggerUIBundle" in docs and b"batch-openapi.yaml" in docs,
            "The local Swagger UI does not expose the contract and YAML")

    require(request(port, "GET", "/batches/" + "0" * 32, contract=contract)[0] == 404,
            "Unknown batch did not yield 404")
    require(request(port, "GET", row["reportRef"], accept="text/html", contract=contract)[0] == 406,
            "Unsupported evidence representation did not yield 406")
    require(request(port, "POST", "/batches", body=example, accept="text/html", contract=contract)[0] == 406,
            "Unsupported representation did not yield 406 on POST")
    require(request(port, "POST", "/batches", content_length=0, contract=contract)[0] == 411,
            "Missing positive request length did not yield 411")
    require(request(port, "POST", "/batches", content_length=MAX_REQUEST_BYTES + 1, contract=contract)[0] == 413,
            "Oversized submission did not yield 413")
    with patch("batch_api.MAX_BATCHES", len(server.batches)):
        require(request(port, "POST", "/batches", body=example, contract=contract)[0] == 503,
                "Full batch storage did not yield 503")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jing", type=Path, required=True)
    parser.add_argument("--xvrl", type=Path, required=True)
    args = parser.parse_args()
    contract = Contract()
    with BatchServer() as server:
        server.seed_demo(FIXTURES)
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            verify_http(server.server_port, contract)
            verify_examples(server, contract)
        finally:
            server.shutdown()
            worker.join()
    count = contract.check_grammar(args.jing, args.xvrl)
    coverage = contract.check_coverage()
    print(f"OpenAPI validated. All {coverage} documented response combinations and {count} distinct XML responses passed.")


if __name__ == "__main__":
    main()
