# Local LLM extraction

Implemented on `codex/llm-extraction` for later review and merge. This path uses the existing
local Qwen model to select invoice/quotation fields and rows. No invoice-layout rules mapper
is called, and no rules fallback substitutes a result when the model fails.

```mermaid
flowchart LR
    UI["Upload PDF or image"] --> READ["Read every page<br/>Native text or reviewed PaddleOCR"]
    READ --> LLM["Local Qwen through Ollama<br/>Classify and extract fields/rows"]
    LLM --> CHECK["Host checks<br/>Exact source quotes and normalization"]
    CHECK --> RESULT["UI proposal<br/>Fields, uncertainty and source highlights"]
```

## Run it

From the repository root, using the already provisioned environment and existing Ollama service:

```sh
./start-llm-ui.sh
```

Open http://127.0.0.1:8766/. Upload one invoice or quotation, then choose **Start new attempt**.
The profile label says **local LLM extraction**. The existing rules launcher remains
`./start-local-ui.sh`; its storage and saved attempts are separate. An optional port argument
changes the new launcher's port. No dependency install, provider download or hosted service runs.

This machine needs the existing `.venv`, pinned model/tokenizer assets and runtime, OCR profile,
and reviewed T046 collection/review. The launcher initializes only a new local runtime when it
is absent: `var/local-llm-ui-v1/`. This is local private storage, not a portable deployment bundle.
If the local Ollama service is unavailable or its identity differs, processing fails explicitly.

The live profile was requalified for Ollama **0.40.11** on 2026-10-26 (T051); historical
experiment profiles retain their original pins. An Ollama update can therefore stop extraction
before generation with `model_incompatible`. Check the installed version against
`configs/extract-live-model.toml`, verify compatibility before changing its explicit pin, then
restart this app. Existing failed attempts stay failed; **Retry selected attempt** creates a new
attempt using the loaded configuration. No need to upload the same invoice again.

## How model extraction works

The new `LiveLLMPipeline` reuses observation, ownership, deadlines, history and candidate publication.
A versioned `document` mapping unit covers every observed region/token across all accepted pages
(up to ten). Older header/table/totals units retain their adjacent-page restrictions. There is no
manual source plan, header/table segmentation or invoice-label association before the model.

Host preparation keeps compact IDs, page numbers, canonical boxes and exact source mappings.
The prompt receives page-ordered lines containing run-ID/text pairs; geometry remains host-owned.
Nearby words are joined into geometric source runs with exact mappings back to original regions.
It must classify an invoice, quotation, unsupported document (including receipts), or multiple
business documents. Its output contains all required header fields, source-ordered item rows,
statuses, exact source quotes and the list of pages read. The host requires complete page coverage.
This declaration cannot independently prove that the model correctly understood every row.

For each field the model supplies only status and source quotes: exact text, page and occurrence
number. The current `extract-document-page-quotes-v2` policy does not ask the model to reproduce
internal source IDs. The host selects that explicit matching source run, computes exact substring
offsets, maps combined runs back to original regions, verifies source/page/attempt membership and
geometry, and normalizes supported
source strings. Coordinates, new source IDs, normalized invented values and approval are not
accepted model output. Genuine identical items at separate source positions remain separate;
reusing the same row anchors is rejected.

The complete counted model request is retained before launching the helper, so a crash or timeout
still leaves an input record and failed call with unknown usage. The helper recomputes the request;
a changed prompt/schema is rejected. The pinned Ollama/Qwen identity is checked per request. Actual chat-wrapped prompts are counted
with the pinned local tokenizer. The explicit live profile uses 16,384 context tokens, 11,000
source-evidence tokens, 4,096 reserved output tokens and a 180-second model-call ceiling, also
bounded by the attempt deadline. Inputs that do not fit fail without truncation. Generation runs
in an owned child process inheriting the processing lock; the parent enforces the deadline and
cancellation. The independently running Ollama service is not killed. Stopping a helper does not
prove the server stopped all backend compute.

There is one initial model generation per attempt in this path. No automatic shape repair or
semantic retry is currently attempted. Invalid JSON/schema, wrong source quotes, incomplete
coverage, unsupported/bundled documents, provider errors, count mismatch and truncation produce
explicit failures. Requests, bounded responses, usage, identity and worker receipts are retained;
model calls are linked to the unit. No private reasoning is requested or retained as a feature.

## Interpretation and limitations

Successful publication means a complete proposal passed structural and source-reference checks;
it does not mean its field roles or document classification are correct. Every value still needs
inspection. Printed totals are preserved, even when inconsistent with row arithmetic. Approval,
saved corrections and final export remain unavailable.

Missing fields remain null. An uncertain field is not silently promoted to a value. Supported
normalization includes the existing decimal/date conventions and lexical Swedish month dates.
A bare `kr` or `kronor` does not uniquely identify a global currency: the host can leave currency
and dependent monetary values ambiguous rather than invent SEK. A real Swedish invoice may need
more explicit currency evidence/convention work before all monetary values are usable.

The existing local OCR model is configured for English. Sending its output to a multilingual LLM
does not repair characters it read incorrectly or certify Swedish scan recognition. This path
reuses text/polygons, not PP-StructureV3 document parsing or a vision-language model.

The older experimental model batch and newer rules development results remain historical evidence;
neither establishes this new path's accuracy. T036/T040/SC-007 and independent evaluation remain
open. Current finite verification is recorded in [T050](evidence/extract/T050.md).

## Verification at implementation commit 1045306

The full deterministic regression passed: **1,949 passed, four real-provider tests deselected**
in 369.15 seconds. Ruff/format (83 files), strict mypy (28 source files), JavaScript and shell
syntax checks passed. The 29 new focused cases include model failures and request retention.
Real local checks are separate: one synthetic invoice in native-PDF and scanned-image forms,
plus the retained Telenor PDF. Both synthetic forms produced the expected fields/one row;
all selected evidence endpoints returned 200. In-app browser selection of printed total999.00
highlighted the actual printed digits.

Telenor remains semantically imperfect: its proposal has unresolved currency/dependent amounts,
a missing subtotal and an extra summary row. The synthetic native result also cited more text
than needed for document classification. Exact source matching does not certify these meanings.
These results are limited implementation evidence, not a held-out score or release approval.
Detailed retained identities and worker/hash readback are in [T050](evidence/extract/T050.md).
