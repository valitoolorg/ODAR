# Roadmap

ODAR is at the interoperability pilot stage. The pilot implements report profile `0.10.0`. The first public pilot and the first versioned specification draft are separate milestones.

## 1. Compare real report contracts

- **Demonstrated.** Documented the valitool report, KoSIT CVR, phive, phorm, Mustang and veraPDF contracts. The feature matrix and bidirectional mappings relate observed capabilities and known gaps to the semantic model. [Feature matrix and mappings](docs/mappings/README.md)
- **Demonstrated.** Exercised an archival PDF/A document, a JSON configuration document and a hybrid invoice. The examples cover completed, failed, interrupted and skipped checks, repeated failures, incomplete location lists and the distinction between validation results and intake decisions. [Pilot fixtures and results](pilot/README.md#fixtures-and-observed-results)
- **Demonstrated.** Added a synthetic XML purchase order with a line amount check and XML/JSON round-trip evidence. [Purchase order pilot](pilot/README.md#xml-purchase-order)
- **Open.** Invite external validator maintainers to review mappings and record decisions on profile and identifier maintenance in public issues.

## 2. Validate the common model and bindings

- **Demonstrated in the pilot.** Defined a semantic catalogue with BG and BT identifiers and paired XVRL XML and ODAR JSON representations. The verifier checks scope, provenance, locations, decisions, optional foreign data and source preservation. The pilot exercises native reverse mappings and reports conditional projections and losses. [Semantic model](docs/model.md) · [Pilot verification](pilot/README.md#run-the-verification)
- **Demonstrated in the pilot.** Compared common findings from different validators on the same documents and rendered them using one viewer. The batch API example carries `accept`, `reject` and `manual-review` in both bindings. [Shared report renderer](pilot/README.md#shared-report-renderer) · [Batch intake](pilot/README.md#batch-intake-decisions)
- **Demonstrated in one reader.** XML Calabash's XVRL text formatter displays reported findings and locations. Its output omits skipped execution, skip reasons and the partial digest. [Reader test](docs/xvrl-reader.md)
- **Open.** Decide how to surface incomplete execution to core XVRL readers and verify that behavior with another reader. Test a focused alternative mapping against the same cases where XVRL is uncertain, document the trade-offs, and then settle the normative binding and extension rules. [Selection criteria](docs/interoperability.md#pilot-and-decision-criteria)

## 3. Publish and stabilize the draft

- **Prepared.** Publish the pilot, model, mappings, demo reports, OpenAPI example, contribution guide and reproducible checks for early feedback. Deploy the static companion site and verify public access to the examples.
- **Open.** Publish a tagged 0.x specification draft with XML and JSON schemas for the ODAR contract, paired examples, semantic conformance checks and versioned mappings. Record known limits and get feedback from independent implementers.
- **Open.** Exercise at least two independent implementations that produce or consume ODAR, including output written directly by a validator. Use evidence from multiple document domains and frozen regression fixtures to define the 1.0 compatibility contract.
