# ODAR semantic data model

This draft combines the conceptual model and a property catalogue. The catalogue defines the named properties and groups of the current ODAR pilot. Each native mapping must identify which named ODAR property carries the meaning, which value conversions it applies, and which facts remain unmapped.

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

XML and JSON should carry equivalent semantics, including identifiers, references, missing data and extensions.

## Interoperability between validators

The semantic model defines what a report means. The XML and JSON bindings describe how to exchange the same facts. Import adapters translate from native contracts to this model. Export adapters translate from the model to a target contract. An adapter may retain native evidence for traceability or for reconstruction of the same source format. A consumer can read shared checks, findings and results without knowing the producer's format.

| Model concern | Proposed rule |
| --- | --- |
| Subject and scope | Bind a check to one or more artifacts, components or sublocations. An envelope, payload and relationship between them can each be a subject. Record available evidence that identifies the exact input. |
| Check, rule and finding identity | Identify the check kind and its ruleset, version and effective parameters. Record the rule identifier within that ruleset when known. A finding occurrence has a report-local identity. Equivalent findings can be compared by rule and normalized subject location while preserving multiplicity. |
| Equivalence across implementations | Use the same pinned ruleset, parameters and rule locator when evidence establishes identity. A versioned mapping can assert equivalence between different rule definitions for a stated scope. Record the source match and its basis. A shared message or similar local code is insufficient evidence. |
| Execution coverage | Record what was executed, skipped, blocked or unknown at the reported granularity. An adapter can report native scope-level evidence when the source does not identify every evaluated rule. Findings alone establish neither the planned coverage nor the set of passed checks. |
| Technical result and policy | Associate the technical result with its target, scope and supporting checks. Keep a verified rule failure when other checks are skipped. Keep the producer's own aggregate assertion and any policy decision separately, with attribution. |
| Locations | Distinguish the location in the evaluated artifact from the location of the rule in the ruleset. For JSON Schema, retain the instance pointer, the schema resource and the keyword pointer when supplied. The path through references can be recorded as separate evaluation evidence. For XPath, comparable locations require their namespace context or a verified common node identity. For PDF object paths, a known count of failed evaluations and the number of delivered paths can differ. Preserve the reported total, the delivered paths and the coverage flag independently. |
| Native report projection | Apply an explicit target mapping. If required target data is missing or shared facts cannot be represented, return a structured discrepancy. A partial projection requires an explicit target contract that supports it. A generated native report retains its origin and conversion provenance wherever the target contract permits. |

Treat XVRL as the preferred candidate for the XML binding. Reuse its document and schema metadata, findings, severity, messages and structured locations. Define shared ODAR extensions for semantic concepts such as coverage, targeted conformance and policy where a core carrier is missing. The XML and JSON bindings both have to decode into the same semantic model. Native fields retained solely for reconstructing the original report are outside that comparison.

### Pilot acceptance criteria

1. Capture the same synthetic XML input and pinned Schematron ruleset and phase in two validators. Include repeated findings to verify that adapters preserve multiplicity. Test a failed check alongside a skipped check in a run where incomplete coverage is observable.
2. Independently import both native reports. Compare the common check identity, scope, result and findings as a multiset. The comparison must work with producer-specific evidence removed. Normalize equivalent locators where the source provides sufficient context and record ambiguity otherwise.
3. Project the first report through ODAR to the second native contract and reimport it. Verify the representable common facts and require structured discrepancies for missing mandatory target values or conversion losses. A rerun of the second validator supplies an independent reference for this test.
4. Decode ODAR XML and JSON independently and compare the resulting model. Apply the same check, finding and location concepts to the completed and partial JSON Schema reports. Confirm that schema pointers and document pointers remain distinct.

## Semantic property catalogue

Identifiers use `BG-ODAR-*` for business groups and `BT-ODAR-*` for business terms. Level 1 is the report. Each subsequent level describes a term or group within the nearest group above it, or a qualifier of the preceding term. A group can link to definitions it reuses. The interactive catalogue shows these definitions when the group is expanded. The XML binding column shows alternate placements for properties that apply in more than one context.

Cardinality counts occurrences within the enclosing semantic group. `n` means an unbounded maximum in the ODAR model. A producer or export profile can impose narrower limits or conditional requirements. Term cardinality applies when the enclosing group is present.

The table covers the current ODAR extension vocabulary and the XVRL fields used as shared carriers by this pilot. Native contract identifiers and code lists appear as values. The reversible legacy CVR path also retains original attributes for provenance. The optional conversion record in a generated target report is described with the target export, outside the ODAR report vocabulary. The JSON binding preserves the same qualified elements, attributes and values.

| ID | Level | Cardinality | Business term | Description | Usage note | Semantic data type | XML binding |
| --- | --- | --- | --- | --- | --- | --- | --- |
| <a id="bg-odar-1"></a>**BG-ODAR-1** | 1 | 1..1 | **Validation report** | Groups all validation results in one exchanged report. | Use a report set for multiple or nested scopes. | Group | `xvrl:report`, `xvrl:reports` |
| <a id="bt-odar-1"></a>BT-ODAR-1 | 2 | 1..1 | ODAR profile version | Version of the semantic profile used by the report. | Check this before interpreting the report. | Report profile version | `xvrl:report/@odar:profileVersion`, `xvrl:reports/@odar:profileVersion` |
| <a id="bt-odar-2"></a>BT-ODAR-2 | 2 | 0..n | Required feature identifiers | Features a reader must understand to interpret the report. | The XML attribute is a whitespace-separated list. | Identifier | `xvrl:report/@odar:requiredFeatures`, `xvrl:reports/@odar:requiredFeatures` |
| <a id="bg-odar-53"></a>**BG-ODAR-53** | 2 | 0..1 | **Decision batch** | Identifies a collection of per-document intake decisions made by a receiving service. | An XVRL report group carries one child report per document. The batch policy applies to all child decisions. | Group | `odar:decisionBatch` |
| <a id="bt-odar-267"></a>BT-ODAR-267 | 3 | 1..1 | Decision batch identifier | Identifier assigned by the service to the submitted batch. | Use the same value in batch requests, status responses and results. | Identifier | `odar:decisionBatch/@batchId` |
| <a id="bt-odar-268"></a>BT-ODAR-268 | 3 | 1..1 | Intake decision policy | Identifies the policy and version used for every document in the batch. | The pilot uses `urn:odar:policy:intake:1`. | URI | `odar:decisionBatch/@policy` |
| <a id="bg-odar-54"></a>**BG-ODAR-54** | 3 | 1..n | **Document intake decision** | Records the disposition assigned to one input document by the recipient. | Exactly one decision per child report with its own [BG-ODAR-7 document](#bg-odar-7) and [BT-ODAR-181 technical validity](#bt-odar-181). | Group | `odar:intakeDecision` |
| <a id="bt-odar-269"></a>BT-ODAR-269 | 4 | 1..1 | Intake document reference | Identifies the document being routed. | Resolve to the document identifier in the same child report. Each identifier is unique within the batch. | Reference | `odar:intakeDecision/@documentRef` |
| <a id="bt-odar-270"></a>BT-ODAR-270 | 4 | 1..1 | Technical evidence report reference | Identifies the ODAR report supplying the technical result. | Preserve the evidence report independently of the receiving decision. | URI reference | `odar:intakeDecision/@reportRef` |
| <a id="bt-odar-271"></a>BT-ODAR-271 | 4 | 1..1 | Required validation scope | Identifies the checks or profile the receiving service requires for this item. | The scope can vary by document type. | URI reference | `odar:intakeDecision/@scopeRef` |
| <a id="bt-odar-272"></a>BT-ODAR-272 | 4 | 1..1 | Validation scope confirmation | States whether the service established that the technical result addresses the required scope. | The caller confirms scope from trusted evidence about the validation plan. A confirmed scope can still have incomplete execution. | Boolean | `odar:intakeDecision/@scopeConfirmed` |
| <a id="bt-odar-273"></a>BT-ODAR-273 | 4 | 1..1 | Intake disposition | Specifies how the receiving service routes the document. | The pilot values are `accept`, `reject` and `manual-review`. | Code | `odar:intakeDecision/@disposition` |
| <a id="bt-odar-274"></a>BT-ODAR-274 | 4 | 1..1 | Intake decision reason | Identifies the reason under the declared policy. | Interpret this code under the [BT-ODAR-268 intake decision policy](#bt-odar-268). | Code | `odar:intakeDecision/@reasonCode` |
| <a id="bg-odar-2"></a>**BG-ODAR-2** | 2 | 0..n | **Nested report** | Groups results for a document, scope or stage inside a report set. | A single report can be the root without an enclosing set. Each nested report uses the [BG-ODAR-1 report structure](#bg-odar-1), including [BG-ODAR-3 metadata](#bg-odar-3), the [BG-ODAR-37 digest](#bg-odar-37) and [BG-ODAR-38 findings](#bg-odar-38). | Group | `xvrl:reports/xvrl:report`, `xvrl:reports/xvrl:reports` |
| <a id="bg-odar-3"></a>**BG-ODAR-3** | 2 | 0..1 | **Report metadata** | Identifies the validation run, its tools and evaluated artifacts. | — | Group | `xvrl:metadata` |
| <a id="bt-odar-3"></a>BT-ODAR-3 | 3 | 0..1 | Validation timestamp | Time at which the producer recorded the validation run. | A source timestamp may retain its original lexical form. The document date is a separate term. | Date and time | `xvrl:timestamp`, `odar:validationTimestamp` |
| <a id="bg-odar-4"></a>**BG-ODAR-4** | 3 | 0..1 | **Primary validator** | Identifies the software responsible for the report. | — | Group | `xvrl:validator` |
| <a id="bt-odar-4"></a>BT-ODAR-4 | 4 | 1..1 | Validator name | Name of the primary validation software. | — | Text | `xvrl:validator/@name` |
| <a id="bt-odar-5"></a>BT-ODAR-5 | 4 | 0..1 | Validator version | Version of the primary validation software. | — | Identifier | `xvrl:validator/@version` |
| <a id="bg-odar-5"></a>**BG-ODAR-5** | 3 | 0..n | **Additional validator** | Identifies another engine that contributed to the validation. | — | Group | `odar:additionalValidator` |
| <a id="bt-odar-6"></a>BT-ODAR-6 | 4 | 1..1 | Additional validator name | Name of a contributing validation engine. | — | Text | `odar:additionalValidator/@name` |
| <a id="bt-odar-7"></a>BT-ODAR-7 | 4 | 0..1 | Additional validator version | Version of a contributing validation engine. | — | Identifier | `odar:additionalValidator/@version` |
| <a id="bg-odar-6"></a>**BG-ODAR-6** | 3 | 0..1 | **Report creator** | Identifies the agent that produced a report or processing-stage record. | — | Group | `xvrl:creator` |
| <a id="bt-odar-8"></a>BT-ODAR-8 | 4 | 1..1 | Report creator name | Name of the reporting agent. | — | Text | `xvrl:creator/@name` |
| <a id="bg-odar-7"></a>**BG-ODAR-7** | 3 | 0..n | **Evaluated document** | Identifies a document evaluated or referenced by the report. | — | Group | `xvrl:document` |
| <a id="bt-odar-9"></a>BT-ODAR-9 | 4 | 0..1 | Document reference identifier | Report-local identifier of the evaluated document. | — | Identifier | `xvrl:document/@xml:id` |
| <a id="bt-odar-10"></a>BT-ODAR-10 | 4 | 0..1 | Document locator | Locates or names the evaluated document. | — | URI reference | `xvrl:document/@href` |
| <a id="bg-odar-8"></a>**BG-ODAR-8** | 3 | 0..n | **Validation schema** | Identifies a schema or rule artifact used in validation. | — | Group | `xvrl:schema` |
| <a id="bt-odar-11"></a>BT-ODAR-11 | 4 | 0..1 | Schema resource locator | Resource locator of the rules or schema. | — | URI reference | `xvrl:schema/@href` |
| <a id="bt-odar-12"></a>BT-ODAR-12 | 4 | 0..1 | Schema language | Language or kind of validation schema. | — | Code | `xvrl:schema/@language` |
| <a id="bt-odar-13"></a>BT-ODAR-13 | 4 | 0..1 | Schema language namespace | Namespace identifying the schema language. | — | URI | `xvrl:schema/@schematypens` |
| <a id="bt-odar-14"></a>BT-ODAR-14 | 4 | 0..1 | Schema dialect | Dialect of the schema used for evaluation. | — | URI | `xvrl:schema/@odar:dialect` |
| <a id="bt-odar-15"></a>BT-ODAR-15 | 4 | 0..1 | Ruleset phase | Selected phase of the ruleset. | — | Identifier | `xvrl:schema/@odar:phase` |
| <a id="bg-odar-9"></a>**BG-ODAR-9** | 3 | 0..n | **Supplemental report evidence** | Carries extension content at a permitted XVRL extension point. | May also apply to a finding instead of report metadata. | Group | `xvrl:supplemental` |
| <a id="bt-odar-16"></a>BT-ODAR-16 | 4 | 0..1 | Supplemental evidence role | Purpose of a supplemental wrapper when explicitly classified. | — | Code | `xvrl:supplemental/@role` |
| <a id="bg-odar-10"></a>**BG-ODAR-10** | 4 | 0..1 | **Source report provenance** | Carries source-format identity and named evidence from the imported report. | — | Group | `odar:sourceReport` |
| <a id="bt-odar-17"></a>BT-ODAR-17 | 5 | 1..1 | Source report contract | Identifies the original report contract. | — | Identifier | `odar:sourceReport/@contract` |
| <a id="bg-odar-11"></a>**BG-ODAR-11** | 5 | 0..1 | **Source report metadata evidence** | Collects producer-reported values used to interpret the run or reconstruct its source report. | — | Group | `odar:reportMetadataEvidence` |
| <a id="bt-odar-18"></a>BT-ODAR-18 | 6 | 0..1 | Input filename | Filename supplied by the source validator. | — | Text | `odar:inputFilename` |
| <a id="bt-odar-19"></a>BT-ODAR-19 | 6 | 0..1 | Document identifier | Identifier assigned to the business document. | May also occur under document detection when extracted there. | Identifier | `odar:documentIdentifier` |
| <a id="bt-odar-20"></a>BT-ODAR-20 | 6 | 0..1 | Document date | Date or date-time stated for the business document. | The source can supply an empty value when unknown. | Date or date and time | `odar:documentDate` |
| <a id="bt-odar-21"></a>BT-ODAR-21 | 6 | 0..1 | Seller name | Name of the seller identified by the source. | — | Text | `odar:sellerName` |
| <a id="bt-odar-22"></a>BT-ODAR-22 | 6 | 0..1 | Seller country code | Country associated with the seller. | — | Code | `odar:sellerCountryCode` |
| <a id="bt-odar-23"></a>BT-ODAR-23 | 6 | 0..1 | Buyer country code | Country associated with the buyer. | — | Code | `odar:buyerCountryCode` |
| <a id="bt-odar-24"></a>BT-ODAR-24 | 6 | 0..1 | Validation mode | Mode reported or requested for the validation run. | Apply the producer's mode definitions. | Code | `odar:validationMode` |
| <a id="bt-odar-25"></a>BT-ODAR-25 | 6 | 0..1 | Report language | Language declared for the producer's report. | — | Language code | `odar:reportLanguage` |
| <a id="bt-odar-26"></a>BT-ODAR-26 | 6 | 0..1 | PDF engine version | Version label of the PDF validation engine. | — | Identifier | `odar:pdfEngineVersion` |
| <a id="bt-odar-27"></a>BT-ODAR-27 | 6 | 0..1 | XML engine version | Version label of the XML validation engine. | — | Identifier | `odar:xmlEngineVersion` |
| <a id="bt-odar-28"></a>BT-ODAR-28 | 6 | 0..1 | Report disclaimer | Legal or explanatory notice supplied with the report. | — | Text | `odar:disclaimer` |
| <a id="bg-odar-12"></a>**BG-ODAR-12** | 5 | 0..1 | **Party identifiers** | Collects source identifiers and electronic addresses by document-party role. | — | Group | `odar:identifiers` |
| <a id="bt-odar-29"></a>BT-ODAR-29 | 6 | 0..n | Seller identifier | Identifier assigned to the seller. | — | Identifier | `odar:sellerIdentifier` |
| <a id="bt-odar-30"></a>BT-ODAR-30 | 6 | 0..n | Seller VAT identifier | Identifier assigned to the seller for value-added tax. | — | Identifier | `odar:sellerVatIdentifier` |
| <a id="bt-odar-31"></a>BT-ODAR-31 | 6 | 0..n | Seller tax identifier | Identifier assigned to the seller by a tax authority. | — | Identifier | `odar:sellerTaxIdentifier` |
| <a id="bt-odar-32"></a>BT-ODAR-32 | 6 | 0..n | Buyer identifier | Identifier assigned to the buyer. | — | Identifier | `odar:buyerIdentifier` |
| <a id="bt-odar-33"></a>BT-ODAR-33 | 6 | 0..n | Invoicer identifier | Identifier assigned to the invoicer. | — | Identifier | `odar:invoicerIdentifier` |
| <a id="bt-odar-34"></a>BT-ODAR-34 | 6 | 0..n | Invoicee identifier | Identifier assigned to the invoicee. | — | Identifier | `odar:invoiceeIdentifier` |
| <a id="bt-odar-35"></a>BT-ODAR-35 | 6 | 0..n | Seller electronic address | Electronic address stated for the seller. | — | Identifier | `odar:sellerElectronicAddress` |
| <a id="bt-odar-36"></a>BT-ODAR-36 | 6 | 0..n | Buyer electronic address | Electronic address stated for the buyer. | — | Identifier | `odar:buyerElectronicAddress` |
| <a id="bt-odar-37"></a>BT-ODAR-37 | 6 | 0..n | Invoicer electronic address | Electronic address stated for the invoicer. | — | Identifier | `odar:invoicerElectronicAddress` |
| <a id="bt-odar-38"></a>BT-ODAR-38 | 6 | 0..n | Invoicee electronic address | Electronic address stated for the invoicee. | — | Identifier | `odar:invoiceeElectronicAddress` |
| <a id="bt-odar-39"></a>BT-ODAR-39 | 7 | 0..1 | Party identifier or address scheme | Scheme that defines a party identifier or electronic address. | Applies to the corresponding party term wherever supplied. | Identifier | `odar:sellerIdentifier/@schemeID`, `odar:sellerVatIdentifier/@schemeID`, `odar:sellerTaxIdentifier/@schemeID`, `odar:buyerIdentifier/@schemeID`, `odar:invoicerIdentifier/@schemeID`, `odar:invoiceeIdentifier/@schemeID`, `odar:sellerElectronicAddress/@schemeID`, `odar:buyerElectronicAddress/@schemeID`, `odar:invoicerElectronicAddress/@schemeID`, `odar:invoiceeElectronicAddress/@schemeID` |
| <a id="bg-odar-13"></a>**BG-ODAR-13** | 5 | 0..1 | **Producer outcome evidence** | Collects the producer's own validation and assessment assertions. | — | Group | `odar:sourceOutcome` |
| <a id="bt-odar-40"></a>BT-ODAR-40 | 6 | 0..1 | Producer validity assertion | Validity or success assertion under the producer's own semantics. | May apply to the run or a check. It does not determine technical coverage. | Code | `odar:producerValidity` |
| <a id="bt-odar-41"></a>BT-ODAR-41 | 6 | 0..1 | Policy assessment code | Outcome code assigned by a producer's assessment policy. | — | Code | `odar:policyAssessmentCode` |
| <a id="bg-odar-14"></a>**BG-ODAR-14** | 5 | 0..1 | **Profile selection** | Identifies the profile explicitly selected for a run. | — | Group | `odar:profileSelection` |
| <a id="bt-odar-42"></a>BT-ODAR-42 | 6 | 1..1 | Applied profile identifier | Identifier of the explicitly applied profile. | — | Identifier | `odar:appliedProfile` |
| <a id="bt-odar-43"></a>BT-ODAR-43 | 4 | 0..1 | Primary validation outcome code | Code summarizing the primary result according to the applicable outcome precedence. | Use it for routing individual documents, including in batches. Interpret it with the declared code list and the validation mode. Additional findings remain available. | Code | `odar:primaryValidationOutcomeCode` |
| <a id="bt-odar-44"></a>BT-ODAR-44 | 5 | 1..1 | Outcome code scheme | Identifies the code list used by the primary validation outcome code. | — | Identifier | `odar:primaryValidationOutcomeCode/@scheme` |
| <a id="bg-odar-15"></a>**BG-ODAR-15** | 4 | 0..1 | **Artifact collection** | Groups the recorded input and component artifacts when the source reports them together. | — | Group | `odar:artifacts` |
| <a id="bg-odar-16"></a>**BG-ODAR-16** | 5 | 0..n | **Artifact** | Describes the bytes, component or reported representation associated with validation. | Can also occur directly in report metadata evidence. | Group | `odar:artifact` |
| <a id="bt-odar-45"></a>BT-ODAR-45 | 6 | 0..1 | Artifact identifier | Report-local identifier for the artifact. | — | Identifier | `odar:artifact/@xml:id` |
| <a id="bt-odar-46"></a>BT-ODAR-46 | 6 | 0..1 | Existing artifact reference | Reference to an already identified document or artifact. | — | Reference | `odar:artifact/@ref` |
| <a id="bt-odar-47"></a>BT-ODAR-47 | 6 | 0..1 | Parent artifact reference | Reference to the artifact containing or represented by this artifact. | — | Reference | `odar:artifact/@parentRef` |
| <a id="bt-odar-48"></a>BT-ODAR-48 | 6 | 0..1 | Artifact role | Role such as input, envelope, payload or reported representation. | — | Code | `odar:artifact/@role` |
| <a id="bt-odar-49"></a>BT-ODAR-49 | 6 | 0..1 | Artifact locator | Locator of the artifact when available. | — | URI reference | `odar:artifact/@href` |
| <a id="bt-odar-50"></a>BT-ODAR-50 | 6 | 0..1 | Artifact media type | Media type of the artifact. | — | Media type | `odar:artifact/@mediaType` |
| <a id="bt-odar-51"></a>BT-ODAR-51 | 6 | 0..1 | Artifact byte size | Size in bytes reported for the artifact. | — | Non-negative integer | `odar:artifact/@size` |
| <a id="bt-odar-52"></a>BT-ODAR-52 | 6 | 0..1 | Artifact presence status | Indicates whether the artifact is confirmed present. | — | Code | `odar:artifact/@presence` |
| <a id="bt-odar-53"></a>BT-ODAR-53 | 6 | 0..1 | Source artifact extraction assertion | Producer's assertion on extraction of a component. | — | Code | `odar:artifact/@sourceExtraction` |
| <a id="bg-odar-17"></a>**BG-ODAR-17** | 4 | 0..n | **Artifact hash** | Associates a digest with an algorithm and the bytes it describes. | Equal digests for the same subject and algorithm share one record when they represent the same evidence. | Group | `odar:artifactHash` |
| <a id="bt-odar-54"></a>BT-ODAR-54 | 5 | 1..1 | Artifact digest value | Digest of the referenced bytes. | — | Digest | `odar:artifactHash/text()` |
| <a id="bt-odar-55"></a>BT-ODAR-55 | 5 | 1..1 | Artifact digest algorithm | Algorithm used to compute the digest. | — | Code | `odar:artifactHash/@algorithm` |
| <a id="bt-odar-56"></a>BT-ODAR-56 | 5 | 0..n | Artifact digest subject | Identifies the artifact whose bytes were hashed. | Shared-profile reports supply a subject when it can be identified. Legacy reversible CVR evidence is scoped by its surrounding metadata. | Reference | `odar:artifactHash/@subjectRefs` |
| <a id="bt-odar-57"></a>BT-ODAR-57 | 5 | 1..1 | Artifact digest origin | Indicates whether the digest was reported, computed or verified. | — | Code | `odar:artifactHash/@origin` |
| <a id="bg-odar-18"></a>**BG-ODAR-18** | 4 | 0..1 | **Source representation evidence** | Groups the supplied source representation and its metadata. | — | Group | `odar:sourceEvidence` |
| <a id="bt-odar-58"></a>BT-ODAR-58 | 5 | 0..1 | Representation kind | Kind of data encoded as the reported source representation. | — | Code | `odar:representationKind` |
| <a id="bt-odar-59"></a>BT-ODAR-59 | 5 | 0..1 | Representation identifier | Producer's locator or identifier for the reported representation. | — | Identifier | `odar:representationIdentifier` |
| <a id="bt-odar-60"></a>BT-ODAR-60 | 5 | 0..1 | Representation partial indicator | Whether the producer retained only part of the source representation. | — | Boolean | `odar:representationPartial` |
| <a id="bt-odar-61"></a>BT-ODAR-61 | 5 | 0..1 | Representation bytes | Encoded bytes supplied by the producer. | Interpret the bytes as the supplied representation. Verify byte identity before equating it with the original file. | Binary, Base64 | `odar:representationBytes` |
| <a id="bg-odar-19"></a>**BG-ODAR-19** | 4 | 0..1 | **Document detection** | Groups document, party and profile details identified during input inspection. | — | Group | `odar:documentDetection` |
| <a id="bt-odar-62"></a>BT-ODAR-62 | 5 | 0..1 | Detected syntax identifier | Identifier of the recognized document syntax. | — | Identifier | `odar:detectedSyntaxIdentifier` |
| <a id="bt-odar-63"></a>BT-ODAR-63 | 5 | 0..1 | Detected syntax version | Version of the recognized syntax. | May also be reported as check-scope evidence. | Identifier | `odar:detectedSyntaxVersion` |
| <a id="bt-odar-64"></a>BT-ODAR-64 | 5 | 0..1 | Sender identifier | Identifier reported for the document sender. | — | Identifier | `odar:senderIdentifier` |
| <a id="bt-odar-65"></a>BT-ODAR-65 | 5 | 0..1 | Receiver identifier | Identifier reported for the document receiver. | — | Identifier | `odar:receiverIdentifier` |
| <a id="bt-odar-66"></a>BT-ODAR-66 | 5 | 0..1 | Declared document type identifier | Declared identifier of the document type. | — | Identifier | `odar:declaredDocumentTypeIdentifier` |
| <a id="bt-odar-67"></a>BT-ODAR-67 | 5 | 0..1 | Declared process identifier | Identifier of the declared business process. | — | Identifier | `odar:declaredProcessIdentifier` |
| <a id="bt-odar-68"></a>BT-ODAR-68 | 5 | 0..1 | Declared customization identifier | Identifier of the declared customization of the document specification. | — | Identifier | `odar:declaredCustomizationIdentifier` |
| <a id="bt-odar-69"></a>BT-ODAR-69 | 5 | 0..1 | Sender name | Name identified for the document sender. | — | Text | `odar:senderName` |
| <a id="bt-odar-70"></a>BT-ODAR-70 | 5 | 0..1 | Sender country code | Country identified for the document sender. | — | Code | `odar:senderCountryCode` |
| <a id="bt-odar-71"></a>BT-ODAR-71 | 5 | 0..1 | Receiver name | Name identified for the document receiver. | — | Text | `odar:receiverName` |
| <a id="bt-odar-72"></a>BT-ODAR-72 | 5 | 0..1 | Receiver country code | Country identified for the document receiver. | — | Code | `odar:receiverCountryCode` |
| <a id="bt-odar-73"></a>BT-ODAR-73 | 5 | 0..1 | Requested ruleset selector | Selector used to request a concrete or dynamically resolved ruleset. | Keep the resolved ruleset identity separately. | Identifier | `odar:requestedRulesetSelector` |
| <a id="bt-odar-74"></a>BT-ODAR-74 | 5 | 0..1 | Detected profile name | Human-readable name of the identified profile. | — | Text | `odar:detectedProfileName` |
| <a id="bt-odar-75"></a>BT-ODAR-75 | 5 | 0..n | Document classification flag | Indicator of an identified document classification. | — | Code | `odar:documentClassificationFlag` |
| <a id="bt-odar-76"></a>BT-ODAR-76 | 5 | 0..1 | Envelope kind | Kind of transport wrapper encountered around the payload. | — | Code | `odar:envelopeKind` |
| <a id="bg-odar-20"></a>**BG-ODAR-20** | 4 | 0..1 | **Ruleset metadata** | Describes the concrete ruleset selected for validation. | — | Group | `odar:ruleset` |
| <a id="bt-odar-77"></a>BT-ODAR-77 | 5 | 0..1 | Ruleset identifier | Identifier or coordinate of the resolved ruleset. | — | Identifier | `odar:rulesetIdentifier` |
| <a id="bt-odar-78"></a>BT-ODAR-78 | 5 | 0..1 | Ruleset name | Human-readable name of the ruleset. | — | Text | `odar:rulesetName` |
| <a id="bt-odar-79"></a>BT-ODAR-79 | 5 | 0..1 | Ruleset deprecated indicator | Whether the ruleset is marked deprecated. | — | Boolean | `odar:rulesetDeprecated` |
| <a id="bg-odar-21"></a>**BG-ODAR-21** | 5 | 0..1 | **Ruleset lifecycle** | Groups lifecycle and applicability evidence for the ruleset. | — | Group | `odar:rulesetLifecycle` |
| <a id="bt-odar-80"></a>BT-ODAR-80 | 6 | 0..1 | Ruleset modification time | Most recent modification time reported for the ruleset status. | — | Date and time | `odar:rulesetModifiedAt` |
| <a id="bt-odar-81"></a>BT-ODAR-81 | 6 | 0..1 | Ruleset lifecycle status code | Coded lifecycle state reported for the ruleset. | — | Code | `odar:lifecycleStatusCode` |
| <a id="bt-odar-82"></a>BT-ODAR-82 | 6 | 0..1 | Ruleset lifecycle status label | Display label of the reported lifecycle status. | — | Text | `odar:lifecycleStatusLabel` |
| <a id="bt-odar-83"></a>BT-ODAR-83 | 6 | 0..1 | Ruleset applicable from | Start of the ruleset applicability interval. | — | Date or date and time | `odar:applicableFrom` |
| <a id="bt-odar-84"></a>BT-ODAR-84 | 6 | 0..1 | Ruleset applicable until | End of the ruleset applicability interval. | — | Date or date and time | `odar:applicableUntil` |
| <a id="bt-odar-85"></a>BT-ODAR-85 | 6 | 0..1 | Ruleset deprecation reason | Reason supplied for ruleset deprecation. | — | Text | `odar:deprecationReason` |
| <a id="bt-odar-86"></a>BT-ODAR-86 | 6 | 0..1 | Replacement ruleset identifier | Identifier of the recommended replacement ruleset. | — | Identifier | `odar:replacementRulesetIdentifier` |
| <a id="bg-odar-22"></a>**BG-ODAR-22** | 4 | 0..1 | **Service invocation** | Groups the invocation metadata reported by a validating service. | HTTP response headers and API timing are transport metadata. | Group | `odar:serviceInvocation` |
| <a id="bt-odar-87"></a>BT-ODAR-87 | 5 | 0..1 | Service invocation timestamp | Timestamp associated with the service invocation. | — | Date and time | `odar:serviceInvocationTimestamp` |
| <a id="bt-odar-88"></a>BT-ODAR-88 | 5 | 0..1 | Reported service invocation duration | Invocation duration explicitly present in a source report. | Keep legacy source evidence separately from validation duration. Use HTTP response headers for API timing in new integrations. | Non-negative integer, ms | `odar:serviceInvocationDurationMillis` |
| <a id="bg-odar-23"></a>**BG-ODAR-23** | 4 | 0..1 | **Validation run evidence** | Groups the producer's aggregate run evidence. | — | Group | `odar:runEvidence` |
| <a id="bt-odar-89"></a>BT-ODAR-89 | 5 | 0..1 | Producer highest severity code | Highest diagnostic severity reported for the run in the producer's vocabulary. | — | Code | `odar:producerHighestSeverityCode` |
| <a id="bt-odar-90"></a>BT-ODAR-90 | 5 | 0..1 | Run interruption indicator | Whether the producer reported an interrupted run. | — | Boolean | `odar:validationInterrupted` |
| <a id="bt-odar-91"></a>BT-ODAR-91 | 5 | 0..1 | Validation duration in milliseconds | Elapsed validation time reported in milliseconds. | Legacy binding through profile 0.7.0. New reports use [BT-ODAR-115](#bt-odar-115) with unit `ms` and the scope of the containing record. | Non-negative integer, ms | `odar:validationDurationMillis` |
| <a id="bt-odar-92"></a>BT-ODAR-92 | 5 | 0..1 | Producer run timestamp | Run timestamp carried in its source lexical form. | Timezone can be absent in source evidence. | Date and time | `odar:runEvidence/@datetime` |
| <a id="bt-odar-93"></a>BT-ODAR-93 | 5 | 0..1 | Producer run filename | Filename carried in source run evidence. | — | Text | `odar:runEvidence/@filename` |
| <a id="bt-odar-94"></a>BT-ODAR-94 | 5 | 0..1 | Producer run status | Aggregate status supplied by the validator. | — | Code | `odar:runEvidence/@sourceStatus` |
| <a id="bt-odar-95"></a>BT-ODAR-95 | 5 | 0..1 | Payload coverage status | Whether the producing report contains evidence about the payload. | — | Code | `odar:runEvidence/@payloadCoverage` |
| <a id="bg-odar-24"></a>**BG-ODAR-24** | 4 | 0..1 | **Producer builds** | Lists the component builds involved in report generation. | — | Group | `odar:producerBuilds` |
| <a id="bg-odar-25"></a>**BG-ODAR-25** | 5 | 1..n | **Producer build** | Identifies one software component build. | — | Group | `odar:build` |
| <a id="bt-odar-96"></a>BT-ODAR-96 | 6 | 1..1 | Build component identifier | Identifier of the component described by the build record. | — | Identifier | `odar:build/@id` |
| <a id="bt-odar-97"></a>BT-ODAR-97 | 6 | 0..1 | Build version | Version of the identified component. | — | Identifier | `odar:build/@version` |
| <a id="bt-odar-98"></a>BT-ODAR-98 | 6 | 0..1 | Build date | Date or timestamp of the software build. | — | Date or date and time | `odar:build/@buildDate` |
| <a id="bg-odar-26"></a>**BG-ODAR-26** | 4 | 0..1 | **Batch summary** | Summarizes outcomes of the producer's batch run. | — | Group | `odar:batchSummary` |
| <a id="bt-odar-99"></a>BT-ODAR-99 | 5 | 0..1 | Batch validation result count | Number of validation reports produced in the batch. | — | Non-negative integer | `odar:batchValidationResults` |
| <a id="bt-odar-100"></a>BT-ODAR-100 | 6 | 0..1 | Compliant batch result count | Number of compliant jobs among validation results. | — | Non-negative integer | `odar:batchValidationResults/@compliant` |
| <a id="bt-odar-101"></a>BT-ODAR-101 | 6 | 0..1 | Non-compliant batch result count | Number of non-compliant jobs among validation results. | — | Non-negative integer | `odar:batchValidationResults/@nonCompliant` |
| <a id="bt-odar-102"></a>BT-ODAR-102 | 6 | 0..1 | Failed batch job count | Number of jobs that could not complete in the corresponding result category. | — | Non-negative integer | `odar:batchValidationResults/@failedJobs`, `odar:batchFeatureResults/@failedJobs`, `odar:batchRepairResults/@failedJobs` |
| <a id="bt-odar-103"></a>BT-ODAR-103 | 5 | 0..1 | Batch feature result count | Number of feature extraction reports produced in the batch. | — | Non-negative integer | `odar:batchFeatureResults` |
| <a id="bt-odar-104"></a>BT-ODAR-104 | 5 | 0..1 | Batch repair result count | Number of repair reports produced in the batch. | — | Non-negative integer | `odar:batchRepairResults` |
| <a id="bt-odar-105"></a>BT-ODAR-105 | 5 | 0..1 | Batch job count | Number of jobs submitted in the batch. | — | Non-negative integer | `odar:batchSummary/@totalJobs` |
| <a id="bt-odar-106"></a>BT-ODAR-106 | 5 | 0..1 | Encrypted batch input count | Number of jobs involving encrypted inputs. | — | Non-negative integer | `odar:batchSummary/@encrypted` |
| <a id="bt-odar-107"></a>BT-ODAR-107 | 5 | 0..1 | Batch parse failure count | Number of inputs that could not be parsed. | — | Non-negative integer | `odar:batchSummary/@failedToParse` |
| <a id="bt-odar-108"></a>BT-ODAR-108 | 5 | 0..1 | Batch memory failure count | Number of jobs that exhausted available memory. | — | Non-negative integer | `odar:batchSummary/@outOfMemory` |
| <a id="bt-odar-109"></a>BT-ODAR-109 | 5 | 0..1 | Batch validator exception count | Number of validation engine exceptions reported. | — | Non-negative integer | `odar:batchSummary/@veraExceptions` |
| <a id="bg-odar-27"></a>**BG-ODAR-27** | 4 | 0..1 | **Conformance target** | Identifies the target and producer-reported outcome for a document. | — | Group | `odar:conformanceTarget` |
| <a id="bt-odar-110"></a>BT-ODAR-110 | 5 | 1..1 | Conformance document reference | Identifies the document assessed against the target. | — | Reference | `odar:conformanceTarget/@documentRef` |
| <a id="bt-odar-111"></a>BT-ODAR-111 | 5 | 0..1 | Conformance profile name | Name of the profile used for the target evaluation. | — | Text | `odar:conformanceTarget/@profileName` |
| <a id="bt-odar-112"></a>BT-ODAR-112 | 5 | 0..1 | Conformance assertion | Whether the producer states that the document complies with the target. | — | Boolean | `odar:conformanceTarget/@isCompliant` |
| <a id="bt-odar-113"></a>BT-ODAR-113 | 5 | 0..1 | Conformance job end status | Producer's terminal execution status for the target evaluation. | — | Code | `odar:conformanceTarget/@jobEndStatus` |
| <a id="bt-odar-114"></a>BT-ODAR-114 | 5 | 0..1 | Conformance statement | Producer's wording of the target outcome. | — | Text | `odar:conformanceTarget/@statement` |
| <a id="bt-odar-115"></a>BT-ODAR-115 | 5 | 0..n | Validation duration | Elapsed time for a validation run, check, conformance target or batch. | Store an identical observation once per owning record. Keep distinct amounts, units, scopes or source evidence. Export to a single-slot source field only when the value is unambiguous. Service invocation and HTTP timing measure separate intervals. | Elapsed amount | `odar:validationDuration` |
| <a id="bt-odar-116"></a>BT-ODAR-116 | 6 | 0..1 | Validation start time | Beginning of a timed validation interval. | Retain the reported value in the source encoding, such as Unix epoch milliseconds. | Timestamp | `odar:validationDuration/@start` |
| <a id="bt-odar-117"></a>BT-ODAR-117 | 6 | 0..1 | Validation finish time | End of a timed validation interval. | Retain the reported value in the source encoding, such as Unix epoch milliseconds. | Timestamp | `odar:validationDuration/@finish` |
| <a id="bt-odar-118"></a>BT-ODAR-118 | 6 | 0..1 | Validation duration unit | Unit in which the duration is expressed. | Use the unit established by the source field or its explicit unit. Omit when unknown. | Code | `odar:validationDuration/@unit` |
| <a id="bt-odar-260"></a>BT-ODAR-260 | 6 | 1..1 | Validation duration scope | Identifies the type of operation whose elapsed time was measured. | Use `run`, `check`, `target` or `batch`. The owning record identifies the specific operation, target or collection. Required for profile 0.8.0 observations. | Code | `odar:validationDuration/@scope` |
| <a id="bt-odar-261"></a>BT-ODAR-261 | 6 | 1..1 | Validation duration origin | Identifies how the elapsed time was obtained. | Use `reported` for a measurement supplied by the producer identified in report metadata. Converting the representation retains the reported origin. Required for profile 0.8.0 observations. | Code | `odar:validationDuration/@origin` |
| <a id="bt-odar-262"></a>BT-ODAR-262 | 6 | 0..1 | Source duration encoding | Identifies the representation used to supply the measurement. | Pilot encodings are `implicit-ms`, `unit-attribute` and `elapsed-clock`. Use this property for native replay. | Code | `odar:validationDuration/@sourceEncoding` |
| <a id="bt-odar-263"></a>BT-ODAR-263 | 6 | 0..1 | Source duration lexical value | Preserves the string originally supplied for an elapsed measurement. | Supply when the amount changes lexical representation, such as `00:00:00.650` normalized to `650` ms. | Text | `odar:validationDuration/@sourceLexicalValue` |
| <a id="bg-odar-28"></a>**BG-ODAR-28** | 5 | 0..1 | **Rule results** | Groups rule-level evidence for the conformance target. | — | Group | `odar:ruleResults` |
| <a id="bt-odar-119"></a>BT-ODAR-119 | 6 | 0..1 | Passed rules count | Number of rules reported as passed. | — | Non-negative integer | `odar:ruleResults/@passedRules` |
| <a id="bt-odar-120"></a>BT-ODAR-120 | 6 | 0..1 | Failed rules count | Number of rules reported as failed. | — | Non-negative integer | `odar:ruleResults/@failedRules` |
| <a id="bt-odar-121"></a>BT-ODAR-121 | 6 | 0..1 | Passed evaluation count | Number of evaluations reported as passed. | — | Non-negative integer | `odar:ruleResults/@passedChecks` |
| <a id="bt-odar-122"></a>BT-ODAR-122 | 6 | 0..1 | Failed evaluation aggregate | Number of failed evaluations reported for the target. | — | Non-negative integer | `odar:ruleResults/@failedChecks` |
| <a id="bg-odar-29"></a>**BG-ODAR-29** | 6 | 0..n | **Rule result** | Identifies the rule and its reported result or counts. | — | Group | `odar:rule` |
| <a id="bt-odar-123"></a>BT-ODAR-123 | 7 | 0..1 | Rule reference identifier | Report-local identifier of the rule evidence record. | — | Identifier | `odar:rule/@xml:id` |
| <a id="bt-odar-124"></a>BT-ODAR-124 | 7 | 0..1 | Rule specification | Specification containing the identified rule. | — | Identifier | `odar:rule/@specification` |
| <a id="bt-odar-125"></a>BT-ODAR-125 | 7 | 0..1 | Rule clause | Clause within the specification associated with the rule. | — | Identifier | `odar:rule/@clause` |
| <a id="bt-odar-126"></a>BT-ODAR-126 | 7 | 0..1 | Rule test number | Number of the test within the specified clause. | — | Identifier | `odar:rule/@testNumber` |
| <a id="bt-odar-127"></a>BT-ODAR-127 | 7 | 0..1 | Rule result status | Producer's status for this rule. | — | Code | `odar:rule/@status` |
| <a id="bt-odar-128"></a>BT-ODAR-128 | 7 | 0..1 | Rule description | Human-readable explanation of what the rule requires. | — | Text | `odar:ruleDescription` |
| <a id="bt-odar-129"></a>BT-ODAR-129 | 7 | 0..1 | Evaluated object type | Type of object to which the rule applies. | — | Code | `odar:evaluatedObjectType` |
| <a id="bt-odar-130"></a>BT-ODAR-130 | 7 | 0..1 | Test expression | Expression executed to evaluate a rule or assertion. | Can also accompany a finding as source evidence. | Expression | `odar:testExpression` |
| <a id="bg-odar-30"></a>**BG-ODAR-30** | 4 | 0..1 | **Execution coverage** | Describes the extent to which the planned validation ran. | — | Group | `odar:executionCoverage` |
| <a id="bt-odar-131"></a>BT-ODAR-131 | 5 | 1..1 | Run coverage state | Overall execution coverage reported or determined for the planned checks. | — | Code | `odar:executionCoverage/@state` |
| <a id="bt-odar-132"></a>BT-ODAR-132 | 5 | 0..1 | Execution mode | Execution strategy such as all checks or fail-fast. | — | Code | `odar:executionCoverage/@mode` |
| <a id="bg-odar-31"></a>**BG-ODAR-31** | 5 | 0..n | **Check execution evidence** | Describes execution of a planned check or ruleset. | Reuses [BT-ODAR-134 order](#bt-odar-134), [BT-ODAR-135 state](#bt-odar-135), [BT-ODAR-136 outcome](#bt-odar-136), [BT-ODAR-137 reason](#bt-odar-137) and [BT-ODAR-139 subject references](#bt-odar-139). | Group | `odar:checkExecution` |
| <a id="bt-odar-138"></a>BT-ODAR-138 | 6 | 0..1 | Executed ruleset locator | Identifies the ruleset associated with the execution record. | — | URI reference | `odar:checkExecution/@ruleset` |
| <a id="bg-odar-32"></a>**BG-ODAR-32** | 4 | 0..n | **Validation check** | Describes a validation check, a source layer or an evaluation associated with a finding. | — | Group | `odar:check` |
| <a id="bt-odar-133"></a>BT-ODAR-133 | 5 | 0..1 | Check kind | Kind of validation applied. | — | Code | `odar:check/@kind`, `odar:checkScope/@kind` |
| <a id="bt-odar-134"></a>BT-ODAR-134 | 5 | 0..1 | Check order | Position of the check in a reported execution sequence. | — | Positive integer | `odar:check/@order`, `odar:checkExecution/@order` |
| <a id="bt-odar-135"></a>BT-ODAR-135 | 5 | 0..1 | Check execution state | Whether the check completed, was skipped or ended in an execution error. | — | Code | `odar:check/@state`, `odar:checkExecution/@state` |
| <a id="bt-odar-136"></a>BT-ODAR-136 | 5 | 0..1 | Check outcome | Technical outcome returned by a completed check. | — | Code | `odar:check/@outcome`, `odar:checkExecution/@outcome` |
| <a id="bt-odar-137"></a>BT-ODAR-137 | 5 | 0..1 | Check execution reason | Reason for an execution state such as skipped or error. | — | Code | `odar:check/@reason`, `odar:checkExecution/@reason` |
| <a id="bt-odar-139"></a>BT-ODAR-139 | 5 | 0..n | Check subject references | Identifies the artifacts to which the check applies. | The binding holds a whitespace-separated list. | Reference | `odar:check/@subjectRefs`, `odar:checkScope/@subjectRefs`, `odar:checkExecution/@subjectRefs` |
| <a id="bt-odar-140"></a>BT-ODAR-140 | 5 | 0..1 | Checked document reference | Identifies the evaluated document for the finding-level check. | — | Reference | `odar:check/@documentRef` |
| <a id="bt-odar-141"></a>BT-ODAR-141 | 5 | 0..1 | Checked rule reference | Identifies the rule record associated with a finding-level check. | — | Reference | `odar:check/@ruleRef` |
| <a id="bt-odar-142"></a>BT-ODAR-142 | 5 | 0..1 | Check status asserted by producer | Source status of an evaluation occurrence. | — | Code | `odar:check/@status` |
| <a id="bt-odar-143"></a>BT-ODAR-143 | 5 | 0..1 | Check instance pointer | Pointer to the instance subtree used by the check. | The empty pointer refers to the document root. | JSON Pointer | `odar:check/@instancePointer` |
| <a id="bt-odar-144"></a>BT-ODAR-144 | 5 | 0..1 | Check schema pointer | Pointer to the schema subtree used by the check. | — | JSON Pointer | `odar:check/@schemaPointer` |
| <a id="bt-odar-145"></a>BT-ODAR-145 | 5 | 0..1 | Producer check outcome | Outcome asserted by a producer for the reported layer. | — | Code | `odar:producerCheckOutcome` |
| <a id="bt-odar-146"></a>BT-ODAR-146 | 5 | 0..1 | Rule artifact kind | Kind of artifact executed or applied by the validator. | — | Code | `odar:ruleArtifactKind` |
| <a id="bt-odar-147"></a>BT-ODAR-147 | 5 | 0..1 | Rule artifact locator kind | Naming scheme or origin of the locator for a validation artifact. | — | Code | `odar:ruleArtifactLocatorKind` |
| <a id="bt-odar-148"></a>BT-ODAR-148 | 5 | 0..1 | Rule artifact locator | Locator that identifies the validation artifact used. | — | URI reference or text | `odar:ruleArtifactLocator` |
| <a id="bg-odar-33"></a>**BG-ODAR-33** | 4 | 0..n | **Check scope** | Describes the boundary and reported evidence of a validation scope. | — | Group | `odar:checkScope` |
| <a id="bt-odar-149"></a>BT-ODAR-149 | 5 | 0..1 | Source scope name | Label by which the source identifies this scope. | — | Identifier | `odar:checkScope/@name` |
| <a id="bt-odar-150"></a>BT-ODAR-150 | 5 | 0..1 | Scope coverage qualifier | Qualifier describing the subset of checks represented. | — | Code | `odar:checkScope/@scope` |
| <a id="bt-odar-151"></a>BT-ODAR-151 | 5 | 0..1 | Producer scope status | Outcome asserted by the source for the scope. | — | Code | `odar:checkScope/@sourceStatus` |
| <a id="bt-odar-152"></a>BT-ODAR-152 | 5 | 0..1 | Source messages section present | Whether the native scope supplied a messages section. | A present empty section can be distinguished from an omitted section. | Boolean | `odar:checkScope/@hasMessagesElement` |
| <a id="bt-odar-153"></a>BT-ODAR-153 | 5 | 0..1 | Detected PDF profile | PDF profile or conformance flavour identified during validation. | — | Identifier | `odar:detectedPdfProfile` |
| <a id="bt-odar-154"></a>BT-ODAR-154 | 5 | 0..1 | Embedding validity | Reported validity of document embedding. | — | Code | `odar:embeddingValidity` |
| <a id="bt-odar-155"></a>BT-ODAR-155 | 5 | 0..1 | Embedded filename validity | Whether the embedded filename meets applicable requirements. | — | Code | `odar:embeddedFilenameValidity` |
| <a id="bt-odar-156"></a>BT-ODAR-156 | 5 | 0..1 | Metadata validity | Whether document metadata passed the scoped check. | — | Code | `odar:metadataValidity` |
| <a id="bt-odar-157"></a>BT-ODAR-157 | 5 | 0..1 | Payload extraction outcome | Outcome reported for extraction of the embedded payload. | — | Code | `odar:payloadExtractionOutcome` |
| <a id="bt-odar-158"></a>BT-ODAR-158 | 5 | 0..1 | Declared guideline identifier | Identifier declared for the applicable guidelines in the payload. | — | Identifier | `odar:declaredGuidelineIdentifier` |
| <a id="bt-odar-159"></a>BT-ODAR-159 | 5 | 0..1 | Detected profile identifier | Identifier of the profile recognized by inspection. | Keep the applied profile separately if explicitly overridden. | Identifier | `odar:detectedProfileIdentifier` |
| <a id="bt-odar-160"></a>BT-ODAR-160 | 5 | 0..1 | Detected document type | Type of business document recognized by the check. | — | Code | `odar:detectedDocumentType` |
| <a id="bt-odar-161"></a>BT-ODAR-161 | 5 | 0..1 | Detected syntax binding | Identifies the specific syntax variant recognized in the document. | — | Code | `odar:detectedSyntaxBinding` |
| <a id="bt-odar-162"></a>BT-ODAR-162 | 5 | 0..1 | XML validity | Reported validity of the XML as a whole. | — | Code | `odar:xmlValidity` |
| <a id="bt-odar-163"></a>BT-ODAR-163 | 5 | 0..1 | Warning presence | Whether the XML scope reports warning-level findings. | — | Code | `odar:warningPresent` |
| <a id="bt-odar-164"></a>BT-ODAR-164 | 5 | 0..1 | Schema validity | Outcome reported for schema conformance. | — | Code | `odar:schemaValidity` |
| <a id="bt-odar-165"></a>BT-ODAR-165 | 5 | 0..1 | Namespace validity | Outcome reported for namespace checks. | — | Code | `odar:namespaceValidity` |
| <a id="bt-odar-166"></a>BT-ODAR-166 | 5 | 0..1 | Encoding validity | Outcome reported for document encoding checks. | — | Code | `odar:encodingValidity` |
| <a id="bt-odar-167"></a>BT-ODAR-167 | 5 | 0..1 | Code-list validity | Outcome reported for the code-list checks. | — | Code | `odar:codeListValidity` |
| <a id="bt-odar-168"></a>BT-ODAR-168 | 5 | 0..1 | Profile validity | Outcome reported for a specific document profile. | Represent distinct profiles separately where supplied. | Code | `odar:profileValidity` |
| <a id="bt-odar-169"></a>BT-ODAR-169 | 6 | 0..1 | Evaluated profile qualifier | Identifies the profile to which the validity assertion applies. | — | Identifier | `odar:profileValidity/@profile` |
| <a id="bt-odar-170"></a>BT-ODAR-170 | 5 | 0..1 | Syntax validity | Outcome reported for document syntax or format checks. | — | Code | `odar:syntaxValidity` |
| <a id="bt-odar-171"></a>BT-ODAR-171 | 5 | 0..1 | VAT validity | Outcome reported for validation of value-added-tax constraints. | — | Code | `odar:vatValidity` |
| <a id="bt-odar-172"></a>BT-ODAR-172 | 5 | 0..1 | Business rule validity | Aggregate outcome reported for business rule checks in the scope. | — | Code | `odar:businessRuleValidity` |
| <a id="bt-odar-173"></a>BT-ODAR-173 | 5 | 0..1 | Embedded report | Supplemental report or report representation carried within the validation result. | Interpret it according to its representation. Source text may contain rules without independently addressable fields. | Text | `odar:embeddedReport` |
| <a id="bt-odar-174"></a>BT-ODAR-174 | 6 | 1..1 | Embedded report representation | Identifies the encoding or representation of supplemental report content. | — | Code | `odar:embeddedReport/@representation` |
| <a id="bg-odar-34"></a>**BG-ODAR-34** | 5 | 0..1 | **Check execution details** | Groups reported details about how the check was performed. | — | Group | `odar:checkEvidence` |
| <a id="bt-odar-175"></a>BT-ODAR-175 | 6 | 0..1 | Document generation | Producer's label for the evaluated generation of the document syntax. | — | Identifier | `odar:documentGeneration` |
| <a id="bt-odar-176"></a>BT-ODAR-176 | 6 | 0..1 | Checked profile identifier | Profile against which the check was run. | — | Identifier | `odar:checkedProfileIdentifier` |
| <a id="bg-odar-35"></a>**BG-ODAR-35** | 6 | 0..1 | **Check execution engine** | Identifies the engine that executed the check. | — | Group | `odar:checkExecutionEngine` |
| <a id="bt-odar-177"></a>BT-ODAR-177 | 7 | 0..1 | Check execution engine version | Version of the reported check execution engine. | — | Identifier | `odar:checkExecutionEngine/@version` |
| <a id="bt-odar-178"></a>BT-ODAR-178 | 6 | 0..1 | Signature result | Producer-reported information about a digital signature or the outcome of checking it. | — | Text | `odar:signatureResult` |
| <a id="bt-odar-275"></a>BT-ODAR-275 | 6 | 0..1 | PDF generation tool hint | A heuristic label for the tool that may have generated the PDF. | Preserve the reported label, including explicit unknown values. The hint supplies no evidence about digital signatures. | Text | `odar:pdfGenerationToolHint` |
| <a id="bg-odar-36"></a>**BG-ODAR-36** | 6 | 0..1 | **Rule counts** | Groups producer-reported trigger and failure counts. | — | Group | `odar:ruleCounts` |
| <a id="bt-odar-179"></a>BT-ODAR-179 | 7 | 0..1 | Fired rule count | Number of rules reported as fired. | — | Non-negative integer | `odar:firedRuleCount` |
| <a id="bt-odar-180"></a>BT-ODAR-180 | 7 | 0..1 | Failed rule count | Number of rules reported as failed. | — | Non-negative integer | `odar:failedRuleCount` |
| <a id="bg-odar-37"></a>**BG-ODAR-37** | 2 | 0..1 | **Technical result digest** | Summarizes validation outcome and known findings for the report scope. | — | Group | `xvrl:digest` |
| <a id="bt-odar-181"></a>BT-ODAR-181 | 3 | 0..1 | Technical validity | Technical validity for the covered report scope. | — | Code | `xvrl:digest/@valid` |
| <a id="bt-odar-182"></a>BT-ODAR-182 | 3 | 0..1 | Error finding count | Number of error findings counted for the digest. | — | Non-negative integer | `xvrl:digest/@error-count` |
| <a id="bt-odar-183"></a>BT-ODAR-183 | 3 | 0..n | Error rule codes | Codes associated with error findings in the digest. | — | Identifier | `xvrl:digest/@error-codes` |
| <a id="bg-odar-52"></a>**BG-ODAR-52** | 2 | 0..1 | **Source findings** | Carries producer findings outside the target execution scope. | These findings are source evidence. A target can reconstruct them without counting them as findings of the target engine. Each source finding reuses the [BG-ODAR-38 finding structure](#bg-odar-38). | Group | `odar:sourceFindings` |
| <a id="bg-odar-38"></a>**BG-ODAR-38** | 2 | 0..n | **Finding** | One diagnostic occurrence in a validation scope. | — | Group | `xvrl:detection` |
| <a id="bt-odar-184"></a>BT-ODAR-184 | 3 | 0..1 | Finding occurrence identifier | Report-local identifier of the diagnostic occurrence. | — | Identifier | `xvrl:detection/@xml:id` |
| <a id="bt-odar-185"></a>BT-ODAR-185 | 3 | 0..1 | Validation rule identifier | Identifier of the validation rule associated with the finding. | Interpret it within the applicable ruleset. Repeated findings may share a rule identifier. For example, valitool and phive both map the rule identifier BR-DE-TMP-32 here. | Identifier | `xvrl:detection/@code` |
| <a id="bt-odar-186"></a>BT-ODAR-186 | 3 | 0..1 | Finding severity | Normalized severity of the diagnostic. | — | Code | `xvrl:detection/@severity` |
| <a id="bt-odar-187"></a>BT-ODAR-187 | 3 | 0..n | Finding message | Human-readable diagnostic text. | — | Text | `xvrl:message` |
| <a id="bt-odar-188"></a>BT-ODAR-188 | 4 | 0..1 | Finding message language | Language of the diagnostic text. | — | Language code | `xvrl:message/@xml:lang` |
| <a id="bt-odar-189"></a>BT-ODAR-189 | 4 | 0..1 | Finding message identifier | Report-local identifier of the message. | — | Identifier | `xvrl:message/@xml:id` |
| <a id="bt-odar-190"></a>BT-ODAR-190 | 3 | 0..n | Rule label | Human-readable label for the rule, independent of a particular producer's rendering. | — | Text | `odar:ruleLabel` |
| <a id="bt-odar-191"></a>BT-ODAR-191 | 4 | 0..1 | Rule label language | Language of the rule label. | — | Language code | `odar:ruleLabel/@xml:lang` |
| <a id="bg-odar-39"></a>**BG-ODAR-39** | 3 | 0..n | **Finding location** | Identifies a location in the evaluated artifact. | — | Group | `xvrl:location` |
| <a id="bt-odar-192"></a>BT-ODAR-192 | 4 | 0..1 | Location resource locator | Resource containing the finding location. | — | URI reference | `xvrl:location/@href` |
| <a id="bt-odar-193"></a>BT-ODAR-193 | 4 | 0..1 | Location line number | Line of the finding location in text. | — | Positive integer | `xvrl:location/@line` |
| <a id="bt-odar-194"></a>BT-ODAR-194 | 4 | 0..1 | Location column number | Column of the finding location in text. | — | Positive integer | `xvrl:location/@column` |
| <a id="bt-odar-195"></a>BT-ODAR-195 | 4 | 0..1 | Location XPath | XPath locating the finding within the document. | — | XPath expression | `xvrl:location/@xpath` |
| <a id="bt-odar-196"></a>BT-ODAR-196 | 4 | 0..1 | Location JSON Pointer | Pointer locating the finding within the instance. | — | JSON Pointer | `xvrl:location/@jsonpointer` |
| <a id="bt-odar-197"></a>BT-ODAR-197 | 4 | 0..1 | Location PDF object context | Producer-supplied PDF object context for this finding. | Legacy binding through profile 0.8.0. Use [BT-ODAR-204](#bt-odar-204) for new reports. | Locator | `xvrl:location/@odar:pdf-context` |
| <a id="bg-odar-51"></a>**BG-ODAR-51** | 3 | 0..n | **Finding context** | Groups structured supporting evidence supplied for the finding. | Context may carry a [BG-ODAR-39 finding location](#bg-odar-39) or related artifact evidence. | Group | `xvrl:context` |
| <a id="bg-odar-40"></a>**BG-ODAR-40** | 3 | 0..n | **Rule definition location** | Identifies the location of an evaluated rule in its definition. | — | Group | `odar:ruleLocation` |
| <a id="bt-odar-198"></a>BT-ODAR-198 | 4 | 0..1 | Rule definition resource | Identifier of the resource containing the rule. | — | URI reference | `odar:ruleLocation/@href` |
| <a id="bt-odar-199"></a>BT-ODAR-199 | 4 | 1..1 | Rule locator kind | Identifies the syntax of the pointer into the rule resource. | — | Code | `odar:ruleLocation/@kind` |
| <a id="bt-odar-200"></a>BT-ODAR-200 | 4 | 1..1 | Rule definition pointer | Locator of the rule or keyword in its defining resource. | — | Locator | `odar:ruleLocation/@pointer` |
| <a id="bg-odar-41"></a>**BG-ODAR-41** | 3 | 0..1 | **Object location set** | Groups supplied object locations with a common format and source scope. | A group may describe one failed occurrence or a rule finding. Count and completeness are optional and describe the scope of the group. | Group | `odar:locationSet` |
| <a id="bt-odar-201"></a>BT-ODAR-201 | 4 | 1..1 | Object location format | Format needed to interpret the supplied paths. | Use the reported path format. The pilot uses `VERAPDF_CONTEXT` for the veraPDF context notation, including when a valitool report supplies that notation. | Code | `odar:locationSet/@format` |
| <a id="bt-odar-264"></a>BT-ODAR-264 | 4 | 1..1 | Object location scope | Identifies which unit of source evidence owns the location set. | Use `occurrence` for a distinct failed check occurrence or `finding` for the paths attached to a rule finding. Profile 0.9.0 requires this property. | Code | `odar:locationSet/@scope` |
| <a id="bt-odar-265"></a>BT-ODAR-265 | 4 | 1..1 | Object location origin | Identifies how the object paths were obtained. | Use `reported` when the producer identified in the report supplied the paths. The path format identifies the notation. Profile 0.9.0 requires this property. | Code | `odar:locationSet/@origin` |
| <a id="bt-odar-202"></a>BT-ODAR-202 | 4 | 0..1 | Failed evaluation count | Total failed evaluations for the rule and scope. | Preserve the count independently of the number of supplied paths. | Non-negative integer | `odar:locationSet/@failedChecks`, `odar:rule/@failedChecks` |
| <a id="bt-odar-203"></a>BT-ODAR-203 | 4 | 0..1 | Location coverage completeness | Whether delivered paths cover the failed evaluations to the stated granularity. | An absent value expresses unknown completeness. | Boolean | `odar:locationSet/@complete` |
| <a id="bg-odar-42"></a>**BG-ODAR-42** | 4 | 0..n | **Object location** | Locates an individual object affected by the finding. | — | Group | `odar:objectLocation` |
| <a id="bt-odar-204"></a>BT-ODAR-204 | 5 | 1..1 | Object location path | Path locating an object in the evaluated artifact. | Retain the original value, order and associated details. Interpret the path using the declared format. | Locator | `odar:objectLocation/@path` |
| <a id="bt-odar-205"></a>BT-ODAR-205 | 5 | 0..1 | Object location context | Additional context accompanying the object path. | — | Text | `odar:objectLocationContext` |
| <a id="bg-odar-43"></a>**BG-ODAR-43** | 3 | 0..1 | **Envelope finding** | Describes validation of a transport envelope or its relationship to the payload. | — | Group | `odar:envelopeFinding` |
| <a id="bt-odar-206"></a>BT-ODAR-206 | 4 | 0..1 | Envelope check family | Names the envelope family to which the finding applies. | — | Code | `odar:envelopeFinding/@family` |
| <a id="bt-odar-207"></a>BT-ODAR-207 | 4 | 1..1 | Envelope check kind | Kind of envelope check that produced the finding. | — | Code | `odar:envelopeFinding/@kind` |
| <a id="bt-odar-208"></a>BT-ODAR-208 | 4 | 0..n | Envelope finding subjects | Identifies the envelope, payload or both as the subjects of the finding. | — | Reference | `odar:envelopeFinding/@subjectRefs` |
| <a id="bg-odar-44"></a>**BG-ODAR-44** | 3 | 0..n | **Finding evidence** | Preserves named observed values and producer evidence associated with the finding. | — | Group | `odar:findingEvidence` |
| <a id="bt-odar-209"></a>BT-ODAR-209 | 4 | 0..1 | Producer finding ordinal | Sequence number assigned to the finding by the producer. | — | Integer | `odar:producerFindingOrdinal` |
| <a id="bt-odar-210"></a>BT-ODAR-210 | 4 | 0..1 | Producer severity code | Severity code in the originating producer's vocabulary. | — | Code | `odar:producerSeverityCode`, `odar:findingEvidence/@sourceLevel` |
| <a id="bt-odar-211"></a>BT-ODAR-211 | 4 | 0..1 | Producer severity label | Localized label for the source severity. | — | Text | `odar:producerSeverityLabel` |
| <a id="bt-odar-212"></a>BT-ODAR-212 | 4 | 0..1 | Producer finding category code | Category under which the producer classified the finding. | — | Code | `odar:producerFindingCategoryCode` |
| <a id="bt-odar-213"></a>BT-ODAR-213 | 4 | 0..1 | Producer diagnostic code | Identifier of the producer's diagnostic or message class. | — | Code | `odar:producerDiagnosticCode`, `odar:findingEvidence/@type` |
| <a id="bt-odar-214"></a>BT-ODAR-214 | 4 | 0..1 | Producer rule identifier | Rule or check code preserved from source evidence. | Use the shared identifier when meaning and lexical value agree and a source position records the association. Preserve a differing alias explicitly. | Identifier | `odar:producerRuleIdentifier` |
| <a id="bt-odar-215"></a>BT-ODAR-215 | 4 | 0..1 | Producer test identifier | Identifier reported for the test that gave rise to the finding. | — | Identifier | `odar:producerTestIdentifier` |
| <a id="bt-odar-216"></a>BT-ODAR-216 | 4 | 0..1 | Producer finding message | Diagnostic wording supplied by the source. | Use the shared message when wording, language and role agree and a source position records the association. Preserve a differing source message explicitly. | Text | `odar:producerFindingMessage` |
| <a id="bt-odar-258"></a>BT-ODAR-258 | 4 | 0..1 | Shared source message position | Identifies where the shared XVRL message occurs in the ordered source finding evidence. | A native exporter restores the source field at this position, counting from one. The marker identifies the shared message as producer evidence. | Positive integer | `odar:findingEvidence/@sourceMessagePosition` |
| <a id="bt-odar-259"></a>BT-ODAR-259 | 4 | 0..1 | Shared source rule identifier position | Identifies where the shared XVRL rule identifier occurs in the ordered source finding evidence. | A native exporter restores the source field at this position, counting from one. Use only for the same ruleset and identifier scheme. | Positive integer | `odar:findingEvidence/@sourceRuleIdentifierPosition` |
| <a id="bt-odar-266"></a>BT-ODAR-266 | 4 | 0..1 | Shared source object path position | Identifies where the shared PDF object path occurs in the ordered source finding evidence. | A native exporter restores the source field at this position, counting from one. Use when the source field and one occurrence path represent the same locator. | Positive integer | `odar:findingEvidence/@sourceObjectPathPosition` |
| <a id="bt-odar-217"></a>BT-ODAR-217 | 4 | 0..1 | Underlying error message | Lower-level diagnostic wording associated with the finding or object location. | — | Text | `odar:underlyingErrorMessage` |
| <a id="bt-odar-218"></a>BT-ODAR-218 | 4 | 0..1 | Underlying rule message | Lower-level assertion or rule description supplied by the checking engine. | — | Text | `odar:underlyingRuleMessage` |
| <a id="bt-odar-219"></a>BT-ODAR-219 | 4 | 0..1 | Finding timestamp | Time reported for occurrence of the diagnostic. | — | Date and time | `odar:findingTimestamp` |
| <a id="bt-odar-220"></a>BT-ODAR-220 | 4 | 0..1 | Rule category code | Category assigned to the evaluated rule. | — | Code | `odar:ruleCategoryCode` |
| <a id="bt-odar-221"></a>BT-ODAR-221 | 4 | 0..1 | VAT assessment code | Code expressing how a diagnostic affects VAT assessment. | — | Code | `odar:vatAssessmentCode` |
| <a id="bt-odar-222"></a>BT-ODAR-222 | 4 | 0..1 | Acceptance impact | Effect attributed to a diagnostic by an acceptance policy. | — | Code | `odar:acceptanceImpact` |
| <a id="bt-odar-223"></a>BT-ODAR-223 | 4 | 0..1 | Finding profile identifier | Profile to which this particular finding is attributed. | — | Identifier | `odar:findingProfileIdentifier` |
| <a id="bt-odar-224"></a>BT-ODAR-224 | 4 | 0..1 | Observed value | Lexical value encountered at the diagnostic location. | — | Text | `odar:observedValue` |
| <a id="bt-odar-225"></a>BT-ODAR-225 | 4 | 0..1 | Reported node name | Name of the affected document node. | — | Qualified name or text | `odar:reportedNodeName` |
| <a id="bt-odar-226"></a>BT-ODAR-226 | 4 | 0..1 | Reported attribute name | Name of the affected document attribute. | — | Qualified name or text | `odar:reportedAttributeName` |
| <a id="bt-odar-227"></a>BT-ODAR-227 | 4 | 0..1 | Reported XPath | XPath preserved as supplied by the source. | A lexical XPath may omit bindings needed to evaluate it. | XPath expression | `odar:reportedXPath` |
| <a id="bt-odar-228"></a>BT-ODAR-228 | 4 | 0..1 | Reported finding path | Source locator supplied for the affected content. | — | Locator | `odar:reportedFindingPath` |
| <a id="bt-odar-229"></a>BT-ODAR-229 | 4 | 0..1 | Reported location text | Source location evidence in its original syntax. | — | Text | `odar:reportedLocation`, `odar:findingEvidence/@location` |
| <a id="bt-odar-230"></a>BT-ODAR-230 | 4 | 0..1 | Reported location kind | Syntax or interpretation of the reported location. | — | Code | `odar:findingEvidence/@locationKind` |
| <a id="bt-odar-231"></a>BT-ODAR-231 | 4 | 0..1 | Reported test criterion | Source expression associated with the evaluated criterion. | — | Expression | `odar:findingEvidence/@criterion` |
| <a id="bg-odar-45"></a>**BG-ODAR-45** | 4 | 0..1 | **Reported coordinates** | Groups a source location's resource and coordinates. | — | Group | `odar:reportedCoordinates` |
| <a id="bt-odar-232"></a>BT-ODAR-232 | 5 | 0..1 | Reported location resource | Resource identifier preserved as supplied by the producer. | — | Identifier | `odar:reportedResource` |
| <a id="bt-odar-233"></a>BT-ODAR-233 | 5 | 0..1 | Reported line | Line value asserted by the producer. | May preserve a source sentinel for unknown position. | Integer | `odar:reportedLine` |
| <a id="bt-odar-234"></a>BT-ODAR-234 | 5 | 0..1 | Reported column | Column value asserted by the producer. | May preserve a source sentinel for unknown position. | Integer | `odar:reportedColumn` |
| <a id="bg-odar-46"></a>**BG-ODAR-46** | 4 | 0..1 | **Execution exception** | Diagnostic from an exception raised during validation. | — | Group | `odar:executionException` |
| <a id="bt-odar-235"></a>BT-ODAR-235 | 5 | 0..1 | Exception type | Type or class identified for the exception. | — | Identifier | `odar:exceptionType` |
| <a id="bt-odar-236"></a>BT-ODAR-236 | 5 | 0..1 | Exception message | Text attached to the exception. | — | Text | `odar:exceptionMessage` |
| <a id="bt-odar-237"></a>BT-ODAR-237 | 5 | 0..1 | Exception stack trace | Execution trace supplied for the exception. | Apply disclosure policy before transmitting implementation details. | Text | `odar:exceptionStackTrace` |
| <a id="bg-odar-47"></a>**BG-ODAR-47** | 4 | 0..1 | **Related business terms** | Groups identifiers of business terms relevant to the finding. | — | Group | `odar:relatedTerms` |
| <a id="bt-odar-238"></a>BT-ODAR-238 | 5 | 0..n | Related business term identifier | Identifies a business term that contributed to the diagnostic. | — | Identifier | `odar:relatedBusinessTermIdentifier` |
| <a id="bt-odar-239"></a>BT-ODAR-239 | 6 | 0..1 | Related term source identifier | Identifier attached to a related term in the original scheme. | — | Identifier | `odar:relatedBusinessTermIdentifier/@ID` |
| <a id="bt-odar-240"></a>BT-ODAR-240 | 6 | 0..1 | Related term observed value | Value found for the referenced business term. | — | Text | `odar:relatedBusinessTermIdentifier/@foundValue` |
| <a id="bg-odar-48"></a>**BG-ODAR-48** | 4 | 0..1 | **Calculation data** | Preserves the versioned calculation and inputs underlying a finding. | Use the supplied results as evidence without reassessing them on read. | Group | `odar:calculationData` |
| <a id="bt-odar-241"></a>BT-ODAR-241 | 5 | 1..1 | Calculation method | Method used to derive the validation result. | — | Identifier | `odar:calculationData/@method` |
| <a id="bt-odar-242"></a>BT-ODAR-242 | 5 | 1..1 | Calculation origin | Origin of the calculation or its data. | — | Identifier | `odar:calculationData/@origin` |
| <a id="bt-odar-243"></a>BT-ODAR-243 | 5 | 1..1 | Calculation version | Version of the calculation evidence contract or method. | — | Identifier | `odar:calculationData/@version` |
| <a id="bt-odar-244"></a>BT-ODAR-244 | 5 | 0..1 | Calculation currency code | Currency of the reported calculation values. | — | Code | `odar:currencyCode` |
| <a id="bt-odar-245"></a>BT-ODAR-245 | 5 | 0..1 | Calculated value | Value derived from the calculation method. | — | Decimal | `odar:calculatedValue` |
| <a id="bt-odar-246"></a>BT-ODAR-246 | 5 | 0..1 | Stated value | Value stated in the evaluated document. | — | Decimal | `odar:statedValue` |
| <a id="bt-odar-247"></a>BT-ODAR-247 | 5 | 0..1 | Value difference | Reported difference between calculated and stated values. | — | Decimal | `odar:valueDifference` |
| <a id="bt-odar-248"></a>BT-ODAR-248 | 5 | 0..1 | Tolerance value | Numerical tolerance applicable to the comparison. | — | Decimal | `odar:toleranceValue` |
| <a id="bt-odar-249"></a>BT-ODAR-249 | 5 | 0..1 | Tolerance basis | Basis or source of the tolerance. | — | Identifier or text | `odar:toleranceBasis` |
| <a id="bt-odar-250"></a>BT-ODAR-250 | 5 | 0..1 | Calculation contribution count | Number of contributing items reported by the calculation method. | — | Non-negative integer | `odar:calculationContributionCount` |
| <a id="bg-odar-49"></a>**BG-ODAR-49** | 5 | 0..n | **Calculation fact** | One fact or intermediate result used in the calculation. | The valitool source limits a calculation to 128 facts. | Group | `odar:calculationFact` |
| <a id="bt-odar-251"></a>BT-ODAR-251 | 6 | 1..1 | Calculation fact role | Role of the fact within the calculation. | — | Code | `odar:calculationFact/@role` |
| <a id="bt-odar-252"></a>BT-ODAR-252 | 6 | 0..1 | Calculation fact operation | Operation used to produce or apply the fact. | — | Code | `odar:calculationFact/@operation` |
| <a id="bt-odar-253"></a>BT-ODAR-253 | 6 | 0..1 | Calculation fact amount | Amount supplied for the calculation fact. | Mutually exclusive with fact text in the valitool source. | Decimal | `odar:factAmount` |
| <a id="bt-odar-254"></a>BT-ODAR-254 | 6 | 0..1 | Calculation fact text | Text supplied for the calculation fact. | Mutually exclusive with fact amount in the valitool source. | Text | `odar:factText` |
| <a id="bt-odar-255"></a>BT-ODAR-255 | 6 | 0..1 | Calculation fact count | Count supplied as part of the calculation fact. | — | Non-negative integer | `odar:factCount` |
| <a id="bg-odar-50"></a>**BG-ODAR-50** | 6 | 0..n | **Calculation operand** | Input used in an operation of the calculation. | The valitool source limits a calculation fact to eight operands. Each operand carries one number or one code. | Group | `odar:calculationOperand` |
| <a id="bt-odar-256"></a>BT-ODAR-256 | 7 | 0..1 | Operand numerical value | Numerical value carried by the operand. | — | Decimal | `odar:operandNumber` |
| <a id="bt-odar-257"></a>BT-ODAR-257 | 7 | 0..1 | Operand code | Coded value carried by the operand. | — | Code | `odar:operandCode` |

## Shared field rules

The ODAR element vocabulary names document-validation concepts. A producer identifies itself with the generic XVRL validator record and optional version. Preserve original contract identifiers and native lexical values as provenance, through named provenance groups such as `odar:sourceReport`. Consumer queries and presentation use common fields for shared concepts. A new producer needs an adapter and evidence for its mapping. Adding a producer to the model does not reserve a new element name.

`odar:artifactHash` carries the hash value, its algorithm, the artifact reference, and its evidence origin. Use the same element for an original file and for an embedded payload. The reference identifies which bytes were hashed. Equal algorithms and values only establish equality for the referenced byte sequences. A reported digest remains distinct from one computed by the adapter.

| Source | Shared representation in the pilot |
| --- | --- |
| valitool report | Reported SHA-256 for the original file and the XML. In a hybrid invoice the carrier and XML have different artifact references. For standalone XML both native fields can refer to the same input. Equal values with the same algorithm and subject use one hash record and are omitted from the source header evidence. |
| phive and phorm | A complete base64 source supplies the bytes for a computed SHA-256 on the reported representation, linked to the input. The captured phive XML representation has different bytes from the original file. Partial or absent source bytes produce no complete-representation hash. The captured phorm reports omit the source bytes. |
| KoSIT CVR | Preserve a reported hash and its algorithm in the original evidence context. The scoped interop adapter supplies a verified SHA-256 on the input after checking the native source fingerprint. |
| Mustang, veraPDF and the JSON Schema capture | The tested report shapes supply no artifact hash. The model leaves it absent. |

The verifier checks the neutral element vocabulary for every covered producer after binding conversion. Source-specific CVR attributes can remain as provenance in the legacy reversible CVR path. The generated ODAR reports use the same artifact-hash element for CVR evidence and the normalized artifact identity. [Pilot vocabulary check](../pilot/report_contract.py) · [Feature matrix](mappings/features.md)

## Execution, outcome and coverage

The JSON Schema and KoSIT pilots use the same execution state and technical outcome vocabulary. Every state applies to an identified check or ruleset within the recorded plan.

| Execution state | Technical outcome | Evidence |
| --- | --- | --- |
| `completed` | `passed` or `failed` | The check ran to completion and returned its result. A violated assertion is `completed` with outcome `failed`. |
| `skipped` | Absent | The check did not run. Retain the reason, for example a prior failed check under a fail-fast policy. |
| `error` | Absent | An attempt ended in a processing error. Retain the reason and diagnostic when supplied. |

ODAR derives the XVRL digest for explicitly planned checks. A completed check contributes `true` or `false`. A skipped check or execution error contributes `undetermined`. A mix of completed and incomplete checks yields a run digest of `partial`, while preserving the outcome of each completed check. When no check provides a usable outcome, the digest is `undetermined`. When every planned check completed, the digest is `false` if any check failed, otherwise `true`. This rule applies only to the recorded technical scope. Preserve any independently supplied producer assertion or policy decision separately.

The check state and reason use the same fields in `odar:check` and in supplemental `odar:checkExecution` records. JSON Schema supplies a structured location in the evaluated document and a separate pointer into the schema. KoSIT can express a skipped set as a marker alongside a positive step digest. The CVR adapter uses the explicit marker as the evidence for execution. Missing data alone leaves execution unknown. [JSON Schema pilot](../pilot/README.md#json-schema-configuration) · [KoSIT conversion pilot](../pilot/shared-schematron.md#incomplete-kosit-run)

## Rendering shared findings

One renderer can use the same report layout for valitool and Mustang. For matching findings, render the check scope and use the same row for normalized severity, message, rule identifier and location. Use the same optional detail area for information such as a criterion, a business term or calculation evidence. Omit unavailable values. The validator name and version are provenance.

| What to render | Behavior for the current adapters |
| --- | --- |
| Finding list | Both adapters emit XVRL detections with messages and normalized severity. They can share one finding component. A locator or rule identifier can use the same display slot when mapped. A lexical XPath with missing namespace bindings can be shown as text with its original context. |
| Grouping and summaries | Both reports can use the same artifact and check grouping when the scopes are equivalent. A Mustang source summary can disagree with a component result. Explicitly label producer assertions, technical outcomes and policy decisions so that a renderer keeps the distinction. |
| Supplementary evidence | Mustang can embed veraPDF output as unstructured text. The current adapter retains that information as text, which a renderer can display in the details area. An equivalent structured PDF finding would use the shared finding row only after the source supplies structured data or a reliable adapter extracts it. Valitool's calculation and acceptance evidence can use distinct components when the user opens these details. |

The XML comparison viewer shows the wire format, including its supplemental records. The shared renderer uses the semantic findings and omits absent fields. The demonstration verifies an identical finding row for BR-DE-15 from both validators. [Feature matrix](mappings/features.md) · [Mustang binding](mappings/mustang.md) · [valitool report binding](mappings/valitool.md)

## Consolidation candidates

Profile 0.7.0 consolidates [source message text](#bt-odar-216) and [producer rule identifiers](#bt-odar-214) with their shared values when the adapter establishes equivalence. Source positions [BT-ODAR-258](#bt-odar-258) and [BT-ODAR-259](#bt-odar-259) preserve the original field association and order. Explicit source alternatives remain available. Readers accept the earlier representation with both values. Profile 0.8.0 uses [one validation duration property](#bt-odar-115) with [unit](#bt-odar-118), [scope](#bt-odar-260) and [origin](#bt-odar-261). [Source encoding](#bt-odar-262) and [original lexical value](#bt-odar-263) support native replay. Readers accept [the earlier millisecond binding](#bt-odar-91). Profile 0.9.0 uses [the same PDF object path](#bt-odar-204) for single occurrences and groups of locations. [Scope](#bt-odar-264) and [origin](#bt-odar-265) retain the source association. Failed evaluation count and completeness remain independent. Readers accept [the earlier per-occurrence binding](#bt-odar-197).

Keep the [reported XPath](#bt-odar-227) when its lexical value differs from the [normalized locator](#bt-odar-195). Keep [technical validity](#bt-odar-181), [producer validity](#bt-odar-40) and [policy assessment](#bt-odar-41) independent. Resolve the [digest subject](#bt-odar-56) before comparing hashes for an original file and a serialized representation. Duration and PDF locator bindings are further migration candidates.

## Intake decision policy

`urn:odar:policy:intake:1` uses the technical validity of the identified scope. The receiving service confirms from trusted validation-plan evidence that the source result addresses the required scope. The default for an unconfirmed scope is manual review. A producer’s own recommendation remains in the referenced report.

| Scope confirmation and technical result | Disposition | Reason code |
| --- | --- | --- |
| Scope unconfirmed, any result | `manual-review` | `required-scope-unconfirmed` |
| Confirmed, `true` | `accept` | `required-checks-passed` |
| Confirmed, `false` | `reject` | `required-check-failed` |
| Confirmed, `partial` | `manual-review` | `incomplete-execution` |
| Confirmed, `undetermined` or absent | `manual-review` | `technical-result-undetermined` |

The partial case can contain a real failed check. Routing remains manual under this policy until a policy explicitly authorizes a decision on that evidence. The batch envelope is a static pilot with two tested bindings. Applications can use its decisions to route submissions and follow report references for detail.

## Versioning and compatibility

- Every ODAR report identifies its format profile and its version in the report itself. The XML and JSON bindings carry the same value. The serialization version, producer version, validation ruleset and assessment policy have independent identifiers or versions.
- A reader checks the profile version before evaluating report semantics. When a version or a required feature is unsupported, the reader reports that limitation explicitly. It can retain or forward the original data. Claims about the report's meaning require understood semantics.
- A stable major version should keep field meanings and the required wire contract compatible. Introduce new document types, rulesets and assessment schemes through versioned identifiers and additive extensions where practical. Unknown optional data should survive conversion. A change that breaks the established contract needs a new major version and an explicit migration path.
- The provisional pilot writes profile version `0.10.0` and accepts earlier pilot profiles `0.1.0` through `0.9.0` reports for interpretation. New pilot versions require an explicit reader update or a tested migration. This makes its acceptance behavior predictable while the report contract is being designed. [Pilot wire marker and tests](../pilot/README.md#report-profile-version)
