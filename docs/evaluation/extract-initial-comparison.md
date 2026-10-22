# Initial saved rules/model comparison — T035

**Status, 2026-10-22**: T035 approved; operator support and synthetic controls implemented.
Learner preparation and mentor metadata readback are verified; four evaluation reports and two
comparisons remain learner-run and pending.
No new accuracy score is claimed here. T024's historical rules result is0/12 development and0/10
smoke; T029's seven mechanically accepted proposals are still unscored.

## Frozen experiment and attribution limits

Reuse T024 audited rules predictions and T029 model predictions. Source-only preflight verifies
all61 rules/41 model declared members, twelve prediction/attempt joins, thirteen unchanged page
observations and57 byte-identical original/rebound artifact pairs. Observation IDs/text/tokens/
regions/geometry are unchanged except the recorded attempt/artifact identity rebinding.
The actual independent dataset and labels have not been opened in ordinary mentor context.

T029 used later source-group/boundary/code/prompt/normalization policies. Reports must expose
these differences; a change in metrics cannot be attributed solely to the model. Keep the entire
12-case development and ten-case smoke denominators, including non-invoked cases and failures.
A real_adapter transport identity does not prove that every case invoked inference. The preparation
provenance separately preserves each case's model_execution and retained call count from outcomes.
Seven proposals, two model failures and three non-invoked boundary failures remain distinct.

The preparer is an explicit learner-side development-label consumer after extraction. It copies
existing expectations/labels and model predictions byte for byte; it does not invoke scoring,
a provider or extraction. Procedural separation is not OS-enforced label isolation. No held-out
material may be supplied. All output roots below must be new; preserve partial/old outputs.

## Checkpoint 1 — learner prepares independent model inputs

Completed history: learner executed this preparation group and mentor verified metadata/identity
readback. Its output directory now exists; preserve it and do not rerun into the same path.
The next commands are checkpoint2 below.

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
uv run --locked --no-sync python tests/integration/test_baseline_accounting.py prepare \
  --rules-input var/t024-ocr-rules-evaluation-input-v1 \
  --rules-ready 89ea12c075cf7c32c0e2ab64c1882efadc0275b0ec2cf89bd888658f34174d96 \
  --rules-run var/t024-ocr-rules-baseline-v1 \
  --source-ready d84ca914a451c003aaca00c9a2ae9d586c50af0809192f5347e3f04cebbc5ad0 \
  --model-run var/t029-fixed-model-run-v1 \
  --model-ready 9f36793b0926248f0af4e0f0875f7b2a15ffd0f8143fd0c3ef049ab96b671dfa \
  --output var/t035-model-evaluation-input-v1
```

Expected exit0, version extract-initial-model-prepared-v1, case_count12, smoke_case_count10,
prediction_count12, observation_case_count12, execution_kind=real_adapter and no unpredicted IDs.
quality_gate remains not_assessed: preparation verifies inputs, not extraction accuracy. READY
binds copied files; provenance.json binds saved source/model hashes, recorded rebinding and
per-case invocation outcomes. Return the JSON for read-only metadata/hash-join review before scores.

Preparation READY7214746820ec34674c7ec8b94305a8e628c195a816feb87aef6bfa21242e65de
retains16 declared members,12 predictions and10 smoke members. Mentor verified three readable
metadata/prediction members and unchanged dataset/twelve-label declared hashes without opening
those independent expectation bodies. Model prediction bytes match T029; no accuracy score yet.

## Checkpoint 2 — score saved inputs, after preparation readback

These commands are implemented and tested on fabricated data. Checkpoint1 readback is complete;
these four scoring commands are the current learner step. Run each separately; do not chain with &&, because a retained scored
failure is an expected nonzero outcome, not a reason to erase subsequent cases/reports.

```sh
uv run --locked --no-sync python tests/integration/test_baseline_accounting.py eval \
  --input var/t024-ocr-rules-evaluation-input-v1 --config var/ocr-paddle-profile-v1.toml \
  --split dev --output var/t035-rules-dev-v1
```

```sh
uv run --locked --no-sync python tests/integration/test_baseline_accounting.py eval \
  --input var/t024-ocr-rules-evaluation-input-v1 --config var/ocr-paddle-profile-v1.toml \
  --split smoke --output var/t035-rules-smoke-v1
```

```sh
uv run --locked --no-sync python tests/integration/test_baseline_accounting.py eval \
  --input var/t035-model-evaluation-input-v1 --config configs/extract-model.toml \
  --split dev --output var/t035-model-dev-v1
```

```sh
uv run --locked --no-sync python tests/integration/test_baseline_accounting.py eval \
  --input var/t035-model-evaluation-input-v1 --config configs/extract-model.toml \
  --split smoke --output var/t035-model-smoke-v1
```

The wrapper invokes the existing CLI, retaining stdout.json, stderr.txt, command.json and a final
command READY with actual exit/support/reporting/lock identities. Under report/ it retains the
unchanged T034 score pack/views/READY. It returns the underlying CLI exit rather than inventing
success. Existing failed outcomes imply exit1 in these saved runs; actual receipts/metrics are
still authoritative. All12/10 cases must appear, with empty expected-error waiver policies.
No OCR/model process is started by evaluation; the model profile is provenance/configuration.
Return receipts for mentor report/prediction/metadata readback without exposing independent labels.

## Checkpoint 3 — compare verified report pairs

After four report readbacks, use these explicit report roots. The support resolves only their
recorded UUIDs and calls T034 compare; it retains actual argv/UUIDs/stdout/stderr/exit in new roots.

```sh
uv run --locked --no-sync python tests/integration/test_baseline_accounting.py compare \
  --baseline-dir var/t035-rules-dev-v1/report --candidate-dir var/t035-model-dev-v1/report \
  --output var/t035-compare-dev-v1
```

```sh
uv run --locked --no-sync python tests/integration/test_baseline_accounting.py compare \
  --baseline-dir var/t035-rules-smoke-v1/report --candidate-dir var/t035-model-smoke-v1/report \
  --output var/t035-compare-smoke-v1
```

Compatible operation exit0 means the comparison completed, including a worse/equal candidate.
Incompatible source/split/label/scorer identities return2 with reasons/no deltas; corrupt/read/hash
failures return1. Do not change frozen inputs to obtain compatibility or a favorable score.

## Measurements and source inspection — pending

| Measurement | Development | Smoke |
| --- | --- | --- |
| Required retained cases per run | 12 | 10 |
| Fresh rules run/report IDs and READY hashes | Pending | Pending |
| Fresh model run/report IDs and READY hashes | Pending | Pending |
| Comparison command receipts and identities | Pending | Pending |
| Field/status/value/exact-document counts and denominators | Pending | Pending |
| Matched/unmatched rows, recall/precision and ordering | Pending | Pending |
| Unsupported fills and source/family/execution slices | Pending | Pending |
| Known/unknown resource coverage and trace links | Pending | Pending |

After measured reports, inspect a field discrepancy and a row-related discrepancy against the
permitted saved source/predictions. Existing T029 source findings identify shortened vendor names
and dev-009's table coverage failure as review candidates; no new label reading is needed for that
source inspection. Record actual case/page/reference/error identities and keep source diagnosis
separate from frozen expected-value metrics. Do not infer semantic support from a valid citation.

Saved aggregate model token usage remains unknown. The historical27,072 input/5,203 output tokens
refer to retained calls only, not complete prediction cost. No unknown value becomes zero.
Quality remains not_assessed; no threshold, independent held-out result or business approval is
created. Guided command execution is distinct from independently explained understanding.

T035 stays open until actual preparation/reports/comparisons, discrepancy inspection and final
review are observed or explicitly delegated. T036 corpus expansion remains outside this task.
