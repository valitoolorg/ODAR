"""Render the self-contained Swagger UI used by Pages and the loopback API."""

from base64 import b64encode
from html import escape
import json

from build_comparisons import PILOT, page

ASSETS = PILOT / "viewer" / "swagger-ui"
THEME = """
.openapi-page { max-width: 76rem; }
.openapi-header {
  display: flex; flex-wrap: wrap; align-items: flex-start; justify-content: space-between;
  gap: 1rem 2rem; margin: 1rem 0 1.6rem; padding: clamp(1rem, 3vw, 1.6rem);
  border: 1px solid var(--line); border-radius: .8rem; background: white;
}
.openapi-header > div:first-child { flex: 1 1 24rem; }
.openapi-downloads { display: flex; flex-wrap: wrap; gap: .55rem; }
.openapi-downloads a {
  padding: .45rem .7rem; border: 1px solid var(--line); border-radius: .45rem;
  background: var(--accent-soft); font-weight: 650; text-decoration: none;
}
.openapi-downloads a:hover { border-color: var(--accent); }
.openapi-page h2 { margin-bottom: .7rem; }
#swagger-ui .swagger-ui { font-family: inherit; color: inherit; }
#swagger-ui .swagger-ui .wrapper { padding: 0; }
#swagger-ui .swagger-ui .information-container,
#swagger-ui .swagger-ui .scheme-container,
#swagger-ui .swagger-ui .opblock-tag { display: none; }
#swagger-ui .swagger-ui .opblock {
  margin: 0 0 .65rem; border: 1px solid var(--line); border-radius: .65rem;
  background: white; box-shadow: none;
}
#swagger-ui .swagger-ui .opblock-summary { padding: .75rem; }
#swagger-ui .swagger-ui .opblock-summary-control { align-items: flex-start; }
#swagger-ui .swagger-ui .opblock-summary-path-description-wrapper {
  display: flex; flex-direction: column-reverse; align-items: flex-start;
  gap: .28rem; min-width: 0; padding-inline: .7rem;
}
#swagger-ui .swagger-ui .opblock-summary-description {
  padding: 0; color: #162739; font-family: inherit; font-size: 1rem; font-weight: 650;
}
#swagger-ui .swagger-ui .opblock-summary-path {
  padding: 0; max-width: 100%; overflow-wrap: anywhere; word-break: normal;
}
#swagger-ui .swagger-ui .opblock-summary-method { min-width: 3.25rem; background: #286348; }
#swagger-ui .swagger-ui .opblock-get .opblock-summary-method { background: var(--accent); }
#swagger-ui textarea, #swagger-ui select { max-width: 100%; }
#swagger-ui .opblock-body pre { max-width: 100%; overflow: auto; }
.openapi-notices { margin-top: 1rem; }
.openapi-notices a { display: inline-block; margin: .4rem .8rem 0 0; }
"""
BOOTSTRAP = """
async function unpack(elementId) {
  const encoded = document.getElementById(elementId).textContent.trim();
  const bytes = Uint8Array.from(atob(encoded), byte => byte.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Response(stream).text();
}

async function startSwagger() {
  const [css, bundle] = await Promise.all([unpack("swagger-css"), unpack("swagger-bundle")]);
  const style = document.createElement("style");
  style.textContent = css;
  document.head.prepend(style);
  const script = document.createElement("script");
  script.textContent = bundle;
  document.head.append(script);
  const spec = JSON.parse(document.getElementById("openapi-spec").textContent);
  if (document.getElementById("swagger-ui").dataset.local === "true") {
    spec.servers[0].variables.origin.default = window.location.origin;
  }
  SwaggerUIBundle({
    dom_id: "#swagger-ui", spec, deepLinking: true, docExpansion: "list",
    validatorUrl: null, queryConfigEnabled: false, supportedSubmitMethods: [],
    syntaxHighlight: {theme: "idea"}, defaultModelsExpandDepth: 0,
  });
}
startSwagger().catch(() => {
  document.getElementById("swagger-ui").textContent = "Swagger UI could not start. Use the contract downloads above.";
});
"""


def encoded(path):
    return b64encode(path.read_bytes()).decode("ascii")


def download(path, media_type, label):
    return f'<a download="{escape(path.name)}" href="data:{media_type};base64,{encoded(path)}">{escape(label)}</a>'


def render_openapi(*, local=False):
    source = PILOT / "batch-openapi.json"
    spec_data = json.dumps(json.loads(source.read_text(encoding="utf-8"))).replace("<", "\\u003c")
    if local:
        nav = '<nav><a href="/docs" aria-current="page">ODAR API</a></nav>'
        guide = (
            '<p>Swagger UI displays the contract and its example responses. Use an HTTP client to execute the '
            'example requests against this server. Start it with <code>--demo</code> to preload the example batch.</p>'
        )
    else:
        nav = '<nav aria-label="Related pages"><a href="batch-intake.html#batch-api">Batch API example</a></nav>'
        guide = (
            '<p>This page shows the API contract and examples. Use the '
            '<a href="batch-intake.html#batch-api">command-line examples</a> to send requests to a running API. '
            'The default server address points to the local demo.</p>'
        )
    body = (
        f'<main class="openapi-page">{nav}<header class="openapi-header">'
        f'<div><h1>ODAR Batch Intake API</h1>{guide}</div><div class="openapi-downloads">'
        + download(source, "application/json", "OpenAPI JSON")
        + download(PILOT / "batch-openapi.yaml", "application/yaml", "OpenAPI YAML")
        + f'</div></header><section aria-labelledby="openapi-endpoints">'
        f'<h2 id="openapi-endpoints">Endpoints</h2><div id="swagger-ui" data-local="{str(local).lower()}"></div></section>'
        '<details class="openapi-notices"><summary>Swagger UI third-party notices</summary>'
        + download(ASSETS / "LICENSE", "text/plain", "Apache License 2.0")
        + download(ASSETS / "NOTICE", "text/plain", "Swagger UI notice")
        + download(ASSETS / "swagger-ui-bundle.js.LICENSE.txt", "text/plain", "Bundled dependency licenses")
        + '</details></main>'
        f'<script type="application/json" id="openapi-spec">{spec_data}</script>'
        f'<script type="application/octet-stream" id="swagger-css">{encoded(ASSETS / "swagger-ui.css.gz")}</script>'
        f'<script type="application/octet-stream" id="swagger-bundle">{encoded(ASSETS / "swagger-ui-bundle.js.gz")}</script>'
        f'<script>{BOOTSTRAP}</script>'
    )
    css = (PILOT / "viewer" / "compare.css").read_text(encoding="utf-8")
    return page("ODAR Batch Intake API", css + THEME, body, site_root=None if local else "../", section="api")
