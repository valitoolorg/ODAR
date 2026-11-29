"""Loopback HTTP prototype for ODAR intake decisions on submitted evidence reports."""

import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from uuid import uuid4
from xml.parsers.expat import ExpatError

from binding import from_xml, to_json, to_xml
from intake_decision import AssessmentInput, ID, binding_pair, build_batch

MEDIA_TYPES = ("application/json", "application/xml")
BATCH_ROUTE = re.compile(r"/batches/([a-f0-9]{32})(?:/items/([A-Za-z_][A-Za-z0-9_.-]*)/report)?")
MAX_REQUEST_BYTES = 4 * 1024 * 1024
MAX_ITEMS = 32
MAX_BATCHES = 32
DEMO_BATCH_ID = "00000000000000000000000000000001"


def response_type(accept):
    ranges = []
    for item in (accept or "*/*").split(","):
        media, *parameters = (piece.strip().lower() for piece in item.split(";"))
        quality = 1.0
        for parameter in parameters:
            name, _, value = parameter.partition("=")
            if name.strip() == "q":
                try:
                    quality = float(value)
                except ValueError:
                    quality = 0.0
        ranges.append((media, quality if 0.0 <= quality <= 1.0 else 0.0))
    choices = {}
    for media in MEDIA_TYPES:
        specificity = ("*/*", "application/*", media)
        matches = [(specificity.index(pattern), score) for pattern, score in ranges if pattern in specificity]
        choices[media] = max(matches, default=(-1, 0.0))[1]
    preferred = max(choices, key=choices.get)
    return preferred if choices[preferred] else None


def submission(body, batch_id):
    payload = json.loads(body)
    if not isinstance(payload, dict) or set(payload) != {"items"}:
        raise ValueError("Expected a request object with an items array")
    items = payload["items"]
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_ITEMS:
        raise ValueError(f"Submit between 1 and {MAX_ITEMS} items")
    inputs = []
    reports = {}
    for item in items:
        if not isinstance(item, dict) or set(item) != {"documentId", "scopeRef", "scopeConfirmed", "report"}:
            raise ValueError("Each item needs documentId, scopeRef, scopeConfirmed and report")
        document_id, scope_ref, confirmed = (item[name] for name in ("documentId", "scopeRef", "scopeConfirmed"))
        if (not isinstance(document_id, str) or not ID.fullmatch(document_id)
                or not isinstance(scope_ref, str) or not scope_ref.strip() or not isinstance(confirmed, bool)):
            raise ValueError("Invalid document identifier or scope evidence")
        if document_id in reports:
            raise ValueError("Duplicate document identifier")
        xml = to_xml(item["report"])
        report_ref = f"/batches/{batch_id}/items/{document_id}/report"
        inputs.append(AssessmentInput(document_id, report_ref, scope_ref, xml, scope_confirmed=confirmed))
        reports[document_id] = (xml, to_json(from_xml(xml)).encode("utf-8"))
    xml = build_batch(batch_id, inputs)
    return (xml, binding_pair(xml).encode("utf-8")), reports


class BatchServer(HTTPServer):
    """Keep bounded in-memory results for a locally trusted integration."""

    def __init__(self, port=0):
        self.batches = {}
        super().__init__(("127.0.0.1", port), BatchHandler)

    def seed_demo(self, fixtures):
        body = json.dumps(demo_payload(fixtures)).encode("utf-8")
        self.batches[DEMO_BATCH_ID] = submission(body, DEMO_BATCH_ID)

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(10)
        return connection, address


class BatchHandler(BaseHTTPRequestHandler):
    def send_payload(self, status, content_type, body, location=None):
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Vary", "Accept")
        if location:
            self.send_header("Location", location)
        self.end_headers()
        self.wfile.write(body)

    def error_response(self, status, message):
        self.send_payload(status, "application/json", json.dumps({"error": message}).encode("utf-8"))

    def send_report(self, status, data, media_type, location=None):
        xml, wire_json = data
        self.send_payload(status, media_type, xml if media_type == "application/xml" else wire_json, location)

    def do_POST(self):
        if urlsplit(self.path).path != "/batches":
            self.error_response(404, "Unknown endpoint")
            return
        media = response_type(self.headers.get("Accept"))
        if media is None:
            self.error_response(406, "Choose application/xml or application/json")
            return
        if self.headers.get_content_type() != "application/json":
            self.error_response(415, "Submit application/json")
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = 0
        if length <= 0:
            self.error_response(411, "Supply a positive Content-Length")
            return
        if length > MAX_REQUEST_BYTES:
            self.error_response(413, "Submission is too large")
            return
        if len(self.server.batches) >= MAX_BATCHES:
            self.error_response(503, "Prototype batch storage is full")
            return
        batch_id = uuid4().hex
        try:
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("Incomplete submission")
            batch, reports = submission(body, batch_id)
        except (ExpatError, KeyError, ValueError, TypeError, AttributeError, RecursionError, TimeoutError):
            self.error_response(400, "Invalid batch or ODAR evidence")
            return
        self.server.batches[batch_id] = (batch, reports)
        self.send_report(201, batch, media, f"/batches/{batch_id}")

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/docs":
            from openapi_ui import render_openapi

            self.send_payload(200, "text/html", render_openapi(local=True).encode("utf-8"))
            return
        match = BATCH_ROUTE.fullmatch(path)
        if match is None or match[1] not in self.server.batches:
            self.error_response(404, "Unknown batch or endpoint")
            return
        batch, reports = self.server.batches[match[1]]
        data = batch if match[2] is None else reports.get(match[2])
        if data is None:
            self.error_response(404, "Unknown document")
            return
        media = response_type(self.headers.get("Accept"))
        if media is None:
            self.error_response(406, "Choose application/xml or application/json")
            return
        self.send_report(200, data, media)


def demo_payload(fixtures):
    from build_intake_page import demo_inputs

    return {"items": [
        {"documentId": item.document_id, "scopeRef": item.scope_ref, "scopeConfirmed": item.scope_confirmed,
         "report": from_xml(item.report)}
        for item in demo_inputs(fixtures)
    ]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--demo", action="store_true", help="Load the example batch used in Swagger UI")
    parser.add_argument("--demo-request", action="store_true", help="Print the tested submission JSON to stdout")
    args = parser.parse_args()
    fixtures = Path(__file__).resolve().parent / "fixtures"
    if args.demo_request:
        print(json.dumps(demo_payload(fixtures), indent=2))
        return
    with BatchServer(args.port) as server:
        if args.demo:
            server.seed_demo(fixtures)
        print(f"ODAR Batch API listening on http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
