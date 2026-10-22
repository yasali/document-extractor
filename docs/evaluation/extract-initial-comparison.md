# Initial saved rules/model comparison — T035

**Status, 2026-10-22**: T035 approved; operator support and synthetic controls implemented.
Learner preparation and all four saved-input reports are verified. Both methods retain0/12
development and0/10 smoke exact-document correctness. Individual model fields/rows have measured
correct outcomes, with failures and unsupported fills retained. The two learner-run comparisons
and final review remain pending; no full readiness or causal model-improvement claim is made.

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

These commands are implemented and tested on fabricated data. Completed history: learner ran all four commands and mentor verified report/provenance readback.
The output roots now exist; preserve them. Checkpoint3 is the current learner step. Run each separately; do not chain with &&, because a retained scored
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

Four report readbacks are complete. Use these explicit report roots. The support resolves only their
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

## Measured reports and source inspection — 2026-10-22

Learner ran all four saved-input scoring commands. All actual exits are1; every command retained
a complete report with empty expected-error waivers and quality_gate=not_assessed. No OCR/model
was rerun. Mentor verified40 readable member bodies/hashes across the four88-member inventories;
48 independent expected-member declared hashes remain metadata-only checks. Dataset/label bodies
were not opened in mentor context. Guarded report loading rejects any such body read or scorer rerun.
Source predictions, selected case/trace/version joins, report mirrors, receipts and current code/
support/lock hashes agree. Twelve/ten cases are retained without successful-subset filtering.

| Metric (correct/denominator) | Rules dev | Model dev | Rules smoke | Model smoke |
| --- | --- | --- | --- | --- |
| Exact document | 0/12 | 0/12 | 0/10 | 0/10 |
| Processing succeeded | 0/12 | 7/12 | 0/10 | 5/10 |
| Field | 0/192 | 95/200 | 0/160 | 75/160 |
| Status | 0/192 | 102/200 | 0/160 | 80/160 |
| Eligible value | 0/189 | 94/197 | 0/157 | 74/157 |
| Row alignment precision | 0/0 | 12/14 | 0/0 | 10/10 |
| Row alignment recall | 0/24 | 12/24 | 0/20 | 10/20 |
| Correct-row precision | 0/0 | 11/14 | 0/0 | 10/10 |
| Correct-row recall | 0/24 | 11/24 | 0/20 | 10/20 |
| Unsupported filled fields | 0 | 8 | 0 | 0 |

A0/0 precision has no eligible predicted rows and is undefined. The scorer does not award it a
perfect score. Development model field/status/value denominators are larger because dev-012's
two unmatched predicted rows add eight fields. This is the frozen scorer's existing union accounting;
keep those denominators rather than hiding extra predictions or changing the matcher.

All12/10 cases use the real_adapter transport tag, with simulated/unknown execution slices empty.
The saved model provenance separately records nine attempted/three non-invoked development cases
(seven attempted/three non-invoked in smoke). Rules fail classification on all12/10. Model failures
are three unclassifiable_document, one invalid_evidence and one incomplete_source_coverage in both
splits. Seven/five model processing successes remain proposals, all with incorrect vendor fields.

| Slice | Cases dev/smoke (both runs) | Rules field dev/smoke | Model field dev/smoke |
| --- | --- | --- | --- |
| source/native | 9/7 | 0/144; 0/112 | 95/152; 75/112 |
| source/scanned | 3/3 | 0/48; 0/48 | 0/48; 0/48 |
| family/dev-a | 3/3 | 0/48; 0/48 | 15/48; 15/48 |
| family/dev-b | 3/3 | 0/48; 0/48 | 30/48; 30/48 |
| family/dev-c | 3/2 | 0/48; 0/32 | 28/48; 15/32 |
| family/dev-d | 3/2 | 0/48; 0/32 | 22/56; 15/32 |

Every source/family slice also retains zero exact-document successes. Mixed-source membership is
zero; execution/source/family intersections remain in each full report, alongside per-role/status
outcomes and per-case trace IDs. Trace identity links are provenance, not semantic certification.

| Saved resource | Rules dev | Model dev | Rules smoke | Model smoke |
| --- | --- | --- | --- | --- |
| Sum of historical per-case duration, seconds | 51.267810 | 145.215155 | 48.880681 | 112.346975 |
| Duration coverage | 12/12 | 12/12 | 10/10 | 10/10 |
| Aggregate input/output tokens | Unknown | Unknown | Unknown | Unknown |

Timing scopes differ: T024 durations cover ingestion/observation/mapping, while T029 durations
cover rebinding saved observations and mapping. These historical sums are not a controlled
end-to-end speed comparison. Historical27,072 input/5,203 output tokens cover retained model calls
only; aggregate per-prediction token usage stays null. No unknown quantity becomes zero.

### Saved identities

Development dataset SHA256 remains
fe97d79454ddc62f42822ccdf131cd46063a4403ccb394adc43d911758d7114c;
selected smoke SHA256 is43886e3e22e4a410e37022097b6d93f8211e3d9edbfe14d7e2ecc643e387d7ce.
Both pairs preserve source/case/label/scorer identities. Reporting code is unchanged from T034;
configuration/execution-code/version manifests differ and remain recorded confounders.

- rules-dev: run `ea02814f-c5d1-4d13-a041-4ec524167c30`, report artifact `ce870396-8893-482a-9624-a3ed4858545c`.
  Command READY `43de98b88be36c256f752939de14d9614608703f1d9c59d17fa7e01ef6ad8704`;
  report READY `c0da77dfc996b5b4871f058ed49dc87522ab936430f394a52b504b478482e3e5`.
  Full fields/rows/traces: `var/t035-rules-dev-v1/report/ce870396-8893-482a-9624-a3ed4858545c.json`.
- model-dev: run `f9b144db-de7c-4d94-b274-24408c3e0670`, report artifact `c903400e-51ac-49a7-9386-4cff7b0e7d81`.
  Command READY `7e49cfba342c707b2e3c2a4a044b41ec31b9a0a85994ef4dd4ef3b2557333521`;
  report READY `9a6b6aa32869e18b430e3c6d0ba95dcf22a267c03ac5bd6841190b956d8136ae`.
  Full fields/rows/traces: `var/t035-model-dev-v1/report/c903400e-51ac-49a7-9386-4cff7b0e7d81.json`.
- rules-smoke: run `3c666ba6-bcf3-4626-b676-53ce59eec10a`, report artifact `d3d3f709-7c0b-43f3-aa31-24ccc82dff5c`.
  Command READY `f2ddb69c5765cbf3e6f1f6fa52f71f42ae167ff5f672522f9433de1128e3cb62`;
  report READY `3c27bf428d82a83f228fe84b4dd0073c365503c5e8f583727b57abe1f28a3ba2`.
  Full fields/rows/traces: `var/t035-rules-smoke-v1/report/d3d3f709-7c0b-43f3-aa31-24ccc82dff5c.json`.
- model-smoke: run `10cb0ed6-3300-400c-ae8d-27dba21f35bb`, report artifact `8d768f69-9d69-4e42-8a40-1e73fb0cadfe`.
  Command READY `74ea0467766f59b4252339e619dbd81b3503687c34245c0a1ad616ebcf455f18`;
  report READY `bf275ad088d1f672941641d8149f88c83ac160a4d9be457a580c124577094a9c`.
  Full fields/rows/traces: `var/t035-model-smoke-v1/report/8d768f69-9d69-4e42-8a40-1e73fb0cadfe.json`.

Comparison UUIDs/argv/results will be recorded after checkpoint3 learner execution. Do not reuse
the existing evaluation outputs. No formal comparison command has yet been run by mentor.

### Source-backed field and row findings

Mentor inspected permitted saved source observations/predictions after report readback. This is
a guided source diagnosis, not an independent learner explanation or full semantic-evidence audit.

- Field, dev-001 page1: source text says Alder Supplies Ltd; candidate vendor_name says Alder.
  Observation95cd1893-f152-4dc0-9fde-8115f63bcf58 and regiond3cdd611-fbd4-4922-83e7-71d2e3e26e71,
  span0..5, cite the existing fragment. Attemptb1341d34-d82c-4bd2-abf8-f07e8116ffbd/call
  a84ea27e-9851-4255-bef2-e73fda1804a1 preserve that choice. The reference exists, but the supplier
  name is incomplete. All seven/five successful proposals have a vendor-field mismatch in the
  dev/smoke reports, contributing to zero exact-document correctness.
- Rows, dev-012 page1: source descriptions are Returned supplies and Delivery adjustment; model
  descriptions are Returned and Delivery. Observation6d380cbd-bab4-430c-92e8-ab1d1edde1c1,
  attempt17ab6883-eb32-43a4-8aee-177050578865 and calld128e58c-3c32-4c1d-810d-53347b8ecd79 bind
  the saved choices. Source-order0/1 row IDs0cda29b9-27b1-557a-95d2-73fbf8a6d0f4 and
  63f8d365-5052-5930-aac1-7228dcb94929 retain negative quantities/totals. The frozen matcher pairs
  by complete whitespace-normalized description. It leaves two expected rows and two predicted
  rows unmatched, counting eight filled fields on unmatched predictions. Those numeric values can
  occur in the source; this counter measures frozen row correspondence, not eight independently
  adjudicated semantic hallucinations. Dev-012 is outside smoke, explaining smoke's zero count.
- Retained failure, dev-009: the two-page source has one item per page, but the saved model attempt
  ends incomplete_source_coverage with no candidate. Both expected rows remain in row recall;
  later-page work was not promoted to a successful partial proposal.

Quality remains not_assessed; no acceptance threshold, held-out result or business approval is
created. Guided execution/mentor explanation are distinct from independent learner understanding.
T035 remains open for the two measured comparisons and final learner review; T036 is out of scope.
