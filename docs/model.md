# Logical model discussion draft

ODAR exchanges the outcome of a validation run for one or more documents. It supports presentation to humans, automated consumption, and assessment under an explicitly identified policy. The following concepts are candidates for the shared model.

| Concept | Information to retain |
| --- | --- |
| Report and producer | Report format version, producer and producer version, and time of the run. |
| Document and components | Stable references within the report, declared or detected media type, syntax, document type, profile, and relationships such as an attachment or an embedded payload. A location may use XPath, a JSON Pointer, a text range, a PDF object or page reference, or an identified location scheme. |
| Ruleset and applicability | The concrete ruleset, profile and versions used, with the applicability basis where available. Retain relevant dates and distinguish document date, run date and policy applicability. |
| Check and execution | The document or component scope, logical check, execution state, outcome, and coverage. Distinguish a skipped, unsupported or failed check from a completed check. A logical check can share a physical execution with other checks. |
| Finding | A unique occurrence ID, the rule ID when available, original severity and source code, language-tagged messages, applicable locations, and structured evidence or values where safe to share. Several findings may have the same rule ID. |
| Effective conformance | The outcome for an explicit target and scope, with links to checks and findings. When a target replaces a base constraint, a versioned composition rule explains the treatment of the original finding. Preserve the raw result. |
| Assessment and decision | Optional versioned policy, applicability basis, decision or recommendation, and references to the facts, findings or assessments that support it. |
| Evidence and extensions | References and provenance for evidence, plus identified and versioned extensions. Consumers should be able to retain unknown optional data and report when unknown required semantics limit evaluation. |

For example, a PDF/A validator could report an unembedded font as an error and a failed archival conformance check. A repository intake policy could accept the submission for remediation while preserving both the original finding and the failed check. An unreadable attachment can prevent a complete assessment even when the other components produce no findings.

XML and JSON should carry equivalent semantics, including identifiers, references, missing data and extensions. Once a major version is stable, new document types, rulesets and assessment schemes should normally use versioned identifiers and extension points. The format version, validation ruleset version and assessment policy version evolve independently.
