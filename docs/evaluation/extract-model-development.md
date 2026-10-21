# Fixed-observation model development evaluation — T029

Status on 2026-10-21: the learner completed the real fixed-observation model run after delegated
mentor source-group review. Mentor verified all twelve outcomes: seven mechanically accepted
proposals, two model failures and three non-invoked OCR boundary failures. Semantic errors remain
in the proposals. Model quality is **unscored**; the learner accepted final review on 2026-10-21, completing T029. Earlier preflight
and pending-execution sections below are historical checkpoints.

## What is frozen

The source extraction run is `var/t024-ocr-rules-baseline-v1`, batch
`2d6cb631-337c-4eb0-95b8-dc78e2033f20`. Its READY SHA256 is
`d84ca914a451c003aaca00c9a2ae9d586c50af0809192f5347e3f04cebbc5ad0`.
All 61 declared members match. All twelve cases remain in the denominator, including failures.
There are thirteen observed pages: ten native and three paddleocr. No OCR rerun is needed for
this comparison. Source bytes, observations, old attempts, predictions, independent labels,
scorer semantics and thresholds remain unchanged.

The read-only `fixed_observation_preflight` helper in
`tests/integration/test_uncertainty_acceptance.py` verifies the explicit READY digest, every
declared member, complete execution/counts, source/document/attempt joins, distinct document and
attempt identities, ordered complete observed pages and the original source-artifact membership.
It runs the existing pure boundary check. It neither loads labels nor invokes a provider, creates
a runtime or writes results. Its `boundary_eligible_count` is not model readiness: host declarations,
current manifest/proof and runtime ownership would still have to be verified.

## Actual read-only result

| Cases | Pages | Existing boundary outcome | Model requests |
|---|---:|---|---:|
| dev-001, dev-002, dev-005–dev-008, dev-011, dev-012 | 8 native | unclassifiable_document | 0 |
| dev-003, dev-004, dev-010 | 3 paddleocr | unclassifiable_document | 0 |
| dev-009 | 2 native | unclassifiable_document | 0 |

Every diagnostic is `unresolved_type_or_identity`. Boundary eligible: **0/12**. Actual model
accuracy, status correctness, evidence support and exact-document correctness are unmeasured.
T024's historical zero-success development/smoke scores remain historical rules results.

The retained observations include a document-type heading, but sampled native/OCR/multipage
diagnostics identify the printed `Document no.` label separately from its identifier. Existing
line segmentation splits wide gaps; `_scan` requires a number on the same supported number line.
T027 deliberately also requires explicit host `UnitDeclaration`s, which this corpus does not yet
have. Asking the model to infer a type before this check, forcing invoice, increasing a global
spacing threshold or implementing a hidden planner inside the test would change the experiment.
The [prerequisite proposal](../evidence/extract/T029-prerequisites-proposal.md) records the
approved opt-in extension and a pending correction: actual labels sit above their values, with
the invoice heading in another column. The implemented same-line v2 does not cover that layout.
The old and v2 outcomes both remain twelve rejections. No vertical rule is silently enabled.

## Simulated acceptance controls

These controls reuse T027's scripted provider on fixed **synthetic** observations. They do not
run the twelve real saved cases through a model and do not count as extraction-quality evidence.

| Scripted response | Expected software behavior |
|---|---|
| Invalid JSON or schema | One eligible repair on the same frozen unit; no added source coverage |
| Foreign evidence or truncated response | Terminal failure; no candidate or semantic retry |
| Explicit ambiguous/unreadable field | Preserve null status and evidence rather than inventing a value |
| Valid but wrong source selection | Retain the mechanically accepted wrong proposal for semantic evaluation |

The preflight controls retain both eligible and blocked synthetic cases; altered READY/member
bytes, missing members, shortened counts, duplicate cases, foreign source joins and missing page
coverage reject rather than silently producing a smaller result. All control directories and
journals are disposable. Observation hashes must match before and after each simulated mapping.
Existing T028 tests separately cover missing versus zero, ambiguous currency/date, tokenless
unreadable evidence and source-bound currency normalization.

For an optional rerun, use **Terminal**, at `/Users/Yasir.Ali/yasir_docs/document-extractor`:

```sh
uv run --locked --no-sync pytest -q -m 'not real_ocr and not real_model' tests/integration/test_uncertainty_acceptance.py
```

Expected: twenty-nine simulated/read-only checks pass. No real provider runs. Mentor verification
is recorded separately in [T029 evidence](../evidence/extract/T029.md); learner rerun is optional.

## Conditions before a meaningful real-model command

Freeze a versioned source-only mapping plan
before inference. Retain all twelve cases, complete relevant region/context coverage and every
unresolved plan/boundary outcome. Preserve the old-policy result alongside any opt-in new policy.
New attempts must bind the old observation identities and any explicit attempt-identity rebinding;
they must not mutate/reopen T024's terminal attempts or pretend the old version manifest is current.

Only after preparation and software checks should a learner-run real-model command be supplied.
It must use the accepted labelled-v2/quotes-v3 compatibility proof, fixed model/profile/prompt and
existing limits, a new dedicated runtime/output, and explicit source/plan/code identities. Retain
every initial/eligible repair response, timeout, truncation, invalid reference, unresolved field,
semantic error and non-invoked case. Compare on the same frozen observations with complete input
and output identities. Independent scoring stays learner-owned, with unchanged scorer/labels and
no dropped cases or expected-error waivers. Do not claim measured quality from mere publication.

There is no ready real-model corpus command at this checkpoint: the existing boundary rejects
every case and no source-only plan is frozen. Compatibility on a labelled diagnostic is not
general corpus accuracy. Parent-death helper ownership and backend compute-stop remain explicit
T027/T026 limitations; this preflight does not resolve them.

Learning checkpoint: a schema repair restores response shape. Separately inspect whether the
selected source actually supports each value. A syntactically valid wrong span can still be a
semantic failure. Independent learner explanation remains unassessed.


## Learner-run source catalog — next executable step

The standalone module now has catalog, prepare and run operations. Catalog writes a new immutable
source-review pack with all twelve case snapshots, original sources, source-linked PNG images,
region/token identities and an unresolved declaration template. It does not invoke a provider,
create a runtime, load labels or infer source groups. The template deliberately says UNASSIGNED.
The mentor can then draft explicit ordered header/table/totals groups using only that source
evidence; the learner inspects each printed row against its group before inference.

Use **Terminal** in the repository, after the tooling commit:

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
uv run --locked --no-sync python -m extraction_workbench.model_development catalog \
  --source-run var/t024-ocr-rules-baseline-v1 \
  --source-ready d84ca914a451c003aaca00c9a2ae9d586c50af0809192f5347e3f04cebbc5ad0 \
  --profile configs/extract-model.toml \
  --output var/t029-source-catalog-v1
```

Expected: extract-source-catalog-v1, case_count12, eligible_count0, model_request_count0 and
visual_review=unreviewed. This zero eligibility is expected for the unresolved template, and is
not a model result. The index is var/t029-source-catalog-v1/index.html. Output paths must be new;
output_exists preserves the existing directory and requires a different explicitly selected path.

Preparation validates the supplied source-only plan with existing freeze_mapping_units contracts,
requires ordered complete primary coverage and header/totals units, rejects extra answer fields
and foreign context, and retains explicitly unresolved cases. Plan and prepared-READY digests
are separate. No source, expected value, scalar/row convention or call budget is altered.

Run requires the exact prepared READY and an explicitly reviewed plan digest, accepted labelled
compatibility proof, matching profile and a new dedicated runtime. The selected boundary policy,
whole plan and per-case declaration digest bind new version identities. Copied evidence bytes are
hash/length verified (a 50,000,000-byte ceiling per retained artifact); observation/region/token IDs
remain unchanged, while document/attempt/artifact IDs are explicitly rebound and recorded.
Preparation bounds review HTML to 50,000,000 bytes and 512 members; over-limit work fails without
trimming or READY publication. Source artifacts remain read-only and old manifests stay historical.

All-case outcomes retain non-invoked cases, cancellation, errors and unknown publication states.
The latter remain unpredicted with an explicit incomplete denominator, never invented successes.
Retained model-call counts refer to journaled calls; they do not assert backend compute stopped.
A zero-eligible plan rejects before runtime creation/inference. Actual model execution and
independent scoring commands will be supplied only after the policy/grouping prerequisites and
review have been resolved. No meaningful catalog/preparation/evaluation has been mentor-run.


## Observed catalog and mentor draft

Learner generated the catalog successfully. All46 members and twelve source snapshots matched.
Mentor then drafted var/t029-source-plan-draft-v1.json using source text/geometry only:39 units,
24 printed row groups,472 primary regions and78 table-column context tokens. Pure validation
passes; the draft is still unreviewed and is not a frozen prepared experiment. See the exact
identity and source-index grouping table in [T029 evidence](../evidence/extract/T029.md).

The source groups retain header/column labels, every item row, all totals and all footers.
Dev-009's two pages each contribute one row; its page1 continuation/footer remains context
coverage rather than a third row. No expected amounts, statuses or labels are supplied.

Both v1 and v2 still reject all twelve at the boundary. The vertical-policy decision remains
pending; defer a permanent prepare/run command until that decision instead of freezing another
zero-eligible experiment that would immediately need replacement. Actual model quality is unknown.


## Approved v3 preparation — current next step

The learner approved vertical v3. V1/v2 remain unchanged; v3 accepts nine native cases under its
explicit source-association rule. The three OCR cases stay blocked because a nearby Date label
also fits the existing alphabetic identifier grammar and vertical window. Retain those failures
in the twelve-case experiment. No model-quality result has been measured. This section supersedes
the earlier pending-decision notes; their original negative outcomes and drafts remain historical.

The new editable source-only draft var/t029-source-plan-draft-v2.json selects v3 and retains all
39 units/24 row groups/472 regions/78 context tokens from the previous draft. After the tooling
commit, use **Terminal** to freeze the review pack:

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
uv run --locked --no-sync python -m extraction_workbench.model_development prepare \
  --source-run var/t024-ocr-rules-baseline-v1 \
  --source-ready d84ca914a451c003aaca00c9a2ae9d586c50af0809192f5347e3f04cebbc5ad0 \
  --profile configs/extract-model.toml \
  --plan var/t029-source-plan-draft-v2.json \
  --output var/t029-source-prepared-v1
```

Expected: version extract-source-prepared-v1, case_count12, eligible_count9, model_request_count0
and visual_review=unreviewed. The index is var/t029-source-prepared-v1/index.html. All twelve
cases remain; this is source grouping preparation, not an extraction-quality pass. The output
must be new. Learner generation is followed by mentor hash/identity readback and guided learner
inspection before any meaningful model run command.

When reviewing, verify that each printed item has exactly one table group containing its
description, quantity, unit price and line total; the column-heading tokens are supplied as
context. Header and totals/footer units must include the remaining source regions. In dev-009,
page1 and page2 each contain one row; continuation/footer text is not another item. Grouping
approval does not assert field correctness or remove the three boundary failures.


## Prepared review observed — awaiting learner inspection

Learner preparation succeeded. All46 member hashes, exact v3 plan, twelve source snapshots and
recomputed preflight match. Prepared READY digest is
cb6c567e0a9eaca9872a02d78b7a7a7d32d4c994d4b123677f24be3a2d9780ee.
Source plan digest remains81ce8f782b02574d6264f739452069eedca3e708251968ae16967b4401cf4d11.
There are nine eligible cases, three explicit OCR boundary failures and zero model requests.

The mentor opened the source review and focused dev-001's first item. Read only Observed text
and Proposed group for grouping review: Office/supplies/2/40.00/80.00 must share unit1/table/group0;
Delivery/service/1/20.00/20.00 share group1. The UUID and canonical-box columns are provenance
metadata and need no arithmetic. Compare the other documents' row groups with their source images.
Dev-009 has one printed item on each page; continuation/footer words do not become an item.
Then accept the source grouping or identify the case/page/region that needs correction.
This acceptance freezes source selection before actual model answers; it grants no business
approval and does not assert correct field predictions. Real-run command remains pending review.


## Delegated review complete — actual model run is next

On 2026-10-21 the learner explicitly delegated source-group inspection to the mentor. Mentor
compared all thirteen saved page images with the declarations and accepted all24 item groups,
header/column context and totals/footer coverage without edits. The hash-bound decision and
per-page findings are in [T029 evidence](../evidence/extract/T029.md). This supersedes the pending
learner-inspection step above; learner independent explanation remains unassessed. The immutable
prepared READY retains its original publication-time unreviewed flag.

After committing these review records, run this in **Terminal** using the existing provisioned
local model runtime:

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
uv run --locked --no-sync python -m extraction_workbench.model_development run \
  --source-run var/t024-ocr-rules-baseline-v1 \
  --source-ready d84ca914a451c003aaca00c9a2ae9d586c50af0809192f5347e3f04cebbc5ad0 \
  --profile configs/extract-model.toml \
  --prepared var/t029-source-prepared-v1 \
  --prepared-ready cb6c567e0a9eaca9872a02d78b7a7a7d32d4c994d4b123677f24be3a2d9780ee \
  --reviewed-plan 81ce8f782b02574d6264f739452069eedca3e708251968ae16967b4401cf4d11 \
  --proof var/t026-real-model-probe-v4-labelled \
  --output var/t029-fixed-model-run-v1
```

The output directory must be new; it did not exist at review time. The command verifies the
prepared pack, source plan, profile and saved compatibility proof, then creates a dedicated new
runtime and maps eligible cases from the saved observations. No OCR rerun or download is needed.
It retains all twelve case outcomes; nine are eligible for model mapping, while three OCR cases
remain boundary failures. Exit1 is expected for a completed batch containing those failures.
Inspect the printed receipt and saved outcomes before drawing conclusions; model failures may
also occur, and an incomplete execution must retain any unpredicted case IDs explicitly. Eligibility
and schema validity are not accuracy. Actual model behavior remains unmeasured until execution.


## Actual run observed — final T029 review

The learner ran the command above successfully as an experiment. READY is
9f36793b0926248f0af4e0f0875f7b2a15ffd0f8143fd0c3ef049ab96b671dfa;
execution_complete=true,12 predictions/12 intended cases, no unpredicted IDs,26 retained initial
model calls and extraction exit1. No new run or tuning is needed to accept this observation.
All41 run members,136 runtime artifact hashes,12 typed/journal joins and13 rebound source pages
were verified. The original source/prepared/proof packs and lock remain unchanged.

Seven cases published proposals: dev-001/dev-002/dev-006/dev-007/dev-008/dev-011/dev-012.
Three cases never invoked a model: dev-003/dev-004/dev-010, all unclassifiable_document.
Dev-005 fails invalid_evidence because its missing-tax response nevertheless cites the subtotal.
Dev-009 fails incomplete_source_coverage because the response treats column-heading context as
additional rows and repeats group0. Failures have no complete candidate.

Source inspection also finds semantic errors in the published proposals: incomplete or heading-
contaminated vendor names, and shortened descriptions in dev-012. Printed zero tax, ambiguous
null date, wrong printed total999.00 and negative amounts remain visible without correction.
Dev-011 has inconsistent uncertainty for comma decimals. These observations are recorded per
case in [T029 evidence](../evidence/extract/T029.md); they are not a formal accuracy score.
T034/T035 separately cover retained scoring/comparison. All model outputs, failures and source
identities stay frozen. Final review accepts this measured behavior and its limitations, not
business approval, general correctness or independent learner mastery.


## Final acceptance

Learner replied **Approve T029** on 2026-10-21 after the actual findings were presented. T029 is
complete as a bounded uncertainty/model-behavior evaluation. The unchanged run retains seven
mechanically accepted proposals with semantic errors, two model failures and three boundary
failures. Accuracy remains unscored; formal scoring/comparison are later work. No rerun or tuning
is part of this closure, and acceptance does not authorize T030 implementation.
