"""Present the verified native round trips and the semantic model review."""

from collections import Counter
from html import escape

from build_comparisons import PILOT, page
from location_coverage import verify_pdf_location_replays
from model_catalog import read_catalog
from model_review import REVIEW, verify_model_examples
from producer_roundtrips import run_roundtrips

FOCUS = (
    ("KoSIT CVR", "Completed and cancelled runs, stage decisions and source provenance.",
     ("BG-ODAR-30", "BT-ODAR-41"), "kosit.html"),
    ("phive", "Both XML and JSON, source representation hash and structured XSD issue.",
     ("BG-ODAR-17", "BG-ODAR-45"), "phive.html"),
    ("phorm", "Envelope and payload scopes, skipped processing, native service metadata and PDF occurrence paths.",
     ("BG-ODAR-31", "BG-ODAR-22", "BG-ODAR-33", "BT-ODAR-204", "BT-ODAR-266"), "phorm.html"),
    ("Mustang", "Hybrid, XML-only and unavailable payload, including the differing carrier and root outcomes.",
     ("BG-ODAR-33", "BT-ODAR-181"), "mustang.html"),
    ("veraPDF", "Rule totals, per-occurrence PDF contexts, native target status and duration.",
     ("BG-ODAR-41", "BT-ODAR-204", "BT-ODAR-202", "BT-ODAR-264", "BT-ODAR-265"), "verapdf.html"),
    ("JSON Schema pilot envelope", "Completed and fail-fast runs, including instance and schema pointers.",
     ("BG-ODAR-30", "BT-ODAR-196", "BT-ODAR-200"), None),
)


def links(terms, identifiers):
    return ", ".join(f'<a href="model.html#{terms[key].anchor}">{key}</a>' for key in identifiers)


def build_roundtrip_review(output, css):
    fixtures = PILOT / "fixtures"
    cases = run_roundtrips(fixtures)
    verify_model_examples(fixtures)
    totals = Counter(case.validator for case in cases)
    terms = read_catalog(PILOT.parent / "docs" / "model.md")
    rows = []
    for name, description, identifiers, href in FOCUS:
        label = escape(name)
        if href:
            label = f'<a href="{href}">{label}</a>'
        rows.append(f"<tr><th>{label}</th><td>{totals[name]}</td><td>{escape(description)}</td>"
                    f"<td>{links(terms, identifiers)}</td></tr>")
    pdf_cases = verify_pdf_location_replays(fixtures)
    rows.append(f'<tr><th><a href="three-way.html">valitool PDF location blocks</a></th><td>{pdf_cases}</td>'
                '<td>Replays the native location block for detailed, incomplete and compact reports. '
                'The incomplete case retains 120 failed evaluations, 100 original paths and explicit incomplete coverage. '
                'The compact case retains the absence of the block.</td>'
                f'<td>{links(terms, ("BG-ODAR-41", "BT-ODAR-202", "BT-ODAR-203", "BT-ODAR-204", "BT-ODAR-264", "BT-ODAR-265"))}</td></tr>')
    findings = [
        f"<tr><td>{escape(decision)}</td><th>{escape(subject)}</th><td>{escape(reason)}</td>"
        f"<td>{links(terms, identifiers)}</td></tr>"
        for decision, subject, reason, identifiers in REVIEW
    ]
    body = (
        '<main><nav aria-label="Related pages"><a href="reverse-export.html#cvr-return-evidence">valitool round trip</a>'
        '<a href="model.html">Semantic data model</a></nav><article class="site-intro">'
        '<h1>Native round trips and semantic model review</h1>'
        '<h2>Verified native return exports</h2>'
        '<p>Each fixture was imported to ODAR, converted through JSON, exported to its native format and '
        'reimported. The checks compare native data and the reconstructed ODAR tree. The layered XML '
        'comparison treats independent root properties as unordered and preserves result and finding order. '
        'These tests use each source contract as its own target.</p>'
        '<div class="review-scroll"><table><thead><tr><th>Source and target</th><th>Cases</th><th>Evidence tested</th>'
        f'<th>Model</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
        '<section id="model-review"><h2>Semantic consolidation and remaining candidates</h2>'
        '<p>Profile 0.9.0 uses the same typed PDF object path for an individual occurrence and a group of locations. '
        'The replays check the exact source paths along with their scope, format and origin.</p>'
        '<div class="review-scroll"><table><thead><tr><th>Proposal</th><th>Subject</th><th>Evidence and conditions</th>'
        f'<th>Model</th></tr></thead><tbody>{"".join(findings)}</tbody></table></div></section></article></main>'
    )
    output.write_text(page("Native round trips and model review", css + "\n.review-scroll { overflow-x: auto; }\n", body),
                      encoding="utf-8", newline="\n")
