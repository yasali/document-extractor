# Initial native rules baseline

**State (2026-10-20)**: Learner executed native batch `33c9c644-cbd9-4e21-905b-84cffc58baff`.
All 12 predictions are retained; none succeeded (nine native document-recognition failures and
three unusable scan/image inputs). Learner also prepared all 12 cases/ten smoke members with
unchanged predictions. Dev/smoke scoring and learner outcome review remain pending. No field-accuracy
or improvement threshold is declared passed.

## Inputs and boundaries

Use the learner-accepted T010 corpus at `var/fixtures/extract-initial-v1`, the unchanged public
reference `data/manifests/extract-initial.json` and `configs/extract-rules.toml`. The corpus contains
12 development documents; its ten smoke members are a subset, not ten extra sources. Never
regenerate or edit the corpus to fit the rules mapper. The new module reads only this initial
development scope and rejects reference/READY/hash/membership mismatches.

Extraction and label preparation are separate operator invocations. Extraction passes source
bytes and an immutable profile into the existing native services, without labels or public
document-type hints. The outer batch driver joins public case IDs to new document/attempt IDs.
Only preparation reads the independent development labels and projects their printed values,
statuses and ordered rows for frozen `extract-scorer-v1`. It copies saved predictions unchanged.
Original and projected label hashes, projection code hash and source identities are retained.
Projection does not certify geometry or semantic evidence support. Label separation is procedural;
the current OS permissions do not sandbox a Python process away from the corpus labels.

These commands stay local, call no OCR/model provider and make no downloads. The extraction command
creates/migrates a fresh journal inside its new output directory only. An existing or partial
output directory is rejected. Prior runtimes, reports and preview servers remain available.

## Learner command checkpoints

Run these in **Terminal**, one checkpoint at a time. Tooling must be committed and its checks must
pass first; the extractor rejects uncommitted implementation/dependency/migration changes. No shell
activation or dependency synchronization is needed with the existing locked environment.

First run the native extraction batch:

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
uv run --locked --no-sync python -m extraction_workbench.baseline extract \
  --corpus var/fixtures/extract-initial-v1 \
  --output var/t019-native-baseline-v1 \
  --config configs/extract-rules.toml
```

Expect a JSON receipt with a `batch_id`, `intended_case_count: 12`, `smoke_case_count: 10`,
`prediction_count`, `execution_complete`, `unpredicted_case_ids` and `extraction_exit_code`.
Exit 1 records failed/rejected cases and does not mean they were dropped. The native-only rules
path cannot read scans; exact outcomes remain to be measured. Exit 130 records cancellation and
unexecuted cases. A process crash may leave no READY receipt; preserve that directory and inspect
it rather than rerunning into it. Never delete prior evidence to reuse these example names.

Return the receipt at this checkpoint. Inspect `outcomes.json` for case IDs, states, error codes
and document/attempt IDs; no private label values need to be pasted into the coding conversation.
If the named output already exists, select a new name and consistently update later arguments.

Once the retained batch is inspected, prepare its independently labeled evaluation input:

```sh
uv run --locked --no-sync python -m extraction_workbench.baseline prepare \
  --corpus var/fixtures/extract-initial-v1 \
  --run var/t019-native-baseline-v1 \
  --output var/t019-native-evaluation-input-v1 \
  --config configs/extract-rules.toml
```

Expect exit 0 and a receipt with `case_count: 12`, `smoke_case_count: 10` and `dataset_sha256`.
This phase reads the accepted development labels in its operator process, verifies their hashes
and preserves independent expected values. It does not run extraction or read any held-out data.
A completed preparation receipt is not an accuracy result. Invalid joins/labels fail before a
prepared output is created.

Score development and smoke separately, without re-extracting:

```sh
uv run --locked --no-sync extract-workbench eval --split dev \
  --config configs/extract-rules.toml \
  --input var/t019-native-evaluation-input-v1 \
  --output var/t019-native-report-dev-v1
```

```sh
uv run --locked --no-sync extract-workbench eval --split smoke \
  --config configs/extract-rules.toml \
  --input var/t019-native-evaluation-input-v1 \
  --output var/t019-native-report-smoke-v1
```

Expect separate `run_id`/`report_artifact_id` receipts with case counts 12 and 10. Failed extraction
cases remain in reports, and under the existing harness ordinarily produce exit 1 (unplanned
unavailable capability produces 3). `quality_gate` stays `not_assessed`. Ordinary wrong fields
remain scored failures even when a report command completes with exit 0. No `expected_errors`
override is used to hide native scan/layout limitations. Preserve both READY receipts and reports.

All these are meaningful evaluation/runtime commands owned by the learner unless explicitly
delegated. The learner completed the first extraction checkpoint; its output is retained. The
mentor verified its hashes/outcome metadata/journal and prepared metadata with read-only checks;
preparation is learner-executed. The mentor has not read actual private label contents or run scoring. T019 remains open pending evaluation and learner review.

## Inspect the retained evidence

The batch contains `source-inputs.json`, frozen `configuration.json` and `versions.json`, the
accepted public manifest, inert fault-payload copies, `outcomes.json`, immutable `predictions.json`
and per-case ingestion/started/pipeline/inspection or error records. Its SQLite journal and
artifact store retain original sources, observations, candidates and trace artifacts. Receipts
hash written records and identify code, configuration, scorer and dataset versions. File permissions
and exclusive creation protect routine writes; these are local integrity records, not signed
evidence against a malicious filesystem owner. Processing verifies retained attempt/artifact reads
before saving a prediction. An exception with unknown publication outcome retains the real journal
and identity but supplies no invented terminal prediction.

The prepared bundle contains T011 dataset/labels, byte-identical predictions, the T017 evaluation
manifest and `projection.json`. The latter joins original label hashes to projected label hashes,
records the source-run READY hash and shows native/scanned/mixed counts including empty slices.
The scorer emits family/source slices, per-case/per-field/status/row results, unsupported fills and
exact-document results. A zero-member mixed slice is not tested mixed-page accuracy. Missing
predictions remain in denominators, including cases never run after cancellation.

For a successful digital case, use its document/attempt ID with the CLI `inspect` command or open
a local preview server explicitly pointed at this batch's journal/artifacts. Locate printed-total
evidence and distinguish raw text, normalization, zeros and duplicate rows. If no corpus case
succeeds, record that fact; the independent synthetic native acceptance and accepted T018 browser
review establish only the supported-layout capability. No corpus case may be altered to force a
successful demonstration.

The three malformed-output payloads are retained as inert inputs. Independent tests exercise
schema rejection using simulated payloads. Rules mapping has no model-response stage, so those
checks add no real model result or document to the baseline denominator. Unmeasured memory and
semantic evidence support remain unknown. The recorded T017 ingress-parser hard-timeout gap
persists; native worker supervision does not close it.

## Measurements to fill after the run

| Evidence | Current value |
|---|---|
| Native batch identity and exit | `33c9c644-cbd9-4e21-905b-84cffc58baff`; exit 1; execution complete |
| Development evaluation run/report IDs | Pending |
| Smoke evaluation run/report IDs | Pending |
| Case coverage and missing predictions | All 12 predictions retained; none omitted; ten smoke members |
| Native/scanned/family outcomes | 9 native: unclassifiable_document; 3 scan/image: no_usable_text; all four families retained |
| Field/status/row and exact-document correctness | Pending |
| Semantic evidence support | Unknown; separate human inspection required |
| Peak memory | Unknown; not measured by this harness |
| Accuracy or automation gate | Not assessed; no target declared |
| Learner outcome inspection and explanation | Pending; independent understanding unassessed |

After execution, explain which observed failures need OCR/layout capability and which are wrong
field predictions. Successful report generation, complete extraction and correct source-backed
fields are distinct claims. The baseline does not close the entire Extract milestone.


## First extraction checkpoint received — 2026-10-20

The learner's batch receipt exactly matches saved READY metadata. All 57 recorded file hashes
match; read-only journal inspection confirms 12 failed attempts and no candidate records. A
complete batch means every intended case has a retained terminal prediction. It does not mean
any extraction succeeded. Seven native and all three scan/image failures belong to smoke; the
two remaining native failures stay in development scoring. Preserve the native recognition gap
and scan limitations in both reports. Do not fix the rules path or edit independent expectations
before recording this baseline. The next checkpoint is the preparation command above.

READY SHA-256: `6afabfe1efd9e7fbc93d54a161e1ad890f7ff18fb5ddb61c2c21a5219511447f`.
Predictions SHA-256: `c776e5e46e79843a1d2bea6b54e35364dca6d9d6a93da9bbdc63e21fc4a99611`.
Detailed identities, slice counts and readback evidence are in [T019](../evidence/extract/T019.md).


## Independent preparation checkpoint received — 2026-10-20

The learner's prepared receipt declares 12 cases/ten smoke members and the same batch ID. The
manifest, projection and unchanged prediction file hashes match saved metadata. Dataset identity
is `fe97d79454ddc62f42822ccdf131cd46063a4403ccb394adc43d911758d7114c`.
The original and prepared prediction SHA-256 remains
`c776e5e46e79843a1d2bea6b54e35364dca6d9d6a93da9bbdc63e21fc4a99611`.
Projection metadata declares nine native, three scanned and zero mixed cases. Dataset/label
contents remain outside the mentor's context; full scoring input checks are the next operator step.
Run both scoring commands above. Existing extraction failures are expected to produce exit 1
while retaining reports. Return both JSON receipts; preparation alone is not measured accuracy.
