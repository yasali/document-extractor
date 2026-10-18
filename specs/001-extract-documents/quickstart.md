# Extract verification guide

**Status**: Design approved by the learner on 2026-10-18. The application has not been implemented.
The learner runs important commands, predicts relevant outcomes and shares evidence after each
bounded step. Do not run every section as a batch.

## Available now: review the design

These commands use existing files/tools and are safe to run from the project terminal:

```bash
cd /Users/Yasir.Ali/yasir_docs/document-extractor
less specs/001-extract-documents/plan.md
```

Use Space to advance and q to exit. Read supporting documents as needed:

```bash
less specs/001-extract-documents/data-model.md
less specs/001-extract-documents/contracts/interfaces.md
```

`research.md` explains choices/sources/alternatives. `quickstart.md` is this verification guide.
Design approval is recorded. The custom checklist, task generation and consistency analysis follow.
Do not treat a copied plan template, a clean Git tree or checklist approval as working software.

## Future: foundation setup and static checks

Everything in the remaining sections is a proposed command/scenario requiring implementation
and an approved bounded task first. No `pyproject.toml`, application CLI, tests or lockfile exists
yet. The mentor must confirm each command's prerequisites and exact names when handing off its task.

For the approved foundation task, the learner will create the Python 3.12 project/environment and
resolve only agreed dependencies with uv. The initializer may choose a different import package;
the mentor must align the build/CLI configuration to `extraction_workbench` before verification.
Exact installation commands are supplied with that task, after plan/checklist/tasks/analyze review.
OCR installation/model acquisition is a separate platform experiment, never hidden in app startup.

After the scaffold, lockfile and meaningful tests exist, the planned checks are:

```bash
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy src/extraction_workbench
uv run --locked pytest -q -m 'not real_ocr and not real_model'
```

Expected: static checks succeed and deterministic contract/integration tests pass. Real-adapter
checks excluded here do not count as successful extraction evidence. Missing markers/test files
are a scaffold defect, not permission to report a pass.

## Future: capability and real-provider gates

Once implemented:

```bash
uv run --locked extract-workbench doctor
```

Expected: a read-only version/capability report; no installs, downloads, inference or database
creation. Missing providers remain unavailable. The rules path may be testable on native inputs
without model inference; a page requiring unavailable OCR must fail visibly.

Separately, after explicit asset provisioning and task-specific prerequisites:

```bash
uv run --locked pytest -q -m real_ocr tests/real_adapters/test_ocr.py
```

Expected: real English fixture text/geometry and provider identities, followed by manual overlay
inspection. A missing selected provider fails the requested real check; it is not a mock success.

```bash
uv run --locked pytest -q -m real_model tests/real_adapters/test_model_compatibility.py
```

Expected: a new extraction-specific compatibility report for actual nested/nullable/enum schemas,
rendered-prompt counting, output termination, the single repair, timeouts and cancellation. Historical
passage-selection probes are insufficient. No acquisition or budget expansion occurs automatically.

## Future: initial fixtures and deterministic baseline

After the generator, independent observable labels and manifest are implemented and reviewed:

```bash
uv run --locked extract-workbench fixtures --split dev
```

The first approved invocation produces only the scoped 12 development documents, their labels and
the ten-case development smoke definition. Inspect rendered source/labels; omitted/unreadable
fields must not expose latent values. Full 120-record expansion is a later bounded task, using a
frozen family split. Do not supply any held-out location to this coding-agent session.

After confirming that the fixture generator created `data/demo/invoice.pdf`:

```bash
uv run --locked extract-workbench ingest --file data/demo/invoice.pdf
```

Expected: document ID and content hash or a specific rejection. Copy the actual returned document ID
into the next command; `DOC_ID` below is a placeholder and cannot be used literally:

```bash
uv run --locked extract-workbench process --document DOC_ID --config configs/rules.json
uv run --locked extract-workbench inspect --document DOC_ID
```

Predict which pages use native text or OCR. Inspect raw/normalized values, statuses, evidence and
failed stages. Reupload identical bytes under another filename: expect shared content identity,
distinct document records and retained attempts. A complete result remains an unapproved proposal.

After rules extraction and the separate scorer exist:

```bash
uv run --locked extract-workbench eval --split smoke --config configs/rules.json
```

Expected: all cases retained, per-field/status/row outcomes, failures, run identity and trace links.
Schema-valid wrong values remain failures. A report exit code alone is not an accuracy gate.
Run the 12-case development baseline before any mapper tuning and retain it unchanged.

## Future: preview and source evidence

After the API/template/runner integration task:

```bash
uv run --locked extract-workbench serve --port 8001
```

Expected: loopback UI at `http://127.0.0.1:8001`; an occupied port is an error. In the browser, upload
one synthetic document, start a profile, inspect progress and select fields to highlight their
sources. Check keyboard controls and textual statuses. Inspect ten native/scanned/rotated/multi-page
overlays before accepting mapping readiness. No approval, correction commit or final export exists.
Ctrl+C stops this server; saved original/attempt evidence remains.

## Future: model baseline and failure experiments

After the model compatibility gate, preserve the same page observations/labels and run the model
profile separately. Compare actual returned run IDs, never placeholder IDs. Change only one
provider/prompt/context variable per experiment; record it. Keep failures and known/unknown usage.

Before each fault drill, state a prediction and hypothesis. Inspect the first relevant stage; ask
for hints before a full diagnosis. Required Extract cases include:

| Case | Evidence required |
| --- | --- |
| Missing tax versus printed zero | null/missing versus 0.00/extracted with source evidence |
| Illegible amount or ambiguous date/currency | No guessed value; region/convention finding retained |
| Mixed native/scanned PDF | Different recorded page methods; no omitted required page |
| Rotated/cropped page or image orientation | Correct transformed overlay; wrong transform fails |
| Two separate invoices in one PDF | Bundle rejection; no merged candidate or automatic splitting |
| Repeated page headings/legitimate identical rows | Single-document continuation supported; rows not deleted |
| Invalid model schema or foreign evidence | Preserved failure; at most one eligible shape repair |
| Deadline/context/output bound | Specific error; no silent truncation or extra semantic retries |
| Missing OCR/model, one failed page, parent interruption | Explicit incomplete/failed/interrupted attempt and retained diagnostics |
| Manual retry after stopped processing | New attempt, same original, earlier evidence retained; no automatic recovery claim |
| Source instruction or script-like markup | Inert text; no code/link execution or approval |

Save the regression evidence and learner explanation. Only after these scoped checks, baseline
inspection, full-manifest gate and milestone review may Extract be considered complete. A later
feature's arithmetic, review durability, export or migration commands remain unavailable here.
