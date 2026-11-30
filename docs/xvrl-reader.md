# Independent XVRL reader

The XML Calabash 3.0.47 XVRL text formatter was run unmodified with Saxon-HE 12.10 against two ODAR profile 0.10.0 XML reports. The formatter is the one XML Calabash uses to present validation errors. [Upstream formatter](https://codeberg.org/xmlcalabash/xmlcalabash3/src/commit/aafb6123f6b11a52eaf1010216dd59c158bb12ec/xmlcalabash/src/main/resources/com/xmlcalabash/format-xvrl.xsl)

| Report | Execution evidence in ODAR | What XML Calabash displayed |
| --- | --- | --- |
| JSON Schema configuration | A completed failing check with two findings, followed by a skipped check with reason `previous-check-failed`. The aggregate XVRL digest is `partial`. | Both findings, including the JSON Pointer for the invalid value. The skipped report appears as an empty report heading. There is no skip label, reason or partial summary. |
| KoSIT validation | A completed failed rule `BR-DE-15`, an execution error, and a skipped ruleset with reason `previous-execution-failed`. The aggregate XVRL digest is `partial`. | The failed rule, XPath and native diagnostic. The output omits the execution error, skipped ruleset and partial digest. |

A reader can display the core XVRL findings from these ODAR reports. A receiving application needs the execution records or a coverage-aware presentation to distinguish a skipped check from a completed check without findings. Preserve the aggregate digest and the individual check states for automated decisions.

## Optional coverage display export

The presentation export adds a standard XVRL metadata summary for a partial report. With `--info-notice`, it also produces a separate informational detection named `ODAR-COVERAGE-INCOMPLETE`. XML Calabash renders this separate notice, including skipped checks and execution errors. Its formatter omits the metadata summary. Readers may filter informational detections.

The exported copy retains the original findings, structured execution states and partial digest. The optional notice adds one informational detection. Use the canonical report for exchange and automated assessment. A complete report is returned unchanged by the exporter.

```sh
python -B pilot/xvrl_coverage_display.py partial.xml coverage-summary.xml
python -B pilot/xvrl_coverage_display.py partial.xml coverage-formatter.xml --info-notice
```

## Suggested behavior for XVRL readers

Show `digest/@valid="partial"` as incomplete validation coverage and display `metadata/summary` alongside findings. Core readers can do both without understanding ODAR extensions. A visible coverage label helps readers distinguish an incomplete run from a completed run with the same findings.

## Captured output

### JSON Schema partial run

```text
XVRL Report:
Validated with config.schema.json
Validating config.json
XVRL Report:
XVRL Report:
Error required at config.json
at JSON pointer:
  'deploymentName' is a required property
Error enum at config.json
at JSON pointer: /listeners~1edge/0/tls~0mode
  'legacy' is not one of ['strict', 'off']
XVRL Report:
```

### KoSIT partial run

```text
XVRL Report on 28 Nov 2026 at 10:43:35Z from KoSIT Validator, version 2.0.0-tp3-SNAPSHOT:
Validated with https://github.com/itplr-kosit/xrechnung-schematron/releases/tag/v2.6.0
Validating odar-buyer-reference.xml
Error BR-DE-15 at at XPath: /Q{urn:oasis:names:specification:ubl:schema:xsd:Invoice-2}Invoice[1]
  [BR-DE-15] Das Element "Buyer reference" (BT-10) muss übermittelt werden.
```

## Reproduce the test

From the repository root, generate the two input reports with the existing pilot adapters. The fixtures are the same as those used by the pilot verification.

```sh
PYTHONPATH=pilot python -B - <<'PY'
from pathlib import Path
from json_schema_report import json_schema_report
from shared_schematron import encode_odar, kosit_report

fixtures = Path("pilot/fixtures")
shared = fixtures / "shared-schematron"
output = Path("pilot/output/xvrl-reader")
output.mkdir(parents=True, exist_ok=True)
config = fixtures / "json-schema/json-schema-partial.json"
(output / "json-schema-partial.xml").write_bytes(json_schema_report(config.read_bytes()))
cvr = (shared / "kosit-partial-cvr.xml").read_bytes()
document = (shared / "odar-buyer-reference.xml").read_bytes()
(output / "kosit-partial.xml").write_bytes(encode_odar(kosit_report(cvr, document)))
PY

cd pilot/output/xvrl-reader
curl -fL https://codeberg.org/xmlcalabash/xmlcalabash3/raw/commit/aafb6123f6b11a52eaf1010216dd59c158bb12ec/xmlcalabash/src/main/resources/com/xmlcalabash/format-xvrl.xsl -o format-xvrl.xsl
# Set SAXON_CP to Saxon-HE 12.10 and its XML Resolver 5.3.3 dependencies.
java -cp "$SAXON_CP" net.sf.saxon.Transform -s:json-schema-partial.xml -xsl:format-xvrl.xsl -o:json-schema-partial.txt
java -cp "$SAXON_CP" net.sf.saxon.Transform -s:kosit-partial.xml -xsl:format-xvrl.xsl -o:kosit-partial.txt
```

Formatter SHA-256 `47700450d811392e30fbab732e62e250d9a184236e997daa93e71c226b7aa205`.
