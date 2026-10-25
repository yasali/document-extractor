# Implementation Plan: Extract

**Branch**: `main` | **Date**: 2026-10-18 | **Spec**: [spec.md](spec.md)

**Feature**: `specs/001-extract-documents`

**Status**: Design approved by the learner on 2026-10-18. No implementation task is approved by this plan.

**Input**: Approved Extract requirements and completed clarification: one invoice or quotation per
upload; reject bundled business documents. The learner ran the setup-plan script; the generated
template was inspected directly and reused without rerunning their setup command.

## Summary

**2026-10-23 Swedish-invoice amendment:** Add an explicit, versioned native rules path for
Swedish invoices with printed `Faktura` and matching `Fakturanummer` on each page. Parse only
uniquely source-backed header fields and rows; retain the payment slip as source context. The
existing English and audited OCR rules, saved runs and receipts remain unchanged. A rejected
alternative is translating `Faktura` to an English invoice heading and passing the whole source
through the English table grammar: its page join, Swedish dates and service rows would still be
unresolved, and it could mislabel receipts. The local UI may select the new rules automatically
only after an exact Swedish invoice heading is observed. Verification includes synthetic
positive/negative fixtures and a fresh attempt on the learner's retained PDF.

Build a local pipeline that preserves an uploaded original, observes each page through native text
or OCR, maps bounded source units into typed proposed fields, and shows those fields with source
highlights and explicit errors. Start with deterministic rules and 12 development documents before
measuring the existing local model through a new extraction-specific adapter. Expand the benchmark
only after the initial evidence is inspected. Approval, correction commits, final export, automatic
workflow recovery and later milestone behavior remain unavailable.

The important separation is source observation -> proposed field -> contract/evidence checks.
None of those stages alone establishes semantic correctness or approval.

## Technical Context

**Language/Version**: Python 3.12, selected in a new project-local uv environment. The Python used
by the installed Specify CLI is independent. Exact resolved versions belong in the future lockfile.

**Primary Dependencies**: FastAPI, Pydantic v2, HTTPX, Jinja2, multipart upload support, pdfplumber,
pypdfium2, Pillow, ReportLab, SQLAlchemy 2 and Alembic. PaddleOCR/native ARM64 CPU PaddlePaddle is
the primary OCR candidate; a separately verified Tesseract TSV adapter is the configured alternative.
The previous pinned tokenizer/model assets remain candidates, not newly certified capabilities.
No dependency or model is installed by this design step.

**Storage**: SQLite with short transactions, foreign keys and versioned schema; hashed original,
page, provider-output and candidate artifacts under ignored `var/`. Development inputs/manifests
and independent labels have separate access boundaries. No approval/revision tables yet.

**Testing**: pytest, focused real-adapter checks, Ruff and strict mypy after their scaffold exists.
Use deterministic provider fixtures for contracts and explicit opt-in real OCR/model probes.
Tests, evaluation and setup remain learner-run unless specifically delegated.

**Target Platform**: The existing ARM64 macOS machine, Python 3.12, CPU OCR and loopback Ollama.
Platform documentation was checked; actual runtime readiness remains unverified.

**Project Type**: One Python package, CLI, local FastAPI service and server-rendered preview UI.

**Performance Goals**: Establish per-stage timing/resource baselines before a latency claim. Proposed
finite limits in [research R7](research.md#r7--finite-initial-policy-defaults-not-measured-performance)
are operational ceilings, not measured speed or commercial quality. One processing attempt runs at
a time; the UI reads persisted progress while processing runs separately.

**Constraints**: Approved 20,000,000-byte/10-page inputs; per-page routing; complete source coverage;
explicit null/status semantics; no model-built geometry; at most two model calls per recorded unit;
local processing; no runtime downloads; protected evaluation; one reviewable implementation task
at a time. Dependency pins, platform imports, new model compatibility and overlays require evidence
before the affected path is called ready.

**Scale/Scope**: One local operator, one business document per upload, an initial 12-case development
subset and ten-case smoke set, then 120 records/six families with the approved 80/40 family split.
The full dataset is prepared through separate bounded tasks, never a reason to expose held-out data.

## Constitution Check

Gates apply before research and after design. PASS below means the design contains the required
constraints; it does not mean application checks have passed.

| Principle | Before research | After design | Evidence in design |
| --- | --- | --- | --- |
| I. Evidence and explicit field meaning | PASS | PASS | [Field/evidence contracts](data-model.md); trusted geometry; complete-unit coverage; missing distinct from zero |
| II. Declared arithmetic | PASS | PASS | Decimal-string inputs/outputs; explicit normalization; no computed totals or arithmetic verdict in Extract |
| III. Durable human decisions | PASS | PASS | Approval/export absent; complete candidate distinct from diagnostic partial pages; interrupted attempts retained; Review services deferred |
| IV. Protected evaluation | PASS | PASS | [Research R10](research.md#r10--evaluation-is-a-separate-consumer-of-saved-predictions); separate scorer; complete denominators; actual access limitations recorded |
| V. Spec-driven learner ownership | PASS | PASS | Approved spec; one clarification; design review before checklist/tasks/analyze; learner-run checks; local commits only |
| Local scope and bounded processing | PASS | PASS | Process isolation, finite budgets, inert rendering, identity-only HTTP paths, no hosted fallback or runtime browsing |

No constitution exception is proposed. The first real environment/OCR/model checks are operational
prerequisites, not already-passed design gates. A failed compatibility experiment stops the affected
task without weakening protected expectations.

## Project Structure

### Documentation (this feature)

```text
specs/001-extract-documents/
├── spec.md                     # approved requirements and clarification
├── plan.md                     # this design draft
├── research.md                 # choices, alternatives, sources and empirical gates
├── data-model.md               # contracts, relationships, states and invariants
├── contracts/interfaces.md     # future CLI/HTTP/provider contracts
├── quickstart.md               # staged verification guide; future commands labeled
└── checklists/requirements.md  # built-in requirements quality assessment
```

A custom design checklist and `tasks.md` are future reviewed workflow artifacts, not generated here.
The active local feature pointer is ignored; `docs/feature-register.md` preserves the shared path.

### Source Code (repository root)

The following is a proposed layout, not existing application code:

```text
pyproject.toml                  # distribution, CLI and tool settings
uv.lock                         # resolved versions after learner-run setup
configs/                        # rules/model profiles and versioned policies
prompts/                        # extraction/repair templates, never gold labels
src/extraction_workbench/
├── api.py, cli.py               # transport and operator entry points
├── contracts.py, config.py      # strict records and resolved immutable profiles
├── pipeline.py, worker.py       # orchestration and bounded child supervision
├── storage.py, artifacts.py     # journal transactions and hashed file publication
├── evidence.py, routing.py      # coordinate conversion and per-page decisions
├── mapping.py, normalization.py # rules/units/merge and declared field normalization
├── adapters/pdf.py              # native text and rendering boundary
├── adapters/ocr.py              # explicit Paddle/Tesseract providers
├── adapters/ollama.py           # extraction-owned provider contract and budget checks
├── fixtures.py, evaluation.py   # separate generation/scoring entry points
├── tracing.py                   # safe stage events and version manifests
├── templates/index.html
└── static/app.js, app.css
migrations/                     # initial attempt-journal schema, later changes reviewed
tests/
├── unit/
├── integration/
├── fixtures/
└── real_adapters/
data/manifest.json              # public provenance, not held-out answers
var/                            # ignored local artifacts and SQLite database
experiments/                    # portable outcomes; avoid committing raw private inputs
.github/workflows/checks.yml    # future deterministic checks; no real providers/held-out data
```

**Structure Decision**: Keep one package and shared services. Adapters isolate changing provider
APIs. Generation/evaluation execute in separate command contexts from the extraction runner, even
when their source lives in the same package. No imports or runtime dependency on `docs_assistant`.

## Processing and Data Flow

```mermaid
flowchart TD
  A[Upload and bounded container validation] --> B[Original and document record]
  B --> C[New attempt and exclusive supervisor]
  C --> D[Native text and bounded page rendering]
  D --> E{Usable native text?}
  E -->|yes| F[Native evidence]
  E -->|no| G[Explicit OCR provider]
  G --> H[Canonical page evidence]
  F --> H
  H --> I[Business-document boundary check]
  I -->|bundle or unresolved boundary| X[Visible failed attempt]
  I -->|one document| J[Rules or bounded model units]
  J --> K[Membership and normalization checks]
  K --> L{All required pages and units processed?}
  L -->|no| X
  L -->|yes| M[Proposed typed candidate and source preview]
```

1. Stream bytes to an application-owned temporary file while enforcing the actual byte count.
   Parse container metadata/content in a worker, enforcing pages and image/render dimensions before
   large allocations. An accepted container is not yet a classified invoice. Store original bytes
   by SHA-256 and create a UUID document record; filenames remain metadata.
2. Create a new attempt for each explicit process request. Its profile, conventions and versions are
   immutable snapshots. Reuploading identical bytes may share the source object but creates another
   document record; prior documents/attempts remain inspectable.
3. A supervisor obtains the process lock before accepting work. It runs one bounded page worker at
   a time; records source geometry, render transforms and native signals; invokes configured OCR
   only for pages requiring it. A required missing provider fails the page.
4. Apply the observable bundle/continuation policy before merging fields. Reject detected bundles;
   unresolved business-document identity fails explicitly. Preserve bundle and continuation cases
   in evaluation rather than claim universal detection of arbitrary noisy documents.
5. Rules and model profiles consume the same saved observation contract. Model units are declared
   before inference and cover every source token. A page can reference adjacent continuation/header
   context without deleting or duplicating legitimate rows. Unknown/overlong units fail visibly.
6. Validate types, required keys, statuses, source membership and spans, then reconstruct trusted
   evidence and normalize under recorded conventions. A valid reference may still be semantically
   wrong; the evaluator/human audit records that distinction.
7. Publish a complete candidate only when all required pages/units and contracts succeed. Missing
   fields may exist in a processed candidate. Failed pages/units expose diagnostic artifacts and
   an incomplete outcome, not a cropped successful candidate.
8. The UI polls progress, displays the source beside fields and highlights evidence. All results
   remain proposals. There is no approve, edit-commit, final-export or automatic recovery action.

## Persistence and Execution Boundaries

Use the entities and transitions in [data-model.md](data-model.md). SQLite transactions are short;
never hold a database transaction across parsing, OCR or inference. Enable foreign keys per
connection and retain schema/version identity through Alembic.

Files are written completely, hashed and atomically renamed within the artifact filesystem before
committing references. A candidate's manifest and successful attempt state commit together. Failed
publication leaves a failed/interrupted attempt or unreferenced orphan, never a successful result.
Database commits and arbitrary filesystem writes are not one atomic transaction.

The processing supervisor uses an exclusive OS file lock shared with its worker descendants.
Workers inherit the lock descriptor; a replacement supervisor cannot start while those workers
retain ownership. Do not unlink the lock inode. Only after acquiring ownership may startup mark
unfinished prior attempts interrupted. It does not replay stages. CLI/HTTP manual retry creates a
new attempt with a link to the earlier attempt. Process-group timeout cleanup must be tested,
including abrupt parent death; a Python thread timeout does not stop native code.

The independent Ollama service is not killed by worker cleanup. A timed-out request is a failed
call even if backend computation continues; inspect service readiness before a later retry. This
limitation is part of the trace, not an exactly-once or hard GPU-time guarantee.

## Interface and Configuration Decisions

See [interfaces](contracts/interfaces.md) for exact public command/route and exit/error semantics.
Operator CLI paths are trusted explicit local input; HTTP clients choose allowlisted profile IDs
and document/attempt IDs, never arbitrary filesystem paths or provider URLs. Bind the UI/API to
`127.0.0.1`; validate Host/Origin and require a same-origin nonce for writes. Treat all source/model
text as inert. The CLI calls services directly and does not need a browser session.

Provide future commands only for Extract: `doctor`, `fixtures`, `ingest`, `process`, `inspect`,
`eval`, `compare` and `serve`. The guide's `review`, `export` and `recover` are explicitly absent.
`inspect` returns labeled proposal/diagnostic data; it is not a final approved export.

Keep deterministic and model profiles distinct and identifiable. A missing OCR/provider is not a
license for silent fallback. Local model/tokenizer/model-directory paths are explicitly provisioned
and hashed; profiles cannot cause runtime acquisition. Policy defaults are defined once in research
R7 and copied into versioned configuration only by the future approved task.

## Verification and Delivery Sequence

This sequence informs later tasks; it does not authorize their execution now.

1. Review this design, then create/review the custom requirements-quality checklist, generate bounded
   tasks and run consistency analysis. Every task must name requirements, writable/protected paths,
   checks, expected output and one relevant learning checkpoint.
2. Establish packaging/tool settings and project instructions. Learner executes environment/dependency
   commands. Keep exact versions in the lockfile; do not upgrade the working model or Spec Kit.
3. Implement contracts, artifact/storage boundaries and independent labeled development fixtures.
   Inspect rendered labels before trusting them. Tests cover missing/zero/ambiguous and bad evidence.
4. Implement native text, bounded rendering, routing and real OCR adapter checks. Learner inspects
   at least ten overlays before field mapping is considered ready.
5. Establish deterministic field extraction and a separate scorer on the initial 12 cases. Retain
   the failures. Verify model schema/counting/termination/timeouts separately before model mapping.
6. Implement bounded model units, trusted normalization/merge, errors/traces and the preview. Compare
   profiles on fixed observations. Exercise partial-page, invalid-output, injection and retry faults.
7. Prepare the remaining corpus and protected split through a separately bounded task. Complete the
   milestone evidence/interview/teach-back checks without claiming an independent held-out grade.

The deterministic CI workflow is new work, not inherited infrastructure. It runs the reviewed
lockfile/static/mock-contract checks without real model/OCR assets or held-out material. Real-adapter
evidence remains a separate explicit local experiment; an excluded provider check is never a pass.

[Quickstart](quickstart.md) distinguishes commands that exist now from future application checks.
No `uv run extract-workbench ...`, application test or provider-readiness command has been executed.

## Requirement-to-Design Coverage

| Requirements | Design responsibility | Verification evidence required later |
| --- | --- | --- |
| EXT-001–004 | Ingestion, bundle policy, original/document/attempt identities | Content/size/page boundaries; bundles versus continuation; same bytes/new attempts |
| EXT-005–007 | PDF/OCR adapters, routing and canonical transforms | Native/scanned/mixed/rotated/crop-box fixtures; ten inspected overlays |
| EXT-008–011 | Strict candidate/field contracts and host normalization | Required nullable keys; missing/zero/illegible/ambiguous; decimal strings |
| EXT-012–013 | Evidence resolver and ordered row/continuation merge | Foreign/unknown spans; wrong-page boxes; repeated headings and legitimate duplicate rows |
| EXT-014–016 | Rules/model profiles, unit manifests and process supervision | First baseline; new schema compatibility; two-call cap; input/output/time bounds |
| EXT-017–020 | Attempt journal, partial diagnostics, preview and inert boundaries | Page failure; interrupted/manual retry; busy runner; keyboard/source display; injection |
| EXT-021–023 | Separate fixtures/scorer and portable reports | 12/10 initial cases; complete denominators; 120-record family split; access limitations |
| EXT-024 | Feature boundaries across every public interface | No approval/correction commit/export/recovery capability; proposals clearly labeled |

## Complexity Tracking

No constitution violation or special exception is proposed. The child supervisor and initial
journal are justified by bounded native processing and retained attempts. Distributed jobs,
LangGraph, agents in the product, vector search and approval infrastructure are excluded. If any
future task needs those additions, bring a separate requirement and alternative for review.


## Approved T026 amendment — quotes-v3 provider boundary (2026-10-21)

Learner explicitly approved the concrete quote-anchor experiment in docs/evidence/extract/T026.md
following two preserved incompatible offset-producing model runs. Requirements and default pipeline
are unchanged; this amendment applies only to the standalone explicit quotes-v3 experiment.

Retain original v1/offsets-v2 templates and numeric-span provider schemas. For quotes-v3 only,
use a separate strict raw response with role/status and quotes (required id/text keys; text nullable).
Build allowed id enums from every handle actually supplied in the unchanged frozen unit. A model
provides no authoritative offsets, geometry or normalized value. The host resolves a non-null quote
only when it occurs exactly once within its named source string, preserving all characters.
Reject foreign handles, absent/empty/non-unique matches and extra numeric/coordinate keys. Region
references with null text remain limited to unreadable/ambiguous statuses. Feed constructed offsets
through the original span/status/membership parser, which remains unchanged.

Keep raw model JSON separate from the deterministic host-anchored proposal; bind both hashes to
unit/input/source/request identities and an anchoring policy version. Unique anchoring proves a
mechanical location, not correct field meaning; independent literal/role checks remain unchanged.
Count the complete per-unit dynamic schema/enum plus instructions/source/wrapper/prior using the
same 4096/1024 budgets, no source pruning or splitting. Preserve shape-only repair eligibility,
all earlier failures and the finite eight-request experiment. T027 publication is not authorized.

Verification uses strict quote/enum/null/table/Unicode/duplicate/overlap/trace and revision tests,
existing regression/static checks and then one fresh learner-run actual probe. No dependency,
model/profile, corpus/scorer/threshold or default application change is part of this amendment.


## Approved T029 prerequisite extension (2026-10-21)

The learner approved the concrete extension after all twelve frozen T024 cases failed boundary-v1
before inference. Add explicit extract-boundary-label-pair-v2 alongside unchanged default v1.
Only a unique supported empty number label and immediate right-hand run on the same baseline
may be paired; require full existing number grammar and heading adjacency, original evidence,
no competing/intervening run and unchanged bundle/multipage checks. Unsupported layouts fail.
No global spacing/grammar widening or forced type.

ModelMappingStage accepts explicit policy and frozen source-plan digest; bind both in its code/
dataset version identities. Existing public/default routes remain v1. New model_development.py
validates operator-authored UnitDeclarations with freeze_mapping_units, presents saved source/region
views and freezes all-case plan/config/source/observation identities before inference. No automatic
layout planner or expected values. Missing groups retain an unresolved case, never a smaller corpus.

A separate learner-run command creates a new preparation directory; meaningful generation is not
delegated by implementation approval. After plan review, a new dedicated learner-run runtime copies
verified source/observation artifacts, explicitly rebinds attempt/source-artifact IDs, preserves
observation/region/token IDs and records old/new joins. Fresh manifests/attempts never mutate old
terminal attempts. Preserve all old baseline failures, model responses, non-invoked cases and
semantic errors with complete denominators. No label/scorer/prompt/model/limits/lock changes.
Mentor deterministic checks and disposable migrations are delegated; real runs remain learner-owned.


### Approved T029 vertical correction (2026-10-21)

The learner approved the precise v3 addendum after the saved source inspection showed stacked
labels/values and a remote type heading. Add explicit extract-boundary-label-pair-v3 alongside
unchanged v1/v2. Retain v2 associations, then resolve an empty supported number label only with
the immediately following unique geometric run below it, using existing label/value adjacency
(vertical gap and left alignment), full existing generic-number grammar and no intervening or
competing run. Require one supported standalone type heading on the page; it may be distant and
its original evidence is retained. Multiple/absent headings or competing candidate values stay
unresolved. All geometry/source/bundle/page checks remain. No global/default/parser grammar change.

A new editable draft selects v3 while preserving all original source-group/context declarations,
old draft and frozen catalog. Preparation and real inference remain learner-run after software
verification; the learner reviews prepared source groups before any inference command is run.


## Approved T031 inherited model-helper ownership (2026-10-21)

Learner approved the concrete T031 proposal including its named ollama.py addition. Keep the
stable processing-lock inode across abrupt supervisor death. ModelMappingStage passes the active
trusted lock descriptor to ModelProbe generation helpers, including eligible repair calls. An
optional host-only lock_fd parameter is validated/reasserted and inherited through pass_fds; it
is not serialized into HelperRequest, prompts or provider JSON. Never close/unlock the caller's
descriptor. Native and OCR ownership semantics stay unchanged. Independent standalone probes may
omit the descriptor. Invalid supplied descriptors fail before spawning.

Use controlled disposable parent-death/competing-owner/publication-crash tests and explicit linked
manual retries. Only after acquiring ownership may prior unfinished attempts be marked interrupted;
no stage replay, lock-inode deletion, orphan adoption or automatic recovery is introduced. Adapter
source changes require a new learner-run source-bound compatibility proof; all old proofs and
actual extraction outcomes remain immutable. No model/prompt/schema/profile/limit/lock changes.


## Approved T034 reporting amendment (2026-10-21)

Append explicit saved-report I/O/view/compare helpers around the unchanged frozen scorer. CLI eval
reuses api.evaluate_saved in a new score-v1/ subpack, preserves an identical report-ID root copy for
legacy readers and publishes report-v1.json plus outer READY last. Partial/reused outputs cannot
become complete. Keep original input/scorer/operation identities separate from reporting-code
identity; do not recompute row matches or change existing metrics. Aggregate only known duration/
usage with coverage/unknown identities; semantic support remains unassessed.

CLI compare adds explicit --baseline-dir/--candidate-dir locators alongside required run UUIDs.
Read only verified report/provenance members, not labels or extraction inputs. Match complete
source/case/split/label/scorer identity; report intentional configuration/provider/model/code and
observation differences. Same-run deltas are zero; unknown quantities have null deltas. Compare
never mutates a saved run or infers a controlled experiment from different provenance. Detailed
exit/report contracts are recorded in contracts/interfaces.md and T034.md. All new tests use
independent synthetic records; actual initial evaluation/comparison remains learner-owned T035.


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


## T043 delegated remediation — audited stacked OCR (2026-10-23)

Requalify current OCR using new actual geometry/routing packs and a separate delegated mentor
review. Keep the strict audit gate and historical packs intact. Add an explicitly selected
AuditedStackedRoutedPipeline and audited_stacked_rules owned worker using stacked field
association plus current audit identity. Legacy routes/defaults remain stable. No source
box is subdivided from character guesses: span references retain their actual provider box.


## T044 delegated robust stacked-v2 policy (2026-10-23)

Explicit stacked-v2 uses boundary label-pair-v4, excludes recognized field labels from
competing identifier runs, allows vertical OCR box overlap up to one quarter of the smaller
text height, retains unreadable monetary labels as null with evidence/finding, and treats
prose beside an actual pagination marker in the bottom10% margin as context. Original
stacked-v1 and legacy remain selectable; no source or label/scorer changes.


T044 masked-number amendment: Source visual inspection identified hatch-masked totals OCR
reads as bars/l/I. In robust stacked mapping only, two or more bars with exclusively OCR
confusable stroke glyphs yield unreadable/null with preserved raw evidence. Invalid other
number text remains ambiguous; no arithmetic fills a printed value.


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
