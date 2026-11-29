"""Read the semantic catalogue directly from docs/model.md."""

from dataclasses import dataclass
import re

MODEL_ID = r"(?:BG|BT)-ODAR-[0-9]+"
MODEL_ANCHOR = MODEL_ID.lower()
CATALOG_ROW = re.compile(
    rf'^\| <a id="({MODEL_ANCHOR})"></a>(\*\*BG-ODAR-\d+\*\*|BT-ODAR-\d+) \| ([1-9]\d*) \| (\d+\.\.(?:\d+|n)) \|'
)
MODEL_LINK = re.compile(rf"\[([^\]]+)\]\(#({MODEL_ANCHOR})\)")


@dataclass(frozen=True)
class Term:
    identifier: str
    level: int
    cardinality: str
    name: str
    description: str
    usage: str
    datatype: str
    bindings: tuple[str, ...]

    @property
    def anchor(self):
        return self.identifier.lower()


def read_catalog(path):
    terms = {}
    previous_level = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        match = CATALOG_ROW.match(line)
        if not match:
            if re.match(r"^\| (?:<a id=\"(?:bg|bt)-|(?:BG|BT)-)", line):
                raise ValueError(f"Invalid semantic catalogue row: {line}")
            continue
        anchor, label, level, cardinality = match.groups()
        identifier = label.strip("*")
        level = int(level)
        low, high = cardinality.split("..")
        if (anchor != identifier.lower() or identifier in terms or level > previous_level + 1
                or (high != "n" and int(low) > int(high))):
            raise ValueError(f"Invalid semantic catalogue ID, level or cardinality: {line}")
        _, _, _, name, description, usage, datatype, bindings = [
            cell.strip() for cell in line.split("|")[1:-1]
        ]
        if identifier.startswith("BG-ODAR-"):
            name = name.removeprefix("**").removesuffix("**")
        terms[identifier] = Term(identifier, level, cardinality, name, description, usage, datatype,
                                 tuple(re.findall(r"`([^`]+)`", bindings)))
        previous_level = level
    if not terms:
        raise ValueError("The semantic catalogue is empty")
    return terms


def index_bindings(terms):
    result = {}
    for term in terms.values():
        for binding in term.bindings:
            if binding in result:
                raise ValueError(f"Multiple catalogue IDs for {binding}")
            result[binding] = term
    return result


def check_mapping_links(directory, terms):
    links = re.compile(rf"\[({MODEL_ID})\]\(\.\./model\.md#({MODEL_ANCHOR})\)")
    for path in sorted(directory.glob("*.md")):
        count = 0
        column = None
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.startswith("|"):
                column = None
                continue
            cells = [cell.strip() for cell in line.split("|")[1:-1]]
            if "BG / BT" in cells:
                column = cells.index("BG / BT")
                count += 1
            elif column is not None and cells[column] not in {"—", "---"}:
                value = cells[column]
                entries = links.findall(value)
                if (not entries or links.sub("", value).replace(",", "").strip()
                        or any(identifier not in terms or anchor != terms[identifier].anchor
                               for identifier, anchor in entries)):
                    raise ValueError(f"Invalid semantic model links in {path.name}: {value}")
        if path.stem not in {"README", "features"} and count != 2:
            raise ValueError(f"{path.name} needs model links in both mapping tables")
