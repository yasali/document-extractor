# Extraction model compatibility — T026

Tooling status: implemented. Learner quotes-v3 / labelled-table-v2 actual control passed in 33.67s
on 2026-10-21; mentor read-only receipt/source/value/process checks match. All three prior failures
are preserved, including unlabelled table descriptions. Labelled success is scoped to that source.
Deterministic checks use simulated counters/responses; actual control is learner-run. Neither
certifies corpus accuracy or full Extract readiness. Learner accepted final review on 2026-10-21; T026 is complete with these limits.

The approved scope and alternative are in [T026](../evidence/extract/T026.md). The adapter is
standalone; the application still uses its existing pipeline. No automatic model fallback or
T027 mapping/merge/publication is enabled.

## What is measured

The fixed numeric loopback origin has only version, tags, show and generation routes. HTTPX
disables environment proxies and redirects. Before inference, the helper requires the declared
runtime, model tag/digest, local GGUF metadata and an explicit Boolean BOS policy. The exact
show response and server template are hashed; a health check is insufficient.

Only the four profile-declared regular local files are read. Paths with symlinks, non-regular,
oversized, missing or mismatched assets fail. The optional pinned tokenizer is imported lazily;
it loads local JSON bytes with padding/truncation disabled and no added special tokens. There is
no hub download or from_pretrained call. A constrained Jinja environment renders the pinned
single-user wrapper, treating document/prior text as data. Raw generation prevents a second
server template. Metadata determines the explicit BOS allowance (zero or one); returned input
counts must agree exactly with local wrapped counts plus this allowance.

The existing limits remain: evidence 2,000 tokens; total context 4,096 including 1,024 output
reserve; provider bytes 262,144; one model helper at a time, 90 seconds per operation within a
shared 900-second probe deadline. Exact-bound and bound+1 evidence/repair checks use actual local
tokenization before any generation. Failure to construct exact boundaries is incompatibility,
not permission to relax a limit. Their bounded search is specific to this tokenizer/input family.
Backend calibration is measured on these probes; it is not proof for every future prompt.

The eight-request maximum is fixed and serial:

1. ASCII, decimal and Unicode calibration units (three generation calls).
2. Header, two identical-but-distinct table rows and totals (three calls). Independent literal
   strings, role/source lines and spans are checked under the unchanged T025 contract.
3. One eligible syntax repair with the same frozen header universe. Its initial malformed `{`
   is explicitly injected fault data, not a falsely attributed real model failure.
4. One cancellation drill after generation response headers. If completion wins the race, the
   result is inconclusive and the whole required probe fails; there is no retry-until-pass loop.

These are independent synthetic contract observations, not PDFs or OCR/ingestion/geometry quality
fixtures, corpus predictions, labels or a scored benchmark. Near-limit local counts add no model
requests. Each generation refreshes metadata and checks it against the startup identity.

Malformed/refused/incomplete/over-limit responses, output-cap termination, missing counts,
unexpected reasoning or count disagreement fail explicitly. Known usage is retained; unknown
usage remains null. Unexpected thinking fields or known think tags (including fragmented tags)
retain only safe metadata and the observed wire-prefix hash, with no raw wire/response content.
For all interrupted/over-limit reads, wire_complete=false marks a partial hash, not a full response.

Cancellation/deadlines close the owned helper's I/O, signal only its new process group and reap
it, escalating TERM to KILL when necessary. The independent model service is never signalled.
Backend computation may continue after disconnection: backend_compute_stop_confirmed remains
null. This is an observed client/worker boundary, not a hard backend compute-time guarantee.

## Staged learner execution

Run each checkpoint only after the preceding output/diff has been reviewed with the mentor.
Commands below are **terminal commands**, from the repository. Approval messages belong in chat.
No provider/model acquisition, service start or automatic asset replacement is part of this task.

### 1. Generate the genuine lock — observed and reviewed

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
uv lock --python 3.12 --no-python-downloads --no-build
```

Send the output. The mentor inspects the real uv.lock diff, additions, retained pins and compatible
wheels before environment synchronization. Do not use --upgrade or fabricate a lockfile.

Observed 2026-10-21: learner resolved 89 packages; mentor verified two additions, no existing pin
changes, unchanged active common-package edges on this Mac and the compatible tokenizer wheel.
httpx2-jsfetch is Emscripten-only. Reviewed lock c041113db29de99789205b725cf5e693a5caff599dbb28276aea4018daea1401.
Learner synchronization subsequently succeeded; native import remains pending.

The current historical T024 gate binds lock
45a3dd91fa2c5791c55c8433be92d18d1a9938f1e041483b8d35bfafded8e343. Updating it deliberately
makes that live gate stale. Preserve the accepted audit, predictions, labels and reports. This
task does not refresh the old review or imply it covers a different dependency environment.

### 2. Install the explicit extras — sync and native import observed

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
uv sync --locked --extra ocr-paddle --extra model-ollama --python 3.12 --no-python-downloads --no-build --no-binary-package document-extractor
```

The project-only build exception preserves the existing T020 editable-install solution; registry
dependencies still require wheels. Keeping both extras avoids removing the installed OCR group.
Learner sync succeeded on 2026-10-21: tokenizer 0.23.3 installed and editable project rebuilt.
Mentor metadata readback matches the reviewed pins and confirms the retained OCR trio. This
installation result does not prove native import or model compatibility.

Then inspect the installed pin and native import:

```sh
uv run --locked --no-sync python -c 'from importlib.metadata import version; import tokenizers; print("tokenizers:", version("tokenizers"), "import OK")'
```

Expected pin: 0.23.3. Installation/import is not a real count or inference measurement.

Observed 2026-10-21: learner reported `tokenizers: 0.23.3 import OK`. Native library import
passed; frozen-asset loading/counting and model metadata have not yet been measured.

### 3. Read-only local identity inspection — observed and matched

```sh
uv run --locked --no-sync python -m extraction_workbench.adapters.ollama inspect --config configs/extract-model.toml
```

This reads the declared assets and contacts only the fixed local metadata endpoints; it sends no
generation call. A successful record still says readiness=unverified. Preserve a failed output;
do not pull a replacement model, alter pins or silently start a service to force a pass.

Observed 2026-10-21: learner inspect matched runtime/model/configuration/counting/wrapper
identities. Its helper returned 0 and was reaped in 1.37s with no generation events. Mentor
reverified assets and counting/wrapper hashes; actual input counts and generation remain unmeasured.

### 4. Finite actual compatibility measurement — v1 failure retained

The following command was learner-run on 2026-10-21 and its v1 directory is now occupied.
Preserve that failed run. The offset-prompt extension is subsequently approved; its new run uses the explicit revision
and v2 output shown below after deterministic verification.
For any subsequently authorized run use a **new, nonexistent** output directory.

```sh
EXTRACT_MODEL_PROFILE=/Users/Yasir.Ali/yasir_docs/document-extractor/configs/extract-model.toml \
EXTRACT_MODEL_PROBE_OUTPUT=/Users/Yasir.Ali/yasir_docs/document-extractor/var/t026-real-model-probe-v1 \
uv run --locked --no-sync pytest -q -m real_model tests/real/test_model.py
```

Selecting real_model without required explicit settings fails; the test never silently skips.
Expected evidence is a saved passed **or failed** receipt, not a promised successful model result.
Send the terminal output for readback. A failed probe retains its frozen units, completed calls,
partial outcomes, safe failure records and READY.json; the probe does not retry or change budgets.
An abrupt host failure can leave a partial directory without READY; that is incomplete evidence.

## Inspect and explain

READY.json binds code, lock, profile, runtime/model, assets/counting policy, wrapper, both prompt
templates and all three schemas. Its hashed members include inventory, local boundaries, frozen
units, full sent requests, response wire/shape/usage/timing, owned-worker receipts, synthetic repair
origin and cancellation outcome. verify_compatibility rejects stale identities, omitted/tampered
members, inconsistent joins, failed workers or incomplete outcomes. The record grants no business
approval; proposal_only=true, approval_available=false and quality_gate=not_assessed remain explicit.

For each compact call inspect its role, exact printed source slice, unit identity, sent-input count,
backend count, output usage and finish reason. Equal totals on different lines are not interchangeable
evidence. The cancellation record must show an actual started request and a reaped helper; it cannot
prove that the independent service stopped computing.

Learning checkpoint, still unassessed: explain why an earlier 4096/512 passage probe cannot certify
this 4096/1024 extraction schema, and which rendered-template/count/termination identities must agree.
Guided execution and learner review are recorded separately from independent explanation.

## References

- [Ollama generation API](https://docs.ollama.com/api/generate): raw requests, schema format,
  streaming, finish reasons and usage. Actual pinned-runtime behavior must be measured.
- [Model details](https://docs.ollama.com/api-reference/show-model-details) and
  [local model inventory](https://docs.ollama.com/api/tags).
- [Pinned tokenizer distribution](https://pypi.org/project/tokenizers/0.23.3/).


## Actual v1 result and next decision

Learner real_model test failed model_incompatible in 19.26s. Readback verifies all declared hashes,
current identities and all six successful/reaped helpers. Actual tokenizer bounds passed at
2000/2001 evidence and 4096/4097 full repair context. Local/backend input counts matched on the
three calibration requests (679/685/691) and header (679). Header completed normally with 119
output tokens and valid schema/bounds, but its spans were wrong: Vendor: ACME [5:10] selects
`r: AC`, whereas ACME requires [8:12]. Other header spans were also wrong. Calibration passes
establish transport/count/shape behavior only, not semantic correctness.

The harness correctly stopped after four generation requests. Table/totals/repair/cancellation
remain unmeasured. Preserve var/t026-real-model-probe-v1 and all original templates/expectations;
this candidate is not compatible and T027 cannot proceed. The concrete offset-prompt extension
in [T026](../evidence/extract/T026.md#t026-offset-prompt-experiment--approved)
was subsequently explicitly approved. The v1 failure remains preserved; this does not authorize
T027 or automatic inference retries.


## Approved offsets-v2 experiment — actual failure retained

The learner approved the separate extension after the v1 failure. Both original v1 templates remain
byte-for-byte intact and v1 is still the default. New extract-offsets-v2/repair-offsets-v2 templates
add unrelated worked ASCII/Unicode offset examples, zero-based character indexing and exclusive
end/value-slice instructions. They contain none of the fixed synthetic probe answers. Frozen inputs,
model/runtime/profile, compact schemas, literal expectations, budgets and the eight-request cap are
unchanged. The experiment may still fail; actual behavior must be measured.

Explicit selection travels through preparation, owned helpers, boundary checks and repair.
Prepared calls bind the selected template hash; new compatibility records use
extract-model-compatibility-v2 with prompt_revision and all four template hashes. The verifier
requires the expected revision; a receipt from another revision cannot certify this one. Older
records, including the failed v1 run, retain their historical implementation/lock identities.
No dependency change, lock update, native tokenizer load, provider call or application wiring is
part of mentor implementation/checks.

The learner ran the following command once; its v2 output directory is now occupied:

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
EXTRACT_MODEL_PROFILE=/Users/Yasir.Ali/yasir_docs/document-extractor/configs/extract-model.toml \
EXTRACT_MODEL_PROMPT_REVISION=offsets-v2 \
EXTRACT_MODEL_PROBE_OUTPUT=/Users/Yasir.Ali/yasir_docs/document-extractor/var/t026-real-model-probe-v2 \
uv run --locked --no-sync pytest -q -m real_model tests/real/test_model.py
```

The v2 directory now preserves the failed actual probe. Its readback is recorded below. Keep
failures and partial outcomes. A semantic mismatch remains a failure; the extra instructions do not permit
an in-attempt semantic repair, changing expectations or further automatic experiments.


Tooling verification (2026-10-21): 15 new cases, 155 focused passes, 1,310 total deterministic
passes / four real-provider exclusions in 111.69s; Ruff/format54/strict mypy24 pass. V1 template
and saved failure member hashes are unchanged. These checks use simulated counters/model output;
actual offsets-v2 behavior has not been measured. Original/v2 template hashes are recorded in
[T026](../evidence/extract/T026.md#2026-10-21--approved-offsets-v2-tooling-implemented-and-verified).


## Actual offsets-v2 result and next decision

Learner test failed invalid_evidence in 12.65s. Readback verified all seven saved members, raw
wire hashes, current implementation/revision identities and units identical to v1. Exact tokenizer
bounds passed; local/backend input counts matched 922/928 and both generations stopped normally
with 119 output tokens. The second response used s0–s3, which are absent from the supplied e0–e3
universe. Strict membership parsing reproduces the failure. The first calibration also retained
wrong header slices; its software-contract pass was not a semantic pass.

All four helpers returned 0 and were reaped. The harness stopped after two generation requests;
Unicode/header/table/totals/repair/cancellation remain unmeasured. Preserve both failed actual
runs and all original/revised templates/expectations. T026 is incompatible/open; T027 cannot
proceed. No further generation is authorized under the completed prompt-only experiment.

A separate [quote-anchor contract experiment](../evidence/extract/T026.md#quote-anchor-contract-experiment--approved)
was subsequently explicitly approved: select a permitted handle and literal quote; host code
derives offsets only for one exact match, retaining raw output and semantic checks. The amendment
and tooling implement that scoped contract; next execution is the learner probe below.


## Approved quotes-v3 experiment — actual table failure retained

The explicit quotes-v3 revision has a separate raw JSON schema: ordered role/status/quotes fields
and table group/fields rows. Each quote has required id and nullable text; the actual unit's full
handle universe is an enum. No numeric spans, coordinates, normalized values or new handles are
allowed. The host independently validates shape/membership and matches a non-null quote exactly
once within its named source string, including overlapping-occurrence detection. It does not trim,
normalize, use fuzzy matching or pick the first match. Missing has no references; null quotes are
limited to unreadable/ambiguous region references under the unchanged host semantics.

Raw provider JSON stays in generation.response; successful host offsets/proposal have a separate
generation.anchoring record with anchoring policy, unit-input hash, raw-response hash and proposal
hash. Saved readback recomputes anchoring from the original response and frozen source. A unique
substring can still be the wrong semantic value; unchanged independent literal/role checks remain.
Receipts now use extract-model-compatibility-v3 and bind the selected dynamic schema plus all six
template hashes. V1/offsets-v2 bytes/defaults and both negative actual runs remain preserved.

Model/runtime/profile, units/fixtures, expectations/scorer, dependency lock, context/output/byte/
time limits and the eight-request maximum are unchanged. Added schema enums/instructions and the
same-universe repair prior are included in complete wrapped counts. No default application model
wiring or T027 publication is included, and mentor checks use no real tokenizer or model.

The learner ran the following command once; the v3 directory now preserves its failed result:

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
EXTRACT_MODEL_PROFILE=/Users/Yasir.Ali/yasir_docs/document-extractor/configs/extract-model.toml \
EXTRACT_MODEL_PROMPT_REVISION=quotes-v3 \
EXTRACT_MODEL_PROBE_OUTPUT=/Users/Yasir.Ali/yasir_docs/document-extractor/var/t026-real-model-probe-v3 \
uv run --locked --no-sync pytest -q -m real_model tests/real/test_model.py
```

The v3 directory now contains the failed run. Preserve its raw/host/hash/count/source records;
it is not an automatic retry or reinterpretation of v1/v2. Further generation needs the separately
proposed source-control approval below.


Quotes-v3 tooling verification (2026-10-21): 49 new cases (38 anchoring, 11 transport), 204 focused
passes in 9.11s, 1,359 total deterministic passes / four real-provider exclusions in 114.85s;
Ruff/format55/strict mypy24 pass. Both prior READY/member hashes and four existing templates stay
unchanged. New template hashes and design/contract evidence are recorded in
[T026](../evidence/extract/T026.md#2026-10-21--approved-quotes-v3-design-and-tooling-technically-verified).
These are simulated software-contract checks; actual quotes-v3 behavior remains unmeasured.


## Actual quotes-v3 result and next decision

Learner real probe failed model_incompatible in 23.76s. All ten member/wire/current identity hashes,
original units and recomputed anchors match. Actual bounds passed, all five local/backend counts
matched (810/816/822/810/777), outputs stopped normally and seven helpers were reaped. Three
calibration checks and independent header literal/source-role checks passed on these synthetic units.

Table returned two complete groups and correct quantity 2, unit price 3.00 and line total 6.00.
Both descriptions quoted Bolt 2 rather than expected Bolt. Exact quote anchoring was valid, but
independent literal checking rejected the overcapture. Totals/repair/cancellation remain unmeasured;
complete compatibility is still failed. Do not trim the description, change the expected value
or claim general accuracy from the successful header.

The mentor-created source row Bolt 2 3.00 6.00 has no printed column headings, limiting diagnosis
of the description/quantity boundary. Preserve that source and failure. A separate
[labelled-table source control](../evidence/extract/T026.md#labelled-table-diagnostic-control--approved)
was explicitly approved as **Approve T026 labelled-table probe**: labelled printed source, same
expected literals/model/quotes-v3 contract and finite limits, with distinct source/proof identities.
It cannot certify unlabelled extraction even if the new diagnostic passes.

Select EXTRACT_MODEL_SOURCE_REVISION=labelled-table-v2 explicitly with quotes-v3 in the real test;
the default remains unlabelled-v1. Standalone CLI selection is --source-revision labelled-table-v2.
Receipt version v4 adds sources.json and checks the saved unit collection against regenerated
fixed sources for the requested revision. The fresh learner command and verification are in
[T026](../evidence/extract/T026.md#2026-10-21--approved-labelled-table-source-control-implemented).
No lock/sync or acquisition is needed. Actual labelled behavior remains pending.


Labelled-control tooling verification (2026-10-21): 14 new cases, 218 focused passes and 1,373 total
passes with four real-provider exclusions in 120.74s. Ruff/format55/strict mypy24 pass. All prior
probe READY/member hashes and protected templates/contracts/design/profile/lock are unchanged.
These mentor checks use fake providers/counters; actual labelled compatibility is pending.


## Actual labelled control — 2026-10-21

Learner reported 1 passed in 33.67s; mentor verified all 15 saved member hashes, current identities,
regenerated fixed sources, exact raw quote anchors and literal/source-role checks. Seven completed
input counts match local/backend (810/816/822/810/801/785/808); all stopped normally. The labelled
table now returns Bolt, 2, 3.00 and 6.00 for each distinct row. Header/totals and seeded malformed
syntax repair pass; local evidence/context boundary tests pass. All ten helpers were reaped,
including the cancelled helper (-15). Backend compute stop is still unconfirmed. Eight requests
meet the cap. The saved proof is rejected for unlabelled-v1; its earlier failure is preserved.
Full hashes, source and process evidence:
[T026 actual readback](../evidence/extract/T026.md#2026-10-21--actual-labelled-table-control-passed-readback-verified).
Final learner review is pending. No new terminal command is needed at this checkpoint.


## Final review accepted — 2026-10-21

Learner explicitly replied **Approve T026** to accept the scoped implementation and actual result.
T026 is complete. Preserve the labelled-only proof, the unlabelled failure, all earlier results
and unknown backend compute-stop status. Corpus accuracy and independent mastery remain unassessed.
No further terminal command is needed for closure; T027 requires separate scope/approval.
