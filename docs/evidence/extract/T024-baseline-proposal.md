# T024 second checkpoint — Audited OCR rules baseline

**Date**: 2026-10-20
**Status**: Approved by the learner's explicit **Approve T024** on 2026-10-20 in this proposal's
context. Bounded implementation is present; meaningful 12/10 baseline and learner review remain
pending. The first audit checkpoint is accepted. T024 remains open.
**Requirements**: EXT-005–007, EXT-012, EXT-014, EXT-021–023; SC-002, SC-006.
**Design**: [Spec](../../../specs/001-extract-documents/spec.md),
[plan](../../../specs/001-extract-documents/plan.md),
[interfaces](../../../specs/001-extract-documents/contracts/interfaces.md),
[task](../../../specs/001-extract-documents/tasks.md),
[accepted audit evidence](T024.md).

## Problem and intended behavior

The accepted calibration gate now has ten source-bound decisions. The existing batch tool
still uses NativePipeline, and RulesMapper rejects non-native observations. T024 needs an
explicitly selected, audited rules batch that uses actual per-page OCR where required, retains
its observations/failures, and is scored on the unchanged twelve development/ten smoke cases.

The baseline measures current capability. It has no success-count target. OCR can succeed while
classification or table mapping fails; those cases stay failed and remain in the denominator.
No classifier tuning, new layout grammar, label correction or word-box invention is included.

## Accepted gate and proposed enforcement

- Collection: var/t024-evidence-review-v1; manifest SHA-256
  b984d7e2e56cdaae99ffed51cd591e5429c743890d0e1bcb238504da75031dfb.
- Separate review: var/t024-overlay-review-v1.json; SHA-256
  cb28ac8b0455536f3fe7843c32e99b8fc9c357d775b5cbed5cc431e6174d63d6.
- Acceptance is guided and aggregate, from learner chat after the ten-entry handoff and two
  screenshot explanations. It is not independent entry-by-entry narration or conceptual mastery.

Add a small production audit_gate.py reader rather than importing test harness code into the
application. Before creating a batch/output/attempt, validate the exact collection/review hash
joins, all collection members, ten primary decisions and required coverage, nonempty reasons,
and systematic_displacement=false. Verify the recorded source geometry component hashes and
lock against current files. Verify that the declared OCR configuration is covered by the
accepted saved provenance. Missing, rejected, stale, tampered or mismatched review fails closed.

Return a bounded typed authorization/snapshot. Bind its collection/review hashes and policy
identity into the selected processing manifest and saved batch metadata. Preserve the review
and collection bytes; do not rewrite their flags. This is local operator policy enforcement,
not a signature or isolation boundary against a malicious filesystem owner.

## Proposed implementation

1. Add an explicit AuditedRoutedPipeline library entry requiring the gate. Reuse the current
   RoutedPipeline observation path, shared deadlines, inherited ownership, evidence adapters
   and candidate publication. Retain native acquisitions and actual OCR records per page.
   The existing NativePipeline/default application and ungated RoutedPipeline behavior remain.
2. Add a separate private audited-rules worker request rather than changing old RulesRequest
   fields. Pass bounded gate provenance from the trusted operator path, validate it before
   enabling OCR mapping, and retain its identity in artifacts/manifests. Original rules jobs
   retain native-only behavior. No document content can choose this operation or a review path.
3. Allow the audited mapper to consume native plus explicitly declared paddleocr observations
   after gate verification. Membership, source spans, complete coverage and bounds still apply.
   Preserve native rules v1/v2 read compatibility and native rules v2 behavior. Identify the
   audited method policy separately in output/normalization/row identity where applicable.
4. Support only what existing source geometry and grammars justify. A scalar within one OCR
   line may cite its exact text span while retaining the whole source line box. A four-column
   table heading inside one undivided OCR region remains unsupported_column_geometry; ambiguous
   rows or unsupported content fail visibly. Do not split a line box by character count,
   guess columns, deduplicate rows or change the T023 continuation grammar.
5. Add an explicit standalone audited extraction subcommand/options to baseline.py. Reuse its
   existing source-only ingestion/batch accounting with the audited pipeline selected solely
   for that invocation; no API/serve/default CLI selection change. Validate gate/profile/source
   inputs before creating a fresh dedicated runtime. Bind the correct audited pipeline manifest,
   rather than the current native fallback identity. Keep extraction free of label reads.
6. Retain each actual observation artifact/hash, source/case/document/attempt identities,
   native/OCR method and provider/asset identity, candidate or failure, worker outcomes and
   batch receipt. These frozen observations are the later model-comparison lineage. No reuse
   or rewriting of the T019 runtime and no recovery/replay feature.
7. Give audited batches a distinct receipt version. Extend only the saved-run validation and
   provenance path in baseline preparation to accept that version/gate snapshot; preserve
   old native preparation. Keep project_label, original labels and frozen scorer semantics
   unchanged. Label preparation remains a separate learner operator invocation after extraction.
8. Preserve every intended case: predictions for known terminal outcomes, explicit unpredicted
   accounting for interrupted/unknown outcomes and all twelve/ten report members. No expected-
   error waiver or smaller successful subset. New private runtime migration is learner-run.

**Alternative**: Replacing the default pipeline would silently change native callers. Removing
the method guard globally would bypass the reviewed gate. A separate audited entry and private
job preserve explicit selection and identity. Duplicating the pipeline publication state machine
would add avoidable consistency risk; share its existing path through a narrow request/manifest
hook. These necessary source changes are named here because they exceeded the first checkpoint.

## Allowed edits and protections

- New src/extraction_workbench/audit_gate.py.
- src/extraction_workbench/mapping.py: audited method policy/version only; no grammar tuning.
- src/extraction_workbench/worker.py: new private audited rules request/dispatch and versioning.
- src/extraction_workbench/pipeline.py: narrow shared hooks and explicit audited routed entry.
- src/extraction_workbench/baseline.py: explicit audited batch selection, receipt accounting and
  preparation validation/provenance; preserve label projection logic.
- New tests/unit/test_audit_gate.py, tests/unit/test_ocr_rules.py and
  tests/integration/test_audited_baseline.py. Existing tests/expectations are protected.
- New docs/evaluation/extract-rules-baseline.md for commands and subsequent actual measurements;
  this proposal, T024.md, AGENTS.md, T024 task status and the five learning records.

Protected: adapters/pdf.py, adapters/ocr.py, evidence.py, routing.py, api.py, cli.py, contracts,
normalizer, storage/schema/migrations, dependency files, profiles/limits, models/assets, scorer,
gold labels, original corpora, previous audits/review/runtime/report bytes and later tasks.
No new provider acquisition, hidden fallback, automatic orientation search, generic OCR table
reconstruction, model work, tuning or default-app integration. Existing explicit zero-degree
routed OCR trial remains; rotated calibration acceptance does not imply automatic correction.
Raise any needed expansion before editing a protected file.

## Verification and learner execution

Proposed mentor delegation: deterministic focused and full pytest with real_ocr deselected,
Ruff/format and strict mypy using the existing environment. Only new disposable test data and
owned processes/sockets; disposable test migrations are allowed. No actual mentor OCR, corpus
batch, label preparation or scoring is delegated by this proposal.

Tests must first reject missing/tampered/stale/wrong-collection/partial review and wrong profile;
verify no processing before the gate; test explicit scalar line spans with unchanged line boxes,
unsupported shared-column geometry, missing/failed pages, configured method mismatch, bounds,
worker failure/cancellation/publication behavior and unchanged legacy callers. Independently
check audited manifest/receipt provenance, all-case accounting and preparation joins using
simulated saved outcomes, without reading actual development labels in coding-agent context.

After committed tooling/checks, supply small learner command checkpoints: audited extraction on
the existing 12 sources using the existing provisioned profile; inspect saved receipt/failures;
separate independent-label preparation; frozen dev/smoke scoring with 12/10 denominators. Each
uses a fresh dedicated output, preserving failures and unknown outcomes. No command is offered
before its implementation exists. Mentor may inspect resulting metadata/identities and source
evidence read-only; labels stay outside ordinary coding-agent context.

T024 closes only after the meaningful retained baseline, required readback and learner review.
Quality/capability failures remain measured failures; a negative baseline is not full Extract
readiness. Independent explanation remains a separate learning checkpoint.

The original handoff requested **Approve T024 baseline**; the learner's subsequent explicit
**Approve T024** in this proposal's context supplied that bounded authorization. Meaningful
execution remains learner-run unless explicitly delegated.


## Implementation handoff

Implemented within the named files after the learner's explicit approval. Mentor observed 52 new
focused passes and 1,155 full deterministic passes / three real_ocr deselected in 112.97s; Ruff,
format (49 files) and mypy (22 production sources) pass. The production reader accepts the unchanged
actual saved audit/profile without provider execution. See [T024 evidence](T024.md) for failures,
fixes, identities and limitations, and [the learner command guide](../../evaluation/extract-rules-baseline.md).
Meaningful extraction, preparation/scoring and learner review remain pending; T024 stays open.
