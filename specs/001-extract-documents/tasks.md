# Tasks: Extract documents

**Feature**: [spec.md](spec.md) · **Design**: [plan.md](plan.md)
**Created**: 2026-10-18 · **Status**: T001–T019 complete. T020 learner actual v4 passed in 10.52s; mentor verified two exact lines/raw boxes and all identities/worker outcome. 82 earlier adapter cases / 928 total deterministic passed, one real_ocr excluded, Ruff/mypy on the same code. V1/v2/v3 failures retained. Local straight-English compatibility measured with the ARM64 startup policy; learner explicitly approved visual/implementation review on 2026-10-20; T020 complete. T021 explicitly approved and implemented including the geometry report: 60 new / 988 total deterministic passed, two real_ocr deselected and static checks passing. Learner real six-case audit passed in 35.78s; mentor artifact and overlay readback verified. Learner explicitly accepted visual/implementation review on 2026-10-20; T021 complete. T022 explicitly approved and implemented including optional OCR processing-lock inheritance: 44 new / 1,032 total deterministic passed, three real_ocr deselected and static checks passing; learner real mixed-page drill passed in 25.04s with native/paddleocr pages observed and retained unclassifiable_document/no candidate. Mentor artifact/journal/overlay readback verified; learner explicitly accepted visual/implementation review on 2026-10-20. T022 complete. T023 explicitly approved and implemented with 42 new / 1,074 total deterministic passed, three real_ocr deselected in 91.32s and static checks passing. Learner explicitly accepted implementation review on 2026-10-20; T023 complete. T024 first audit checkpoint explicitly approved and implemented: 29 new / 1,103 total deterministic passed, three real_ocr deselected in 108.78s and static checks passing. Learner permanent assembly observed and mentor verified 88 file hashes/85 exact copied members plus typed/provenance/history joins; learner accepted the ten-overlay review after screenshot guidance; separate hash-bound decisions validated. First audit checkpoint complete. T024 second checkpoint explicitly approved and implemented with 52 new / 1,155 total deterministic passes, three real_ocr deselected in 112.97s and static checks passing. Production gate accepts the unchanged saved audit/profile. Learner actual audited batch retains twelve failed unclassifiable_document predictions; thirteen pages observed (ten native / three OCR), all 28 workers returned 0 and were reaped. Mentor readback verified. Learner preparation retains twelve/ten cases with verified metadata and unchanged predictions/dataset-label digests; learner dev/smoke scoring now retains all 12/10 cases with 0/12 and 0/10 exact successes, both exits 1 and no waivers; mentor report/prediction/receipt readback verified; learner explicitly accepted implementation/baseline review on 2026-10-20; T024 complete. See docs/evidence/extract/T024-baseline-proposal.md. T025 explicitly approved and technically verified with 74 new / 1,229 total deterministic passes plus static/offline resource checks; learner explicitly accepted implementation review on 2026-10-20, T025 complete. T026 explicitly approved; standalone tooling is technically verified on 2026-10-21 with 66 new / 1,295 total deterministic passes and four real-provider tests deselected; Learner subsequently provisioned the environment and ran three preserved negative probes plus the separately approved labelled-v2/quotes-v3 control, which passed in 33.67s. Mentor readback verified; learner accepted final review on 2026-10-21, closing T026 with labelled-only compatibility and the unlabelled failure preserved. Latest deterministic verification: 1,373 passes and static checks. T027 complete after explicit final learner review approval on 2026-10-21: 32 new / 1,405 total deterministic passes and static checks; actual corpus mapping and parent-death helper cleanup remain unverified. T028 complete after explicit final learner review approval on 2026-10-21: 113 normalization and 32 mapping focused passes; broad run 1,447 passes with one unchanged helper OS permission failure, which passed an isolated rerun; static checks pass. The full-run limitation remains recorded. T029 evaluation approved on 2026-10-21: 16 new / 161 relevant simulated checks pass and static checks pass. Read-only T024 preflight retains twelve cases with zero boundary-eligible cases and zero model calls; actual model behavior is unmeasured. T029 remains incomplete; its prerequisite extension is approved and implemented with 1,511 deterministic passes and static checks. Same-line v2 still rejects all12; the vertical-v3 correction was subsequently approved and implemented:9/12 eligible in read-only replay; three OCR failures retained. Learner catalog/preparation are verified; mentor source-group review of all13 pages is accepted under explicit learner delegation. Learner actual real-adapter execution is now observed and mentor-verified:12 outcomes/26 initial calls; seven proposals with semantic errors, two model failures and three non-invoked boundary failures. Quality is unscored; learner explicitly accepted final review on2026-10-21, completing T029. T030 is separately approved and implemented with21 new/118 focused passes and static checks; broad run1,548 passed/four real-provider exclusions plus one unchanged model-helper killpg PermissionError, exact isolated rerun passed in0.49s. No single green full run is claimed. Learner accepted final T030 review on2026-10-21; T030 complete. T031 separately approved including the named model-helper addition;18 new/207 focused passes and static checks recorded, full deterministic regression1,567 passed/four real-provider exclusions; learner drill7 selected passes14.08s and fresh actual labelled proof1 pass35.98s now verified through saved readback; learner accepted final implementation review on2026-10-21, completing T031. T032 approved and implemented with50 new cases and a reproduced keyboard-focus fix;63 focused/static checks and mentor synthetic browser/readback pass; full regression1,617 passed/four real-provider exclusions186.02s; learner explicitly delegated the final browser verification and accepted closure on2026-10-21; mentor review/readback passed, T032 complete. T033 approved and implemented with32 new cases,87 focused passes and static65/25 checks; full regression1,649 passed/four real-provider exclusions207.87s; learner15-case saved drill and mentor35-member/21-artifact readback verified; learner accepted final implementation review on2026-10-21, completing T033. T034 explicitly approved and implemented with39 new/86 scorer-report focused passes and static checks; restricted regression1,686 passes/six exclusions in211.90s; narrow CLI assertion exception approved and both targeted cases pass; learner nine-command synthetic drill and mentor93-member/current-identity readback verified; learner accepted final review on2026-10-22, completing T034; T035 explicitly approved; standalone preparation/command receipts and guide implemented with36 new/124 focused passes and static67/25 checks; source-only12-case/13-page/57-artifact-pair preflight verified. learner preparation/metadata readback verified; four learner reports and mentor readback/source diagnosis verified (model exact0/12 and0/10); both learner comparisons and mentor50-metric/18-slice-per-split readback verified; learner accepted final review on2026-10-22, completing T035; T036 explicitly approved on2026-10-22; separate corpus tooling/configuration implemented with76 new/94 focused passes and static69/26 checks; learner80-source/85-page generation and mentor332-file hash/lineage readback verified; delegated mentor85-page source/overlay review accepted with learner approval; independent label audit and restricted40-source preparation/boundary evidence remain pending, T036 open; learner subsequently declined account/system setup and directed development continuation; T037 development-only draft implemented with43 new/259 focused passes and static70/26 checks; earlier automatic commit review rejected unapproved T037 on main; learner subsequently explicitly answered “Approve T037 and commit” on2026-10-22; learner native80 batch/readback verified (80 failures/zero candidates); learner dev/smoke scoring verified:exact0/80 and0/10, no waivers; zero-field source audit verified; learner explicitly accepted final review on2026-10-22, completing T037 within development-only measurement scope; T036 protected/independent-label gates deferred/unmet and SC-007 open; T038 subsequently approved on2026-10-22; new deterministic workflow implemented, local1840 passes plus three permission-fixture rerun passes and static checks verified; learner explicitly accepted final review on2026-10-22, completing T038; hosted execution unmeasured; T039 subsequently approved on2026-10-22; operator documentation/temporary rehearsal plus learner15-case walkthrough/readback verified; learner explicitly accepted final guide review on2026-10-22, completing T039; T040 subsequently approved as evidence review on2026-10-22; all24 requirements/eight criteria reconciled in the open-gap report, with SC-007/current OCR gate/learner evidence unresolved; T036/T040 remain unchecked and no milestone readiness claim is made. Frozen T019/native recognition gap remains; no full readiness or independent mastery claim.
**Inputs**: Approved specification, constitution v1.0.0, plan, research, data model, interfaces and verification guide; learner approval of the 32-item design checklist.

## Execution agreement

- Learner-run setup/tests may create only the selected task's project-local environment/lock outputs, temporary test directories and configured ignored development/runtime artifacts under `var/`. This does not authorize writes to protected data or other repositories. Agent source edits remain limited to the named files.
- All 40 tasks start unchecked. Select and approve one bounded task at a time; this document does not authorize an uninterrupted full-feature implementation run.
- The mentor writes only the selected task's named paths. Every task also permits its own `docs/evidence/extract/T###.md` and factual updates to the five existing `learning/` records. Reads may include approved project documents and public code; protected labels/templates stay outside ordinary agent context.
- Each evidence note records the approved scope/alternative, exact learner-run commands, expected versus observed output, run/version identities, failures and one teach-back answer. Planned verification below has **not** been executed. A task remains open until the learner's required results are inspected; document approval is not mastery.
- Learner execution owns important setup, dependency installation, tests, evaluations, migrations and interruption drills unless explicitly delegated. Agent edits do not authorize downloads, upgrades or provider acquisition. Give executable terminal commands only after their prerequisites exist; agent/chat requests are never shell commands.
- Allowed paths are repository-relative below; resolve them under `/Users/Yasir.Ali/yasir_docs/document-extractor`. Shared learning/evidence updates are serialized even when source work is parallel. `[P]` marks a possible independent workstream, not permission to spawn agents.
- Protected: approved behavioral requirements/thresholds, expected labels, frozen scorer semantics, held-out materials, unrelated repos, credentials and later milestone features. Unexpected scope or an unapproved design value stops the affected task for review; do not weaken tests or expectations to make a run pass.
- All implementation tasks incorporate the verbatim data-model constraint register below. A short task description does not waive any required key, nullability, enum, provenance, state, uniqueness, numeric, evidence or row rule.
- Tests are the focused contract/fault/acceptance checks called for in the approved plan/quickstart. Avoid trivial implementation-mirroring tests. Real OCR/model checks are separate from deterministic tests; unavailable/skipped providers are never passing extraction evidence.

## First approval checkpoint: T001

**Problem**: No runnable extraction-owned package exists yet. **Choice**: a minimal new Python package keeps the existing docs-assistant contracts out of this project; copying that application would import the wrong schema and readiness claims.

**Scope**: T001 only, with its named paths and learner-owned environment commands. It creates packaging, tool settings and a help-only CLI. No OCR/model processing or web application is included. **Review**: inspect the diff, predict why help needs no provider, then execute the exact setup/help/static-check commands supplied with that task. Do not run future application examples from the design now.

## Phase 1: Setup

Establish a minimal package and reviewed core environment. No extraction behavior is required.

- [x] T001 Create the minimal Python package and project instructions in `AGENTS.md`, `.gitignore`, `.python-version`, `pyproject.toml`, `uv.lock`, `src/extraction_workbench/__init__.py`, `src/extraction_workbench/cli.py`.
  - **Depends on**: None. **Requirements**: EXT-008, EXT-019, EXT-024; constitution V.
  - **Work / boundary**: Use Python 3.12, uv, package extraction_workbench and side-effect-free extract-workbench --help. Add Ruff, mypy and pytest configuration; keep provider packages out of this task. Prefer a small new package over copying docs-assistant. The learner runs environment/lock commands; do not install anything automatically.
  - **Design / alternative**: Copying the older application imports passage contracts; use a small new package.
  - **Learner verification / expected evidence**: After learner setup, run uv run --locked extract-workbench --help and the configured static checks. Expected: help succeeds without DB creation, inference or downloads. Inspect package import location and lockfile.
  - **Learning checkpoint**: Why should showing CLI help work before an OCR engine or model exists?

- [x] T002 Declare the shared runtime dependencies in `pyproject.toml`, `uv.lock`.
  - **Depends on**: T001. **Requirements**: EXT-005, EXT-008, EXT-019; plan Technical Context.
  - **Work / boundary**: Declare FastAPI, Pydantic v2, HTTPX, Jinja2, multipart, pdfplumber, pypdfium2, Pillow, ReportLab, SQLAlchemy 2 and Alembic under the reviewed lock. Keep OCR as a later explicit optional extra. The learner executes dependency resolution/sync and reports results; do not upgrade the existing model or Spec Kit.
  - **Design / alternative**: Installing every provider up front obscures core dependencies; defer OCR to its explicit gate.
  - **Learner verification / expected evidence**: Inspect resolved Python/platform compatibility, sync the reviewed lock and import the selected core libraries. Expected: a reproducible core environment; no provider readiness claim.
  - **Learning checkpoint**: What does a resolved lockfile establish, and what still needs a real adapter check?

## Phase 2: Foundational contracts and evidence

Shared prerequisites for every story. Complete all foundation tasks before the native MVP. Focused tests specified by the approved verification guide are part of each bounded task; write the rejecting cases before their validators.

- [x] T003 Define strict source, attempt, proposal and candidate contracts in `src/extraction_workbench/contracts.py`, `tests/unit/test_contracts.py`.
  - **Depends on**: T002. **Requirements**: EXT-004, EXT-007, EXT-008, EXT-009, EXT-010, EXT-012, EXT-015, EXT-017, EXT-024; SC-003, SC-004.
  - **Work / boundary**: Implement every entity/field constraint in the verbatim register below, including required nullable keys, strict types, unknown-key rejection, identities, states, evidence and complete-candidate rules. Write focused rejecting examples before the corresponding validators. Reserve derived for later; do not add approval records.
  - **Design / alternative**: Coercing invalid fields hides failures; reject them explicitly.
  - **Learner verification / expected evidence**: Run the contract tests: omitted keys, float money, non-finite/exponent values, foreign evidence shape, non-null unresolved values and incomplete complete-candidates must fail; supported missing/zero/ambiguous shapes stay distinct.
  - **Learning checkpoint**: How can a schema-valid proposal still contain the wrong extracted value?

- [x] T004 Create immutable versioned processing profiles in `src/extraction_workbench/config.py`, `configs/extract-rules.toml`, `configs/extract-model.toml`, `tests/unit/test_config.py`.
  - **Depends on**: T003. **Requirements**: EXT-002, EXT-010, EXT-011, EXT-014, EXT-016, EXT-019; SC-001, SC-004.
  - **Work / boundary**: Encode research R7 exactly, separate rules/model identities, explicit currencies/scales and number/date conventions, canonical hashes and provisioned local provider paths. Declare finite text/region/row bounds before processing; fail rather than trim. Proposed values absent from the approved design require a recorded learner decision before this task completes.
  - **Design / alternative**: Implicit defaults hide policy; freeze explicit versioned profiles.
  - **Learner verification / expected evidence**: Run invalid/missing/nonfinite-limit and inclusive-boundary tests; inspect a redacted resolved profile and hash. Expected: invalid configuration starts no processing, and either profile is identifiable without provider acquisition.
  - **Learning checkpoint**: Why does recording a context limit not prove the selected model can use it?

- [x] T005 [P] Implement immutable hashed artifacts in `src/extraction_workbench/artifacts.py`, `tests/unit/test_artifacts.py`.
  - **Depends on**: T004. **Requirements**: EXT-003, EXT-012, EXT-019, EXT-020; SC-008.
  - **Work / boundary**: Write bounded temporary files, hash and atomically rename on the same filesystem; resolve IDs through trusted locators. Reject path escape, symlinks, corruption and hash/size mismatch. Keep crash orphans unreferenced and retain artifacts pending explicit cleanup. Use the register's Artifact and SourceObject constraints.
  - **Design / alternative**: Direct final-path writes expose partial bytes; atomically rename verified files.
  - **Learner verification / expected evidence**: Run traversal/symlink/hash-mismatch and interrupted-write tests. Expected: incomplete files cannot be resolved as valid artifacts; an original's content identity survives a filename change.
  - **Learning checkpoint**: Why does atomic file rename not also commit a SQLite transaction?

- [x] T006 [P] Implement the SQLite attempt journal and baseline migration in `src/extraction_workbench/storage.py`, `alembic.ini`, `migrations/env.py`, `migrations/script.py.mako`, `migrations/versions/0001_extract_journal.py`, `tests/integration/test_storage.py`.
  - **Depends on**: T004. **Requirements**: EXT-003, EXT-004, EXT-017, EXT-019; SC-008.
  - **Work / boundary**: Create the data-model Initial persistence schema, FK enforcement per connection, uniqueness and immutable terminal transitions. Use short transactions and an artifact-service interface that tests can fake. Publish candidate manifest and succeeded together only after artifact validation; no approval/revision tables.
  - **Design / alternative**: JSONL alone complicates referential publication; use constrained DB transactions.
  - **Learner verification / expected evidence**: On a temporary DB, migrate and test FK/uniqueness violations, terminal mutation, failed candidate commit and cross-attempt links. Expected: no visible success without its valid candidate manifest.
  - **Learning checkpoint**: Which invariant needs a DB constraint rather than a UI check?

- [x] T007 Record safe stage events and version manifests in `src/extraction_workbench/tracing.py`, `tests/unit/test_tracing.py`.
  - **Depends on**: T005, T006. **Requirements**: EXT-014, EXT-019, EXT-020, EXT-023; SC-004, SC-006.
  - **Work / boundary**: Connect append-only events and artifacts to attempt/page/unit/call identities. Record applicable code, lock, OCR, model, tokenizer, prompt, schema, normalizer and dataset identities, monotonic durations and nullable usage. Preserve detailed input/output artifacts with controlled access while keeping operational logs free of raw documents, secrets and private reasoning.
  - **Design / alternative**: Raw debug dumps expose unnecessary data; keep safe linked events.
  - **Learner verification / expected evidence**: Run event ordering, redaction, failure-link and unknown-usage tests. Expected: unknown usage remains null, not zero, and a failed call still has an inspectable identity.
  - **Learning checkpoint**: Why is a missing usage counter different from zero tokens used?

- [x] T008 [P] Implement trusted evidence membership and geometry in `src/extraction_workbench/evidence.py`, `tests/unit/test_evidence.py`.
  - **Depends on**: T004. **Requirements**: EXT-007, EXT-012; SC-002.
  - **Work / boundary**: Resolve source-bound IDs/spans into raw text and canonical boxes under the register. Transform every polygon corner, retain page/CropBox/orientation/render transforms and validate inverse mappings. Accept observed unreadable regions without tokens. A model supplies no trusted coordinates.
  - **Design / alternative**: Model coordinates bypass provenance; resolve boxes from source records.
  - **Learner verification / expected evidence**: Run wrong-attempt/page/unit, malformed-span, crop, four-rotation and nonfinite/degenerate-box tests. Expected: foreign references fail even when their coordinates look plausible.
  - **Learning checkpoint**: What additional check is needed after a box passes geometry and membership validation?

- [x] T009 [P] Implement explicit host normalization in `src/extraction_workbench/normalization.py`, `tests/unit/test_normalization.py`.
  - **Depends on**: T004. **Requirements**: EXT-009, EXT-010, EXT-011; SC-003.
  - **Work / boundary**: Implement the register's domain values from trusted raw spans using Decimal strings and recorded conventions/rules. Preserve printed amounts; do not calculate totals. Missing tax, explicit zero, unsupported precision/currency and conflicting date conventions retain distinct outcomes without locale defaults.
  - **Design / alternative**: Locale guessing changes meaning; use explicit conventions and Decimal strings.
  - **Learner verification / expected evidence**: Run missing/zero/negative/comma/dot, ambiguous dates/currencies and higher-precision cases. Expected: no float path, guessed date or silent rounding; original text and rule identity survive.
  - **Learning checkpoint**: Why must an absent tax amount remain different from a printed 0.00?

- [x] T010 [P] Build independent initial development fixtures in `src/extraction_workbench/fixtures.py`, `configs/fixtures-initial.toml`, `data/manifests/extract-initial.json`, `tests/unit/test_fixtures.py`.
  - **Depends on**: T004. **Requirements**: EXT-021, EXT-022; SC-003, SC-006.
  - **Work / boundary**: Generate 12 distinct development sources and a declared ten-case smoke selection with scan, missing field, ambiguous date, wrong printed total and multi-page table coverage. Add separate controlled malformed-output fault payloads. Observable labels come from generation facts/visibility decisions, never the extraction normalizer. Keep generated binaries and labels in ignored local storage; commit public provenance only.
  - **Design / alternative**: Labels copied from extraction share bugs; use independent observable facts.
  - **Learner verification / expected evidence**: The learner generates and visually inspects all 12 sources against observable labels. Test reproducibility, distinct source hashes and derivative split membership. Expected: unreadable printed fields are not labeled with hidden latent values.
  - **Learning checkpoint**: How could sharing the extractor's normalizer with label generation hide a bug?

- [x] T011 Freeze scorer v1 before any model tuning in `src/extraction_workbench/evaluation.py`, `tests/unit/test_scoring.py`, `docs/evaluation/extract-scorer-v1.md`.
  - **Depends on**: T003, T007, T010. **Requirements**: EXT-021, EXT-022, EXT-023; SC-006.
  - **Work / boundary**: Score saved predictions separately from extraction. Use the register's row matcher verbatim, explicit matched/unmatched denominators, field/status/row/exact-document metrics, unsupported fills, slices and all-case failure records. Freeze scorer/label versions now; use fabricated saved predictions for these tests, not a tuned model.
  - **Design / alternative**: Amount-based row alignment leaks answers; freeze description/order matching.
  - **Learner verification / expected evidence**: Run wrong-value, duplicate-description, missing/extra-row, unavailable/interrupted and empty-real-provider cases. Expected: all intended cases remain counted; no correct-amount alignment or quality pass from zero real results.
  - **Learning checkpoint**: How can row matching make a weak extractor look artificially accurate?

## Phase 3: US1 — Inspect a digital quotation or invoice (P1)

Independent acceptance after prerequisites: ingest a valid native quotation/invoice, retain the original, inspect a complete source-supported proposal and reject declared boundary failures. Native straight-table inspection is the MVP; OCR/model/full-corpus acceptance remains open.

- [x] T012 [US1] Implement bounded native PDF and image observation in `src/extraction_workbench/adapters/__init__.py`, `src/extraction_workbench/adapters/pdf.py`, `tests/integration/test_pdf_adapter.py`.
  - **Depends on**: T005, T008, T009, T010, T011. **Requirements**: EXT-001, EXT-002, EXT-005, EXT-006, EXT-007, EXT-016; SC-001, SC-002.
  - **Work / boundary**: Inspect actual PDF/PNG/JPEG containers, encrypted/corrupt content, image metadata, page counts and render dimensions before large allocation. Extract native characters/words and retain raw/page geometry. Use 200 DPI and configured caps without lowering resolution silently; execution isolation is wired in T016. Before enabling native field mapping, the learner inspects at least ten native overlays (including rotation/crop and multi-page sources) from saved observations; systematic displacement blocks T015. T024 extends this gate to real OCR before those observations enter mapping.
  - **Design / alternative**: Rendering first risks allocation; preflight dimensions and recheck output.
  - **Learner verification / expected evidence**: Run native, sparse, broken-text, rotated/CropBox, corrupt/encrypted, inclusive byte/page and oversized-pixel examples. Expected: bounded observations or explicit errors; no silent page clipping. Record the native overlay decisions in T012 evidence; this does not certify scanned evidence.
  - **Learning checkpoint**: Why must dimensions be checked before rendering and again after decoding?

- [x] T013 [US1] Implement ingestion and original/document identities in `src/extraction_workbench/ingestion.py`, `tests/integration/test_ingestion.py`.
  - **Depends on**: T006, T012. **Requirements**: EXT-001, EXT-002, EXT-003, EXT-004, EXT-020; SC-001, SC-008.
  - **Work / boundary**: Stream actual bytes under limits, validate container content through T012 and persist accepted sources/documents through trusted artifact/storage services. Keep business classification separate from container acceptance. Same bytes may share a SourceObject but each accepted upload creates a document; filenames are escaped display metadata.
  - **Design / alternative**: Filename storage mixes identity and display; use content hashes plus UUIDs.
  - **Learner verification / expected evidence**: Test limit and limit+1, extension/content disagreement, malicious filename, repeated upload and persistence failure. Expected: stable source hash, distinct document IDs and preserved originals; rejected containers create no success.
  - **Learning checkpoint**: Why can two document records legitimately share one content hash?

- [x] T014 [US1] Reject separate-document bundles using observable anchors in `src/extraction_workbench/mapping.py`, `tests/unit/test_document_boundary.py`.
  - **Depends on**: T012, T013. **Requirements**: EXT-001, EXT-012, EXT-013, EXT-015; SC-001.
  - **Work / boundary**: Implement research R9 type/identity anchors and continuation relationships before candidate merge. Classify invoice/quotation with source evidence; reject separate identities as multiple_documents and unresolved identity as unclassifiable_document. Repeated page headings alone do not establish a bundle. Never auto-split.
  - **Design / alternative**: Auto-splitting bundles changes scope; reject or fail unresolved identity.
  - **Learner verification / expected evidence**: Test two-invoice bundles, mixed quotation/invoice, repeated same-document heading and uncertain identity. Expected: explicit classification evidence and failure reasons; record false positives/negatives rather than claim perfect arbitrary-document detection.
  - **Learning checkpoint**: Which source evidence distinguishes a second invoice from a repeated page heading?

- [x] T015 [US1] Implement the deterministic native field and row mapper in `src/extraction_workbench/mapping.py`, `tests/unit/test_rules_mapping.py`.
  - **Depends on**: T009, T014. **Requirements**: EXT-008, EXT-009, EXT-010, EXT-011, EXT-012, EXT-013, EXT-014, EXT-015; SC-003.
  - **Work / boundary**: Build rules proposals from complete saved observations using the strict contracts, evidence resolver and normalizer. Preserve source order, repeated legitimate rows and conflicting header values. Establish relevant coverage before missingness; unresolved row boundaries fail explicitly. Begin with native straight-table cases, preserving unsupported-case failures. Implement/test with fixed observations first; enable native mapping only after the T012 overlay gate is satisfied.
  - **Design / alternative**: Starting with the model loses the reference; implement deterministic rules first.
  - **Learner verification / expected evidence**: Run required-field, missing/zero, wrong printed total, ambiguous source and duplicate-row cases. Expected: source amounts remain unchanged and every non-null field has trusted evidence; unsupported layouts remain reported failures.
  - **Learning checkpoint**: Why should a mathematically wrong printed total still be extracted as printed?

- [x] T016 [US1] Connect the serial supervisor and native pipeline in `src/extraction_workbench/pipeline.py`, `src/extraction_workbench/worker.py`, `tests/integration/test_native_pipeline.py`.
  - **Depends on**: T007, T013, T015. **Requirements**: EXT-004, EXT-014, EXT-016, EXT-017, EXT-019; SC-004, SC-008.
  - **Work / boundary**: Acquire the shared OS lock before work, inherit its descriptor in bounded worker descendants and keep its inode. Run serial native observation and rules mapping under remaining deadlines. Preserve page diagnostics and publish a candidate only after every required page/unit succeeds. Add basic timeout and publication faults now; T030–T031 deepen failure coverage.
  - **Design / alternative**: Thread timeouts cannot stop native work; supervise owned processes.
  - **Learner verification / expected evidence**: Run a native end-to-end case, failed second page, busy owner and failed publication. Expected: no incomplete complete-candidate, no competing attempt and no thread-only claim to stop native code.
  - **Learning checkpoint**: Why must a worker retain lock ownership after abrupt supervisor death?

- [x] T017 [US1] Expose the shared services through CLI and local API in `src/extraction_workbench/cli.py`, `src/extraction_workbench/api.py`, `tests/integration/test_interfaces.py`. Approved scope additions (2026-10-19): limited lifecycle/cancellation changes in `src/extraction_workbench/pipeline.py` and `src/extraction_workbench/worker.py`, and Uvicorn declaration/resolution in `pyproject.toml` and `uv.lock`; see `docs/evidence/extract/T017.md`.
  - **Depends on**: T011, T016. **Requirements**: EXT-001, EXT-004, EXT-017, EXT-018, EXT-019, EXT-020, EXT-024; SC-005, SC-008.
  - **Work / boundary**: Implement the approved routes and doctor/fixtures/ingest/process/inspect/eval/serve commands, with an initial saved-result evaluation harness using frozen T011. Follow interfaces.md exactly: read-only doctor, 127.0.0.1, validated Host/Origin, write nonce, allowlisted IDs/profiles and responsive status polling. Return typed safe errors and correct exits; compare is added in T034.
  - **Design / alternative**: Duplicating HTTP/CLI logic drifts; share typed services.
  - **Learner verification / expected evidence**: Run API/CLI contract tests for accepted/rejected containers, status polling, invalid IDs/config, malicious origin and unavailable capabilities. Expected: HTTP success is transport only, no hidden downloads/DB init in doctor, and review/export/recover are unavailable.
  - **Learning checkpoint**: Why is a successful HTTP response insufficient to call extraction successful?

- [x] T018 [US1] Build the source/evidence proposal preview in `src/extraction_workbench/templates/index.html`, `src/extraction_workbench/templates/document.html`, `src/extraction_workbench/static/workbench.css`, `src/extraction_workbench/static/workbench.js`, `tests/integration/test_preview.py`. Approved scope additions (2026-10-19): limited HTML/assets/CSP/template-context integration in `src/extraction_workbench/api.py` and resource packaging in `pyproject.toml`; see `docs/evidence/extract/T018.md`.
  - **Depends on**: T017. **Requirements**: EXT-007, EXT-018, EXT-020, EXT-024; SC-002, SC-005.
  - **Work / boundary**: Show source beside proposed fields, selectable overlays, raw/normalized text, identities, text statuses and page errors. Provide keyboard controls, labels and loading/empty/failure states. Keep processing outside request handling and render source text inertly. Approval/correction commit/final export controls remain unavailable.
  - **Design / alternative**: A fields-only view hides provenance; show source and proposals together.
  - **Learner verification / expected evidence**: The learner checks pointer and keyboard navigation and native overlay alignment; run escaped-text and view-state checks. Expected: a field's source can be located and proposal status is explicit; these early overlays do not replace the later ten-case audit.
  - **Learning checkpoint**: How does the preview communicate the difference between extracted and approved?

- [x] T019 [US1] Record the native MVP and first deterministic baseline in `tests/integration/test_native_acceptance.py`, `docs/evaluation/extract-native-baseline.md`. Approved scope additions (2026-10-19): a separate operator driver in `src/extraction_workbench/baseline.py` and focused tests in `tests/unit/test_baseline.py`; see `docs/evidence/extract/T019.md`.
  - **Depends on**: T018. **Requirements**: EXT-001, EXT-008, EXT-012, EXT-014, EXT-018, EXT-021, EXT-023; SC-001, SC-005, SC-006.
  - **Work / boundary**: Run the native MVP on the fixed development subset. Save an initial rules report accounting for all 12 documents and ten smoke cases, including scan failures before OCR availability. Preserve per-case predictions, observations, config/code/scorer hashes, slices and trace links. Do not tune the model or declare the whole milestone complete.
  - **Design / alternative**: Deleting unsupported cases inflates results; retain every intended case.
  - **Learner verification / expected evidence**: The learner executes native acceptance and eval commands provided at this checkpoint, inspects failures and retains run IDs. Expected: reproducible digital straight-table inspection plus honest all-case baseline; no invented accuracy threshold.
  - **Learning checkpoint**: Which baseline failures are capability failures rather than wrong field predictions?

## Phase 4: US2 — Inspect scanned and mixed-page documents (P2)

Independent acceptance after US1: inspect a scan and mixed-page PDF with per-page routing, real OCR source overlays and preserved cross-page rows; missing engines fail visibly. The expanded overlay gate and rules baseline precede every model task.

- [x] T020 [US2] Add the explicitly provisioned local OCR adapter in `pyproject.toml`, `uv.lock`, `src/extraction_workbench/adapters/ocr.py`, `tests/unit/test_ocr_adapter.py`, `tests/real/test_ocr.py`. Approved addition (2026-10-20): `docs/evaluation/extract-ocr-compatibility.md`; see `docs/evidence/extract/T020.md`.
  - **Depends on**: T019. **Requirements**: EXT-005, EXT-006, EXT-016, EXT-019; SC-002, SC-004.
  - **Work / boundary**: Add a separately selected optional PaddleOCR dependency/profile path under the native ARM64/Python 3.12 candidate design. The learner installs/provisions assets and runs real_ocr compatibility checks. Tesseract TSV is an explicit separately verified alternative, never an automatic fallback. Record engine/version/model hashes; require local assets and no runtime downloads.
  - **Design / alternative**: Silent OCR fallback changes the experiment; verify an explicit selection.
  - **Learner verification / expected evidence**: Run mock transport/absence tests first, then learner-run real_ocr checks with printed text and boxes. Expected: measured compatibility or an explicit stop; mocked success and official platform support do not establish readiness.
  - **Learning checkpoint**: What evidence would justify switching the chosen OCR provider?

- [x] T021 [US2] Align OCR, EXIF and rotation evidence in `src/extraction_workbench/adapters/ocr.py`, `src/extraction_workbench/evidence.py`, `tests/integration/test_ocr_geometry.py`. Explicitly approved 2026-10-20 including `docs/evaluation/extract-ocr-geometry.md`; implemented with 60 new cases / 988 total deterministic passed, two real_ocr deselected and static checks passing. Learner actual six-case audit passed in 35.78s; mentor verified 56 file hashes and actual receipts/overlays. Learner explicitly accepted visual/implementation review on 2026-10-20; complete. See `docs/evidence/extract/T021.md`.
  - **Depends on**: T020. **Requirements**: EXT-006, EXT-007, EXT-012, EXT-016; SC-002.
  - **Work / boundary**: Normalize EXIF once, retain invertible preprocessing transforms and raw OCR polygons, transform all corners into the displayed page frame. Bound at most four cardinal trials inside one shared page deadline. Preserve low-score/empty-text observed regions as possible unreadable evidence.
  - **Design / alternative**: Discarding transforms prevents diagnosis; retain invertible geometry.
  - **Learner verification / expected evidence**: Run real/fixed-output rotation, crop, scale and EXIF overlays plus timeout trials. Expected: correct source region alignment without fabricated text or resetting the deadline on each orientation.
  - **Learning checkpoint**: Why can transforming only two polygon corners produce the wrong overlay?

- [x] T022 [US2] Route each page independently between native text and OCR in `src/extraction_workbench/routing.py`, `src/extraction_workbench/pipeline.py`, `tests/integration/test_page_routing.py`. Approved 2026-10-20 including optional processing-lock inheritance in `src/extraction_workbench/adapters/ocr.py`; explicit routed library entry implemented with 44 new / 1,032 total deterministic passed and static checks passing. Three real_ocr tests excluded; learner real mixed-page drill passed in 25.04s; all 27 file hashes and actual journal/receipts/overlays verified. Learner explicitly accepted visual/implementation review on 2026-10-20; complete. See `docs/evidence/extract/T022.md`.
  - **Depends on**: T021. **Requirements**: EXT-005, EXT-006, EXT-016, EXT-017; SC-002, SC-004.
  - **Work / boundary**: Use research R4's recorded v1 usable-native signals, retaining original native observations even when OCR is selected. Apply routing per page, not per document. Missing required OCR and no_usable_text after both methods fail visibly; a sparse valid page may route to OCR and remains measured.
  - **Design / alternative**: Document-wide routing misses mixed pages; decide per page.
  - **Learner verification / expected evidence**: Test native/scan mixed PDFs, damaged native text, sparse pages and missing OCR. Expected: per-page methods/reasons, complete source coverage and explicit page failure without a complete candidate.
  - **Learning checkpoint**: Why can a document-wide text-layer check miss a scanned second page?

- [x] T023 [P] [US2] Preserve multi-page rows and repeated headings in `src/extraction_workbench/mapping.py`, `tests/unit/test_row_continuation.py`. Explicitly approved 2026-10-20; implemented within its bounded proposal with 42 new / 1,074 total deterministic passed, three real_ocr deselected in 91.32s; Ruff/format/mypy pass. Learner explicitly accepted implementation review on 2026-10-20; complete. See `docs/evidence/extract/T023.md`.
  - **Depends on**: T019. **Requirements**: EXT-012, EXT-013, EXT-015; SC-001, SC-003.
  - **Work / boundary**: Use saved observation fixtures to distinguish repeated table headings, genuine identical items and continued rows across pages. Keep host-generated row IDs/source order and references to all contributing pages. A contradictory/unresolved boundary is a diagnostic mapping failure, never permission to drop a row.
  - **Design / alternative**: Value-based deduplication deletes legitimate rows; use source continuity.
  - **Learner verification / expected evidence**: Run continuation, duplicate-item, repeated-header and unresolved-boundary cases. Expected: correct row count/order and cross-page evidence or an explicit failure. This task can run alongside T020 using fixed observations.
  - **Learning checkpoint**: Why is deduplicating rows by description and amount unsafe?

- [x] T024 [US2] Gate mapping on the ten-overlay audit and retain the OCR rules baseline in `tests/integration/test_mixed_acceptance.py`, `docs/evaluation/extract-evidence-audit.md`, `docs/evaluation/extract-rules-baseline.md`. First audit checkpoint explicitly approved 2026-10-20 and tooling implemented: 29 new / 1,103 total deterministic passed, three real_ocr deselected in 108.78s; static checks pass. Learner collection assembly observed; mentor verified 88 file hashes, 85 exact copied members and typed/provenance/history joins. Learner accepted the ten-overlay review after screenshot guidance; separate hash-bound decisions validated. First audit checkpoint complete. OCR mapping/baseline wiring from `docs/evidence/extract/T024-baseline-proposal.md` is explicitly approved and implemented: 52 new / 1,155 total deterministic passed, three real_ocr deselected in 112.97s; static checks pass. Learner actual extraction retains all twelve failed unclassifiable_document predictions, thirteen observed pages (ten native / three OCR) and 28 successful reaped workers; mentor saved identity/artifact/journal readback verified. Learner preparation retains twelve/ten cases with verified metadata and unchanged predictions/dataset-label digests; learner dev/smoke scoring now retains all 12/10 cases with 0/12 and 0/10 exact successes, both exits 1 and no waivers; mentor report/prediction/receipt readback verified; learner explicitly accepted implementation/baseline review on 2026-10-20; T024 complete. See `docs/evidence/extract/T024.md`.
  - **Depends on**: T022, T023. **Requirements**: EXT-005, EXT-006, EXT-007, EXT-012, EXT-014, EXT-021, EXT-022, EXT-023; SC-002, SC-006.
  - **Work / boundary**: The learner inspects at least ten correct native/scanned/rotated/multi-page overlays before enabling field mapping on the new observation methods. A systematic displacement blocks mapping/model progression. Then retain the rules baseline on all fixed 12/10 cases with real OCR, saved observations and complete failure accounting before any model task starts.
  - **Design / alternative**: Displaced boxes contaminate mapping; stop at the overlay gate.
  - **Learner verification / expected evidence**: Run real OCR and mixed-page acceptance checks, record each overlay decision, frozen observation IDs and rules run IDs. Expected: overlay membership/alignment gate satisfied and a retained baseline; missing provider or displacement leaves this gate open.
  - **Learning checkpoint**: Why should model tuning wait until both evidence alignment and the rules baseline are recorded?

## Phase 5: US3 — Distinguish uncertainty from a usable value (P2)

Independent acceptance after US2: controlled missing/zero/unreadable/ambiguous examples preserve source semantics, and bounded model mapping rejects invalid references/output without invented values. Uncertainty contracts begin in foundation; this phase verifies them with the model.

- [x] T025 [US3] Freeze complete mapping units and compact provider schemas in `src/extraction_workbench/mapping.py`, `src/extraction_workbench/provider_contracts.py`, `src/extraction_workbench/prompts/extract-v1.jinja`, `src/extraction_workbench/prompts/repair-v1.jinja`, `tests/unit/test_mapping_units.py`. Concrete scope in `docs/evidence/extract/T025.md` explicitly approved on 2026-10-20, including `pyproject.toml` prompt resources and delegated deterministic checks. Implemented with 74 focused / 1,229 total deterministic passes, three real_ocr deselected in 115.18s, static and offline resource checks passing. No real model/tokenizer/provider execution; learner explicitly accepted implementation review on 2026-10-20, T025 complete.
  - **Depends on**: T024. **Requirements**: EXT-009, EXT-012, EXT-013, EXT-014, EXT-015, EXT-016; SC-003, SC-004.
  - **Work / boundary**: Implement the verbatim unit/merge contract: every observed region/token has one primary coverage assignment, bounded predeclared header/table/totals units with adjacent context, expected roles and source hashes. Provider schema proposes statuses/spans only. Never clip source or resplit after failure; indivisible over-budget units fail. Freeze initial and repair templates.
  - **Design / alternative**: Whole-document calls or clipping lose coverage; freeze complete bounded units.
  - **Learner verification / expected evidence**: Run coverage, ordering, overlong-unit, extra/unknown-field and source-universe tests before inference. Expected: complete auditable manifests and no authoritative model coordinates, normalized facts or fixture IDs.
  - **Learning checkpoint**: How does predeclaring units make the two-call cap meaningful?

- [x] T026 [US3] Verify the local model transport and new schema budget in `src/extraction_workbench/adapters/ollama.py`, `tests/unit/test_model_transport.py`, `tests/real/test_model.py`, `docs/evaluation/extract-model-compatibility.md`. Evidence/scopes in `docs/evidence/extract/T026.md`. Learner provisioning/identity observed; actual v1 failed wrong spans and offsets-v2 failed unknown handles. Both runs are preserved. Learner separately approved quotes-v3 design/contract extension; canonical design amended before strict raw quote schemas, full handle enums, unique exact host anchoring and raw/proposal trace implementation. Default/old templates, host span parser/schemas, model/profile/fixtures/literals/budgets/lock/application wiring unchanged. 49 new / 1,359 total deterministic passes, four real-provider exclusions in 114.85s; 204 focused and static checks pass. Learner actual v3 passed anchoring/header but failed overinclusive table descriptions after five requests; ten-member readback verified, seven helpers reaped and later probes unexecuted. All three failures preserved. Learner explicitly approved the separate labelled-table source control; explicit revision/source manifest and regenerated-unit proof checks are implemented, with original sources/literals/templates/schema/limits preserved. 14 new / 1,373 total deterministic passes, four real-provider exclusions in 120.74s; 218 focused and static checks pass. Learner labelled-v2/quotes-v3 actual control passed in 33.67s; mentor verified 15 members, exact literals/source identities, matching counts, limits, repair and ten reaped helpers. Backend compute stop unconfirmed. Earlier unlabelled failure preserved; labelled proof cannot certify it. Learner explicitly accepted final implementation/result review on 2026-10-21 as Approve T026; T026 complete within the labelled diagnostic limits. T027 unapproved.
  - **Depends on**: T025. **Requirements**: EXT-014, EXT-016, EXT-019, EXT-020; SC-004.
  - **Work / boundary**: Implement loopback-only no-redirect/no-proxy transport, local model/tokenizer/template identity checks, full rendered-prompt counting, verified overhead, 4096 context/1024 output reserve and bounded response bytes/time. Reuse patterns, not the earlier passage schema or compatibility verdict. The learner runs fresh real_model probes; incompatibility stops progression rather than increasing budgets silently.
  - **Design / alternative**: Historical probes certify another schema; measure new compatibility.
  - **Learner verification / expected evidence**: Test refusal/timeout/truncated/oversized responses and context-limit/limit+1, then run real compact-schema and repair probes. Expected: new recorded compatibility result with hashes/termination/usage or model_incompatible; unknown usage stays unknown.
  - **Learning checkpoint**: Why is the earlier model's 4096/512 passage test insufficient for this 4096/1024 schema?

- [x] T027 [US3] Map with one eligible shape repair and trusted host merge in `src/extraction_workbench/mapping.py`, `src/extraction_workbench/pipeline.py`, `tests/integration/test_model_mapping.py`. Learner approved the next named T027 task on 2026-10-21. Concrete allowed/protected scope and observations are in `docs/evidence/extract/T027.md`. Explicit library stage on complete saved observations and declarations; no automatic planner/public wiring or real provider execution. Tooling verified: 32 new integration cases; 1,405 total deterministic passes, four real-provider exclusions in 132.35s; Ruff/format56/mypy24 pass. Prior four model proof packs unchanged. Exact remaining deadline and shape-only repair, trusted normalization/conflict/row merge and transactional complete publication tested with simulated providers/disposable journals. Actual corpus mapping and parent-death helper lock inheritance remain unverified; T030/T031 drills later. Learner explicitly accepted final implementation review on 2026-10-21 as Approve T027; T027 complete within these stated limits.
  - **Depends on**: T026. **Requirements**: EXT-008, EXT-009, EXT-012, EXT-013, EXT-014, EXT-015, EXT-016, EXT-017, EXT-019; SC-003, SC-004.
  - **Work / boundary**: Connect compact model calls to evidence/normalization contracts. Permit only initial call plus one eligible syntax/schema repair on the same frozen unit/universe and remaining deadline. Unknown evidence, truncation, timeout, semantic disagreement or coverage failure gets no semantic-repair call. Merge only complete units; conflicting occurrences stay ambiguous.
  - **Design / alternative**: Semantic retries exceed scope and hide errors; allow shape repair only.
  - **Learner verification / expected evidence**: Run controlled malformed/repair success/repair failure, foreign spans, semantic wrong-span, conflicting fields and partial-unit cases. Expected: <=2 calls per unit, preserved call artifacts and no invented/dropped fields; wrong but valid spans remain measurable failures.
  - **Learning checkpoint**: Which failure is eligible for shape repair, and which requires reporting the failed extraction?

- [x] T028 [P] [US3] Harden uncertain-value normalization independently of the provider in `src/extraction_workbench/normalization.py`, `tests/unit/test_uncertainty.py`. Learner approved the next named task on 2026-10-21; concrete scope in `docs/evidence/extract/T028.md`. New fixed resolver/span cases reproduced seven currency-context source/provenance mismatches; extracted contexts now reproduce trusted normalization. Grammar/scales and original tests remain unchanged. 43 new / 113 normalization and 32 model-mapping focused checks pass. Broad run: 1,447 passed, four real-provider exclusions and one unchanged helper os.killpg PermissionError; isolated unchanged helper rerun passed. 1,448 passing observations across runs; no single green full run claimed. Ruff/format57/mypy24 pass. Four actual proof packs and protected files unchanged; learner explicitly accepted final implementation review on 2026-10-21 as Approve T028; T028 complete within these recorded limits.
  - **Depends on**: T025. **Requirements**: EXT-009, EXT-010, EXT-011, EXT-015, EXT-022; SC-003.
  - **Work / boundary**: Extend focused cases for unreadable regions, conflicting printed occurrences, punctuation, unsupported precision, unresolved scales and ambiguous dates/currency. Preserve both sources of ambiguity, source text and rule identity. No latent label data or model assertion can turn uncertainty into a value. Use fixed spans so this can run alongside T026.
  - **Design / alternative**: Hidden latent fills invent observations; preserve unresolved fields.
  - **Learner verification / expected evidence**: Run the specified uncertainty cases with missing/zero comparisons. Expected: unsupported facts remain null with evidence/findings, without calculating totals or changing gold expectations.
  - **Learning checkpoint**: Why can an unreadable field have evidence even when it has no recognized token?

- [x] T029 [US3] Verify uncertainty and model behavior on fixed observations in `tests/integration/test_uncertainty_acceptance.py`, `docs/evaluation/extract-model-development.md`. Evaluation approved on 2026-10-21; evidence in `docs/evidence/extract/T029.md`. New preflight/simulated controls verified: 16 new / 161 relevant passes; Ruff/format58/mypy24 pass. All twelve actual frozen cases reject before model mapping; no model request or quality metric. Existing source/old tests and all historical proofs/baseline unchanged. Learner subsequently approved that prerequisite extension: additive same-line policy and source-plan/catalog/run tooling implemented after design amendment; 47 additional cases / 1,511 total deterministic passes, four real-provider exclusions in149.36s; Ruff/format61/mypy25 pass. Actual v2 replay remains12 rejections due to vertically stacked label/value plus distant heading; v3 correction subsequently approved and implemented;9/12 eligible in read-only replay, three OCR cases retained as failures. Learner catalog generation observed:46 member hashes and twelve/thirteen case/page joins verified. Mentor editable source-only draft validates39 units/24 row groups/472 primary regions. Vertical-v3 approval observed;16 new boundary cases plus one manifest parameter/152 focused passes and static checks pass. Broad run1,527 passed/four real-provider exclusions plus one unchanged helper killpg PermissionError; exact rerun passed in2.97s. No single green full run is claimed for this checkpoint. New draft selects v3 with identical source groups; Learner prepared-pack generation observed and46 members/exact plan/twelve source snapshots/recomputed preflight verified; mentor source-group visual review of all13 pages/all24 item groups is accepted under explicit learner delegation on2026-10-21, bound to prepared READY cb6c567e0a9eaca9872a02d78b7a7a7d32d4c994d4b123677f24be3a2d9780ee and plan81ce8f782b02574d6264f739452069eedca3e708251968ae16967b4401cf4d11. No group changes or model calls. Learner actual evaluation execution observed: READY9f36793b0926248f0af4e0f0875f7b2a15ffd0f8143fd0c3ef049ab96b671dfa;41 members/136 artifacts/12 prediction-journal joins/13 unchanged rebound pages verified. Seven mechanically accepted proposals retain semantic vendor errors; dev-005 invalid_evidence, dev-009 incomplete_source_coverage and three non-invoked OCR boundary failures retained. All26 calls are initial; generation helpers reaped. No tuning or formal scoring. Learner explicitly accepted final review on2026-10-21 with Approve T029; T029 complete with all observed errors and unscored quality preserved. Independent understanding unassessed. See `docs/evidence/extract/T029-prerequisites-proposal.md`.
  - **Depends on**: T027, T028. **Requirements**: EXT-009, EXT-012, EXT-014, EXT-015, EXT-021, EXT-023; SC-003, SC-004, SC-006.
  - **Work / boundary**: Run real model and clearly labeled simulated faults against the same frozen observations used by T024. Preserve semantic errors and input/output identities. Confirm relevant complete coverage before missingness and disagreement handling. Do not alter labels, scorer or thresholds; this is observation and verification, not an unbounded tuning session.
  - **Design / alternative**: Tuning during comparison changes the experiment; freeze inputs and retain errors.
  - **Learner verification / expected evidence**: The learner runs focused real_model/uncertainty checks and inspects missing/zero/ambiguous and wrong-span cases. Expected: measured per-case outcomes and no simulated pass represented as real model quality.
  - **Learning checkpoint**: How do you distinguish a correct schema repair from a semantically correct extraction?

## Phase 6: US4 — Understand failures and retry deliberately (P2)

Independent acceptance after US3: controlled failures show their bound/stage, interruption preserves history, explicit retry creates a distinct attempt and source instructions remain inert. Earlier stories already provide basic failures; this phase deepens process/crash/security evidence.

- [x] T030 [US4] Verify hard deadlines and native worker cleanup in `src/extraction_workbench/worker.py`, `src/extraction_workbench/pipeline.py`, `tests/integration/test_worker_deadlines.py`. Concrete scope in `docs/evidence/extract/T030.md` approved by learner on2026-10-21. Worker/pipeline fixes and21 new cases implemented:118 focused lifecycle checks pass/one real-provider exclusion; Ruff/format62/mypy25 pass. Broad deterministic run1,548 passed/four real-provider exclusions plus one unchanged model-helper killpg PermissionError in158.15s; exact unchanged isolated rerun passed in0.49s. These are1,549 passing observations across runs, not one green full run. Learner explicitly accepted final implementation review on2026-10-21; T030 complete with the broad-run limitation preserved. Independent explanation unassessed.
  - **Depends on**: T029. **Requirements**: EXT-014, EXT-016, EXT-017, EXT-019; SC-004.
  - **Work / boundary**: Exercise hung native workers, descendant process groups, remaining-attempt propagation, shared page orientation budget and cancellation. Terminate/reap owned worker groups; keep the independent Ollama service running and record that closed IO does not prove remote backend compute stopped. Expose the actual bound/stage that failed.
  - **Design / alternative**: Coroutine cancellation may leave native work running; reap owned groups.
  - **Learner verification / expected evidence**: Run controlled hangs, page/call/attempt limits and cancellation. Expected: bounded local worker lifetime, retained diagnostic outcomes and no incomplete candidate; no misleading hard GPU-time guarantee.
  - **Learning checkpoint**: Why does timing out an await not necessarily stop native code?

- [x] T031 [US4] Verify interrupted ownership, manual retries and publication crashes in `src/extraction_workbench/storage.py`, `src/extraction_workbench/worker.py`, `src/extraction_workbench/pipeline.py`, `tests/integration/test_attempt_faults.py`. Concrete scope including model-helper ownership addition in `docs/evidence/extract/T031.md` explicitly approved on2026-10-21. Three source files changed for validated host-only lock_fd inheritance and stage forwarding;18 new/207 focused cases and Ruff/format63/mypy25 pass. Storage/artifact/old tests unchanged. Full deterministic regression1,567 passed/four real-provider exclusions in177.79s, plus207 focused and Ruff/format63/mypy25 passes. Learner interruption drill7 passes14.08s/11 deselected and fresh actual labelled proof1 pass35.98s observed; mentor verified saved ownership/crash journals,77 artifact hashes and all15 proof members/current identity. Learner explicitly accepted final implementation review as Approve T031 on2026-10-21; T031 complete within the recorded limits.
  - **Depends on**: T030. **Requirements**: EXT-003, EXT-004, EXT-017, EXT-019, EXT-024; SC-008.
  - **Work / boundary**: Test abrupt parent death with live lock-inheriting workers, competing supervisors and crashes between file rename/DB publication. Only acquired ownership permits marking unfinished prior attempts interrupted. Manual retry creates a new linked attempt for the same document; retain originals/history and never replay automatically or unlink the lock inode.
  - **Design / alternative**: Startup replay can race surviving workers; acquire inherited-lock ownership first.
  - **Learner verification / expected evidence**: The learner runs the controlled interruption drill using disposable data. Expected: busy while any worker owns the lock, no candidate from orphan files and a distinct retry preserving prior evidence. No approval/recovery feature is introduced.
  - **Learning checkpoint**: Why must startup acquire ownership before declaring old work interrupted?

- [x] T032 [P] [US4] Verify inert source content and local browser boundaries in `src/extraction_workbench/api.py`, `src/extraction_workbench/templates/document.html`, `src/extraction_workbench/static/workbench.js`, `tests/integration/test_local_security.py`. Concrete proposal in `docs/evidence/extract/T032.md` explicitly approved on2026-10-21.50 new controlled cases and narrow document-alert/Start-Retry focus fix implemented;63 focused and static checks pass. Mentor synthetic browser/readback verified; final full regression1,617 passed/four real-provider exclusions186.02s. Learner explicitly delegated final keyboard/visual verification and accepted closure on2026-10-21; mentor live review and saved readback passed. T032 complete; independent explanation unassessed.
  - **Depends on**: T029. **Requirements**: EXT-018, EXT-020, EXT-024; SC-005, SC-008.
  - **Work / boundary**: Exercise embedded scripts/links, prompt-like source instructions, ID/path traversal, Host/Origin/nonce writes and safely displayed provider errors. Keep identity-only document access and inert escaped output. No user/model input chooses runtime provider URLs or grants approval.
  - **Design / alternative**: Trusted source markup grants browser authority; display inert escaped text.
  - **Learner verification / expected evidence**: Run controlled injection/display and cross-origin cases; the learner checks keyboard failure presentation. Expected: source instructions remain data, no automatic link/code execution and no secret/raw-document leakage into operational logs.
  - **Learning checkpoint**: What authority does a document sentence saying approve this invoice have?

- [x] T033 [P] [US4] Complete CLI capability and failure semantics in `src/extraction_workbench/cli.py`, `tests/integration/test_cli_outcomes.py`. Concrete scope explicitly approved on2026-10-21.32 new controlled cases and narrow CLI prerequisite checks/stale help correction implemented;87 focused passes and Ruff/format65/mypy25 pass. Full regression1,649 passed/four real-provider exclusions207.87s; learner15-case saved outcome drill and mentor35-member/21-artifact/current-identity/journal readback verified. Learner explicitly accepted final implementation review as Approve T033 on2026-10-21; T033 complete within recorded limits. See `docs/evidence/extract/T033.md`.
  - **Depends on**: T029. **Requirements**: EXT-015, EXT-016, EXT-017, EXT-019, EXT-024; SC-004, SC-008.
  - **Work / boundary**: Cover the interfaces.md exits 0/1/2/3/4/130, safe error envelopes, read-only doctor, explicit required capability checks, busy behavior and proposal-only inspection. No silent fallback, occupied-port takeover, queue, acquisition or final export. This can run alongside T032 because writable files differ.
  - **Design / alternative**: Generic success codes hide failures; use the declared exit semantics.
  - **Learner verification / expected evidence**: Run success/reject/config/unavailable/busy/cancel scenarios and unsupported review/export/recover commands. Expected: operation completion never claims field accuracy and no processing begins on usage/config errors.
  - **Learning checkpoint**: Why can an evaluation command exit 0 while its report contains wrong fields?

## Phase 7: US5 — Inspect a reproducible extraction baseline (P3)

Independent acceptance after US4: compare unchanged 12/10 runs with full denominators, then account for 120 sources and the 80/40 family split without exposing protected labels. The shared scorer and first baseline deliberately occur earlier to prevent tuning before baseline capture.

- [x] T034 [US5] Build retained evaluation reports and compatible comparisons in `src/extraction_workbench/evaluation.py`, `src/extraction_workbench/cli.py`, `tests/integration/test_evaluation_reports.py`. Explicitly approved; additive implementation has39 new/86 scorer-report focused passes and static checks. Restricted regression1,686 passes/six exclusions; narrow CLI assertion exception approved and both targeted cases pass; learner nine-command synthetic drill and mentor93-member/current-identity readback verified; learner accepted final review on2026-10-22, T034 complete; see `docs/evidence/extract/T034.md`.
  - **Depends on**: T031, T032, T033. **Requirements**: EXT-014, EXT-019, EXT-021, EXT-022, EXT-023; SC-006.
  - **Work / boundary**: Extend the existing frozen scorer with retained run artifacts, all-case field/status/row/exact-document reports, unsupported fills, native/scan/layout slices, resources/known usage and trace links. Implement compare per interfaces.md with compatibility explanations. Preserve scorer v1 and protected labels; extraction accepts no label directory.
  - **Design / alternative**: Changing the matcher invalidates comparison; retain frozen scorer v1.
  - **Learner verification / expected evidence**: Test mixed success/failure/unavailable/interrupted reports and incompatible runs. Expected: explicit denominators, stable matcher behavior and no erased cases or synthetic-only quality claim.
  - **Learning checkpoint**: Which identities must match before comparing two quality reports fairly?

- [x] T035 [US5] Compare rules and model on the unchanged initial subset in `docs/evaluation/extract-initial-comparison.md`, `tests/integration/test_baseline_accounting.py`. Explicitly approved; support/guide implemented with36 new/124 focused passes and static checks. Source-only preflight verified; learner preparation/metadata readback verified; four learner reports and mentor readback/source diagnosis verified; both learner comparisons and mentor complete-delta readback verified; learner accepted final review on2026-10-22, T035 complete. See `docs/evidence/extract/T035.md`.
  - **Depends on**: T024, T029, T034. **Requirements**: EXT-014, EXT-021, EXT-022, EXT-023; SC-006.
  - **Work / boundary**: Use the fixed 12 development documents, ten smoke cases and frozen observations to compare saved rules/model runs with T034. Retain failures, simulated/real labels, unsupported fills and exact denominators. Inspect disagreements without silently changing labels/scorer/config or inventing a passing target.
  - **Design / alternative**: Different observations confound mapper effects; reuse saved observations.
  - **Learner verification / expected evidence**: The learner runs eval/compare, records IDs and explains one field and one row error from source evidence. Expected: complete reproducible comparison, not an assumed model improvement.
  - **Learning checkpoint**: What would distinguish model improvement from an easier dataset or changed scorer?

- [ ] T036 [US5] Expand the development corpus and verify protected split preparation in new `src/extraction_workbench/corpus.py`, `configs/fixtures-full-dev.toml`, `data/manifests/extract-full.json`, `tests/unit/test_corpus_manifest.py`, `docs/evaluation/extract-split-audit.md`. Approved proposal and current evidence in `docs/evidence/extract/T036.md`; separate tooling/configuration/tests/guide implemented with76 new/94 focused passes and static69/26 checks. Learner80-source/85-page generation and mentor332-file hash/lineage readback verified. Delegated mentor85-page source/overlay review accepted with learner approval. Independent label audit and restricted40-source preparation/boundary evidence remain pending; no measured full manifest published. Initial generator/reference/tests unchanged.
  - **Depends on**: T035. **Requirements**: EXT-021, EXT-022; SC-007.
  - **Work / boundary**: Expand development families A–D to 80 distinct source records, ten digital/ten scan-like per family, retaining the initial records/labels and baseline version. Supply a generic generator and public layout-independent schema for a separately restricted learner context to prepare 40 held-out E/F sources with independent layout definitions. The ordinary agent must not view protected templates/labels or seek their actual path. Record only permitted public provenance/count/hash/split attestations here.
  - **Design / alternative**: Another readable label directory is no isolation; use a restricted learner context.
  - **Learner verification / expected evidence**: The learner runs full dev generation/visual audit and separately verifies protected preparation/access controls. Test 120 unique sources/six families/80–40 counts,10+10 per family and derivative co-location from permitted manifests. Expected: SC-007 stays open until actual protected preparation is evidenced; directory placement/.gitignore alone does not prove isolation.
  - **Learning checkpoint**: How can you verify split membership without exposing held-out values or layouts to tuning?

- [x] T037 [US5] Audit semantic support and measured full-development results in `docs/evaluation/extract-development-audit.md`, `tests/integration/test_development_accounting.py`. Development-only implementation and local commit explicitly approved by learner “Approve T037 and commit” on2026-10-22 following the earlier automatic-review rejection; bounded design/allowed files/verification in `docs/evidence/extract/T037.md`. Standalone native/routed runner, separate frozen projection/scoring and source-semantic audit tooling implemented with43 new/259 focused passes and static70/26 checks; learner actual native80 batch/readback verified:80 failed predictions (40 unclassifiable_document/40 no_usable_text), zero candidates; learner dev/smoke reports/readback verified:exact0/80 and0/10, no waivers; zero-field source audit verified; learner explicitly accepted final review on2026-10-22, completing T037 within development-only measurement scope. No account/system setup or held-out work; no T036/SC-007 completion claim.
  - **Depends on**: T036 accepted80-source development/source-overlay checkpoint. On2026-10-22 learner declined account/system setup and instructed continuing development; protected40/access and independent-label gates stay deferred/unmet and do not block this development-only task. **Requirements**: EXT-007, EXT-012, EXT-016, EXT-021, EXT-022, EXT-023; SC-002, SC-006; SC-007 remains unmet.
  - **Work / boundary**: Evaluate all permitted 80 development sources, preserve 12/10 baseline lineage and controlled-fault outcomes, and audit semantic evidence support separately from mechanical membership. Record actual failures/resource bounds and limitations of development-only results. Protected release grading remains a later learner-run gate; optional MLflow is never required infrastructure or a replacement for local reports.
  - **Design / alternative**: Geometry alone misses wrong meaning; inspect semantic evidence support.
  - **Learner verification / expected evidence**: The learner runs dev reports and source audits, explains denominator/slice/overlay findings and records protected-boundary limitations. Expected: reproducible measured evidence without accuracy promises or held-out tuning. Keep proposed thresholds separate for later review.
  - **Learning checkpoint**: Why is a good development score insufficient to claim independent held-out performance?

## Phase 8: Polish and milestone evidence

Verify the finished scope, documented workflow and learner evidence. No automatic push, merge, publication, release or progression to Validate/Review/Evolve.

- [x] T038 [P] **Withdrawn by user on 2026-10-22; workflow deleted.** Historical task: add deterministic CI checks in `.github/workflows/checks.yml`, `pyproject.toml`. Learner approved on2026-10-22 after T037 closure. Concrete design/allowed paths/verification in `docs/evidence/extract/T038.md`; workflow implemented with existing strict provider markers preserved;1840 full-run passes plus three sandbox-permitted fixture passes and static checks verified; no single green full run claimed; learner explicitly accepted final review on2026-10-22, completing T038. Hosted execution unmeasured; no push/dispatch.
  - **Depends on**: T037. **Requirements**: EXT-008, EXT-012, EXT-015, EXT-019, EXT-023; constitution IV–V.
  - **Work / boundary**: Create the new workflow using the reviewed lock, static checks and deterministic unit/mock integration suites. Register real_ocr/real_model markers; default CI excludes provider assets/inference and protected material. Keep real-adapter evidence explicitly separate; no inherited CI claim or automatic dependency/model downloads beyond the declared core environment setup.
  - **Design / alternative**: Real-provider CI depends on local assets; separate deterministic CI from provider gates.
  - **Learner verification / expected evidence**: Run the same deterministic checks locally through the learner and inspect the workflow configuration. Expected: repeatable contract/fault checks; skipped real-provider checks remain unverified rather than passed.
  - **Learning checkpoint**: Which important extraction risks remain after deterministic CI passes?

- [x] T039 [P] Publish the implemented local operator guide in `README.md`, `specs/001-extract-documents/quickstart.md`, `docs/extract-runbook.md`. Learner approved on2026-10-22. Concrete bounded scope/verification in `docs/evidence/extract/T039.md`; documentation implemented,12 shell blocks/two Python blocks/26 links verified and temporary synthetic command rehearsal passed after correcting absolute artifact-root initialization. Learner15-case walkthrough/saved hash-journal readback and mentor exact native inspection verified; learner explicitly accepted final guide review on2026-10-22, completing T039; no source/test/profile/lock changes.
  - **Depends on**: T037. **Requirements**: EXT-016, EXT-018, EXT-019, EXT-020, EXT-024; SC-005, SC-008.
  - **Work / boundary**: Document only verified commands, installation/provisioning prerequisites, local start/status/inspect flows, manual retry/interruption outcomes and troubleshooting. Replace future-command notices only where implementation/evidence justifies it. Label proposals, unsupported scope, provider readiness and held-out limitations. This task can run alongside T038.
  - **Design / alternative**: Planned commands mislead operators; document verified behavior.
  - **Learner verification / expected evidence**: The learner follows a clean documented path with synthetic data and checks the named run IDs/examples. Expected: usable terminal commands and explicit prerequisites, with no final export, approval or automatic recovery claim.
  - **Learning checkpoint**: Which evidence makes a command eligible to move from future to verified documentation?

- [ ] T040 Complete the Extract evidence review and learner teach-back in `docs/evaluation/extract-milestone-review.md`, `learning/progress.md`, `learning/skills.csv`, `learning/decisions.md`, `learning/interview-stories.md`, `learning/content-notes.md`. Learner approved review scope and subsequently accepted the open-gap report on2026-10-22; bounded scope/verification in `docs/evidence/extract/T040.md`. Read-only report reconciles all24 requirements/eight criteria and preserves measured failures, scope and independent-learning gaps.694 known pack members/six report packs/current saved model proof verified; current audited OCR gate rejects only the changed lock as stale. T036/SC-007 and required learner/gate evidence remain unmet, so T040 stays open; no new inference/regression or milestone acceptance.
  - **Depends on**: T038, T039. **Requirements**: EXT-001, EXT-004, EXT-012, EXT-016, EXT-019, EXT-021, EXT-022, EXT-023, EXT-024; SC-001, SC-002, SC-003, SC-004, SC-005, SC-006, SC-007, SC-008.
  - **Work / boundary**: Collect the required relevant regression, real-provider, overlay, failure, retry, baseline and corpus gates without rerunning unrelated checks. Reconcile every acceptance criterion with retained evidence and unresolved gaps. Record what the learner explains independently versus agent-assisted work. Keep approval of a milestone separate from commits, publishing or release; do not mark complete with a missing provider/corpus gate.
  - **Design / alternative**: Generated explanations do not show mastery; record independent teach-back and gaps.
  - **Learner verification / expected evidence**: The learner runs the agreed final checks and explains missing versus zero, semantic versus geometric evidence, complete versus approved, bounded repair, retained retry and evaluation separation. Expected: evidence-backed acceptance or an explicit open-gap list; no automatic push/merge/release.
  - **Learning checkpoint**: Which design decision can you now explain and defend without relying on generated wording?

## Dependencies and delivery order

```mermaid
flowchart LR
  Setup["Setup T001–T002"] --> Shared["Foundation T003–T011"]
  Shared --> Native["US1 T012–T019: native MVP + baseline"]
  Native --> OCR["US2 T020–T024: OCR + overlay gate + rules baseline"]
  OCR --> Model["US3 T025–T029: bounded model / uncertainty"]
  Model --> Faults["US4 T030–T033: failure / retry evidence"]
  Faults --> Eval["US5 T034–T037: reports + corpus audit"]
  Eval --> Finish["T038–T040: CI / docs / acceptance"]
```

Task-level dependencies above are authoritative within each phase; phase barriers also apply. Learner-directed2026-10-22 exception: T037 development-only measurement may proceed from T036 accepted80-source/source-overlay checkpoint while protected40/access/independent-label gates remain deferred/unmet; SC-007/full milestone stay open. No account/system setup is requested. No backward dependency exists. T011 supplies the scorer, T019 saves the first all-case rules report and T024 freezes the real-OCR observation baseline **before** T025–T029. T034 adds comparison/reporting without changing the scorer. T036 cannot close SC-007 on a development-only or unprotected corpus.

## Parallel opportunities by story

- Foundation: after T004, T005/T006 and T008/T009/T010 have distinct writable source/test paths; wait for all foundation work before US1. T007 requires T005+T006; T011 requires T007+T010.
- US1: keep its critical path serial; source identity, boundary classification, mapping and publication feed one another. Do not parallelize edits to mapping.py.
- US2: after T019, T023's fixed-observation row tests/mapping can proceed alongside T020–T021's OCR adapter work; T024 waits for both paths.
- US3: after T025, T028's normalizer cases can proceed alongside T026's transport/probe work; T029 waits for T027+T028. Real provider execution remains learner-owned.
- US4: after T029, T032's browser/security files and T033's CLI files are independent; they may overlap T030–T031's worker/storage work. All four complete before US5.
- US5: preserve the comparison → expansion → audit sequence. Do not parallelize label generation with extractor tuning or expose protected layout definitions.
- Polish: after T037, T038's CI and T039's operator documentation have distinct writable paths; T040 waits for both.

## Implementation strategy and stop conditions

1. Review this task draft and consistency findings; approve **T001 only** before any code or setup execution.
2. Build foundation in bounded slices. Freeze independent labels and scorer; inspect native geometry before enabling native mapping.
3. Deliver US1 as the narrow native straight-table MVP. Count unsupported/scan cases as failures rather than deleting them.
4. Add real OCR and extend the ten-overlay audit before mapping those observations. Retain the deterministic baseline before model work.
5. Verify new model compatibility under the approved output reserve; an incompatible schema/provider blocks model tasks. Do not import a historical readiness verdict or silently grow budgets.
6. Complete uncertainty/fault/security checks, compare fixed inputs, then expand the corpus through the separately bounded protected preparation gate.
7. Close only with actual evidence for every SC-001–008. A failed/unavailable provider, unsupported case or missing corpus gate stays visible. Keep the next milestone and any release as separate approvals.

## Inventory and traceability

40 tasks: Setup 2; Foundation 9; US1 8; US2 5; US3 5; US4 4; US5 4; Polish 3. All tasks specify writable paths, dependencies, requirements, verification outcomes and a learning checkpoint. The common scope/evidence contract applies to each.

| Requirement | Principal task coverage |
| --- | --- |
| EXT-001 | T012, T013, T014, T019 |
| EXT-002 | T004, T012, T013 |
| EXT-003 | T005, T006, T013, T031 |
| EXT-004 | T003, T006, T013, T016, T031 |
| EXT-005 | T012, T020, T022, T024 |
| EXT-006 | T012, T020, T021, T022 |
| EXT-007 | T003, T008, T012, T021, T024 |
| EXT-008 | T003, T015, T027 |
| EXT-009 | T003, T009, T015, T028, T029 |
| EXT-010 | T003, T009, T015, T028 |
| EXT-011 | T004, T009, T015, T028 |
| EXT-012 | T008, T014, T015, T021, T025, T027, T037 |
| EXT-013 | T014, T015, T023, T025, T027 |
| EXT-014 | T007, T011, T015, T019, T024, T025, T026, T027, T035 |
| EXT-015 | T003, T014, T015, T025, T027, T028, T033 |
| EXT-016 | T004, T012, T016, T020, T021, T022, T025, T026, T027, T030 |
| EXT-017 | T003, T006, T016, T017, T022, T027, T031 |
| EXT-018 | T017, T018, T032, T039 |
| EXT-019 | T001, T002, T006, T007, T016, T026, T030, T031, T034 |
| EXT-020 | T005, T007, T013, T017, T018, T026, T032 |
| EXT-021 | T010, T011, T019, T024, T034, T035, T036, T037 |
| EXT-022 | T010, T011, T024, T028, T034, T035, T036, T037 |
| EXT-023 | T007, T011, T019, T024, T029, T034, T035, T037 |
| EXT-024 | T001, T003, T017, T018, T031, T032, T033, T039, T040 |
| SC-001 | T004, T012, T013, T014, T019, T040 |
| SC-002 | T008, T012, T018, T021, T024, T037, T040 |
| SC-003 | T003, T009, T010, T015, T023, T028, T029, T040 |
| SC-004 | T003, T004, T016, T020, T022, T025, T026, T027, T029, T030, T033, T040 |
| SC-005 | T017, T018, T019, T032, T039, T040 |
| SC-006 | T010, T011, T019, T024, T029, T034, T035, T037, T040 |
| SC-007 | T036, T037, T040 |
| SC-008 | T005, T006, T013, T016, T017, T031, T032, T033, T039, T040 |

## Verbatim constraint register

The following is a verbatim snapshot of the approved [data-model.md](data-model.md), incorporated into every relevant task above to keep field constraints out of implementation-time discretion. It is a review aid, not an independent schema authority: any later approved change must update the source and regenerate this snapshot together. T003 owns shape/identity constraints; T004 policy bounds; T005–T006 artifact/persistence constraints; T008–T009 evidence/domain constraints; T011 scoring; T015/T023/T025/T027 mapping/merge; T016/T030/T031 execution transitions.

<details>
<summary>Exact field, entity, geometry, state and evaluation constraints</summary>

>
> ## Contract conventions
>
> Use extraction-owned strict Pydantic records with unknown keys rejected. JSON boundaries explicitly
> validate strings, booleans, integers and nullable values; do not rely on automatic coercion to make
> an invalid model response pass. Required keys are always present. UUIDs identify records, SHA-256
> digests identify content/configurations, timestamps use UTC, durations use monotonic elapsed time,
> and usage counts are nonnegative integers or null when unavailable.
>
> Geometry uses finite numeric coordinates; money and quantities use decimal strings, never JSON
> floats. Text lengths and source/context limits are bounded by the selected versioned policy; an
> exceeded bound fails explicitly rather than trimming text or rows. All paths are constructed by
> trusted artifact services, never accepted as source/provider output.
>
> ### Approved text and collection limits — extract-limits-v1
>
> The learner approved these U1 values with T003 on 2026-10-18, resolving the analysis gap.
> All boundaries are inclusive; an excess fails explicitly and never trims a field, region or row.
>
> | Scope | Maximum |
> | --- | --- |
> | Extracted vendor name | 512 Unicode code points |
> | Extracted document number | 128 code points |
> | Extracted row description | 4,096 code points |
> | Raw text per field proposal | 16,384 code points |
> | Recognized text per page | 200,000 code points |
> | Observed regions per page | 10,000 |
> | Tokens per page | 50,000 |
> | Line items per document | 1,000 |
>
> Count original text with Python string length, including whitespace, before normalization.
> For the three extracted text domains, both original raw text and the resulting value must fit
> the domain limit. Unreadable/ambiguous diagnostic raw text remains subject to the raw-text cap.
> Page text and the sum of recognized region-text lengths each respect the page cap. These are
> resource guardrails, not accuracy or speed thresholds. T004 must record this policy identity;
> profile checks may impose tighter bounds, while raising a contract cap requires a reviewed version.
>
> ## Entities
>
> | Entity | Important fields | Relationships and constraints |
> | --- | --- | --- |
> | SourceObject | content_sha256, byte_count, detected_media_type, artifact_id, page_count | Immutable accepted original; inclusive upload/page limits; an image has one page; same bytes may be shared by multiple document records |
> | Document | document_id, source_sha256, original_filename, created_at | Filename is display metadata; one business document per upload; attempts retained independently |
> | Attempt | attempt_id, document_id, retry_of_attempt_id, profile_id, configuration_sha256, version_manifest, state, started_at, finished_at, reason | Each explicit processing request creates a new identity; frozen profile/conventions; no silent overwrite or stage replay |
> | PageObservation | observation_id, attempt_id, page_number, state, method, routing_signals, geometry, text, regions, tokens, source_artifact_ids, error | One final observation per attempt/page; one-based pages; native observations retained even if OCR is selected |
> | SourceRegion | region_id, observation_id, raw_polygon, canonical_bbox, text, recognition_score | Region may exist with null/empty text when recognition fails; preserve the location rather than invent text |
> | TextToken | token_id, region_id, source_order, text, raw_span | Stable within the immutable observation; tokens cannot reference a different page/attempt |
> | MappingUnit | unit_id, attempt_id, primary_page, page_numbers, kind, expected_roles, primary_region_ids, primary_token_ids, context_token_ids, input_sha256, state, error | Predeclared complete header/table/totals unit; full source coverage and preserved ordering |
> | ModelCall | call_id, unit_id, call_number, unit_input_sha256, model/prompt/schema hashes, request_artifact_id, response_artifact_id, usage, duration, finish_reason, error, validation_error_kind | call_number is 1 or 2; unique per unit/number; call 2 only for eligible syntax/schema repair |
> | Candidate | candidate_id, attempt_id, schema_version, candidate_artifact_id, proposal_only | At most one complete candidate per successful attempt; no approval/revision semantics |
> | StageEvent | event_id, sequence, attempt_id, page/unit/call IDs, stage, state, elapsed_seconds, safe error/details | Append-only observable events; no private reasoning or duplicated raw documents |
> | Artifact | artifact_id, content_sha256, byte_count, kind, media_type, internal_locator | Immutable bounded file, identity scoped to document/attempt where applicable |
> | EvaluationRun | run_id, dataset/config/code identities, mode, case outcomes, counts, report_artifact | Separate process consumes saved predictions and permitted labels; not a source of inference input |
>
> ## FieldProposal
>
> Every source field has `value`, `status`, `raw_text`, `evidence` and nullable `normalization_rule`.
> The public field schema supports the statuses below; the Extract mapper may not emit derived totals.
>
> | Status | Value | Raw text and evidence | Meaning |
> | --- | --- | --- | --- |
> | extracted | Non-null, valid domain value | Reconstructed source text; at least one valid reference | A supported proposed value, not a correctness or approval verdict |
> | missing | null | raw_text null; evidence empty | No occurrence after complete relevant source coverage |
> | unreadable | null | Partial text or null; at least one observed region | Printed content is present but cannot be read reliably |
> | ambiguous | null | Observable alternatives/text and supporting references | Sources or conventions do not determine one supported normalized value |
> | derived | Reserved for later validated calculations | Input/formula references required in later schema | No source field or total is derived by Extract |
>
> Missing required keys, unsupported statuses and a non-null unresolved field are contract failures.
> A failed/unprocessed page is not evidence that a field is missing. Store usable partial observations
> as diagnostics; do not manufacture a complete FieldProposal set for a failed attempt.
>
> For an extracted field, at least one reference supplies recognized tokens or an explicit raw span.
> `ambiguous` retains observable alternative text as well as evidence. `derived` remains an enum
> meaning reserved for later schemas and is rejected by the Extract field validator.
>
> Normalization rules are explicit identifiers such as a declared decimal-comma rule or day/month/year
> date rule. Normalize from trusted source spans. Preserve the original text and rule identity. The
> operator's declared convention is processing input; it cannot be copied from hidden source labels.
> An extracted value differing from its raw text requires a recorded normalization-rule identity.
> Two distinct supported occurrences with conflicting values produce `ambiguous`, retaining both
> references. Repeated identical headers may support one header field without becoming duplicate rows.
>
> ### Domain values
>
> - Vendor/name, document number and description are nonempty bounded strings when extracted. Collapse
>   whitespace only where the recorded normalizer permits; preserve meaningful punctuation and names.
> - Document dates are valid canonical `YYYY-MM-DD` strings when extracted. An ambiguous source date
>   without reliable declared context remains null; parsing a string is not permission to choose DMY/MDY.
> - Currency is a resolved three-letter code supported by the versioned convention/scale policy.
>   No default comes from the OS locale. Unresolved symbols/codes/scales retain source evidence and
>   a finding rather than an invented interpretation. The initial operator profiles explicitly
>   declare the currencies/scales used by their development fixtures; unsupported ones stay visible.
> - Money uses canonical signed decimal strings with exactly two fractional places for the supported
>   initial scope. Quantities are signed decimal strings with their observed precision. Construct
>   Decimal from strings and reject non-finite, float and exponent encodings at the public boundary.
>   Normalization must not round a higher-precision printed amount into an invented two-place fact;
>   unsupported precision remains unresolved. No subtotal/tax/total equation is evaluated in Extract.
> - Findings contain `code`, `severity`, affected field/page paths, supporting references and safe
>   explanation. Shape/reference/normalization findings are distinct from future business validation.
>
> ## CandidateExtraction v1
>
> Required top-level keys:
>
> - `schema_version`, `document_id`, `document_type`, `document_type_evidence`, `extraction_id`,
>   `pipeline_id`, `attempt_id`.
> - `vendor_name`, `document_number`, `document_date`, `currency` as FieldProposal records.
> - `line_items`: ordered LineItem records with host-generated `row_id`, description, quantity,
>   unit price, printed line total and source-order/page associations.
> - `printed_subtotal`, `printed_tax`, `printed_total` as source FieldProposal records.
> - `page_outcomes`, `findings`, `processing_outcome`, `proposal_only: true`.
>
> The concrete T003 schema identity is `extract-v1`. Row source associations use required
> `source_order`, sorted `page_numbers` and row-level `evidence`, in addition to the named fields.
> Distinct rows cannot reuse the same source anchors; identical content at distinct anchors is valid.
>
> `document_type` is `invoice` or `quotation` only after the boundary/type check succeeds.
> `document_type_evidence` records the observable regions supporting that classification.
> `extraction_id` equals the immutable candidate identity; `pipeline_id` identifies the selected
> configuration/version manifest. `processing_outcome` is `complete` only for a published candidate;
> an incomplete attempt has diagnostic observations but no complete candidate. Approval is unavailable.
>
> ### Host assembly boundary
>
> T003 defines `CandidateEnvelope` as a host-only aggregate of source, document, proposed terminal
> attempt, observations, mapping units, calls, currency policy, candidate manifest and typed candidate.
> It checks cross-record identities, complete page/unit coverage, source membership, declared currency
> support and repair eligibility. The service must validate this aggregate before publication; the
> public CandidateExtraction shape alone cannot prove coverage of the accepted original.
>
> All mapped field references in a model profile bind an actual supplied unit and successful call,
> and the field role must be declared by that unit.
> Host classification, row anchors and host findings may retain source-only references; these must
> still resolve to the accepted observations. This prevents inventing model provenance for a boundary
> classification performed before inference. Records use frozen models and nested tuples. Strict JSON
> validation accepts UUID/UTC timestamp string encodings; trusted Python callers supply native UUID,
> datetime and tuple values. Unsupported strings, booleans and numbers are never coerced into facts.
>
> Envelope validation is a pure contract check, not database publication, transform computation or
> semantic evidence verification. Trusted source resolution, normalization and journal operations
> remain their later tasks. Geometry shapes retain invertible finite transforms; calculating/checking
> the actual transformed corners belongs to the evidence resolver. Error strings hide input values;
> future API/log adapters must also exclude input/context when serializing detailed error objects.
>
> Rows use observed page/source positions and deterministic host ordinals for identity. Two rows with
> identical text/amounts but different source positions remain two records. A continued row preserves
> references to all contributing pages. A repeated table header is not a line item. An unresolved row
> boundary is an explicit mapping failure/diagnostic, never permission to omit a row.
>
> ## Evidence and geometry
>
> Evidence references bind `document_sha256`, `attempt_id`, `observation_id`, `page_number`, region/token
> IDs, raw span and extraction method. The trusted resolver produces raw text and normalized boxes.
> Each referenced ID must belong to that attempt's actual source universe. For model output, it must
> also have been supplied to that precise MappingUnit call.
>
> Canonical boxes satisfy finite `0 <= x0 < x1 <= 1` and `0 <= y0 < y1 <= 1`, measured in the displayed
> page's top-left frame. Transform all polygon corners before constructing a bounding rectangle.
> The page record retains MediaBox/CropBox or original image dimensions, PDF/image orientation,
> actual bitmap width/height, render DPI, source frame and invertible preprocessing transforms.
> JPEG orientation is normalized once and recorded. Do not accept a model's proposed coordinates.
> Source-frame tags distinguish PDF bottom-left points, PDF top-left points and image top-left pixels.
>
> Unrecognized OCR regions can support `unreadable` with region IDs even when no TextToken exists.
> Do not discard a region solely because its score is low. Evidence membership/geometry checks are
> mechanical; matching a box to the correct meaning remains a separate semantic audit.
>
> ## Mapping unit and merge invariants
>
> Before model calls, freeze a unit manifest covering all observed regions/tokens. Units are header
> fields, contiguous table-row groups or totals, scoped to one primary page and permitted adjacent
> continuation context. Every source region/token has one primary coverage assignment; extra context
> references may appear in multiple units. Coverage does not imply semantic correctness.
>
> Each unit declares expected field roles, source ordering, evidence hash and applicable conventions.
> Split only at complete observed region/row-group boundaries before inference. Never trim a prompt,
> drop a page/row, or split one failure into unlimited new units after seeing the answer. An indivisible
> unit that cannot fit its minimum schema/prompt/output allowance fails as `context_budget_exceeded`.
>
> The compact provider response proposes roles/statuses and source spans. It supplies no trusted
> document/page identities, coordinates, normalized monetary facts, approval or fixture IDs. The host
> validates references, constructs typed proposals and normalizes explicit raw spans. A syntactically
> valid but semantically wrong span remains a measurable extraction failure rather than being fixed
> from labels. Invalid references are not accepted or silently converted to missing.
>
> An optional second call repairs syntax/schema shape using the same unit and source universe. It
> shares the remaining attempt deadline. Timeout, output truncation, semantic disagreement, invalid
> evidence or lack of source coverage produce explicit failure and no extra semantic-repair loop.
>
> Merging may produce document-level missingness only after all relevant units/pages succeeded.
> Conflicting header/totals proposals stay ambiguous; source order controls rows, never hidden IDs.
>
> ## States and transitions
>
> ### Attempt
>
> `created -> running -> succeeded | failed | interrupted`
>
> - Terminal attempts are immutable summaries; later events may explain inspection but cannot rewrite
>   their result. Each explicit retry creates a new attempt linked by `retry_of_attempt_id`.
> - `succeeded` requires all required pages and units complete, valid candidate contracts and committed
>   candidate publication. Field-level missing/unreadable/ambiguous values do not by themselves mean
>   page processing failed. Such a candidate remains unapproved.
> - `failed` records a technical, boundary, mapping or budget reason and any completed diagnostics.
> - `interrupted` records lost execution ownership/incomplete work; acquiring the exclusive supervisor
>   lock proves prior workers no longer hold it before startup changes unfinished attempts to this state.
>   Startup never resumes or accepts an incomplete candidate. No automatic recovery is promised.
>
> ### Page and unit
>
> Page: `pending -> observing -> observed | failed`. Method is `native` or the configured OCR provider.
> Unit: `pending -> mapping -> mapped | failed`. Calls are preserved even when the unit fails.
> A document with any failed/unprocessed required page/unit has an incomplete/failed attempt and no
> complete candidate. Positive observation of one page never substitutes for another page's output.
>
> ### Document display
>
> Display `received`, `processing`, `extracted` or `failed` from the selected/latest attempt, while
> retaining the history. `extracted` means a complete proposed candidate, not approval or arithmetic
> correctness. Review/correction/approval states and revision services belong to Review; the UI
> exposes `approval_available: false` throughout Extract.
>
> ## Initial persistence schema
>
> Create a reviewed Alembic baseline for `source_objects`, `documents`, `attempts`, `page_observations`,
> `mapping_units`, `model_calls`, `stage_events`, `artifacts`, `attempt_artifacts` and `candidates`.
> Detailed region/token arrays and typed candidates may be immutable JSON artifacts referenced from
> these tables; avoid individual SQL rows for every OCR character in the first implementation.
>
> Enforce foreign keys on every connection; unique `(attempt_id, page_number)`, `(unit_id, call_number)`
> and `candidates.attempt_id`; content-hash/byte-count agreement for source/artifact reuse; finite valid
> state transitions; and no candidate link to another document/attempt. A transaction publishes a
> candidate manifest and terminal successful state together, after referenced files are complete.
>
> The artifact root is operator-selected at startup, never selected through HTTP or a model response.
> Resolve IDs to allowlisted internal paths; reject symlink/path escape and hash mismatch. Write
> temporary and final artifacts on the same filesystem. Crash-created orphans remain unreferenced;
> no automatic deletion or recovery action is introduced. Retain artifacts until an explicit local
> cleanup decision; begin with synthetic/permission-cleared data rather than a private-data policy.
>
> ## Evaluation records
>
> Public manifests identify source hash, record/family identity, split, document format/type, page count,
> seed and transformations. Extraction inputs exclude fixture-only source/row identifiers and labels.
> Independent observable labels distinguish latent values from what is printed/readable.
>
> Per-case records retain document/attempt/config/run identities, execution state, field/status/row
> outcomes, unsupported fills, durations/known usage and trace links. Every case remains in the report,
> including unavailable providers and interrupted runs. Null usage is unknown, never zero.
>
> Scorer v1 matches rows by whitespace-normalized description in source order; duplicate descriptions
> pair with the earliest unmatched corresponding occurrence. It does not use correct amounts or hidden
> row IDs to align predictions. Unmatched expected/predicted rows are false negatives/positives. Report
> per-field measures on the declared matched/unmatched denominator and exact-document correctness
> only when all required fields/rows/statuses match. Record this matcher before tuning; do not alter
> it silently after failures. Semantic evidence support is a distinct inspected measure.

</details>


## Approved native-layout repair

- [x] T041 Implement opt-in stacked native field mapping and CLI selection. Implemented and technically verified:37 new cases,1,880 full deterministic passes/four real-provider exclusions in289.19s; Ruff/format72/mypy26 pass. Saved-observation diagnostic constructs35 structures and retains45 failures; no accuracy score or candidate publication. Learner accepted final implementation review with “approve” on2026-10-23; T041 complete within opt-in scope. Explicit learner
  approval: “Approve T041” on2026-10-22. Requirements EXT-001, EXT-008–013, EXT-015–019,
  EXT-021–024. Design/alternative, allowed files, protected artifacts, verification and learning
  checkpoint: `docs/evidence/extract/T041.md`; approved plan/interfaces addendum. Preserve legacy
  behavior, labels, previous baselines and all original T036/T040 gates. No workflow automation.


- [x] T042 Run full stacked-native extraction and separate frozen scoring on all80 development
  documents/ten smoke cases. Actual run/scoring verified:35/80 exact development,6/10 smoke; all80 predictions/45 failures retained, same label/dataset hashes and compatible comparisons.263 focused/static73/26 checks pass. Final learner review pending. Learner authorized and delegated with “do it” on2026-10-23.
  Requirements EXT-004/007–019/021–024, SC-006; design/alternative, allowed files, protected
  artifacts, verification and learning checkpoint in `docs/evidence/extract/T042.md`. Narrow
  explicit batch selector only; preserve old source/tests/labels/scorer/runs. No OCR/model.


- [x] T043 Current-environment audited stacked OCR mapping.
  - Requirements/design/alternative/allowed files/protected artifacts/verification/learning:
    docs/evidence/extract/T043.md. User delegated implementation and mentor review2026-10-23.
  - Depends on T041/T042 and fresh current OCR qualification; no intermediate document approval.

- [x] T044 Robust stacked source structure; user delegated implementation/review2026-10-23.
  Requirements/design/alternative/files/protected artifacts/verification/learning in
  docs/evidence/extract/T044.md. Depends on frozen T043 run; preserve original policies.

- [x] T045 Make the reviewed native/OCR extraction path usable from the local browser UI.
  User requested implementation and shortcomings on 2026-10-23. Requirements, design,
  alternative, allowed/protected files, verification and learning checkpoint are in
  docs/evidence/extract/T045.md. Default `serve` remains native-only; the local launcher
  selects the hash-bound review and a separate UI runtime.

- [x] T046 Repair fractional PDF MediaBox ingestion in the local UI. The user's actual
  two-page PDF now passes container validation and live loopback upload; no extraction
  correctness is claimed. Requirements, design, alternative, allowed/protected files,
  verification and learning checkpoint are in docs/evidence/extract/T046.md. The new
  hash-bound 18-overlay review replaces only the launcher's current audit selection;
  historical reviews and the default native-only `serve` remain unchanged.

- [x] T047 Explain failed classification in the browser, including why no field findings
  appear without a candidate. Requirements, design, alternative, allowed/protected files,
  verification and learning checkpoint are in docs/evidence/extract/T047.md. Preserve
  all extraction behavior and the current hash-bound audit.

- [x] T048 Support source-backed Swedish invoices in the local UI while excluding receipts.
  Learner requested this after the two-page Telenor invoice failed on 2026-10-23. Requirements,
  design, alternative, allowed/protected files, verification and learning checkpoint are in
  docs/evidence/extract/T048.md. Technical implementation and mentor-delegated source review
  are complete; learner visual/content acceptance and general Swedish-invoice accuracy are
  not claimed.

- [x] T049 Document the implemented solution architecture on a dedicated branch.
  **Authorization:** User request on 2026-10-25 to create a branch and explain the whole solution,
  especially AI/LLM use, problem/approach and shortcomings. **Requirements:** documentation of
  EXT-001–024 and current milestone boundaries, without changing their acceptance status.
  **Design:** source-grounded `docs/architecture.md`, linked from README, with current rules/OCR
  and experimental model flows shown separately. **Alternative:** reproducing the original plan
  alone would obscure implemented behavior and later amendments. **Allowed files:** architecture,
  README and this ledger. **Protected:** application code, tests, profiles/assets, labels, runtime,
  historical evidence and unrelated closure draft. **Verification:** source/evidence cross-check,
  local Markdown-link and diagram-structure checks, and whitespace/diff review; no provider run.
  **Learning checkpoint:** distinguish OCR recognition, LLM role mapping, evidence membership and
  semantic correctness. No independent learner understanding or new quality result is claimed.


- [x] T050 Implement the explicit live local LLM extraction path in the browser and CLI on
  `codex/llm-extraction`. User authorized implementation/new branch and deferred review/merge.
  Requirements, design/alternative, allowed/protected files, verification, learning checkpoint
  and measured limitations are in docs/evidence/extract/T050.md. Existing rules and historical
  experiments remain separate; no fallback, model download, held-out access, push or merge.

  Implementation at 1045306 and mentor verification complete: 29 focused / 1,949 full deterministic
  passes (four provider exclusions), static checks, separate actual native/OCR model checks and
  browser source selection. Telenor semantic defects remain documented. User review/merge later;
  no full milestone/release or independent learner-understanding claim.

- [x] T051 Repair the exact browser failure after the local Ollama runtime changed from
  0.40.3 to 0.40.11. Scope, requirements, design/alternative, protected artifacts, delegated
  verification and learning checkpoint: docs/evidence/extract/T051.md. Update only the live
  profile's explicit runtime pin after qualification; preserve strict guards and old attempts.
  No semantic field-selection changes or merge are included.
  Mentor verification: 135 focused checks/static checks pass; actual same-document retry and
  synthetic control completed with strict counts/identity checks, all source endpoints200 and
  47 artifact hashes verified. Old failure retained. Semantic shortcomings and branch review
  remain separate; no full Extract readiness claim.

- [x] T052 Document current LLM component usage and conditional native/OCR flow, explicitly
  requested by the user. Requirements, design/alternative, allowed/protected files, verification
  and learning checkpoint: docs/evidence/extract/T052.md. Include named libraries, page-level
  routing, preview path, text-only model input, checks/storage/failures and actual situations.
  Documentation only; no application/runtime behavior change or merge.

- [x] T053 Improve the README after the user merged LLM work into main. Include a real
  synthetic-only screenshot, an included demo invoice, verified first-clone commands, separate
  local LLM setup, explicit OCR/launcher prerequisites and shortcomings. Requirements,
  design/alternative, allowed/protected files, delegated checks and learning checkpoint are
  recorded in docs/evidence/extract/T053.md. Documentation/demo assets only; no app change,
  model acquisition, hosted automation or remote Git action.
