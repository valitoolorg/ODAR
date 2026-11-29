"""The pilot JSON binding for an XML report element tree."""

import json
from xml.dom import Node, minidom

BINDING = "odar-xvrl-tree/0.1"


def parse_xml(source):
    # The pilot accepts UTF-8 fixture XML without a DTD.
    text = source.decode("utf-8-sig")
    if "<!DOCTYPE" in text:
        raise ValueError("DTDs are outside the pilot binding")
    return minidom.parseString(text)


def element_data(element):
    attributes = sorted(
        ([attr.namespaceURI, attr.name, attr.value] for attr in element.attributes.values()),
        key=lambda attr: attr[1],
    )
    content = []
    for child in element.childNodes:
        if child.nodeType == Node.ELEMENT_NODE:
            content.append({"element": element_data(child)})
        elif child.nodeType in (Node.TEXT_NODE, Node.CDATA_SECTION_NODE):
            if content and "text" in content[-1]:
                content[-1]["text"] += child.data
            elif child.data:
                content.append({"text": child.data})
        elif child.nodeType == Node.COMMENT_NODE:
            content.append({"comment": child.data})
        elif child.nodeType == Node.PROCESSING_INSTRUCTION_NODE:
            content.append({"instruction": [child.target, child.data]})
        else:
            raise ValueError(f"Unsupported XML node kind: {child.nodeType}")
    return {"namespace": element.namespaceURI, "name": element.tagName,
            "attributes": attributes, "content": content}


def from_xml(source):
    return {"binding": BINDING, "root": element_data(parse_xml(source).documentElement)}


def _create_element(document, record):
    element = document.createElementNS(record["namespace"], record["name"])
    for namespace, name, value in record["attributes"]:
        element.setAttributeNS(namespace, name, value)
    for item in record["content"]:
        if len(item) != 1:
            raise ValueError("Each content item must have exactly one kind")
        kind, value = next(iter(item.items()))
        if kind == "element":
            node = _create_element(document, value)
        elif kind == "text":
            node = document.createTextNode(value)
        elif kind == "comment":
            node = document.createComment(value)
        elif kind == "instruction":
            node = document.createProcessingInstruction(*value)
        else:
            raise ValueError(f"Unsupported content kind: {kind}")
        element.appendChild(node)
    return element


def to_xml(data):
    if data["binding"] != BINDING:
        raise ValueError("Unsupported report binding")
    document = minidom.Document()
    document.appendChild(_create_element(document, data["root"]))
    encoded = document.toxml(encoding="UTF-8")
    if from_xml(encoded) != data:
        raise ValueError("Invalid namespace, attribute or content representation")
    return encoded


def to_json(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"
