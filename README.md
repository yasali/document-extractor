# Document Extractor

A local learning workbench that proposes invoice and quotation fields with source evidence.
It includes a CLI, a loopback browser preview, immutable artifacts, attempt history and separate
saved-result evaluation. Approval, saved corrections and final export belong to later milestones.

The local browser can use native text and the reviewed OCR path. It remains an inspection
workbench: extracted fields are proposals, not approved records.

The [solution architecture](docs/architecture.md) explains the problem, processing flow,
components, experimental local LLM path, evidence guarantees and current limitations.

The reusable [clear architecture diagrams skill](.agents/skills/clear-architecture-diagrams/SKILL.md)
is included in this repository. Ask Codex: `Use $clear-architecture-diagrams to explain this project.`
Copy its folder into another project's `.agents/skills/` to reuse the same diagram style there.

## Current evidence

The reviewed native/OCR rules matched the unchanged labels on **80/80 development documents** and
**10/10 smoke cases** in the saved T044 run. A live browser check uploaded and processed a digital
PDF; a scanned PNG was processed through the same live local API and inspected in the browser.
Both returned complete proposals, and the scan recorded `paddleocr` as its page method. These
results establish the current development path, not accuracy on new documents.

The protected 40-case evaluation split and independent 80-label visual audit remain incomplete.
Unfamiliar layouts, languages or poor scans can fail or return incorrect proposals. There is no
model fallback, human correction workflow, approval or final export. Check every value and source
highlight before relying on it. See [T044 evidence](docs/evidence/extract/T044.md).

## LLM extraction on this branch

The new [LLM browser path](docs/llm-extraction.md) uses local Qwen to extract fields from native
PDF text or reviewed PaddleOCR output, with exact source quotes checked by host code.
Run `./start-llm-ui.sh` and open http://127.0.0.1:8766/. This uses separate local storage;
the rules launcher below remains available. Review and merge into main are pending.

## Try the existing rules path in the browser

On this provisioned machine, run one command from the repository root:

```sh
./start-local-ui.sh
```

Open [http://127.0.0.1:8001/](http://127.0.0.1:8001/), add a PDF, PNG or JPEG containing one
invoice or quotation, then select **Start new attempt**. The page shows the proposal beside the
source; choose a **Source** button to inspect a field's evidence. Press Ctrl-C in the launcher
terminal to stop the server. The ignored `var/local-ui-v1/` directory keeps this UI's local
documents and attempt history across restarts; it does not touch saved evaluation runs.

The launcher uses the existing local Python/OCR environment, pinned profile and hash-bound T043
review. If any is missing or stale, startup fails rather than silently switching extraction modes.
The ordinary `extract-workbench serve` command still defaults to legacy native-only behavior;
this launcher opts into `stacked-v2` with the reviewed OCR audit. No account or hosted service is
needed.

## Start here

From the repository root, with its existing Python 3.12 environment:

```sh
uv run --locked --no-sync extract-workbench --help
uv run --locked --no-sync extract-workbench doctor --config configs/extract-rules.toml
```

Help and doctor do not initialize a database or run extraction. Doctor reports installed packages
and declared assets; it does not certify OCR/model compatibility or extraction quality.

Follow the [synthetic quickstart](specs/001-extract-documents/quickstart.md) for a fresh, finite
walkthrough. The [operator runbook](docs/extract-runbook.md) covers installation prerequisites,
interactive scratch storage, ingestion, processing, inspection, source preview, retry and errors.
Use new local scratch roots and retain accepted experiment packs unchanged.

## Development checks

With the existing locked environment:

```sh
uv run --locked --no-sync --offline ruff check src tests
uv run --locked --no-sync --offline ruff format --check src tests
uv run --locked --no-sync --offline mypy
uv run --locked --no-sync --offline pytest -q -m "not real_ocr and not real_model"
```

GitHub Actions automation was removed at the user's request on 2026-10-22.
Run these checks locally when needed.
The four real-provider checks are excluded here and remain separate local experiments.

The active specification is [Extract](specs/001-extract-documents/spec.md). Task and verification
history lives in [tasks](specs/001-extract-documents/tasks.md) and [evidence](docs/evidence/extract).
