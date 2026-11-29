"""Scalar constraints for the scoped valitool report projection."""

from functools import lru_cache
import json
from pathlib import Path
import re

CODE_LIST_TYPES = {
    "exitCode": "ExitCodes",
    "versionCode": "FormatVersionCodes",
    "errorCategory": "ErrorCategoryCodes",
    "errorNumber": "ErrorNumberCodes",
}


@lru_cache(maxsize=1)
def target_code_lists():
    path = Path(__file__).with_name("fixtures") / "shared-schematron" / "target-code-lists.json"
    data = json.loads(path.read_bytes())
    return {field: frozenset(values) for field, values in data.items()}


def target_integer(value):
    token = value.strip(" \t\r\n")
    if not re.fullmatch(r"[+-]?[0-9]+", token):
        return None
    digits = token.lstrip("+-").lstrip("0") or "0"
    if len(digits) > 10:
        return None
    result = int(digits) * (-1 if token.startswith("-") else 1)
    return result if -(2 ** 31) <= result < 2 ** 31 else None


def valid_target_value(name, value):
    # Context strings are copied into the target XML. Missing values are handled by the exporter.
    if (not isinstance(value, str) or not value.strip()
            or re.search(r"[\x00-\x08\x0B\x0C\x0E-\x1F\uD800-\uDFFF\uFFFE\uFFFF]", value)):
        return False
    if name == "errorProfile":
        return target_integer(value) is not None
    if name in CODE_LIST_TYPES:
        if name == "exitCode":
            number = target_integer(value)
            if number is None:
                return False
            value = str(number)
        return value in target_code_lists()[name]
    return True
