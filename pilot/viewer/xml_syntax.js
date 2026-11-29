function syntax(parent, kind, value) {
  const span = document.createElement("span");
  span.className = "xml-" + kind;
  span.textContent = value;
  parent.append(span);
  return span;
}

function xmlName(parent, kind, name) {
  const colon = name.indexOf(":");
  if (colon > 0) {
    syntax(parent, "namespace", name.slice(0, colon + 1));
    name = name.slice(colon + 1);
  }
  return syntax(parent, kind, name);
}

function highlightXml(code, xml) {
  for (const [token] of xml.matchAll(/<!--[\s\S]*?-->|<\?[\s\S]*?\?>|<[^>]*>|[^<]+|</g)) {
    if (token.startsWith("<!--") || token.startsWith("<?")) {
      syntax(code, "comment", token);
      continue;
    }
    const tag = token.match(/^(<\/?)([^\s/>]+)([\s\S]*?)(\/?>)$/);
    if (!tag) {
      code.append(token);
      continue;
    }
    syntax(code, "punctuation", tag[1]);
    xmlName(code, "tag", tag[2]);
    let offset = 0;
    for (const attr of tag[3].matchAll(/([^\s=]+)(=)("[^"]*")/g)) {
      code.append(tag[3].slice(offset, attr.index));
      xmlName(code, "attribute", attr[1]).dataset.xmlAttribute = attr[1];
      syntax(code, "punctuation", attr[2]);
      syntax(code, "value", attr[3]).dataset.xmlAttribute = attr[1];
      offset = attr.index + attr[0].length;
    }
    code.append(tag[3].slice(offset));
    syntax(code, "punctuation", tag[4]);
  }
}
