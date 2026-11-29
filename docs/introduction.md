# What is ODAR?

**ODAR is a common format for sharing the results of document checks.** When two tools check the same document, their reports often use different field names and group results differently. ODAR gives people and software a shared way to read those results while keeping the information each tool supplied. The goal is for validators to produce ODAR natively. Adapters let existing report formats participate as tools adopt the shared format.

## A simple example

Suppose a PDF contains an invoice as an XML attachment. One check finds that a font is missing from the PDF. A second check finds that the attached invoice data is valid. An intake policy might still allow the submission so that someone can fix the PDF later.

ODAR can carry all three facts side by side:

| Question | What the report can say |
| --- | --- |
| What did each check find? | The PDF check reported a missing font. |
| What passed or failed? | The PDF failed its check. The embedded invoice passed its own check. |
| What should happen next? | The intake policy recommends accepting the submission for repair. |

The report can also explain that a check was skipped or that a component could not be read. This helps a reader distinguish a completed check with no findings from incomplete coverage.

## What can I use it for?

- **Read reports from different validators.** A viewer can show where a finding came from and which part of the document it affects.
- **Pass results to another system.** A workflow can consume XML or JSON and use reported identifiers, scope and severity without parsing human-readable messages.
- **Keep evidence for later.** An archived report can retain the producer's assertions and identify the ruleset or policy when available.

The same approach applies to invoices, orders, archival PDFs, JSON documents and other file types. ODAR carries the results. The validators still perform the checks, and the applicable policy determines what action to take.

## Where is the project now?

ODAR is at the pilot stage. The pilot converts thirteen example reports from six sources and compares the XML and JSON representations. Two additional JSON Schema runs on a configuration document test the same execution states and check that JSON Pointer locations survive both ODAR bindings. The report carries its own profile version so that a reader can decide whether it supports the format before interpreting the result.

In the KoSIT comparison, one XRechnung rule fails, a later ruleset stops with an execution error, and the final ruleset is skipped. A conversion to the valitool report keeps the rule finding in its standard fields and carries the two execution states in an ODAR extension.

A shared report view compares two XRechnung findings across five validators and one PDF/A rule across four validators. It also shows an incomplete location list from valitool 3.26.10 with 120 failed checks and 100 supplied paths. The three-column viewer lets you choose two original validator formats and follow their mappings through ODAR.

<!-- pages-intro-end -->

[Explore the ODAR pilot](https://valitoolorg.github.io/ODAR/) · [Compare supported features](mappings/features.md) · [Read the logical model](model.md) · [Build the Pages site](pages.md)
