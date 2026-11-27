# Interoperability starting points

ODAR starts from the reportable capabilities of existing validators. The goal is to represent the union of those capabilities, including details unique to a single producer. The notes below identify areas to investigate. Each eventual mapping needs a pinned source version, a synthetic or redistributable fixture, and explicit coverage and information-loss notes.

## XVRL and KoSIT Validator 2.x

[XVRL](https://spec.xproc.org/xvrl/) defines an XML vocabulary for validation findings. It includes report groups, detections, severities, messages, locations, metadata and digests. Its [RELAX NG Compact schema](https://codeberg.org/XProc/xvrl/src/branch/main/src/main/schema/xvrl.rnc) is a reference for prototyping with actual reports. XVRL focuses on XML validation and can also identify other schema languages, including JSON Schema.

KoSIT's [2.x development branch](https://github.com/itplr-kosit/validator/tree/2.x) uses XVRL for its Conformance Validation Report. The [2.x migration guide](https://github.com/itplr-kosit/validator/blob/2.x/docs/migration.md) describes the CVR as an XVRL document with extension vocabulary. Compare base XVRL and the KoSIT CVR profile separately, particularly for scope, conformance, decision rationale and extension handling.

Prototype both reuse of an XVRL-compatible findings vocabulary and an explicit mapping to an ODAR logical model. Use reports that exercise PDF or container locations, execution gaps, policy decisions and XML/JSON equivalence before deciding where XVRL fits.

## valitool 2p17

The XML report namespace is `urn:valitool.org:validationreport:2p17`. The 2p17 contract separates XML, embedding and PDF report sections. The following fields are discussion inputs for a source-specific mapping.

| 2p17 source structure | Mapping question |
| --- | --- |
| `validationDetailsXML`, `validationDetailsEmbedding`, `validationDetailsPDF` | Map scope and component relationships. Determine when a section describes an actual check or supplies summary information. |
| `isValidSchema`, `isValidBusinessRules`, `isValidXMP`, `canExtractXML` | Preserve the separate outcomes and interpret them in the scope in which valitool defines them. |
| `errorType`, `errorCode`, `errorNumber`, `testID` | Carry source severity and distinct source identifiers. Assign a separate ID to each finding occurrence. |
| `xPath`, line and column, `originalErrormessage`, `originalTestmessage`, `relatedBTList` | Retain supplied locations, diagnostic text and references where present. |
| Optional `errorPresentation` | Preserve its language and version and attach presentation content to the corresponding finding. |
| `exitCode`, optional `assessmentCode`, finding-level fields such as `acceptanceImpact` and `vatAssessmentCode` | Keep each source meaning, scope and policy context explicit. Store source values even if neutral semantics require a typed extension. |
| `guidelineFromXML`, `versionFromXML`, `documentInfo/documentDateTime` | Keep detected profile and document values distinct from the applicable ruleset and policy versions. |

Create separate mappings for 2p16 and 2p17. Treat legacy output, an opt-in assessment extension and complete ODAR export as distinct integration proposals. Test any future extension with existing readers.

## phive and Mustang

- Inspect phive's per-step results, ruleset identity, execution states, severities and locations. Include the hybrid reporting use case in the fixture set. [phive result documentation](https://github.com/phax/phive#validation-result-data-structure) · [phorm](https://github.com/phax/phorm)
- Inspect how Mustang relates carrier and embedded XML results, report details and combined outcomes. [Mustang Validator source](https://github.com/ZUGFeRD/mustangproject/blob/master/validator/src/main/java/org/mustangproject/validator/ZUGFeRDValidator.java)
