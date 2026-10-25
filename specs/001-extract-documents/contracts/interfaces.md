# Extract interface contracts

**Status**: Design approved by the learner on 2026-10-18. None of the application commands/routes below exists yet.
See [data model](../data-model.md) for records and [research](../research.md) for policy defaults.

## Shared service boundary

**Swedish-invoice amendment (2026-10-23):** The existing `invoice` candidate type also admits
a versioned Swedish invoice rule result. The classification must retain printed type/number
evidence, reject conflicting page identities and receipts, and preserve source-backed
normalization rules for Swedish month dates, decimal-comma money and printed SEK words. The
HTTP and CLI shapes do not change. An unsupported layout remains an explicit failed attempt.

Both CLI and HTTP use extraction-owned services for ingest, attempt creation, bounded processing,
inspection, preview resolution and capability reporting. The extraction runner accepts document IDs,
an immutable resolved profile and source artifacts. It accepts no label directory, hidden fixture IDs,
arbitrary provider URL or document instruction as executable behavior.

Evaluation invokes the runner on permitted documents and scores saved results separately. Generation
constructs independent fixture expectations; neither service is called by the mapper. This is an
application contract, not a claim that the current OS permissions isolate every Python process.

## Future CLI

Entry point: `extract-workbench`; intended invocation after implementation:
`uv run --locked extract-workbench COMMAND`. Standard output contains the bounded result/IDs;
diagnostics go to standard error. `--help` is side-effect free. No command installs dependencies,
downloads models, starts a hosted service, edits gold labels or enables approval.

| Command | Inputs | Observable result and side effects |
| --- | --- | --- |
| `doctor [--config CONFIG]` | Optional trusted operator profile path | Read-only dependency/provider/model-file/version/capability report; no inference, acquisition or database initialization |
| `fixtures --split dev` | Approved development generator configuration | Generate the scoped development documents, observable labels and public provenance; no held-out path lookup or automatic full-corpus expansion |
| `ingest --file FILE` | Explicit local operator file | Enforce container/byte/page bounds; retain accepted original; print document ID/content hash and accepted/rejected container result |
| `process --document DOC_ID --config CONFIG [--retry-of ATTEMPT_ID]` | Existing document and approved operator profile | Print new attempt ID, execute in foreground under the shared supervisor and print complete/failed outcome; retain earlier attempts |
| `inspect --document DOC_ID [--attempt ATTEMPT_ID]` | Existing identities | Read-only history, fields/statuses, page methods/errors, evidence/trace/artifact identities; labeled proposal/diagnostic data |
| `eval --split smoke\|dev --config CONFIG` | Versioned permitted dataset/profile | Separate scorer saves complete run/report artifacts, all case outcomes and denominators; no policy/label edits |
| `compare --baseline RUN_ID --candidate RUN_ID` | Two retained compatible run identities | Read-only case/field/slice differences and configuration changes; incompatible comparisons are explained |
| `serve [--port PORT]` | Local port, default 8001 | Start the preview/API on 127.0.0.1; no occupied-port takeover or dependency acquisition |

`CONFIG` is a trusted local operator input, resolved to a validated profile and canonical hash before
processing. Each process request freezes that profile/conventions. Browser callers select only an
allowlisted profile ID. `--retry-of` must reference an earlier attempt for the same document; retry
never overwrites it. Ingest acceptance means the container is valid, not that its business type or
fields have already been classified.

`review`, `export` and `recover` are absent in Extract and must be rejected as unsupported commands.
Raw proposal inspection is clearly labeled and is not an approved final export.

### Exit semantics

| Exit | Meaning |
| --- | --- |
| 0 | Requested operation/report completed under its declared checks; not a claim of field accuracy or approval |
| 1 | Rejected document or failed processing/check/artifact operation; retained evidence identifies the reason |
| 2 | Invalid command usage or configuration; no processing started |
| 3 | Explicitly required capability/provider unavailable or incompatible |
| 4 | Another supervisor owns processing; no competing attempt started |
| 130 | Operator cancellation; retain interruption/cancellation evidence |

Evaluation exit 0 means the report completed and its declared mandatory software/expected-error
checks passed. An ordinary wrong/missing field remains a scored failure even before an accuracy
gate exists. Unplanned unavailable providers or incomplete execution cannot be promoted to a real-
quality pass; preserve their records and return 3 or 1 respectively. Expected fault fixtures can
pass their error-behavior check while recording that no successful extraction occurred.

## Future HTTP and browser surface

Bind only to loopback. Reject unapproved Host/Origin values and require a session nonce on browser
writes; permissive CORS is not write protection. CLI services operate locally without that browser
transport. Request JSON rejects extra keys. No endpoint accepts an arbitrary local path or URL.

| Method/path | Request | Result |
| --- | --- | --- |
| `GET /health` | None | Server responsiveness only; never model/readiness/quality proof |
| `GET /api/capabilities` | None | Read-only safe capability/version status; no downloads or inference |
| `POST /api/documents` | Bounded multipart file | 201 with document/content IDs, detected media type and `received`; content/size rejection uses the error envelope |
| `POST /api/documents/{document_id}/attempts` | `profile_id`, optional declared number/date/currency conventions, optional `retry_of_attempt_id` | 202 with new attempt ID and polling location after ownership/record creation; 409 if processing is busy |
| `GET /api/documents/{document_id}` | None | 200 with original metadata and attempt history; 404 unknown ID |
| `GET /api/attempts/{attempt_id}` | None | 200 with progress/outcome/findings and complete proposal if available; failed attempt is still a successful inspection response |
| `GET /api/attempts/{attempt_id}/pages/{page_number}/preview` | Valid associated identity/page | Image for that attempt's page with declared dimensions; 404 if unavailable; never arbitrary file access |
| `GET /api/attempts/{attempt_id}/evidence/{reference_id}` | Valid associated reference | Trusted source metadata, raw text and region/transform details; 404/422 for invalid membership |
| `GET /` and `GET /documents/{document_id}` | None | Escaped source/field preview, labeled controls, keyboard access and text statuses |

Every candidate/progress response exposes `proposal_only: true` and `approval_available: false`.
There are no correction/approve/export/recovery routes. Page failures show incomplete diagnostics;
the UI cannot show a failed-page subset as a completed document. Source previews and raw field text
remain inert; a document containing links or markup cannot execute them or request approval.

A backend provider failure after attempt creation is recorded on that attempt and observed through
the polling response. HTTP 202/200 describe transport/inspection success, not successful extraction.
Database/worker startup failure before an attempt can be recorded returns a safe 503 error.

## Error envelope

Use `code`, safe `message`, `stage`, nullable `document_id`, `attempt_id`, `page_number`, `unit_id`,
nullable `limit_name`, `configured_limit`, `observed_value`, and boolean `retryable`.
Errors contain no provider traceback, credential or full private input. A retryable error still
requires an explicit new process request; it does not grant an automatic retry loop.

| Error family | Examples | Meaning |
| --- | --- | --- |
| Input | `unsupported_media`, `corrupt_document`, `encrypted_document` | No supported usable container |
| Bounds | `upload_too_large`, `page_limit_exceeded`, `pixel_limit_exceeded`, `stage_timeout`, `context_budget_exceeded`, `response_limit_exceeded` | Identify the actual bound and stage; no truncation |
| Business boundary | `multiple_documents`, `unclassifiable_document` | Reject bundle or unresolved business-document identity; no automatic splitting |
| Observation | `provider_unavailable`, `invalid_geometry`, `no_usable_text` | Required page observation failed |
| Model | `model_incompatible`, `invalid_model_output`, `invalid_evidence`, `output_truncated` | Preserve response/call evidence; never quietly accept |
| Execution/storage | `processing_busy`, `attempt_interrupted`, `artifact_write_failed`, `artifact_hash_mismatch`, `journal_write_failed` | Safe visible failure; no false completion |

Synchronous upload HTTP errors use 413 for byte/page/pixel excess detected at ingress, 415 for
unsupported media, 422 for corrupt/encrypted/unclassifiable content, 403 for invalid write origin,
404 for unknown identity and 503 for unavailable infrastructure. Processing-stage errors live in
the attempt envelope after an accepted 202. Unit/field findings that preserve a valid candidate
remain findings; failed required pages/units prevent publication.

## Provider and adapter boundary

### Native/render/OCR observation

Adapters consume an accepted source artifact plus one-based page, geometry policy and remaining
deadline. They produce immutable PageObservation/SourceRegion/TextToken records or a typed error.
The parent owns timeout enforcement; native parser/engine code runs in a child process. Validate
dimensions before allocation and actual output afterward. Engine selection and local assets are
explicit and hashed. Score values are engine signals, not calibrated field correctness.

### Model unit request/response

The request binds unit/source/config identities, an ordered evidence universe, declared conventions,
compact output schema and counted prompt. It contains no gold labels or full machine paths. The
model proposes field roles/statuses and allowed text spans/IDs; host code supplies raw-text integrity,
geometry, normalization and all application identities. Additional fields/coordinates are invalid.

Initial and eligible repair requests must fit the full-context equation in research R7, each with
the same recorded source universe and remaining document deadline. Preserve raw bounded output,
finish reason, elapsed time and known/unknown usage. A repair is allowed only for syntax/schema
shape; it cannot cure semantic disagreement or foreign evidence. No semantic output is silently
replaced from deterministic results, source labels or hidden fixture values.

New extraction compatibility records must bind model/provider/tokenizer/prompt/schema/policy hashes
and observed counting/termination/cancellation behavior. Documentation Assistant's compatibility
record is historical evidence only. An absent extraction record blocks model-profile readiness;
rules/native paths remain independently testable where their required capabilities exist.

## Acceptance mapping

- Ingest/identity/boundary errors: EXT-001–004, SC-001, SC-008.
- Page/geometry/proposal inspection: EXT-005–013, EXT-018, SC-002, SC-003, SC-005.
- Provider calls, finite bounds and interrupted diagnostics: EXT-014–020, SC-004, SC-008.
- Separate fixtures/eval/compare contracts: EXT-021–023, SC-006, SC-007.
- Absent approval/export/recovery and proposal-only responses: EXT-024, SC-005, SC-008.


## Approved T026 versioned quote provider experiment (2026-10-21)

Only the standalone explicit quotes-v3 variant uses the new raw shape. Default v1/offsets-v2
numeric-span contracts and all public CLI/API/application interfaces remain unchanged.

Quotes-v3 returns required top-level fields/rows, ordered role/status/quotes fields and table group/
fields rows. Each quote has required id and nullable text; it supplies no start/end, coordinates,
value or approval. The actual supplied handle universe is encoded as an id enum in the per-unit
schema and independently checked by the host. Missing has no references; null text is limited to
unreadable/ambiguous region references. Non-null text must have one exact occurrence in its handle;
unknown handles, empty/absent/multiple matches and forbidden keys fail explicitly.

The host constructs half-open offsets, applies the existing span/status/membership checks and
retains a separately hash-bound anchored proposal beside unchanged raw output. A successful
location match is not semantic certification. All existing independent probe literal/role checks,
full-input/output/deadline limits, same-unit shape-only repair and serial eight-request cap remain.
No semantic repair or provider fallback is introduced. Saved proofs bind selected raw schema,
revision, raw output, anchor-policy/unit/proposal identities and current code/lock/model/tokenizer.

Learner real_model execution uses explicit quotes-v3 and fresh output only after committed tooling
and deterministic verification. Missing capability or failed mapping remains unavailable, with
both prior negative runs preserved. This amendment does not authorize T027/default model mapping.


## Approved T029 fixed-observation interface (2026-10-21)

check_document_boundary gains an explicit policy selector defaulting to extract-boundary-v1.
extract-boundary-label-pair-v2 pairs only a unique empty supported number label with the immediate
right-hand source run on its baseline, preserving existing grammar/heading/coverage/bundle checks
and both original references. Returned success and failure decisions name the selected policy.

ModelMappingStage's explicit boundary policy and nullable source_plan_sha256 bind the code/dataset
version identities; default callers remain unchanged. An opt-in source-plan digest must match the
validated all-case plan. Declarations remain supplied before calls, never inferred from responses.

The standalone model_development module provides catalog, prepare and run operations, with explicit
source READY/plan identities and fresh output paths. Catalog exposes saved text/regions/tokens and
retained source images plus an unresolved all-case declaration template. Prepare validates an
operator-authored plan against all frozen sources/observation hashes/current profile, checks complete
coverage and emits a hash-bound review pack. Run requires that prepared digest and explicit review
acknowledgment, current compatibility proof/profile and a new dedicated runtime. No label access,
OCR rerun or public API/CLI wiring. Run artifacts retain all intended outcomes, old/new identity
joins, copied evidence hashes, responses and terminal predictions; exceptions leave explicit
incomplete/non-invoked outcomes. Independent scoring remains a separate learner operation.


### T029 approved vertical v3 selector

BoundaryPolicy additionally accepts extract-boundary-label-pair-v3. V1 remains default and v2
retains its existing behavior. V3 retains v2 anchors and can replace an unresolved empty generic
number-label anchor with label+immediate-below-value+unique-page-heading evidence. Use existing
label/value _adjacent tolerances, existing generic-number fullmatch and unique isolated runs;
other/competing runs and multiple or absent standalone headings do not gain a synthetic identity.
Returned success/failure policy identity, source-plan digest and per-case declaration digest bind
the selected experiment in ModelMappingStage. No original observation/draft/catalog rewrite.


## Approved T031 model-helper lock binding (2026-10-21)

ModelProbe.invoke and run_unit accept optional trusted lock_fd for in-process supervision only.
Validate integer descriptor scope, regular single-link inode and nonblocking exclusive ownership
before spawning; reject invalid/competing descriptors with model_invalid_lock. Inherit the same
open-file description in the owned helper. The caller retains descriptor ownership; never unlock
or close it. The parameter is absent from HelperRequest/provider data and model authority.

ModelMappingStage holds OwnershipLock and forwards its descriptor on every initial/eligible repair
helper call. Standalone inspect/compatibility operations can omit it. Helper exit releases its
inherited reference; supervisor death alone does not release a still-live helper's ownership.
Current adapter readiness needs a fresh source-bound proof after this addition. Historical proofs
and runs remain unchanged; backend compute-stop, automatic replay and exactly-once processing are
not established by lock inheritance.


## Approved T034 additive reporting/compare interface (2026-10-21)

CLI eval keeps its existing explicit input/output/split/config options. The new private output
root contains unchanged legacy score-v1/ publication, an identical root-level report-ID JSON for
existing readers, additive report-v1.json and a last-written outer READY. Scorer-v1 classes,
matcher, counts and execution status remain unchanged. Command outcome additionally fails ordinary
wrong/missing fields/rows as exit1, retains required unavailability3 and invalid input2, and honors
only explicit matching expected-error controls without calling failed extraction successful.
Report generation/command outcome/quality remain distinct; quality_gate stays not_assessed.

compare --baseline RUN_ID --candidate RUN_ID --baseline-dir DIR --candidate-dir DIR resolves only
those explicit roots, verifies IDs and report/provenance member hashes and prints structured JSON.
It performs no label lookup, scoring, extraction, provider call, filesystem search or input write.
Both legacy receipts and additive receipts are accepted. Validation scope is report/provenance
members, not a claim that compare independently revalidated label-file bodies. Compatibility uses
selected dataset/split, complete case/source/family/source-kind/smoke and label-version/digest joins,
scorer/metric semantics. Configuration/code/model/prompt/provider/normalizer/observation changes
are explicit differences/confounders, not required identical. Missing resource metadata stays null
with coverage counts. Incompatible identities return2 and reasons/no deltas; corrupt/read/hash
failures return1; a completed compatible comparison returns0 even for a worse candidate. No new
accuracy pass, approval or semantic evidence certification follows.


## Approved T041 — opt-in stacked native mapping (2026-10-22)

Learner approved T041. Add `StackedNativePipeline` and a distinct owned `stacked_rules` worker
operation using `extract-stacked-native-rules-v1`; public `process --native-layout stacked-v1`
selects it explicitly. Omission uses the existing legacy pipeline; API/UI remain unchanged.
Manifest code identities bind stacked pipeline/worker/rules and the existing vertical-v3 boundary.
Profiles, dependencies, public candidate contracts and labels stay unchanged. No automatic
OCR/model fallback.

Pair explicit header labels with a unique source run on the same baseline to the right or
immediately below. Same-baseline centers differ by at most half the smaller text height; gap
is at most twelve text heights. Below-value left edges differ by at most two text heights and
vertical gap is at most three heights. Reject competing associations and shared value runs;
never choose by expected value. Inline labels retain exact source spans. A label with no unique
value fails explicitly. Roles normalize through the existing normalizer.

An unlabelled supplier requires exactly one alphabetic multiword heading before the first
explicit field/table, within four text heights of the unique business-type heading. Preserve
source evidence and a warning about inferred role. Multiple candidates reject. Unknown nonnumeric
prose after totals can be retained as context only with an evidence-bearing warning; label-like,
numeric, monetary and table content is not silently reclassified as prose. Keep full region
coverage, old table/continuation assembly, missing/zero/unreadable/ambiguous semantics and printed
amounts. Existing old policies, tests, corpora, profiles, gates and failed runs are protected.

Use independent synthetic layouts for new tests and the existing deterministic/static checks.
Replay all80 saved native observations without reading expected labels or publishing candidates.
No full corpus accuracy claim or actual provider inference follows from this diagnosis.


## T043 explicit audited stacked routing (2026-10-23)

`process --native-layout stacked-v1 --ocr-audit COLLECTION --ocr-review REVIEW
--ocr-review-sha256 SHA` selects the audited stacked routed pipeline. All three audit inputs
are required together; invalid/stale audit fails before processing. Without audit arguments,
stacked remains native-only. New worker operation `audited_stacked_rules` binds audit plus
source/document/attempt/profile/observations. Both parent and worker validate current audit
and distinct rules/boundary version. No API/browser selection change.


## T044 delegated robust stacked-v2 policy (2026-10-23)

Explicit stacked-v2 uses boundary label-pair-v4, excludes recognized field labels from
competing identifier runs, allows vertical OCR box overlap up to one quarter of the smaller
text height, retains unreadable monetary labels as null with evidence/finding, and treats
prose beside an actual pagination marker in the bottom10% margin as context. Original
stacked-v1 and legacy remain selectable; no source or label/scorer changes.


## T050 — Explicit live LLM extraction (2026-10-25)

User authorized a local LLM browser solution on `codex/llm-extraction`, with later review/merge.
Add an explicit model pipeline consuming all native/OCR page observations automatically. One
document-scoped unit may cover all accepted pages (at most ten); legacy adjacent-unit constraints
remain unchanged. The model classifies invoice/quotation versus unsupported/bundled input and
selects source-backed fields/ordered rows, without invoice-layout mapping rules. Host code owns
exact quote anchoring, geometry, normalization, identities, full-input budgets and publication.
No automatic rules fallback, semantic retries, approval or export. Retain request/response/call
evidence and explicit failures. Reuse existing local assets; no downloads or hidden-label input.
See [T050 evidence](../../../docs/evidence/extract/T050.md).
