"use strict";

const catalogue = document.querySelector(".model-catalogue");
const controls = document.querySelector(".model-controls");
const rows = [...catalogue.querySelectorAll("tbody tr")];
const groups = new Set();
const collapsed = new Set();
const ancestors = new Map();
const stack = [];

for (const row of rows) {
  const level = Number(row.dataset.level);
  while (stack.length && Number(stack.at(-1).dataset.level) >= level) stack.pop();
  ancestors.set(row, [...stack]);
  if (row.classList.contains("business-group")) {
    groups.add(row);
    stack.push(row);
  }
}

function update() {
  for (const row of rows) {
    row.hidden = ancestors.get(row).some(group => collapsed.has(group));
    const button = row.querySelector(".group-toggle");
    if (button) {
      const closed = collapsed.has(row);
      button.setAttribute("aria-expanded", String(!closed));
      button.setAttribute("aria-label", (closed ? "Expand " : "Collapse ") + row.cells[3].textContent);
      button.textContent = closed ? "▸" : "▾";
    }
  }
}

function revealTarget() {
  const target = document.getElementById(location.hash.slice(1));
  if (!ancestors.has(target)) return;
  const required = ancestors.get(target).filter(group => collapsed.has(group));
  if (required.length) {
    required.forEach(group => collapsed.delete(group));
    update();
  }
  target.scrollIntoView({block: "center"});
}

for (const group of groups) {
  const button = group.querySelector(".group-toggle");
  button.hidden = false;
  button.addEventListener("click", () => {
    if (collapsed.has(group)) collapsed.delete(group);
    else collapsed.add(group);
    update();
  });
}
controls.hidden = false;
controls.querySelector("[data-expand]").addEventListener("click", () => {
  collapsed.clear();
  update();
});
controls.querySelector("[data-collapse]").addEventListener("click", () => {
  for (const group of groups) {
    if (Number(group.dataset.level) > 1) collapsed.add(group);
    else collapsed.delete(group);
  }
  update();
});
window.addEventListener("hashchange", revealTarget);
update();
revealTarget();
