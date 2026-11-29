"""Record an actual Draft 2020-12 evaluation of the synthetic pilot configuration."""

import argparse
from importlib.metadata import version
import json
from pathlib import Path

from jsonschema import Draft202012Validator


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "json-schema"
VALIDATOR_VERSION = "4.26.0"


def pointer(path):
    return "".join("/" + str(token).replace("~", "~0").replace("/", "~1") for token in path)


def finding(error, schema_prefix=()):
    return {
        "keyword": error.validator,
        "message": error.message,
        "instancePointer": pointer(error.absolute_path),
        "schemaPointer": pointer((*schema_prefix, *error.absolute_schema_path)),
    }


def capture(instance, schema, fail_fast):
    validator = Draft202012Validator(schema)
    root_constraints = {key: value for key, value in schema.items() if key != "allOf"}
    plan = [((), root_constraints)]
    plan.extend((("allOf", index), branch) for index, branch in enumerate(schema["allOf"]))
    checks = []
    stopped = False
    for path, subschema in plan:
        check = {
            "instancePointer": "",
            "schemaPointer": pointer(path),
            "state": "skipped" if stopped else "completed",
        }
        if not stopped:
            findings = [finding(error, path) for error in validator.evolve(schema=subschema).iter_errors(instance)]
            check.update(valid=not findings, findings=findings)
            stopped = fail_fast and bool(findings)
        else:
            check["reason"] = "previous-check-failed"
        checks.append(check)

    complete = all(check["state"] == "completed" for check in checks)
    report = {
        "validator": {"name": "python-jsonschema", "version": VALIDATOR_VERSION},
        "document": "config.json",
        "schema": {"href": "config.schema.json", "dialect": schema["$schema"]},
        "mode": "fail-fast" if fail_fast else "all-checks",
        "state": "completed" if complete else "partial",
        "checks": checks,
    }
    if complete:
        # Check that the staged plan covers the same failures as evaluating the full schema.
        full_findings = [finding(error) for error in validator.iter_errors(instance)]
        planned_findings = [item for check in checks for item in check["findings"]]
        if planned_findings != full_findings:
            raise ValueError("Staged evaluation did not match full-schema validation")
        report["valid"] = not full_findings
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if version("jsonschema") != VALIDATOR_VERSION:
        raise ValueError(f"Capture requires jsonschema=={VALIDATOR_VERSION}")
    instance = json.loads((FIXTURES / "config.json").read_bytes())
    schema = json.loads((FIXTURES / "config.schema.json").read_bytes())
    Draft202012Validator.check_schema(schema)
    args.output.mkdir(parents=True, exist_ok=True)
    for label, fail_fast in (("completed", False), ("partial", True)):
        report = capture(instance, schema, fail_fast)
        (args.output / f"json-schema-{label}.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )


if __name__ == "__main__":
    main()
