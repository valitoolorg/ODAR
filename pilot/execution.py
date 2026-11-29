"""Execution state, technical outcome and XVRL digest for explicitly planned checks."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Execution:
    state: str
    outcome: str | None = None
    reason: str | None = None

    def __post_init__(self):
        if self.state == "completed":
            if self.outcome not in {"passed", "failed"} or self.reason is not None:
                raise ValueError("A completed check requires a technical outcome")
        elif self.state in {"error", "skipped"}:
            if self.outcome is not None or not self.reason:
                raise ValueError("An incomplete check requires a reason and has no technical outcome")
        else:
            raise ValueError(f"Unknown execution state: {self.state}")

    def attributes(self):
        return {name: value for name, value in (
            ("state", self.state), ("outcome", self.outcome), ("reason", self.reason)
        ) if value is not None}

    @classmethod
    def from_attributes(cls, fields):
        return cls(fields["state"], fields.get("outcome"), fields.get("reason"))

    def digest(self):
        return {None: "undetermined", "passed": "true", "failed": "false"}[self.outcome]


def coverage_digest(checks):
    digests = [check.digest() for check in checks]
    if not digests or all(digest == "undetermined" for digest in digests):
        return "undetermined"
    if "undetermined" in digests:
        return "partial"
    return "false" if "false" in digests else "true"
