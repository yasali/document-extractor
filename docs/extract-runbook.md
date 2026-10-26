# Extract local operator runbook

For a fresh clone, use [the README quickstart](../README.md#quickstart) and
[public LLM setup guide](getting-started.md). This older runbook retains historical command
and experiment details; its native-only/model-unavailable statements describe the earlier
default path. Current `serve --extractor llm` explicitly enables the merged local LLM path.

Checked against implemented CLI/services and retained task evidence through 2026-10-23. Commands below
assume the repository root. The supported target is the existing ARM64 macOS/Python 3.12 machine.
Use [quickstart](../specs/001-extract-documents/quickstart.md) first for the finite synthetic drill.
Keep earlier accepted corpora, audit packs and runtime roots as reference evidence.

For the current provisioned local UI, use `./start-local-ui.sh` from the repository root and open
http://127.0.0.1:8001/. Upload a PDF, PNG or JPEG, then choose **Start new attempt**. This launcher
selects the reviewed `stacked-v2` native/OCR pipeline and creates only `var/local-ui-v1` on first
use. The plain `serve` command below still starts in legacy native-only mode. See the README for
current development results and limitations.

## Environment and installation

The verified local tools are Python 3.12.14 and uv 0.12.5. The project requires Python 3.12 and the
reviewed uv.lock. An existing provisioned .venv needs no new sync: use the documented
`uv run --locked --no-sync` commands. `--no-sync` assumes that environment is already installed.

For a **fresh core-only checkout/environment**, after Python 3.12.14 and uv are available:

```sh
uv sync --locked --no-default-groups --group dev \
  --python 3.12.14 --no-python-downloads \
  --no-build --no-binary-package document-extractor
```

This installs the editable package and locked core/dev dependencies. It requires access to their
package wheels and the declared isolated build requirement; only this project may build from
source. Global `--no-build` without the project exception rejects the editable package. No Python
download is requested by this command; install the agreed interpreter separately if it is absent.
A core-only sync removes optional packages from an existing environment, so this is a fresh-setup
recipe rather than a maintenance command for the provisioned OCR/model environment.

OCR/model extras, native-provider imports and hashed local model assets have separate task-specific
provisioning/compatibility procedures. The public application does not download them at startup.
Do not recreate the lock or silently install every extra to resolve an application failure.
No account/system/permission setup is needed for the documented existing-environment walkthrough.

## Current command surface and limits

```sh
uv run --locked --no-sync extract-workbench --help
uv run --locked --no-sync extract-workbench process --help
uv run --locked --no-sync extract-workbench serve --help
```

| Command | Required inputs / behavior |
| --- | --- |
| doctor | Optional `--config`; metadata/asset hashes only, no storage initialization or inference |
| fixtures | `--split dev`, optional new `--output` under var; reviewed initial 12 generator only |
| ingest | `--file`, optional rules config; valid container is not a classified business document |
| process | `--document UUID --config PATH`, optional `--retry-of UUID`, `--native-layout legacy|stacked-v1|stacked-v2` and explicit reviewed OCR audit flags |
| inspect | `--document UUID`, optional `--attempt UUID`; history/diagnostics and any proposal |
| serve | Optional `--config`, `--port` and the same explicit layout/audit flags; loopback browser/API; default 8001 and legacy layout |
| eval | `--input PATH --config PATH --split dev|smoke --output NEW_PATH`; saved predictions only |
| compare | `--baseline UUID --candidate UUID --baseline-dir PATH --candidate-dir PATH` |

Ingest/process/inspect/serve accept explicit `--database` and `--artifacts`. Defaults are
var/workbench.sqlite3 and var/artifacts, but **nothing initializes or migrates those paths
implicitly**. Use the fresh scratch recipe below. There is no init-db, approve, review, export or
recover command. Original proposal inspection is not an approved export.

The reviewed OCR path is opt-in through the trusted CLI/launcher, with all audit flags required;
ordinary `serve` remains native-only. A model-mode process request returns `3` before runtime
access; there is no model fallback in the UI. Doctor is a read-only inventory, so its static OCR/
model availability fields are not a health result for an explicitly configured live session.
The UI labels its selected processing mode separately. Matching package versions/assets alone do
not certify accuracy on a new document.

Defaults in configs/extract-rules.toml are inclusive: 20,000,000 bytes, 10 pages, 12,000,000 rendered
pixels/page and 6000 pixels/side, with one attempt/worker, 60s/page-worker and 900s/attempt budgets.
PDF/PNG/JPEG containers are accepted subject to checks; native-only processing does not turn scan
images into text. Exceedance fails rather than truncates. Preflight ingress and synchronous host
image preparation are not independently hard-preempted: worker budgets do not establish a universal
wall-clock bound. See [T017](evidence/extract/T017.md) and [T021](evidence/extract/T021.md).

## Interactive synthetic scratch runtime

Complete the quickstart drill first. It produces var/t039-operator-smoke-v1/native.pdf. The next
command copies **only that synthetic PDF** into a new, disposable interactive runtime; it does not
open or migrate the sealed drill database. Run once. If the new root already exists, stop and
inspect it; agree a new suffix before another initialization. Partial output is retained on errors.

```sh
uv run --locked --no-sync python - <<'PY'
from pathlib import Path
from alembic import command
from alembic.config import Config
from extraction_workbench.artifacts import ArtifactStore
from extraction_workbench.storage import journal_engine

source = Path("var/t039-operator-smoke-v1/native.pdf").read_bytes()
root = Path("var/t039-interactive-v1").resolve()
root.mkdir(mode=0o700)
engine = journal_engine(root / "journal.sqlite")
try:
    with engine.begin() as connection:
        settings = Config("alembic.ini")
        settings.attributes["connection"] = connection
        command.upgrade(settings, "0001_extract_journal")
finally:
    engine.dispose()
with ArtifactStore(root / "files", create=True):
    pass
(root / "native.pdf").write_bytes(source)
print("Initialized synthetic scratch runtime:", root)
PY
```

Expected: baseline schema and artifact storage created only in the new root. This is an explicit
migration for new scratch storage, not a migration/recovery recipe for an existing journal.

In the same terminal, ingest the synthetic source and derive the document UUID from its receipt:

```sh
uv run --locked --no-sync extract-workbench ingest \
  --file var/t039-interactive-v1/native.pdf \
  --config configs/extract-rules.toml \
  --database var/t039-interactive-v1/journal.sqlite \
  --artifacts var/t039-interactive-v1/files \
  > var/t039-interactive-v1/ingest.json
T039_DOCUMENT_ID="$(uv run --locked --no-sync python -c 'import json; from pathlib import Path; from uuid import UUID; print(UUID(json.loads(Path("var/t039-interactive-v1/ingest.json").read_text())["document"]["document_id"]))')"
uv run --locked --no-sync extract-workbench process \
  --document "$T039_DOCUMENT_ID" --config configs/extract-rules.toml \
  --database var/t039-interactive-v1/journal.sqlite \
  --artifacts var/t039-interactive-v1/files
uv run --locked --no-sync extract-workbench inspect \
  --document "$T039_DOCUMENT_ID" \
  --database var/t039-interactive-v1/journal.sqlite \
  --artifacts var/t039-interactive-v1/files
```

Expected: ingest exit `0`, process exit `0` for this specifically framed native control and inspect exit `0`. Process
prints an initial attempt line followed by the final result; its output is JSON lines, not one
JSON object. Inspect prints one JSON object. All fields remain proposals; printed 999.00 stays
999.00, with no arithmetic verdict or business approval. Arbitrary real documents can still fail.
On an ingest/config error, inspect that error before continuing; never substitute a guessed UUID.

## Opt-in stacked native fields

After ingestion into the fresh interactive scratch runtime above, select the new policy explicitly:

```sh
uv run --locked --no-sync extract-workbench process \
  --document "$T039_DOCUMENT_ID" --config configs/extract-rules.toml \
  --native-layout stacked-v1 \
  --database var/t039-interactive-v1/journal.sqlite \
  --artifacts var/t039-interactive-v1/files
```

Use the same terminal where the preceding ingestion derived `T039_DOCUMENT_ID`. This command
creates a new attempt; old attempts remain available. The synthetic inline control also works
under this policy. Arbitrary documents can still fail with exit1. Omission of `--native-layout`
(or explicit `legacy`) preserves the original mapper. Invalid policy names exit2 before storage.
The flag is a `process` CLI option, not an API request field or browser Start/Retry setting.

Stacked-v1 associates explicit labels with unique nearby values. It preserves printed totals,
missing/zero tax, unresolved dates/currencies and row order. Supplier headings inferred from
layout carry `inferred_supplier_heading` warnings. Non-field prose retained after totals carries
`unmapped_source_context`; inspect those source regions. Competing values/headings, unsupported
content and incomplete pages do not become a successful subset. This remains native-only: no
OCR/model is enabled. A successful proposal is not a correctness or approval decision.

T041 verifies the full CLI/owned-worker path on new synthetic controls. Its separate all 80
saved-observation diagnostic constructs35 proposals, with40 incomplete native inputs, four
unresolved field values and one unsupported split value. No gold labels were read, no scorer
ran, and no candidates were published by that diagnostic. Original0/80 and 0/10 scored baselines
and their runtimes remain unchanged. See [T041 evidence](evidence/extract/T041.md). The subsequent
[full T042 run](evaluation/extract-stacked-development.md) scores 35/80 development and6/10 smoke
exact matches against unchanged labels, with all 45 failures retained.

## Browser preview and progress

Use that new interactive runtime, in the same terminal:

```sh
uv run --locked --no-sync extract-workbench serve --port 8001 \
  --config configs/extract-rules.toml \
  --database var/t039-interactive-v1/journal.sqlite \
  --artifacts var/t039-interactive-v1/files
```

Open http://127.0.0.1:8001/ and select the synthetic document. The server stays in the foreground;
Ctrl+C stops it. From a second terminal, responsiveness alone can be checked with:

```sh
curl --fail --silent --show-error http://127.0.0.1:8001/health
```

Expected health JSON is `{"responsive":true}`. It proves transport responsiveness only. An
occupied port produces port_unavailable; leave the existing listener alone and explicitly choose
another port, such as 8002, for this server. Use that same port in the browser/health URL.

Inspect raw and normalized values/statuses, findings, page failures and attempt history. Select a
field to highlight its associated source; use keyboard controls and visible status text. Native
word boxes and OCR line-region boxes have different granularity in the separate audit tools.
Alignment proves location, not that the proposed role/value is semantically right. A failed page
shows diagnostics and prevents a complete candidate; a successful page is not a complete document.
Start/Retry creates a new attempt and may replace the selected attempt view, while old history
remains. New browser uploads make new document records; they do not approve previous proposals.

The UI uses a same-origin session nonce for writes and allowlisted profiles; no manual token or
permissive CORS setup is needed. Source filenames/text stay inert. There are no approval, persisted
correction, final export or automatic recovery controls. See [T018](evidence/extract/T018.md),
[T030](evidence/extract/T030.md) and [T032](evidence/extract/T032.md) for verified scope and limits.

## Manual retry and interruption

Stop the scratch server before this terminal sequence and retain T039_DOCUMENT_ID from the
walkthrough. Capture the actual latest attempt UUID, then explicitly create a linked retry:

```sh
T039_RETRY_OF="$(uv run --locked --no-sync extract-workbench inspect --document "$T039_DOCUMENT_ID" --database var/t039-interactive-v1/journal.sqlite --artifacts var/t039-interactive-v1/files | uv run --locked --no-sync python -c 'import json, sys; from uuid import UUID; print(UUID(json.load(sys.stdin)["attempts"][-1]["attempt_id"]))')"
uv run --locked --no-sync extract-workbench process \
  --document "$T039_DOCUMENT_ID" --retry-of "$T039_RETRY_OF" \
  --config configs/extract-rules.toml \
  --database var/t039-interactive-v1/journal.sqlite \
  --artifacts var/t039-interactive-v1/files
uv run --locked --no-sync extract-workbench inspect \
  --document "$T039_DOCUMENT_ID" \
  --database var/t039-interactive-v1/journal.sqlite \
  --artifacts var/t039-interactive-v1/files
```

Expected: a distinct attempt ID with retry_of_attempt_id equal to the captured UUID; same original,
earlier attempt/evidence retained. A retry of the wrong document is rejected. Busy ownership returns `4`
without a competing attempt. There is no automatic retry loop or reason to kill an unrelated process.

For foreground processing, Ctrl+C requests cancellation and, when interruption wins before terminal
completion, returns `130` with an interrupted attempt and reaped owned workers. The finite quickstart
drill verifies this with an inert owned helper; a fast native document may finish before a manual
Ctrl+C. Preserve both the initial attempt line and final outcome. After an abrupt parent death or
uncertain publication, inspect persisted history before deciding a next action. Do not delete locks,
edit SQLite, infer success from missing output or claim a universal cleanup/recovery guarantee.

## Exit codes and troubleshooting

| Exit/code | Operator interpretation and next step |
| --- | --- |
| 0 | Requested operation succeeded under its contract; inspect can read a failed extraction successfully |
| 1 | Rejected/failed processing or scored mismatch; inspect retained error/attempt and keep evidence |
| 2 | Usage/config error; check help, UUID, TOML and explicit runtime arguments |
| 3 | Required capability unavailable/incompatible; public process is native-only; use the separate approved probe path |
| 4 | Processing busy; wait for the owner and inspect before explicit retry |
| 130 | Controlled cancellation/interruption; inspect history and worker receipts |
| runtime_storage_unavailable or artifact storage error | Initialization is explicit; confirm the intended scratch root before creating any new storage |
| unclassifiable_document | Business identity/layout unresolved; keep failure and source; no automatic splitting |
| no_usable_text | A required page has no usable native text; installed OCR is not public-path OCR |
| deadline/context/output limit | Preserve the named bound and stage; no truncation, extra semantic repair or silent budget increase |
| FileExistsError in a standalone pack generator | Preserve the existing/partial output; use a separately agreed fresh suffix |
| PermissionError for local test sockets/process inspection | Report the sandbox limitation and narrowly rerun owned fixtures with permission; do not skip the tests |

`runtime_storage_unavailable` is the CLI's stable error for an absent/unmigrated journal or unusable
runtime layout; detailed storage errors depend on where initialization/operation failed. Report
the actual safe error code instead of inventing a missing-provider diagnosis. See [CLI evidence](evidence/extract/T033.md).

## Separate evaluation, provider and CI evidence

Evaluation consumes saved predictions separately from extraction. The frozen command requires
input, config, split and a fresh output. Compare additionally requires both actual saved run UUIDs
and report directories; incompatible source/label membership is rejected rather than intersected.
Use [T035 initial comparison](evaluation/extract-initial-comparison.md) and the
[development measurement guide](evaluation/extract-development-audit.md) for the recorded flows.
Do not rerun extraction/scoring against accepted output roots or relabel the 12-case model run as 80.

These are existing local reference packs, with their original run/code identities retained:

| Local path | Recorded scope |
| --- | --- |
| `var/t033-cli-outcomes-v1` | Fifteen synthetic CLI lifecycle outcomes; accepted original control |
| `var/t037-native-development-v1` | Eighty retained native-only failed predictions |
| `var/t037-native-dev-report-v1/report` | Exact-document correctness 0/80 |
| `var/t037-native-smoke-report-v1/report` | Original ten smoke cases; correctness 0/10 |
| `var/t037-semantic-audit-v1` | Eighty failed cases; zero proposed fields; support undefined |
| `var/t042-stacked-development-v1` | Eighty fresh stacked-native attempts; 35 proposals/45 failures |
| `var/t042-stacked-dev-report-v1/report` | Exact matches against unchanged labels 35/80 |
| `var/t042-stacked-smoke-report-v1/report` | Original ten smoke cases; exact matches 6/10 |

They are local ignored artifacts, not files supplied by a clean checkout. Use the tracked evidence
reports for their pinned hashes/provenance; keep the actual roots unchanged. A documentation
update does not rerun those experiments or change their historical code identities.

The original legacy native development baseline is exact 0/80, smoke 0/10, 40 classification failures
and 40 no_usable_text failures, zero proposals. Its semantic-audit rate is undefined/not_assessed.
The new explicit stacked-native path scores 35/80 and6/10, as recorded in the
[T042 measurement](evaluation/extract-stacked-development.md); independent semantic support remains
unassessed. No expected-error waiver removes failures. The synthetic control's printed 999.00 proposal
is not an improvement result, arithmetic validation or a release grade.

Optional actual-provider history: [OCR compatibility](evidence/extract/T020.md),
[geometry](evidence/extract/T021.md), [routing](evidence/extract/T022.md),
[local-model labelled-only compatibility](evidence/extract/T026.md) and
[initial model batch](evidence/extract/T029.md). These tools require their named local profiles,
hash-bound assets/proofs and new outputs; they never run from doctor or application startup.
Historical failures and labelled-only model limits remain preserved.

The GitHub Actions workflow was removed at the user's request on 2026-10-22.
The local commands exclude four real-provider checks. Historical local
verification was 1840 broad passes plus three permission-dependent rerun passes, with static checks;
it was not one green full invocation. Hosted bootstrap/execution remains unmeasured. See
[T038](evidence/extract/T038.md). Protected40 preparation/access, independent label-value audit,
SC-007 and full milestone readiness remain open. Later Validate/Review/Evolve work is separate.


## T050: Explicit local LLM browser

Use `./start-llm-ui.sh` for the separate local Qwen extractor on port 8766. It initializes only
`var/local-llm-ui-v1/` when absent and reuses existing model/tokenizer/OCR assets; no download.
Follow [the LLM guide](llm-extraction.md) for processing, source inspection, limits and failure
semantics. The existing rules launcher and all historical attempts remain unchanged. No model
accuracy, approval or release claim follows from selecting this path.
