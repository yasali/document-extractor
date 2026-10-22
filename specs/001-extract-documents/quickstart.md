# Extract synthetic operator walkthrough

Status: implemented commands, checked against current CLI and retained evidence on 2026-10-22.
Use the existing locked Python 3.12 environment. For a fresh installation, see the
[runbook prerequisites](../../docs/extract-runbook.md#environment-and-installation).
These are separate command groups; inspect each result before continuing.

## 1. Check location and declared capabilities

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
uv run --locked --no-sync extract-workbench --help
uv run --locked --no-sync extract-workbench doctor --config configs/extract-rules.toml
```

Expected: both exit `0` in the verified environment. Help lists doctor, fixtures, ingest, process,
inspect, eval, compare and serve. Doctor reports `native.installed: true`; OCR/model remain
`available: false`, `compatibility: unverified`. It does not load provider models, create storage
or certify the separate actual-provider probes. If the environment is missing, follow the runbook
setup section before these `--no-sync` commands.

## 2. Run the finite synthetic CLI walkthrough

The new output directory must be absent. This existing harness creates its own synthetic PDFs,
fresh journal/artifact store and finite owned-process interruption scenario. It uses core+dev
packages only; no OCR/model inference or evaluation corpus is involved.

```sh
mkdir -p var
uv run --locked --no-sync python tests/integration/test_cli_outcomes.py \
  --drill var/t039-operator-smoke-v1
```

Expected: fifteen named command outcomes, then final JSON with `case_count: 15`,
`all_expected_exits: true` and `quality_gate: not_assessed`. The harness itself exits `0` only when
all declared outcomes match. Keep a failed/partial directory for diagnosis; use a new suffix for
an explicitly agreed rerun. Do not delete or overwrite an earlier pack.

| Controlled operation | Expected command exit | Meaning |
| --- | ---: | --- |
| Doctor, native ingest/process | 0 | Metadata/container/native-control operation completed |
| Invalid container, incomplete processing | 1 | Explicit failure retained |
| Invalid configuration, review/export/recover | 2 | Usage/configuration error or unsupported command |
| Public process with model-mode profile | 3 | Required public capability unavailable; no model call |
| Competing processing owner | 4 | No competing attempt created |
| Owned controlled interruption | 130 | Interrupted attempt retained; helper reaped |
| Inspect the incomplete attempt | 0 | Reading a failure succeeds; extraction is still failed |

One native control has printed total 999.00 although its row/subtotal is 20.00. Extract preserves
that printed amount; arithmetic validation and approval are unavailable. The separate blank-page
control has no candidate. The interrupted control retains its original/history. These are
controlled lifecycle outcomes, not an extraction-quality score.

## 3. Inspect the returned identities without typing UUID placeholders

Run this read-only command after the walkthrough. It reads the actual saved ingest receipt,
validates its document UUID and calls the packaged inspection command on that same runtime.

```sh
uv run --locked --no-sync python - <<'PY'
import json
import subprocess
import sys
from pathlib import Path
from uuid import UUID

root = Path("var/t039-operator-smoke-v1").resolve()
receipt = json.loads((root / "ingest-native.stdout.txt").read_text())
document_id = str(UUID(receipt["document"]["document_id"]))
result = subprocess.run([
    sys.executable, "-m", "extraction_workbench.cli", "inspect",
    "--document", document_id,
    "--database", str(root / "journal.sqlite"),
    "--artifacts", str(root / "files"),
], check=False)
raise SystemExit(result.returncode)
PY
```

Expected: exit `0`; the document ID matches `ingest-native.stdout.txt`; its attempt is succeeded and
its candidate remains proposal-only with approval unavailable. Inspect source/evidence references,
raw/normalized values, statuses, page outcomes and history. A typed or schema-valid proposal still
needs semantic review; a processing success is not application approval.

The immutable walkthrough pack should remain a reference. For browser Start/Retry/upload actions,
use the runbook's [separate interactive scratch runtime](../../docs/extract-runbook.md#interactive-synthetic-scratch-runtime),
which copies only this synthetic source. Never repurpose an accepted audit/batch journal.

## What this walkthrough establishes

It verifies usable commands and retained outcomes for these synthetic inputs. The actual native
80-document development measurement is still 0/80 exact, with 0/10 smoke and no proposed fields.
An empty semantic-audit queue has undefined support, not 100%. OCR/model compatibility is limited
to the separately recorded local probes; the public entry stays native-only. Protected 40/access
and independent-label gates, SC-007 and full Extract readiness remain open.

See the [runbook](../../docs/extract-runbook.md) for fresh setup, exact command arguments, browser
preview, manual retry, cancellation, evaluation references and troubleshooting. No automatic
recovery, approval, correction commit or final export is available.


## Optional stacked native layout

`process --native-layout stacked-v1` is an explicit CLI policy for stacked field labels and
conservatively inferred supplier headings. Omission preserves legacy behavior; browser actions
still use legacy rules. Follow the runbook's [fresh-scratch example](../../docs/extract-runbook.md#opt-in-stacked-native-fields).
Verified synthetic controls succeed; the80-case saved-text replay constructs35 proposals without
scoring them. Original scored baselines, protected evaluation and semantic-quality gaps remain
unchanged. This option does not enable OCR/model processing or approval.
