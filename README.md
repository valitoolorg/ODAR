# ODAR · Open Document Assessment Report

<img src="assets/odar-lockup.png" width="320" height="76" alt="ODAR">

ODAR is a proposed vendor-neutral exchange format for the results of document validation and the assessments that rely on them. Its scope includes XML, JSON, PDF, plain text, and compound documents such as a PDF with an embedded XML payload. Invoices, purchase orders, and archival records are examples of document types.

[What is ODAR?](docs/introduction.md) · [Explore ODAR Pages](https://valitoolorg.github.io/ODAR/)

ODAR treats the document and its components, the checks that actually ran, their findings, technical conformance, and policy decisions as distinct concepts. A finding retains its original severity and meaning. A policy decision can cite that finding and explain its effect in a given context. Producers declare the scope they assessed and can exchange technical results on their own.

The project is at the design stage. The [discussion draft](docs/model.md) describes the logical model for equivalent XML and JSON representations. The [interoperability notes](docs/interoperability.md) describe the source report contracts. The [roadmap](ROADMAP.md) describes the evidence needed for a first draft release.

The [XVRL pilot](pilot/README.md) includes the valitool report, KoSIT, phive, phorm, Mustang and veraPDF. The [feature matrix and bidirectional mappings](docs/mappings/README.md) compare the reports and link each binding to the pilot evidence.

Use [GitHub Issues](https://github.com/valitoolorg/ODAR/issues) for public format proposals and fixtures. See [Contributing](CONTRIBUTING.md) for the review and publication workflow.

ODAR is licensed under [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for attribution.
