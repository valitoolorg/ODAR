# Roadmap

## 1. Compare real report contracts

- Pin versions of valitool 2p16 and 2p17, phive, Mustang, XVRL and KoSIT Validator 2.x/CVR. Record a source fixture, the proposed ODAR representation and a coverage status for each capability. Keep any unresolved semantics or loss visible.
- Start with archival PDF/A, a JSON configuration document, an XML purchase order and a hybrid invoice. Include successful validation, incomplete execution, multiple findings from one rule, and a policy decision whose effect differs from the original finding severity.
- Invite maintainers of validator and reporting projects to comment on the use cases and mappings. Use public issue threads to record the design choices and agree how releases and identifiers will be maintained.

## 2. Prototype and choose the shape of the format

- Compare an XVRL-compatible findings representation with an explicit XVRL/CVR mapping against the same fixtures. Check locations for non-XML inputs, component relationships, original findings, policy provenance and round-trip preservation.
- Define versioned core concepts and optional assessment modules. Choose durable identifiers and rules for preserving unknown data, referencing findings and interpreting incomplete scope.
- Prototype paired XML and JSON reports for cases outside invoicing as well as hybrid invoices. Exercise one XVRL/CVR source and one independent report source before settling the bindings.

## 3. Publish the first draft release

- Publish the specification, XSD, JSON Schema, paired fixtures and semantic checks together. Verify semantic equivalence, reference integrity, coverage, extension handling and preservation of source values.
- Publish versioned mappings and demonstrate two independent report producers or adapters. Record unresolved gaps and use a 0.x draft release for implementer feedback.
- Set the 1.0 compatibility contract after reader and writer implementations have exercised multiple domains. Freeze baseline fixtures and use them to verify subsequent compatible changes.
