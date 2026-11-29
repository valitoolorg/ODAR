# Feature matrix

Rows describe the pinned report contracts and pilot evidence. Support refers to what the report can convey, independently of what the executable can validate. [Source versions and mapping conventions](README.md)

## Identity and provenance

[Status legend](README.md#status-legend "Open the centrally maintained status legend")

| Feature (ID) | valitool report | KoSIT CVR | phive | phorm | Mustang | veraPDF MRR | ODAR pilot |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Report identity and producer (`RUN-01`) | T · checker versions | T · validator metadata | T · phive contract | T · service contract | T · XML validator version | T · component builds | T · XVRL validator plus source provenance |
| Validation run timestamp and optional duration (`RUN-02`) | T · check timestamp, duration absent | P · step timestamps | T · timestamp and durations | T · validation timestamp and duration | T · lexical timestamp and scoped duration | T · job and batch timing | T · XVRL timestamp and optional [elapsed validation duration](../model.md#bt-odar-115), with [scope](../model.md#bt-odar-260), unit and origin |
| Producer aggregate outcome (`RUN-03`) | T · isValid and exitCode | T · conformant flag | T · success | T · success | T · root status | T · profile compliance and batch counts | T · native assertion independent of digest |
| Interrupted, skipped or unclear execution (`RUN-04`) | P · undefined, reason often absent | T · cancelled run, engine error and skipped ruleset | S · skipped/unclear | T · skipped and interrupted | P · missing XML section and extraction exception | S · parse failures and job end states | T · shared KoSIT and JSON Schema states distinguish technical failure, skip and execution error |
| Service invocation metadata (`RUN-05`) | — in report | — in CVR | — in result contract | T · native invocation timestamp and elapsed time in response body | — in report | — in MRR | T · preserve native invocation metadata with its source scope |
| HTTP response metadata (`RUN-06`) | S · HTTP status outside report | — in CVR | — in result contract | S · HTTP status outside report | — in report | — in MRR | D · API timing, when exposed, goes in the HTTP response header `Server-Timing` |
| Document and source identifier (`DOC-01`) | T · filename and number | T · document URI | T · system ID | P · type and partial source, ID optional | T · filename | T · item name and size | T · XVRL document plus typed identifiers |
| Document date and parties (`DOC-02`) | T · date, roles and IDs | P · if embedded in payload | — | T · detected parties; date unproven | — | — | T · separate document date, identities and role-specific facts |
| Payload or source hash (`DOC-03`) | T · original/XML hash | T · hash and parsed DOM | T · SHA-256 of the reported source representation | S · optional inherited payload | — in captured report | — in selected MRR format | T · shared artifact hash with algorithm, subject and evidence origin. Equal digests for the same artifact share one record. |
| Components and relationships (`DOC-04`) | T · PDF/XML and SBD envelope/payload from rule evidence | P · source and related evidence | — as a component graph | T · SBDH; S · hybrid PDF | T · PDF and XML sections | P · PDF object contexts | T · artifact IDs and parent or subject references |

## Checks, rules and conformance

[Status legend](README.md#status-legend "Open the centrally maintained status legend")

| Feature (ID) | valitool report | KoSIT CVR | phive | phorm | Mustang | veraPDF MRR | ODAR pilot |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Ordered steps or grouped scopes (`CHK-01`) | T · PDF/embedding/XML scopes | T · pipeline steps | T · layer results | T · layers and envelope | T · carrier/XML scopes | T · job/rules/checks | T · XVRL reports plus explicit check order and kind |
| Ruleset identity and version (`CHK-02`) | P · detected guideline and reported version | T · rule artifact; S · explicit version provenance | T · VESID | T · resolved VESID | P · profile and rule paths in text | T · PDF/A profile and ISO rule identity | T · separate ruleset, artifact and target identity |
| Profile or ruleset selection provenance (`CHK-03`) | T · detected profile and applied `profileOverride`; raw request name outside report | P · scenario/target metadata | — in selected result | T · latest-active versus concrete VESID | — | — | T · detected metadata, requested selector where supplied, and applied profile or resolved ruleset remain distinct |
| Applicability dates or policy provenance (`CHK-04`) | P · document date; full policy provenance absent | ? · no fixed applicability window in fixtures | S · VES validity window | T · VES validFrom | — | — | T · ruleset applicability where known; D · common policy provenance |
| Scoped conformity (`CHK-05`) | T · multiple source flags | T · target conformance | T · layer validity | T · layer validity | T · independent PDF and XML status | T · profile compliance | T · XVRL digest plus native assertion and scope |
| Counts and timing per check/rule (`CHK-06`) | T · finding counter and failed PDF evaluations; location coverage can be incomplete | T · digest counts and timestamps | T · layer timings; aggregate severity | T · layer timings | T · rule counts and durations | T · rule/check totals and timing | T · core digest counts, typed counters, scoped duration and location completeness; path count derives from the location list |
| Cross-component validation (`CHK-07`) | T · PDF embedding and SBDH document/process/endpoint findings | — in selected CVR | — in selected API | T · envelope/payload checks | P · embedding diagnostics; separate relationship result unproven | — in selected MRR | T · check scope references to both artifacts |
| PDF, object and profile checks (`CHK-08`) | T · PDF rule and flavour; T · individual object locations in detailed mode | — in selected CVR | — in selected API | S · hybrid PDF carrier | T · carrier plus veraPDF text | T · structured PDF context and profile | T · separate artifact scope and typed PDF context |

## Findings, evidence and assessment

[Status legend](README.md#status-legend "Open the centrally maintained status legend")

| Feature (ID) | valitool report | KoSIT CVR | phive | phorm | Mustang | veraPDF MRR | ODAR pilot |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Finding occurrence and rule/test ID (`FND-01`) | T · separate source codes, occurrence synthesized | P · detection code, optional xml:id | S · optional errorID; test fixture lacks it | S · optional errorID; examples lack it | P · IDs in some messages; no dedicated field | T · rule triple, separate occurrences | T · separate occurrence ID and optional source identifiers |
| Severity and original severity (`FND-02`) | T · source enum | S · original/effective levels | P · serializer buckets | P · serializer buckets | P · native channel loses finer severity | T · failed check status; severity mapped | T · normalized level and source value when supplied |
| Message and language (`FND-03`) | T · report language and text | T · messages; S · xml:lang | T · localized output text, no language tag in pair | T · text, no explicit language in examples | T · text without language tag | T · check text and rule description | T · XVRL message and optional xml:lang |
| Location and locator kind (`FND-04`) | T · XML line/column and lexical XPath; T · PDF object locations in detailed mode | T · XPath or resource | T · resource, line and column | T · PDF occurrence path; P · field name or optional structured location | P · lexical XPath and embedded PDF context text | T · PDF object context | T · core XPath and JSON Pointer, plus [a shared PDF path](../model.md#bt-odar-204) for occurrences and grouped locations with [source scope](../model.md#bt-odar-264) and [origin](../model.md#bt-odar-265) |
| Diagnostics and test evidence (`FND-05`) | T · original messages and test ID | T · context and source evidence | T · exception; S · test expression | T · exception and stack trace | T · criterion, original text and veraPDF text | T · object, description and executable test text | T · typed diagnostics and rule evidence |
| Related business terms and compared values (`FND-06`) | T · related BT ID and found value | P · extensible context | P · field/text, no demonstrated BT structure | P · field/text, no demonstrated BT structure | P · criterion/text | P · rule/object context | T · source term identifiers and scoped observed values |
| Structured calculation facts (`FND-07`) | T · versioned facts and operands | — in selected CVR | — | — | — in native report | — for document arithmetic | T · lossless decimal lexical values, method and operands |
| Transport envelope category and header rules (`FND-08`) | T · category `6000`, header XSD and Billing findings; S · Self-Billing codes | — in selected CVR | — in selected API | T · envelope layer, separate code system | P · carrier and extraction diagnostics | — in selected MRR | T · source category and code plus a typed envelope finding. Specific rule evidence determines SBDH scope |
| Acceptance recommendation and rationale (`DEC-01`) | T · recommendation code; P · policy rationale | T · decision plus rationale | — | — | — | — | T · producer decision distinct from technical conformance |
| Receiving service intake disposition (`DEC-03`) | — | — | — | — | — | — | D · [versioned batch policy](../model.md#bg-odar-53) applies accept, reject or manual review to scoped technical evidence |
| Per-finding acceptance or VAT effect (`DEC-02`) | T · acceptanceImpact and VAT classification | P · target conformance and final decision | — | — | — | — | T · finding assessment and impact independent of severity |
| Native XML and JSON evidence (`BND-01`) | P · source XML in pilot | T · XML | T · both from one run | T · XML; S · native JSON | T · XML | T · MRR XML; other modes outside scope | T · equivalent pilot XML and JSON tree reports |
