const cases = JSON.parse(document.querySelector("#report-data").textContent);
const picker = document.querySelector("#case");
const selection = document.querySelector("#selection");
const matches = document.querySelector("#matches");
const notes = document.querySelector("#mapping-notes");
const noteTitle = document.querySelector("#mapping-notes-title");
const noteItems = document.querySelector("#mapping-note-items");
const trees = { source: document.querySelector("#source"), odar: document.querySelector("#odar") };
const entries = { source: [], odar: [] };
const labels = { source: document.querySelector("#source-title").textContent.toLowerCase(), odar: "ODAR report" };
let activeCase = cases[0];

function rowButton(side, line) {
  const index = line.entry;
  const item = activeCase[side][index];
  const button = document.createElement("button");
  button.type = "button";
  button.className = "entry";
  button.dataset.name = item.name;
  button.dataset.index = String(index);
  button.title = item.path;
  button.style.setProperty("--depth", String(Math.min(line.depth, 8)));
  button.setAttribute("aria-pressed", "false");
  button.setAttribute("aria-controls", "mapping-notes");
  const code = document.createElement("code");
  highlightXml(code, line.xml);
  button.append(code);
  entries[side][index].push(button);
  button.addEventListener("click", event => selectEntry(side, index, event.target.dataset.xmlAttribute));
  return button;
}

function showNotes(side, clicked) {
  let documented = clicked;
  while (!documented.notes?.length && documented.parent !== null) {
    documented = activeCase[side][documented.parent];
  }
  noteItems.replaceChildren();
  notes.hidden = !documented.notes?.length;
  if (notes.hidden) return;
  notes.scrollTop = 0;
  noteTitle.textContent = documented === clicked ? "Mapping notes" : "Mapping notes for the parent section";
  for (const key of documented.notes) {
    const note = activeCase.mappingNotes[key];
    const card = document.createElement("article");
    const heading = document.createElement("h3");
    heading.textContent = `${key} · ${note.title}`;
    const remark = document.createElement("p");
    remark.textContent = note.remark;
    const paths = document.createElement("dl");
    for (const [label, value] of [["Original", note.native], ["ODAR", note.odar]]) {
      if (!value) continue;
      const term = document.createElement("dt");
      term.textContent = label;
      const description = document.createElement("dd");
      const code = document.createElement("code");
      code.textContent = value;
      description.append(code);
      paths.append(term, description);
    }
    card.append(heading, remark, paths);
    if (note.modelIds?.length) {
      const links = document.createElement("p");
      links.className = "model-definition-links";
      links.replaceChildren(...note.modelIds.map(id => {
        const link = document.createElement("a");
        link.href = "model.html#" + id.toLowerCase();
        link.textContent = id;
        return link;
      }));
      card.append(links);
    }
    noteItems.append(card);
  }
}

function clearSelection() {
  for (const tree of Object.values(trees)) {
    for (const token of tree.querySelectorAll(".matched-field")) token.classList.remove("matched-field");
    for (const row of tree.querySelectorAll(".selected, .matched")) {
      row.classList.remove("selected", "matched");
      row.setAttribute("aria-pressed", "false");
    }
  }
  matches.replaceChildren();
}

function selectEntry(side, index, attribute) {
  clearSelection();
  const target = side === "source" ? "odar" : "source";
  const clicked = activeCase[side][index];
  showNotes(side, clicked);
  for (const line of entries[side][index]) {
    line.classList.add("selected");
    line.setAttribute("aria-pressed", "true");
  }

  let mapped = clicked;
  while (!mapped.links.length && mapped.parent !== null) {
    mapped = activeCase[side][mapped.parent];
  }
  if (!mapped.links.length) {
    selection.textContent = `${clicked.path} has no mapped counterpart in the ${labels[target]}.`;
    return;
  }
  const kind = mapped === clicked ? "Mapped" : "Matched at parent scope";
  const targets = side === "odar" && mapped === clicked
    ? mapped.attributeSources?.[attribute] ?? mapped.links
    : mapped.links;
  const count = targets.length;
  selection.textContent = `${kind} · ${clicked.path} · ${count} ${count === 1 ? "entry" : "entries"} in the ${labels[target]}`;
  for (const targetIndex of targets) {
    const [match] = entries[target][targetIndex];
    for (const line of entries[target][targetIndex]) {
      line.classList.add("matched");
      line.setAttribute("aria-pressed", "true");
      const field = mapped === clicked && mapped.targetAttributes?.[targetIndex];
      for (const token of line.querySelectorAll("[data-xml-attribute]")) {
        if (token.dataset.xmlAttribute === field) token.classList.add("matched-field");
      }
    }
    if (count > 1) {
      const link = document.createElement("button");
      link.type = "button";
      link.textContent = activeCase[target][targetIndex].path;
      link.addEventListener("click", () => {
        match.scrollIntoView({ block: "nearest" });
        match.focus({ preventScroll: true });
      });
      matches.append(link);
    }
  }
  entries[target][targets[0]][0].scrollIntoView({ block: "nearest", inline: "nearest" });
}

function renderCase(index) {
  activeCase = cases[index];
  selection.textContent = "Select a field or section.";
  matches.replaceChildren();
  notes.hidden = true;
  noteItems.replaceChildren();
  for (const side of Object.keys(trees)) {
    entries[side] = activeCase[side].map(() => []);
    trees[side].replaceChildren(...activeCase[side + "Lines"].map(line => rowButton(side, line)));
    trees[side].scrollTop = 0;
  }
}

function download(side) {
  const xml = side === "source" ? activeCase.sourceXml : activeCase.odarXml;
  const url = URL.createObjectURL(new Blob([xml], { type: "application/xml" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `${activeCase.stem}.${side === "source" ? "original" : "odar"}.xml`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

picker.addEventListener("change", () => renderCase(Number(picker.value)));
for (const button of document.querySelectorAll("[data-download]")) {
  button.addEventListener("click", () => download(button.dataset.download));
}
const initialCase = Math.max(0, cases.findIndex(item => "#" + item.stem === window.location.hash));
picker.value = String(initialCase);
renderCase(initialCase);
