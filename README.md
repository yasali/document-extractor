# Document Extractor

A local learning workbench that proposes invoice and quotation fields with source evidence.
It includes a CLI, a loopback browser preview, immutable artifacts, attempt history and separate
saved-result evaluation. Approval, saved corrections and final export belong to later milestones.

The public CLI and browser currently use **native PDF text and deterministic rules**. OCR and
local-model adapters have separate, explicitly provisioned experiment tools; installing an extra
does not enable them in `process` or `serve`.

## Current evidence

The accepted 80-document development run produced **0/80 exact-document successes**; the ten-case
smoke subset produced **0/10**. Forty documents failed classification and forty had no usable text.
There were no field proposals, so semantic support is undefined. A small supported synthetic
layout does produce a proposal; it does not establish general extraction accuracy.

The protected evaluation split and independent label-value audit remain incomplete. This is a
working prototype with recorded limitations, not an accepted Extract milestone or production tool.
See the [development measurement](docs/evaluation/extract-development-audit.md).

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

The [CI workflow](.github/workflows/checks.yml) installs core+dev dependencies and runs these
checks. Its configuration/local checks are accepted; hosted execution has not been observed.
The four real-provider checks are excluded here and remain separate local experiments.

The active specification is [Extract](specs/001-extract-documents/spec.md). Task and verification
history lives in [tasks](specs/001-extract-documents/tasks.md) and [evidence](docs/evidence/extract).
