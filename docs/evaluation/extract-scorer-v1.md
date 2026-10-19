# Extract scorer v1

**Version**: `extract-scorer-v1`, frozen on 2026-10-19 before model tuning.
**Observable label version**: `observable-labels-v1`.
**Requirements**: EXT-021/022/023; SC-006.
**Scope**: Software scoring contracts over saved predictions; no measured extraction baseline yet.
Changes to these semantics require a separately reviewed version and retained before/after evidence.
Do not adjust labels, alignment, denominators or thresholds in response to extraction failures.

## Inputs, ownership and identities

The pure `score(ScoreDataset, tuple[SavedPrediction, ...], ScoreIdentity)` service in
`src/extraction_workbench/evaluation.py` performs no extraction, file I/O, model calls, rendering,
normalization or database writes. Use `SavedPrediction.model_validate_json(saved_json)` at the
saved JSON boundary and `ScoreReport.model_dump_json()` for the portable result. Existing strict
candidate and evaluation contracts are reused without changing them. Nested models are revalidated
on entry, including records made with Pydantic's validation-bypassing model_copy.

The separate evaluation caller supplies the complete intended case set in manifest order and
independently verified observable expectations. ScoreDataset is nonempty, with unique case IDs
and source hashes. Each case declares source hash, family, native/scanned/mixed source kind,
fixed smoke membership, label version/hash and a ScoreDocument. This projection has eight header
roles and zero to 1,000 ordered rows of four roles. Every value/status key is required; only
extracted fields have nonempty string values, while missing/unreadable/ambiguous fields have null
values. Derived is unavailable. No hidden fixture row IDs occur in this projection. Document type
is invoice or quotation and is scored as an extracted header field.

Expected values are already independently declared normalized strings. The scorer does not invoke
the extraction normalizer to manufacture them. Converting the generator's flattened label paths
into this explicit projection, verifying actual manifest/label bytes, and publishing the report
through artifact storage belong to the later evaluation caller. This task neither opens actual
private labels nor implements an eval CLI. Hash declarations here do not themselves verify files.
The caller must preserve the public manifest's twelve initial development cases and fixed ten
smoke IDs; the general scorer does not invent or silently change membership. Held-out use and
corpus expansion remain separate gates. Ignored files alone do not enforce label isolation.

ScoreIdentity freezes run ID, dataset/configuration hashes, code identity, rules/model/simulated
mode, report artifact ID and supported scorer/label versions. Each saved outcome declares matching
source/configuration/code/mode identities, document/attempt IDs, execution kind, state, applicable
version manifest, duration, nullable usage, trace IDs, and either a complete CandidateExtraction
or a technical Failure. Success requires matching candidate/source/attempt/document/pipeline
identities and no technical error. Unsuccessful outcomes require an error and no complete candidate;
partial diagnostics remain referenced by traces. Simulated mode cannot claim real-adapter execution.
Execution kind is explicit caller provenance, not independently attested by this comparison function.

Duplicate or unexpected predictions, foreign source/run identities, unsupported versions and
malformed records reject scoring rather than produce a misleading subset report. The operator
must correct the join or retain the malformed extraction as a declared failed saved outcome; never
drop it from the intended set. Missing predictions automatically become interrupted outcomes with
safe `prediction_missing` errors and unknown document/attempt/usage/timing. Empty prediction input
therefore retains every intended case rather than yielding an empty perfect report.

## Frozen row matching

The approved rule is:

> Scorer v1 matches rows by whitespace-normalized description in source order; duplicate descriptions
> pair with the earliest unmatched corresponding occurrence. It does not use correct amounts or hidden
> row IDs to align predictions. Unmatched expected/predicted rows are false negatives/positives.

Rows must already have unique increasing source_order, although integer gaps are allowed. Collapse
Unicode whitespace runs in each extracted description using `" ".join(value.split())`; preserve
case and punctuation. Build prediction-position queues for each normalized description. Walk
expected rows in source order, pairing each with the earliest unused prediction of that description.
Append unused predictions in prediction source order. Missing/unreadable/ambiguous descriptions
have no matching key and remain unmatched, even if amounts or ordinal positions look convenient.
They cannot become correct through a hidden latent description or positional fallback.

Retain both indices and both declared source_order values in every row outcome. Different unique
descriptions may pair across a reorder for diagnostic field scoring, but their prediction indices
must increase for exact-document success. Source_order numeric equality is not required; the
relative order matters. All four row roles must pass their joint field checks for a correct row.
Amounts, quantity, fixture IDs and candidate row UUIDs never influence pairing.

For example, expected rows `Same / 10.00`, `Same / 20.00` and predictions
`Same / 20.00`, `Same / 10.00` pair first-to-first and second-to-second. Alignment recall is 2/2,
correct-row recall is 0/2 and exact-document correctness is false. Searching for matching amounts
would conceal the row mistakes.

## Field comparison and denominators

Headers are document_type, vendor_name, document_number, document_date, currency,
printed_subtotal, printed_tax and printed_total. Row roles are description, quantity, unit_price
and printed_line_total. Only description whitespace is normalized for scoring. All other values
are compared as exact already-normalized strings: no locale guessing, case folding, money/date
parsing, arithmetic or tolerance. Quantity `1` and `1.0`, and signed/unsigned zero, remain distinct
representations in v1. Raw snippets and evidence geometry are not field equality inputs.

One field slot exists for each header, each field of a matched row pair, each expected-only row
and each predicted-only row. A missing side is absence of a prediction/expectation, not a synthetic
`missing` status. Thus absent whole predictions cannot earn correct missing-field statuses.

| Measure | Numerator | Denominator |
| --- | --- | --- |
| `field` | Both sides exist, same status, and equal values when extracted | All union field slots |
| `status` | Both sides exist and their statuses match | All union field slots |
| `value` | Both sides have equal non-null values | Slots with a non-null value on either side |
| `expected_status/STATUS` | Correct joint fields with that expected status | Slots with that expected status |
| `expected_status/unmatched` | Always zero | Fields of predicted-only rows |
| `row_alignment_precision` | Description-matched row pairs | All predicted rows |
| `row_alignment_recall` | Description-matched row pairs | All expected rows |
| `row_precision` | Matched pairs with all four joint fields correct | All predicted rows |
| `row_recall` | Matched pairs with all four joint fields correct | All expected rows |
| `exact_document` | Fully correct, complete, successful documents with ordered rows | Every intended case |
| `execution_success` | Outcomes whose processing state is succeeded | Every intended case |

`field/ROLE`, `status/ROLE` and `value/ROLE` use the same rules for one role. `field` is joint
correctness; matching nulls with different unresolved statuses is not correct. No value comparison
is measured for two unresolved nulls; value_correct is null, status and joint checks still apply.
Value denominators include unsupported non-null fills against expected nulls and extra rows.
For a two-row expectation and a two-row prediction with one shared and one different description,
the union has eight headers plus three four-field row slots: 20 fields, not 16.

An unsupported fill is any non-null prediction against an unresolved expected field or with no
expected row. Count each filled role, including description, separately. Missing expected tax and
printed 0.00 are different. Unreadable/ambiguous expected values cannot expose latent answers.
A wrong printed total such as 999.00 is compared as printed; do not replace it with recomputed
arithmetic. Unsupported-fill totals are retained per case, slice and report.

Failures, interruptions, unavailable providers and unsupported outcomes contribute all expected
header/row slots as incorrect, with no fabricated predicted rows. Their exact-document numerator
is zero. All cases stay in the exact-document and execution denominators. Per-field and row metrics
have their declared different denominators; e.g. no predicted rows gives row precision 0/0 while
expected rows still count as recall failures. No successful-only average replaces these totals.

Aggregate by summing numerators and denominators (micro counts), never by averaging case rates.
A zero denominator remains 0/0 and its ratio is null, not zero accuracy or perfect accuracy.
Empty slices retain the same metric names with zero denominators. CaseScore.ratio(name) applies
this rule for case metrics; portable counts preserve the underlying integers.

## Reports and limits on claims

ScoreReport embeds the existing EvaluationRun/EvaluationCase records plus field/row diagnostics,
row-order outcome, public case metadata, label hash, extraction ID, applicable version manifest
and a SHA-256 of each present saved prediction. That hash binds canonical UTF-8 JSON from
model_dump(mode="json"), sorted keys, compact separators, ensure_ascii=False and allow_nan=False;
it identifies the validated record, not necessarily the formatting bytes of its original file.
A missing prediction has no prediction hash, extraction ID or version manifest. Unknown usage and
duration stay null; a measured zero stays zero. Outcomes preserve errors and trace artifact IDs.

Slices include dev, declared smoke, source kind, layout family and execution kind. Also expose
execution-kind/source and execution-kind/family intersections so simulated successes cannot be
mistaken for real native/scanned or layout performance. Unknown execution provenance for missing
predictions has its own slice. Empty real-adapter slices show zero cases and zero denominators.
The aggregate includes all supplied software outcomes; use explicit execution slices for any
subsequent real-adapter analysis. No record's execution kind is silently promoted.

real_adapter_successes counts successful saved outcomes explicitly declared real_adapter; it does
not certify accuracy. quality_gate is always `not_assessed`, and semantic_evidence_support is
always null. Matching source IDs, valid boxes and correct values cannot establish semantic evidence
support. A separate human evidence audit and measured extraction baseline remain necessary.
No accuracy, automation or release threshold is introduced here. Fabricated tests are software
contract evidence even when testing records marked real_adapter; they are not real measurements.

evaluation_exit_code is report guidance for the later caller: 3 if any case is unavailable,
otherwise 1 if any outcome is unsuccessful/missing, otherwise 0. Successful processing with wrong
fields still completes a report with exit 0 and visible accuracy failures. Zero real outcomes
cannot establish extraction quality. Controlled fault checks may later pass expected error behavior
while still recording no successful extraction; this scorer does not relabel an unsuccessful
business extraction as a success. It does not itself exit a process or publish an artifact.

## Verification and learner review

Fabricated saved JSON/candidate tests cover wrong values, missing/zero/unresolved statuses,
unsupported fills, duplicate/order/whitespace alignment, missing/extra rows, all failure states,
missing and zero-real results, twelve/ten membership, slices, identities, immutable boundary
revalidation, prediction hashes and trace/version/usage preservation. They use independently
written synthetic expectations rather than loading the generated private corpus.

Explain why the duplicate-description example gives alignment 2/2 but correct rows 0/2, and why
aligning by correct amounts would overstate extraction quality. Learner explanation remains
unassessed. Learner approved implementation review on 2026-10-19; no provider baseline or later
task is implemented. Scoring semantics are unchanged by that review approval.
