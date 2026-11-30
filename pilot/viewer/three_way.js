const { cases, definitions } = JSON.parse(document.querySelector("#three-way-data").textContent);
const casePicker = document.querySelector("#case");
const leftPicker = document.querySelector("#left-format");
const rightPicker = document.querySelector("#right-format");
const selection = document.querySelector("#selection");
const modelLinks = document.querySelector("#model-links");

let panes = [];
let activeKeys = [];
let activeSide;
let activeReport;
let activeIndex = null;
let parentScope = false;

function addOptions(select, labels) {
  select.replaceChildren(...labels.map((label, index) => new Option(label, index)));
}

function nearestKeys(report, index) {
  while (index !== null) {
    const row = report.rows[index];
    const key = row.keys.find(value => value !== "document-locator");
    if (key) return [key];
    index = row.parent;
  }
  return [];
}

function showMatches() {
  const status = [];
  for (const pane of panes) {
    let first;
    const fields = new Set();
    for (const button of pane.tree.querySelectorAll("button")) {
      const row = pane.report.rows[Number(button.dataset.index)];
      const key = row.keys.find(value => activeKeys.includes(value));
      const attribute = row.keyAttributes?.[key];
      const selected = pane.report === activeReport && pane.tree.id === activeSide
        && Number(button.dataset.index) === activeIndex;
      const reportOnly = !activeKeys.length && activeIndex !== null
        && pane.tree.id === "odar" && row.parent === null;
      button.classList.toggle("selected", selected);
      button.classList.toggle("matched", (Boolean(key) && !attribute) || reportOnly);
      button.classList.toggle("matched-attribute-row", Boolean(attribute));
      button.setAttribute("aria-pressed", String(selected || Boolean(key) || reportOnly));
      for (const token of button.querySelectorAll("[data-xml-attribute]")) {
        token.classList.toggle("matched-field", token.dataset.xmlAttribute === attribute);
      }
      if (key) {
        fields.add(attribute ? row.name + "/@" + attribute : row.name);
      }
      if (key || reportOnly) first ??= button;
    }
    if (first && pane.tree.id !== activeSide) {
      pane.tree.scrollTop += first.getBoundingClientRect().top - pane.tree.getBoundingClientRect().top -
        (pane.tree.clientHeight - first.offsetHeight) / 2;
    }
    status.push(pane.report.label + " · " + (fields.size ? [...fields].join(", ") : "no corresponding field"));
  }
  const key = activeKeys[0];
  const label = key === "document-locator" ? "Evaluated document locator"
    : key === "input-hash" ? "Input artifact hash"
    : key === "reported-source-hash" ? "Hash of the reported source representation"
    : key === "primary-outcome-code" ? "Primary validation outcome code"
    : key === "locations" ? "Supplied object locations"
    : key === "failed-checks" ? "Failed check count"
    : key?.startsWith("rule-id:") ? "Rule identifier " + key.slice("rule-id:".length)
    : key ? key.slice(key.indexOf(":") + 1) : "";
  const scope = parentScope ? "Matched at parent scope · " : "";
  selection.textContent = key ? scope + label + " — " + status.join(" | ")
    : "Related ODAR report highlighted. No corresponding field in the shared comparison.";
  const terms = definitions[key?.split(":", 1)[0]] ?? [];
  modelLinks.replaceChildren(...terms.map(term => {
    const link = document.createElement("a");
    link.href = "model.html#" + term.anchor;
    link.textContent = term.id + " · " + term.name;
    return link;
  }));
  modelLinks.hidden = terms.length === 0;
}

function render() {
  const current = cases[Number(casePicker.value)];
  panes = [
    ["left", current.native[Number(leftPicker.value)]],
    ["odar", current.odar],
    ["right", current.native[Number(rightPicker.value)]],
  ].map(([side, report]) => ({tree: document.getElementById(side), report}));

  for (const {tree, report} of panes) {
    const fragment = document.createDocumentFragment();
    for (const line of report.lines) {
      const row = report.rows[line.entry];
      const element = document.createElement("button");
      element.type = "button";
      element.className = "entry";
      if (row.keys.length) element.classList.add("mapped-entry");
      element.dataset.index = line.entry;
      element.dataset.name = row.name;
      element.title = row.path;
      element.style.setProperty("--depth", String(Math.min(line.depth, 8)));
      element.setAttribute("aria-pressed", "false");
      const code = document.createElement("code");
      highlightXml(code, line.xml);
      element.append(code);
      element.addEventListener("click", event => {
        const attribute = event.target.dataset.xmlAttribute;
        const attributeKey = attribute && Object.keys(row.keyAttributes ?? {})
          .find(key => row.keyAttributes[key] === attribute);
        const identifierKey = event.detail === 0 && row.keys.find(key => key.startsWith("rule-id:"));
        const fieldKey = attributeKey || identifierKey;
        const elementKey = attribute ? row.keys.find(key => key !== "document-locator") : row.keys[0];
        activeKeys = fieldKey || elementKey ? [fieldKey || elementKey] : nearestKeys(report, row.parent);
        parentScope = activeKeys.length > 0 && ((!attributeKey && Boolean(attribute))
          || !row.keys.includes(activeKeys[0]));
        activeSide = tree.id;
        activeReport = report;
        activeIndex = line.entry;
        showMatches();
      });
      fragment.append(element);
    }
    tree.replaceChildren(fragment);
    tree.scrollTop = 0;
    tree.scrollLeft = 0;
  }
  if (activeIndex !== null) showMatches();
}

function selectCase() {
  const labels = cases[Number(casePicker.value)].native.map(report => report.label);
  addOptions(leftPicker, labels);
  addOptions(rightPicker, labels);
  rightPicker.selectedIndex = 1;
  activeKeys = [];
  activeSide = undefined;
  activeReport = undefined;
  activeIndex = null;
  parentScope = false;
  selection.textContent = "Select a marked XML entry.";
  modelLinks.hidden = true;
  modelLinks.replaceChildren();
  render();
}

addOptions(casePicker, cases.map(item => item.title));
casePicker.addEventListener("change", selectCase);
leftPicker.addEventListener("change", render);
rightPicker.addEventListener("change", render);
selectCase();
