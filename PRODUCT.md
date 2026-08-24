# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

The intended users are operational teams that label unstructured text as part of a human-in-the-loop workflow. Python developers are an important enabling audience: they should be able to configure the product, understand its implementation, fork it, and add the capabilities their teams need.

The current alpha serves individual local users and early experiments. That is its present maturity, not the final audience or operating model.

## Product Purpose

spanselector turns unstructured text into reviewable span annotations. It provides a focused human review loop: load records, define labels, select and classify spans, review conclusions in context, and export structured annotation data.

The product is intended to grow into a useful operational labelling tool and may become one building block in a larger, multi-part system. Success means making real labelling work trustworthy and efficient while remaining unusually approachable for Python teams to adapt.

## Positioning

spanselector aims to be a best-in-field, easily configurable and editable open-source labelling platform for Python developers and the operational teams they support. Its distinguishing mechanism is a modular, readable Python implementation that teams can fork and extend with the features their particular workflow needs, rather than forcing every workflow into a fixed hosted platform.

## Operating Context

The current workflow runs as a local NiceGUI web application. Users provide local CSV, TSV, JSONL, NDJSON, or plain-text records and define annotation labels and review policy in YAML. They assign offset-based spans, navigate and conclude records, and export UTF-8 JSONL for downstream use.

Schemas can use best-effort review or strict review with required field conclusions. Reviewers can defer records, mark source text unable to label, undo assignments, use keyboard shortcuts, and inspect the active schema.

## Capabilities and Constraints

- The alpha currently has one in-process annotation session, with drafts retained in memory until export.
- Current inputs are local files and current output is JSONL.
- Authentication, roles, durable persistence, hosted multi-tenancy, reviewer consensus, model-assisted labelling, and operational queues are not implemented yet.
- These current architectural limits are not long-term product commitments and may change as the product matures.
- Multi-client session isolation and a persistence adapter are identified next steps; model suggestions, queues, schema versioning, disagreement review, and adjudication are possible later additions if evidence supports them.
- The eventual boundaries and interfaces of a larger multi-part system remain open decisions.

## Brand Commitments

The product is named **spanselector**. Its confirmed direction is open source, modular, Python-native, and intentionally welcoming to developers who want to make their own fork. The repository is currently licensed under MIT, but the specific license and today's implementation boundaries have not been declared immutable.

## Evidence on Hand

- The working annotation interface and packaged stylesheet are in `src/spanselector/`.
- Sample customer-support and meeting-note schemas demonstrate strict and best-effort review.
- `src/spanselector/data/sample.csv` provides demonstration records.
- Unit and browser-level tests cover data import, schemas, selection, session outcomes, export, theming, and core UI behavior.
- `README.md` documents the current workflow and export contract; `ROADMAP.md` records scoped technical increments for the alpha.
- No customer testimonials, adoption claims, operational benchmarks, case studies, or production-deployment evidence are present. Future product work must not fabricate them.

## Product Principles

1. Make repetitive operational labelling clear, trustworthy, and efficient.
2. Keep configuration and extension approachable to Python developers.
3. Maintain modular seams so teams can fork, replace, or compose capabilities for their own workflow.
4. Preserve explicit review semantics and transparent, inspectable data contracts.
5. Expand from the compact core when real operational evidence supports the added complexity.
