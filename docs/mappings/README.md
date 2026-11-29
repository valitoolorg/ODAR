# Report feature and syntax bindings

Use the [feature matrix](features.md) to compare the six native report contracts with ODAR. Each source has a dedicated page with two tables, ordered first by native report structure and then by feature ID. The BG / BT column links to the exact entries in the [semantic property catalogue](../model.md#semantic-property-catalogue).

| Native contract | Bidirectional mapping | Evidence |
| --- | --- | --- |
| valitool report | [valitool report](valitool.md) | Synthetic hybrid, SBDH and explicit-override reports checked against the [current product contract snapshot](../../pilot/README.md#valitool-report-coverage-and-limits) |
| KoSIT Validator 2.x CVR | [KoSIT](kosit.md) | Completed and cancelled upstream fixtures at `a6c34994c2fdeff3f4ce5ac079375c94c35eaf7a` |
| phive 12.3.2 | [phive](phive.md) | Native XML and JSON of the same XSD validation |
| phorm 2.2.17 source fixtures | [phorm](phorm.md) | SBDH envelope with synthetic identifiers and interrupted validation XML, based on `e1d5e730b4f489e57c8b386d43780e35e9e86223` |
| Mustang 2.26.0 | [Mustang](mustang.md) | Three native XML captures including conflicting PDF and XML outcomes |
| veraPDF 1.30.2 MRR | [veraPDF](verapdf.md) | Native XML report from a completed PDF/A-1b run on a synthetic archive document |

The layout follows the approach of CEN/TS 16931-3-2. It puts stable concept identifiers, description, cardinality, syntax path and datatype alongside discrepancies and their resolution. The tables are pilot working documents for reporting. [CEN/TS 16931-3-2 preview, tables 9–10](https://standards.iteh.ai/catalog/standards/sist/978e2ca5-07b7-4364-843e-c25ee9254a11/sist-ts-cen-ts-16931-3-2-2026) · [European Commission syntax binding overview](https://ec.europa.eu/digital-building-blocks/sites/spaces/DIGITAL/pages/467108934/Required%2Bsyntaxes)

## Status legend

| Code | Feature matrix | Bidirectional mappings |
| --- | --- | --- |
| **T** | Observed in a checked fixture. | The fixture checks verify that native import preserves the indicated data. |
| **S** | Documented support outside the checked fixtures. |  |
| **P** | Partial, indirect or lexical representation. |  |
| **D** | ODAR design proposal. | Documented or proposed mapping without an executable check for this direction. |
| **R** |  | The native reverse mapping was exercised. |
| **C** |  | Conditional projection or possible loss. Read the discrepancies and remarks for the condition. |
| **—** | The assessed report has no demonstrated compatible field. | The assessed direction has no compatible representation. |
| **?** | The source contract needs further investigation. | An effective cardinality remains to be established when shown in a cardinality column. |

## Reading the tables

- Feature IDs refer to the [feature matrix](features.md). BG and BT identify business groups and terms in the semantic model. A dash indicates a missing shared binding or evidence retained only under its original contract. A row can bind an entire group of related fields. Paths with braces list alternatives or aligned fields. Paths are relative to the documented root or to the indicated group. JSON paths are included where the native binding was inspected and relevant.
- Cardinalities apply per immediate parent or stated scope. They describe the effective binding for the pilot contract. The ODAR cardinalities are proposals scoped to the indicated paths, including existing producer extensions.
- The ODAR XML and JSON roundtrip verifies the ODAR binding. The pilot also tests native re-export and ODAR reimport for selected KoSIT CVR, phive, phorm, Mustang, veraPDF and JSON Schema cases and exercises focused valitool reconstructions. The status and remarks of each row describe the evidence and limits for that mapping. [Pilot verification](../../pilot/README.md#run-the-verification)
- In a reverse projection, preserve the target producer's original assertions when available. If a required field has no evidence or several source values cannot fit, fail the projection or report the loss explicitly. Treat the result as a conversion and keep the source and target producer identities separate.
- Service invocation metadata (`RUN-05`) describes the service call, such as its start time and elapsed time. HTTP response metadata (`RUN-06`) describes an observed response to a particular request, such as its status code. Validation and later report retrieval are separate exchanges. Both concepts are independent of validation run timing (`RUN-02`) and the SBDH checks on the input document (`CHK-07`, `FND-08`). Bindings without a service invocation field or HTTP exchange evidence have no compatible path for that concept.
- Validation run duration (`RUN-02`) is optional in the report. Where supplied, preserve elapsed time, its unit and its scope. Use milliseconds for a new duration value and define the start and end of the measured validation. Preserve independently measured step durations separately. An absent duration stays absent.
- API timing (`RUN-06`) belongs in the HTTP response header `Server-Timing` when the API exposes it. A named metric describes a measured server-side interval for that exchange. A report retrieval response describes its own server work, even when the report carries the duration of the original validation. Existing native invocation fields remain source evidence under `RUN-05`. [W3C Server Timing](https://www.w3.org/TR/server-timing/#the-server-timing-header-field)
- The prefix `x` denotes XVRL, `o` the ODAR pilot namespace, and `cvr` the KoSIT CVR namespace. `M` means `x:metadata/x:supplemental` relative to the report containing it. `F` means `x:detection/x:supplemental` relative to that same report. The report root is `x:reports` for grouped profiles and `x:report` for veraPDF. [Pilot binding and fixtures](../../pilot/README.md)
