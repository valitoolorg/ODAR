"""Exercise the batch API over real HTTP requests on loopback."""

from functools import partial
from http.client import HTTPConnection
import json
from pathlib import Path
from threading import Thread

from batch_api import BatchServer, demo_payload
from binding import from_xml
from build_intake_page import json_decisions, verify_decision_batch
from intake_decision import read_batch

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def request(port, method, path, *, accept="application/json", body=None, content_type="application/json",
            content_length=None, contract=None):
    headers = {"Accept": accept}
    if body is not None or content_length is not None:
        headers["Content-Type"] = content_type
    if content_length is not None:
        headers["Content-Length"] = str(content_length)
    serialized = json.dumps(body).encode("utf-8") if body is not None else None
    connection = HTTPConnection("127.0.0.1", port, timeout=12)
    try:
        connection.request(method, path, body=serialized, headers=headers)
        response = connection.getresponse()
        result = response.status, response.headers, response.read()
        if contract is not None:
            contract.check_response(method, path, *result, request_body=body)
        return result
    finally:
        connection.close()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def verify_http(port, contract=None):
    send = partial(request, port, contract=contract)
    payload = demo_payload(FIXTURES)
    _, _, expected = verify_decision_batch(FIXTURES)
    status, headers, xml = send("POST", "/batches", accept="application/xml", body=payload)
    require(status == 201 and headers.get_content_type() == "application/xml" and headers["Location"],
            "POST failed to create and return the XML batch")
    location = headers["Location"]
    header, decisions = read_batch(xml)
    require(location == f"/batches/{header['batchId']}", "The Location header does not identify the created batch")
    status, headers, wire_json = send("GET", location)
    require(status == 200 and headers.get_content_type() == "application/json" and headers["Vary"] == "Accept",
            "GET failed to return the same batch as JSON")
    require((header, decisions) == json_decisions(wire_json), "HTTP representations disagree on batch decisions")
    fields = ("documentRef", "documentHref", "disposition", "reasonCode", "technicalValidity", "scopeRef", "scopeConfirmed")
    require([tuple(row[key] for key in fields) for row in decisions] ==
            [tuple(row[key] for key in fields) for row in expected], "Unexpected batch disposition or source reference")

    status, headers, xml_get = send("GET", location, accept="application/json;q=0.2, application/xml;q=0.8")
    require(status == 200 and headers.get_content_type() == "application/xml" and xml_get == xml,
            "XML GET differs from XML POST or did not honor the requested preference")
    status, headers, _ = send("GET", location, accept="application/json;q=0, */*;q=1")
    require(status == 200 and headers.get_content_type() == "application/xml", "Excluded JSON was selected")

    for decision, source in zip(decisions, payload["items"], strict=True):
        ref = decision["reportRef"]
        require(ref == f"{location}/items/{source['documentId']}/report", "An evidence reference points to the wrong item")
        xml_status, xml_headers, report_xml = send("GET", ref, accept="application/xml")
        json_status, json_headers, report_json = send("GET", ref)
        require(xml_status == json_status == 200 and xml_headers.get_content_type() == "application/xml"
                and json_headers.get_content_type() == "application/json", "A report reference could not be resolved in both formats")
        require(from_xml(report_xml) == json.loads(report_json) == source["report"], "Evidence report changed in HTTP transport")

    require(send("GET", location, accept="text/html")[0] == 406, "Unsupported response type was accepted")
    require(send("GET", f"{location}/items/missing/report")[0] == 404, "Unknown document was not rejected")
    require(send("POST", "/batches", body={"items": [payload["items"][0]] * 2})[0] == 400,
            "Duplicate document references were accepted")
    require(send("POST", "/batches", body=payload, content_type="text/plain")[0] == 415,
            "Unsupported submission type was accepted")

    unconfirmed = {**payload["items"][0], "scopeConfirmed": False}
    status, headers, review = send("POST", "/batches", body={"items": [unconfirmed]})
    require(status == 201 and headers.get_content_type() == "application/json", "JSON POST failed")
    _, rows = json_decisions(review)
    row, = rows
    require((row["disposition"], row["reasonCode"]) == ("manual-review", "required-scope-unconfirmed"),
            "An unconfirmed scope was accepted over HTTP")


def main():
    with BatchServer() as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            verify_http(server.server_port)
        finally:
            server.shutdown()
            worker.join()
    print("HTTP XML and JSON agree on all three documents, decisions, reasons and evidence report references.")


if __name__ == "__main__":
    main()
