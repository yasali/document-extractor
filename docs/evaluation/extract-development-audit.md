# Extract development measurement and semantic-support audit — T037

Date: 2026-10-22. Continue development under the learner's instruction to move on without account
or system setup. T036's accepted80-source/85-page development and source/overlay checkpoint is
sufficient for this development-only task. Protected40 preparation/access and independent actual
label-value auditing remain deferred/unmet. SC-007 and full Extract readiness remain open. No
account, permission, mount or machine setup is requested. T038 onward is separately scoped.

## Measurement scope

Use the existing frozen native rules pipeline on all eighty development sources, with forty
native PDFs and forty scan-like sources across A–D. The default native pipeline does not perform
OCR. A scan failure is retained as a failed case; a classifiable container is not a successful
business document. A complete80-case run can have zero correct documents. No accuracy target or
expected-error waiver is introduced. The retained twelve-document rules/model results remain
unchanged and separately scoped; eighty-case and twelve-case metrics are not a controlled
comparison or evidence of improvement.

The explicit `routed` option uses the existing RoutedPipeline with an explicitly provisioned
rules/OCR profile. It is not T024's AuditedRoutedPipeline, does not bypass/refresh its audit gate,
and never silently substitutes for native execution. Model inference/grouping is not added.
No actual routed eighty-source evidence exists yet. First measure the default native behavior.

The runner reads public corpus metadata and source bytes only. Its new dedicated runtime is
migrated locally as part of the explicit learner-run command; no existing runtime is reused.
Every attempt retains the existing owned-worker deadlines, serial execution and cancellation
policy. Per-attempt budgets remain those in the selected profile; this is not a new whole-batch
hard deadline. Existing ingress-timeout limitations remain. SIGINT requests cancellation and
retains unexecuted cases. Unknown publication after an attempt starts remains unpredicted until
separately inspected; no terminal success/failure prediction is invented to fill that gap.

## First learner command: all-source native measurement

Terminal location: this repository. Requires the existing locked environment; no sync/download
is needed. The output directory must be absent. Do not rerun against an existing/partial root.

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
uv run --locked --no-sync python tests/integration/test_development_accounting.py extract \
  --corpus var/t036-full-development-v1 \
  --corpus-ready ce932373169a82e03007a7f6963066fde12a274028847ddc9d77e769ed1b69e3 \
  --config configs/extract-rules.toml \
  --pipeline native \
  --output var/t037-native-development-v1
```

Wait for the final JSON. Expected accounting is intended_case_count80 and prediction_count80 with
execution_complete true if all cases reached terminal predictions. Exit1 is expected when any
source is rejected or extraction fails; it must still retain all eighty intended outcomes. Exit130
means cancellation. A lower prediction count is an explicit incomplete run, not permission to
reduce the scorer denominator. Send the summary for saved readback before preparing labels.
Source-only preflight is available as the same script's `preflight` subcommand with `--corpus`
and `--corpus-ready`; it creates no output, reads no labels and calls no provider.

The saved batch records exact profile/code/pipeline/support/scorer/lock identities, original and
attempt links, successful/failed observations, worker/artifact receipts, traces, durations and
known/unknown resources. Peak memory and aggregate token usage remain null unless actually
measured. `quality_gate: not_assessed` and proposal-only flags are not application approval.
Old T033 fifteen-case lifecycle and T034 nine-command report controls remain retained; this
native run has no model-response stage and does not claim to re-execute those controlled faults.

## Separate preparation and frozen scoring

After actual batch/readback, invoke `prepare` with `--corpus`, `--corpus-ready`, `--run`,
`--run-ready`, `--config` and a fresh `--output`. The actual READY.json file digest of the new run
must be supplied explicitly; no placeholder command is provided here. Preparation checks every
saved member/prediction/artifact/profile join before reading expectations. It uses unchanged
baseline.project_label and frozen observable-label semantics. It does not call extraction,
normalization, OCR/model inference or scorer while producing inputs.

The saved dataset contains all80 development cases and the original ten smoke members even if
predictions are missing. Original label bytes are not edited; original/projected digests and
initial12/smoke10 lineage are recorded. Labels are accessible only to this explicit learner-side
preparation/evaluation invocation, not source mapping. The separation is procedural; OS isolation
and independent label-value visual audit are **not attested**. Results remain conditional on
those unchanged generated expectations; passing structural projection is not label certification.

Then invoke this script's `eval --input ... --config ... --split dev|smoke --output ...` using
actual prepared inputs and fresh roots. The existing frozen CLI/scorer/reporting layer publishes
all case/field/status/row/exact denominators, unsupported fills, source-kind/family/execution slices,
resource coverage and provenance. Raw stdout/stderr, argv and actual exit are retained; a command
that times out retains its observed output and exit124. Evaluation errors and failed cases never
receive ad hoc expected-error exemptions. Missing measurements remain null, and undefined rates
stay undefined. No source label/matcher/threshold change is authorized to improve a score.

A comparison against a different membership (for example, initial12 versus full80) is incompatible
under the existing comparison contract. Preserve that incompatibility rather than silently
intersecting cases. Any genuine future matched80-case model comparison requires its own actual
saved run with the same source/label denominator.

## Semantic evidence support is a separate source audit

After extraction, `audit-queue` uses the pinned corpus and run plus a fresh output. It copies only
source previews and retained proposals/evidence into a local HTML/JSON pack; independent labels
are absent. It includes all eighty cases, failures/unpredicted cases, every proposed field/status,
raw and normalized values, resolved source quotes and boxes. References are checked through the
existing EvidenceResolver. Mechanical membership remains distinct from semantic support.

Open the source-only audit page. For each proposed field:

- Check whether its cited source expresses the **same role and complete value** as the proposal.
  A box around a different amount or a shortened supplier name is not sufficient support.
- Check every row/continuation and source page. Missing/unreadable/ambiguous statuses also require
  source judgment; a valid nullable schema does not settle their meaning.
- Record an explicit `supported`, `unsupported` (with a reason) or `not_assessed` decision for each
  stable item ID in a separate review file bound to the exact queue digest and reviewer identity.
  Leave unknown decisions unassessed; do not convert valid boxes into automatic support decisions.

`semantic-review --audit ... --audit-ready ... --review ... --output ...` verifies complete unique
item coverage and publishes a separate summary. Missing/foreign/duplicate item IDs, a changed queue,
unsupported decisions without reasons or supported claims with invalid/unverified mechanical
references are rejected. Neither this receipt nor a good semantic score grants application
approval/export. A zero-field queue (for example all processing failed) has an undefined support
rate and stays not_assessed. It cannot become100% support through an empty review.

The queue is bounded at20,000 items/20MB without trimming; exceedance fails visibly and leaves
partial output without READY. Images/proposal text remain inert and escaped; no document-directed
network requests, code or links are followed. Actual semantic audit and independent gold-label
visual acceptance remain different records.

## Evidence ledger

- Scope change: learner declined account/system setup and instructed continuation; protected work
  deferred/unmet, requirements not rewritten as passing. T036 remains open, with36/40 tasks closed after learner final T037 approval on2026-10-22.
- Software verification:43 new/259 focused passes in63.63s; Ruff,70-file formatting and mypy26
  source files pass. Temporary fabricated corpora/predictions/decisions and one finite owned native
  attempt only. See T037 evidence for retained red/failure history and scope limits.
- Actual source-only preflight: mentor verified80 sources/ten smoke members against pinned
  accepted development READY on2026-10-22; no output/provider/independent label-body parse.
- Actual learner native batch and mentor readback:80 failed predictions,40 unclassifiable_document/40 no_usable_text;325 pack members and saved source/artifact/journal joins verified;121 workers returned0/reaped. See T037 evidence for pinned identities.
- Actual learner separate preparation and dev/smoke reports verified:80/10 cases retained, exact_document0/80 and0/10, all command/scorer exits1, no error waivers.50 metrics/18 slices per split; row recall0/160 and0/20; row precision undefined. Zero unsupported fills accompanies zero proposals. Frozen native behavior has no successful extraction; no eighty-case model/OCR comparison is established.
- Actual learner source-only audit verified:88 files,80 failed-case sections,85 exact source-preview copies and zero proposed fields. No per-field semantic judgments are possible. Supported rate is undefined and semantic_support stays not_assessed; original reviewer-null/empty-decision template is preserved. Independent label-value audit remains not_attested.
- Actual protected40/access/public export: deferred/unverified. Full Extract readiness unestablished.
- Independent learner conceptual explanation: unassessed; do not infer it from command execution.


## Final task review

T037's development-only measurement is verified: native exact-document correctness0/80 and
smoke0/10, all failures retained without waivers. The source-only audit has zero proposed fields;
there is no field-level semantic claim to approve. This is a reproducible negative baseline and
leaves native recognition unresolved. It establishes neither eighty-case OCR/model capability
nor full Extract readiness. Final learner review accepts the measurement and its limitations;
it cannot convert these failures into successful extraction. No extra terminal command or
empty semantic-review submission is needed. See T037 evidence for immutable pack identities.


Learner explicitly accepted final task review on2026-10-22 with “Approve T037”. T037 is complete
as a development-only measurement task. Its zero-success results and undefined semantic support
remain unchanged; T036/SC-007 and full Extract readiness remain open. No later implementation
is included in that approval.
