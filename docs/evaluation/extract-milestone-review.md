# Extract milestone evidence review

**Review date:** 2026-10-22. **Decision:** keep the Extract milestone open.
**Task state:** 38/40 engineering tasks closed; T036 and T040 remain open.
**Review scope:** accepted implementation/evidence through T039, based on repository commit
1072a1185128f9cb28ec3e12bcc1830a11ad1d9a. T040 review is authorized; milestone acceptance,
release and later Validate/Review/Evolve work are not.

The repository has usable native control flows, bounded provider experiment tools, source/evidence
preview, retained attempt history and reproducible negative evaluations. That evidence does not
establish the complete specified Extract capability. The public application is native-only; the
80-document run produced no candidates. Protected-split preparation and full independent label-value
audit remain incomplete. A later task approval cannot convert those missing results into passes.

## What the evidence establishes

| Evidence class | Observed result | Practical scope |
| --- | --- | --- |
| Deterministic contracts and fault controls | T038 broad run: 1,840 passed, four real-provider exclusions, three sandbox permission failures; the same three fixtures passed with permission | All 1,843 selected tests have passing observations across two invocations; no single green full invocation or hosted CI is claimed |
| Static checks | Ruff, formatting of 70 files, strict mypy on 26 source files passed | No source, test, dependency or workflow change since those checks |
| Actual OCR compatibility | T020 v4 passed; two exact printed lines and raw boxes | One straight English bitmap with pinned local assets/startup policy |
| Actual OCR geometry | T021 six-case audit passed; 56 member hashes retained | One synthetic layout transformed six ways; not six independent document families |
| Actual mixed-page acquisition | T022 observed native then paddleocr pages | Downstream unclassifiable_document/no candidate; acquisition success is not field correctness |
| Source-overlay review | T024 collection: 18 overlays, 10 accepted primary entries | Six native/four OCR primaries; guided aggregate learner acceptance, not independent per-entry narration |
| Current saved model proof | T031 labelled proof validates against current code/profile, eight recorded requests within maximum eight | quotes-v3/labelled-table-v2 only; no fresh live service contact or inference during this review |
| Actual initial model mapping | T029 retains 12 predictions and 26 calls, seven proposals, two model failures and three non-invoked boundary failures | Fixed saved observations and explicit later policies; not public application model selection |
| Initial scored comparison | Rules and model both exact 0/12 dev and 0/10 smoke | All intended cases retained; policy/code differences prevent isolated causal model attribution |
| Full-development native score | Exact 0/80 dev and 0/10 smoke; 40 classification/40 no_usable_text failures | Default native rules path; no measured 80-case OCR/model candidate run |
| Full-development semantic audit | 80 failed cases, 85 source previews, zero proposed fields | Support rate undefined; semantic_support stays not_assessed |
| Operator walkthrough | T039 learner ran all 15 declared CLI outcomes; one succeeded, one failed and one interrupted attempt retained | A controlled supported native layout and lifecycle/failure behaviors; not corpus accuracy |

The source/test/dependency/workflow diff from T038 implementation 780ec8c to the review base is
empty. Repeating its full suite would add no evidence about the unresolved semantic/corpus gates.
The read-only report loader validates saved report/count/provenance consistency; no matching scorer
or provider is invoked, and independent expected-value datasets/labels are not opened here.

## Acceptance criteria reconciliation

“Controlled evidence” below means the named contract/fault/source scenario was exercised within
its recorded scope. It is not an unqualified milestone PASS or an external-validity claim.

| Criterion | Retained evidence | Review disposition / remaining limit |
| --- | --- | --- |
| SC-001: formats, content/bundle decisions and inclusive bounds | T003/T013/T014 limits and boundary controls; native integration and T033/T039 CLI rejection cases | Controlled cases verified. Broad invoice/quotation recognition is unresolved; the 80-case default path has zero candidates. Public mixed/OCR extraction is not enabled. No universal acceptance claim |
| SC-002: at least ten correct overlays and invalid-reference rejection | T012/T021/T022 packs and T024's separately hash-bound ten-primary acceptance; T008/contract controls | Historical calibration coverage and invalid-reference controls verified. Current audited OCR mapping gate rejects as stale because uv.lock changed; preserve the original accepted review and do not refresh it silently |
| SC-003: missing/zero/illegible/ambiguous meaning and raw evidence | T003/T009/T028 controls, source-bound normalization contracts | Software semantics verified on declared controls. Actual model semantic mistakes and unassessed full-development label values prevent a broad field/status correctness claim |
| SC-004: inspectable failures, bounded calls and no incomplete candidate | T016/T020/T026/T027/T030/T031 faults and retained negative outcomes | Controlled caps/failure/publication checks verified. Ingress and synchronous host image preparation are not independently hard-preempted; actual SDK parent-death/backend compute-stop claims remain unmeasured |
| SC-005: learner source location and raw/normalized/status/error distinction, no approval/export | T018 preview; T032 browser/accessibility/security controls; T039 operator guide and guided walkthrough | Supported UI/control evidence and delegated/guided acceptance retained. Independent learner keyboard/pointer source-location explanation is unassessed; a complete learner capability claim is not established by mentor inspection |
| SC-006: all 12/10 baseline cases, slices, provenance and no unmeasured accuracy target | T019/T024 negative baselines; T029/T035 initial reports/comparisons; T037 full-development reports | Baseline accounting is established within measured splits. All six reviewed reports retain failure denominators with no error waivers. Zero exact scores remain results; no accuracy threshold is invented or declared passed |
| SC-007: 120 distinct sources, six families, protected 80/40 split and derivatives | T036 actual development 80 sources/four families; accepted source/overlay review | **Unmet.** Actual protected 40/access evidence and the full manifest are absent; independent full-development label-value audit is not attested. User deferred that work; this is not a waiver |
| SC-008: reupload/retry/interruption preserve history; content stays inert | T013/T016/T030/T031 lifecycle controls, T032 source/display injection controls, T033/T039 actual CLI outcomes; T039 temporary linked-retry rehearsal | Controlled behaviors verified. Preserve actual versus inert-helper provenance and user versus mentor execution; no automatic durable recovery or universal backend-stop guarantee follows |

No declared numerical accuracy target has been added. Zero exact scores alone are not an invented
threshold violation; they do prevent positive document-quality claims and leave the intended
business-document extraction capability unestablished on the measured dataset. Missing SC-007 and
required learner/gate evidence independently prevent full milestone closure.

## Functional requirement coverage

This table reconciles all 24 requirements with the implementation/evidence boundary. A contract
module or completed task is insufficient to declare the whole requirement satisfied in production.

| Requirement | Existing evidence / implementation | Remaining scope boundary |
| --- | --- | --- |
| EXT-001 | Content-aware ingestion and controlled invoice/quotation/bundle recognition | Public app is native-only; supported general English business-document extraction is unestablished on the development corpus |
| EXT-002 | Inclusive byte/page/pixel limits and explicit rejection tests | These controls do not prove every parser/host phase is independently time-preemptible |
| EXT-003 | Content-addressed originals and filename/path protections | Filesystem-owner isolation is not cryptographic authentication or multi-user access control |
| EXT-004 | Separate document/attempt IDs, retained retries and reuploads | No automatic recovery/approval; uncertain publication must remain explicit |
| EXT-005 | Explicit per-page RoutedPipeline and actual mixed-page drill | Public CLI/API/UI select NativePipeline; routed library entry is separate |
| EXT-006 | Native/OCR observations, raw captures, geometry and engine errors retained | Actual OCR evidence is scoped; no default-path OCR capability is enabled by installation |
| EXT-007 | Canonical coordinates, transforms and source-bound references; actual geometry audit | Related calibration transforms are not diverse independent documents |
| EXT-008 | Strict complete candidate schemas and supported native/model control proposals | Schema-valid actual model fields can still be semantically wrong; full 80 has no candidate |
| EXT-009 | Explicit nullable/status/raw/evidence rules and controlled missing/zero cases | Full corpus status correctness is not established by schema tests |
| EXT-010 | Decimal-string normalization and preservation of printed amounts | No arithmetic verdict or derived totals; printed 999.00 is deliberately retained in the native control |
| EXT-011 | Declared number/date/currency conventions and normalization provenance | Unsupported/ambiguous meaning is not resolved by hidden defaults; domain interpretation remains a quality risk |
| EXT-012 | Supplied-evidence membership, source/page/attempt binding and invalid-reference rejection | Existing boxes or exact spans do not prove the proposed semantic role or complete value |
| EXT-013 | Ordered rows, duplicate preservation and bounded continuation controls | Actual model dev-009 coverage fails; dev-012 truncated descriptions leave unmatched rows |
| EXT-014 | Explicit deterministic baseline and separate bounded model mapper with raw/host identities | Model mapping is standalone and depends on host declarations/proof; no public model selection or80-case result |
| EXT-015 | Malformed/schema/foreign-evidence failures and one eligible shape repair | Seeded syntax repair is a controlled test, not evidence that semantic errors are repaired |
| EXT-016 | Declared finite worker/attempt/token/response budgets and supervision controls | Known ingress/synchronous preparation preemption gaps; missing resources stay unknown |
| EXT-017 | Persisted page progress/errors and blocked incomplete candidate publication | Successful acquisition or inspect response does not imply a complete document |
| EXT-018 | Source/field preview, raw/normalized/status/error presentation and keyboard controls | Independent learner usability/meaning demonstration remains incomplete |
| EXT-019 | Immutable artifacts, version manifests, traces and manual retry history | Stages/duration scopes differ between experiments; unknown token/memory values are not zeros |
| EXT-020 | Local runtime, guarded loopback transport and inert content/source-identity access | Single-operator policy is not OS-enforced label isolation or universal service cancellation |
| EXT-021 | Initial12/smoke10 plus actual80 development expansion with preserved lineage | Actual protected 40 and six-family 120-source corpus are not present |
| EXT-022 | Source/hash/family/split/derivative metadata and accepted source-overlay review | Independent full 80 label-value visual audit and actual protected boundary evidence remain unattested |
| EXT-023 | Complete saved baseline/report/compare outcomes, slices and explicit missing measurements | Semantic support/held-out performance remain unassessed; changed policies prevent isolated attribution |
| EXT-024 | Approval/correction/export/recover commands/routes absent; proposal flags retained | Task/repository approval is not business approval or readiness for later milestones |

## Current gate bindings and preserved history

The accepted T024 review still hashes to
cb28ac8b0455536f3fe7843c32e99b8fc9c357d775b5cbed5cc431e6174d63d6.
The collection and all 88 members remain intact; the ten-primary acceptance is separate from its
unchanged original unreviewed template/collection flags. Production load_audit currently returns
**audit_geometry_stale**. Its geometry component hashes still match; the only compared mismatch is:

| Component | Accepted historical value | Current value |
| --- | --- | --- |
| uv.lock | 45a3dd91fa2c5791c55c8433be92d18d1a9938f1e041483b8d35bfafded8e343 | c041113db29de99789205b725cf5e693a5caff599dbb28276aea4018daea1401 |

The tokenizers-extra lock change was explicitly reviewed in T026. It did not retroactively change
the accepted OCR captures or their historical scores. It also did not refresh this strict live
authorization. Keep the policy failure visible. A future bounded requalification requires its own
reviewable scope; no gate, original review or dependency lock was changed in T040.

The saved T031 labelled model proof passes the existing read-only verify_compatibility with current
profile/code/lock/contracts/templates and its recorded identity. This validates on-disk proof
binding only. No live Ollama inventory, generation or tokenizer/SDK import ran in T040. The older
T026 labelled proof remains historical; the three unlabelled/offset/quote failures remain preserved.
Backend compute-stop remains unknown, even when the owned helper is closed and reaped.

## Actual report results and interpretation

| Report | Cases | Processing successes | Exact documents | Unsupported-fill counter | Operation/scorer exit |
| --- | ---: | ---: | ---: | ---: | ---: |
| T035 audited rules dev | 12 | 0 | 0/12 | 0 | 1 |
| T035 audited rules smoke | 10 | 0 | 0/10 | 0 | 1 |
| T035 saved model dev | 12 | 7 | 0/12 | 8 | 1 |
| T035 saved model smoke | 10 | 5 | 0/10 | 0 | 1 |
| T037 default native dev | 80 | 0 | 0/80 | 0 | 1 |
| T037 default native smoke | 10 | 0 | 0/10 | 0 | 1 |

All six reports have no expected-error waiver and retain original source/label/scorer membership.
T035 dev model field correctness is 95/200 and smoke 75/160, with status 102/200 and 80/160. The eight
extra dev fields are unmatched predicted rows, not eight independently adjudicated hallucinations.
The recorded source diagnosis finds incomplete vendor/row descriptions despite valid source spans.
These are observed semantic/correspondence limitations; comprehensive semantic support is unassessed.

T035 comparisons have matched scoring memberships but differing boundary, code, prompt and
normalization policies. They do not isolate the model as the cause of field differences. Duration
sums also have different stage scopes; no controlled speed claim follows. Aggregate token use and
peak memory remain unknown. T037's zero unsupported fills reflects zero proposals, not superior
semantic precision. Empty row/semantic denominators remain undefined.

## Open-gap list and future authorization boundaries

| Gap | Consequence | Required future evidence / boundary |
| --- | --- | --- |
| G1: general business-document recognition and field meaning unresolved | Default native80 has zero candidates; initial model exact remains zero | A separately approved source-backed recognition/semantic improvement experiment, followed by unchanged-denominator scoring and failure retention; no tuning in T040 |
| G2: full protected evaluation gate incomplete | SC-007 cannot pass; T036 remains open | Actual120/six-family80/40 membership and permitted public access/derivative evidence, plus independent full 80 label-value audit; user deferred this work, so no account/setup prompt or protected-content request here |
| G3: current audited OCR mapping authorization stale | Historical OCR acquisition/overlay success cannot enable current audited mapping | Separately scoped requalification preserving all old bytes; no silent lock/gate refresh |
| G4: public app lacks routed/model pipeline selection | Optional provisioned adapters are not usable through ordinary process/serve as full Extract paths | Explicit integration/design approval and actual end-to-end evidence; not a profile-only toggle or this review task |
| G5: learner explanation/usability evidence incomplete | T040 cannot certify independent ownership/mastery | Actual independent learner responses and appropriately scoped learner/delegated UI evidence; mentor-generated answers do not fill this gap |
| G6: preemption/backend-resource scope limits | No universal wall-clock, backend-stop, memory or latency guarantee | Preserve named unmeasured limits; targeted tests/measurements only if separately scoped |
| G7: hosted CI execution unmeasured | Accepted workflow/local checks are not a GitHub run | Actual authorized push/dispatch and hosted receipt if that claim is needed; no such action is included now |

G7 is an unmeasured claim boundary, not an invented mandatory hosted-release prerequisite. Similarly,
no arbitrary accuracy percentage or performance threshold is introduced. G2 and missing required
T040 learner/gate evidence suffice to keep the milestone/task open. Current source-quality and
integration gaps also prevent a claim that the complete intended extraction capability works.

## Learner evidence and teach-back

Observed learner ownership includes requirements/trade-off/task decisions, guided setup/provider
probes, source/overlay review acceptance, actual negative corpus evaluations and the fresh T039
fifteen-case CLI walkthrough. Several visual checks were explicitly delegated to the mentor. These
are recorded accomplishments; independent conceptual explanation cannot be inferred from “approve”,
a passing command or an agent-authored explanation.

| Concept | Independent evidence currently recorded | Scope of existing assistance |
| --- | --- | --- |
| Missing versus printed zero | Unassessed | Contract tests, guided source/status explanations |
| Semantic support versus geometric membership | Awaiting a concise learner response requested during T040; not yet assessed | Screenshot/box guidance and model source-error diagnosis |
| Complete extraction versus approval | Unassessed | Proposal flags, absent approval routes and guided CLI review |
| One shape repair versus semantic retries | Unassessed | Bounded controlled/actual labelled probes and mentor explanation |
| Retry/history/interruption | Unassessed concept explanation | Learner actual drills; mentor source/receipt verification |
| Development separation versus independent evaluation | Unassessed | Guided dataset/label/hash/split explanation; protected work deferred |

The pending prompt asks why a correctly aligned box alone does not establish a correct, approvable
extraction. Record any actual response and assess only the concepts it demonstrates. Do not insert
a generated model answer or manufacture a blanket “teach-back passed”. Final learner review of this
report can accept its open-gap assessment; it cannot satisfy missing tests/corpus/independence by itself.

## Evidence index and read-only verification

Only known permitted roots were read. No broad var discovery or protected path lookup occurred.
Public receipts/source-controlled calibration proof members and report/provenance records were
verified. No independent evaluation label or expected-value dataset body was opened or re-scored.
Member counts below are integrity checks, including duplicated saved copies; they are not independent
source counts or new quality samples.

| Known local pack | Receipt/READY SHA256 | Members checked in T040 |
| --- | --- | ---: |
| var/t020-real-ocr-probe-v4 | 24de2f28ddd6c42ad635d1c1338c4422b35634db6563816e00de88822c7fc773 | 4 |
| var/t021-ocr-geometry-audit-v1 | c73fbfe9ed9679583e5b763ab29b5f03a7fa72c6e1dd8910a3524e5107d81180 | 56 |
| var/t022-routing-drill-v1 | c1287fb1c69bcd895cab7077aab0cb1c61602b313fe4ff04786cc20a6c44addc | 27 |
| var/t024-evidence-review-v1 | 1ecb0d35433de045aefb5296699b852d9dc7b3a4447bd7c908ff71ff209d8588 | 88 |
| var/t026-real-model-probe-v4-labelled | dc448788ec12845ad67f94ef86edeb9a9643ecb47c0f13b181fa08d8339216af | 15 |
| var/t031-real-model-probe-v1-labelled | 5594f2cf6100ad710f2f2d791407fb9faf4f1ec1f9bb0950f012ed80c9a05f65 | 15 |
| var/t029-fixed-model-run-v1 | 9f36793b0926248f0af4e0f0875f7b2a15ffd0f8143fd0c3ef049ab96b671dfa | 41 |
| var/t037-native-development-v1 | 13be7f10ef4695436bb5663cd1b307f5d0286089190f1e357cdce786330de465 | 325 |
| var/t037-semantic-audit-v1 | 4ce81ac8a05e3a4fe6f747e9ff8fa478e070c183b4f39b11365ce321962d74fe | 88 |
| var/t039-operator-smoke-v1 | dbbd074fa92c3e876cdc3365770b5a60706fb0714e254830aa700b93facd3cf7 | 35 |

The public development manifest remains
ce932373169a82e03007a7f6963066fde12a274028847ddc9d77e769ed1b69e3.
The tracked data/manifests/extract-full.json is absent; do not populate a placeholder full manifest.
Accepted T036 source/overlay review does not attest independent stored label values.
Its source-only review manifest remains c2183a59608960185eb1f74e16502a05a091e38b39c85d1e7f56409b58617b0b
and result remains096fc1b762d1577927b9b6b7997741a7c1a37e3e0343fbefcb4e33d50f3a3ead.
Those bindings were rechecked:85 pages accepted for source/overlay scope; independent_label_value_audit
is not_performed and labels_and_overlays_reviewed is false. No new pixel or gold-value review ran.

All six report packs validate through the existing report-only loader, including count aggregation
and prediction/configuration/scorer identities, without label reads:

| Report | Report READY SHA256 |
| --- | --- |
| T035 rules dev | c0da77dfc996b5b4871f058ed49dc87522ab936430f394a52b504b478482e3e5 |
| T035 rules smoke | 3c27bf428d82a83f228fe84b4dd0073c365503c5e8f583727b57abe1f28a3ba2 |
| T035 model dev | 9a6b6aa32869e18b430e3c6d0ba95dcf22a267c03ac5bd6841190b956d8136ae |
| T035 model smoke | bf275ad088d1f672941641d8149f88c83ac160a4d9be457a580c124577094a9c |
| T037 native dev | a65ea6cc6db37396cdb71db7db4edc0cebbe626fa5888069c95214a8fa462c4d |
| T037 native smoke | 13f7bd80380b710854908b5efd80a8d9f3145484f5cffa5cfcfa794060f446da |

Tracked evidence: [initial comparison](extract-initial-comparison.md),
[development measurement](extract-development-audit.md), [split audit](extract-split-audit.md),
[T024](../evidence/extract/T024.md), [T031](../evidence/extract/T031.md),
[T038](../evidence/extract/T038.md), [T039](../evidence/extract/T039.md),
[T040 scope/verification](../evidence/extract/T040.md) and
[authoritative task state](../../specs/001-extract-documents/tasks.md).
Older design-era/future-step sentences in historical reports are not current authorization or a
reason to repeat accepted runs; use their dated final records and this review for current scope.

## Disposition

Retain the reviewed engineering work and all negative/unknown measurements. Keep T036 and T040
unchecked, SC-007 unmet, semantic/held-out quality unassessed and independent learning evidence
honest. No extra full regression, provider acquisition, account setup or protected-content disclosure
is needed to document this decision. No milestone completion, release, push or later feature is
approved. A future decision should address named gaps through explicit bounded work rather than
changing the meaning of existing evidence.


## Learner review acceptance — 2026-10-22

The learner replied “approve” to this open-gap assessment. The review is accepted with its
recorded limitations: 38 of 40 tasks are closed; T036 and T040 remain open. This acceptance
does not supply missing evaluation or teach-back evidence, establish Extract readiness or
authorize remediation implementation or a later milestone. Independent teach-back remains
unassessed.
