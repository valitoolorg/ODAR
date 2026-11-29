"""Synthetic target contexts for the shared Schematron example."""


def incomplete_target_context(context):
    """Leave one required value out of each of the three target sections."""
    omissions = {"header": "exitCode", "embedding": "versionCode", "rule": "errorNumber"}
    result = {**context}
    for section, field in omissions.items():
        result[section] = {**context[section]}
        del result[section][field]
    return result


def invalid_target_context(context):
    """Combine omitted data with supplied values outside the target contract."""
    header = {**context["header"], "exitCode": "999"}
    del header["documentNumber"]
    return {
        **context,
        "header": header,
        "embedding": {**context["embedding"], "versionCode": "ODAR-DEMO-INVALID-PROFILE"},
        "rule": {**context["rule"], "errorNumber": "9999"},
    }


def conflicting_target_context(context):
    """Supply individually schema-valid values that contradict the scoped result."""
    return {**context, "header": {**context["header"], "exitCode": "0", "checkMode": "PDF_ONLY"}}


def combined_target_context(context):
    """Combine all three diagnostic types in the same scoped export."""
    combined = invalid_target_context(context)
    combined["header"]["exitCode"] = "0"
    return combined
