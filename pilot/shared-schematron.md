# Shared Schematron check and native report projection

This pilot compares one failed XRechnung 3.0.2 UBL assertion, `BR-DE-15`, which requires a non-blank buyer reference (EN 16931 BT-10). Both validators ran on the same [synthetic invoice](fixtures/shared-schematron/odar-buyer-reference.xml). KoSIT compiled and executed the upstream Schematron rule. valitool ran its equivalent XRechnung profile check. The matching rule and scope are explicit in the adapter. The fixture demonstrates agreement for this tested assertion and input.

| Evidence | Result |
| --- | --- |
| [KoSIT CVR](fixtures/shared-schematron/kosit-cvr.xml) | KoSIT Validator `2.0.0-tp3-SNAPSHOT` at commit `a6c34994c2fdeff3f4ce5ac079375c94c35eaf7a`. The `apply-rules` stage reports one `BR-DE-15` error at the namespaced UBL invoice element. The CVR SHA-512 matches the invoice bytes. |
| [valitool report](fixtures/shared-schematron/valitool-native.xml) | The schema-aligned baseline fixture for the valitool 3.26.10 report and XRechnung 3.0.2 UBL profile records one `BR-DE-15` error at `/Invoice`. The report SHA-256 matches the same invoice bytes. Treat that lexical location as the namespaced document element for this mapped profile. |
| Independent control runs | Adding `<cbc:BuyerReference>ODAR-DEMO-BUYER</cbc:BuyerReference>` before `AccountingSupplierParty` removes `BR-DE-15` from both reports. Other findings can remain. |
| ODAR bindings | Importing each report produces the same technical check result with the same document, ruleset, rule, scope, outcome, severity and normalized location. Each origin, timestamp and message survives its respective XML/JSON roundtrip. |
| Target projection and reimport | Export without context returns 16 structured missing-field diagnostics. The [explicit context](fixtures/shared-schematron/target-context.json) enables an XSD-valid export. Reimport restores the scoped KoSIT result and message. Shared facts survive even if the projection provenance extension is stripped. |

## Target contract and discrepancies

The tested valitool report XSD has SHA-256 `b20c12bc1c73b1bd10a764907563f99d694a417665c82bf6ab7fd5aae2709a45`. It is the valitool 3.26.10 report contract used for both the schema-aligned baseline fixture and the scoped export. The following table lists required target values missing from the scoped ODAR import alone. Each generated diagnostic carries the `modelId` of the corresponding [semantic definition](../docs/model.md#semantic-property-catalogue). For example, a missing `exitCode` points to [BT-ODAR-43](../docs/model.md#bt-odar-43).

| Target section | Missing fields | Explicit source of export values |
| --- | --- | --- |
| Report header | `documentNumber`, `documentDateTime`, `documentSeller`, `documentSellerCountry` | Document metadata in the test context, tied to the input SHA-256. |
| Report header | `checkMode`, `languageCode`, `disclaimer`, `exitCode` | Target export policy for an XML-only projection with the German source message. |
| Embedding details | `guidelineFromXML`, `versionFromXML`, `versionCode`, `documentTypeFromXML`, `variantFromXML` | Input and explicit mapping to the XRechnung UBL profile. These fields are required for this target contract even for standalone XML. |
| XML finding | `errorCategory`, `errorNumber`, `errorProfile` | Versioned target mapping for `BR-DE-15`, checked against the independent valitool run. |

A second export uses the same run and supplies thirteen of the sixteen target values. The remaining diagnostics link the required `exitCode` to [BT-ODAR-43](../docs/model.md#bt-odar-43), `versionCode` to [BT-ODAR-159](../docs/model.md#bt-odar-159), and `errorNumber` to [BT-ODAR-213](../docs/model.md#bt-odar-213). Restoring the values one at a time removes each diagnostic and enables export after the final value is restored.

A mixed target context omits the document number and supplies invalid values for the same three coded fields. The exporter emits separate `missing-required-field` and `invalid-target-value` diagnostics with the corresponding model IDs. The pilot checks the enumerated code lists against the pinned valitool report XSD. It checks the range of the reported finding profile integer and requires supplied context strings to contain a value.

The XSD accepts `exitCode=0` and `checkMode=PDF_ONLY` on the same report as the failed XML assertion. The scoped export blocks both with `conflicting-target-value`. Its links identify the supplied [outcome code](../docs/model.md#bt-odar-43) or [mode](../docs/model.md#bt-odar-24) and the [failed check outcome](../docs/model.md#bt-odar-136), [rule identifier](../docs/model.md#bt-odar-185), or [check kind](../docs/model.md#bt-odar-133) that explains the conflict.

One combined export omits `documentNumber`, supplies invalid codes for `versionCode` and `errorNumber`, and supplies the schema-valid but conflicting `exitCode=0`. The exporter returns all four diagnostics in a single response. Correcting each field removes only its own diagnosis. The corrected export passes the target XSD and preserves the scoped result on reimport.

The export carries `exitCode=17` (XML with errors) under a policy for this single mapped rule. The actual valitool run returned `25` and reported additional diagnostics. The export identifies KoSIT as the origin and marks its scope as one rule. KoSIT's `BR-DE-TMP-32` finding and pipeline metadata, including its acceptance decision, remain available in the native CVR. They are outside the projected rule scope. The target XSD verifies the report syntax. It does not establish a full valitool assessment.

## Incomplete KoSIT run

The [second KoSIT capture](fixtures/shared-schematron/kosit-partial-cvr.xml) preserves the same completed `BR-DE-15` failure and adds two ordered rulesets. [The first](fixtures/shared-schematron/engine-error.xsl) deliberately raises an execution error. KoSIT then skips [the final ruleset](fixtures/shared-schematron/after-error.xsl). Running without the deliberate error emits the final ruleset's `ODAR-SKIP-CONTROL` finding. The stored CVR uses the input basename and omits the Java stack trace.

| Source evidence | ODAR | valitool report |
| --- | --- | --- |
| `BR-DE-15` error from a completed check | Failed rule outcome and finding | Native finding and `isValidBusinessRules=false` |
| `rule-engine-error` | Ruleset execution state `error`, with diagnostic | ODAR coverage extension |
| Explicit skip marker, despite a CVR step digest of `true` | Ruleset execution state `skipped`, with reason and no rule result | ODAR coverage extension |
| Cancelled run | Overall XVRL digest `partial` | ODAR coverage extension |

Export to base fields alone fails with `target-coverage-extension-required`, linked to [BG-ODAR-30, Execution coverage](../docs/model.md#bg-odar-30). With explicit extension support, the exported report passes the native XSD and reimports all three states. If a consumer drops the extension, the native finding survives and the engine error and skip become unavailable. The verifier tests both paths. The combined interrupted case reports the same four target value diagnoses and a separate coverage requirement. Enabling the extension clears the coverage requirement while the value diagnostics remain. Correcting the values leaves only the coverage requirement until the extension is enabled. The resulting export passes the XSD and reimports the failed finding, engine error and skipped ruleset.

To recapture this run, place both test stylesheets in the rules repository root. Append `-S /absolute/rules/root/engine-error.xsl -S /absolute/rules/root/after-error.xsl` after the first `-S` option of the KoSIT command below. Their order is part of the test.

## Reverse projection to KoSIT CVR

The reverse replay imports the full valitool report into ODAR, round-trips it through JSON, and projects the two findings whose rule and severity have independent KoSIT evidence on the same bytes. The CVR reimport retains both codes, severities and source messages, the verified SHA-256, valitool provenance and the mapped Schematron ruleset and phase. It preserves the normalized XPath and the reported line and column for BR-DE-15. BR-DE-TMP-32 remains without a location because the source supplied none.

The pilot requires explicit export policy for the scoped CVR verdict and recommendation. The example uses INCONCLUSIVE and EVALUATE_FURTHER. Three other diagnostics, the valitool exit code and flags, document and party metadata, and producer-specific finding evidence remain in the source ODAR report. The verifier lists them with model IDs in `kosit-projection-discrepancies.json`.

The verifier creates `projected-kosit-cvr.xml` and reimports it. To check the native profile, run the bundled harness with JDK 25, the pinned KoSIT standalone jar, and the XVRL XSD from the same checkout with its sibling `xml.xsd`.

```sh
java -classpath "/path/to/xvrl/src/main/resources:/path/to/validator-standalone.jar" pilot/capture/CheckCvr.java \
  /path/to/xvrl-1.0.xsd /path/to/projected-kosit-cvr.xml
```

On Windows use a semicolon to separate the classpath entries.

## Full round trip back to a valitool report

The final export uses the ODAR reimport of the projected CVR. It reads the verified input hash carried by the report. The context-free export returns 16 linked missing-value diagnoses in `full-roundtrip-discrepancies.json`. It leaves the target report absent.

A separate control supplies the explicit target context and writes `full-roundtrip-valitool-with-context.xml`. The target XSD accepts the control, and reimport preserves the SHA-256 and the scoped BR-DE-15 outcome, message and XPath. The second finding and optional line and column stay in the reimported ODAR. The target context supplies code 17 for the one-rule export. The original source code 25 remains in the source report.

## Carrying the return evidence inside CVR

The optional CVR extension carries all 16 original values in named ODAR terms under XVRL supplemental elements. After XML/JSON conversion, the final exporter reads only the reimported report. It does not load the target-context fixture. The generated valitool report passes its XSD and reimports all five source findings. The three outside the selected KoSIT rules travel in a separate source findings group. The round trip preserves all named finding evidence, including native classifications, ordinals, related business terms and the uncoded informational message. The CVR extension carries the three required source classification values for BR-DE-TMP-32 as well. BR-DE-15 retains its XPath, line 76 and column 1, and BR-DE-TMP-32 retains the absence of a source location. Fifteen values return in their original fields. The original outcome code 25 remains in source outcome evidence under its code scheme, while the scoped result uses 17 under the single-rule export policy. Removing a carried field yields a linked missing-value diagnosis.

The [source findings group](../docs/model.md#bg-odar-52) separates these findings from actual target rules. Source-only [party identifiers](../docs/model.md#bg-odar-12) and [check flags](../docs/model.md#bg-odar-33) remain in the initial ODAR report. The verifier writes `projected-kosit-cvr-with-evidence.xml` and `full-roundtrip-valitool-with-cvr-evidence.xml`. The KoSIT profile harness accepts the extended CVR.

## Reproduce

1. Build the pinned KoSIT CLI with JDK 25 using `mvn -pl cli -am -DskipTests package`. Extract the [XRechnung Schematron 2.6.0 package](https://github.com/itplr-kosit/xrechnung-schematron/releases/tag/v2.6.0) and keep its include tree. The package SHA-256 is `ca5e07afd04e72cd283d581590ffff3a15f4aac9d2f40c993345d78e67ea22b4`.
2. Run KoSIT with `java -jar validator-cli-standalone.jar -r /absolute/rules/root -S /absolute/rules/root/schematron/ubl/XRechnung-UBL-validation.sch -o /path/to/output odar-buyer-reference.xml`. The default phase in the actual CVR is `#ALL`. The stored CVR replaces the local input path with its basename.
3. Validate the identical document with XML.valitool 3.26.10. The stored baseline evidence originates from the validation API with an offline test harness. Its report namespace is aligned with the target XSD and its checker version is replaced by a baseline label. The findings are unchanged. No configuration or credential is needed for replay of the captured reports.
4. Re-run each validator with the buyer reference inserted in the same position. Check the absence of `BR-DE-15` separately from the validators' overall outcomes.
5. Use the pinned Jing and XVRL grammar from [the pilot instructions](README.md#run-the-verification). Supply the valitool 3.26.10 report XSD separately, and run the verifier below. The optional `--schematron` argument verifies the rule source hash.

```sh
python -m pip install lxml==6.0.2
python -B pilot/verify_shared_schematron.py --jing /path/to/jing.jar \
  --xvrl /path/to/xvrl.rnc --valitool-xsd /path/to/valitool-report.xsd \
  --output pilot/output/shared-schematron-verification
```

The output includes the ODAR reports and their rebuilt XML, the generated valitool reports, and the linked diagnostics in `missing-fields.json`, `incomplete-context-discrepancies.json`, `invalid-target-context-discrepancies.json`, `conflicting-target-context-discrepancies.json`, `combined-target-context-discrepancies.json`, `partial-combined-target-context-discrepancies.json` and `partial-base-discrepancies.json`.
