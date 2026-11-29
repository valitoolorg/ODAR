# Shared renderer coverage

The pilot reran the applicable validators on two identical inputs. The test compares the selected rules at the same presentation granularity, while preserving source messages and available instance locations in the [technical capture](../pilot/fixtures/shared-schematron/renderer-matrix.json).

| Input and scope | Baseline evidence | Result |
| --- | --- | --- |
| Synthetic XRechnung UBL invoice | valitool, Mustang 2.26.0, KoSIT 2.x, phive 12.3.2, phorm 2.2.17 | All five report a missing buyer reference (`BR-DE-15`, error) and missing delivery or invoicing-period information (`BR-DE-TMP-32`, information). Both normalized finding rows are identical across the five runs. |
| PDF/A check on the carrier of a public hybrid invoice | valitool, Mustang 2.26.0, phorm 2.2.17, veraPDF 1.30.2 | All four report ISO 19005-3:2012 clause 6.2.4.3, test 2. The rule summary is identical. Mustang, phorm and veraPDF report the same five object locations. valitool 3.26.10 carries one grouped finding in both modes. The detailed report supplies the same five object locations. |

KoSIT and the phive XML pipeline do not evaluate the PDF/A carrier in this pilot. veraPDF checks PDF conformance and does not evaluate XRechnung UBL business rules. The Draft 2020-12 JSON Schema validator operates on JSON. The hybrid comparison covers the PDF/A rule on the carrier. The same file contains attached XML, which the PDF/A finding does not describe.

The PDF/A summary keeps the same rule label and severity even when producers use different lexical rule IDs. Source records remain available in the ODAR evidence fields. The view labels the reported finding count and exposes object locations where supplied. The Mustang capture extracts the specific rule from its pinned veraPDF text format. The adapter makes no general claim that arbitrary text can be losslessly parsed.

## valitool 3.26.10 PDF/A report modes

| Mode | PDF/A output | ODAR rendering |
| --- | --- | --- |
| Compact XML report enabled | One grouped finding per rule and validation result | One rule row. Object locations and the occurrence count remain unknown where the source omits them. |
| Compact XML report disabled | The same grouped finding includes five object paths on this input | The same rule row with expandable object locations. Keep the reported occurrences, including multiple occurrences on the same page. |

The [compact capture](../pilot/fixtures/shared-schematron/valitool-pdf-compact.xml) omits `errorLocations`. The [detailed capture](../pilot/fixtures/shared-schematron/valitool-pdf-detailed.xml) has one `errorLocations` block with `pathFormat="VERAPDF_CONTEXT"`, `failedChecks="5"` and `complete="true"`. The five `errorLocation/path` values match Mustang, phorm and veraPDF. Both runs used the same PDF bytes and valitool 3.26.10 source commit `c08ad4c9f42b08a02246f505d9c2d1587354c368`. The checked-in extracts retain the original PDF finding and artifact hashes. Invoice identity fields and unrelated XML diagnostics were omitted. The complete native XML and JSON outputs validated against the matching Master schemas. Their location blocks matched field for field.

ODAR maps the block to `locationSet` with optional check count and completeness. Each `objectLocation` retains the native path as an opaque value. The set records the path format, reported origin and scope. A veraPDF failed occurrence uses the same representation with one path. The optional additional context and location-specific message remain separate. The native count describes failed evaluations before location deduplication and may differ from the number of listed paths.

## Reproduce

- For XML, use [odar-buyer-reference.xml](../pilot/fixtures/shared-schematron/odar-buyer-reference.xml). KoSIT uses the [pinned build and Schematron](../pilot/shared-schematron.md#reproduce). phive executes the XRechnung 3.0.2 Schematron release 2.6.0 compiled UBL stylesheet. [PhiveReport.java](../pilot/capture/PhiveReport.java) takes the XML and JSON report output paths, the compiled stylesheet, and the input XML as four arguments. Include a JAXB runtime on the phive classpath.
- For PDF, use [the public Mustang fixture](https://github.com/ZUGFeRD/mustangproject/blob/6bf5ab9551e2bf5510c012b8b48708e32a8bded1/validator/src/test/resources/invalidPDF.pdf). Its SHA-256 is `30b44b5ba1a0b38b8871c9bde2154bb3bdebc7b4a6f43d4579a5d46bf5634957`. Run `verapdf --format xml -f 3u invalidPDF.pdf`.
- Run both documents with the Mustang CLI `--action validate --source FILE` and the valitool 3.26.10 validation API. Use XML.valitool for the standalone XML and the HybridDocsValidator API for the PDF, with the local test harness. Capture the PDF once with compact output and once with detailed output. Use `HybridDocsValidator.SetOptions("compactReport", true)` for compact mode and `false` for detailed mode. The fixture verifier replays both modes and checks the detailed paths against the three reference reports.
- Run phorm `2.2.17` with image digest `sha256:3752a4381145efff3dadd1057c0f7b4456db309a1d92e6dbd767af204d7abc8f`. Request XML from `/api/dd_and_validate` for the XML and from `/api/hybrid_validate?country=OTHER` for the PDF. The resolved XML VESID is `de.xrechnung:ubl-invoice:3.0.2`. Both calls returned HTTP 400 with a validation report. [phorm API](https://github.com/phax/phorm#rest-api)
- Pass the native output directory and both test inputs to [renderer_matrix.py](../pilot/capture/renderer_matrix.py). It extracts the reviewed rule evidence and records the input hashes. See the script for native filenames. The hybrid PDF and invoice payload are excluded from the fixture. Run the [pilot verifier](../pilot/README.md#run-the-verification) to replay the captures, check HTML equality and validate the resulting ODAR XML/JSON pairs.
