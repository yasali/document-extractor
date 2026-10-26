# Document Extractor: solution architecture

**Snapshot:** 2026-10-25, application commit `0a120ec530c9abd909cef80361a12aea03a9cfe5`.
**Branch update (2026-10-26):** Sections 2–3 and the current diagram include the live LLM browser path; see
[the current LLM component diagram and operating guide](llm-extraction.md). It automatically
supplies native/OCR observations to Qwen and retains checked source quotes. The original rules
launcher and historical experiments remain available. The sections below describe the earlier
snapshot unless explicitly stated otherwise. Section 6 preserves the earlier frozen-unit model experiment;
the current live-model input/output flow is explained in the linked guide and section 2.

This describes the implemented local Extract workbench, its experimental LLM path, and the
remaining gaps. It is an architecture explanation, not a release or accuracy certification.

## 1. The problem and intended solution

Supplier invoices and quotations arrive as digital PDFs, scans and photographs. Their layouts,
languages, page breaks and number conventions differ. Copying their contents into structured
records is slow, and an apparently plausible amount can be wrong in ways that matter: missing tax
can be confused with zero tax, a payment-slip number with an invoice number, or a repeated total
with another line item.

The intended solution is a local workbench that converts **one business document per upload**
into proposed header fields, ordered line items and printed totals. Each proposed value should
point back to the page and source text that produced it. The operator can inspect both the result
and the failure history. Keeping printed values, normalized values and evidence separate makes
later validation and human review possible without rewriting what the supplier actually printed.

The larger milestone sequence is **Extract → Validate → Review → Evolve**. This repository
currently implements Extract capabilities. Arithmetic validation, saved corrections, approved
revisions, final export and automatic recovery are later work. A successful extraction is still
an **unapproved proposal**. The system does not make payments or accounting entries.

Requirements and design sources: [specification](../specs/001-extract-documents/spec.md),
[plan](../specs/001-extract-documents/plan.md),
[interfaces](../specs/001-extract-documents/contracts/interfaces.md) and
[constitution](../.specify/memory/constitution.md). Earlier design text describes planned behavior;
the implementation and evidence cited below determine what is actually available now.

## 2. Architectural shape and current operating modes

This is a Python 3.12 application with a CLI, FastAPI service, server-rendered browser UI,
SQLite journal and private file artifact store. It runs on one local machine, with one processing
attempt and one owned worker at a time. There is no distributed queue or hosted processing service.

Two different mapping approaches exist. They share source/evidence contracts but have different
entry points and readiness:

| Path | Observation and mapping | How it is selected | Current meaning |
| --- | --- | --- | --- |
| Legacy native rules | Native PDF text and original deterministic grammar | Ordinary CLI/API service default | Preserved baseline; narrower than the browser launcher |
| Stacked/robust native rules | Native text with versioned layout association rules | Explicit `stacked-v1` or `stacked-v2` selection | Supports additional stacked layouts |
| Audited robust native/OCR rules | Per-page native text or reviewed local PaddleOCR, then robust rules | `start-local-ui.sh` selects `stacked-v2` and an explicit audit/review | Separate rules browser on8765 |
| Historical LLM experiment | Frozen saved observations and host-declared units, mapped by a local Ollama model | Explicit library/development tooling | Preserved experiment, separate from the live UI |
| Current live LLM | Per-page native/OCR observations; Qwen selects fields/rows; host anchors quotes | `start-llm-ui.sh` / `--extractor llm` | Browser on8766; no rules mapper or rules fallback |

**Current LLM component and conditional data flow (T050/T051):** this is the browser on8766.
The earlier T048 Telenor result used the separate rules launcher. The current T051 retry
`9927f1c0-abf3-4842-aa11-8a18a1444b98` used Qwen after native reading of both pages.

```mermaid
flowchart TD
    UI["Browser UI<br/>Upload one invoice or quotation"] --> API["FastAPI / Workbench<br/>Check file and limits; retain original; start attempt"]
    API --> TYPE{"Input format?"}
    TYPE -->|PDF| PDF["PDF reader and renderer<br/>pdfplumber: embedded words + positions<br/>PDFium: page image"]
    TYPE -->|PNG or JPEG| IMAGE["Pillow<br/>Decode image and retain page geometry"]
    PDF --> ROUTE{"For this page:<br/>is embedded text usable?<br/>Enough readable words + valid positions"}
    ROUTE -->|"Yes: use native text; skip PaddleOCR"| OBS["Common page observations<br/>Text + page identity + source locations<br/>Native and OCR pages can be combined"]
    ROUTE -->|"No: send rendered page image"| OCR["Local PaddleOCR<br/>Recognize text from pixels<br/>Return text + polygons; host maps locations"]
    IMAGE --> OCR
    OCR -->|Recognized text and locations| OBS
    PDF -.->|Rendered page image| PREVIEW["Source preview<br/>Original page image and host-owned highlights"]
    IMAGE -.->|Page image| PREVIEW
    OBS --> PREP["Host prompt preparation<br/>Arrange text in page/line order<br/>Local tokenizer checks full-input budget"]
    PREP -->|"All pages as text, instructions and JSON schema"| LLM["Ollama + local Qwen LLM<br/>Classify document; select fields and rows<br/>Return statuses + exact source quotes"]
    LLM --> CHECK["Host evidence and normalization checks<br/>Match quotes to source page and location<br/>Parse supported dates, amounts and currency"]
    CHECK -->|Accepted proposal; uncertainty retained| RESULT["Browser result<br/>Proposed fields + rows + findings<br/>Click a source to highlight the original"]
    PREVIEW -.->|Page display and highlight geometry| RESULT
    API -.->|Pipeline retains original, attempts and diagnostics| STORE[("Local persistence<br/>SQLite journal + artifact files<br/>Pages, requests, responses, calls and proposals")]
    CHECK -.->|Verified publication| STORE
    OCR -->|Failure or unavailable OCR| FAIL["Visible failed attempt<br/>Retain diagnostics; no complete proposal<br/>No automatic rules fallback"]
    PREP -->|Input exceeds budget| FAIL
    LLM -->|Identity, timeout or response failure| FAIL
    CHECK -->|Invalid source quotes or candidate shape| FAIL
```

The routing decision runs **per page**, before semantic field extraction. “Yes” means usable
embedded text, so PaddleOCR is skipped for that page. It does not mean all invoice fields were
correctly found. “No” uses the rendered bitmap for OCR; a PNG/JPEG goes directly through image
preparation and OCR. A mixed PDF can take both branches on different pages, which are combined
before one document-level LLM call. Qwen receives ordered text, not page images or coordinates.
PDFium still creates the PDF preview even when no OCR runs.

Solid arrows show processing/data paths; dotted arrows show preview/persistence connections.
The current heuristic checks text counts, printable content, corruption and valid positions;
see [the component guide and situation table](llm-extraction.md) for thresholds and exact roles.
This is document extraction, not conversational Q&A. Original uploads/attempts and bounded
model requests/responses remain local and inspectable; the diagram is not an accuracy verdict.
Editable diagram source: [llm-extraction-flow.mmd](diagrams/llm-extraction-flow.mmd).


## 3. Main components and responsibilities

Source paths below are relative to `src/extraction_workbench/`.

| Component | Responsibility |
| --- | --- |
| `cli.py` | Operator commands, explicit runtime/profile selection, local serving, evaluation and comparison; translates outcomes into exit codes |
| `api.py` / `Workbench` | Shared application services, upload/start/inspect operations, one active background job, source preview and evidence endpoints |
| `templates/`, `static/` | HTML, CSS and JavaScript for upload, explicit attempt start, history selection, page navigation, proposal inspection and source highlighting |
| `config.py` | Validated immutable profiles, conventions, resource policies, provider declarations and configuration hashes |
| `contracts.py` | Strict Pydantic records and invariants for identities, observations, fields, candidates, failures and traces |
| `ingestion.py` | Bounded input staging, content hashing, actual container inspection, source/document registration |
| `adapters/pdf.py` | PDF/image container checks, native PDF text capture, page rendering and source geometry; uses pdfplumber, pypdfium2 and Pillow |
| `adapters/ocr.py` | Explicit local PaddleOCR configuration, asset/version checks, CPU inference, bounded helper execution and geometric alignment |
| `routing.py` | Native-text usability decision per page and adaptation of OCR captures into common observation records |
| `mapping.py` | Business-document boundary, versioned rules, source coverage, row continuation, Swedish invoice rules, model-unit freezing and model-result merge |
| `pipeline.py` | Shared attempt lifecycle, native/OCR observation, publication and historical experimental `ModelMappingStage` |
| `llm_pipeline.py` | Current live LLM pipeline: reviewed native/OCR observation, one document unit, retained request/call, exact identity checks and publication |
| `document_llm.py`, `prompts/document-v1.jinja` | Current live model input preparation, complete text budgeting, constrained generation, page/text/occurrence quotes and host anchoring |
| `worker.py` | Owned child processes, processing ownership lock, finite transport, cancellation, timeout and worker receipts |
| `evidence.py` | Source membership, exact text spans and canonical geometry resolution |
| `normalization.py` | Explicit numeric/date/currency conversion with provenance; preserves printed source meaning |
| `provider_contracts.py`, `prompts/` | Frozen LLM input/output contracts, compact provider schemas, prompt revisions, token budgeting and exact quote anchoring |
| `adapters/ollama.py` | Local tokenizer, model identity inspection, bounded HTTP generation, compatibility probes and proof verification |
| `storage.py`, `artifacts.py` | SQLite journal transactions and immutable, hash-checked file artifacts |
| `tracing.py` | Version manifests, observable stage events, model-call records and artifact linkage |
| `baseline.py`, `model_development.py` | Explicit saved-source batch/preparation workflows, including the experimental model source-plan workflow |
| `evaluation.py`, `fixtures.py`, `corpus.py` | Saved-prediction scoring/reporting/comparison and synthetic corpus/lineage tooling; separated from extraction |

Alembic migration `migrations/versions/0001_extract_journal.py` defines the journal schema.
`pyproject.toml` defines packaging, optional OCR/tokenizer dependencies and local check tools;
`uv.lock` records the resolved environment. Provider model assets are provisioned separately.

## 4. What happens when a user uploads and processes a document

### 4.1 Upload preserves the original

The browser sends one file to `POST /api/documents`. Ingestion counts bytes and computes a SHA-256
content identity while staging the original. Container inspection checks actual PDF/image content,
encryption, corruption, page count and image dimensions; the filename extension is not sufficient.
Accepted media are PDF, PNG and JPEG. Unsupported or excessive inputs fail explicitly.

The unchanged bytes become an artifact. A `SourceObject` describes the content; a `Document`
provides its application identity. Identical bytes retain the same content hash even when names
or upload/document identities differ. Upload acceptance means the container was accepted, not
that its invoice fields can be extracted.

### 4.2 Processing is an explicit separate action

The operator chooses **Start new attempt**. `POST /api/documents/{document_id}/attempts` starts a
background job and returns an attempt identity for inspection. HTTP 202 means processing was
accepted; it does not mean extraction succeeded. The workbench prevents a second active job,
while the pipeline also uses a filesystem processing lock.

Each attempt records its profile/configuration and version manifest. A retry is a new attempt
linked to its predecessor, so earlier failures remain inspectable. Attempt states are `created`,
`running`, `succeeded`, `failed` and `interrupted`; they are separate from field uncertainty.

### 4.3 Every page is observed

Native PDF extraction retains text, regions, tokens and their geometry; rendering produces the
page bitmap used by preview/OCR. The routed path evaluates native usability using character and
word counts, printable fraction, corrupt-text indicators and valid boxes. Current default routing
thresholds include 20 non-whitespace characters, three words and printable fraction 0.98.

A usable page stays native. An unusable page can use the explicitly configured OCR path. Routing
is per page, so a mixed PDF can retain native page one and OCR page two. OCR returns text and
polygons, not business fields. The adapter records engine/assets, input bitmap and transformations.
It handles EXIF/crop/scale/cardinal orientation through recorded alignment and bounded trial
controls. The configured trial ceiling is four; this does not guarantee recognition of every scan.

The audit gate binds OCR mapping to a reviewed collection, separate review decision and current
configuration/environment identities. A stale or missing review fails rather than enabling OCR
silently. This is evidence qualification for the recorded setup, not a statistical accuracy proof.

### 4.4 Field mapping depends on the explicitly selected path

**Live LLM browser on8766:** `document_llm.py` arranges complete native/OCR observations into
page-ordered text lines and a schema-constrained prompt. Local Qwen classifies the document and
selects header roles, rows and exact source quotes. Host code finds the quoted text in original
regions and normalizes supported values. This path does not call the rules mapper; the detailed
current flow is in section 2 and [the LLM guide](llm-extraction.md).

**Separate rules browser on8765 and explicit rules modes:**

Boundary rules distinguish one invoice/quotation across pages from a bundle containing different
documents. Repeated headings and consistent identifiers can belong to one document; conflicting
identities or unresolved type/identity fail explicitly. There is no automatic splitting service.

Versioned deterministic policies associate labels with source runs, recognize supported tables,
join continuation rows and preserve legitimate duplicate items. Robust stacked rules address
label competition, bounded OCR overlap and footer context. They track source coverage rather than
discarding unrecognized monetary/table content to manufacture success.

The Swedish extension recognizes an exact `FAKTURA` heading and requires matching printed
`Fakturanummer` on each page. Its bounded service-table/date/amount rules handle the tested Telenor
layout and retain the payment slip as context. Summary totals are not duplicated as items.
Unknown quantity/unit price remain missing. Receipts such as `Kvitto`/`Kvittokopia` are excluded.
This extension is not a general Swedish-language understanding engine.

### 4.5 Host checks, publication and inspection

Host code resolves every evidence reference against the correct source/page/attempt, normalizes
supported values and validates the complete candidate contract. A required page or unit failure
prevents complete-candidate publication; successful pages may remain as diagnostics.

Candidate bytes are stored and verified first. The SQLite transaction then publishes candidate
metadata and the successful attempt state together. This avoids displaying an uncommitted
candidate as success. File writes and SQLite are not one distributed transaction: a failed
publication may leave retained diagnostic bytes, and automatic recovery is not implemented.

The browser reads persisted attempts, page previews and evidence. Selecting a field's **Source**
control selects its page and highlight. Before processing there may be no processed preview;
after failed classification there is no complete field proposal to show. Those states should be
read as different outcomes, not interchangeable blank screens.

## 5. Data, evidence and field meaning

The main relationship is:

```mermaid
flowchart LR
    S[SourceObject: original content hash] --> D[Document]
    D --> A[Attempt: configuration and versions]
    A --> P[PageObservation: regions and tokens]
    P --> E[EvidenceReference]
    A --> U[MappingUnit]
    U --> C[ModelCall when applicable]
    A --> X[CandidateExtraction]
    E --> X
    A --> T[Stage events and artifacts]
```

`CandidateExtraction` includes document type and its evidence, vendor, document number/date,
currency, ordered line items, printed subtotal/tax/total, page outcomes and findings. Each line
item contains description, quantity, unit price and line total fields. Required nullable keys
preserve absence explicitly. `proposal_only` must be true.

Field status distinguishes `extracted`, `missing`, `unreadable`, `ambiguous` and `derived`.
Missing tax is null, not `0.00`; printed zero has its own source evidence. Unsupported or ambiguous
dates/currencies must not acquire guessed defaults. Money uses decimal arithmetic from strings
and decimal-string serialization. Supported conventions and normalization rules are explicit.
Extract preserves printed amounts; it does not certify that their arithmetic is correct.

Raw polygons retain the provider's declared source frame. An affine transformation maps them to
the displayed page's top-left unit square. Host evidence resolution checks source identity,
membership, spans and geometry. Preprocessing provenance prevents applying a rotation/crop twice.

**A correct location is not proof of a correct meaning.** A model can quote a real number and assign
it to the wrong field. PaddleOCR may return a line polygon around `TOTAL USD 246.80`; a value's
text span may select `246.80` while its available spatial evidence remains the entire line.
The UI should not invent digit-level boxes when the provider supplied line-level geometry.

## 6. Historical frozen-unit LLM experiment

Sections 6.1–6.7 preserve the earlier experiment, including its manual unit declarations,
prompt revisions and0.40.3 runtime pin. They do not describe the current browser pipeline.
For current automatic document preparation, quote anchoring and limits see section 2 and
[Local LLM extraction](llm-extraction.md). The current live profile was qualified against
Ollama0.40.11 in T051; the historical profile remains unchanged.

### 6.1 Why a language model exists here

Rules provide transparent, repeatable mapping for known layouts but become brittle as layouts
vary. The experimental LLM path tests whether a local language model can assign semantic roles
to already observed source text. It is constrained extraction, not conversational document Q&A.

There are no embeddings, vector database, retrieval-augmented generation, autonomous agents,
web browsing or model fine-tuning in this implementation. The model does not inspect the original
PDF visually. It receives selected textual evidence from native extraction/OCR. Prompt templates
and examples guide an existing model at inference time; they do not train new model weights.

### 6.2 Runtime and model identity

[`configs/extract-model.toml`](../configs/extract-model.toml) declares Ollama on
`http://127.0.0.1:11434`, expected runtime `0.40.3`, and
`qwen3:4b-instruct-2507-q4_K_M`, bound to a full model digest. The tag names a four-billion-parameter
Qwen3 instruction model in the selected quantization. The configuration also pins tokenizer
repository/revision, `tokenizers==0.23.3`, and hashes of tokenizer/config/license files.
Its tokenizer paths currently reference provisioned assets in the neighboring `docs-assistant`
checkout: this is a portability dependency, not a bundled deployment.

Model/profile construction does not perform inference or certify readiness. Inspection and a
source-bound compatibility proof must establish the expected runtime/model/tokenizer/templates,
counting and termination behavior. Historical proofs can become stale after code, lock or asset
changes. This document records declared/measured history; it does not rerun the local service.

### 6.3 Input preparation: the host decides the source universe

`ModelMappingStage` consumes complete **saved observations** and explicit `UnitDeclaration`s.
The caller owns acquisition and the running attempt. `model_development.py` offers a source
catalog, preparation and execution workflow with a reviewed source plan. It is not a complete
automatic layout planner for arbitrary new uploads.

The host checks the document boundary and freezes units for headers, table groups and totals.
Primary source groups, context, roles, order and coverage are declared before generation.
Each unit binds source/document/attempt/configuration identities and content hashes. Table groups
are indivisible declared source rows; repeated rows retain their own identity/order.

Inside a unit, source evidence receives compact handles such as `e0`, `e1`. The prompt includes
those handles and decoded source text, expected roles and a compact JSON output schema. It does
not include evaluation gold labels or full machine paths. The model cannot choose different
pages, create source IDs or supply authoritative geometry.

### 6.4 Prompting, token limits and transport

Versioned Jinja templates render initial and repair prompts. Earlier `v1` and `offsets-v2`
experiments asked for numeric spans; the mapping stage uses `quotes-v3`, which asks for exact
source quotes instead. Prior templates and failed runs remain as experiment history.

The local tokenizer loads verified assets without truncation or padding. It counts the prompt
and the actual model chat-template wrapper. The budget checks include instructions, schema,
evidence, repair text when applicable, wrapper/backend overhead and output reservation:

`counted input + verified overhead + reserved output <= context capacity`.

The configured context is 4,096 tokens, evidence ceiling 2,000 per unit and output reservation
1,024 tokens. Oversized units fail; the system does not silently trim source rows to fit.
Repair prompts are counted again because prior output changes the input size.

HTTPX sends a bounded streaming request to Ollama `/api/generate`, using `raw=true`,
`stream=true`, `think=false`, temperature 0, the per-unit schema in `format`, and explicit
`num_ctx`/`num_predict`. The host applies its verified chat wrapper before sending raw input.
Redirects and environment proxy settings are disabled. The loopback runtime is an external local
process; it is not started, downloaded or killed as a side effect of mapping.

The transport validates streamed protocol events, model identity, normal stop, response-byte bound
and measured input/output usage. A missing/mismatched count or exhausted output allowance is not
accepted as a valid complete result. Unexpected reasoning output is rejected; private reasoning
is not a trace artifact or application feature. Temperature 0 does not establish universal
cross-runtime reproducibility.

### 6.5 Output anchoring: the model proposes, the host constructs

Under `quotes-v3`, each model field returns its role, status and quotes containing an allowed
handle plus nullable exact text. Table rows also identify their declared group. The model cannot
return normalized values, new coordinates, application IDs or approval decisions.

For example, if supplied `e0` contains `Total: 358,00`, the model can propose the total role with
quote `{ "id": "e0", "text": "358,00" }`. Host `anchor_quotes` requires that text to occur
**exactly once inside that handle**, computes half-open character offsets, and constructs the
trusted evidence reference. An unknown handle, absent quote, ambiguous repeated substring or
forbidden key fails explicitly. Unreadable/ambiguous fields may cite a supplied region with null
text; missing fields have no quotes.

The host then applies existing status/span/membership validation, normalizes source strings and
merges units into the public candidate contract. Header/totals coverage, ordered table groups and
complete units are required. Raw output and anchored host proposal have separate hash bindings.
Exact anchoring prevents fabricated locations; it cannot prove that the selected text is the
vendor rather than a nearby customer name.

```mermaid
flowchart LR
    INPUT["Saved text<br/>Explicit source groups"] --> MODEL["Local LLM<br/>Qwen through Ollama"]
    MODEL --> HOST["Host checks<br/>Exact quotes and normalization"]
    HOST --> OUTPUT["Proposed fields<br/>Or explicit failure"]
```

This experimental path is launched explicitly through development tooling, separately from the
browser's rules path. The model assigns field roles; host code controls source references and
publication.


### 6.6 Bounded repair, ownership and traces

Units run serially. At most one additional call is allowed for a reproduced eligible syntax or
schema-shape failure on the same unit/model/schema. Invalid evidence, semantic disagreement,
missing coverage, timeout and truncation do not authorize repeated attempts. There is no third
call and no quiet replacement of model output with a rules answer.

The model helper inherits the processing-lock descriptor. A supervisor dying should not release
ownership while its helper remains alive. Cancellation closes/reaps the owned helper; it does not
prove that the independent Ollama server has stopped its backend computation. The server remains
running. Neither this locking nor the attempt journal provides universal exactly-once processing.

Retained records bind prepared prompt/schema/unit, model/tokenizer/profile, request/response,
call number, usage, timing, failure and worker outcome. Observable artifacts support diagnosis;
they do not reveal private model reasoning. Failed first calls remain visible even if a repair
succeeds.

### 6.7 What the actual LLM experiments established

T026 preserved failures from incorrect offsets, invented handles and a table description that
included quantity. A later explicitly labelled-table/quote control passed. That established
compatibility for that finite source/control, not arbitrary-invoice reliability.

T029's real fixed-observation batch retained 12 outcomes: seven published proposals, two model
failures and three boundary failures that never invoked the model; 26 model calls were retained.
T035 separate scoring measured **0/12 exact development documents and 0/10 smoke documents**
for that model run. Some fields/rows were extracted, but a published/schema-valid proposal was
not necessarily semantically correct. Boundary/source-plan/code differences also confound direct
attribution of differences to the model alone.

The later **80/80 development result belongs to robust native/OCR rules**, not to Ollama.
The LLM is deliberately absent from the public browser flow given this evidence and its explicit
source-plan/compatibility prerequisites. See [T026](evidence/extract/T026.md),
[T027](evidence/extract/T027.md), [T029](evidence/extract/T029.md) and the
[saved rules/model comparison](evaluation/extract-initial-comparison.md).

## 7. Persistence, tracing and failure boundaries

SQLite stores strict JSON records with generated relational columns, foreign keys, constraints
and triggers. Tables cover artifacts, source objects, documents, attempts, attempt-artifact joins,
page observations, mapping units, model calls, stage events and candidates. SQLAlchemy provides
short transactions; Alembic explicitly initializes/version-controls the schema.

The separate artifact store retains originals, previews, observations, provider diagnostics,
manifests and candidates with hashes and byte counts. Internal locators are not arbitrary browser
file paths. Application artifacts are immutable through the store API; local filesystem ownership
is still a trust boundary, not protection against a malicious machine administrator.

The launcher uses ignored `var/local-ui-v1/` storage and initializes it only when absent.
Saved experiment roots remain distinct. Evaluation packs use hash-bound manifests and last-written
READY receipts to distinguish completed packs from partial directories. These pack receipts are
different from live application candidate transactions.

Version manifests bind applicable code, environment/lock, configuration, rules, normalizer,
OCR/model, prompt/schema and evaluation identities. Stage traces retain safe events and linked
artifacts. Unavailable metrics stay unknown. Errors expose safe codes/stages/IDs, not raw private
tracebacks. An HTTP/CLI success, worker return code, completed pack and quality verdict are
different signals.

## 8. Limits and local security

| Configured policy | Initial ceiling/default |
| --- | --- |
| Original upload | 20,000,000 bytes, inclusive |
| Pages | 10, inclusive |
| Rendering | 200 DPI; 12,000,000 pixels/page; side <= 6,000 pixels |
| Concurrency | One attempt / one worker |
| Time | 60 seconds/page; 900 seconds/attempt; 90 seconds/model call, also bounded by remaining attempt time |
| Model transport | 262,144 response bytes; connect/write/pool ceilings 2/10/2 seconds |
| Observation/rows | 200,000 page characters; 10,000 regions; 50,000 tokens; 1,000 document rows |

These are operational bounds, not latency promises. Limits are validated before allocation/calls
where applicable and actual outputs are checked again. Child supervision bounds owned operations
and records timeout/cancel/crash receipts. Some host preprocessing and ingress inspection remain
synchronous with checks around them; this is not a hard preemption guarantee for every operation.
The recorded ingress hard-timeout gap remains relevant ([T017](evidence/extract/T017.md)).

The service binds loopback, validates the configured Host/Origin and requires a per-service write
nonce for mutations. Page rendering uses escaping, inert source text and a Content Security
Policy. Document/model content has no authority to execute
code, follow links, change configuration or approve records. Provider guards prevent unapproved
network/subprocess activity in the relevant OCR path. There is no cloud fallback or runtime asset
download. The app is not designed as an authenticated multi-user internet service. Artifact hashes
are integrity checks, not encryption or a complete backup/retention policy.

## 9. Evaluation, measured coverage and known shortcomings

Evaluation consumes **saved predictions after extraction** with separate unchanged labels.
Fixtures/corpus tooling records source families, derivatives and split membership. Scoring retains
failed, timed-out, unsupported and missing cases in the denominator. Reports distinguish fields,
statuses, rows and exact documents; compatible saved reports can be compared without rerunning
providers. Unit tests with simulated providers establish software behavior, not model accuracy.

| Evidence | What it supports | What it does not establish |
| --- | --- | --- |
| T044 robust native/OCR run: 80/80 development, 10/10 smoke, 1,280/1,280 field/status and 160/160 rows | Match to unchanged labels on that development corpus | Independent or arbitrary-layout accuracy; smoke is not a separate unseen corpus |
| T048 retained Telenor PDF: successful two-page proposal and inspected evidence | This source/layout: vendor, number/date, SEK, printed totals and three service/discount rows | General Swedish invoice/OCR coverage; receipts |
| T035 model run: 0/12 exact dev, 0/10 smoke | Recorded limitations of that real model experiment | Current UI quality or the isolated causal effect of a model |
| T044 deterministic suite: 1,910 passes; T048: 19 focused passes and static checks | Recorded software regressions for their respective snapshots | A fresh all-green suite at this document's creation, or real-world accuracy |

T048's broader sandbox run had 1,915 passes and five failures; the exact five passed after commit
with needed local permissions. It was not one green full-suite run. This architecture task runs
no new extraction, provider probe or application regression.

Principal remaining limitations:

1. **Layout and language coverage:** rules encode supported source patterns. Unfamiliar headers,
   tables, scans and currencies can fail or yield incorrect proposals. Swedish support is bounded.
2. **Independent quality:** the protected 40-case split/preparation and independent 80-label visual
   audit remain incomplete. T036, T040 and SC-007 remain open; tuning-corpus results are not release
   evidence for unseen invoices.
3. **Model usability and quality:** explicit source grouping and strict identity/counting proofs
   limit portability. The measured model batch did not achieve exact-document correctness, and no
   public model mode/fallback is enabled.
4. **Evidence semantics:** membership and exact quotes prove location, not correct field meaning.
   OCR geometry can be coarser than the selected numeric value. Independent support review matters.
5. **Business workflow:** no arithmetic verdict, durable corrections, approval, final export or
   automatic recovery. Complete proposals cannot be treated as approved financial records.
6. **Deployment and scale:** single-machine serial processing, optional macOS ARM64 OCR packages,
   external model/tokenizer assets and ignored local audit/runtime files. A fresh clone is not a
   turnkey portable install; stale hashes deliberately stop the selected path.
7. **Operations:** no hosted CI at the user's request; checks are local. Recovery/backup/retention,
   broad performance measurement and multi-user security remain outside the finished scope.

The practical current state is a local prototype with an inspectable rules/OCR path, a tested
Telenor extension and a separately measured LLM experiment. The architecture makes incomplete and
uncertain results visible; full Extract milestone completion and later milestones remain separate
work. Supporting evidence: [T044](evidence/extract/T044.md), [T048](evidence/extract/T048.md),
[task ledger](../specs/001-extract-documents/tasks.md) and [runbook](extract-runbook.md).

## 10. Reading and maintenance guide

For the browser flow, start at [`start-local-ui.sh`](../start-local-ui.sh), then
[`cli.py`](../src/extraction_workbench/cli.py),
[`api.py`](../src/extraction_workbench/api.py),
[`pipeline.py`](../src/extraction_workbench/pipeline.py) and
[`mapping.py`](../src/extraction_workbench/mapping.py).
For the LLM, read `ModelMappingStage`,
[`provider_contracts.py`](../src/extraction_workbench/provider_contracts.py),
[`adapters/ollama.py`](../src/extraction_workbench/adapters/ollama.py) and
[`model_development.py`](../src/extraction_workbench/model_development.py).
For guarantees, read the strict contracts, evidence resolver, journal and worker supervision
alongside their tests; a diagram alone cannot establish those guarantees.

Update this document when a public path changes, a provider proof changes, a new layout/language
is qualified, or a later milestone is implemented. Preserve dates and before/after measurements.
Do not relabel historical model or development results as a new independent evaluation.
