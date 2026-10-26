# Learning progress

## 2026-10-18 — Initial handover inspection

- Built: Git/Spec Kit restored and initialized; constitution, Extract spec/design and both quality checklists reviewed; 40 tasks drafted. T001 packaging and help-only CLI are now drafted under learner approval. No extraction pipeline/provider integration exists.
- Mentor evidence: read the current guide, inspected the neighboring Documentation Assistant's source/configuration and historical acceptance reports. See `../docs/handover.md`.
- Learner understanding demonstrated this session: none assessed yet. Earlier generated code and agent-run checks are not independent mastery.
- Current state: learner supplied the four requested tool outputs; Git 2.54.0, uv 0.12.5 and Spec Kit 1.1.3 confirmed. Initialization help inspected; see `../docs/setup-decisions.md`. No tool installation, tests, evaluation, Spec Kit initialization, migration or release commands executed by the mentor.
- Git inspection evidence: learner-run `pwd` returned the intended project directory; `git rev-parse --show-toplevel` returned `/Users/Yasir.Ali`, confirming ancestor-repository discovery.
- Git setup evidence: learner ran `git init -b main`; Git reported a new local repository. The root verification now returns `/Users/Yasir.Ali/yasir_docs/document-extractor`; mentor inspection confirms `.git/HEAD` selects `main`.
- Subsequent Git recovery: folder move left local `.git` absent. Learner delegated repair and local commits. Mentor cloned verified `yasali/document-extractor` and restored its metadata while preserving working files; checked the correct project root, origin, `main` branch, initial commit `fc8d3e2`, and unchanged README/LICENSE. Added a local `.DS_Store` ignore rule. No push or home-repository changes.
- Spec Kit evidence: learner ran in-place Codex skills initialization and supplied successful output. Mentor inspected ten skills, six shell scripts, version 1.1.3 manifests and unchanged previously committed files. The mentor ran the constitution skill's internal template resolver and prepared the draft.
- Constitution approval: learner explicitly replied "Approved" on 2026-10-18. Recorded ratification of v1.0.0, replaced the date TODO and removed the temporary review report without altering the approved principles. Document approval is not an independent explanation of field semantics or evidence quality; the missing-tax question remains unanswered.
- Unclear: nested-field model suitability, separate cumulative curriculum contents and retained learner understanding. Recall and prediction answers remain unanswered.
- Command diagnosis: mentor reproduced the learner's exact zsh parse error with a syntax-only check of the previously supplied chat prompt. The prose line beginning "for my review" was interpreted as shell syntax. This is a command-location/instruction failure, not an application failure; no learner-independent diagnosis is claimed.
- Extract drafting: after the learner requested progress and executable commands, the mentor applied the installed specify workflow to the agreed Extract scope. Active feature is `specs/001-extract-documents`; local `.specify/feature.json` and shared `docs/feature-register.md` record it. Draft contains 24 EXT requirements, five user stories and eight success criteria. Built-in quality assessment is mentor-reviewed; learner approval remains pending.
- Specification approval: learner explicitly replied "approved" on 2026-10-18. Recorded approval of the specification and built-in quality checklist without claiming independently demonstrated understanding or passing software checks.
- Clarification complete: one question asked and answered. Learner chose A: reject a file containing separate invoices/quotations and request one business document per upload; no automatic splitting or merged extraction. Added the answer to Clarifications, acceptance scenarios, edge cases, EXT-001, SC-001 and assumptions. Multi-page single documents remain supported. Built-in quality checklist reassessment: 16/16 -> 16/16, no marker changes or outstanding behavioral questions. Provider compatibility and concrete resource defaults remain technical design work.
- Plan preparation: learner reported the setup-plan command done; mentor inspected the resulting plan template directly. Reused that template without rerunning learner setup. Applied speckit-plan; its read-only research subtasks examined actual adapter code and official documentation. No installations, provider calls or application tests were run.
- Design draft: plan.md, research.md, data-model.md, contracts/interfaces.md and quickstart.md now define a serial local pipeline, strict field/evidence contracts, bounded PDF/OCR/model adapters, SQLite/artifact publication and separate evaluation. Model/OCR compatibility and proposed budgets remain unmeasured until the separately approved learner-run experiments. Drafting is not design approval or working software.
- Design approval: learner explicitly replied "approved" after the five-document design handoff. Recorded approval dated 2026-10-18 without changing behavioral requirements or claiming provider readiness.
- Checklist generation: applied speckit-checklist with standard depth for learner review before tasks. Focus is field/evidence meaning, processing/failure bounds and evaluation integrity. New `checklists/design.md` contains 32 traceable unchecked items; no reviewer decision was inferred from prior design approval and no software check was run.
- Next exact step: learner runs `uv lock --python 3.12 --no-python-downloads --no-build` from the project terminal and returns its output for T020 pin review. The standalone optional OCR tooling is approved/implemented: 53 new deterministic cases, 899 total passed/one real test deselected, Ruff/format/mypy. uv.lock and current environment are unchanged; optional package sync, assets, actual OCR and review remain pending. T020 stays unchecked, T021 unapproved. Native recognition and independent-understanding gaps remain.
- Last implementation commit: T020 tooling commit is reported in chat; prior baseline runner `074003d`. T019 closure/T020 proposal is `831af07`.
- Selected runtime configuration: approved design defaults in research R7; not installed or empirically verified.
- Learning gap: transfer source-evidence and evaluation concepts to field extraction; not assessed.

- Custom checklist approval: learner explicitly approved the 32-item design checklist; recorded 32/32 satisfied criteria. Their later pasted excerpt did not revoke that decision. These are requirements-quality decisions, not software verification.
- Task draft: generated 40 dependency-ordered tasks with bounded paths, requirements, learner-run verification and teach-back questions. Setup 2, foundation 9, US1 8, US2 5, US3 5, US4 4, US5 4, polish 3. T001 is the first proposed implementation checkpoint; no implementation task is approved or executed. Read-only cross-artifact analysis follows this drafting commit and will be delivered in chat.

## 2026-10-18 — T001 approved and drafted

- Read-only analysis delivered: 32/32 requirements have task coverage, zero critical/constitution findings; U1 medium concerns unspecified numeric text bounds. Task coverage is not software verification.
- Learner replied `approve` to T001 and the offer of a limit proposal. Only T001 implementation and an inactive proposal are authorized; T002 and activation of new limits are not.
- Drafted package, help-only argparse CLI, Python/tool settings, project instructions and ignore rules. Existing Python 3.12.14 and uv 0.12.5 discovered read-only. No environment/dependencies/lock, application execution or tool checks were run by the mentor.
- Both quality checklists remain unchanged at 16/16 and 32/32. Learner setup/help/static checks and explanation are pending; T001 stays unchecked. Exact commands and inactive U1 proposals are in `../docs/evidence/extract/T001.md`.

## 2026-10-18 — Learner T001 verification received

- Learner output confirms local editable project installation, expected CLI help, Ruff lint success, two formatted source files and strict mypy success on two files. No application test suite or extraction/provider check was run.
- Mentor read-only inspection confirms the generated 13-package lock, Python 3.12 environment, project-local launcher/editable source path and installed versions matching mypy 1.20.2, pytest 9.1.1 and Ruff 0.17.1. The environment/caches are ignored; no checks or dependency resolution were rerun.
- Technical scaffold checks are satisfied. Learner explanation/review remains pending, so T001 is still unchecked and understanding remains unassessed. T002 and activation of proposed U1 limits are not authorized.

## 2026-10-18 — T001 review approved

- Learner replied `approve` after the verified scaffold result. Close T001 as technically verified and reviewed; keep its conceptual learning gap unassessed because approval supplied no explanation. Do not repeat the question as an approval gate or claim independent mastery.
- Next bounded proposal is T002, with writable implementation files pyproject.toml and learner-generated uv.lock. Add FastAPI, Pydantic v2, HTTPX, Jinja2, python-multipart, pdfplumber, pypdfium2, Pillow, ReportLab, SQLAlchemy 2 and Alembic. The alternative is installing providers now; preserve the existing decision to defer OCR/model dependencies until their own compatibility tasks.
- Learner verification after approval: resolve/sync the reviewed lock, confirm Python/platform compatibility and import the core libraries. Expected: reproducible core environment; no provider or extraction readiness claim. T002 is proposed, not executed. U1 limits remain inactive.

## 2026-10-18 — T002 explicitly approved; declarations drafted

- Learner explicitly replied `Approve T002`. Mentor declared the eleven approved core dependencies in pyproject.toml with bounded version ranges; Python, dev tool declarations and CLI source are unchanged.
- Read-only prerequisite/checklist inspection passed (16/16 and 32/32 requirements-quality criteria). Learner lock resolution/sync and eleven import results remain pending. The existing lock still reflects T001 until that execution; no lockfile was invented or installation performed by the mentor.
- Exact commands, allowed/protected scope and the learning distinction between resolution/import and adapter correctness are in `../docs/evidence/extract/T002.md`. T002 remains unchecked.

## 2026-10-18 — T002 verified and complete

- Learner supplied `All 11 core imports OK`. Mentor read-only inspection found all eleven installed core versions match the 42-package lock; all 13 prior pins were retained with 29 added packages. Python 3.12 and the local editable project identity are confirmed.
- Complete T002 technical acceptance and commit the learner-generated lock unchanged. No import rerun, adapter test, OCR/model readiness or extraction-quality result is claimed. No conceptual explanation was supplied; understanding remains unassessed.
- T003 proposes strict source/attempt/proposal/candidate contracts and focused rejecting tests in its two named files. Reject coercion/unknown keys and enforce identity/status/decimal/evidence rules. Learner runs focused pytest and static checks after implementation. Review the existing inactive U1 limits before affected validators; no T003 code or policy activation is authorized yet.

## 2026-10-18 — T003 and U1 approved; contract draft

- Learner replied `approve` to strict contracts/tests and the linked U1 limits. Recorded extract-limits-v1 in the data model/research and refreshed the exact task constraint snapshot. Requirements-quality checklist markers and acceptance thresholds remain unchanged.
- Drafted strict immutable domain/entity/candidate records and a host-only assembly envelope; synthetic tests cover nullable/status/decimal/identity/coverage/repair/limit faults, including a known but semantically wrong citation that mechanical checks accept. No storage, evidence-transform calculation, normalization, inference or scoring behavior is implemented.
- Source formatting is an agent edit. Learner pytest/lint/type checks and explanations are pending; no application checks were run by the mentor. Dependencies and lock are unchanged. T003 stays unchecked until observed verification/review.

## 2026-10-18 — T003 first learner results and typing fix

- Learner reported 74 tests passing in 1.91s, successful Ruff lint and four formatted files. Mypy found two incompatible assignments from reusing non-optional loop variable names for optional lookups.
- Mentor renamed the two lookup locals while preserving null guards and all behavior. Normalized AST comparison matches the prior source; tests, contracts, limits and dependencies are unchanged. No checks rerun by the mentor.
- Strict mypy rerun remains learner-owned and pending; T003 stays unchecked. Execution is guided; conceptual understanding is unassessed.

## 2026-10-18 — T003 complete

- Learner supplied `Success: no issues found in 3 source files` after the typing correction. Combined with their 74 passing contract cases and successful Ruff lint/format, T003 technical verification is complete. Marked T003 checked; no extra commands or tests were run by the mentor.
- Preserve the distinction between guided technical execution and unassessed conceptual understanding. Contracts/evidence membership do not establish correct extraction or real-provider readiness.
- Next proposed task is T004: immutable versioned rules/model profiles, all approved R7/U1 limits, canonical hashes and explicit convention/currency settings, with focused invalid-config/boundary tests. Writable implementation paths: src/extraction_workbench/config.py, configs/extract-rules.toml, configs/extract-model.toml and tests/unit/test_config.py. The learner would run focused pytest/static checks after drafting. Proposed initial currency support is USD/EUR/GBP/SEK at scale two, with no inferred/default currency or ambiguous date/number convention; these settings await approval with T004.


## 2026-10-18 — T004 approved and drafted

- Learner replied `Approve T004 with these settings`. Approved initial currency support is USD,
  EUR, GBP and SEK with two decimals; currency requires source evidence, and ambiguous dates/numbers
  remain unresolved without a reliable declaration. R7/U1 limits remain as previously approved.
- Drafted config.py, separate rules/model TOML profiles and configuration fault/boundary tests.
  Required frozen records retain canonical configuration/convention hashes, explicit local asset
  declarations and inclusive budget checks. No normalizer, pipeline, OCR/model adapter or CLI
  processing command is added.
- Read-only inspection found the existing pinned tokenizer/config/license files. Paths and prior
  manifest content identities are declarations, not freshly verified integrity or compatibility.
  OCR remains unprovisioned and model readiness unverified; no provider IO/acquisition occurred.
- Requirements-quality markers remain 16/16 and 32/32. Source formatting and AST/TOML/shell syntax
  inspection are mentor edits/read-only inspection, not application tests or successful static checks.
- Next exact step: learner runs unit tests, Ruff and mypy, then inspects redacted profiles/hashes
  using the commands in ../docs/evidence/extract/T004.md. T004 remains unchecked; T005 is unapproved.
  No execution result or independent conceptual explanation has been supplied yet.

## 2026-10-18 — T004 profile inspection received

- Learner supplied both redacted JSON summaries. Approved limits, currencies, conventions, routing
  and candidate settings match; configuration hashes differ and the convention-policy hash agrees.
  Full observed identities are recorded in ../docs/evidence/extract/T004.md. No asset paths appear.
- OCR unprovisioned and provider readiness unverified are expected. Successful profile inspection
  establishes neither actual asset integrity nor extraction/model compatibility.
- The attachment contains no pytest, Ruff or mypy results; whether those commands ran is unknown.
  Request existing results, without repeating the successful inspection. No mentor checks rerun.
  T004 remains unchecked, T005 unapproved and conceptual explanation unassessed.

## 2026-10-18 — T004 delegated checks passed; complete

- Learner asked the mentor to obtain pytest/Ruff/mypy results and explicitly approved. Mentor ran
  the existing project-local tools: 163 unit tests passed in 1.86s; Ruff lint passed; six files
  passed formatting; strict mypy found no issues in four source files. No fixes were needed.
- Closed T004 using this delegated verification and the earlier learner profile inspection.
  Source, tests, profiles, dependencies and lock are unchanged. No provider or extraction experiment
  was performed. These checks are mentor-executed, not learner-independent execution or mastery.
- T005 proposes artifacts.py and test_artifacts.py: bounded hashed temporary writes, atomic rename,
  trusted ID resolution and traversal/symlink/corruption/interruption tests. Await bounded approval;
  no implementation or execution of T005 is inferred from T004 approval. Explanation remains unassessed.

## 2026-10-18 — T005 approved, implemented and technically verified

- Learner replied `approve` to the next bounded artifact-storage proposal. Mentor implemented only
  artifacts.py and test_artifacts.py plus factual status/evidence/learning updates. Carry forward
  the learner's instruction to obtain deterministic pytest/Ruff/mypy results for this approved task.
- The store streams under explicit byte caps, verifies actual hash/size, flushes and atomically
  renames complete nonempty artifact directories. Trusted UUID metadata lookup, descriptor-based
  no-symlink traversal and fresh integrity checks keep paths/content outside caller authority.
  Failed pending/final orphans are retained without adoption or automatic cleanup.
- Mentor execution: 46 artifact tests passed in 0.49s; strict mypy passed on five source files.
  Ruff found one unused outer test import, which was removed. Full unit regression then passed
  209 tests in 2.09s; Ruff lint and formatting passed on eight files. No source fix or expectation
  change was required; the unaffected passing source mypy check was retained.
- A real isolated child exited with code 23 mid-write; its partial bytes stayed pending and
  unreferenced on reopen. Controlled rename/sync/collision/corruption faults also passed. These
  are temporary filesystem checks, not database durability, power-loss or extraction evidence.
- No dependencies, lock, profiles, contracts, labels or later-task implementation changed.
  T005 remains unchecked until learner review; T006 journal/migration implementation is unapproved.
  Checks are mentor-executed and independent learner explanation remains unassessed.

## 2026-10-18 — T005 review approved; complete

- Learner replied `approve` to the explicit T005 implementation-review request. Closed T005 using
  that approval and the retained 46 artifact/209 total unit cases with successful Ruff/mypy.
  No source, test, dependency or profile change occurred, so no verification rerun is needed.
- Keep the attribution: mentor implementation and delegated verification; learner scope/review
  approval. No independent conceptual explanation or extraction/provider result is supplied.
- Next bounded proposal is T006: storage.py, Alembic configuration/baseline and storage integration
  tests. Enforce associations, foreign keys, uniqueness, terminal immutability and atomic candidate
  success publication. Proposed checks migrate only disposable test databases; runtime database
  migration remains learner-owned. No T006 implementation or migration is approved/executed yet.

## 2026-10-18 — T006 approved, implemented and technically verified

- Learner explicitly replied `approve T006`, including the proposed disposable-database checks.
  Mentor implemented storage.py, Alembic configuration/environment/template/baseline and storage
  integration tests, plus factual status/evidence/learning updates. No runtime database migration.
- Ten journal tables use canonical strict JSON with relational keys/constraints. Foreign keys and
  recursive triggers are enabled per factory connection and checked by journal operations.
  Source reuse, retry ownership, page/unit/call/event associations, state graphs and retained
  immutable rows are enforced. No review/export/provider/supervisor behavior was added.
- Publication verifies candidate/source/page/call bytes before a short DB transaction, compares
  saved records with the validated assembly envelope, and commits candidate reference plus success
  together. Deferred reciprocal foreign keys reject either half alone at commit. This is not a
  joint filesystem/database transaction or proof of correct source meaning.
- Initial mentor checks found two fixture source-reuse errors, 16 long SQL literals and five
  missing raw-result annotations. Corrected canonical-source fixture reuse, split literals without
  changing their parsed values and added precise types. No approved expectation was weakened.
- Final mentor execution: 239 tests passed in 3.58s, including 30 storage integration cases;
  Ruff lint/format passed on 12 files; mypy passed on six source files. Disposable migrations,
  empty downgrade/upgrade and refusal of nonempty downgrade were tested. No source changes after
  these final checks; no rerun needed for docs/status updates. Lock/dependencies remain unchanged.
- T006 remains unchecked for learner review. Runtime initialization/migration and T007 are separate
  later steps. Implementation/checks are mentor-executed; learner explanation remains unassessed.

## 2026-10-19 — T006 review closed; T007 approved and technically verified

- Learner requested `continue` after T006 and explicitly approved the bounded T007 continuation.
  Closed T006 review against its retained technical evidence; no storage/migration source changed.
- Mentor implemented safe linked events, scoped input/output/manifest artifacts, canonical declared
  version identities and measured monotonic timings. Missing token counters remain null. Model
  calls retain inspectable identity even without a response; input/version mismatches are rejected.
- Mentor verification under continuing delegation passed all 269 tests in 4.35s, including 30
  tracing cases, plus Ruff lint/format and strict mypy on seven source files. Only disposable
  test databases were migrated. No provider, runtime migration or dependency/lock changes occurred.
- Initial 23 focused cases passed. Tightened one broad exception assertion after Ruff feedback;
  split an overlong SQL literal. A new page-membership test first hit the source's one-page limit;
  correcting its synthetic source to two pages exercises the intended guard. No criterion weakened.
- Call persistence and event persistence are separate transactions. A later event/sink failure
  does not erase committed call/event evidence or trigger an automatic retry. See T007 evidence.
- T007 remains open for learner review. Independent explanation remains unassessed; T008 is not
  approved. Next exact step: inspect T007 evidence/diff and explain null usage versus measured zero.

## 2026-10-19 — T007 review approved; T008 proposed

- Learner replied `Approve` to the explicit T007 review request. Closed T007 using the retained
  269-test/Ruff/mypy evidence from commit adc9914. Code/tests/configuration remain unchanged;
  no verification rerun or runtime command was needed. Independent explanation remains unassessed.
- Prepared T008's bounded proposal: trusted evidence IDs/spans and canonical geometry, with wrong-
  scope, crop, rotation, inverse-transform and invalid-box checks. Proposed source/test paths are
  evidence.py and test_evidence.py only, plus evidence/learning/status records. No implementation.
- Next exact step: learner approval of the T008 proposal. No provider, dependency acquisition,
  runtime migration, gold-label change or later task is included.

## 2026-10-19 — T008 approved, implemented and technically verified

- Learner replied `approved` to the bounded T008 proposal, including delegated deterministic
  checks. Mentor implemented only evidence.py and test_evidence.py plus evidence/status/learning
  records. Requirements-quality checklists remain read-only and satisfied (16/16 and 32/32).
- Resolver snapshots trusted source/document/attempt/observation records, resolves exact spans
  and tokens, and validates model evidence against its supplied unit/call/role/input identity.
  Context spans cannot reach unprovided words in the rest of a context region. No text is guessed.
- Geometry transforms every polygon corner with the recorded complete affine map, checks inverse
  roundtrips and strict bounds, and reconstructs the canonical box. Crop offsets, bottom/top-left
  frames and cardinal rotations are exercised. Preprocessing provenance is retained, not applied
  twice. Actual adapter alignment and real overlays remain later verification.
- Initial execution passed 55 of 56 focused cases. One assertion wrongly required bitwise equality
  of composed versus sequential floating-point calculations; a 1e-12 numerical comparison now
  reflects the intended equivalence. Ruff required explicit zip length behavior; paired adjacent
  slices now use strict=True. No domain bound, protected expectation or source contract changed.
- Final delegated mentor execution: 343 tests passed in 5.21s (74 evidence cases), Ruff lint and
  formatting passed on 16 files, strict mypy passed on eight source files. Lock/dependencies and
  existing source files are unchanged. No provider or runtime database command was run.
- T008 remains unchecked for learner review. No independent explanation or measured extraction
  result exists; T009 remains unapproved. Inspect the known wrong-meaning citation test before
  explaining why geometry and source membership alone cannot prove field correctness.


## 2026-10-19 — T008 review approved; T009 proposed

- Learner replied `Approve` to the explicit T008 implementation-review request. Closed T008 using
  retained 343-test/Ruff/mypy evidence; no code/test/configuration change or rerun was needed.
- Proposed T009's two named implementation paths: normalization.py and test_normalization.py,
  plus its evidence and factual learning/status records. Preserve trusted source text, explicit
  conventions and Decimal-string meaning; unresolved inputs remain explicit, without locale guesses
  or silent rounding. No totals arithmetic, provider, dependency or runtime migration is included.
- Next exact step is learner approval of the T009 proposal and its delegated deterministic checks.
  Independent explanation and real extraction/overlay results remain unassessed.

## 2026-10-19 — T009 approved, implemented and technically verified

- Learner replied `approve` to the bounded normalization proposal, including delegated deterministic
  checks. Mentor implemented normalization.py and test_normalization.py plus factual records only.
  Requirements-quality gates remain read-only and satisfied: 16/16 requirements, 32/32 design.
- Frozen normalizer snapshots bind explicit conventions/limits to versioned rule identities.
  Trusted snippets and references survive separately; multi-occurrence raw_text records newline
  boundaries. Missing requires an explicit caller coverage verdict; unreadable and ambiguous inputs
  remain distinct. No locale defaults, source-label access, inference or arithmetic were added.
- Decimal-string parsing preserves signs and quantity precision, checks both number interpretations
  before monetary precision and never rounds unsupported monetary precision. Explicit source ISO
  currency codes are required; money needs resolved currency from the same source attempt/policy.
  Numeric calendar dates follow declared or unambiguous conventions without invented centuries.
- Initial 68 focused tests and Ruff passed; mypy requested a literal type for the version constant.
  Added Final typing, a missing-currency unresolved path, an immutable policy snapshot and safe
  configured/observed length details on limit failures. No protected expectation or bound changed.
- Final delegated mentor execution: 413 tests passed in 6.16s, including 70 normalization cases;
  Ruff lint/format passed on 18 files and strict mypy passed on nine source files. No source/test
  changes after these final checks. Dependencies, lock and existing source files remain unchanged.
- T009 remains open for learner review. No provider, runtime migration or measured extraction
  result exists; T010 is unapproved. Teach-back remains unassessed: explain why absent tax differs
  from printed zero and why a precision limit cannot select a number convention.


## 2026-10-19 — T009 review approved; T010 proposed

- Learner replied `approve` to the explicit T009 review request. Marked T009 complete using
  retained 413-test/Ruff/mypy evidence. No source/test/profile changes or reruns were needed.
- Prepared T010's bounded generator/config/public-manifest/tests proposal: twelve distinct
  development sources, a fixed ten-case smoke subset and separate malformed-output faults.
  Observable labels must be independent of the extraction normalizer; generated files/labels
  remain local ignored artifacts. No held-out corpus or full 120-record expansion is included.
- Proposed deterministic test/static execution remains delegated after bounded approval. Meaningful
  generation and visual inspection of all twelve sources/labels remain learner-owned, with exact
  executable instructions supplied after the generator exists. No fixture code or generation yet.
- Next exact step: learner approval of the T010 proposal. Independent explanation remains
  unassessed; T009 review approval does not establish extraction quality or fixture correctness.


## 2026-10-19 — T010 approved, implemented and technically verified

- Learner explicitly replied `Approve T010`, including its deterministic checks. Mentor implemented
  the generator, fixed twelve-case TOML, public provenance manifest and tests in their four named
  paths. Existing dependencies, lock, extraction code/contracts/profiles and thresholds are unchanged.
- Four development layouts, twelve distinct sources and ten smoke cases span thirteen pages:
  ten PDFs, one PNG and one JPEG. Independent explicit observable facts supply labels without
  importing the normalizer/mapper/scorer. An unreadable field has no hidden numeric answer in
  its source or label. Input filenames are hashes; fixture IDs stay out of document text.
- Public metadata binds source/preview/label hashes, family/split, seeds, transforms and code/config/
  runtime identities without answer fields. Private labels/review packs remain local. Existing or
  partial output cannot be overwritten/adopted; reference mismatch leaves no READY. Label access
  separation is procedural, not same-user OS isolation. No held-out corpus was accessed/generated.
- Initial thirteen focused tests passed. Fixed Ruff's long literals/page-loop binding and mypy's
  manifest-record annotation. A later text-crop check exposed caption contamination of header
  evidence boxes; increased spacing/moved the table and padded descenders, preserving expected
  facts. The expanded sixteen-case run passed after this layout fix.
- Mentor inspected thirteen PDFium-rendered source pages in contact sheets and three detailed
  native/raster/JPEG overlays. Poppler stalled; the first attempt was interrupted and a direct
  retry timed out after ten seconds. No independent Poppler success is claimed. Learner all-source
  label inspection remains a separate pending step.
- Final delegated checks: 431 tests passed in 11.06s, including eighteen fixture cases; Ruff
  lint/format passed on twenty files and mypy on ten source files. Public reference hashes match
  final code/configuration; reference bytes came from a disposable mentor test corpus only.
- No learner set exists at var/fixtures/extract-initial-v1. Exact generation/open commands are in
  T010 evidence. Keep T010 unchecked until learner generation, visual inspection and acceptance;
  independent explanation/extraction quality remain unassessed. T011 is unapproved.

- Final diff cleanup removed a TOML trailing blank line and refreshed only its public configuration
  identity. Source/preview/label references stayed identical; the full suite passed again (431 in
  11.06s). Existing Ruff/mypy results remain valid for unchanged Python source/tests.


## 2026-10-19 — T010 implementation approved; local generation delegated and verified

- Learner replied `approve` to the implementation handoff. The local set was absent; recorded no
  generation/inspection claim from approval alone. Learner then explicitly chose `Generate it for
  me` when offered the generation ownership choice. Visual acceptance remains learner-owned.
- Mentor generated var/fixtures/extract-initial-v1 using the module command. Observed twelve
  development sources, ten smoke cases and matching reference hashes across thirteen pages.
- Read-only checks verified READY/manifest/reference equality, all 25 source/preview hashes and
  sizes, twelve label hashes and review-page presence without displaying label contents. Opened
  the local HTML for inspection. Outputs are ignored and not committed; no source/test changes or
  reruns were needed. Retain the passing 431-test/Ruff/mypy evidence.
- T010 stays unchecked pending learner all-source visual acceptance. Next exact step: inspect
  all twelve documents, labels and overlays and report any disagreement. Independent explanation,
  real extraction quality and T011 approval remain absent.

- Direct macOS HTML opening failed. A temporary read-only preview serving only this dataset was
  started on 127.0.0.1:55778 after the sandbox bind required approved escalation. The in-app
  browser loaded the page visibly and the tab is retained. This adds no application serve code.

## 2026-10-19 — T010 visual review accepted; T011 proposed

- Learner replied `approve` to the generated all-source review request with the local review page
  open. Record acceptance of twelve sources/thirteen pages; no disagreements reported. T010 is
  checked complete against that review, delegated generation/hash evidence and retained 431-test/
  Ruff/mypy results. Source/configuration/labels are unchanged; no test rerun was necessary.
- Prepared the bounded T011 saved-prediction scorer proposal. It preserves description/order row
  matching, complete failure denominators, version identities and real/simulated separation.
  Implementation, evaluation runs, provider acquisition and later tasks are not authorized.
- Implementation/generation/checks remain mentor-attributed. Independent explanations remain
  unassessed; there is no measured extraction-quality result. Next step is T011 proposal approval.

## 2026-10-19 — Approved T011 scorer implemented and verified

- Learner replied `approve` to the bounded T011 proposal, including deterministic check delegation.
  Mentor drafted tests first, then the pure saved-prediction scorer and frozen v1 metric document.
  No extraction/provider/evaluation CLI, actual corpus evaluation or later task was implemented.
- Initial test collection correctly failed before the service existed; initial 36 cases then passed.
  Fixed fifteen long-line findings through formatting only. Expanded meaningful coverage to 47
  scorer cases; full regression passed 478 tests in 11.48s, Ruff passed on 22 files and mypy on
  eleven source files. Dependencies, lock, fixture references/labels and prior code are unchanged.
- Duplicate descriptions with swapped amounts retain alignment 2/2 but correct rows 0/2. Complete
  case/field/row denominators preserve failures and missing predictions. Empty real slices have
  zero denominators; quality_gate stays not_assessed and semantic evidence support unknown.
- Outputs bind canonical prediction hashes, extraction/version/trace identities and unknown-versus-
  zero resources. Simulated/real execution slices and intersections are explicit. Fabricated tests
  do not establish real extraction quality. No actual private or held-out labels were opened.
- Learner implementation review and independent explanation remain pending. T011 stays unchecked;
  T012 is unapproved. Next step is review of the frozen formulas and duplicate-row example.

## 2026-10-19 — T011 review approved; T012 native observation proposed

- Learner replied `approve` to the explicit implementation-review handoff. T011 is checked complete
  against retained 47-scorer/478-total-test and Ruff/mypy evidence. Scorer semantics, code, tests,
  labels and dependencies are unchanged. No technical rerun was needed for factual record updates.
- Prepared a bounded T012 proposal for actual PDF/PNG/JPEG container inspection, native text/geometry
  and 200-DPI rendering under the approved inclusive limits. Deterministic test delegation is
  proposed; meaningful native overlay audit generation and at least ten-overlay learner inspection
  remain learner-owned unless explicitly delegated. T012 and later implementation are unapproved.
- Keep mentor implementation/checks separate from learner review approval. Independent explanation,
  semantic evidence audit, provider readiness and real extraction quality remain unassessed.
  Next step is T012 proposal approval, followed by its bounded implementation only.

## 2026-10-19 — Approved T012 adapter verified; native audit generated under delegation

- Learner approved T012 and then explicitly delegated local native-audit generation/opening.
  Mentor drafted container/geometry tests before code and implemented bounded native acquisition,
  recorded raw/word geometry, previews and fresh-only audit packs. Acquisition stays observing,
  awaiting routing; no completed extraction, OCR/model, ingestion or worker readiness is claimed.
- Tests exposed rotated-letter splitting, disabled form rendering and a PNG verification lifecycle
  issue. Fixed grouping directions, inert static form rendering, fresh PNG verification and alpha
  composition without changing labels/policy. Final 63 adapter cases and all 541 tests pass plus
  Ruff on 25 files and mypy on 13 source files. Dependencies/lock/prior code are unchanged.
- Native transforms pass pixel/inverse checks across cardinal rotations, crops and nonzero/negative
  origins. Empty/suspect/raster pages and excluded native words remain explicit. Internal parser
  allocation/deadline termination still requires T016; real routing/OCR readiness is not established.
- Generated nine calibration PDFs/ten native overlays in ignored var/t012-native-audit-v1. Verified
  50 artifact hashes and source/observation/page bindings. Mentor inspected all ten test overlays;
  actual local previews/overlays match those inspected bytes. Browser audit is open at port 55779.
- Learner ten-overlay acceptance, implementation review and independent explanation remain pending.
  Keep T012 unchecked and T013 unapproved. No private/held-out labels, extraction baseline,
  runtime migration, publication or push occurred.

## 2026-10-19 — T012 native audit accepted; T013 ingestion proposed

- Learner requested inspection instructions, received the ten-page alignment/source/rotation/crop
  and page-marker checks, then replied approve. Record acceptance of the native audit and T012
  implementation review with no discrepancies reported. T012 is checked complete against retained
  63-adapter/541-total-test, Ruff/mypy and delegated generation/integrity evidence.
- No source/test/fixture/policy edits or technical reruns were needed. Keep the native calibration
  gate separate from the later real OCR audit and from independently explained geometry.
- Prepared T013's bounded stream/container/immutable-source/new-document proposal using existing
  artifact/journal services. Deterministic tests and disposable test migrations are proposed;
  runtime DB initialization, processing, UI/CLI and later work remain unapproved.
- Learner review approval does not establish unaided implementation, provider readiness or measured
  extraction quality. Next step is T013 proposal approval.

## 2026-10-19 — Approved T013 ingestion implemented and verified

- Learner explicitly approved T013, including deterministic checks and disposable test migrations.
  Mentor drafted tests first, then connected bounded actual-byte staging, T012 content inspection,
  verified immutable artifact/source reuse and fresh UTC document identities through existing APIs.
  No earlier source, contracts, schema, dependencies, configs, labels or scorer semantics changed.
- Initial 38/39 pass: the journal deliberately rejected a source-insert conflict with its existing
  invalid_journal_record code. Corrected the draft assertion to that contract and strengthened
  winner/loser record checks. Added fault coverage; all 43 ingestion cases and 584 total tests pass
  plus Ruff on 27 files and mypy on 14 source files. Formatting fixes only after initial checks.
- Actual saved test receipts show one source/artifact and three distinct documents for identical
  bytes under first.pdf, renamed.png and first.pdf. The prior seeded attempt history remains intact;
  ingestion creates no processing attempt. Corrupt originals are not repaired or silently reused.
- Controlled journal failure leaves no accepted records and retains the completed storage file.
  Native parser/blocked producer termination still requires T016. Test SQLite migrations occurred
  only in disposable directories, never runtime storage. No CLI/API/UI ingestion exists yet.
- Mentor implementation/checks are separate from learner review and independent explanation, both
  still pending. T013 stays unchecked; T014 is unapproved. Next step is implementation review.

## 2026-10-19 — T013 review approved; T014 boundary detection proposed

- Learner replied approve to the T013 implementation-review handoff. T013 is checked complete
  against retained 43-ingestion/584-total-test and Ruff/mypy evidence from implementation 7d3722c.
  This supersedes the earlier pending-review status; no code, tests or technical rerun changed.
- Prepared T014's bounded source-backed invoice/quotation identity and continuation check proposal.
  Separate identities must fail as multiple_documents; unresolved identity fails as
  unclassifiable_document. Repeated headings alone do not prove a second document; no auto-split.
- T014 remains unapproved and unimplemented. Deterministic tests/static checks are proposed under
  continued delegation; no field mapping, runtime migration, provider, CLI/UI or corpus evaluation.
- Learner review acceptance is recorded separately from mentor code/checks. Independent conceptual
  explanation, runtime supervision and measured extraction quality remain unassessed.
- Next step: learner approval of docs/evidence/extract/T014.md before any implementation.

## 2026-10-19 — Approved T014 boundary check implemented and verified

- Learner explicitly approved T014 and steered continue implementation at the optional prediction
  checkpoint. No independent answer was supplied. Mentor wrote tests before the pure boundary check.
- Implemented source-backed type/number anchors, geometry-based word assembly, complete page/region
  consistency and explicit identity/pagination continuation relationships. Separate types/numbers
  reject; unresolved identity/coverage fails. No candidate merge, field/row mapping or auto-split.
- Corrected a four-word draft count and overwide synthetic test geometry. Static checks found UUID
  index typing and long messages; fixed them. Final inspection tightened label delimiters and
  balanced continuation headings with regression coverage. No prior code/policy/labels changed.
- All 72 boundary cases and 656 total tests pass, plus Ruff on 29 files and mypy on 15 source files.
  Full suite used fresh disposable test directories; no runtime DB migration or provider call.
- Saved/restored synthetic observation examples show distinct INV-100/INV-200 rejected versus one
  INV-100 with consistent Page 1/2 and Continued Page 2/2 accepted. Placeholder hashes do not
  authenticate real originals. Explicit tests retain a standalone-reference false alarm and an
  identifier-collision miss; no universal detection or measured extraction quality is claimed.
- Learner implementation review and independent explanation remain pending. T014 stays unchecked;
  T015 remains unapproved. Next exact step is the implementation/evidence review.

## 2026-10-19 — T014 review approved; T015 native mapping proposed

- Learner replied approve to the T014 implementation-review handoff, including its explicit known
  false alarm/miss. T014 is checked complete against retained 72-boundary/656-total-test and
  Ruff/mypy evidence from 120b80b. This supersedes earlier pending-review status; no code changed.
- Known limitations remain visible and do not weaken the one-business-document requirement or
  establish universal detection, measured extraction quality or independently explained concepts.
- Prepared T015's bounded deterministic native field/straight-table proposal using strict contracts,
  trusted evidence and the existing normalizer. Preserve printed values, explicit missingness,
  conflicting header evidence and distinct duplicate rows; fail unsupported/unresolved row layouts.
- T015 remains unapproved and unimplemented. Its proposed deterministic checks use the existing
  environment; no provider acquisition, runtime migration, pipeline publication or CLI/UI wiring.
- No technical rerun was needed for documentation-only closure. Next step: learner approval of
  docs/evidence/extract/T015.md before implementation. Independent explanation remains unassessed.

## 2026-10-19 — Approved T015 native rules implemented and verified

- Learner replied approve to the bounded T015 proposal with deterministic verification delegation.
  Mentor drafted tests first and implemented pure rules proposals for explicit labeled native
  fields and straight tables. T014 function/class ASTs and boundary tests remain unchanged.
- Reuse trusted evidence and T009 conventions; compose vendor/description fragments with explicit
  rule identity and real raw spans. Normalize scalar occurrences through T009, then explicitly
  revalidate common returned fields into final domain-specific types. No arithmetic replacements.
- Initial typed-field assembly failures were corrected without changing expectations. Static checks
  exposed broad annotations/import/zip issues; fixed them and indexed token lookups. Corrected an
  invalid tighter test profile to preserve existing raw/domain-cap consistency. Final review aligned
  composed ambiguous text limits with T009 and retained every conflicting vendor occurrence.
- All 46 rules and 72 boundary cases pass; full regression 702 tests passed in 10.44s, Ruff on 30
  files and mypy on 15 source files passed. Only disposable regression DB migrations occurred.
- Saved/restored synthetic receipts preserve wrong printed total 999.00, missing tax versus printed
  zero, and two identical rows with disjoint source anchors/stable IDs. Description-only continuation
  fails with no proposal. Placeholder source hashes do not authenticate real original documents.
- Unsupported layouts/labels/continuations remain visible failures. No real corpus quality, provider
  readiness, persisted extraction, worker supervision or public processing flow is established.
- Learner review and independent explanation remain pending; optional prediction is unanswered.
  T015 stays unchecked and T016 is unapproved. Next step: implementation/evidence review.

## 2026-10-19 — T015 review approved; T016 native pipeline proposed

- Learner replied approve to the T015 implementation-review handoff. T015 is checked complete
  against retained 46-rules/702-total-test, Ruff/mypy and saved synthetic evidence from 5fb8862.
  This supersedes earlier pending-review status; code and supported-layout limits are unchanged.
- Prepared T016's bounded serial ownership/worker/native observation/rules/journal publication
  proposal. It includes finite deadlines, inherited lock ownership and basic failure/publication
  tests, with deeper T030–T031 faults left for later tasks.
- Proposed delegation explicitly includes controlled owned-process timeout/crash/lock/publication
  tests in disposable storage and existing test DB migrations. T016 remains unapproved; no worker,
  native pipeline, interruption drill or runtime migration was executed during this closure.
- No technical rerun was needed for documentation-only changes. Learner review acceptance remains
  separate from mentor code/checks, independent explanation and measured real extraction quality.
- Next step: learner approval of docs/evidence/extract/T016.md before implementation.

## 2026-10-19 — Approved T016 native pipeline implemented and verified

- Learner approved T016 including owned-process native/fault verification and disposable test DB
  migrations. Mentor drafted integration tests first, then new pipeline/worker modules only.
- Implemented stable inode ownership with inherited descriptors, bounded strict JSON worker jobs,
  remaining deadlines, native eligibility, scoped diagnostics, source/coverage validation and existing
  CandidateEnvelope/Journal publication. No earlier service/contract/policy/dependency changed.
- Initial 13 cases passed. Corrected static annotations/imports and a fault fixture's attempt to
  write a read-only artifact; only that disposable original was made writable for corruption.
  Added actual elapsed deadline values, parent coverage checks and successful worker receipts.
- Final 21 integration cases and 723 total tests pass, with Ruff on 33 files and mypy on 17 source
  files. Tests prove direct child termination/reaping, inherited ownership after clean/abrupt
  supervisor exit, failed second page, busy owner, invalid worker responses and atomic rollback.
- Real native synthetic PDF integration committed a proposal preserving printed 999.00/0.00 and two
  identical rows with disjoint anchors. Verified nine artifacts/ten events and visually inspected
  the legible preview. Fault DBs retain no partial success and keep the rollback orphan file.
- Lost commit response returns a known unknown-outcome ID without overwriting saved success.
  Startup trace uncertainty remains inspectable; later exclusive ownership interrupts rather than
  replays unfinished work. No reconstruction of prior monotonic downtime is claimed.
- Parent IO/validation and physical commit are checkpointed rather than universal preemptive OS
  bounds; deeper faults, real OCR, general layouts and measured corpus quality remain open.
- Learner implementation review and optional prediction/explanation are pending. T016 stays unchecked;
  T017 remains unapproved. Next step: implementation/evidence review; no public process command yet.

## 2026-10-19 — T016 accepted; T017 proposed

- Learner replied `approve` to the T016 implementation review. T016 is checked complete; the
  mentor's recorded 21 focused / 723 total tests and Ruff/mypy evidence remains unchanged.
- Drafted T017 CLI/local API scope and verification, including explicit proposed lifecycle hooks
  for the 202 handshake and a required local ASGI-server dependency. Neither addition is approved
  or implemented. Read-only inspection confirmed FastAPI installed and Uvicorn/Hypercorn absent.
- No application tests rerun, package installation, runtime migration, corpus evaluation or
  server launch in this docs-only closure. Prediction/explanation remains unassessed.

## 2026-10-19 — T017 approved, implemented and technically verified

- Learner approved the bounded proposal including lifecycle/cancellation hooks and Uvicorn setup.
  Mentor implemented shared services, seven CLI commands, local JSON/image API, scoped artifact
  inspection and the separate explicit saved-result evaluation harness. HTML preview remains T018.
- Mentor uv lock/sync added only Uvicorn 0.54.0 and Click 8.5.0; prior package versions were retained.
  No provider acquisition or existing runtime DB initialization/migration occurred.
- Delegated verification: 55 interface cases; full fresh suite 778 passed in 39.81s; Ruff passed,
  35 files formatted, strict mypy passed on 18 source files. Owned server/process checks, test-only
  migrations and independent synthetic inputs stayed inside disposable storage.
- A real Ctrl+C race left an announced attempt running; fixed foreground signal handling to request
  cancellation and persist interrupted state before exit. Actual cancellation/fault readback shows
  interrupted/failed attempts with zero candidates. Native API receipt preserves printed total
  999.00 and denies approval. This is a synthetic software/native case, not measured corpus quality.
- Evidence: `/private/tmp/document-extractor-t017-final-hfc95u0l/review-summary.json`, linked in
  T017 evidence with hashes/identities. CLI doctor ran read-only. Original development labels/corpus
  were not read or regenerated; evaluation tests used newly fabricated expectations only.
- Known limits: native rules/layout scope unchanged; ingress container inspection is threaded rather
  than a hard-timeout native process. Parent IO and deeper crash/reconciliation limits remain.
  Review/explanation pending; no mastery, real OCR/model, UI, corpus baseline, push or release claim.

## 2026-10-19 — T017 accepted; T018 proposed

- Learner replied `approve` to the T017 implementation handoff. T017 is checked complete with the
  recorded mentor-run 55 interface / 778 total tests and static results. Its hard ingress-parser
  timeout gap and other limits remain; no conceptual explanation was provided.
- Drafted T018 source/proposal preview, pointer/keyboard and inert-content verification, and an
  isolated browser review setup. Explicit proposed additions cover api.py HTML/assets/CSP wiring
  and pyproject.toml packaged assets; they are not approved or implemented.
- No source change, dependency acquisition, application test rerun, runtime initialization, real
  corpus evaluation or server launch occurred during this docs-only closure. T018 awaits approval.

## 2026-10-19 — T018 approved, implemented and technically verified

- Learner approved the bounded preview proposal and named api.py/packaging additions. Mentor built
  local HTML/CSS/JavaScript source/proposal views, identity-scoped evidence controls, page/zoom and
  history/retry controls, textual statuses, inert source display and keyboard focus/return paths.
- Mentor browser checks used a new temporary runtime and synthetic PDFs only. Actual UI upload
  stayed received until explicit processing, then preserved 999.00, printed zero and duplicate rows.
  Missing vendor/tax and ambiguous date remained explicit; markup-like filename stayed text.
  Failed second page/manual retry and unsupported two-page layout remained failed without candidates.
- Native highlight placement was checked at 150% zoom and a narrow viewport override; relative box
  errors were under 0.001 rendered CSS pixels in the sampled DOM measurements. Pointer, Enter,
  return-to-field, page-boundary focus and rapid attempt switching were inspected. These are mentor
  smoke checks, not learner acceptance, a full accessibility audit or semantic quality evidence.
- A focused poll returned transient invalid_saved_candidate. An initial 789-test pass did not resolve
  it; a controlled commit-boundary test reproduced the stale running-record/new-candidate read.
  A narrow terminal re-read in api.py fixes this integration race; a simulated persistent invalid
  state is still rejected. No publication/storage/scorer/rules semantics were relaxed.
- Final verification: 13 focused tests, 791 total tests in 51.67s, Ruff, 36 formatted files, strict
  mypy on 18 source files, Node syntax check and offline wheel/resource byte verification passed.
  No dependency/lock update, provider acquisition, existing runtime migration or corpus run.
- Review server: http://127.0.0.1:55818/ using only
  `/private/tmp/document-extractor-t018-review-vwabf48v`. Final evidence/build root:
  `/private/tmp/document-extractor-t018-verified-oj161rgw`. Tab retained for learner inspection.
- Ingress hard-parser timeout, parent IO/deeper fault limits and native-layout scope remain. T018
  awaits learner visual/implementation review and teach-back remains unanswered. T019 is unapproved.


## 2026-10-19 — T018 accepted; T019 proposed

- Learner replied `approve` after T018 visual/implementation handoff. Close T018 using existing mentor evidence: 13 preview / 791 total tests, static checks, packaged resources and native browser inspection. No source changes or application checks in this documentation closure. Approval records review acceptance; independent explanation remains unassessed.
- Read-only interface inspection confirms T017 eval scores saved bundles and cannot run the fixed corpus. T019 explicitly proposes `baseline.py` and focused driver/projection tests in addition to its original acceptance test/report files. The runner receives source-only inputs; a separate operator process projects independent development labels for frozen scoring.
- T019 keeps every one of 12 development documents and ten smoke members, failures and unavailable capabilities. No label/artifact read, corpus generation/run, provider call, runtime migration, tuning or accuracy result occurred. Next: approve the bounded proposal; implementation checks are delegated only upon that approval, while meaningful baseline commands remain learner-owned unless delegated.


## 2026-10-20 — T019 approved; tooling verified, corpus run pending

- Learner replied `approve` to T019, explicitly including the separate operator module and focused tests. Implemented source-only batch extraction and separate independent-label preparation, immutable receipts, stable identities and all-case accounting. Four approved implementation/test/report files plus required records changed; no protected artifact changes.
- Mentor verification under delegation: 55 focused tests passed; full regression had 845 passes and one sandbox-blocked existing socket bind. That single test passed on the permitted rerun, giving all 846 cases passing observations. Ruff/format pass (37 files), mypy passes (19 source files), actual command help inspected. Final committed-input guard change passes its three focused checks/static checks. No failed assertion was removed or weakened.
- Synthetic native acceptance verified one real straight table, failed second page, blank scan and rejected inputs; dev/smoke scoring preserved all 12/10 intended cases. Cancellation/publication uncertainty retains history without fabricated predictions. These results are independent software-contract/native capability checks, not accepted-corpus accuracy.
- No actual development source/label run, provider call, existing runtime migration, tuning or later task. The learner's first extraction command creates its own new baseline journal; after its receipt, independent-label preparation and both scoring commands follow. T019 stays unchecked pending actual evidence and review. Independent conceptual explanation remains unassessed.


## 2026-10-20 — Learner native batch observed; scoring pending

- Learner supplied batch `33c9c644-cbd9-4e21-905b-84cffc58baff`: execution_complete true, exit 1, 12/12 predictions, ten smoke members, no omitted cases. Mentor matched saved receipt, all 57 file hashes and read-only SQLite attempt states/document IDs/reasons; there are zero candidates.
- Actual outcome: nine native PDFs failed unclassifiable_document; the raster PDF/PNG/JPEG failed no_usable_text. This is honest complete accounting, not successful extraction or measured field accuracy. Preserve the batch unchanged; no diagnosis/tuning/source/label changes in T019.
- Attribution: meaningful corpus extraction and new dedicated runtime migration are learner-executed. Mentor performed read-only metadata/hash/journal verification; private development labels were not read. Existing source/tests and runtime artifacts remain unchanged; no application tests rerun for documentation.
- Next exact step is learner-run independent label preparation, followed by dev/smoke scoring after its receipt. No report run ID, learner outcome review or independent explanation exists yet. T019 remains unchecked; no T020 work.


## 2026-10-20 — Learner label preparation observed; two reports next

- Learner supplied prepared receipt for batch 33c9c644-cbd9-4e21-905b-84cffc58baff: 12 cases, ten smoke members, dataset fe97d79454ddc62f42822ccdf131cd46063a4403ccb394adc43d911758d7114c. Prepared predictions retain the original c776e5e46e79843a1d2bea6b54e35364dca6d9d6a93da9bbdc63e21fc4a99611 hash.
- Mentor verified manifest/projection/prediction hashes and metadata joins; nine native/three scanned/zero mixed declared. Dataset and label contents were not opened; evaluator input checks and actual report outcomes remain pending. Preparation execution is learner-owned; no extraction rerun or policy/label change.
- Next: learner executes dev and smoke scoring separately, retaining denominators 12/10 and all failures. T019 remains open pending report receipts and learner review; independent explanation remains unassessed. Documentation-only update; no tests rerun or later task started.


## 2026-10-20 — Learner dev/smoke scoring verified; review pending

- Learner ran dev and smoke commands, yielding runs 56b58dc7-18fa-4682-a397-81f09a60a080 and 578abcfd-7a9b-4cdb-bf83-39d423a81dac. Reports retain all 12/10 cases with zero exact/execution successes and exits 1. Dev has nine native recognition plus three scan/image failures; smoke seven plus three. No errors waived.
- Frozen comparisons: field/status 0/192 dev and 0/160 smoke; value 0/189 and 0/157; row recall 0/24 and 0/20; row precision undefined (0/0). Zero unsupported fills accompanies zero candidate values. Semantic evidence support remains unknown and quality_gate not_assessed. Every case retains trace IDs; mixed/simulated slices empty.
- Mentor matched both pasted/saved receipts, report/prediction/manifest hashes, all membership/run/dataset joins and original per-case predictions without reading independent labels/dataset expected values. Scoring and input verification were learner-executed; no rerun by mentor. Documentation-only checkpoint; existing code/tests/labels/runtime unchanged.
- Remaining T019 step is learner baseline/implementation review. Accepting the measurement does not certify extraction readiness or independent understanding. Preserve the native recognition gap for separate scope; no quiet tuning or T020 start.


## 2026-10-20 — T019 accepted; T020 proposed only

- Learner explicitly replied Approve T019. Close the bounded tooling/measurement task with existing verification and learner-run evidence; preserve all 12/10 failures and frozen run/report identities. This accepts the negative baseline, not extraction readiness. No independent explanation supplied; understanding remains unassessed.
- Proposed T020 covers optional English CPU PaddleOCR, lazy imports, verified local assets, explicit missing/incompatible outcomes, bounded standalone compatibility probes and deterministic tests. Explicitly add a tracked compatibility report path. Geometry/routing/native recognition repair and default-profile activation remain outside scope. Tesseract is an explicit alternative after a separately reviewed compatibility outcome, never hidden fallback.
- Read-only environment inspection: Python 3.12.14/Darwin 27.0.0/arm64; paddleocr, paddlepaddle, paddlex and numpy absent. Official primary platform/API documentation checked for the proposal. No provider imports, dependency resolution/sync, asset acquisition, OCR inference, corpus rerun, runtime migration or application tests executed in this closure.
- Next: approve the bounded T020 proposal. Proposed deterministic verification would be delegated on approval; dependency/model provisioning and meaningful real probes remain learner-run unless explicitly delegated.


## 2026-10-20 — T020 approved; standalone tooling verified, provisioning pending

- Learner explicitly approved T020 and the compatibility-report addition. Implemented local-asset/version-bound English CPU OCR, raw polygon/text/score capture, safe missing/incompatible errors and an owned finite compatibility controller. Optional dependency/real marker declarations are added; lock resolution and installation remain learner-owned. Existing source/tests/configs/scorer/fixtures/labels/runtime are unchanged.
- Mentor read official metadata/tagged APIs and model-archive HEADs only; selected candidate PaddleOCR 3.4.0 / PaddlePaddle 3.3.1 / PaddleX ocr-core 3.4.3. No package/model bytes or runtime providers were acquired/imported. Source inspection exposed NumPy scalar scores; typed unwrapping preserves numeric data and rejects booleans.
- Verification: 899 passed / one real_ocr test deselected in 54.60s, including 53 new deterministic cases; Ruff/format pass (40 files), mypy passes (20 source files). Initial lifecycle check hit sandbox ps denial; permitted run exposed an escaping cleanup PermissionError. Conservative failure receipt plus regression fixed it; final suite passes without modifying old expectations. Source-only and simulated provider checks are not real OCR readiness.
- First next command is learner lock resolution with no builds/Python downloads; inspect generated pins before optional sync. Actual models, declared profile, bounded OCR probe and learner review remain pending. T020 unchecked; no T021/T022 or native classifier repair. Independent understanding remains unassessed.


## 2026-10-20 — T020 learner lock resolved and reviewed

- Learner executed the no-build lock command: 87 packages resolved in 2.07s. Mentor compared the actual file against b1ee9ab: 43 additions, no prior-pin version changes or removals; all additions have matching local wheel tags. PaddleOCR/PaddlePaddle/PaddleX pins are 3.4.0/3.3.1/3.4.3.
- Lock SHA-256: 45a3dd91fa2c5791c55c8433be92d18d1a9938f1e041483b8d35bfafded8e343. Resolution is learner execution; metadata comparison is mentor inspection. No optional install/import/model/inference evidence exists yet. Earlier deterministic tests used the preceding environment/lock.
- Next: learner runs the reviewed locked extra sync with --no-build; installed uv help confirms editable project builds remain allowed. Sync/assets/real probe/review pending, T020 unchecked, T021 unapproved. Independent understanding unassessed; no application changes or repeated tests for this documentation/lock checkpoint.


## 2026-10-20 — T020 sync failed; corrected plan verified

- Learner ran the mentor command: uv rejected the editable project under global --no-build after resolving 87 packages. Earlier help-based assurance was incorrect and is superseded by this observed failure.
- Mentor reproduced the failure with an offline dry run (exit 2), then verified --no-binary-package document-extractor as a project-only exception (exit 0; 44 planned installs and one uninstall). Tagged uv build-policy source confirms the exemption. No downloads/builds/install/provider imports occurred.
- Next: learner executes corrected sync from the compatibility report; actual installation and all later compatibility gates remain pending. Lock unchanged, T020 unchecked, no independent learner diagnosis or understanding claimed.


## 2026-10-20 — T020 optional packages installed by learner

- Corrected learner sync succeeded: 87 resolved; project built; 30 prepared in 30.14s; one uninstalled; 44 installed. Mentor metadata readback confirms 86 applicable installed lock distributions at exact versions and editable project at the correct path; colorama is excluded by markers. Lock hash unchanged.
- No provider import or model/inference check ran during mentor inspection. Next learner command loads NumPy/OpenCV/Paddle/PaddleX/PaddleOCR with hoster checks disabled and Hugging Face offline; syntax checked only. Earlier tests did not exercise this new optional environment.
- Native imports, assets, actual OCR and review remain pending. T020 unchecked, T021 unapproved; guided execution distinguished from independent understanding.


## 2026-10-20 — T020 native imports succeeded through learner execution

- Learner reported all five imports OK at the locked versions: NumPy 2.5.4, OpenCV contrib 4.10.0.84, PaddlePaddle 3.3.1, PaddleX 3.4.3 and PaddleOCR 3.4.0. Missing-ccache warning was non-blocking; hoster connectivity check was skipped as configured. Mentor did not execute provider imports.
- Next: learner downloads two selected official archives into a new ignored root and returns actual hashes/bytes. Mentor checked destination absence, installed curl flags and shell syntax only. No downloaded model bytes or hashes exist yet; safe extraction and profile inventory follow actual acquisition receipts.
- Model construction/inference, guard compatibility and learner review remain unverified; T020 unchecked, T021 unapproved. Import success is not source alignment or business-field accuracy. Independent understanding unassessed.


## 2026-10-20 — T020 archives downloaded and inspected

- Learner acquired det/rec archives: 4,935,680 / 8,007,680 bytes. SHA-256 values 50446e5d01ac2a73d5319c89513281f6578414c888c602f9af13f93feefffc58 / e595b4cf2ffad19fbb5a61ba345d63939577a3ab8717b6e5995642590c9101b4 match mentor readback.
- Mentor inspected safe member paths/types, unique expected three-file sets and both YAML model names: six files, 12,917,608 expanded bytes. No extraction/provider call. Next learner group rechecks hashes, extracts into absent new directories and freezes inventory/profile; shell/checksum/tar-list/help checks only observed.
- Extraction/profile receipt, actual OCR and review remain pending; T020 unchecked, T021 unapproved. Hashes identify bytes; independent understanding unassessed.


## 2026-10-20 — T020 extracted inventory/profile verified

- Learner completed archive checks, extraction and six-file inventory. Configuration SHA-256 dc284f2bcdf0fc0fc0b8b561fe9fe1c12b4165f8c2aecb0660fd80fd7e882c82 matches mentor saved-profile readback. Six files total 12,917,608 bytes; each hash independently matches acquired archive members. Profile is read-only 0400; default native profile unchanged/unprovisioned.
- Profile bytes SHA-256 5ec7e6f0b52a4b6dde0b9b4cbfda64ce326f69a550f25883f528779d0425410c; manifest 77d1ad83ae5be60da418b76a411296635173e9f09f6d024b8dbe28fb4129891c. Mentor inspection ran no provider or model construction.
- Next: learner explicitly selects one real_ocr pytest compatibility check using this profile and new absent output directory. Shared page budget 60s covers actual imports/model initialization/inference. Outcome, raw-result review and independent understanding remain unobserved; T020 unchecked, T021 unapproved.


## 2026-10-20 — T020 retained real failure and startup-lookup correction

- Learner's pasted retry failed before execution because v1 output exists. Readback found preserved earlier real probe b4d24084-c3be-4b2d-b5ae-646555497824: ocr_runtime_spawn_forbidden, no capture, readiness false, 10.757s worker/reaped. Original READY SHA-256 d7f7337a3272aabfc9a5dba9c63b4306b4ae5fe980dbb856fa7a62143ada885a and files remain untouched.
- Mentor inspected pinned installed/tagged SDK: import-time which nvcc/ccache probes are definite guard conflicts; generic v1 diagnostics do not identify the exact originating command. Added process-free path lookup for those exact import queries, restoring it before model construction and retaining all spawn/network/model guards.
- Nine new regressions passed. Initial full run correctly rejected mentor's mid-run source edit (907 passed/1 failed); unchanged-source rerun passed 908 with one real_ocr deselected. Ruff/format/mypy pass. No expectations/protected source were changed.
- Fresh v2 real check remains learner-run/unobserved. Profile/assets/lock unchanged; no provider switch or readiness claim. T020 unchecked, T021 unapproved. Optional hypothesis opportunity offered; independent understanding unassessed.


## 2026-10-20 — T020 v2 still fails; safe caller diagnostics verified

- Learner real v2 test failed in 14.07s with forbidden spawn. Mentor readback: probe 2ebbd78a-4e32-48a6-82df-2da31df0fb23, worker 13.860s/reaped, no capture/readiness. READY SHA-256 3ac89e498233c33881fcf09520bcd6811f3d40d0eedc1db104cbcc0b4e71e49d; v1/v2 preserved. First lookup fix insufficient.
- Source-only inspection found additional potential spawn paths but generic receipts cannot identify the actual remaining caller. Mentor added safe bounded API/library-module/line labels, preserving them through direct/swallowed errors, worker and READY. No command arguments/full paths or frame locals logged; no further process bypass. Real-test failure output includes the label without changing success checks.
- Ten new regressions passed; full finalized-source run 918 passed/one real_ocr deselected in 58.02s; Ruff/format/mypy pass. No actual provider run by mentor. Next learner v3 probe will collect the missing actual diagnostic under unchanged controls/models/profile. T020 unchecked, T021 unapproved; no readiness or independent-mastery claim.


## 2026-10-20 — T020 v3 measures AVX caller; architecture-specific correction verified

- Learner v3 failed in 2.89s with measured spawn:Popen:paddle.base.core:97. Readback confirms probe 87aaf281-32ce-4ee3-875a-70053eeb43eb, worker 2.629s/reaped, no text/capture/readiness. READY SHA-256 f29acefa2c41e334aebcf891b9bbf3d0c04c1b1851168a19cb62970133f1fad9. V1/v2/v3 retained.
- Mentor mapped that exact installed source to an x86 AVX shell predicate. For native Darwin arm64 only, exact core/import-phase queries now use architecture-derived absent-AVX memory results without helper execution. Other platforms/callers/options/construction requests stay blocked. Successful captures declare the architecture-policy identity.
- PaddleX may defer runtime import, so explicitly prime Paddle while startup handling is active. The added ordering assertion failed first, then passed; fake Paddle avoids any actual SDK import in deterministic tests. Final finalized-source suite: 928 passed/one real_ocr excluded in 57.71s; ten new cases, Ruff/format/mypy pass.
- Fresh actual v4 remains learner-owned and unobserved; no inference success claimed. Original assets/profile/lock unchanged. T020 unchecked, T021 unapproved; independent understanding unassessed.


## 2026-10-20 — T020 actual v4 passed; learner review pending

- Learner reported 1 real_ocr passed in 10.52s. Mentor independently verified probe 561be268-4158-4327-a79d-6aae9fdb45df, exact INVOICE TEST 2048 / TOTAL USD 123.45, two raw polygons and complete artifact/code/lock/profile/asset/bitmap joins. Worker 10.253s, exit 0/reaped; READY SHA-256 24de2f28ddd6c42ad635d1c1338c4422b35634db6563816e00de88822c7fc773.
- Mentor viewed actual raw drawing: both red polygons enclose their full corresponding text without visible shift/clipping or extra regions. This is one raw 1200x400 straight-English bitmap under the recorded native-arm64-no-x86-avx-v1 startup policy. Canonical transforms/rotations/corpus behavior remain untested.
- Prior v1/v2/v3 failures retained; default native profile and T019 baseline unchanged. No code/test changes or redundant tests this checkpoint. Prior 928 deterministic passes and learner real pass are separate runs.
- Next: learner inspects inline image and exact text/boxes, then accepts/rejects T020 implementation review per working agreement. T020 unchecked, T021 unapproved. Guided execution and mentor validation do not establish independent conceptual understanding.


## 2026-10-20 — T020 accepted; T021 proposed only

- Learner explicitly replied Approve T020 after real v4 pass and inline text/polygon review. Close T020, preserving one actual straight-English compatibility result, 928 separate deterministic passes and all prior failures. Independent explanation/mastery remains unassessed.
- Drafted bounded T021 proposal: normalize EXIF once, compose invertible raw-to-display maps for every polygon vertex, explicit cardinal trials/selection with shared deadline and preserved regions. Proposed addition is a tracked geometry report plus independent six-case real audit; existing source/profile/corpus/receipts protected.
- T021 remains unapproved/unimplemented. No code, runtime, dependency, provider or test execution at this documentation-only closure/proposal checkpoint. Next: review/approve the T021 proposal in chat before implementation.

## 2026-10-20 — T021 approved and deterministic implementation verified

- Learner explicitly approved T021 including its geometry report addition. Mentor implemented only the approved standalone path: explicit encoded/rendered input state; EXIF once; ordered crop/scale/cardinal affine provenance; all-corner source/display alignment; retained raw regions; explicit selection; one absolute capped page deadline across trials.
- Independent tests preceded initial implementation (missing-helper collection failure). Final focused run: 60 passed / one real_ocr deselected. Owned disposable worker timeout/cancel/crash and fake audit artifacts are deterministic evidence. An earlier combined run had 137 passed and one sandbox-denied ps inspection; expectations unchanged.
- Final source-frozen regression with approved owned-process/socket permission: 988 passed / two real_ocr deselected in 60.08s. Ruff/format/mypy pass. Mentor execution under delegation; no actual SDK/model run, dependency change, acquisition, old runtime/corpus/audit mutation or routing work.
- Existing profile/assets/version metadata/lock verified read-only; new audit output absent. Next: learner runs the single opt-in six-case geometry audit command in docs/evaluation/extract-ocr-geometry.md and returns output, then inspects actual overlays. T021 unchecked, T022 unapproved. Host preparation is synchronous and cooperatively budget-checked; worker uses the remaining absolute deadline. Visual correctness and independent conceptual explanation remain unassessed.


## 2026-10-20 — T021 learner real audit passed; visual review pending

- Learner executed the single opt-in real test: 1 passed in 35.78s. Actual audit 929e5a65-7dc8-452b-841d-2849eec809ff retains all six cases with two exact text lines each; workers exited 0 and were reaped without termination. READY SHA-256 c73fbfe9ed9679583e5b763ab29b5f03a7fa72c6e1dd8910a3524e5107d81180.
- Mentor readback independently matched all 56 file hashes and typed source/page/bitmap/provider/configuration/code/lock records plus inverse/all-corner maps. Viewed all six display overlays and raw/mirrored-source drawings: no visible systematic displacement or clipping. No provider was rerun; no code or protected artifact changed.
- Actual scope is one synthetic layout transformed six ways with one explicit correction per page; real crop/scale and four-startup-per-page performance are unmeasured. Prior 988 synthetic passes remain separate. Independent explanation unassessed.
- Opened/queued the gallery through a new owned read-only loopback server at 127.0.0.1:54687 after permitted sandbox-bind retry. Next: learner inspects six cases and accepts/rejects visual/implementation review. T021 unchecked; T022 unapproved. Documentation-only checkpoint; no redundant test run.


## 2026-10-20 — T021 accepted; T022 proposal drafted

- Learner explicitly replied Approve T021 after the real six-case pass and gallery handoff. Accept visual/implementation review and close T021. Keep its 988 separate synthetic passes and actual 35.78s six-case result within the recorded one-layout scope. Immutable raw/selected/READY flags and all earlier artifacts remain unchanged.
- Drafted bounded T022 per-page routing proposal after inspecting current pipeline/supervision/preview contracts. Preserve native diagnostics and the native-only entry path; add an explicit routed entry sharing lifecycle logic. Proposed adapter-path addition carries the existing processing-lock descriptor into the OCR child. Native plus OCR share one page deadline; no automatic orientation winner or provider fallback.
- Documentation-only closure/proposal checkpoint: no source/test changes or redundant tests; no provider execution/acquisition, generation, migration or runtime mutation. T022 remains unapproved/unimplemented; learner meaningful mixed-page drill stays learner-owned unless delegated. Independent understanding remains unassessed.


## 2026-10-20 — T022 approved; implementation technically verified

- Learner explicitly approved T022 including the optional OCR lock-descriptor addition. Implemented pure native-policy decisions and exact OCR observation adaptation plus an explicit RoutedPipeline sharing existing lifecycle/publication. NativePipeline/default CLI/API stay native-only. Native diagnostics and all detector regions survive OCR selection; both methods share one capped absolute page deadline.
- Tests preceded implementation (missing-entry collection failure). Six early integration failures exposed forbidden observing-to-observing DB updates; retained protected triggers and used append-only artifacts/events plus one terminal page write instead. No old test or expectation changed.
- Final focused 43 passed / one real_ocr deselected in 25.62s. Final frozen-source regression 1032 passed / three real_ocr deselected in 80.24s; Ruff/format (43 files)/mypy (21 sources) pass. Owned fake-worker timeout/cancel/crash/overflow and parent-SIGKILL inherited ownership checks passed. A valid native proposal publishes through the new entry. Fixed OCR/drill artifacts are software evidence only.
- Mentor verification under delegation; no actual SDK run, acquisition, existing runtime migration or corpus/audit mutation. Read-only profile/six assets/version metadata/lock verified; meaningful var/t022-routing-drill-v1 absent.
- Next learner command is in docs/evidence/extract/T022.md: independently generate a mixed two-page technical PDF and new migrated runtime; run actual OCR and retain both page methods/overlays and downstream unclassifiable_document/no candidate. This routing check does not waive classification or establish extraction quality. Real run and learner review pending; T022 unchecked; T023 unapproved; understanding unassessed.

- Final boundary review added a failing 120-versus-60 timeout-report case. Corrected the reported native worker allowance while preserving the existing 60-second enforcement; new case passed in 0.74s. Final source-frozen suite now includes 44 new cases / 1032 total passing. The earlier 1031-pass full run and 43-pass focused run are superseded for final-code verification, not real-provider evidence.


## 2026-10-20 — T022 learner real mixed-page drill passed; review pending

- Learner supplied 1 passed in 25.04s. Actual document c447b320-3975-42de-88d5-a18ab7253881 / attempt fc4f4025-2462-48e9-9871-87e2b014d709 has native/observed then paddleocr/observed pages. OCR exactly reads SCANNED SECOND PAGE 022 and TOTAL USD 246.80. The technical document remains failed/unclassifiable_document with no candidate; the routing gate passed separately.
- Mentor verified all 27 saved file hashes and typed source/page/bitmap/provider/token/geometry/result joins, the current manifest and read-only immutable SQLite journal. Four workers exited 0 and were reaped without termination. OCR worker 22.016629s; actual page stages 0.600365s and 22.755295s. READY SHA-256 c1287fb1c69bcd895cab7077aab0cb1c61602b313fe4ff04786cc20a6c44addc; no artifacts/journal changed.
- Mentor viewed both actual overlays: six native word boxes and two OCR line boxes enclose their text without visible systematic shift/clipping. New owned read-only loopback gallery at 127.0.0.1:55685 is queued in the app. Learner now inspects/accepts or rejects T022 visual/implementation review; task stays unchecked and T023 unapproved.
- Documentation/readback only after learner execution: no provider rerun, source/test change, acquisition, migration, corpus rerun or redundant tests. Earlier 1032 deterministic passes remain separate. The default app stays native-only; one explicit routed technical fixture does not establish corpus quality or independent mastery.


## 2026-10-20 — T022 accepted; T023 proposed only

- Learner explicitly replied Approve T022 after the real drill and gallery handoff, accepting visual/implementation review. T022 is checked complete; immutable runtime review flags remain unchanged.
- Keep the 25.04s real routing pass separate from 44 new / 1,032 deterministic passes. Both pages were observed, but classification still failed with no candidate. No corpus gain, default app OCR integration or independent conceptual mastery is claimed.
- Drafted the bounded T023 saved-native-observation row-continuation proposal. Only mapping.py, a new focused test file and task/evidence/learning records are proposed. Implementation and checks await separate approval; no meaningful runtime, provider or corpus execution is proposed.


## 2026-10-20 — Approved T023 implemented; learner review pending

- Learner explicitly approved the bounded T023 proposal. Mentor implemented explicit two-page native row assembly and new independent saved-observation tests only. Rules v2 retains both pages' source anchors, recomputes columns per page, preserves identical items and rejects incomplete/contradictory joins without a partial proposal.
- Tests first exposed missing continuation behavior and several errors in new fixture assumptions; corrected new fixtures against existing contracts, never existing tests/expectations. Final focused 88 passed in 0.77s (42 new / 46 unchanged), full 1,074 passed / three real_ocr deselected in 91.32s. Ruff/format (44 files)/mypy (21 sources) pass under approved mentor delegation.
- Concrete readback joins Steel plus coated as one row over pages 1/2, with numeric evidence only from page 2. Missing closing marker yields unresolved_row_boundary and no proposal. Earlier 27 T022 artifact hashes/READY remain unchanged. No actual OCR/model execution, corpus run, runtime change or default-app selection change.
- Learner reviews docs/evidence/extract/T023.md and accepts/rejects implementation. T023 stays unchecked; T024 unapproved. Optional prediction offered, independent conceptual understanding unassessed.


## 2026-10-20 — T023 accepted; T024 audit-first proposal only

- Learner explicitly replied Approve T023 after commit 3172212 and its verification/review handoff. T023 implementation is accepted and checked complete. The 42 new / 1,074 total deterministic passes and static checks remain mentor verification; conceptual explanation remains unassessed.
- Prepared the first T024 checkpoint: assemble a hash-bound review pack from existing actual native/OCR/mixed audit records, nominate ten overlays with native/scanned/rotated/multi-page coverage, and collect fresh gate decisions without rewriting historical flags. No implementation or execution is authorized yet.
- Inspection confirms that RulesMapper rejects OCR observations, baseline.extract uses the native-only service, and line-level OCR header regions cannot supply invented word boxes. OCR mapping/baseline wiring requires a later concrete proposal after the overlay gate. No source/test/runtime/corpus changes or redundant tests in this closure turn.


## 2026-10-20 — T024 first checkpoint approved and technically verified

- Learner approved only the audit-first scope. Added one test/operator harness and the evidence review guide; no production or old-test changes. The nine initial helper-absence failures preceded implementation. A later command test exposed verbose stdout; fixed it without weakening existing tests.
- Mentor delegated checks: 29 focused cases passed in 4.25s; full 1,103 passed / three real_ocr deselected in 108.78s. Ruff/format (45 files)/mypy (21 production sources) pass. Disposable OCR responses are simulated; tests are software evidence.
- Read-only actual inventory verified original receipts/members, typed records/geometry and all 18 overlays, selecting ten primary entries. Historical native code matches exactly; original evidence and OCR geometry definitions remain compatible, with current full hashes bound to saved actual records. No SDK rerun or permanent collection was generated.
- Next learner command is in docs/evaluation/extract-evidence-audit.md. Assemble the fresh var/t024-evidence-review-v1 collection and return the concise receipt, then inspect each primary anchor for alignment. All decisions start unreviewed. T024 stays unchecked; later OCR mapping/corpus baseline scope is unapproved. Independent explanation remains unassessed.


## 2026-10-20 — Learner T024 collection assembled; visual gate pending

- Learner supplied the expected 18-overlay / ten-primary / 88-file receipt. Collection b984d7e2e56cdaae99ffed51cd591e5429c743890d0e1bcb238504da75031dfb; READY 1ecb0d35433de045aefb5296699b852d9dc7b3a4447bd7c908ff71ff209d8588.
- Mentor verified every collection hash, exact membership, 85 source-member byte matches, typed entries and receipt/template/provenance/history joins. Source packs/collection remain unchanged; no OCR rerun or redundant tests.
- Owned read-only gallery at 127.0.0.1:58380 is queued in the app. Learner inspects each of ten Primary original/overlay pairs: six native 100.00 anchors and four OCR TOTAL USD 246.80 anchors. All decisions remain unreviewed. T024 stays open; later mapping/baseline proposal and conceptual explanation remain pending.


## 2026-10-20 — T024 ten-overlay checkpoint accepted; baseline proposal only

- Learner asked how to inspect stacked originals/overlays, requested guidance for native-01 and ocr-cardinal-0, and asked why OCR encloses the whole TOTAL USD line. Mentor explained actual source-region granularity versus scalar text spans; no word boxes were invented.
- Learner then replied approve. Record guided aggregate acceptance of all ten primary overlays and first-checkpoint implementation. No independent per-entry narration or conceptual explanation was supplied.
- New separate var/t024-overlay-review-v1.json binds collection/READY/template and all ten exact accepted decisions; validator returns accepted. Review hash cb28ac8b0455536f3fe7843c32e99b8fc9c357d775b5cbed5cc431e6174d63d6. Original 88 collection hashes/flags remain unchanged.
- Drafted docs/evidence/extract/T024-baseline-proposal.md with necessary production/test files, explicit audit enforcement and unchanged 12/10 baseline accounting. It is unapproved/unimplemented. T024 stays open; no source/provider/runtime/corpus/label/scorer operation or redundant tests in this acceptance turn.


## 2026-10-20 — T024 audited rules tooling approved and verified

- Learner explicitly approved the baseline proposal. Mentor implemented the production review reader, explicit audited method/worker/pipeline and standalone batch/preparation path within named files. No protected adapter, old test, scorer, label, profile or dependency changes.
- Delegated mentor verification: 52 focused passed in 12.04s; full 1,155 passed / three real_ocr deselected in 112.97s; Ruff/49-file format/mypy22 pass. Missing-class/keyword and later malformed-attempt/alternate-lock tests exposed defects before correction. Simulated OCR/batch outcomes are software evidence.
- Production reader revalidated original actual audit/profile and authorization 31488a546382f8b9da28e6a8fc3d35de402ba5ed6f3c0f8c30e98f7688f2935f read-only. No actual OCR, corpus extraction, runtime migration, independent label read/preparation or scoring occurred.
- Next learner step: first extraction command in docs/evaluation/extract-rules-baseline.md; return receipt before independent preparation and unchanged dev/smoke scoring. Preserve all 12/10 cases and failures. T024 remains open; learner implementation/baseline review and independent explanation remain pending.


## 2026-10-20 — Learner audited batch observed; preparation next

- Learner batch 2d6cb631-337c-4eb0-95b8-dc78e2033f20 retains all twelve terminal predictions, all failed unclassifiable_document; no candidates or missing outcomes. Thirteen pages observed: ten native and three actual paddleocr. All 28 workers returned 0 and were reaped.
- Mentor read-only checks match pasted receipt, 61 run hashes, 143 artifact hashes, typed journal/prediction/inspection joins, thirteen routing records, three capture/bitmap/provider joins and twelve mapping failures. Original gate/configuration/scorer identities match. No source/test/provider/runtime/label operation or redundant tests during readback.
- Three prior no_usable_text cases now have OCR text but still fail classification. Field accuracy is not scored; native recognition remains unresolved. Next learner checkpoint is independent preparation into new var/t024-ocr-rules-evaluation-input-v1, then dev/smoke scoring. T024 and learner review remain open; independent explanation unassessed.


## 2026-10-20 — T024 independent preparation observed; scoring next

- Learner prepared twelve cases/ten smoke members. Mentor verified saved metadata/audit/scorer/source-run joins and byte-identical predictions. Dataset and twelve original/projected label digests match T019 metadata; independent dataset/label contents were not opened by mentor.
- READY 89ea12c075cf7c32c0e2ab64c1882efadc0275b0ec2cf89bd888658f34174d96; sixteen members plus READY. Both report directories are absent. Next learner action: separate dev and smoke eval commands; retain expected exit-1 reports with all cases. T024/review and independent explanation remain pending. No new tests or meaningful execution by mentor.


## 2026-10-20 — T024 dev/smoke scoring observed; review next

- Learner ran both eval commands: all 12/10 cases retained, 0/12 and 0/10 exact successes, both operation/scorer exits 1 and no error waivers. All cases fail unclassifiable_document. Field/status 0/192 and 0/160; row recall 0/24 and 0/20; row precision undefined; zero unsupported fills with no candidates.
- Mentor verified saved receipts, report/prediction/input-manifest hashes, typed case/prediction/version/source/attempt joins and full family/split membership without opening dataset/label contents. No source/test/provider/runtime mutation or redundant tests.
- OCR acquisition on three sources is measured, while downstream classification still blocks all cases. T024 awaits learner baseline/implementation review; no more commands needed. Full readiness and independent conceptual explanation remain unestablished.


## 2026-10-20 — T024 learner review accepted; task complete

- Learner explicitly approved T024 after the verified baseline summary. Closed the task checkbox and recorded implementation/baseline acceptance. All twelve/ten cases and zero exact successes remain preserved; OCR acquisition is measured and classification remains unresolved.
- Documentation-only closure; no source/test/provider/runtime/artifact changes or redundant tests. Independent conceptual explanation remains unassessed. Next task is T025 mapping units/schema, requiring a separate bounded proposal and approval.


## 2026-10-20 — T025 concrete proposal prepared

- Learner replied approve after T024 closure/next-task identification. Mentor prepared docs/evidence/extract/T025.md with requirements, explicit host declarations/complete coverage, compact span/status schemas, same-universe repair templates, alternatives, allowed/protected files, verification and learning checkpoint.
- Necessary prompts/*.jinja package-data entry is named explicitly alongside the task-listed files. Both requirements-quality checklists remain reviewed (16/16 and 32/32); prerequisites resolve the active feature and no extension hooks exist.
- Concrete-scope review precedes source changes. No source/test edit, provider call, dependency operation, runtime migration, dataset/label access or redundant tests. T025 stays unchecked; no model readiness or mastery claim.


## 2026-10-20 — T025 approved and technically verified

- Learner explicitly approved the concrete scope. Mentor implemented pure frozen coverage/declarations, compact span/status/role parsing and source-bound initial/repair rendering; prompt package data is included. Existing grammar/tests/contracts/pipeline/adapters and actual baseline artifacts are unchanged.
- Mentor delegated checks: 74 focused passed in 0.38s; full 1,229 passed / three real_ocr deselected in 115.18s; Ruff/format51/mypy23 pass. New red tests exposed cross-group citation, counting-identity diagnostics, mutable unit ID and failed-budget acceptance paths; fixed within scope.
- Cached offline wheel/sdist build and resource-byte comparisons pass. Isolated wheel import renders both prompts with the same unit under simulated counts and existing dependencies. No fresh install, real tokenization/model/OCR, acquisition, meaningful runtime migration or corpus evaluation.
- T025 remains open for learner implementation review; no further terminal command needed. A repair reuses its frozen universe. T024 classification gap remains; T026 model transport/counting requires separate approval. Independent conceptual explanation unassessed.


## 2026-10-20 — T025 learner implementation review accepted

- Learner explicitly approved the verified T025 implementation. Task marked complete; frozen source units, compact span/status schemas and prompt resources remain as verified.
- Documentation-only closure; no source/test/provider/runtime change or redundant checks. Real model/tokenizer compatibility and transport remain T026, requiring a separate bounded proposal/approval. T024 classification gap and independent conceptual explanation remain unresolved.


## 2026-10-20 — T026 concrete proposal prepared

- Learner selected the next proposal after T025 closure. Mentor drafted docs/evidence/extract/T026.md: fixed loopback transport, model/tokenizer/template identity, complete raw wrapped-prompt counting, finite deadline/byte/cancellation protocol and at most eight serial actual probe calls under the existing budgets.
- Read-only inventory: four declared tokenizer assets match frozen hashes; tokenizers is absent here. Official API/PyPI sources checked; metadata lists the pinned ARM64 wheel. No local service contact, inference, install, dependency/source/test change or redundant tests.
- Explicit proposal includes optional tokenizer dependency and real_model exclusion, learner-generated lock/diff/sync and real probes. A new lock makes the old live T024 gate stale; retain its historical audit/baseline and strict gate. Concrete-scope review precedes implementation. Independent conceptual explanation unassessed.

## 2026-10-21 — T026 approved; standalone tooling technically verified

- Learner explicitly approved the concrete T026 scope. Mentor implemented fixed loopback transport,
  lazy local tokenizer/wrapper counting, owned-helper deadlines/cancellation and the finite synthetic
  compatibility harness. Optional model-ollama and real_model declarations are added; application
  mapping/publication, protected schemas/prompts/profiles and prior evaluation artifacts remain intact.
- Delegated mentor verification: 66 new focused tests; 1,295 total passed / four real-provider tests
  deselected in 112.20s; Ruff/format (54 files)/strict mypy (24 sources) pass. Owned fake HTTP/server
  cancellation and TERM-resistant helper reaping are verified. Simulated responses/counters are
  software contract evidence, not model compatibility. Initial automatic review required explicit
  real-provider exclusions; the safe explicit command was approved and passed.
- uv.lock is unchanged at 45a3dd91fa2c5791c55c8433be92d18d1a9938f1e041483b8d35bfafded8e343.
  No actual model/tokenizer, install, service operation, runtime migration or corpus evaluation ran.
- Exact next learner step: from this repository, `uv lock --python 3.12 --no-python-downloads --no-build`.
  Mentor reviews the genuine diff before sync/import/metadata inspection and finite real probes.
  A new lock stales the old strict T024 live gate; historical audit/baseline meaning is preserved.
  T026 remains unchecked pending those observations and learner review; T027 unapproved. Learning
  checkpoint is documented, but independent explanation/mastery remains unassessed.


## 2026-10-21 — T026 learner lock generated and reviewed

- Learner resolved 89 packages in 1.72s, adding tokenizers 0.23.3 and httpx2-jsfetch 1.0. Mentor
  genuine diff/readback verified no existing pin/removal/retained artifact changes; common-package
  active dependency edges are unchanged on Python 3.12/darwin/arm64. jsfetch is Emscripten-only;
  compatible tokenizer wheel/hash matches prior official metadata.
- Reviewed new lock c041113db29de99789205b725cf5e693a5caff599dbb28276aea4018daea1401 deliberately
  stales the old strict T024 live gate. Historical audit and negative baseline bytes are preserved.
- No sync, actual tokenizer import, model request, source/test change or redundant tests. Next is
  learner explicit-extra sync, then import/version, metadata inspection, actual probes and review.
  T026 remains open; independent explanation remains unassessed.


## 2026-10-21 — T026 learner sync succeeded; import next

- Learner sync installed tokenizers 0.23.3 and rebuilt the editable project; 89 resolved, one
  replaced and two installed. Mentor metadata-only readback matches the reviewed lock for project,
  tokenizer, OCR trio, HTTPX, Jinja2 and huggingface-hub; editable URL is this repo. Lock unchanged.
- No native tokenizer import or model request yet. Next learner step: import tokenizers and print
  0.23.3. Identity inspection, finite actual probes, learner review and independent explanation
  remain pending; T026 open. No source/test change or redundant regression run.


## 2026-10-21 — T026 learner native import passed

- Learner output: `tokenizers: 0.23.3 import OK`. Native import is observed through learner
  execution; frozen-asset loading/counting and local model identity are not yet measured.
- Next learner step is the standalone metadata-only inspect command with the model profile.
  No mentor native import/model request, source/test change or redundant tests. Finite actual
  probes, final learner review and independent explanation remain pending; T026 open.


## 2026-10-21 — T026 learner identity inspection matched

- Learner inspect returned the declared runtime 0.40.3 and model tag/digest, counting/wrapper
  identities and backend_extra_tokens=0; no generation events; helper returned 0 and was reaped
  in 1.37s. Readiness remains unverified. Full hashes/receipt are recorded in T026.md.
- Mentor reverified four declared asset hashes and independently recomputed counting/wrapper
  identities without loading the native tokenizer or contacting the provider. Profile/lock match.
- Fresh var/t026-real-model-probe-v1 output path checked: absent, parent exists. Next learner step
  is the finite real_model test, at most eight synthetic generation requests. Actual count/schema/
  termination/repair/cancellation measurements and final review remain pending; T026 open.
  No source/test change or redundant test run; independent explanation remains unassessed.


## 2026-10-21 — T026 actual v1 failed; diagnosis and bounded follow-up proposal

- Learner test failed model_incompatible in 19.26s. Mentor verified all saved hashes, current
  identities, units/requests/wire and strict responses. Actual local boundaries passed 2000/2001
  evidence and 4096/4097 full repair context; input counts matched on all four generation calls.
- Three calibration transport/count/shape checks passed; header then failed independent literals:
  Vendor: ACME [5:10] selects r: AC instead of ACME [8:12]. Other header offsets are wrong too.
  All six helpers returned 0/reaped. The four remaining probes were not executed. V1 is preserved.
- No retry, source/test/prompt/expectation/profile/budget change, provider call or acquisition by
  mentor. T026 remains open/incompatible; T027 must not proceed. Optional hypothesis checkpoint
  was offered; no independent explanation observed at this checkpoint.
- Concrete new offset-prompt experiment is drafted in T026.md: separate versioned example-bearing
  templates, explicit standalone revision, unchanged v1/default/model/schema/fixtures/budgets,
  deterministic checks then one fresh finite learner probe. Protected T025 prompt/contract changes
  require explicit approval of this extension; no implementation has begun.


## 2026-10-21 — Approved T026 offset-prompt experiment tooling verified

- Learner replied Approve T026 after the concrete offset-prompt extension. Mentor added separate
  ASCII/Unicode-example templates, allowlisted explicit revision selection through preparation/
  helper/boundaries/repair, template-bound calls and revision-bound compatibility-v2 records.
  Default/original v1 bytes and failed v1 artifacts remain unchanged; model/schema/fixture/limits,
  profile/lock and application wiring are unchanged. No inference or native tokenizer load ran.
- Delegated checks: 15 new cases; 155 focused passed in 7.06s; 1,310 full deterministic passed /
  four real-provider tests deselected in 111.69s; Ruff/format54/strict mypy24 pass. Existing T025
  tests were not edited. V1 READY/all nine member hashes and original template hashes preserved.
- Next learner command selects EXTRACT_MODEL_PROMPT_REVISION=offsets-v2 and fresh v2 output for
  one finite real_model probe. Actual revised compatibility/readback and learner review remain
  pending; T026 open, T027 unapproved and conceptual explanation unassessed.


## 2026-10-21 — Actual offsets-v2 failed; quote-anchor extension proposed only

- Learner test failed invalid_evidence in 12.65s. Mentor seven-member/wire/hash/current-identity
  readback verifies the same frozen units as v1. Actual local bounds passed 2000/2001 evidence
  and 4096/4097 full context; local/backend counts matched 922/928 and both outputs stopped normally.
- Second response invented s0/s1/s2/s3 instead of supplied e0/e1/e2/e3; strict parsing reproduces
  invalid_evidence. First calibration response also still selects wrong header text. Four helpers
  returned 0/reaped. Six later probes were not run; no actual improvement/readiness is established.
- No code/test/prompt/expectation change, provider retry or redundant tests. Preserve both runs;
  T026 open/incompatible, T027 not authorized. Optional hypothesis checkpoint offered; explanation
  remains unassessed.
- Concrete quotes-v3 extension drafted in T026.md: dynamic allowed-handle enum, literal quote,
  unique exact host anchoring, preserved raw output/host result, unchanged semantic gates and finite
  limits. Requires explicit design/implementation approval before protected contract changes.


## 2026-10-21 — Quote-anchor design/implementation approved and verified

- Learner approved the named T026 quote-anchor experiment. Mentor amended plan/research/data-model/
  interfaces first, then added strict quotes-v3/raw schemas, complete handle enums and unique exact
  host anchoring feeding the unchanged original span parser. Raw response and host proposal stay
  separate and hash-bound; readback recomputes anchors. V1 remains default; old templates and both
  real failed runs are unchanged. No dependency/model/profile/fixture/limit/app wiring changes.
- 49 new cases (38 anchoring, 11 transport); 204 focused passed in 9.11s; 1,359 full deterministic
  passed / four real-provider exclusions in 114.85s; Ruff/format55/strict mypy24 pass. No native
  tokenizer load or model request ran under mentor checks. Matching a wrong field still fails
  independent semantics; exact location is not semantic certification.
- Next learner command selects quotes-v3 and fresh var/t026-real-model-probe-v3 for one finite
  actual probe. Counts/enum/quote/field/repair/cancel measurements, readback and final review remain
  pending. T026 open, T027 unapproved, independent explanation unassessed.


## 2026-10-21 — Actual quotes-v3 passed header; table boundary failed

- Learner test failed model_incompatible in 23.76s. Mentor verifies ten member/wire/current-identity
  hashes, same frozen units, all source anchors and matching input counts 810/816/822/810/777.
  Actual bounds pass; seven helpers returned 0/reaped. Three calibration checks and independent
  header literals/handles now pass. No general field-accuracy claim follows from one header.
- Both rows/quantities/prices/totals are preserved, but table description quotes Bolt 2 instead
  of Bolt. Unique anchoring succeeds; independent semantic literals fail. The source is bare text
  without column headings, a limitation in mentor probe design. Expected values/failure remain
  unchanged. Totals/repair/cancellation were not run; full compatibility still fails.
- No source/test/prompt/expectation change, provider retry or redundant tests. All three runs
  preserved; T026 open, T027 not authorized and conceptual explanation unassessed.
- Separately scoped labelled-table control proposed only: new explicit source variant with printed
  labels, same quote contract/model/expectations/limits and one finite learner probe after approval.


## 2026-10-21 — T026 labelled-table control approved and implemented

- Learner explicitly approved the named source control. Mentor added only the fixed labelled table
  variant, default-preserving selection, versioned source manifest and expected-source readback.
- Fourteen new deterministic cases preserve original units and literals, reject revision/proof
  mismatches, count the longer source and reject overinclusive descriptions without retries.
- Actual labelled measurement remains learner-run and pending. Earlier three failed runs are
  retained; no general readiness or independent mastery claim, T026 open and T027 unapproved.

- Mentor final verification: 218 focused / 1,373 total passes, four real-provider exclusions in
  120.74s; Ruff/format55/mypy24 pass. Earlier READY/member hashes and protected files unchanged.
  Fresh v4-labelled path absent; no actual provider/tokenizer call by mentor. One learner run next.


## 2026-10-21 — T026 learner labelled control passed

- Learner reported 1 passed in 33.67s. Mentor read-only verification accepts all 15 members,
  current identities, regenerated fixed units, raw anchors and unchanged exact literals.
- Both labelled rows now return Bolt / 2 / 3.00 / 6.00. Header/totals, seeded syntax repair,
  seven matching input counts and local evidence/context limits pass. Eight generation requests;
  ten helpers reaped including cancellation -15. Backend compute stop remains unconfirmed.
- Earlier three failures preserved. This labelled receipt is rejected for unlabelled-v1; corpus
  quality and independent explanation remain unassessed. No source/test changes or redundant tests.
  T026 remains unchecked pending final learner review; T027 remains unapproved.


## 2026-10-21 — T026 final review accepted; task complete

- Learner explicitly replied Approve T026 after the verified labelled actual result and limitations.
  Marked T026 complete; no T027 implementation is authorized.
- Accepted evidence: 1,373 mentor deterministic passes/static checks, learner actual pass in 33.67s,
  mentor read-only proof/value/process verification. Labelled-only scope, unlabelled failure,
  all prior runs and unknown backend compute stop remain explicit.
- Documentation-only closure; no source/test/environment/provider changes or redundant checks.
  Independent conceptual explanation and corpus accuracy remain unassessed.


## 2026-10-21 — T027 approved and implemented; verification in progress

- Learner approved the next separate mapping/shape-repair/merge task. Mentor recorded bounded scope
  before edits and added only the explicit saved-observation stage, trusted merge and new tests.
- Same frozen units/schema/model and shared remaining deadline bound the optional second call.
  Valid wrong source selections stay measurable; coverage/evidence failures are not schema repair.
- Original native/public paths, templates/contracts/lock/profiles, fixtures/scorer/evaluation and
  all actual provider evidence are protected. All new verification is simulated/disposable.
- Full regression is running. T027 stays unchecked until verified evidence and final learner review;
  T028 and later work unapproved. Optional repair-eligibility checkpoint offered; independent
  explanation unassessed. Real fixed-observation evaluation and deeper lifecycle drills remain later.

- Final mentor verification: 32 new cases; 1,405 total deterministic passes, four real-provider
  exclusions in 132.35s; Ruff/format56/mypy24 pass. Focused 249-pass/one OS permission failure was
  followed by an unchanged isolated helper rerun (1 passed in 0.95s) and passing full regression.
- All four actual T026 proofs/member hashes unchanged; read-only current proof verification passes.
  No actual provider mapping or corpus operation occurred. Final learner review is next, with
  parent-death helper ownership and real evaluation limits explicit; T027 remains unchecked.


## 2026-10-21 — T027 final learner review accepted; task complete

- Learner explicitly replied Approve T027 after the implementation and limits were presented.
  T027 is complete on the existing 32 new / 1,405 total deterministic passes and static evidence.
- Real corpus mapping, parent-death helper cleanup/lock inheritance, automatic declaration planning
  and independent explanation remain unverified. Prior failures and actual proofs stay intact.
- Documentation-only closure; no source/test/provider/environment change or redundant test run.
  T028 uncertainty normalization is next and requires its own approval.


## 2026-10-21 — T028 approved; fixed-source uncertainty hardening implemented

- Learner approved the next named task. Mentor recorded its allowed/protected scope before edits
  and added fixed-source resolver/span uncertainty tests independent of providers or labels.
- Initial 36 passes / seven failures reproduced a supplied currency-context assertion accepting
  values/provenance inconsistent with trusted source normalization. A ten-line source check fixes
  this while preserving explicit unresolved contexts and existing output grammar/scales.
- Focused 113 normalization / 32 T027 integration checks pass; Ruff/format57/mypy24 pass. Full
  regression is running. No real provider/tokenizer, corpus/runtime or environment operation.
- T028 stays unchecked pending verification and final review. T029 and later work unapproved;
  optional tokenless-evidence checkpoint offered, independent explanation unassessed.

- Final mentor checks: 113 normalization and 32 model-mapping passes; broad run 1,447 passed and
  four real-provider exclusions with one unchanged helper killpg OS PermissionError in 136.72s.
  Unchanged isolated cleanup rerun passed. These are 1,448 passing observations across runs;
  no single green full run is claimed. Ruff/format57/mypy24 pass.
- All actual model proofs/member hashes and 75 protected tracked paths remain unchanged. No source
  other than the approved ten-line normalization fix changed. Final learner review next; T028
  remains unchecked. Actual corpus quality and independent conceptual explanation remain unassessed.


## 2026-10-21 — T028 final learner review accepted; task complete

- Learner explicitly replied Approve T028 after the implementation and verification limits were
  presented. T028 is complete on its fixed-source evidence and narrow normalization fix.
- Keep the broad-run cleanup PermissionError and isolated 0.88s pass separate; no single green
  full run or actual corpus accuracy is claimed. Independent explanation remains unassessed.
- Documentation-only closure; no source/test/provider/runtime change or redundant checks.
  T029 fixed-observation model evaluation is next and requires separate scope/approval.


## 2026-10-21 — T029 evaluation approved; prerequisite gap measured

- Learner approved the next named fixed-observation evaluation task. Mentor verified all 61 T024
  members and typed twelve-case/thirteen-page coverage read-only: boundary-v1 rejects every case,
  no model calls and actual model behavior unmeasured. No labels or runtime writes.
- Added read-only preflight and explicitly scripted uncertainty/semantic-error controls plus an
  operator guide. 16 new / 161 relevant checks pass; final new-test rerun16 and Ruff/format58/mypy24
  pass. Existing production/old tests unchanged; four actual model proofs and baseline hashes match.
- T029 stays unchecked. Drafted a concrete opt-in boundary association/source-only declaration
  prerequisite proposal for a separate scope decision before protected production edits. Meaningful
  inference/preparation remains learner-run unless delegated. Optional diagnosis checkpoint offered;
  independent explanation unassessed. No later task or full corpus quality claim.


## 2026-10-21 — T029 prerequisite extension approved and verified

- Learner approved the concrete extension as Approve T029, then continue. Mentor amended design
  before opt-in same-line boundary policy, manifest/declaration binding and source-only plan/catalog/
  runner tooling. Default v1 and old baseline/proofs/contracts/labels remain preserved.
- 47 added cases; 181 relevant unit and 28 acceptance passes. Full suite: 1,511 passed, four real
  providers deselected in149.36s; Ruff/format61/mypy25 pass. Current read-only labelled proof passes;
  all57 source-linked artifact references and four proof/baseline member sets verified.
- Actual v2 replay still rejects all12. Mentor corrected the original directional assumption:
  source labels sit above values and the heading is elsewhere. Optional explicit vertical-v3
  addendum and async learner choice recorded; no v3 implementation. Source catalog command ready
  for learner execution, then mentor can draft source-only groups for review. No meaningful
  permanent preparation/provider run, real model quality, task completion or independent mastery.


## 2026-10-21 — Learner source catalog verified; source-group draft authored

- Learner catalog receipt matches disk; all46 members and twelve snapshots/thirteen pages match
  frozen sources and expected config/code identities. Zero model requests; review unobserved.
- Mentor inspected all source text/geometry and three representative saved images, then drafted
  explicit ordered source groups in a new editable file. Pure validation:39 units,24 row groups,
  472 primary regions exactly once and78 column context tokens. No expected answers or labels.
- Catalog remains unchanged. Both boundary-v1/v2 still reject12; vertical-v3 choice pending. No
  frozen preparation, runtime/provider/scorer work or redundant tests. T029 and understanding open.


## 2026-10-21 — Vertical-v3 correction approved and implemented

- Learner approved the explicit addendum as Approve T029. Mentor amended design and added opt-in
  v3; v1/v2 remain intact. Require unique page heading and isolated immediate vertical association
  using existing grammar/gap/alignment; ambiguity and bundle checks remain.
- Sixteen new boundary cases and one manifest parameter pass;152 focused cases and static checks
  pass. Full regression running. Actual source replay makes9/12 eligible with zero model calls.
  Three OCR cases stay ambiguous; no label/grammar/tolerance change to force acceptance.
- New editable draft changes only policy to v3; all39 units/24 row groups/472 regions/78 context
  tokens retained. Learner permanent preparation and guided group review are next. T029 remains
  open; actual quality and independent explanation unassessed.

- V3 final regression:1,527 passed/four real-provider exclusions, one unchanged helper killpg
  PermissionError in146.44s. Exact unchanged rerun passed in2.97s. Preserve both outcomes;1,528
  passing observations across runs is not one green full run. Static61/25 passes remain. All
  four model proof packs, T024 baseline and learner catalog remain unchanged; current labelled
  compatibility checks pass read-only. Learner prepared-source review is next; T029 stays open.


## 2026-10-21 — Learner prepared review pack verified and opened

- Learner prepare receipt matches all46 saved members, exact v3 plan/config, twelve source
  snapshots and recomputed preflight. Nine eligible, three OCR failures and zero model calls.
- Mentor opened unchanged index on a finite loopback preview and focused first native row.
  Guided review compares source row words/numbers with shared table-group labels; dev-009
  has one row per page and no footer-as-item. Source-group learner acceptance remains pending.
- No source/test change or repeated checks, no pack edits or runtime/provider/evaluation command.
  T029 open, actual model quality and independent explanation unassessed.


## 2026-10-21 — Source-group inspection delegated and completed

- Learner asked the mentor to check and move on. Mentor reviewed all13 saved page images against
  all24 printed item groups and header/totals/footer coverage; accepted the unchanged source plan.
- Decision binds prepared READY cb6c567e0a9eaca9872a02d78b7a7a7d32d4c994d4b123677f24be3a2d9780ee
  and canonical plan81ce8f782b02574d6264f739452069eedca3e708251968ae16967b4401cf4d11;46 hashes reverified.
- Mentor review under explicit delegation closes this checkpoint. Three OCR boundary failures and
  all12 cases remain; no model calls or accuracy result. Learner real-run command is ready in the
  guide. T029 remains open and independent explanation unassessed.


## 2026-10-21 — Learner real model batch observed and verified

- Real-adapter batch completed with12 predictions/12 intended cases and no missing outcome.
  Mentor verified41 run members/136 runtime artifacts/12 typed-journal joins/13 unchanged rebound
  pages. Original prepared/source/model-proof packs and lock remain unchanged.
- Seven proposals published; two eligible cases fail (missing-tax evidence and extra context
  rows); three OCR boundary failures never invoke the model. All26 calls are initial and their
  retained generation helpers are reaped. No repair or mentor provider invocation.
- Source inspection retains vendor errors in all seven proposals, shortened negative-row
  descriptions and inconsistent comma-decimal uncertainty. Zero tax/null ambiguous date/printed
  999 total/negative values stay observable. Quality unscored; T029 awaits final learner review.


## 2026-10-21 — Final learner review accepted; T029 complete

- Learner replied Approve T029 after the verified real outcomes and semantic limitations were
  presented. Marked T029 complete without changing any proposal, failure, score or runtime.
- Seven proposals/two model failures/three boundary failures and26 initial calls remain retained;
  quality unscored, independent explanation unassessed. Earlier full-run cleanup permission
  failure remains separate from its isolated pass.
- Prepared the next bounded T030 deadline/owned-worker-cleanup proposal after read-only code
  inspection. T030 remains unapproved; no implementation or fault drill executed.


## 2026-10-21 — T030 approved; lifecycle gaps reproduced and fixed

- Learner approved the committed scope. Mentor added21 controlled cases in a new test file,
  then changed only worker/pipeline source. Corrected two invalid new harness inputs without
  changing old expectations or profile constraints.
- Owned groups are checked after leader exit; resistant descendants are killed and cleanup
  uncertainty stays explicit. Commit-time cancellation rolls back candidate publication; model
  timeout/deadline metadata survives journal exception wrapping. Expiry no longer hides failed
  cleanup. Shared orientation and remaining page/model budgets already passed new checks.
- 118 focused/lifecycle passes; one real_ocr deselected. Ruff/format62/mypy25 pass. Broad
  deterministic regression running. Historical T024/T029/proofs and protected tracked paths
  remain unchanged; no real OCR/model, corpus or runtime work. T030 review/understanding open.


## 2026-10-21 — T030 final checks recorded; implementation review ready

- Broad deterministic run:1,548 passed/four real-provider exclusions plus the unchanged model-
  helper killpg PermissionError in158.15s. Exact unchanged isolated rerun passed in0.49s;1,549
  passing observations across runs are not a single green suite. All21 new cases passed.
- All118 focused passes and Ruff/format62/mypy25 remain valid on final code. Post-hook inspection
  found no extensions.yml. No adapters, old tests, labels, scorer, profiles, lock, corpus or
  frozen actual outputs were changed; no provider calls or meaningful runtime drill.
- T030 awaits final learner review with the broad-run limitation preserved. No extra terminal
  command is required for delegated verification; independent explanation remains unassessed.


## 2026-10-21 — T030 final learner review accepted

- Learner replied Approve T030' after implementation and verification findings were presented.
  Closed T030; retained its full-run PermissionError and exact isolated pass without claiming
  one green suite. No source/test/runtime changes or redundant verification at closure.
- Twenty-one new/118 focused passes and static checks remain mentor verification under
  delegation. Independent explanation and remote-compute/abrupt-parent-death guarantees remain
  unassessed. Drafted the concrete T031 ownership/retry/publication-crash scope, including the
  known model-helper descriptor gap and fresh proof implications. T031 remains unapproved.


## 2026-10-21 — T031 approved; ownership extension implemented and focused checks pass

- Learner approved the concrete scope including model-helper adapter addition. Design/interface
  amended first;18 new cases written before source fixes. One strict JSON decoding issue in
  the new supervisor harness was corrected without changing product constraints/old tests.
- Added trusted optional descriptor validation/inheritance and initial/repair forwarding in
  worker/pipeline/ollama only. Existing storage/artifact/retry behavior passed crash controls.
- New18 passes15.79s;207 focused passes59.07s; Ruff/format63/mypy25 pass. Full run pending.
  Historical packs/old tests/contracts/prompts/profiles/lock unchanged. Old actual proof now
  rejects current adapter hash as required; no new model/tokenizer/OCR call by mentor.
- Learner interruption drill, fresh actual labelled proof and final T031 review remain pending.
  Independent explanation unassessed; T032 and later work unapproved.


## 2026-10-21 — T031 deterministic verification complete; learner steps ready

- Full deterministic suite:1,567 passed/four real-provider exclusions in177.79s.207 focused
  cases and Ruff/format63/mypy25 pass. Current helper pass does not erase historical OS errors.
- Supplied two exact learner-run blocks in T031 evidence: seven controlled parent-death/crash
  cases with fresh disposable roots, then a fresh actual labelled-v2/quotes-v3 model proof at
  var/t031-real-model-probe-v1-labelled. That output path is new; commands not yet executed.
- Current model readiness remains unverified after adapter bytes changed. Historical proofs,
  source outputs and lock remain untouched. T031 stays open for learner results/readback/final
  review; no actual provider or corpus operation by mentor. Understanding unassessed.


## 2026-10-21 — T031 learner executions and saved verification complete

- Learner ran seven selected ownership/publication controls:7 passed/11 deselected14.08s; then
  fresh actual labelled model compatibility:1 passed35.98s. Mentor read-only pytest-293 inspection
  verifies three ownership journals, four linked retries,77 artifact hashes and seven healthy DBs.
- Fresh READY5594f2cf6100ad710f2f2d791407fb9faf4f1ec1f9bb0950f012ed80c9a05f65 verifies all15
  members/eight outcomes/current adapter with unchanged model/profile. Labelled diagnostic
  compatibility only; T029 corpus issues persist. No provider called by mentor during readback.
- T031 awaits final learner implementation review only; independent explanation unassessed.
  No next-task implementation or additional learner commands for this checkpoint.


## 2026-10-21 — T031 complete; T032 proposed

- Learner explicitly accepted final implementation review as Approve T031. Closed the checkbox
  after observed learner commands and mentor saved readback. No additional checks or source edits.
- Local inherited ownership, crash-state preservation and linked retries are tested within the
  controlled scope. Actual compatibility remains bounded to the labelled diagnostic; corpus
  errors and unknown backend compute-stop persist. Independent explanation is unassessed.
- Next exact step: review the T032 inert-content/local-browser proposal in its evidence record.
  T032 remains unapproved; no implementation or meaningful browser drill has begun.


## 2026-10-21 — T032 approved and implemented; learner browser checkpoint pending

- Learner approved T032 and requested remaining work. Count:31 closed/nine open Extract tasks
  including T032; task count is not effort. Evaluation/corpus semantic issues remain uncertain.
- Added50 controlled security cases and new synthetic finite browser support. Fixed a reproduced
  Start/Retry failure focus loss in document.html/workbench.js only.63 focused tests and static
 64-file format/25-source mypy/JS checks pass. API guards required no production change.
- Mentor inspected literal hostile source text, keyboard error focus/Tab/Refresh and retained
  Incomplete state;19 artifacts and original two journal attempts verify. This is simulated
  failure/native-source browser evidence, not real OCR/model quality or learner acceptance.
- New harness layout/race/path failures and old sandbox-denied tests remain recorded in T032.md.
  Final full regression and learner keyboard/visual/final review pending; T033 onward unapproved.


## 2026-10-21 — T032 final deterministic regression green; learner browser handoff

- Final full run1,617 passed/four real-provider exclusions186.02s on unchanged final source/tests.
 63 focused/static64/25/JS checks pass. Prior sandbox and new-harness failures remain recorded.
- Left the finite synthetic v3 incomplete view open. Learner checks literal source text, keyboard
  Retry failure focus, retained Incomplete/page2 diagnostics, Tab continuation and explicit Refresh.
  Exact links/expected behavior are in T032 evidence; no terminal rerun is required.
- T032 remains unchecked for learner visual/keyboard/final review.31/40 closed/nine tasks remain
  including T032; T033 onward unapproved. Independent explanation remains unassessed.


## 2026-10-21 — T032 delegated final review complete

- Learner said Approve you verify, move on. Mentor repeated the meaningful browser review under
  explicit delegation: Tab/Enter Retry, focused safe alert, Tab continuation, Refresh/no replay,
  retained Incomplete and literal source markup/URL. No further learner command is needed.
- Saved readback verifies the original two attempts/one candidate/19 artifact hashes and exactly
  four manual failed POSTs with no canary. Delegated receipt recorded; owned server/tab cleaned up.
  Closed T032 without source/test changes or redundant regression. Understanding unassessed.
-32/40 Extract tasks closed; eight remain. Next exact step: review bounded T033 CLI exit/capability
  proposal. No T033 implementation or provider/corpus operation is authorized yet.


## 2026-10-21 — T033 approved and implemented; final regression pending

- Added32 controlled CLI cases and a15-command saved synthetic outcome drill. Four red preflight
  cases reproduced runtime opening before missing-native/unsupported-model rejection. cli.py now
  returns3/provider_unavailable before runtime access; stale serve help also corrected.
-32 new passes21.20s;87 focused passes30.07s; Ruff/format65/mypy25 pass. Final full regression
  pending. Actual controlled SIGINT retains an interrupted attempt and reaped inert owned worker.
- Meaningful saved-drill execution/readback/final review remains learner-owned unless delegated.
  New var/t033-cli-outcomes-v1 path confirmed absent. No OCR/model/corpus or existing runtime
  operation; later tasks unapproved. Independent explanation remains unassessed.


## 2026-10-21 — T033 final checks pass; meaningful command handed off

- Full deterministic regression1,649 passed/four real-provider exclusions207.87s, plus87 focused
  and static65/25 checks. No final code/support edits afterward. Mentor read-only temporary pack
  verification confirms35 members/all15 exits/current hashes and three retained attempt states.
- Supplied one learner Terminal block for --drill at new var/t033-cli-outcomes-v1. It runs finite
  genuine CLI commands on a new synthetic runtime, with an intentional owned-helper SIGINT.
  This permanent execution is not yet observed; no provider acquisition or real OCR/model call.
- T033 unchecked for meaningful execution/readback/final review. Later tasks unapproved;
  independent explanation remains unassessed. No additional deterministic checks are needed now.


## 2026-10-21 — T033 learner meaningful execution and readback verified

- Learner supplied the15-case all_expected_exits=true summary. Mentor read-only verification of
  permanent var/t033-cli-outcomes-v1 confirms35 members/current code-support-lock identities,
 21 artifact hashes, three typed succeeded/failed/interrupted attempts and one proposal candidate.
- Same failed attempt has processing exit1 and successful inspection exit0; page2 remains failed
  and no candidate is invented. Cancelled owned helper receipt is terminated/reaped. Original
  inputs and saved journal/artifact joins verify; SQLite integrity/foreign keys pass.
- T033 now awaits only final learner implementation review. No further Terminal command or
  redundant regression; T034 onward unapproved. Guided execution observed, explanation unassessed.


## 2026-10-21 — T033 complete; T034 proposed

- Learner accepted final implementation review as Approve T033. Closed after observed15-case
  execution and saved verification; no extra Terminal step, source change or redundant regression.
- CLI prerequisites, exit distinctions and retained cancellation are verified within the stated
  synthetic/native scope. Corpus quality and independent conceptual explanation remain unassessed.
-33/40 Extract tasks closed; seven remain. Next exact step: review T034 reporting/comparison
  proposal, preserving frozen scorer v1. No T034 implementation or real corpus scoring has begun.


## 2026-10-22 — T034 approved and additive reporting implemented

-39 new reporting controls and47 unchanged scorer controls pass (86 in12.56s); static66/25 checks
  pass. All30 original scorer definitions/constants are AST-identical. New CLI drill support saves
  nine genuine commands using fabricated inputs, complete mixed-state denominators and unknowns.
- Broader focused run171 passes plus known sandbox socket failure and the protected old wrong-value
  exit0 expectation. Approved exit1 behavior is retained; one-assertion scope approval requested.
  Full regression excludes that test pending decision. Permanent meaningful learner pack not run.
- T034 unchecked pending decision/regression/drill/readback/final review.33/40 closed, seven remain.
  T035 real initial comparison is unapproved; no labels or providers used. Understanding unassessed.

2026-10-22 T034 restricted regression passes1,686 tests in211.90s; six deselected are four real-provider
checks and both legacy wrong-value CLI parametrizations. Earlier focused run already passed the
correct-value case; wrong-value exit expectation remains a real protected-test conflict awaiting
explicit permission. No all-selected full green run is claimed. No source/test changes followed;
permanent learner drill/readback/final review remain pending. Understanding remains unassessed.


## 2026-10-22 — T034 CLI expectation exception approved and verified

- Learner explicitly approved the requested single comparator change. Correct and wrong-value
  cases now pass (2 in2.99s); lint/format pass after assertion layout formatting. AST comparison
  proves only the approved semantic change; production/scorer/lock hashes remain unchanged.
- Earlier1,686-pass selection plus these two cases cover deterministic checks across separate
  runs. No new all-selected full run is claimed. Permanent nine-command learner drill/readback
  and final review remain; T034 stays open,33/40 closed. T035 remains unapproved.


## 2026-10-22 — T034 learner drill and saved readback verified

- Learner returned all nine expected exits. Mentor verified permanent93-member inventory/current
  identities and typed source/prediction/report joins, with READY657f218efa2b9d232d4e183196d82e1f2415ef876bb775908f35aa012e344206.
- Seven-case mixed denominators stay intact: baseline2/7 exact versus candidate1/7. Same-run
  zeros; incompatible source2/no deltas; isolated corrupt copy1. Unknown resource coverage stays
  explicit. No application/provider/command rerun, new tests or actual corpus scoring.
- Only final learner implementation review remains before T034 closure; no more Terminal steps.
 33/40 tasks closed; seven remain. Guided execution observed; explanation unassessed.


## 2026-10-22 — T034 complete; T035 proposed

- Learner accepted final review as Approve T034. Closed after guided nine-command execution and
  verified93-member readback; no extra tests, source edits or runtime operations at closure.
-34/40 Extract tasks closed; six remain. T035 proposed separately: evaluate/compare the retained
  rules and model runs on the unchanged12/10 subset with all failures and policy confounders.
  No implementation or actual scoring has begun. Independent explanation remains unassessed.


## 2026-10-22 — T035 approved; saved-input support technically verified

- Implemented standalone preparation and eval/compare command receipts plus staged guide in the
  approved new files.36 new/124 focused passes30.33s; Ruff/format67/mypy25 pass. Production, old
  tests/scorer, profiles and lock remain unchanged. No full repository rerun claimed or needed.
- Actual source-only preflight confirms12 joins,13 unchanged observations,57 byte-identical
  artifact pairs and61/41 source/model member hashes. No actual independent labels/scoring/provider
  or migration operation. Seven permanent output paths remain absent; first learner prepare step
  is ready. T035 unchecked,34/40 complete; six remain. Independent explanation unassessed.


## 2026-10-22 — T035 learner preparation and metadata readback verified

- Learner prepared12 cases/ten smoke members; READY7214746820ec34674c7ec8b94305a8e628c195a816feb87aef6bfa21242e65de
  matches. Mentor verified three permitted members and13 unchanged expected-member declared hashes,
  preserving the actual-label-body boundary. Predictions match original T029 bytes; provenance and
  current support/lock identities agree. Seven proposals/five failures remain, accuracy unscored.
- No source/test edits or provider/scorer reruns. Next: learner four eval commands, then readback
  before two comparisons. T035 open;34/40 tasks closed. Independent explanation unassessed.


## 2026-10-22 — T035 learner four reports and source diagnosis verified

- All four commands publish complete reports with exit1.40 readable hashes/88 declared members,
 48 expected-member metadata identities and complete12/10 source/prediction/trace joins verify.
- Model exact0/12 and0/10; field95/200 and75/160; processing7/12 and5/10. Rules exact0/12 and0/10.
  Eight model dev unsupported filled fields arise from two unmatched shortened-description rows.
  Vendor incompleteness and row correspondence explained against permitted source text/traces.
- No scorer/provider rerun or code/test change; token usage unknown and timing scopes differ.
  Two learner comparisons/final review remain. T035 open; independent explanation unassessed.


## 2026-10-22 — T035 learner comparisons and complete readback verified

- Both operations exit0/compatible; six member hashes and two READY match actual run IDs/current
  identities. All50 metrics/18 slices per split and per-case field/row/provenance changes match
  retained reports. Exact documents remain0/12 and0/10; correct fields increase95/75 with dev
  denominator+8 and unsupported+8. Undefined precision and unknown token deltas remain null.
- Preparation/four scores/two comparisons and mentor field/row source diagnosis are observed.
  No provider/scorer/command rerun, label-body access, code/test changes or redundant tests.
  Only final T035 learner review remains;34/40 tasks closed. Independent explanation unassessed.


## 2026-10-22 — T035 complete; T036 proposed

- Learner accepted final review as Approve T035. Closed after preparation/four scores/two
  comparisons and verified source/metric evidence; negative exact results and confounders retained.
-35/40 tasks closed; five remain. T036 proposal uses a new corpus module because the initial
  reference binds fixtures.py bytes. Preserve initial12/10; prepare80 development and externally
  restricted40 protected sources with actual boundary evidence. No implementation/generation or
  protected path/template lookup. Guided execution observed; independent explanation unassessed.


## 2026-10-22 — T036 approved; corpus tooling technically verified

- Mentor implemented separate opt-in corpus tooling,68-case additions and public-only split audit
  guide.76 new/94 focused passes including unchanged18 fixture cases; Ruff/69-file formatting and
  strict26-source mypy pass. Initial generator/reference and all existing source/tests/lock remain
  unchanged. Red diagnostic/type failures were corrected; no full-regression/provider claim.
- Temporary80-case development generation and fabricated40-case export/boundary/review controls
  establish software behavior only. Actual permanent80 generation/label visual audit and restricted
 40 preparation/canary/public evidence remain learner-owned and unobserved. No actual protected
  content/path or independent labels opened. T036/SC-007 open;35/40 closed; T037 onward unapproved.
  Independent explanation unassessed. Next: learner fresh development command from split-audit guide.


## 2026-10-22 — T036 learner80-source generation verified

- Learner executed fresh development preparation; saved READY
  ce932373169a82e03007a7f6963066fde12a274028847ddc9d77e769ed1b69e3 matches. Mentor verifies
 80 distinct source records/seeds,85 pages,20 per family/10+10 formats,332 file hashes and unchanged
  initial12/10. Original12 source/13 preview/12 label digests also rechecked; current code/config match.
- Actual label/gallery expected-value bodies remain outside mentor parsing/display; no visual or
  semantic acceptance, generation/scorer/provider/test rerun. Learner visual audit of all85 pages
  and restricted40 preparation/access/public-export evidence remain pending. T036/SC-007 open;
 35/40 closed; T037 onward unapproved. Guided generation observed; independent explanation unassessed.


## 2026-10-22 — T036 delegated source/overlay visual review accepted

- Learner delegated review and approved from their side. Mentor inspected11 indexed sheets/all85
  pages across80 records, plus full original dev-001; no visual defects found. Pixel joins show
  only overlay-color differences; all170 source/overlay hashes and11 sheets/receipt/READY rechecked.
  Review READY c2183a59608960185eb1f74e16502a05a091e38b39c85d1e7f56409b58617b0b.
- Source/overlay checkpoint accepted; no repeat review needed. Actual independent label values
  remained outside ordinary context; label audit not_performed and no full Review receipt created.
  Restricted40/access/public-export evidence pending; environment availability question pending.
  T036/SC-007 open;35/40 closed; T037 unapproved; independent understanding unassessed. No source/
  test/provider/scorer/generator changes or reruns; original corpus untouched.


## 2026-10-22 — Learner declined system setup; T037 development continuation implemented

- Stop account/environment setup/questions. Protected40/access and independent label-value audit
  are deferred/unmet; SC-007/full readiness remain open. T037 development-only dependency now uses
  accepted T03680-source/source-overlay checkpoint under explicit learner direction to move on.
- Mentor new standalone execution/preparation/scoring/semantic-audit support:43 new/259 focused
  passes63.63s; Ruff/70-file formatting and strict26-source mypy pass. Retained new assertion/helper
  errors corrected without old-test/scorer changes. One owned native test attempt; other inputs
  fabricated temporary controls. Actual read-only80/10 preflight succeeds; actual full batch and
  scores are unmeasured. First learner native80 command ready; no provider acquisition/system/
  corpus/profile/old-source changes. T036/T037 open;35/40 closed; T038 unapproved; mastery unassessed.


- T037 local commit was subsequently rejected by automatic approval review: unapproved T037 on
  protected/default main. No commit created or bypass attempted. Staged runner/guide remain
  technically verified; explicit named T037/local-commit approval requested before retry/execution.


## 2026-10-22 — Explicit T037 implementation and local-commit approval

- Learner answered “Approve T037 and commit” to the named implementation/local-commit question.
  This resolves the earlier automatic-review authorization gap; direct local commit is now
  authorized, with no push. Code and 259 focused/static results are unchanged.
- Actual eighty-case execution/scoring/semantic audit remain pending learner execution; T037
  remains open. Protected/system work remains deferred; no new account or approval question.


## 2026-10-22 — Learner all-eighty native run verified

Learner executed var/t037-native-development-v1 at code e916bff and supplied the final summary:
exit1, execution_complete true,80 intended/80 retained predictions, ten smoke members. Mentor
read-only load_batch verified all325 hashed pack members,80 source/prediction/attempt/profile/
version joins, saved originals and524 pipeline artifact records/bytes. Read-only SQLite joins
match80 documents/80 failed attempts,85 observations,604 artifact records, zero candidates and
zero model calls. All121 worker receipts returned0, were reaped and were not terminated.

Batch bce83eaa-0dd9-4785-81b2-5b07e4719f41; READY.json SHA256
13be7f10ef4695436bb5663cd1b307f5d0286089190f1e357cdce786330de465.
Predictions SHA256726b3ffa42f7edef7cbe15df068d37f7b694fad8fb9914e3f4191db0ca16a9f6.
Current frozen support/scorer/lock/profile identities match. Failure counts are40
unclassifiable_document and40 no_usable_text; no dropped cases/unpredicted IDs, no candidate.
Page methods are81 native/four unobserved; these are acquisition methods, not usable-text or
successful-document counts. Sum of per-case durations59.7909s; peak memory/token usage unknown.
No actual labels, OCR or model were read/invoked by this mentor verification. No extraction was
rerun and no saved run bytes changed. Native-only scan failures remain in the denominator.

Next is separate learner prepare with the exact saved READY pin, then dev/smoke scoring and
source-semantic accounting. Prepared output var/t037-native-evaluation-input-v1 is absent.
Quality remains not_assessed; zero proposed fields cannot yield a perfect semantic-support rate.
T037 stays unchecked; T036 protected/independent-label gaps and SC-007 remain open.


## 2026-10-22 — Learner preparation verified

Learner separately prepared var/t037-native-evaluation-input-v1 successfully:80 cases,80
unchanged predictions and ten original smoke members. Mentor read-only metadata/hash checks
verified all84 members, full ordered dev-001–080 membership, four20-case families,40 native/40
scanned cases, original/projected label-digest joins and initial12/smoke10 lineage. Prediction
bytes are identical to the frozen native run; saved evaluation manifest matches its code/profile
and contains no expected-error waivers. No expectation values were displayed, reinterpreted or
scored during this readback; independent label visual audit remains not_attested.

Prepared READY.json SHA2564b9d7bed4bfdc7fe94d2d8f04eac9c78abcfdde9aced7a0ce7df3e2f9b364a5d;
dataset identity bba5b633bd27e6d91927d3b2d134ef7b77af6cb82ea562350086a8de6c1dbe27;
dataset file8da004a40ee964e6741cc9f5cb717ef4cc25b69d6c285fc116f7c49878d7f09e;
predictions726b3ffa42f7edef7cbe15df068d37f7b694fad8fb9914e3f4191db0ca16a9f6;
projection73b94c1c8e1243fe049d29aeb723dd503d5227f0d81f08f748a5452ab98b123b.
Frozen support/scorer/lock/profile identities match. Both intended report output roots are absent.
Next is learner dev/smoke eval using the unchanged prepared inputs; actual reports and semantic
accounting remain pending. No extraction/provider rerun occurred. T037 and SC-007 remain open.


## 2026-10-22 — Learner development/smoke scoring verified

Learner ran both separate frozen eval commands. Both command/evaluation/base/scorer exits are1
and both reports are fully published. Mentor read-only verification checked91 dev/21 smoke
pack-member hashes, typed report/provenance/prediction joins, unchanged input-manifest bytes,
original label-digest membership and exact retained split membership. Dev dataset/prediction bytes
match prepared inputs; smoke retains exactly dev-001–010 and their original prediction records.
No label values were opened or evaluated by this report readback; no scorer/provider was rerun.

Development:80 failed cases,40 unclassifiable_document/40 no_usable_text; exact_document0/80.
Smoke:10 failed cases,seven unclassifiable_document/three no_usable_text; exact_document0/10.
All50 aggregate metrics have zero correct counts, with18 slices per split and no expected-error
waivers. Native/scanned slice sizes are40/40 on dev,7/3 on smoke; each dev family retains20 cases.
Row recall is0/160 dev and0/20 smoke. Row precision has zero denominator and is undefined.
Unsupported fills0 reflects zero proposals, not positive extraction or semantic correctness.
Per-case duration coverage is complete (sum59.7909s dev/8.7514s smoke); token/memory usage unknown.
Semantic evidence support remains null and quality_gate not_assessed.

Dev command READY c20e7aec78b04168dc32eb237cfaff1d1168c087d734fbc44467b0115a341cce;
dev report READY a65ea6cc6db37396cdb71db7db4edc0cebbe626fa5888069c95214a8fa462c4d.
Smoke command READY f967e17de7e0a6b8d7594a7f01491f96f02edba73c6dd1ae094f24c50247c2aa;
smoke report READY13f7bd80380b710854908b5efd80a8d9f3145484f5cffa5cfcfa794060f446da.
These measure default native rules behavior only; no OCR/model eighty-case result or improvement
comparison is established. Next is the separate source-only audit queue, expected to retain80
failed cases/zero proposed fields. Its empty-field support rate must stay undefined. Audit root
var/t037-semantic-audit-v1 is absent. T037 review/semantic accounting remain pending; no SC-007
or independent label-audit claim and no T038 implementation.


## 2026-10-22 — Learner zero-proposal source audit verified; final review ready

Learner audit-queue completed at var/t037-semantic-audit-v1 with exit0,80 cases and zero
proposed fields. Mentor read-only verification checked all88 member hashes, pinned corpus/run/
support/scorer/lock identities and exact queue coverage of dev-001–080 as failed cases. All85
preview copies are byte-identical to the accepted development source previews; HTML has exactly
80 failed-case sections and85 source-image references in source/page order. No expected labels
are in this source-only pack. No actual provider, extraction or scoring was rerun.

Audit READY4ce81ac8a05e3a4fe6f747e9ff8fa478e070c183b4f39b11365ce321962d74fe;
queue3db8190e30ac7d3ab2f3c83f0d373d93ea384c03159a9926ba55d0c6e168b44a;
index d0ba82e88cb0b97a7351f90b9e7ce1bb3d0e8e401cfc716281649ccebfdaae9b.
Review template remains unchanged: reviewer null and empty decisions. There are no semantic
field judgments to make because no candidates exist. Do not fabricate a human field review,
supported fields, perfect support rate or application approval. Supported rate is undefined;
semantic_support remains not_assessed and quality_gate not_assessed.

T037 measurement/tooling verification is complete within the expressly approved development-only
native scope:259 focused software checks/static checks, observed80-case extraction, separate
80/10 scoring, reproducible retained failures and explicit empty semantic-audit coverage. Final
learner task review is still required by constitution V, so its checkbox remains open. This
measures a negative baseline (exact0/80 and0/10), not successful product extraction. Native
recognition remains unresolved; no eighty-case OCR/model behavior or improvement is established.
Protected40/access/independent-label-value audit and SC-007 remain deferred/unmet, T036 open.
35/40 tasks closed; T038 onward remains unapproved. Independent understanding unassessed.
No further terminal command or empty-review submission is needed for this T037 measurement.


## 2026-10-22 — Final learner review accepted; T037 complete

Learner explicitly replied “Approve T037” after reviewing the verified80/10 reports and
zero-proposal audit outcome. Close T037 within its approved development-only measurement scope.
Observed evidence:259 focused software checks/static checks; learner80-case native execution,
separate preparation/scoring, exact_document0/80 and0/10 with all failures/no waivers, plus
source-only audit88-file/85-preview/80-failed-case coverage and zero proposed fields. Original
reviewer-null/empty-decision template is unchanged; no semantic-field review was fabricated.
Semantic support remains undefined/not_assessed, quality_gate not_assessed.

This accepts reproducible measurement of failed native extraction, not product accuracy or
readiness. Native recognition remains unresolved; no eighty-case OCR/model success is claimed.
T036 protected40/access/independent-label-value audit and SC-007 remain deferred/unmet.36/40
tasks are closed; open tasks are T036, T038, T039 and T040. T038–T040 implementation remains
separately unapproved. Learner review acceptance and guided execution are recorded; independent
conceptual mastery remains unassessed. No push, release or system/account change is authorized.


## 2026-10-22 — T038 approved and technically verified locally

- Learner replied “approve” after the next named T038 automated-check task. Mentor added only
  the new GitHub workflow and scoped evidence/task/learning records. Existing pyproject strict
  real-provider markers suffice; no dependency, lock, old-source/test or actual artifact change.
- Single macos-15 job pins Python3.12.14/uv0.12.5 and reviewed full action commits; installs
  locked core+dev only, preserves the editable-project build exception and runs offline/no-sync
  static checks plus all deterministic tests. Full history supplies existing adapter provenance
  comparisons. No provider assets, protected corpus, shared caches/artifact uploads or write token required.
- YAML/shell/selection checks and non-mutating offline sync dry-run passed.1843 of1847 test nodes
  selected; four real providers excluded. Full local run1840 passed/three sandbox permission
  failures in271.46s. The exact three unchanged owned socket/process fixtures then passed with
  sandbox permission in4.70s. All1843 have passing observations, not one green full invocation.
  Ruff passes/70 formatted/strict mypy26 pass. No new mirrored workflow tests or dependencies.
- Initial uv commands failed before checks because the default cache was outside writable roots;
  a disposable task cache resolved local tool execution without changing the learner environment.
  Hosted workflow also uses runner.temp cache. Core-only sync was a dry-run, not a fresh install;
  current local optional extras remain. No actual GitHub/bootstrap execution is claimed.
- T038 implementation ready for final learner review; still unchecked,36/40 closed. T036/SC-007
  deferred/unmet; T039 onward unapproved. Exact0/80 and0/10/undefined support unchanged.
  Guided approval/mentor verification recorded; independent understanding remains unassessed.


## 2026-10-22 — Final learner review accepted; T038 complete

Learner explicitly replied “Approve T038” to the concrete workflow/verification review. Close
T038 within its approved deterministic-CI configuration and local-verification scope. Workflow
implementation commit780ec8c is accepted; existing strict provider markers and all protected
source/tests/lock/profiles/actual artifacts remain unchanged. Local evidence remains1840 broad
passes plus three passing sandbox-permitted fixture reruns, four real-provider exclusions and
Ruff/format70/mypy26 checks. Do not recast these as one green full invocation or hosted execution.

No actual GitHub runner/bootstrap receipt exists; no push/dispatch or hosted success is implied
by this review. Fresh core-only hosted setup and real-provider/extraction-quality gates remain
separate. T037 exact0/80 and0/10 and undefined semantic support are unchanged; native recognition
remains unresolved. T036 protected/access/independent-label gates and SC-007 remain deferred/unmet.
37/40 tasks are closed; open tasks are T036, T039 and T040. T039/T040 implementation is separately
unapproved. Independent learner conceptual explanation remains unassessed. No further local
regression is needed for this documentation-only approval record.


## 2026-10-22 — T039 approved; implemented operator documentation rehearsed

- Learner approved the next named T039 after T038 closure. Updated README and quickstart; added
  runbook with fresh core setup prerequisites, actual native-only commands, explicit scratch
  migration, ingestion/processing/inspection, source preview and linked retry/interruption.
  Sealed evidence packs are kept distinct from interactive storage; later approval/export/recovery
  and public OCR/model selection remain unavailable. Negative80/10 and SC-007 gaps are explicit.
- Read-only help/doctor match implementation;26 local links/12 bash blocks/two Python blocks pass.
  Mentor new-doc command rehearsal used temporary synthetic paths:existing15-case lifecycle drill
  passes; actual-receipt inspection0; first initializer failed on relative artifact root. Corrected
  docs only to absolute resolved root, then fresh migration/ingest/process/inspect/linked retry
  passed, two attempts/four successful reaped workers and printed999.00 retained. Reusing init
  rejects before migration; earlier pack hashes unchanged. Original partial rehearsal preserved.
- No application/test/config/lock or prior actual run changed. T038 broad regression remains the
  relevant unchanged-code evidence; no repeat solely for prose. Live server coverage is retained
  from T038, with no new browser/hosted run claimed. Permanent T039 learner outputs absent.
- Next is learner quickstart15-case command and read-only identity inspection/readback; T039 final
  review pending.37/40 closed; T036/SC-007 deferred/unmet, T040 unapproved. Independent explanation
  unassessed; mentor temporary rehearsal is not learner execution or quality improvement.


## 2026-10-22 — Learner walkthrough observed; saved readback verified

Learner ran the quickstart's fresh15-case synthetic drill into var/t039-operator-smoke-v1 and
supplied all fifteen expected exits plus the final successful harness summary. The plan and
outcomes match in order:0 metadata/native operations;1 invalid/incomplete inputs;2 usage and
unsupported review/export/recover;3 unsupported public model mode;4 busy;130 interruption;
inspect-incomplete returns0 while retaining the failed extraction. No actual OCR/model ran.

READY.json SHA256 dbbd074fa92c3e876cdc3365770b5a60706fb0714e254830aa700b93facd3cf7.
Mentor read-only verification checked all35 pack members/current CLI-support-lock hashes, all21
registered artifact sizes/hashes/locators, typed ingestion/attempt/pipeline/source joins and
SQLite integrity/foreign keys. The initial verifier used strict Python-mode validation on JSON
values; corrected only the one-off verifier to model_validate_json, preserving all contracts
and actual bytes. No source/test change or extraction/drill rerun occurred.

Journal has three documents/three attempts, two source objects (native bytes reused by two documents), one candidate,
four page observations, zero model calls,20 stage events and22 attempt-artifact links. Outcomes
are succeeded/failed/interrupted as declared. Five worker receipts are reaped:four return0 and
the intentionally cancelled helper returns-15, with public command exit130. No failure is hidden.

Native document46743be7-d151-43eb-8e3f-9383c54df6b4,
attempt effaa2df-6d45-44bb-899b-f15b510f6437: succeeded.
Incomplete document f4b5c2da-6e98-4cde-8c64-e7abd63882ea,
attempt3822adf5-0d6d-4fb0-9b92-3654050d98ea: failed/no candidate.
Cancellation document2f355fb4-0007-449f-8468-8a517d9202ce,
attempt4b387247-4c6d-4754-bff1-c0c925c46c80: interrupted/no candidate.

Mentor executed the exact quickstart step3 read-only helper against these actual receipt IDs.
Inspection returned0, matched the succeeded native document/attempt, preserved printed999.00
and proposal_only/approval_available=false flags. All logical rows across nine journal tables
and all35 pack-member hashes were unchanged afterward. Learner execution already includes
inspect-incomplete within the fifteen-case walkthrough; native helper execution is specifically
mentor verification, not independent learner demonstration.

The separate interactive scratch recipe is verified only through the earlier temporary mentor
rehearsal; no new learner browser or interactive runtime is claimed. Documentation/walkthrough
verification is complete, with final learner guide review pending. No extra local command is
needed solely to repeat verified controls or to fabricate conceptual mastery. T039 remains
unchecked until that review;37/40 closed. T036/SC-007 deferred/unmet, T040 unapproved, native
corpus exact0/80 and0/10/undefined support unchanged. This synthetic lifecycle proof is not an
extraction-quality improvement.


## 2026-10-22 — Final learner guide review accepted; T039 complete

Learner explicitly replied “Approve T039” after the operator-guide review and verified fresh
fifteen-case walkthrough. Close T039 within its documented native-operator scope. Implementation
387adcb and saved-readback record74d677f are accepted. README/quickstart/runbook links, command
syntax, corrected scratch initializer and temporary linked-retry rehearsal are verified; learner
actual15-case run and35-member/21-artifact/journal readback match the declared outcomes.

The exact native inspection helper was mentor-executed read-only on returned identities; the
learner's walkthrough includes inspection of its retained failed attempt. Interactive scratch
initialization/retry remain temporary mentor verification, not an independently executed learner
browser session. Review acceptance is not independent conceptual mastery. No further local
command or regression rerun is required solely for this documentation-only closure.

38/40 tasks are closed. T036 evaluation preparation/access/independent-label gates stay deferred/
unmet; T040 final evidence review/teach-back is separately unapproved and remains open. Native
corpus exact0/80 and0/10, undefined semantic support, unmeasured hosted CI and full milestone
readiness gaps remain unchanged. No release, push, new provider/corpus work, existing runtime
migration or account/system setup is authorized. Task approval does not approve the Extract
milestone or later Validate/Review/Evolve work.


## 2026-10-22 — Read-only milestone reconciliation recorded; mandatory gaps remain open

Prepared docs/evaluation/extract-milestone-review.md with a disposition, all24 EXT requirements,
all eight SC criteria, seven named gap categories, learner-independence ledger and exact known
pack/report provenance. Required review outcome is keep Extract open. T036 and T040 remain
unchecked;38/40 engineering tasks closed. No document acceptance can fill absent corpus/proof/
learning results or certify business approval. No accuracy/latency threshold was invented.

Read-only verification rehashed694 declared members across ten explicitly known calibration/
source-prediction/audit/operator packs. These include duplicate copies and are not694 independent
examples. All six initial/full-development report packs validate through the existing report-only
loader, retaining12/10 or80/10 cases and no expected-error waivers. The four T035 command-wrapper
READY digests match the accepted comparison guide and bind their nested report READY bytes.
No independent label or expected-value dataset body was opened; no scorer was rerun.

Current load_audit rejects audit_geometry_stale. All compared geometry files match the original
accepted collection; only uv.lock differs:historical45a3dd91fa2c5791c55c8433be92d18d1a9938f1e041483b8d35bfafded8e343
versus current c041113db29de99789205b725cf5e693a5caff599dbb28276aea4018daea1401.
Original review cb28ac8b0455536f3fe7843c32e99b8fc9c357d775b5cbed5cc431e6174d63d6
and collection1ecb0d35433de045aefb5296699b852d9dc7b3a4447bd7c908ff71ff209d8588 remain intact.
This is a current authorization rejection, not a newly observed geometric displacement. Do not
refresh/bypass the gate or relabel historical captures as current executions.

T031's saved labelled proof5594f2cf6100ad710f2f2d791407fb9faf4f1ec1f9bb0950f012ed80c9a05f65
passes current verify_compatibility with quotes-v3/labelled-table-v2, recorded identity and eight
requests. This is on-disk source-bound proof validation, not current live service inspection or
new inference. Prior T026 probes remain historical; backend compute-stop stays unknown.

Development manifest ce932373169a82e03007a7f6963066fde12a274028847ddc9d77e769ed1b69e3
and accepted source-review manifest c2183a59608960185eb1f74e16502a05a091e38b39c85d1e7f56409b58617b0b
/result096fc1b762d1577927b9b6b7997741a7c1a37e3e0343fbefcb4e33d50f3a3ead match.
The review explicitly covers85 source/overlay pages; independent_label_value_audit not_performed
and labels_and_overlays_reviewed false remain unchanged. Full public120-source manifest is absent.
No actual held-out path/layout/seed/value was sought or opened; deferred system/account work was
not restarted. No existing runtime migration, provider/asset acquisition, hosted CI or release.

Latest code/test/dependency/workflow diff since T038780ec8c is empty at review base
1072a1185128f9cb28ec3e12bcc1830a11ad1d9a. Reuse the1840 broad passes plus three permission
rerun passes/four real-provider exclusions and static70/26 checks without claiming one green
full invocation or repeating the suite for this report. Documentation validation covers8 SC rows,
24 EXT rows and9 resolving local links; no new tests/dependencies. Original hooks absent.

A concise semantic-evidence/approval teach-back question was asked asynchronously. No independent
answer is recorded at this checkpoint, so concepts stay pending/unassessed rather than failed
or passed. Prior guided execution/delegated inspection/approvals remain accepted without a new
mastery claim. Final report review can acknowledge these gaps; T040 cannot close with missing
required corpus/gate/learner evidence. No later milestone or remediation implementation begins.


## 2026-10-22 — Open-gap review accepted

Learner “approve” accepts the T040 report and its keep-open disposition. Review and learning
records updated; no software or saved measurement changed. 38/40 tasks remain closed, with
T036/T040 open. Independent teach-back remains unassessed. No terminal command is needed for
this approval record; missing gates need separately scoped work before milestone closure.


## 2026-10-22 — GitHub Actions workflow withdrawn

User explicitly requested deletion of checks.yml. Removed the workflow and its current
operator-guide links; recorded T038 as withdrawn. Local check commands and historical
verification remain. Verified file absence and documentation diff; no application tests rerun.
No workflow restoration, replacement, push or dispatch is authorized.


## 2026-10-22 — Remaining-task handoff prepared

Resumed T036/T040 at learner direction. Independent-review handoff now pins public inputs and
explains actual external receipts required for full assembly. Three existing schema commands,
public file/READY hashes and links/anchors verified by mentor. No corpus/label/provider operation
ran. Independent audit/protected40/learner explanation remain unobserved; tasks remain open.
The full-scope next step requires actual independent receipts, not more mentor-generated output.


## 2026-10-22 — T041 approved native layout repair

Implemented opt-in stacked-v1 source associations with versioned owned worker/pipeline and CLI
selection. Default API/UI/omitted CLI remain legacy.37 new focused cases pass; earlier relevant
207-case boundary/rules/continuation group passes; Ruff/72-file format/mypy26 pass. Full regression
pending. Mentor saved-observation replay retains all80:35 structures mapped,40 unusable native
inputs and five explicit mapping failures. Original scored reports are unchanged; no gold labels
or real OCR/model were used. Learner approved implementation scope; final review and independent
conceptual explanation remain pending. T036/T040 remain open; workflow remains removed.


T041 final technical results:1,880 full deterministic passes/four real-provider exclusions in
289.19s in one invocation,37 new focused passes and Ruff/format72/mypy26 pass. No failure retry
or old-test waiver. Source paths restricted to the four approved modules; local links/shell
syntax/CLI help and diagnostic code/member/input hashes verified. Mentor checks complete; final
learner implementation review remains pending. No further test command is needed now.


## 2026-10-23 — T041 final review accepted

Learner “approve” accepts the implementation review for7136c33. T041 complete in the opt-in
stacked native scope;37 new cases/1,880 deterministic passes/four real-provider exclusions and
static checks accepted.35 replayed structures remain unscored,45 failures retained. Independent
conceptual explanation remains unassessed; approvals are review ownership, not mastery.
39/41 closed dispositions including withdrawn T038; T036/T040 open. This is documentation-only
closure; no further terminal command or unchanged-test rerun is needed.


## 2026-10-23 — T042 actual stacked-native extraction and scoring

Learner “do it” delegated full80 source processing/fresh runtime and separate scoring. Mentor
added only explicit batch selection and four controls, committed97c06e2;263 focused passes and
Ruff/format73/mypy26 pass. All23 earlier test bodies remain unchanged; production is T041.
Actual80 predictions retained:35 successes/45 failures,121 successful reaped workers,35 persisted
candidates, valid journal/artifacts. Native text/geometry/token signatures match old inputs.
Separate preparation preserves all80 label hashes/dataset bytes; dev exact35/80 and smoke6/10
versus0/80 and0/10, with no waivers. Both saved comparisons compatible;1,557 old files unchanged.
Independent label/semantic review remains unassessed; this measures stored development-reference
correctness. T042 implementation/execution review pending; no additional run or command needed.


## 2026-10-23 — Delegated Extract remediation reviewed

The user delegated fixing/review until work finished. Mentor requalified current OCR with
actual six-case geometry, mixed routing and ten visually reviewed primary overlays. A new
explicit OCR mapper first scored35/80; robust field/page handling scored75/80; visual
inspection of five hatch-masked totals led to null/unreadable values with retained evidence.
Final real run retains80 proposals; separate unchanged-label scoring gives80/80 development,
10/10 smoke,1280/1280 field/status and160/160 rows. Final full regression1910 passed/four
real-provider tests deselected; actual OCR runs separately observed. Historical runs retained.
Independent80-label audit, protected40-case split, and learner teach-back remain unassessed.


## 2026-10-25 — T050 local LLM implementation branch

User requested the LLM solution on a new branch, with review/merge later. Mentor implemented
explicit native/OCR-to-Qwen extraction, automatic geometric source runs, exact page/quote
anchoring, retained requests/calls and browser inspection on codex/llm-extraction.29 focused
checks/static checks pass. Real synthetic scan has expected fields/row and working highlights;
Telenor v4 is structurally complete but retains ambiguous monetary fields and a summary-row
semantic defect. Earlier failures remain saved. Full regression passed 1,949 / four provider exclusions in 369.15s; browser source selection verified. User review/merge deferred. No merge,
release, held-out measurement or independent learner understanding claim.

## 2026-10-26 — T051 exact-attempt runtime diagnosis

The user clarified that the linked attempt had no fields. Mentor read its retained failure:
identity verification rejected installed Ollama0.40.11 against live-profile0.40.3 before generation.
The earlier response described a different attempt. Update only the live runtime pin; preserve
model digest, exact compatibility guards and failed history. Retried same document in a new
attempt; source inspection now shows supplier/number/date. Swedish money/subtotal/row defects
remain separate. Mentor checks/qualification are delegated; user review/merge stays deferred.
Verification:135 focused tests and static checks pass. Actual invoice retry and seven-field/one-row
synthetic control complete with matching token counts,59 source endpoints200 and47 artifact hashes
verified. Original failure preserved; mentor review complete within the runtime-repair scope.

## 2026-10-26 — T052 component flow explanation

User requested named components and conditional routing arrows. Updated current architecture
and LLM guide with pdfplumber/PDFium/Pillow, per-page native/OCR decision, text-only Qwen input,
host checks, preview/persistence and failures. Historical manual-unit experiment is labelled.
Documentation checked against code; no new inference or independent learner mastery claim.

## 2026-10-26 — T053 public first-run documentation

User confirmed the LLM merge into main and requested README/screenshot/public setup. Mentor
created a synthetic invoice and real LLM source-highlight screenshot, verified a cached fresh
core-only install plus migration/ingest/process/inspect, and documented separate model setup
without maintainer paths. Both native and local LLM sample results match expected printed
fields/row. OCR provisioning and semantic-quality limits stay explicit. No app changes,
downloads, protected evaluation or independent learner-understanding claim.
