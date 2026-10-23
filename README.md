# Document Extractor

A local learning workbench that proposes invoice and quotation fields with source evidence.
It includes a CLI, a loopback browser preview, immutable artifacts, attempt history and separate
saved-result evaluation. Approval, saved corrections and final export belong to later milestones.

The public CLI and browser currently use **native PDF text and deterministic rules**. OCR and
local-model adapters have separate, explicitly provisioned experiment tools; installing an extra
does not enable them in `process` or `serve`.

## Current evidence

The opt-in stacked-native path now matches the unchanged labels exactly on **35/80 development
documents (43.75%)**, including **35/40 digital documents**, and **6/10 smoke cases**. The remaining
45 failures are 40 scanned inputs without usable native text, four unresolved values and one
unresolved multi-page structure. These are actual full-extraction results, not only a text replay.
The original legacy scores of 0/80 and 0/10 remain preserved. See the
[scored stacked-native measurement](docs/evaluation/extract-stacked-development.md).

The protected evaluation split and independent label-value audit remain incomplete. This is a
working prototype with recorded limitations, not an accepted Extract milestone or production tool.
See the [development measurement](docs/evaluation/extract-development-audit.md).

Use `process --native-layout stacked-v1` to select the new policy explicitly; omitted options
and browser processing retain legacy behavior. Supplier-heading inference carries source-backed
warnings. See the [stacked-layout instructions](docs/extract-runbook.md#opt-in-stacked-native-fields).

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
