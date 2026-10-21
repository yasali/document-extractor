# Extract research and design decisions

**Date**: 2026-10-18
**Status**: Design approved by the learner on 2026-10-18; no dependency installation or runtime probes performed.
**Inputs**: Approved [specification](spec.md), ratified constitution, project guide, actual
Documentation Assistant source and official documentation. The planning workflow's research
subtasks were read-only; they created no application code or infrastructure.

## Decisions

### R1 — One Python package with shared services

**Decision**: Python 3.12, uv/lockfile, FastAPI, Pydantic v2, Jinja2 and modest JavaScript.
The package is `extraction_workbench`; the distribution is `document-extractor`; the CLI is
`extract-workbench`. CLI and HTTP entry points share typed services. A single local processing
supervisor is sufficient; no broker, runtime agent team or workflow graph is introduced.

**Rationale**: These conventions match actual earlier work while leaving extraction-owned
contracts separate. Strict validation requires explicit rules for decimal strings and statuses;
library strict mode alone does not establish source correctness.

**Alternative**: A separate frontend and distributed task queue add deployment boundaries without
serving the single-user Extract scope. Copying the whole earlier application imports search and
answer-generation assumptions.

**Evidence**: Previous `pyproject.toml`, `api.py` and `contracts.py`; [Pydantic strict mode](https://docs.pydantic.dev/latest/concepts/strict_mode/),
[FastAPI background task guidance](https://fastapi.tiangolo.com/tutorial/background-tasks/).
Exact package pins will be recorded only after learner-run dependency resolution; no lockfile exists.

### R2 — Native text and rendering are separate adapters

**Decision**: pdfplumber supplies native words/characters and pypdfium2 supplies bounded rendering.
Both run inside terminable page workers. Canonical evidence uses the normalized top-left display
page frame, including declared crop and rotation transforms.

**Rationale**: Text-only extraction cannot support inspectable regions. Render dimensions must be
checked before bitmap allocation; all four polygon corners must be transformed before computing
the enclosing canonical box. Preserve original observations as well as transformed coordinates.

**Alternative**: OCR for every page discards useful digital text and costs processing time. Native
text for every page fails on scans. A single document-level routing decision fails mixed PDFs.

**Evidence**: [pdfplumber](https://github.com/jsvine/pdfplumber),
[pypdfium2 platforms](https://pypdfium2.readthedocs.io/en/stable/platforms.html),
[page rendering/position API](https://pypdfium2.readthedocs.io/en/stable/python_api.html).

### R3 — Explicit local OCR provider with a verified fallback option

**Decision**: PaddleOCR with the native ARM64 CPU PaddlePaddle runtime is the primary candidate;
Tesseract TSV is an explicitly configured alternative if the primary candidate fails its platform
gate. Never switch silently. Require locally provisioned, identified model/language files and
disable runtime downloads. Begin with English, straight-page OCR and externally recorded cardinal
rotation; disable nonlinear unwarping until an inverse geometry mapping is proven.

**Rationale**: Official PaddlePaddle macOS instructions currently list ARM64 and Python 3.12 among
supported combinations. That documents platform support, not an installed working environment.
Paddle OCR exposes boxes/text/scores; Tesseract TSV exposes word geometry. Preserve low-quality
regions so illegible printed text is not mistaken for absent text.

**Alternative**: A source build, Rosetta environment or hosted OCR adds unapproved cost/complexity.

**Evidence**: [PaddlePaddle macOS installation](https://www.paddlepaddle.org.cn/documentation/docs/en/install/pip/macos-pip.html),
[PaddleOCR pipeline API](https://www.paddleocr.ai/main/en/version3.x/pipeline_usage/OCR.html),
[Tesseract installation](https://tesseract-ocr.github.io/tessdoc/Installation.html),
[Tesseract TSV output](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html).
The currently documented runtime version is not an instruction to install or upgrade; pin the
combination that passes the separately approved learner-run experiment.

### R4 — Routing signals are a versioned heuristic

**Decision**: Native routing policy v1 requires at least 20 non-whitespace characters, three words,
98% printable characters, no non-finite/out-of-page boxes and no clear corrupt-text signal.
Otherwise attempt OCR. Preserve the native observations and the routing reason. Sparse valid
pages may therefore use OCR. A page with no usable native or OCR evidence remains visible as
`no_usable_text` and blocks a complete candidate; do not silently discard a possibly blank page.

**Rationale**: These are proposed design thresholds to test on development fixtures, not proof that
a hidden text layer matches the visible document. Include sparse pages, corrupt/stale text layers,
rotation and image-only pages in the routing/overlay checks. Do not tune on held-out data.

**Alternative**: Merely checking for any text accepts broken hidden layers; OCR-first ignores usable
native evidence. Subtler native/visible disagreement remains a measured limitation.

### R5 — Reuse provider protections, replace the answer contract

**Decision**: Retain the existing local Ollama model as the candidate and reimplement an extraction-
owned provider boundary. Reuse loopback-only transport, no redirects/proxy inheritance, identity
verification, full-prompt counting, finite deadlines, bounded response bytes and unknown-usage
handling. Do not import the earlier generator, passage schema or ranked-context omission behavior.

**Observed evidence**: In the neighboring repository, `configs/model-manifest.json` identifies
`qwen3:4b-instruct-2507-q4_K_M`, Ollama 0.40.3, tokenizer revision
`cdbee75f17c01a7cc42f958dc650907174af0554` and tokenizer library 0.23.3. Its model digest is
`0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`.
The manifest says compatibility is unverified, while `configs/generator-compatibility.json` records
passing documentation-specific probes dated 2026-10-16. Those probes bind a passage-selection schema,
4096-token context and 512-token output. They do not transfer to extraction or prove current service
availability. The old generator rejects larger budgets and any repair allowance.

**Alternative**: Reusing that compatibility hash would falsely certify a new schema. Copying its
lowest-ranked-span dropping would silently remove invoice evidence. Increasing context from a
model-card maximum would substitute advertised capacity for measured local capacity.

**Evidence**: Previous `generator.py`, `context.py`, `provider_output.py` and `contracts.py`;
[Ollama generate API](https://docs.ollama.com/api/generate),
[Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs),
[Qwen model card](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507).

### R6 — Bounded source coverage and compact model units

**Decision**: Before inference, partition each page into recorded header-field, table-row-group and
totals units. Every source token has a declared primary unit; repeated headers and necessary adjacent
page context may also be referenced. Units contain complete source regions and preserve order.
An indivisible over-budget unit fails explicitly. Record a coverage manifest; a field can be called
document-level `missing` only after all relevant units/pages have been examined.

Use a compact unit-specific provider schema containing roles, statuses, evidence IDs and text spans.
Trusted host code reconstructs raw text, coordinates and identities and applies declared numeric/date
normalization. The model cannot supply authoritative boxes, document IDs, approval or hidden fixture
identities. One initial call and one syntax/schema repair are allowed per recorded unit; repaired
prompts use the same source universe and remaining attempt deadline. Unknown evidence, timeouts,
output truncation and semantic disagreement do not receive an extra call disguised as repair.

**Rationale**: Nested whole-document output can exceed the earlier model's tested budget. A unit
manifest makes splitting auditable without dropping rows or creating an unbounded retry loop.

**Alternative**: Whole-document calls are simpler but can exceed input/output capacity; arbitrary
token truncation violates coverage. If fresh compatibility probes cannot fit even the compact
schema, stop with `model_incompatible`; a larger-budget experiment needs an explicit new decision.

### R7 — Finite initial policy defaults, not measured performance

| Bound | Proposed initial value |
| --- | --- |
| Upload/page limits | 20,000,000 bytes; 10 pages, inclusive, as approved |
| PDF render | 200 DPI; 12,000,000 pixels/page; 6,000 pixels/side |
| Processing concurrency | One attempt and one page/model worker at a time |
| Native/render/OCR page deadline | 60 seconds total, including any cardinal-rotation trials |
| Orientation trials | At most four cardinal rotations sharing the page deadline |
| Whole attempt deadline | 900 seconds, remaining time propagated to every stage/call |
| Model call deadline | 90 seconds, also capped by remaining whole-attempt deadline |
| Model transport connect/write/pool | 2 / 10 / 2 seconds |
| Model context/output reserve | 4,096 total / 1,024 output tokens |
| Evidence text per unit | At most 2,000 tokens, further reduced by full rendered-prompt fit |
| Provider response envelope | 262,144 bytes |
| Sampling | Temperature 0; all settings recorded |

**U1 amendment, learner-approved with T003 on 2026-10-18**: text/collection caps are now
specified as `extract-limits-v1` in [the data model](data-model.md#approved-text-and-collection-limits--extract-limits-v1).
They cover vendor/document-number/description text, raw field text, page text/regions/tokens
and document rows. They are inclusive resource guardrails with explicit failure rather than
trimming, not measured performance or accuracy thresholds. T004 records the policy identity.

The initial and repair requests must each satisfy `rendered_prompt_tokens + verified_overhead +
output_reserve <= context_limit`. The output reserve differs from the old adapter and therefore
requires new probes. No extraction compatibility or speed result exists yet. The page deadline
ends page observation work; later model mapping uses the call and whole-attempt deadlines.

Parent supervision terminates/reaps timed-out child process groups; a coroutine timeout alone is
insufficient for a hung native parser. Cancellation closes provider IO but may not immediately stop
computation inside an independently running Ollama service. Record this limit; do not kill the
user's provider service. Reject an oversized render before allocation rather than lower resolution
silently. Bound actual image dimensions before full decoding and recheck afterward.

**Alternative**: Unbounded processing can hang the local UI. These initial limits can be changed by
reviewed, recorded development experiments; changes never silently amend acceptance expectations.
See [Python 3.12 subprocess](https://docs.python.org/3.12/library/subprocess.html).

### R8 — Durable attempt journal without the Review workflow

**Decision**: SQLite/SQLAlchemy with Alembic schema history stores document/attempt/page/event/call/
artifact records; immutable source and candidate artifacts live under an ignored local root.
Publish complete hashed files before a short transaction references them. A complete candidate
is visible only when its manifest and terminal outcome commit together. Orphan files are never
completion evidence. Enable foreign keys for every database connection.

One supervisor holds an exclusive OS lock; workers inherit ownership until they exit. This prevents
a second CLI/server from racing an active orphan worker after supervisor death. Do not unlink the
lock file while owners are active. After acquiring exclusive ownership, recognize unfinished prior
attempts as interrupted; do not replay stages. Manual retry creates a new attempt and retains prior
evidence. No queue, automatic recovery, approval tables or business idempotency claims are added.

**Alternative**: JSONL alone makes referential/state updates harder; a general job system hides the
first durability lesson behind infrastructure. SQLite commits do not atomically publish external
files, so interrupted publication needs explicit visibility rules.

**Evidence**: [SQLite atomic commits](https://www.sqlite.org/atomiccommit.html),
[SQLAlchemy SQLite foreign keys](https://docs.sqlalchemy.org/en/20/dialects/sqlite.html#foreign-key-support).

### R9 — Bundle rejection uses observable identity evidence

**Decision**: Before candidate merge, check document-number/type anchors and page continuation
relationships. Separate identity anchors cause `multiple_documents`; inability to establish one
business-document boundary causes `unclassifiable_document`. Repeated headings and row continuation
alone do not imply multiple documents. Never auto-split or merge separate invoices.

**Rationale**: This implements the learner's A decision. Semantic recognition of arbitrary noisy
bundles is not a universal guarantee; controlled bundle/continuation fixtures must expose misses
and false alarms. The requirement is not weakened to accommodate a failing candidate.

**Alternative**: Automatic splitting would add document segmentation and new identity semantics,
which the learner explicitly excluded. Assuming every upload is a single document can mix totals.

### R10 — Evaluation is a separate consumer of saved predictions

**Decision**: Extraction can read accepted document artifacts, never labels. A separate evaluation
process joins saved predictions with observable development expectations. Synthetic source records
and label construction are separate from extraction. Public manifests contain provenance, not hidden
answers. Match rows in order by whitespace-normalized descriptions; pair repeated descriptions by
earliest unmatched source order, then score each field. Report unmatched/extra rows explicitly.
Do not use fixture row IDs or correct amounts as matching keys. Freeze this matcher before tuning.

Begin with 12 development cases and the ten-case development smoke set, then prepare the required
120 records with the approved 80/40 family split through bounded tasks. Preserve all failed and
unavailable outcomes. Model checks and simulated-provider checks remain separate. Field/status,
row and exact-document measures do not replace manual semantic evidence review. No accuracy target
is invented before the baseline. Optional existing MLflow is a nonblocking mirror of portable data,
not a prerequisite for the first checks.

**Access limitation**: This session has broad read permissions. An external directory or ignore
rule does not technically deny agent access. Keep held-out material absent from ordinary sessions;
use a separately restricted learner-run evaluation context before claiming enforced separation.
If only procedural separation is available, report that limitation instead of claiming a security
boundary. No held-out path or labels are requested or inspected during this planning work.

**Alternative**: Random page splits leak layout/source information; model access to source records
would turn evaluation into answer lookup. Copying the earlier question/citation scorer mismeasures
field and row extraction.

## Research disposition

The learner approved these design choices on 2026-10-18; no unresolved design placeholder remains.
Empirical gates are future implementation evidence, not research claims: environment resolution,
real OCR, new model-schema compatibility, ten overlays, timeout/cleanup checks, baseline reports and
access-control verification. Failure of a gate stops the affected task and prompts diagnosis before
changing a provider, budget, label, policy or supported scope.


## R11 — Approved quotes-v3 experiment after mechanical reference failures (2026-10-21)

**Observed evidence**: learner actual v1 returned wrong header offsets with matching token counts;
explicit offsets-v2 still selected wrong text and then invented s-handles absent from its e-handle
universe. Both failures and their code/lock/request/wire identities are preserved in T026 evidence.
No general model-quality or prompt-improvement claim follows from these small synthetic probes.

**Approved decision**: add one explicit new provider variant: finite allowed-handle enums and exact
printed quotes, with offsets derived by trusted host code only for a unique exact substring match.
Count the actual dynamic schema, preserve raw and anchored artifacts separately, and reapply the
existing host span parser and independent semantic checks. Reject non-unique/absent matches rather
than selecting an occurrence, normalizing text or remapping handles. All resource/repair limits,
units/model/fixtures/literals and default v1 behavior remain unchanged.

**Alternative**: a different model would need its own provisioning/identity experiment and would
still require mechanical/semantic checks. The current experiment isolates the provider contract
change without new dependencies or acquisition. It may also fail; stop and preserve its result.

**Gate**: deterministic source matching/enum/trace/budget/revision checks, then one learner real
quotes-v3 probe into fresh output. This approval does not authorize pipeline wiring or T027.


## R12 — Approved fixed-observation prerequisites (2026-10-21)

Read-only T029 preflight verified twelve T024 cases/thirteen pages but zero boundary-v1 eligible
cases. Sampled Document no. labels and printed identifiers occupy separate geometric runs.
T027 requires explicit host declarations and did not add a planner. Model quality is unmeasured.

The learner approved opt-in label-pair-v2, reviewed source-only declarations, and a dedicated
fixed-observation runner. Pairing reuses baseline/heading tolerances and full existing number
grammar; reject ambiguity rather than widening global segmentation. Bind policy/plan/code in new
manifest identities; preserve original observations and old policy outcomes. A bounded all-case
plan validator reuses existing coverage/row/context contracts, without answers or model-dependent
splitting. Meaningful preparation/inference remains learner-run with review before inference.

Alternative: forced types or a hidden evaluator planner obscure the experiment; default gap
changes disturb the frozen baseline. This extension may leave unsupported cases unresolved and
must not require twelve successes. Synthetic coverage checks are software evidence only.


### R12 vertical correction approved (2026-10-21)

The earlier same-line assumption was wrong for the twelve saved sources. Learner approved the
explicit v3 correction: preserve v1/v2, require one supported page type heading and original
evidence, match only an isolated immediate vertical label/value pair through existing adjacency
and grammar, and retain ambiguity/bundle failures. This changes the type-heading proximity
condition openly; it does not claim the old condition passed. Read-only corpus replay measures
eligibility only. Source groups stay frozen before any real responses; no answer/label/tolerance
tuning or general recognition claim follows.
