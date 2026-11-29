"""Show the scoped valitool export diagnostics on the ODAR Pages."""

from html import escape
import json

from binding import from_xml, to_json, to_xml
from build_comparisons import PILOT, page
from model_catalog import read_catalog
from projection_examples import (
    combined_target_context, conflicting_target_context, incomplete_target_context, invalid_target_context,
)
from shared_schematron import decode_odar, encode_odar, kosit_report, project_valitool


ISSUE_LABELS = {
    "missing-required-field": "Missing required value",
    "invalid-target-value": "Invalid target value",
    "conflicting-target-value": "Conflicts with the ODAR result",
    "target-coverage-extension-required": "Coverage extension required",
}


def discrepancy_table(issues, terms):
    rows = []
    for issue in issues:
        term = terms[issue["modelId"]]
        reason = f'<p>{escape(issue["reason"])}</p>' if "reason" in issue else ""
        related_terms = (terms[identifier] for identifier in issue.get("relatedModelIds", ()))
        evidence = [
            f'<li><a href="model.html#{related.anchor}">{related.identifier} · {escape(related.name)}</a></li>'
            for related in related_terms
        ]
        links = f'<ul>{"".join(evidence)}</ul>' if evidence else ""
        rows.append(
            f'<tr><td><code>{escape(issue["path"])}</code></td>'
            f'<td>{ISSUE_LABELS[issue["code"]]}{reason}{links}</td>'
            f'<td><a href="model.html#{term.anchor}">{term.identifier}</a></td>'
            f'<td>{escape(term.name)}</td></tr>'
        )
    return (
        '<div class="projection-table" role="region" tabindex="0" aria-label="Target export discrepancies">'
        '<table><thead><tr><th scope="col">Target path</th><th scope="col">Diagnosis</th>'
        '<th scope="col">ODAR ID</th>'
        '<th scope="col">Model definition</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )


def build_projection_page(output, css):
    fixtures = PILOT / "fixtures" / "shared-schematron"
    document = (fixtures / "odar-buyer-reference.xml").read_bytes()
    terms = read_catalog(PILOT.parent / "docs" / "model.md")
    context = json.loads((fixtures / "target-context.json").read_bytes())

    def replay(fixture):
        source = kosit_report((fixtures / fixture).read_bytes(), document)
        return decode_odar(to_xml(json.loads(to_json(from_xml(encode_odar(source))))))

    completed = replay("kosit-cvr.xml")
    partial = replay("kosit-partial-cvr.xml")
    target, missing = project_valitool(completed)
    incomplete_target, remaining = project_valitool(completed, incomplete_target_context(context))
    invalid_target, invalid = project_valitool(completed, invalid_target_context(context))
    conflicting_target, conflicts = project_valitool(completed, conflicting_target_context(context))
    combined_target, combined = project_valitool(completed, combined_target_context(context))
    partial_target, coverage = project_valitool(partial, context)
    partial_combined_target, partial_issues = project_valitool(partial, combined_target_context(context))
    coverage_code = "target-coverage-extension-required"
    partial_combined_fields = [issue for issue in partial_issues if issue["code"] != coverage_code]
    partial_combined_coverage = [issue for issue in partial_issues if issue["code"] == coverage_code]
    if (target is not None or not missing or incomplete_target is not None or not remaining
            or invalid_target is not None or not invalid or conflicting_target is not None or not conflicts
            or combined_target is not None or not combined or partial_target is not None or not coverage
            or partial_combined_target is not None or partial_combined_fields != combined
            or partial_combined_coverage != coverage):
        raise ValueError("Expected discrepancies in each blocked export case")

    body = (
        '<main><nav aria-label="Related pages"><a href="kosit.html">KoSIT comparisons</a>'
        '<a href="reverse-export.html">Export to KoSIT CVR</a>'
        '<a href="model.html">Semantic data model</a></nav><article class="site-intro">'
        '<h1>KoSIT → ODAR → valitool report</h1>'
        '<p>The pilot replays two KoSIT captures of a synthetic invoice. The exporter checks '
        'the scoped ODAR result after an XML/JSON round trip.</p>'
        f'<section id="missing-values"><h2>{len(missing)} required target values</h2>'
        '<p>The completed run contains the BR-DE-15 finding. Export requires extra document '
        'metadata and explicit target policy or rule classifications. Each link opens the term '
        'that defines a missing target value.</p>'
        f'{discrepancy_table(missing, terms)}</section>'
        f'<section id="incomplete-context"><h2>Incomplete target context · {len(remaining)} remaining values</h2>'
        f'<p>The same completed run has {len(missing) - len(remaining)} of its target values supplied. '
        'The table shows the remaining discrepancies returned by the exporter.</p>'
        f'{discrepancy_table(remaining, terms)}</section>'
        '<section id="invalid-target-values"><h2>Invalid and missing target values</h2>'
        '<p>This context omits the document identifier and supplies codes outside the target '
        'contract. The diagnosis identifies which values to supply and which to correct.</p>'
        f'{discrepancy_table(invalid, terms)}</section>'
        '<section id="conflicting-target-values"><h2>Schema-valid values that contradict the result</h2>'
        '<p>The valitool report schema accepts <code>exitCode=0</code> and <code>checkMode=PDF_ONLY</code>. '
        'The scoped export stops because KoSIT reports a failed XML Schematron rule.</p>'
        f'{discrepancy_table(conflicts, terms)}</section>'
        '<section id="combined-target-diagnostics"><h2>Three diagnosis types in one export</h2>'
        '<p>The same context omits the document number, supplies a profile code and a diagnostic code '
        'outside the target code lists, and claims success despite the failed BR-DE-15 check.</p>'
        f'{discrepancy_table(combined, terms)}</section>'
        '<section id="partial-coverage"><h2>Partial execution coverage</h2>'
        '<p>With the target values supplied, the interrupted run still needs explicit support '
        'for the coverage extension. It carries the engine error and the skipped ruleset.</p>'
        f'{discrepancy_table(coverage, terms)}</section>'
        '<section id="partial-combined-diagnostics"><h2>Interrupted run with all three diagnosis types</h2>'
        '<p>The interrupted run has the same target value problems. It also needs the coverage extension '
        'to keep its execution error and skipped ruleset.</p>'
        '<div id="partial-combined-fields"><h3>Target values</h3>'
        f'{discrepancy_table(partial_combined_fields, terms)}</div>'
        '<div id="partial-combined-coverage"><h3>Execution coverage</h3>'
        '<p>Correcting the target values leaves this requirement in place. Enabling the extension resolves '
        'the coverage requirement independently.</p>'
        f'{discrepancy_table(partial_combined_coverage, terms)}</div></section></article></main>'
    )
    style = "\n.projection-table { overflow-x: auto; }\n"
    output.write_text(page("KoSIT to valitool report export", css + style, body),
                      encoding="utf-8", newline="\n")
