# ODAR XVRL pilot

This pilot tests a profile of upstream XVRL using its existing extension points. The XML binding uses XVRL report and finding elements with typed supplemental data. The provisional namespace is `urn:example:odar:xvrl-pilot:0.1`. The Python adapters are scoped to the documented source shapes and fixture versions.

## Run the verification

Use Python 3.10 or later, Java, and the two pinned files below. The runner verifies the SHA-256 of the dependencies and the checked-in CVR and phorm fixtures, writes twenty-nine XML/JSON pairs and twenty-nine reverse conversions, and fails if source assertions, binding semantics, or grammar validation regress. A separate check exercises 14 native re-exports and reimports across KoSIT CVR, phive, phorm, Mustang, veraPDF and the JSON Schema pilot, then compares their ODAR semantics. The dependencies are downloaded separately from the repository. [Upstream XVRL grammar](https://codeberg.org/XProc/xvrl/src/commit/019b7cd71d6f0b8a3aa1b3564247baad179b91ca/src/main/schema/xvrl.rnc) · [Jing 20241231](https://repo.maven.apache.org/maven2/org/relaxng/jing/20241231/)

```sh
curl -fL https://codeberg.org/XProc/xvrl/raw/commit/019b7cd71d6f0b8a3aa1b3564247baad179b91ca/src/main/schema/xvrl.rnc -o /path/to/xvrl.rnc
curl -fL https://repo.maven.apache.org/maven2/org/relaxng/jing/20241231/jing-20241231.jar -o /path/to/jing.jar
python -B pilot/verify.py --jing /path/to/jing.jar --xvrl /path/to/xvrl.rnc --output /path/to/pilot-output
```

On Windows, use `curl.exe`, `py -B`, and an output path such as `$env:TEMP/odar-pilot-output`. Run from the repository root. Keep downloaded tools and generated pairs in a scratch directory outside the working tree.

## Cross-validator Schematron pilot

The [KoSIT to valitool projection](shared-schematron.md) tests a shared XRechnung assertion, independently captured reports, both ODAR bindings and native export with structured missing-field diagnostics.

## JSON Schema configuration

The [configuration](fixtures/json-schema/config.json) and its [Draft 2020-12 schema](fixtures/json-schema/config.schema.json) are synthetic. The [capture script](capture/json_schema_config.py) executes each planned scope with python-jsonschema 4.26.0. It records the validator's real errors along with the harness's execution states. The full run compares its results with the validator's full-schema evaluation. The fail-fast run completes the first failing scope and explicitly skips the next scope.

| Capture | Completed checks | Findings | Final scope | ODAR digest |
| --- | ---: | ---: | --- | --- |
| [Full run](fixtures/json-schema/json-schema-completed.json) | 3 | 3 | Completed and failed | `false` |
| [Fail-fast run](fixtures/json-schema/json-schema-partial.json) | 2 | 2 | Skipped, reason `previous-check-failed`, outcome absent | `partial` |

The verifier checks the shared state and outcome fields, resolves the document and schema pointers against their respective inputs, and compares both ODAR bindings. The examples cover the empty root pointer and escaping of `/` and `~` in property names, as well as array indices. XVRL carries document locations in `location/@jsonpointer`. ODAR retains the separate rule location. [XVRL location](https://spec.xproc.org/xvrl/) · [RFC 6901](https://www.rfc-editor.org/rfc/rfc6901) · [python-jsonschema error API](https://python-jsonschema.readthedocs.io/en/stable/errors/)

```sh
python -m pip install jsonschema==4.26.0
python -B pilot/capture/json_schema_config.py --output pilot/output/json-schema-replay
```

The main verifier replays the checked-in captures without the validator dependency. The interactive comparisons currently cover the native XML examples.

## XML purchase order

The [synthetic XML order](fixtures/purchase-order.xml) uses a small demo vocabulary. The [executable check](purchase_order.py) evaluates whether each line amount equals quantity multiplied by unit price. The first line passes. The second reports EUR 12.00 where EUR 13.50 is expected.

The ODAR round trip preserves the document reference and SHA-256, the single-rule check scope and completed/failed state, the technical digest, rule code, severity, message and XPath. The verifier also checks that the finding clears when the line amount is corrected. Open **XML purchase order** from the Pages introduction to select the failing amount or XPath and highlight its counterpart. The page also shows the ODAR JSON.

## Shared report renderer

The Pages example uses evidence from two runs on the [same synthetic invoice](fixtures/shared-schematron/odar-buyer-reference.xml). The [valitool baseline fixture](fixtures/shared-schematron/valitool-native.xml) is aligned with the valitool 3.26.10 report XSD. The Mustang 2.26.0 CLI supplied the [Mustang report](fixtures/shared-schematron/mustang-native.xml). Both flag the missing buyer reference. For the tested XRechnung UBL profile, the adapters map `BR-DE-15` to a shared English rule label and document-element XPath. The Mustang mapping checks the message identifier, native finding type, profile and rule expression. Both original messages remain in XVRL. Unmapped findings keep their original wording and supplied locations.

The site build verifies byte-identical HTML for the shared finding and checks that the rendered report is identical from both ODAR bindings. The renderer omits absent optional values. It keeps technical status and supplementary evidence distinct from the finding list.

```sh
python -B pilot/render_report.py /path/to/report.xml --output /path/to/report.html
python -B pilot/render_report.py /path/to/report.json --output /path/to/report.html
```

The [cross-validator renderer test](../docs/renderer-coverage.md) checks two rules on the same XML invoice and one PDF/A rule on the same hybrid carrier. It verifies identical rule summary rows and preserves the original finding granularity.

## Interactive report comparisons

Generate an offline viewer containing all cases, plus a comparison page per validator and an overview:

```sh
python -B pilot/build_comparisons.py --output pilot/output/comparisons
```

Open `pilot/output/comparisons/odar-comparisons.html` for the standalone viewer or `pilot/output/comparisons/index.html` to browse by validator. Each comparison shows the original and ODAR XML with tags, attributes and namespace declarations. Selecting an element on either side highlights the mapped elements on the other. If the mapping reaches only an enclosing section, the comparison identifies it as a parent-scope match. Use the case selector to switch fixtures and **Save XML** to inspect the original serialization from either side. The pages work without network access and use the same importers as the pilot verifier.

The XML view highlights element names, namespace prefixes, attributes and values. Selecting an element also opens the matching notes from the binding table where available. When the notes describe an enclosing section, the viewer labels them accordingly. The [Pages build](../docs/pages.md) adds an introduction with direct links to each validator and uses the same relative URLs on both hosting platforms.

## valitool report in the pilot

The default suite includes three synthetic valitool reports covering [hybrid](fixtures/valitool-report.xml), [SBDH](fixtures/valitool-sbdh.xml) and [explicit profile override](fixtures/valitool-override.xml). For each input stem it writes `.xml`, `.json` and `.roundtrip.xml`. The checks compare source scopes, findings, identifiers, calculation data and producer decisions. They also verify envelope targets and keep the applied profile separate from the detected profile. [Coverage and limits](#valitool-report-coverage-and-limits) · [Bidirectional valitool report binding](../docs/mappings/valitool.md)

## Fixtures and observed results

| Source fixture | What the check established |
| --- | --- |
| [KoSIT completed CVR](fixtures/kosit-completed.xml) | The native report has two `validator` entries in one metadata block, which the pinned upstream grammar rejects. The adapter retains the first in core and moves the second to `odar:additionalValidator` at the same position inside a legal XVRL supplemental element. The normalized report passes unchanged upstream grammar, preserves the toolchain and target assertion, and carries a core digest of `true` and the original `ACCEPT` recommendation. Reversing the normalization after the JSON round trip restores the native report element tree. |
| [KoSIT cancelled CVR](fixtures/kosit-cancelled.xml) | The native report passes the pinned grammar. The pilot adds a root digest of `partial`. The original `CANCELLED` state, producer non-conformance assertion, `REJECT` recommendation and rationale survive. The report contains no ruleset execution evidence. Reversing the normalization restores the native report element tree. |
| [veraPDF archival PDF](fixtures/verapdf-archival.xml) | A completed veraPDF 1.30.2 run against PDF/A-1b reports four failed rule occurrences. Core XVRL carries the rule codes, messages and `false` digest. Typed extensions retain the PDF object context, profile outcome, rule definitions and counts, tool metadata and durations. Each detection references its rule and artifact. |
| [valitool report, synthetic hybrid](fixtures/valitool-report.xml) | Its three scopes, component references, producer states, finding fields, decimal values, identifiers and decision were checked against the input. The pilot uses an `undetermined` root digest because the input does not establish run coverage. |
| [valitool report, SBDH](fixtures/valitool-sbdh.xml) | Category `6000`, source codes, severity and source coordinates survive. The header XSD finding refers to the wrapped input and the document, process and endpoint consistency findings refer to both envelope and payload. |
| [valitool report, explicit profile override](fixtures/valitool-override.xml) | The applied XRechnung code `DE-X-3p0p0-C` and detected EN code `EN-2017-C` survive independently, along with the detected guideline. |
| phive 12.3.2, [XML](fixtures/phive-xsd.xml) and [JSON](fixtures/phive-xsd.json) from one XSD run | Both native bindings yielded the same ODAR report and preserved the XSD artifact, failed layer, timing, a structured finding location and its diagnostics. The digest is `false`. |
| [phorm SBDH detection and validation](fixtures/phorm-envelope.xml) | The envelope check records two sender/receiver mismatches while all three payload checks pass. The requested `latest-active` selector and resolved `2025.11` ruleset remain distinct. The digest is `false`. |
| [phorm interrupted validation](fixtures/phorm-interrupted.xml) | The XSD check is invalid and Schematron was skipped. The root digest is `partial`. The reported failure, absence of a Schematron outcome, exception and stack text survive the round trip. |
| [Mustang hybrid](fixtures/mustang-hybrid.xml) | The PDF section is `invalid`, the XML section is `valid`, and the producer's root summary is `valid`. All three assertions survive. The ODAR digest for the reported components is `false`. The CLI exited with status 0. |
| [Mustang embedded veraPDF MRR](fixtures/mustang-hybrid-embedded-mrr.xml) | Captured with Mustang 2.26.1-SNAPSHOT build 2.26.1-20261124.135043-1 using the same invalidPDF.pdf as the 2.26.0 hybrid fixture. The import preserves separate PDF and XML outcomes, the producer root status, and the five veraPDF object paths. The shared PDF/A rule and all five locations are cross-checked against the Phorm 2.2.17 capture in the renderer matrix. Native Mustang XML export and reimport preserve the embedded report. |
| [Mustang standalone XML](fixtures/mustang-xml.xml) | The XML section and producer summary are `valid`. The digest is `true` for the reported XML scope. No PDF scope is emitted. |
| [Mustang PDF with no extractable XML](fixtures/mustang-unavailable-payload.xml) | The extraction exception and PDF outcome are retained. The report supplies no XML rule outcome. The ODAR digest is `partial`. |

Both KoSIT CVRs are unmodified upstream test fixtures at commit `a6c34994c2fdeff3f4ce5ac079375c94c35eaf7a`. These fixtures exercise the CVR contract. The pilot does not rerun the KoSIT validator. [Upstream KoSIT CVR fixtures](https://github.com/itplr-kosit/validator/tree/a6c34994c2fdeff3f4ce5ac079375c94c35eaf7a/cvr/src/test/resources/cvr) · [KoSIT attribution](../NOTICE)

The veraPDF input is an original, synthetic one-page archive candidate with the text “ODAR archival sample.” Generate it with `python pilot/make_archival_input.py archival-sample.pdf` and run `verapdf --format xml -f 1b archival-sample.pdf`. Its SHA-256 is `0a6a3b93b7b4030b6bd6ed83120716e9c095411d0935a14b49967791db90bf1d`. The stored native output retains the actual run timings and rule messages. The fixture records only the basename for the input path. A rerun produces fresh timing values and may order the rules differently. [veraPDF CLI report formats](https://docs.verapdf.org/cli/validation/)

All twenty-nine generated reports and all twenty-nine XML reconstructions pass the unmodified pinned XVRL grammar under Jing. The runner checks a core-only reader's view of the findings and applies executable checks for the profile references and source assertions. Validation also records the expected failure of the raw completed CVR so it cannot be mistaken for a native XVRL instance conforming to the pinned grammar.

## phive, phorm and Mustang

| Producer | XVRL core in the pilot | Information retained in ODAR extensions |
| --- | --- | --- |
| phive | Run timestamp, document locator, report per ordered layer, XSD or Schematron schema metadata where available, severity, finding ID when supplied, message and structured resource/line/column. | Exact result-layer validity and legacy success, skipped or unclear coverage, artifact path type, times, resolved VESID and validity window, source data, producer severity bucket, field name, test and diagnostic exception. A source success flag with an unclear layer is also covered by a targeted policy check. |
| phorm | The same report-layer and finding model as phive. Failed and skipped checks remain distinguishable in core digests and extensions. | Service invocation time, detected document/party/Peppol metadata, wrapper, requested selector versus resolved ruleset, and links from the SBDH check to both envelope and payload. The XML fixtures contain no HTTP response status, so the mapping leaves it absent. |
| Mustang | Independent report scopes for carrier, embedded or standalone XML, and producer diagnostics. Severity, messages and occurrence IDs are exposed in core. | Native scope and root statuses, document timestamp as written, carrier/payload relationships, profile and rules-count data, time units, raw location and criterion, source severity and numeric finding type. The release emits supplemental veraPDF output as text. The pilot preserves that text without treating it as structured veraPDF rule data. |

The phive pair was generated with phive 12.3.2 from the same local XSD validation using [the capture program](capture/PhiveReport.java), the Maven artifacts `com.helger.phive:phive-result:12.3.2` and `com.helger.phive:phive-xml:12.3.2`, and both files from the upstream `test` classpath directory. The capture replaces the machine-specific source URI with `test/schema1.xml` in both bindings. The payload is the public synthetic phive test input. The verifier compares native XML with native JSON before comparing their ODAR projections. [Pinned phive inputs](https://github.com/phax/phive/tree/fe04dc2a626b912ad69ba2af45aad3ba9fb53b10/phive-result/src/test/resources/test)

The phorm inputs are based on the `dd_and_validate1.xml` and `validate2.xml` responses in the phorm 2.2.17 source tree. In the SBDH fixture, party and document identifiers and party names use explicit demo values. The same substitutions appear in the mismatch diagnostics. The response structure, ruleset references and check outcomes are preserved. The interrupted response is unmodified. These tests exercise the source XML report and ODAR's XML and JSON outputs. They leave native phorm JSON, the hybrid PDF endpoint, and HTTP response handling for separate fixtures. [Pinned phorm responses](https://github.com/phax/phorm/tree/e1d5e730b4f489e57c8b386d43780e35e9e86223/src/test/resources/example-responses)

The three Mustang reports were captured locally using `java -jar Mustang-CLI-2.26.0.jar --action validate --source FILE`. The hybrid and standalone XML inputs are `invalidPDF.pdf` and `validXRV23.xml` from the release source commit. The missing-payload input is the synthetic archival PDF above. The captures retain the original diagnostics, elapsed times and timestamps. Only trailing formatting whitespace was removed. The pilot preserves Mustang's reported source location as a lexical XPath when present. Because the report does not supply prefix bindings or a structured rule ID, the adapter leaves those unavailable and retains any identifier text inside the original message. [Mustang 2.26.0 CLI release](https://github.com/ZUGFeRD/mustangproject/releases/tag/core-2.26.0) · [Pinned Mustang inputs](https://github.com/ZUGFeRD/mustangproject/tree/6bf5ab9551e2bf5510c012b8b48708e32a8bded1/validator/src/test/resources)

## What XML and JSON preserve

The JSON binding is a directly navigable tree of objects and ordered arrays. Each XML element has a namespace URI, qualified name, attribute tuples and ordered content. Content can hold child elements, text, comments or processing instructions. Namespace declarations and prefixes retain their scope, including for prefixed values that depend on that scope. Decimal strings, values such as `undefined`, and repeated fields retain their original representation.

The test compares these element trees after XML → JSON → XML and compares canonical JSON after JSON → XML → JSON. Attribute order, XML declaration and prolog outside the root, entity spelling and CDATA boundaries are outside the comparison. Text inside the root is included. The tree binding proves structural parity for the pilot, including typed extensions. An independently implemented, domain-oriented JSON binding and a formal profile schema remain work for the next iteration.

## Incomplete PDF object locations

The synthetic 120-page input is reproducible with `python -B pilot/make_location_input.py odar-location-limit.pdf`. The valitool 3.26.10 detailed run used PDF-only validation and emitted native XML and JSON. For PDF/A rule `ISO_19005_1#6.3.4#1`, both native bindings report 120 failed evaluations, 100 distinct object paths and incomplete coverage. The checked-in XML is a one-rule excerpt of the real report and still validates against the native XSD. The ODAR verification compares all 100 paths against that excerpt and checks the count and coverage again after reconstructing ODAR XML from JSON.

The three-column Pages view uses two shared inputs. The XRechnung case shows five native formats, and the hybrid PDF case offers both valitool modes, Mustang, phorm and veraPDF. The comparisons use native technical excerpts and explicit associations for shared rules, artifact hashes and individually identified PDF paths. The XRechnung case distinguishes the phive serializer's reported XML representation from the exact valitool input bytes. Mustang PDF evidence remains grouped in its original text field.

## Batch intake decisions

The [intake policy](../docs/model.md#intake-decision-policy) routes a document after the caller confirms the required validation scope. The pilot builds an XVRL report group with one document reference, evidence report reference, technical result and receiving decision per item. The same scope and policy information is present in the existing JSON tree binding.

Run the normal verifier to generate `batch-intake.xml`, `batch-intake.json` and a reconstructed XML report. The batch uses a completed KoSIT run, a non-compliant archival PDF checked by veraPDF and a partial JSON Schema run. Independent XML and JSON readers compare the decisions, reason codes, document references and policy. The Pages introduction links to both representations.

### Batch API prototype

Start `python -B pilot/batch_api.py --port 8080 --demo` from the repository root. Open [Swagger UI](http://127.0.0.1:8080/docs) for the contract and example responses. Execute the requests with an HTTP client. Swagger UI is read-only. The `--demo` flag preloads the batch used by both GET operations. In a second UTF-8 terminal, save the demo request with `python -B pilot/batch_api.py --demo-request > batch-request.json`. The request supplies a list of existing ODAR evidence reports in the JSON tree binding, one service-assigned document ID and required scope reference per item, and the receiving integration’s trusted `scopeConfirmed` assertion. A scope that has not been confirmed routes to manual review.

| Request | Successful response |
| --- | --- |
| `POST /batches` with `Content-Type: application/json` | `201 Created` with the completed batch and a `Location` header. |
| `GET /batches/{id}` | `200 OK` with the same batch decisions. |
| `GET /batches/{id}/items/{documentId}/report` | `200 OK` with the original ODAR evidence report in the selected binding. Follow each decision’s `reportRef`. |

Use `Accept: application/xml` for XVRL with ODAR extensions or `Accept: application/json` for the lossless ODAR JSON tree. JSON is the default. Unsupported response types produce `406`. Request errors use a JSON error object. Document rejection and manual review remain per-item dispositions in a successful batch response.

The prototype evaluates pre-existing validation evidence synchronously, listens on loopback and keeps results in memory until restart. Run `python -B pilot/verify_batch_api.py` to check both response bindings and the evidence links over HTTP.

The OpenAPI 3.1 contract in [JSON](batch-openapi.json) and [YAML](batch-openapi.yaml) declares the three endpoints, request and response types, response headers, error responses and examples. The contract checks the JSON tree structure. The XML tests use the pinned XVRL grammar and assess the ODAR-specific content in the returned batch.

```sh
python -m pip install openapi-spec-validator==0.8.5 jsonschema==4.26.0 PyYAML==6.0.4
python -B pilot/verify_batch_openapi.py --jing /path/to/jing.jar --xvrl /path/to/xvrl.rnc
```

The contract test starts the prototype on loopback, compares JSON and YAML, executes the documented defaults and the three-document demo, and checks the declared headers, status codes and response schema against each HTTP response.

## Independent XVRL reader

The [reader test](../docs/xvrl-reader.md) records how XML Calabash renders the JSON Schema and KoSIT partial-run reports.

## Report profile version

Every generated ODAR root `xvrl:report` or `xvrl:reports` carries `odar:profileVersion="0.10.0"` in the pilot namespace `urn:example:odar:xvrl-pilot:0.1`. The same qualified attribute appears in the JSON root's attribute list. The top-level JSON binding identifier describes the tree encoding. The profile version describes report semantics. Revision 0.2.0 introduces partial execution evidence and replaces the producer-specific names formerly used in three comparison fixtures. Revision 0.3.0 adds a common artifact hash and normalizes report evidence element names. Revision 0.4.0 consolidates identical hashes for the same artifact in the shared field and gives hashes of serialized source representations their own artifact reference. Revision 0.5.0 moves the primary validation outcome code into a named semantic field with an explicit code list. Revision 0.6.0 replaces generic evidence elements with the named properties in the [semantic catalogue](../docs/model.md#semantic-property-catalogue). Revision 0.7.0 stores equivalent source messages and rule IDs once, with explicit source-field positions for native restoration. Revision 0.8.0 uses a common elapsed measurement for validation timings with explicit scope, unit and source evidence. Revision 0.9.0 shares the typed PDF object path between individual occurrences and rule-level location groups, retaining origin, scope, failed evaluations and coverage. Revision 0.10.0 adds the versioned receiving-side batch decision. The reader still accepts the nine earlier profiles.

The pilot reader checks this marker before interpreting the report. Missing or unsupported profile versions and unsupported identifiers in the optional `odar:requiredFeatures` list stop interpretation. The structural binding can still carry the data. The verifier tests version preservation in both directions and rejection of these cases. The XML root marker uses a foreign attribute permitted by the pinned XVRL grammar. [Versioning policy](../docs/model.md#versioning-and-compatibility)

## Fixture data review

The pilot stores synthetic valitool reports, public upstream test reports or adaptations, and reports generated from synthetic or upstream test inputs. The checked-in fixtures were reviewed for parties, contact and document identifiers, diagnostic text and machine-local paths. The embedded KoSIT document is an empty example element. The decoded phive payloads use the upstream synthetic test element and the synthetic XRechnung invoice, respectively. The Mustang invoice and PDF inputs are referenced upstream. The repository stores only the resulting reports, whose checked diagnostics concern rules, paths and technical results.

## valitool report coverage and limits

| Report capability | Representation in the pilot |
| --- | --- |
| Input identity, document number, date, hash and issuer context | XVRL document and timestamp plus versioned source header fields. The document date and run timestamp remain distinct. |
| Parties and identifiers | Typed identifier group retains repeating seller VAT and tax IDs and source scheme attributes. The synthetic fixture deliberately exercises a repeated VAT ID admitted by the report contract. |
| PDF, embedding and XML status | Three linked XVRL reports and named scope fields. The PDF carrier and XML payload have different IDs. The embedding scope refers to both. Tri-state values such as `undefined` remain distinct from absent fields. |
| Transport envelope and SBDH | Category `6000` survives as the native finding category. Known SBDH rule codes identify relationships and the scope of each finding. The category alone does not identify a specific wrapper. The native XML scope stays intact. |
| Explicit profile selection | The optional root `profileOverride` maps to a dedicated ODAR field. Detected profile fields remain in the embedding scope. The override carries the successfully applied format version code. The caller's original configuration name requires separate invocation provenance. |
| Finding IDs, severity, context and related business terms | The XVRL core carries occurrence, mapped severity, code, message, and reported positive line and column positions. Supplemental finding fields retain the valitool codes, raw XPath, reported value and qualified related terms. A lexical XPath with unknown prefix bindings is kept as reported. |
| Calculation facts | A typed structure preserves version, method, origin, decimal values, tolerance, facts and operands. The importer does not recalculate or reinterpret amounts. |
| Overall and per-finding assessment | The producer's validity, exit code and assessment code are distinct from XVRL validity. VAT classification and acceptance impact remain attached to the finding and are independent of severity. The synthetic warning retains a `REJECT` impact and the report retains its `REJECT` recommendation. |

All three synthetic valitool inputs validate against the valitool 3.26.10 report XSD used for this analysis. Its SHA-256 is `b20c12bc1c73b1bd10a764907563f99d694a417665c82bf6ab7fd5aae2709a45`. The product JSON schema independently declares category `6000` and the same optional override enum. Its SHA-256 is `2379ad60985e580cd6e41270adef88247b2e27b721baefb2a7443f47b0539810`. These are source-contract checks and synthetic import tests.

The valitool report alone does not establish which physical checks ran, why an undefined field is undefined, or the resolved version, effective date and rationale for every rule or assessment policy. A producer adapter should export that provenance explicitly when available. Capturing it requires the producing version's ruleset and assessment context in addition to the serialized report. Full contract coverage needs more fixtures, a policy provenance contract and explicit mappings for non-empty legacy extensions. The pilot fails on unmapped source elements in the supported shapes.
