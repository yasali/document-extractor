# Audited native/OCR rules baseline

**State, 2026-10-20**: Learner executed the audited batch; all twelve terminal predictions are
retained and all failed unclassifiable_document. Thirteen pages were observed (ten native, three
PaddleOCR); no complete candidate exists. Learner preparation and dev/smoke scoring are complete and readback verified: exact-document
correctness is 0/12 and 0/10. Learner explicitly accepted baseline/implementation review on 2026-10-20; T024 is complete. OCR observation capability is measured; field accuracy and full Extract
readiness are not established. The negative baseline is retained.

## What this run measures

The explicit `extract-audited` command selects the audited routed pipeline for this invocation.
It uses native text where usable and the provisioned PaddleOCR profile where required. Mapping
requires the accepted ten-overlay collection and separate learner decision record. Every batch
and attempt binds the review policy and hashes. Missing, stale or changed review/geometry/profile
inputs block this entry. The gate is local operator policy, not a digital signature against a
filesystem owner who can change trusted inputs.

Rules and layout support remain bounded. A scalar can cite an exact text span inside a whole OCR
line while retaining that line's measured box. Shared line geometry cannot justify separate table
columns; it fails explicitly. The existing zero-degree routed trial remains; the rotated audit
does not provide automatic orientation selection. Recognition and mapping failures remain failures.

Use the unchanged twelve development sources at `var/fixtures/extract-initial-v1`, with their ten
smoke members. Preserve the T019 negative native baseline, corpus, independent labels, scorer,
thresholds, profiles and earlier audit/runtime bytes. Extraction reads source bytes without labels.
Only the separate preparation operator reads development labels; held-out material is excluded.

## Learner checkpoint 1: extract

Run this shell command from the repository. This creates a new dedicated runtime, including its
private journal migration, and performs real OCR as needed. The output must not already exist.

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
uv run --locked --no-sync python -m extraction_workbench.baseline extract-audited \
  --corpus var/fixtures/extract-initial-v1 \
  --output var/t024-ocr-rules-baseline-v1 \
  --config var/ocr-paddle-profile-v1.toml \
  --audit-collection var/t024-evidence-review-v1 \
  --audit-review var/t024-overlay-review-v1.json \
  --review-sha256 cb28ac8b0455536f3fe7843c32e99b8fc9c357d775b5cbed5cc431e6174d63d6
```

Return the final JSON receipt before continuing. Expected version: `extract-audited-rules-batch-v1`;
intended count 12; audit collection/review/authorization hashes; predictions and explicit outcomes
for every intended case. Exit 1 can mean retained processing failures, not a broken receipt. Exit
130 retains cancellation accounting; exit 2 reports a tool/input failure. Do not delete a partial
run or retry into the same directory. Preserve unknown/unexecuted cases for inspection.

The learner inspect step compares native/OCR methods, actual retained observations and failure
codes with successful candidates, if any. A provider observation is not itself a correct invoice.
Mentor may verify metadata and hash/identity joins without opening actual independent labels.

## Later learner checkpoints: prepare, then score

After extraction readback, prepare the independent inputs in a new directory:

```sh
uv run --locked --no-sync python -m extraction_workbench.baseline prepare \
  --corpus var/fixtures/extract-initial-v1 \
  --run var/t024-ocr-rules-baseline-v1 \
  --output var/t024-ocr-rules-evaluation-input-v1 \
  --config var/ocr-paddle-profile-v1.toml
```

Expected `extract-audited-prepared-v1`, 12 cases and 10 smoke members. This checks frozen audit
proof and prediction/scorer joins; it does not rerun OCR or newly attest current provider readiness.
The original live gallery is not needed to validate the saved proof. Preparation alone is not
an accuracy result. Preserve all independent expected values and original label hashes.

Score the unchanged saved predictions separately, retaining both receipts:

```sh
uv run --locked --no-sync extract-workbench eval --split dev \
  --config var/ocr-paddle-profile-v1.toml \
  --input var/t024-ocr-rules-evaluation-input-v1 \
  --output var/t024-ocr-rules-report-dev-v1
```

```sh
uv run --locked --no-sync extract-workbench eval --split smoke \
  --config var/ocr-paddle-profile-v1.toml \
  --input var/t024-ocr-rules-evaluation-input-v1 \
  --output var/t024-ocr-rules-report-smoke-v1
```

Expected denominators are 12 and 10, including failures and unpredicted cases. The frozen scorer
can return 1 for retained execution failures or 3 for unavailable capability. A completed report
does not imply its values are correct. No expected-error waiver or successful subset is allowed.
Inspect exact-document correctness, field/status outcomes, rows, unsupported fills and trace links;
`quality_gate` remains `not_assessed`. Comparison must preserve the original T019 results and
attribute changes to this separately identified pipeline/profile, without implying classifier repair.

## Verification and remaining evidence

New deterministic checks cover the review gate, explicit mapping method, source spans/line boxes,
owned worker/publication failures, cancellation, complete batch accounting and frozen preparation
joins. They use independent disposable sources, simulated OCR and simulated twelve-case outcomes.
They establish software behavior; actual baseline measurements remain unknown until learner runs.
See [T024 evidence](../evidence/extract/T024.md) for observed verification and exact identities.

T024 closes after the retained real baseline, metadata readback, independent dev/smoke reports and
learner review. Model work requires its own later approval. Independent conceptual explanation
remains unassessed: explain why alignment acceptance and baseline measurement precede model tuning.


## Learner extraction observed — 2026-10-20

The checkpoint-1 extraction command above is now completed history. Its output directory exists;
do not reuse it. Batch 2d6cb631-337c-4eb0-95b8-dc78e2033f20 retains all twelve terminal predictions,
no unpredicted cases and extraction exit 1. All twelve fail unclassifiable_document; no candidate
exists. Of thirteen pages, ten use native text and three use PaddleOCR (dev-003/004/010). All pages
are observed; all 28 workers returned 0 and were reaped. OCR therefore improves acquisition over
T019's three no_usable_text failures, while downstream classification still blocks every case.
These outcomes do not measure field accuracy or establish semantic evidence correctness.

Mentor read-only verification matched the pasted receipt, 61 hashed run files, 143 journal-linked
artifact hashes, twelve typed pipeline/prediction/inspection/journal joins, thirteen routing records,
three actual capture/bitmap/provider/geometry joins and twelve failed audited mapping results.
Original gate/profile/scorer identities match. No new provider call, label read, migration or
runtime mutation occurred during readback. See [the evidence record](../evidence/extract/T024.md).

Next learner command is checkpoint 2, prepare, above. Its fresh output directory is absent. Return
the preparation receipt before running dev/smoke scoring. Keep all twelve/ten report members and
all failures; no error waiver or classifier tuning. Independent explanation remains unassessed.


## Learner preparation observed — 2026-10-20

Checkpoint 2 is complete: extract-audited-prepared-v1 for batch
2d6cb631-337c-4eb0-95b8-dc78e2033f20 retains twelve cases and ten smoke members.
READY digest: 89ea12c075cf7c32c0e2ab64c1882efadc0275b0ec2cf89bd888658f34174d96.
Mentor checked manifest/projection/source-run/audit/scorer joins and unchanged prediction bytes.
Dataset and all twelve original/projected label digests match the frozen T019 metadata; mentor
did not open dataset.json or label contents. Inventory is sixteen declared members plus READY.
This is prepared-input integrity evidence, not scored accuracy or semantic support.

Both report directories are absent. Next run the two eval commands above separately, retaining
both receipts even when the first exits 1. Twelve known classification failures remain in the
development report and their ten smoke members remain in smoke; no expected-error waiver exists.
The commands read saved predictions and independent inputs without another extraction. T024
remains open pending both measured reports/readback and learner review.


## Learner dev/smoke scoring observed — 2026-10-20

Both scoring commands above are completed history. Preserve their output directories. Reports
retain all cases and all failed classifications, with no expected-error waiver. Both operation
and scorer exit codes are 1.

| Measured outcome | Development | Smoke |
|---|---:|---:|
| Retained cases | 12/12 | 10/10 |
| Exact-document / execution successes | 0/12 | 0/10 |
| unclassifiable_document failures | 12 | 10 |
| Field / status correctness | 0/192 | 0/160 |
| Eligible value correctness | 0/189 | 0/157 |
| Row recall | 0/24 | 0/20 |
| Row precision | Undefined (0/0) | Undefined (0/0) |
| Unsupported fills | 0 | 0 |

Saved reports: development var/t024-ocr-rules-report-dev-v1/1871dfd0-e83c-448e-9085-0288dd802eb4.json;
smoke var/t024-ocr-rules-report-smoke-v1/80d90372-c485-4fcb-9873-8b21aec58c4d.json.
See T024 evidence for run/READY/report hashes. All cases retain trace links, original version
manifests and unchanged predictions; all four family slices remain. Mentor verified report/
prediction/input-manifest bytes and typed identity joins without opening dataset/label contents.

OCR acquisition improved over T019's three no_usable_text outcomes, but the deterministic mapper
still fails classification. Both baselines have zero exact-document successes. Zero unsupported
fills occurs with no complete candidates; it does not establish correct extraction. Row precision
is undefined, and semantic evidence support remains unknown. quality_gate is not_assessed.
No model, classifier tuning or new source implementation was run for this readback.

The remaining T024 checkpoint is learner baseline/implementation review; no further terminal
command is required. Acceptance records this retained measurement, including its failures and
capability gap. Keep T024 unchecked until review is explicitly observed. Later implementation
requires a separately scoped approval; independent conceptual explanation remains unassessed.


## T024 review accepted — 2026-10-20

Learner explicitly replied **Approve T024** after review of the verified reports and limitations.
T024 is complete: the accepted overlay gate, audited rules tooling, real retained observations,
independent preparation and dev/smoke reports are recorded. No further T024 command is required.
The 0/12 and 0/10 results, classification failures and acquisition improvement remain unchanged.
Acceptance establishes completion of this baseline task; field accuracy, native recognition repair
and full Extract readiness remain unresolved. Independent explanation remains unassessed.
T025 is the next proposed mapping-unit/schema task and requires its own bounded approval.
