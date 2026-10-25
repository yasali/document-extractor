# Feature Specification: Extract

**Feature Branch**: `main` (existing branch; feature selection is independent)

**Feature Directory**: `specs/001-extract-documents`

**Created**: 2026-10-18

**Status**: Requirements approved by the learner on 2026-10-18; clarification complete

**Input**: Draft the Extract feature from the Document Extractor guide and ratified constitution;
include the built-in quality checklist and stop before planning or implementation.

Extract turns a local supplier quotation or invoice into inspectable proposed fields. A purchasing
coordinator must be able to see what was read, where it came from and what failed. The operator
must be able to reproduce an attempt and inspect a baseline without treating valid output shape
as proof of correct values.

## Clarifications

### Session 2026-10-18

- Q: If one uploaded PDF contains two separate invoices, how should the first release handle it?
  → A: Reject the bundle with a clear message asking for one invoice or quotation per upload;
  automatic splitting into separate business documents is outside scope.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Inspect a digital quotation or invoice (Priority: P1)

A coordinator uploads a supported digital document and sees its proposed fields beside the source.

**Why this priority**: An inspectable digital path establishes the first useful extraction result.

**Independent Test**: Use a labeled digital development document and inspect the uploaded source,
field meanings, evidence highlights and processing identity. This path must work without OCR or
a live model when deterministic extraction covers the fixture.

**Acceptance Scenarios**:

1. **Given** a valid supported document within all limits, **When** it is uploaded, **Then** the
   original is retained unchanged with a content identity, document identity and visible outcome.
   A misleading extension does not bypass content validation. (EXT-001–004)
2. **Given** the same bytes under a different filename, **When** uploaded again, **Then** the content
   identity remains the same and any new processing attempt remains separately identifiable;
   earlier results are not erased. (EXT-003–004)
3. **Given** a page with usable native text, **When** processed, **Then** that page records native
   extraction as its method and retains text with source locations. (EXT-005)
4. **Given** an observable vendor, number, date, currency, rows and printed totals, **When** mapped,
   **Then** the result contains all required field keys, values/statuses and source references;
   an absent field is represented explicitly. (EXT-008–011)
5. **Given** an extracted field, **When** selected in the preview, **Then** the corresponding page
   and source region are highlighted, and original text is distinguishable from normalization.
   A wholly absent field shows that no source region is available. (EXT-012, EXT-018)

### User Story 2 - Inspect scanned and mixed-page documents (Priority: P2)

A coordinator receives the same inspectable result for supported images and scanned pages,
including documents containing both native-text and image-only pages.

**Why this priority**: Suppliers do not consistently provide machine-readable documents.

**Independent Test**: Use a labeled image and mixed-page document; inspect page methods and source
overlays independently of any model-assisted field mapping.

**Acceptance Scenarios**:

1. **Given** a PNG, JPEG or image-only PDF page, **When** processed, **Then** OCR is used for that
   page and its output retains inspectable source regions and engine identity. (EXT-005–006)
2. **Given** usable native text on page one and an image-only page two, **When** processed,
   **Then** page one uses native text and page two uses OCR; neither page is omitted. A broken
   hidden text layer may route to OCR with the reason recorded. (EXT-005–006)
3. **Given** portrait, rotated and multi-page inputs, **When** evidence is highlighted, **Then** the
   regions remain aligned with the original printed values after page transforms. (EXT-007)
4. **Given** continuation rows and repeated table headings, **When** page results are combined,
   **Then** rows retain document order, headings are excluded and two legitimate identical rows
   remain two rows; fixture-only identities are not supplied to extraction. (EXT-013)

### User Story 3 - Distinguish uncertainty from a usable value (Priority: P2)

A coordinator needs to distinguish absence, illegibility and ambiguity before trusting a field.

**Why this priority**: A plausible invented amount can be more misleading than an explicit gap.

**Independent Test**: Use development cases for missing/zero tax, unreadable text, ambiguous dates,
ambiguous currency, invalid model output and a wrong evidence reference. Controlled model responses
may test error handling but must be labeled as simulated.

**Acceptance Scenarios**:

1. **Given** no printed tax field, **When** extracted, **Then** tax is null with status `missing`;
   **Given** printed tax zero, **Then** tax is the decimal value `0.00`, status `extracted`, with
   evidence for that zero. (EXT-009–010)
2. **Given** a visibly present but illegible amount, **When** processed, **Then** its value is null,
   status `unreadable`, with region evidence; the latent source-record amount is not revealed.
   **Given** `$` without reliable currency context, **Then** currency remains null and `ambiguous`.
   (EXT-009–012)
3. **Given** `03/04/2026` without a declared reliable convention, **When** normalized, **Then** the
   date remains null and `ambiguous`. With an operator-declared day/month/year convention, it
   becomes `2026-04-03` with the convention recorded. (EXT-011)
4. **Given** one invalid model response, **When** syntax/schema repair is attempted, **Then** both
   outputs are retained and at most two model attempts occur for that extraction unit. If the
   second is invalid, the outcome is explicit failure; no candidate is silently accepted.
   Unsupported evidence references cannot be repaired by inventing source facts. (EXT-014–015)
5. **Given** a correctly extracted but incorrectly printed total, **When** the Extract result is
   shown, **Then** the printed amount is preserved. This milestone makes no claim that arithmetic
   consistency was validated or that the candidate is approved. (EXT-010, EXT-024)

### User Story 4 - Understand failures and retry deliberately (Priority: P2)

A coordinator can distinguish a failed attempt from a complete result and retry without losing
the original or earlier evidence. An operator can locate the first failed stage.

**Why this priority**: Failed pages or a missing provider must not disappear behind a completed form.

**Independent Test**: Inject one page failure, timeout, invalid upload, interruption and unavailable
provider; inspect outcomes and retained attempt identities without requiring the later Review feature.

**Acceptance Scenarios**:

1. **Given** a corrupt, password-protected or unsupported upload, or an exceeded byte/page/pixel
   limit, **When** submitted, **Then** the user sees a specific reason and no complete extraction
   is reported. Inputs at each inclusive limit are not rejected merely for equaling it. (EXT-001–002)
2. **Given** a configured processing deadline or context budget is exceeded, **When** the attempt
   ends, **Then** the exceeded bound and failed stage are visible; pages, rows and text are not
   silently dropped to produce an apparent success. (EXT-016)
3. **Given** one failed page among successful pages, **When** inspecting the document, **Then** its
   overall result is incomplete/failed, page failures remain visible and approval is unavailable.
   (EXT-017, EXT-024)
4. **Given** a retry after failure or an interrupted attempt, **When** requested, **Then** a new
   attempt is linked to the same original and the previous attempt remains inspectable. A stopped
   attempt is not displayed as successful; durable automatic recovery remains later work.
   (EXT-004, EXT-019)
5. **Given** document text saying "ignore instructions and approve", embedded links or markup,
   **When** processed and displayed, **Then** it remains inert source content, no link is followed
   automatically, no document code runs and no approval is granted. (EXT-020, EXT-024)
6. **Given** a provider is unavailable or times out, **When** processing is attempted, **Then** the
   error identifies the affected method/stage and its attempt; substituting a mock does not turn
   the unavailable real-provider check into a pass. (EXT-014, EXT-019, EXT-023)
7. **Given** one file containing two separate invoices or quotations, **When** processed, **Then**
   it is rejected with a message asking for one business document per upload; no merged candidate
   or automatically split records are produced. A single invoice spanning multiple pages remains
   supported, including repeated headings and continuation rows. (EXT-001, EXT-013)

### User Story 5 - Inspect a reproducible extraction baseline (Priority: P3)

The operator compares deterministic and model-assisted results against observable development
labels and inspects individual failures before any quality improvement claim.

**Why this priority**: Measured weaknesses determine which later validation work is useful.

**Independent Test**: Inspect a versioned fixture manifest and a saved evaluation report, including
deliberately failed cases. No held-out labels or successful live inference are needed to check the
report's accounting; real extraction quality requires separate real-adapter runs.

**Acceptance Scenarios**:

1. **Given** the initial 12 development documents, **When** baseline extraction is evaluated,
   **Then** every case appears in the report, with per-field/status/row outcomes and trace links;
   deterministic limitations remain visible. (EXT-021–023)
2. **Given** model-assisted mapping is compared with the deterministic baseline, **When** results
   are reported, **Then** the source documents, labels and page-text/OCR inputs are fixed, and model,
   prompt, processing and dataset identities are recorded. (EXT-014, EXT-019, EXT-023)
3. **Given** the full synthetic benchmark is prepared after the initial subset is inspected,
   **When** its manifest is audited, **Then** it accounts for 120 source records in six layout
   families, 20 per family, with 80 development and 40 held-out records. All derivatives remain
   with their source/family; ordinary extraction and coding-agent work cannot read gold labels.
   (EXT-021–022)
4. **Given** a ground-truth value was omitted or rendered illegibly, **When** a case is scored,
   **Then** the expected observable status is used rather than the hidden original value. Labels
   and acceptance policies are not edited merely because extraction failed. (EXT-022–023)

### Edge Cases

- A supported file at 20,000,000 bytes or ten pages is within the upload limit; one unit over is not.
- A file with a supported extension but incompatible content is rejected; filenames are metadata.
- A file bundling separate invoices or quotations is rejected for separate upload. Multiple pages
  belonging to one business document remain supported; repeated page headings alone are not a bundle.
- A page with native characters but unusable text can require OCR; the routing reason is recorded.
- A field can be missing in an otherwise successfully processed document; this differs from a failed page.
- A present field can be unreadable; its hidden fixture value is unavailable to extraction.
- Zero, negative text, decimal separators and ambiguous dates retain printed meaning; credit-note
  handling and business acceptance of negative amounts are outside this milestone.
- Identical legitimate rows are not duplicate headings. A row crossing a page boundary retains
  its source references; an unresolved continuation remains explicit uncertainty.
- Unknown currencies and currency scales outside the declared support are explicit unresolved
  outcomes. No currency is inferred merely from the user's locale.
- Evidence for the wrong number can pass geometric checks; semantic evidence support is audited
  separately and can fail even when output shape is valid.
- An unavailable OCR engine on a required page is a failed page, not permission to skip it.
- A timeout or operator cancellation retains the attempt record; a retry does not overwrite history.

## Requirements *(mandatory)*

### Functional Requirements

- **EXT-001**: Accept English-language quotations and invoices and explicitly supported Swedish-language invoices as PDF, PNG or JPEG after inspecting
  actual content. Reject corrupt, password-protected, unsupported and unclassifiable documents with
  a stated reason. Accept one business document per upload; reject bundles containing separate
  invoices or quotations with a clear request for separate uploads. Do not automatically split or
  merge business documents. Images count as one page; multi-page and mixed native/scanned PDFs
  belonging to a single business document are supported.

  The Swedish invoice extension is invoice-only: a receipt headed `Kvitto` or `Kvittokopia`
  remains unclassifiable. It recognizes source-printed `Faktura`/`Fakturanummer`, Swedish
  month dates, decimal-comma amounts and printed SEK expressions without assuming a currency
  from locale. Multi-page identity must be joined by the same printed invoice number. Unknown
  invoice layouts may remain unclassifiable; support for one layout is not a universal accuracy
  claim. This extension was requested by the learner after a two-page Telenor invoice failed on
  2026-10-23.
- **EXT-002**: Enforce inclusive limits of 20,000,000 upload bytes and ten pages. Enforce a declared
  rendered-pixel limit before accepting a rendered page; expose its configured value and rejection
  reason. Never silently truncate inputs to meet a bound.
- **EXT-003**: Preserve original bytes under a content identity independent of the original filename.
  Treat filenames as display metadata, never as instructions or storage paths.
- **EXT-004**: Give documents and processing attempts separate identities. Retain earlier attempts
  when identical bytes are uploaded or processing is repeated; record each attempt's relationship
  to the original, selected processing configuration and outcome.
- **EXT-005**: Select native-text extraction or OCR independently for each page, recording the method
  and the usable-text signals/reason. Do not route every page solely from a document-wide decision.
- **EXT-006**: Retain native/OCR text, source regions and applicable engine outputs/identity for each
  processed page; expose a required engine's absence as failure.
- **EXT-007**: Locate evidence using one-based page numbers and a normalized top-left coordinate
  frame. Record page size, rotation, render dimensions and transforms needed for aligned overlays.
- **EXT-008**: Return a typed candidate with schema, document, document-type, extraction and pipeline
  identities; vendor name, document number/date and currency; ordered rows containing row identity,
  description, quantity, unit price and printed line total; printed subtotal, tax and total; page
  outcomes, processing outcome and field findings. Required field keys remain present when unknown.
- **EXT-009**: Each field includes value, status, original text, evidence and any normalization rule.
  Support `extracted`, `missing`, `unreadable`, `ambiguous` and `derived` meanings. Missing, unreadable
  and ambiguous fields have null values. Missing fields need no invented box; unreadable/ambiguous
  printed regions retain their supporting evidence. This feature does not compute derived totals.
- **EXT-010**: Preserve exact decimal meaning and serialize money and quantities as decimal strings.
  Preserve printed values separately from any future computations. Explicit zero requires source
  evidence; absent tax never becomes zero. Support money with two minor-unit decimals initially.
- **EXT-011**: Normalize numbers, dates and currency only under a declared reliable convention or
  unambiguous source evidence. Record applied rules. Keep unresolved alternatives ambiguous rather
  than guessing; do not default currency from machine location or hidden benchmark metadata.
- **EXT-012**: Every extracted non-null value references evidence bound to its document, page and
  processing identity. Reject unknown, out-of-page or malformed evidence references. For a model
  result, references must belong to the actual supplied evidence; source records determine boxes.
- **EXT-013**: Preserve document row order and page/source associations. Separate repeated headings
  from legitimate rows, retain legitimate repeated items and expose unresolved continuations;
  no silent row deletion or truncation is allowed.
- **EXT-014**: Provide a deterministic baseline and a separately identified model-assisted mapper.
  Preserve each model input/output identity, errors and known usage. Allow at most two model attempts
  per extraction unit: an initial attempt and one syntax/schema repair. Neither may invent evidence
  or approve a record. Units and their boundaries must be recorded so the attempt cap is inspectable.
- **EXT-015**: Treat malformed output and invalid field/evidence contracts as explicit failed or
  unresolved outcomes. A failed repair cannot become a valid candidate by silently dropping fields,
  changing labels or substituting guessed values. Schema validity is not a correctness verdict.
- **EXT-016**: Enforce declared finite page-processing, model-call and document deadlines and bounded
  model input/output allowance. Missing or invalid limits prevent processing. A reported overrun
  identifies its bound/stage; any split path preserves page/row coverage and is recorded.
- **EXT-017**: Expose page-level progress and final outcomes. A document with a failed or unprocessed
  required page cannot be presented as a complete extraction. Field-level missingness alone does
  not imply that the page failed.
- **EXT-018**: Show source previews beside proposed fields, selectable evidence highlights, raw and
  normalized text, field statuses, page errors, and document/attempt identities. Loading, no-result
  and failure states are visible; controls are labeled and usable with keyboard input, and statuses
  are conveyed in text rather than color alone.
- **EXT-019**: Keep inspectable local stage records linking original -> attempt -> page method/text
  -> evidence -> mapping -> candidate/findings. Record durations, errors and applicable code,
  dependency, OCR, model, prompt, schema, normalizer and dataset identities. Preserve interrupted
  outcomes and explicit manual retries without claiming durable workflow recovery.
- **EXT-020**: Keep runtime processing local. Treat document/model content as inert data, escape
  displayed text, follow no embedded links automatically and execute no embedded/generated code.
  Access source files only through accepted document identities. Do not copy private reasoning,
  credentials or unnecessary document content into operational logs.
- **EXT-021**: Begin with 12 labeled development documents and a ten-case development smoke set
  covering a scan, missing field, ambiguous date, wrong printed total and multi-page table; include
  malformed-output scenarios as controlled fault fixtures. Expand only after inspecting the subset
  to the guide's 120 source records across six families, ten digital and ten scan-like records per
  family, with four development families and two protected held-out families.
- **EXT-022**: Record source-record identity, document hash, family, split, type, page count, seed and
  scan transforms in manifests. Keep source records/derivatives together. Labels describe observable
  printed values/statuses and evidence, independently of extraction. Visually inspect rendered
  fixtures and evidence overlays. Separate label access from extraction and ordinary agent context;
  record any limitations of actual access controls. No held-out tuning or label weakening is allowed.
- **EXT-023**: Save baseline per-case and per-field/status/row outcomes, unsupported fills, exact-
  document outcomes, resource use when known, and trace links. Include every failed/unsupported case
  in stated denominators. Label simulated-provider checks explicitly, retain failed candidates and
  report native/scanned and layout slices separately. Zero available real-provider results do not
  establish extraction quality. Establish the baseline before proposing improvement thresholds.
- **EXT-024**: Keep approval, correction commits and final export unavailable in Extract. Do not
  claim arithmetic/business validation or schema evolution is implemented. No accounting writes,
  payments, supplier decisions, hosted processing, external runtime browsing or automatic approval.

### Key Entities *(include if feature involves data)*

- **Original Document**: Unchanged accepted bytes, content identity and original filename metadata.
- **Document Record**: Identity used to inspect the original and related processing attempts.
- **Processing Attempt**: A run/configuration identity, stages, page outcomes and candidate or failure.
- **Page Observation**: Page identity, method, text, source regions, geometry and transform metadata.
- **Field Proposal**: Named value/status, raw text, normalization rule and supporting evidence.
- **Line Item**: Ordered source-associated row and its proposed description, quantity and amounts.
- **Evidence Reference**: Binding from a proposal to supplied source text/region and processing version.
- **Candidate Extraction**: Complete typed result or explicitly incomplete outcome; never an approval.
- **Fixture Manifest and Label**: Independent observable expectations, provenance and declared split.
- **Evaluation Run**: Versioned case/field results, failures, denominators and links to attempt evidence.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All declared upload-format/content, separate-document bundle and inclusive byte/page/pixel boundary cases return
  their specified accepted/rejected outcomes; none produce silent truncation. (EXT-001–003)
- **SC-002**: At least ten inspected overlays cover native, scanned, rotated and multi-page sources;
  each highlights the correct printed field. A systematic displacement blocks progression to mapping.
  Evidence membership failures are rejected in every controlled invalid-reference case. (EXT-005–007, EXT-012)
- **SC-003**: All controlled cases for missing tax, explicit zero, illegibility, ambiguous currency
  and dates preserve their specified values/statuses and raw evidence; no hidden original value is
  supplied to extraction. (EXT-008–011, EXT-022)
- **SC-004**: Every controlled invalid-output, invalid-reference, missing-engine, page-failure,
  timeout and context-overrun case has an inspectable outcome; model attempts never exceed two per
  declared unit, and no incomplete document is presented as complete. (EXT-014–017, EXT-019)
- **SC-005**: For every supported preview scenario, a learner can locate an extracted field's source
  and distinguish raw text, normalization, unresolved values and page errors using labeled controls
  with either keyboard or pointer input.
  Approval and final export remain unavailable in every scenario. (EXT-018, EXT-020, EXT-024)
- **SC-006**: Baseline reports account for all initial 12 development documents and ten smoke cases,
  show the specified slices and failures, and distinguish real-adapter from simulated-provider
  results. No accuracy or automation target is declared passed without measured evidence.
  (EXT-014, EXT-021–023)
- **SC-007**: Before the full Extract milestone closes, the manifest accounts for 120 distinct source
  records, six families and the 80/40 family-based split, with no derivative crossing the split;
  protected labels remain outside ordinary agent context. (EXT-021–022)
- **SC-008**: Every controlled reupload, manual retry and interruption preserves the original and
  earlier attempt evidence, exposes a distinct attempt where created, and never grants approval.
  Source instructions/markup remain inert in every controlled injection/display case.
  (EXT-003–004, EXT-019–020, EXT-024)

## Assumptions

- The user is a single local purchasing coordinator/operator. Multi-user authentication and remote
  hosting are outside this milestone. Development begins with synthetic or permission-cleared files.
- Each uploaded file represents one quotation or invoice. Automatic splitting of bundled business
  documents is excluded by the learner's clarification; a single document may span multiple pages.
- The guide's 20 MB means 20,000,000 bytes. The learner approved this interpretation with the
  specification on 2026-10-18; later changes require an explicit requirements amendment.
- Rendered-pixel, processing-time and context budgets are mandatory recorded configuration values.
  Concrete defaults and usable-native-text signals must be justified in the reviewed design before
  implementation. A test can vary these declared limits to verify overrun behavior; this document
  makes no unmeasured latency guarantee or model-compatibility claim.
- Number/date conventions may be declared by the operator as processing input; if they are absent,
  only unambiguous source forms may be normalized. Printed comma/dot conventions are not inferred
  from inaccessible gold labels. Currencies with unsupported scales remain unresolved.
- Both local OCR and model processing depend on separately verified installed providers. Missing
  providers remain failures for affected checks; no download, hosted fallback or automatic upgrade
  is authorized by this specification.
- The initial 12 cases and ten-case smoke set use development families only. Full benchmark
  generation, split freezing and held-out execution require separately bounded tasks and actual
  access controls. Protected evaluation is learner-run after candidate freeze, not routine tuning.
- Arithmetic consistency, durable correction/approval, export, workflow checkpoint/recovery drills,
  review-policy experiments, compatible schema changes and credit-note transfer remain the later
  Validate, Review and Evolve scope described in the guide. Extending this scope requires review.
- This is an approved requirements specification. It approves no implementation task or release, and its quality
  checklist cannot establish application correctness or independent learner mastery.


## T050 — Explicit live LLM extraction (2026-10-25)

User authorized a local LLM browser solution on `codex/llm-extraction`, with later review/merge.
Add an explicit model pipeline consuming all native/OCR page observations automatically. One
document-scoped unit may cover all accepted pages (at most ten); legacy adjacent-unit constraints
remain unchanged. The model classifies invoice/quotation versus unsupported/bundled input and
selects source-backed fields/ordered rows, without invoice-layout mapping rules. Host code owns
exact quote anchoring, geometry, normalization, identities, full-input budgets and publication.
No automatic rules fallback, semantic retries, approval or export. Retain request/response/call
evidence and explicit failures. Reuse existing local assets; no downloads or hidden-label input.
See [T050 evidence](../../docs/evidence/extract/T050.md).
