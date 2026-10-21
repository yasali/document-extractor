# T029 prerequisite extension — proposed, not yet authorized

**Decision requested**: Approve T029 prerequisite extension.
**Problem**: all twelve frozen T024 cases fail the unchanged document-boundary check before
model mapping; no host declarations are supplied. Current T029 permits evaluation tests/docs,
not production boundary/planning edits. This proposal changes that prerequisite explicitly and
preserves the original experiment. It does not claim that the proposed rule will classify every case.

## Requirements and design

Requirements: EXT-001 (one business document), EXT-004 (retained attempt identities),
EXT-007/012 (trusted source geometry/evidence),
EXT-014–017 (bounded units/failures), EXT-021/023 (protected comparison); T029 acceptance criteria
and constitution principles I, IV and V. Amend the active plan, research and interfaces with this
opt-in policy and source-plan contract before implementation; do not silently reinterpret them.

1. Add an explicit `extract-boundary-label-pair-v2` policy alongside unchanged default
   `extract-boundary-v1`. Reuse resolved original pieces and existing baseline tolerances.
   Associate only an otherwise unresolved supported number label with a unique immediate run
   to its right on the same baseline. The combined label/value must fully match the existing
   supported number grammar, and the existing heading adjacency/type requirements still apply.
   No intervening or competing run, overlap, missing geometry or ambiguous association may be
   accepted. Preserve both original evidence references. Do not widen global line segmentation,
   synthesize a value/box, use a filename/case ID as a number or suppress a conflicting identity.
   Existing multipage/second-document checks remain enforced. Unsupported layouts stay failures.
2. Permit explicit policy selection on `ModelMappingStage`; preserve its old default and public
   native/API behavior. Bind selection, code and plan identity into the new experiment's version
   manifest/receipt. Never replace T024's old decision or retag an old attempt as the new policy.
3. Add a small offline preparation module for source-bound host declarations. It validates an
   explicit operator-authored plan using existing `UnitDeclaration`/coverage contracts; it does
   not infer a general layout or generate expected answers. Each case names original source,
   observation/region/token identities and groups, roles and context, without predicted values.
   Prepare a reviewable plan from the saved source pages only, retaining all twelve cases and
   explicit unresolved-plan outcomes. Require complete relevant coverage and existing unit/row/
   token bounds before freezing its digest. No label, scorer output or model response may inform
   the plan, and no answer-dependent unit splitting may grant extra calls.
4. Before real inference, present source/region views and proposed groups for learner inspection.
   Any unresolved boundary/plan remains an explicit non-invoked case in the twelve-case report.
   Preparation itself makes no provider calls and does not initialize a permanent runtime.
   The remaining T029 runner is then completed against the approved frozen plan; meaningful
   inference, new runtime initialization and independent scoring remain learner-run.

Alternative considered: widen the default horizontal-gap threshold, force a type or hide a
layout planner in the evaluator. These alter prior behavior or obscure source selection. The
explicit opt-in policy and reviewed source-only declarations expose what changed and preserve
negative results. A future automatic planner would need its own scoped design and evaluation.

## Allowed files after this decision

- `src/extraction_workbench/mapping.py`: additive versioned label/value association policy.
- `src/extraction_workbench/pipeline.py`: explicit opt-in policy and manifest/plan binding only.
- New `src/extraction_workbench/model_development.py`: offline plan validation/preparation and
  bounded fixed-observation evaluation orchestration; no public CLI/API routing or provider setup.
- New `tests/unit/test_boundary_label_pair.py` and `tests/unit/test_model_development.py`;
  extend only the new T029 `tests/integration/test_uncertainty_acceptance.py`.
- Active `plan.md`, `research.md`, `contracts/interfaces.md` for the above design amendment;
  T029 guide/evidence/proposal, task status, AGENTS.md and five learning records.

The reviewed source-only plan may be saved in a **new** ignored T029 preparation directory after
separate learner execution or explicit delegation of that preparation. Approval of this extension
alone does not delegate meaningful permanent generation, evaluation, migration or scoring.

## Protected artifacts and acceptance

Protect all old tests/expectations, old default boundary decisions, original source files, T024
run/runtime/observations, T026 proof packs, labels/splits/scorer/thresholds, prompt/schema/provider
contracts, model/profile/limits/dependencies/lock. Preserve old failures. No real-provider run,
acquisition, broader grammar, general layout classifier, unrelated process or later task.

Mentor verification uses new synthetic cases and existing deterministic regressions/disposable
journals: split native/OCR labels, unique association, unsupported/competing values, intervening
text, wrong baseline/page/type, overlap/invalid geometry, repeated headings, differing second
identity and policy-default preservation. Plan tests cover source/observation joins, missing/
duplicate/extraneous coverage, bounded rows/units, foreign context, immutable digest, incomplete
cases and attempts with distinct current manifests. No simulated result counts as quality.
Run Ruff/format/mypy and relevant regression checks. Read-only replay on all twelve saved cases
reports old and opt-in outcomes without requiring a particular pass count or changing labels.

Learner inspection freezes source-only grouping before any actual model result. Later real-run
records must preserve all twelve cases, semantic errors, original/new identity joins and existing
call/time/token limits. T029 stays unchecked until meaningful real results and learner review.

Learning checkpoint: why can the source contain a visible identifier while the boundary stage
still rejects it? Why must declaration coverage be frozen before seeing the model's answers?
Approval is a scope decision, not evidence of independently demonstrated understanding.
