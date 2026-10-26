# Document Extractor

**Turn invoices and quotations into structured proposals you can trace back to the original.**

A local Python workbench with a browser UI, native PDF reading, optional PaddleOCR and local
Qwen extraction through Ollama. Inspect proposed fields beside the page, click their sources,
and keep the history of every processing attempt.

[Get started](#quickstart) · [Local LLM setup](docs/getting-started.md#enable-local-llm-extraction) ·
[Architecture](docs/architecture.md) · [Limitations](#current-limitations) · [Apache 2.0](LICENSE)

![Local LLM extraction showing a synthetic invoice, proposed fields and a highlighted source](docs/images/extraction-workbench.png)

*Actual local LLM workbench with the included synthetic sample. No personal invoices or customer
information appear in this screenshot. Fields are proposals; a highlight shows their source,
not proof that their meaning is correct.*

## What you can do

- **Upload an invoice or quotation** as PDF, PNG or JPEG, subject to the selected mode's capabilities.
- **Extract with local Qwen** from native PDF text or, when explicitly provisioned, PaddleOCR text.
- **Inspect the evidence:** page navigation, source highlights, printed text, normalized values,
  missing/ambiguous statuses and findings.
- **Keep attempts and diagnostics:** originals, page observations, model requests/responses and
  results remain in your local journal and artifact store. A retry creates a new attempt.

There is no hosted inference, cloud API key or user account required by this application.
Installing dependencies and acquiring model assets require downloads; processing uses the
configured local providers. This is a local inspection tool, not an accounting or payment system.

## How it works

1. **Read each page.** `pdfplumber` reads embedded PDF words and positions; PDFium renders the preview.
2. **Route when needed.** Usable native text skips OCR. Scans/images need an explicitly configured
   PaddleOCR path. Routing is per page, so one PDF can use both methods.
3. **Map fields.** In LLM mode, Qwen receives ordered text and returns fields, rows and exact quotes.
   The separate rules mode uses deterministic mapping instead.
4. **Check and display.** Host code anchors quotes to the source, normalizes supported values and
   displays the unapproved proposal with its findings.

See the [component diagram](docs/diagrams/llm-extraction-flow.svg) for the branching flow.
There is no LangGraph, vector database or automatic rules fallback in the LLM path.

## Quickstart

The following **fresh-checkout walkthrough uses native PDF rules**. It runs without Ollama,
OCR models or the maintainer's private runtime files. For LLM extraction, complete this setup
first, then follow [Enable local LLM extraction](docs/getting-started.md#enable-local-llm-extraction).

**Prerequisites:** Git, Python **3.12**, and [uv](https://docs.astral.sh/uv/getting-started/installation/).
Commands below use a POSIX shell. The verified environment is macOS on Apple Silicon;
other operating systems have not been qualified. Optional PaddleOCR dependencies are currently
declared only for macOS ARM64.

### 1. Clone and install

```sh
git clone https://github.com/yasali/document-extractor.git
cd document-extractor
uv sync --locked --python 3.12 --no-python-downloads
uv run --locked --no-sync extract-workbench doctor --config configs/extract-rules.toml
```

Python 3.12 must already be installed. The sync creates `.venv` and installs locked core/development
packages. Doctor should report `native.installed: true`; its OCR/model readiness fields remain
unverified. Use this fresh-setup recipe on a new environment, not to maintain an existing
installation with optional extras.

### 2. Initialize local storage

Run once for a new checkout. This creates a SQLite journal and an artifact directory under
ignored `var/quickstart/`:

```sh
mkdir -p var/quickstart/artifacts
uv run --locked --no-sync alembic -c alembic.ini \
  -x database="$PWD/var/quickstart/journal.sqlite" upgrade head
```

### 3. Start the browser app

```sh
uv run --locked --no-sync extract-workbench serve \
  --port 8001 \
  --config configs/extract-rules.toml \
  --native-layout stacked-v2 \
  --database var/quickstart/journal.sqlite \
  --artifacts var/quickstart/artifacts
```

Open **[http://127.0.0.1:8001/](http://127.0.0.1:8001/)**. Leave the terminal running; press
**Ctrl+C** to stop the app. To restart, rerun the serve command; the same storage preserves history.

### 4. Try the included invoice

1. Click **Choose File** and select [`examples/demo-invoice.pdf`](examples/demo-invoice.pdf).
2. Click **Add document**.
3. On the document page, click **Start new attempt**.
4. Check the proposed fields and click a **Source** button to highlight the printed value.

This synthetic example contains supplier `Example Supply Co`, invoice `INV-DEMO-001`,
USD subtotal `120.00`, tax `24.00` and total `144.00`, with one item row. It is a controlled
walkthrough, not evidence of accuracy on arbitrary invoices. Try a digital invoice of your own
next; check every value and keep any failed attempt for diagnosis.

## Choose an extraction mode

| Mode | Input it can process | Setup |
| --- | --- | --- |
| Native rules | Digital PDFs with usable embedded text and supported layouts | Core quickstart above; no model downloads |
| Local LLM | Digital PDFs with usable embedded text | `model-ollama` extra, local Ollama/Qwen and hash-verified tokenizer assets; [setup guide](docs/getting-started.md#enable-local-llm-extraction) |
| Reviewed native/OCR + LLM | Digital PDFs, scanned PDFs, PNG/JPEG; route per page | Local LLM setup plus `ocr-paddle`, matching OCR assets/profile and a current audit/review; [provisioning boundaries](docs/getting-started.md#scans-and-photographs) |

The LLM implementation is merged into `main`. Its portable entry point is
`extract-workbench serve --extractor llm` with your local profile. The convenience scripts
`start-llm-ui.sh` and `start-local-ui.sh` reference maintainer-specific files in ignored `var/`;
**they are not fresh-clone installers**. Do not expect those files to arrive with Git.

## Current limitations

- One business document per upload, up to **10 pages** and **20,000,000 bytes**; additional
  pixel, context, response and time limits are enforced without silent truncation.
- Invoices and quotations are supported; receipts remain out of scope.
- The native quickstart cannot read scans. The optional OCR model is configured for English;
  a multilingual LLM does not guarantee correct Swedish OCR.
- Unfamiliar layouts can fail or return incorrect fields. The current LLM Telenor example retains
  unresolved currency/amounts, a missing subtotal and an extra summary row.
- Missing values stay missing; unknown currency can leave dependent amounts ambiguous.
- A successful attempt means a proposal passed structural/source-reference checks. It does not
  certify correct roles, arithmetic, full field recall or approval.
- Saved corrections, business approval, final export and automatic recovery are not implemented.

The rules development run matched the unchanged labels on **80/80 development documents** and
**10/10 smoke cases**. Those are development results for that rules path, not the new LLM's score
or a promise about new documents. Independent evaluation remains incomplete.
See [rules evidence](docs/evaluation/extract-remediation.md) and [LLM evidence](docs/evidence/extract/T050.md).

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `Required local setup is missing` from a launcher | Use the fresh-checkout commands above; launchers require separately provisioned files |
| Upload accepted but no preview/fields | Upload is separate from processing: click **Start new attempt**, then inspect the outcome |
| `no_usable_text` | The page needs OCR; native-only mode cannot read a scan |
| `model_incompatible` | Verify Ollama version, model digest and tokenizer/counting compatibility against your profile; preserve the failed attempt |
| `port_unavailable` | Choose a different `--port` and use that same port in the browser |
| `journal_read_failed` or storage error | Check the explicit migration and matching `--database` / `--artifacts` paths |

More operational detail: [runbook](docs/extract-runbook.md). Model-specific setup and errors:
[getting started](docs/getting-started.md).

## Development

Run local checks from an installed development environment:

```sh
uv run --locked --no-sync ruff check src tests
uv run --locked --no-sync ruff format --check src tests
uv run --locked --no-sync mypy
uv run --locked --no-sync pytest -q -m "not real_ocr and not real_model"
```

Real OCR/model checks need explicit local provisioning and separate execution. Mock/provider-free
tests verify software behavior, not extraction quality. Changes to dependencies belong in the
reviewed lockfile; documents, databases, model assets and secrets stay out of Git.

## Project map

| Location | Purpose |
| --- | --- |
| [`src/extraction_workbench/`](src/extraction_workbench/) | CLI/API/UI, page readers, routing, LLM/rules mapping, evidence and storage |
| [`configs/`](configs/) | Explicit limits, conventions and provider identities; model examples need local asset paths |
| [`examples/demo-invoice.pdf`](examples/demo-invoice.pdf) | Synthetic invoice for a first browser run |
| [`docs/architecture.md`](docs/architecture.md) | Components, conditional data flow and design trade-offs |
| [`docs/llm-extraction.md`](docs/llm-extraction.md) | LLM input/output, evidence checks and measured shortcomings |
| [`specs/001-extract-documents/`](specs/001-extract-documents/) | Requirements, design and task history |
| [`tests/`](tests/) | Contract, integration and explicitly provisioned real-provider checks |

The reusable [clear architecture diagrams skill](.agents/skills/clear-architecture-diagrams/SKILL.md)
is included. Ask Codex: `Use $clear-architecture-diagrams to explain this project.`

## License

[Apache License 2.0](LICENSE). Third-party models and dependencies retain their own licenses.
