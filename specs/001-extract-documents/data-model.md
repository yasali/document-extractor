# Extract data model and invariants

**Status**: Design/U1 limits approved on 2026-10-18; T003 contracts verified by learner-run tests and static checks. Runtime tables and processing remain future tasks.
**Governing requirements**: EXT-001–024 and constitution v1.0.0.

## Contract conventions

Use extraction-owned strict Pydantic records with unknown keys rejected. JSON boundaries explicitly
validate strings, booleans, integers and nullable values; do not rely on automatic coercion to make
an invalid model response pass. Required keys are always present. UUIDs identify records, SHA-256
digests identify content/configurations, timestamps use UTC, durations use monotonic elapsed time,
and usage counts are nonnegative integers or null when unavailable.

Geometry uses finite numeric coordinates; money and quantities use decimal strings, never JSON
floats. Text lengths and source/context limits are bounded by the selected versioned policy; an
exceeded bound fails explicitly rather than trimming text or rows. All paths are constructed by
trusted artifact services, never accepted as source/provider output.

### Approved text and collection limits — extract-limits-v1

The learner approved these U1 values with T003 on 2026-10-18, resolving the analysis gap.
All boundaries are inclusive; an excess fails explicitly and never trims a field, region or row.

| Scope | Maximum |
| --- | --- |
| Extracted vendor name | 512 Unicode code points |
| Extracted document number | 128 code points |
| Extracted row description | 4,096 code points |
| Raw text per field proposal | 16,384 code points |
| Recognized text per page | 200,000 code points |
| Observed regions per page | 10,000 |
| Tokens per page | 50,000 |
| Line items per document | 1,000 |

Count original text with Python string length, including whitespace, before normalization.
For the three extracted text domains, both original raw text and the resulting value must fit
the domain limit. Unreadable/ambiguous diagnostic raw text remains subject to the raw-text cap.
Page text and the sum of recognized region-text lengths each respect the page cap. These are
resource guardrails, not accuracy or speed thresholds. T004 must record this policy identity;
profile checks may impose tighter bounds, while raising a contract cap requires a reviewed version.

## Entities

| Entity | Important fields | Relationships and constraints |
| --- | --- | --- |
| SourceObject | content_sha256, byte_count, detected_media_type, artifact_id, page_count | Immutable accepted original; inclusive upload/page limits; an image has one page; same bytes may be shared by multiple document records |
| Document | document_id, source_sha256, original_filename, created_at | Filename is display metadata; one business document per upload; attempts retained independently |
| Attempt | attempt_id, document_id, retry_of_attempt_id, profile_id, configuration_sha256, version_manifest, state, started_at, finished_at, reason | Each explicit processing request creates a new identity; frozen profile/conventions; no silent overwrite or stage replay |
| PageObservation | observation_id, attempt_id, page_number, state, method, routing_signals, geometry, text, regions, tokens, source_artifact_ids, error | One final observation per attempt/page; one-based pages; native observations retained even if OCR is selected |
| SourceRegion | region_id, observation_id, raw_polygon, canonical_bbox, text, recognition_score | Region may exist with null/empty text when recognition fails; preserve the location rather than invent text |
| TextToken | token_id, region_id, source_order, text, raw_span | Stable within the immutable observation; tokens cannot reference a different page/attempt |
| MappingUnit | unit_id, attempt_id, primary_page, page_numbers, kind, expected_roles, primary_region_ids, primary_token_ids, context_token_ids, input_sha256, state, error | Predeclared complete header/table/totals unit; full source coverage and preserved ordering |
| ModelCall | call_id, unit_id, call_number, unit_input_sha256, model/prompt/schema hashes, request_artifact_id, response_artifact_id, usage, duration, finish_reason, error, validation_error_kind | call_number is 1 or 2; unique per unit/number; call 2 only for eligible syntax/schema repair |
| Candidate | candidate_id, attempt_id, schema_version, candidate_artifact_id, proposal_only | At most one complete candidate per successful attempt; no approval/revision semantics |
| StageEvent | event_id, sequence, attempt_id, page/unit/call IDs, stage, state, elapsed_seconds, safe error/details | Append-only observable events; no private reasoning or duplicated raw documents |
| Artifact | artifact_id, content_sha256, byte_count, kind, media_type, internal_locator | Immutable bounded file, identity scoped to document/attempt where applicable |
| EvaluationRun | run_id, dataset/config/code identities, mode, case outcomes, counts, report_artifact | Separate process consumes saved predictions and permitted labels; not a source of inference input |

## FieldProposal

Every source field has `value`, `status`, `raw_text`, `evidence` and nullable `normalization_rule`.
The public field schema supports the statuses below; the Extract mapper may not emit derived totals.

| Status | Value | Raw text and evidence | Meaning |
| --- | --- | --- | --- |
| extracted | Non-null, valid domain value | Reconstructed source text; at least one valid reference | A supported proposed value, not a correctness or approval verdict |
| missing | null | raw_text null; evidence empty | No occurrence after complete relevant source coverage |
| unreadable | null | Partial text or null; at least one observed region | Printed content is present but cannot be read reliably |
| ambiguous | null | Observable alternatives/text and supporting references | Sources or conventions do not determine one supported normalized value |
| derived | Reserved for later validated calculations | Input/formula references required in later schema | No source field or total is derived by Extract |

Missing required keys, unsupported statuses and a non-null unresolved field are contract failures.
A failed/unprocessed page is not evidence that a field is missing. Store usable partial observations
as diagnostics; do not manufacture a complete FieldProposal set for a failed attempt.

For an extracted field, at least one reference supplies recognized tokens or an explicit raw span.
`ambiguous` retains observable alternative text as well as evidence. `derived` remains an enum
meaning reserved for later schemas and is rejected by the Extract field validator.

Normalization rules are explicit identifiers such as a declared decimal-comma rule or day/month/year
date rule. Normalize from trusted source spans. Preserve the original text and rule identity. The
operator's declared convention is processing input; it cannot be copied from hidden source labels.
An extracted value differing from its raw text requires a recorded normalization-rule identity.
Two distinct supported occurrences with conflicting values produce `ambiguous`, retaining both
references. Repeated identical headers may support one header field without becoming duplicate rows.

### Domain values

- Vendor/name, document number and description are nonempty bounded strings when extracted. Collapse
  whitespace only where the recorded normalizer permits; preserve meaningful punctuation and names.
- Document dates are valid canonical `YYYY-MM-DD` strings when extracted. An ambiguous source date
  without reliable declared context remains null; parsing a string is not permission to choose DMY/MDY.
- Currency is a resolved three-letter code supported by the versioned convention/scale policy.
  No default comes from the OS locale. Unresolved symbols/codes/scales retain source evidence and
  a finding rather than an invented interpretation. The initial operator profiles explicitly
  declare the currencies/scales used by their development fixtures; unsupported ones stay visible.
- Money uses canonical signed decimal strings with exactly two fractional places for the supported
  initial scope. Quantities are signed decimal strings with their observed precision. Construct
  Decimal from strings and reject non-finite, float and exponent encodings at the public boundary.
  Normalization must not round a higher-precision printed amount into an invented two-place fact;
  unsupported precision remains unresolved. No subtotal/tax/total equation is evaluated in Extract.
- Findings contain `code`, `severity`, affected field/page paths, supporting references and safe
  explanation. Shape/reference/normalization findings are distinct from future business validation.

## CandidateExtraction v1

Required top-level keys:

- `schema_version`, `document_id`, `document_type`, `document_type_evidence`, `extraction_id`,
  `pipeline_id`, `attempt_id`.
- `vendor_name`, `document_number`, `document_date`, `currency` as FieldProposal records.
- `line_items`: ordered LineItem records with host-generated `row_id`, description, quantity,
  unit price, printed line total and source-order/page associations.
- `printed_subtotal`, `printed_tax`, `printed_total` as source FieldProposal records.
- `page_outcomes`, `findings`, `processing_outcome`, `proposal_only: true`.

The concrete T003 schema identity is `extract-v1`. Row source associations use required
`source_order`, sorted `page_numbers` and row-level `evidence`, in addition to the named fields.
Distinct rows cannot reuse the same source anchors; identical content at distinct anchors is valid.

`document_type` is `invoice` or `quotation` only after the boundary/type check succeeds.
`document_type_evidence` records the observable regions supporting that classification.
`extraction_id` equals the immutable candidate identity; `pipeline_id` identifies the selected
configuration/version manifest. `processing_outcome` is `complete` only for a published candidate;
an incomplete attempt has diagnostic observations but no complete candidate. Approval is unavailable.

### Host assembly boundary

T003 defines `CandidateEnvelope` as a host-only aggregate of source, document, proposed terminal
attempt, observations, mapping units, calls, currency policy, candidate manifest and typed candidate.
It checks cross-record identities, complete page/unit coverage, source membership, declared currency
support and repair eligibility. The service must validate this aggregate before publication; the
public CandidateExtraction shape alone cannot prove coverage of the accepted original.

All mapped field references in a model profile bind an actual supplied unit and successful call,
and the field role must be declared by that unit.
Host classification, row anchors and host findings may retain source-only references; these must
still resolve to the accepted observations. This prevents inventing model provenance for a boundary
classification performed before inference. Records use frozen models and nested tuples. Strict JSON
validation accepts UUID/UTC timestamp string encodings; trusted Python callers supply native UUID,
datetime and tuple values. Unsupported strings, booleans and numbers are never coerced into facts.

Envelope validation is a pure contract check, not database publication, transform computation or
semantic evidence verification. Trusted source resolution, normalization and journal operations
remain their later tasks. Geometry shapes retain invertible finite transforms; calculating/checking
the actual transformed corners belongs to the evidence resolver. Error strings hide input values;
future API/log adapters must also exclude input/context when serializing detailed error objects.

Rows use observed page/source positions and deterministic host ordinals for identity. Two rows with
identical text/amounts but different source positions remain two records. A continued row preserves
references to all contributing pages. A repeated table header is not a line item. An unresolved row
boundary is an explicit mapping failure/diagnostic, never permission to omit a row.

## Evidence and geometry

Evidence references bind `document_sha256`, `attempt_id`, `observation_id`, `page_number`, region/token
IDs, raw span and extraction method. The trusted resolver produces raw text and normalized boxes.
Each referenced ID must belong to that attempt's actual source universe. For model output, it must
also have been supplied to that precise MappingUnit call.

Canonical boxes satisfy finite `0 <= x0 < x1 <= 1` and `0 <= y0 < y1 <= 1`, measured in the displayed
page's top-left frame. Transform all polygon corners before constructing a bounding rectangle.
The page record retains MediaBox/CropBox or original image dimensions, PDF/image orientation,
actual bitmap width/height, render DPI, source frame and invertible preprocessing transforms.
JPEG orientation is normalized once and recorded. Do not accept a model's proposed coordinates.
Source-frame tags distinguish PDF bottom-left points, PDF top-left points and image top-left pixels.

Unrecognized OCR regions can support `unreadable` with region IDs even when no TextToken exists.
Do not discard a region solely because its score is low. Evidence membership/geometry checks are
mechanical; matching a box to the correct meaning remains a separate semantic audit.

## Mapping unit and merge invariants

Before model calls, freeze a unit manifest covering all observed regions/tokens. Units are header
fields, contiguous table-row groups or totals, scoped to one primary page and permitted adjacent
continuation context. Every source region/token has one primary coverage assignment; extra context
references may appear in multiple units. Coverage does not imply semantic correctness.

Each unit declares expected field roles, source ordering, evidence hash and applicable conventions.
Split only at complete observed region/row-group boundaries before inference. Never trim a prompt,
drop a page/row, or split one failure into unlimited new units after seeing the answer. An indivisible
unit that cannot fit its minimum schema/prompt/output allowance fails as `context_budget_exceeded`.

The compact provider response proposes roles/statuses and source spans. It supplies no trusted
document/page identities, coordinates, normalized monetary facts, approval or fixture IDs. The host
validates references, constructs typed proposals and normalizes explicit raw spans. A syntactically
valid but semantically wrong span remains a measurable extraction failure rather than being fixed
from labels. Invalid references are not accepted or silently converted to missing.

An optional second call repairs syntax/schema shape using the same unit and source universe. It
shares the remaining attempt deadline. Timeout, output truncation, semantic disagreement, invalid
evidence or lack of source coverage produce explicit failure and no extra semantic-repair loop.

Merging may produce document-level missingness only after all relevant units/pages succeeded.
Conflicting header/totals proposals stay ambiguous; source order controls rows, never hidden IDs.

## States and transitions

### Attempt

`created -> running -> succeeded | failed | interrupted`

- Terminal attempts are immutable summaries; later events may explain inspection but cannot rewrite
  their result. Each explicit retry creates a new attempt linked by `retry_of_attempt_id`.
- `succeeded` requires all required pages and units complete, valid candidate contracts and committed
  candidate publication. Field-level missing/unreadable/ambiguous values do not by themselves mean
  page processing failed. Such a candidate remains unapproved.
- `failed` records a technical, boundary, mapping or budget reason and any completed diagnostics.
- `interrupted` records lost execution ownership/incomplete work; acquiring the exclusive supervisor
  lock proves prior workers no longer hold it before startup changes unfinished attempts to this state.
  Startup never resumes or accepts an incomplete candidate. No automatic recovery is promised.

### Page and unit

Page: `pending -> observing -> observed | failed`. Method is `native` or the configured OCR provider.
Unit: `pending -> mapping -> mapped | failed`. Calls are preserved even when the unit fails.
A document with any failed/unprocessed required page/unit has an incomplete/failed attempt and no
complete candidate. Positive observation of one page never substitutes for another page's output.

### Document display

Display `received`, `processing`, `extracted` or `failed` from the selected/latest attempt, while
retaining the history. `extracted` means a complete proposed candidate, not approval or arithmetic
correctness. Review/correction/approval states and revision services belong to Review; the UI
exposes `approval_available: false` throughout Extract.

## Initial persistence schema

Create a reviewed Alembic baseline for `source_objects`, `documents`, `attempts`, `page_observations`,
`mapping_units`, `model_calls`, `stage_events`, `artifacts`, `attempt_artifacts` and `candidates`.
Detailed region/token arrays and typed candidates may be immutable JSON artifacts referenced from
these tables; avoid individual SQL rows for every OCR character in the first implementation.

Enforce foreign keys on every connection; unique `(attempt_id, page_number)`, `(unit_id, call_number)`
and `candidates.attempt_id`; content-hash/byte-count agreement for source/artifact reuse; finite valid
state transitions; and no candidate link to another document/attempt. A transaction publishes a
candidate manifest and terminal successful state together, after referenced files are complete.

The artifact root is operator-selected at startup, never selected through HTTP or a model response.
Resolve IDs to allowlisted internal paths; reject symlink/path escape and hash mismatch. Write
temporary and final artifacts on the same filesystem. Crash-created orphans remain unreferenced;
no automatic deletion or recovery action is introduced. Retain artifacts until an explicit local
cleanup decision; begin with synthetic/permission-cleared data rather than a private-data policy.

## Evaluation records

Public manifests identify source hash, record/family identity, split, document format/type, page count,
seed and transformations. Extraction inputs exclude fixture-only source/row identifiers and labels.
Independent observable labels distinguish latent values from what is printed/readable.

Per-case records retain document/attempt/config/run identities, execution state, field/status/row
outcomes, unsupported fills, durations/known usage and trace links. Every case remains in the report,
including unavailable providers and interrupted runs. Null usage is unknown, never zero.

Scorer v1 matches rows by whitespace-normalized description in source order; duplicate descriptions
pair with the earliest unmatched corresponding occurrence. It does not use correct amounts or hidden
row IDs to align predictions. Unmatched expected/predicted rows are false negatives/positives. Report
per-field measures on the declared matched/unmatched denominator and exact-document correctness
only when all required fields/rows/statuses match. Record this matcher before tuning; do not alter
it silently after failures. Semantic evidence support is a distinct inspected measure.


## Approved T026 raw quote contract — quotes-v3 (2026-10-21)

The existing FrozenUnit, host ProposedSpan/ProposedField/UnitResponse, field statuses and candidate
contracts remain unchanged. V1/offsets-v2 retain their original numeric-span raw responses.
Explicit quotes-v3 has separate strict raw quote/field/row/response records: id is a supplied handle,
text is a required nullable exact printed substring; fields have role/status/quotes, table rows
retain group and fields, and the top-level fields/rows keys remain required. Additional keys are
forbidden. Raw text/collections and output envelope use the existing finite caps.

The provider schema restricts ids with a dynamic enum covering the complete supplied evidence
universe. The host independently checks membership, status/reference presence, duplicate references,
role/group/order/coverage and table primary-region ownership. Missing has no quotes; extracted
requires non-null non-whitespace text; unreadable/ambiguous may cite a region with text=null.
For any non-null quote, require exactly one case/whitespace/punctuation/Unicode-preserving match
inside that handle's text. Zero or multiple matches (including overlaps) fail invalid_evidence.
No fuzzy match, trim, normalization, first occurrence choice or handle substitution is allowed.

Construct host start/end using decoded string/code-point positions and validate the anchored
proposal with the unchanged original span parser. The raw model response is retained separately
from a host anchoring record: policy version, unit input hash, raw-response hash, anchored-proposal
hash and the strict host proposal. Recompute/validate that record during saved proof readback;
unknown/failed/private-reasoning responses do not gain a successful anchor record.

Prompt revision and per-unit raw schema/template hashes identify quotes-v3. Complete counting
includes its dynamic enums and any repair prior. Shape repair retains the same frozen universe;
foreign/absent/non-unique or semantically wrong references are not eligible semantic repairs.
Mechanically unique evidence may still be wrong for a role, so semantic evaluation stays separate.
