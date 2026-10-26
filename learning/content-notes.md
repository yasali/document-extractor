# Content notes

## 2026-10-18 — Verified inspection findings

- Document Extractor began with its guide only.
- The neighboring Documentation Assistant contains a passage-selection model contract, an evaluator and a SQLite trace journal.
- Its saved acceptance report separates agent technical checks from pending human acceptance.

Evidence: `../docs/handover.md` identifies the inspected files. This session did not rerun historical checks or measure extraction quality. A possible future teaching topic is how to decide what to reuse between AI applications. No performance claim, completed learning claim or publishing action is supported yet.

## Git recovery observation

A moved folder contained the repository's README and LICENSE but no `.git`. Git discovered a home-directory repository instead. Under explicit learner delegation, the mentor restored metadata from the intended GitHub repository, retaining its initial commit and the project's working files. Root, origin and history were inspected. This supports a small demonstration of working files versus Git metadata; it is not evidence of independent learner recovery skill.

## Extract design research

Actual source inspection found a documentation-specific passage-selection adapter and historical compatibility probes. Those probes do not establish invoice-field schema compatibility. Official provider/platform documentation supports selected adapter choices, but no extraction imports, inference, timings or accuracy were measured. A future evidence-backed teaching topic is why provider connectivity, typed output, evidence membership and semantic correctness need different checks. The learner approved the design and initial policy defaults; operational readiness and performance remain unmeasured.

## T001 scaffold drafted

A small independent package now defines a help-only standard-library CLI and tool settings. Local Python 3.12.14 exists; no environment/dependencies/lock or application checks were run by the mentor. A possible later teaching example is the difference between a distribution name, Python import package and console entry point. Wait for learner execution/explanation before claiming demonstrated understanding or publishing.

## T001 observed setup result

Learner output now verifies CLI help, Ruff lint/format and strict mypy on two source files. The generated lock and installed tool metadata agree. This supports a small packaging demonstration; it establishes no OCR/model/extraction result, independent understanding or publication approval.

T001 review is now approved and the guided technical task is complete. Retain the distinction between observed setup success and the still-unassessed conceptual explanation; publication remains a separate learner decision.

T002 now has observed core-import success and a matching 42-package lock with all earlier pins retained. A useful later teaching distinction is package resolution versus installed imports versus correct adapter behavior; no extraction-quality or independent-understanding claim follows from these checks.

T003 teaching candidate: missing tax and printed zero can both have valid but distinct schemas; a mechanically valid source reference can still support the wrong field meaning. Contracts/fault tests are drafted and numerical limits approved, with learner verification still pending. No demonstrated learning or extraction-performance claim yet.

T003 now has 74 learner-passing tests and successful Ruff checks, plus a concrete example of runtime tests passing while static typing fails. The mentor fixed two reused local names; type verification remains pending. No learner-independent diagnosis or publication claim is supported.

T003 verification is complete after the learner's successful mypy rerun. Retain the earlier passing test/lint evidence and the distinction between mechanical contracts and semantic extraction; no independent-mastery or publication claim follows.


T004 teaching candidate: a reproducible hash identifies explicit settings, while model readiness
needs fresh observed evidence for the actual schema, tokenizer, output reserve and transport.
Learner approved the four two-decimal currencies and ambiguity policy. Profiles and fault tests
are drafted; no learner test results, provider experiment, independent explanation or publication
approval exists yet. An unprovisioned OCR declaration must stay distinguishable from readiness.

T004 observed update: learner JSON inspection confirms the approved settings, distinct configuration
identities, shared convention policy and path redaction. Provider readiness remains unverified.
No test/static-check results or conceptual explanation accompanied this output; no broader success
or mastery claim is supported.

T004 closure: the learner delegated checks; mentor execution passed 163 unit tests plus Ruff and
mypy without fixes. Alongside learner profile inspection, this completes the configuration task.
It supports a configuration-identity demonstration; real-provider/extraction quality, independent
understanding and publication approval remain absent.

T005 teaching candidate: an atomic file publication cannot also commit a SQLite association.
Temporary-filesystem tests observed retained partial bytes after abrupt child exit, unreferenced
complete orphans after sync failure and preserved existing artifacts on collision. Mentor execution
passed 46 artifact cases and all 209 unit tests with Ruff/mypy. Learner approved task scope; final
review and independent explanation remain pending. No hardware durability or extraction claim follows.

T005 review is now explicitly approved and the bounded task is complete. Retain mentor attribution
for code/checks and learner attribution for review. Independent explanation, database atomicity,
hardware durability, extraction quality and publication approval remain unestablished.

T006 teaching candidate: a successful file write and a candidate JSON shape cannot independently
publish a successful attempt. Disposable database tests demonstrate deferred commit-time rejection
of either half, rollback after injected publication failure and immutable retained records. Mentor
execution passed 239 total tests, including 30 storage cases, plus Ruff/mypy. Learner approved scope;
final review and independent explanation remain pending. No runtime migration, extraction-quality,
provider-readiness or publication result is claimed.

2026-10-19: T006 review is approved. T007 teaching candidate: unknown token usage must stay null,
while a measured zero remains zero. Safe logs can link private observable input/output artifacts
without duplicating their content. Mentor checks passed 30 tracing cases and 269 total tests plus
Ruff/mypy, including retained evidence after sink/event failures. T007 review and independent
explanation remain pending. This is software observability evidence, not real extraction quality,
provider readiness or approval to publish a teaching artifact.

2026-10-19: T007 review is now approved. This completes the guided tracing task against retained
technical evidence; independent explanation remains unassessed. T008 is only proposed. A future
example can distinguish valid source geometry from evidence that actually supports a field value;
no geometry implementation or new result exists yet.

2026-10-19 T008 teaching candidate: transforming only two opposite corners can miss the enclosing
box under an affine shear; transform every vertex and verify the inverse. Supplied context tokens
also require a narrower text universe than an entire recognized region. Mentor verification passed
74 synthetic evidence cases and all 343 tests plus Ruff/mypy. A valid citation to 0.00 as a vendor
name illustrates the remaining semantic gap. Review/independent explanation and real adapter
overlay evidence remain pending; no extraction-quality or publication claim is supported.


2026-10-19 T008 closure: learner approved implementation review against retained passing evidence.
Independent explanation and real overlays remain unassessed. T009 is proposed only; a future
teaching example can contrast missing tax, printed zero and unsupported precision without changing
source meaning. No normalization result or publication approval exists yet.

2026-10-19 T009 teaching candidate: scale checks cannot determine whether 1,234 means one point
two three four or one thousand two hundred thirty-four. Compare interpretations before checking
monetary precision. Another synthetic test preserves a large Decimal-string amount even with
context precision set to two. Mentor checks passed 70 normalization cases and all 413 tests plus
Ruff/mypy. Learner review/explanation remain pending; no measured extraction quality or publication
approval is established. Original snippets, including whitespace and punctuation, remain inspectable.


2026-10-19 T009 closure: learner approved review against retained passing evidence. Independent
explanation and measured extraction quality remain unassessed. T010 is proposed only: independent
observable fixture labels can expose bugs that shared normalization would hide. No generated
source/label inspection or new fixture result exists yet; publication remains a separate decision.


2026-10-19 T010 teaching candidate: hash-stable fixtures can still have bad geometry. A native
text-crop check caught header-caption contamination despite passing reproducibility tests; spacing
was corrected without weakening labels. Independent observable facts preserve missing/zero,
ambiguous, wrong printed and unreadable meanings. Eighteen fixture cases and all 431 tests plus
Ruff/mypy passed; mentor PDFium visual QA covered thirteen source pages and selected overlays.
Learner generation/all-source review, independent explanation and extraction quality remain pending.
Do not present this development corpus as an independently isolated benchmark or publish it yet.


2026-10-19 T010 generation update: learner approved implementation and explicitly delegated local
set generation. Mentor generated twelve sources/thirteen pages and verified the committed
reference plus source/preview/label hashes. Visual label acceptance and independent explanation
remain pending; reproducible bytes do not establish label correctness or extraction quality.

2026-10-19 T010 closure: learner accepted the generated visual review with no disagreements
reported. Retain mentor attribution for generation/verification and learner attribution for review.
T011 is only proposed: matching rows using correct amounts can inflate apparent accuracy, so the
approved description/order matcher must be frozen first. No scorer result, independent explanation,
measured extraction quality or publication authorization is established.

2026-10-19 T011 teaching candidate: duplicate rows can align perfectly while both have wrong
amounts. The frozen source-order matcher records alignment 2/2 and correct rows 0/2 for swapped
amounts instead of searching for an answer-compatible pairing. Forty-seven scorer cases and all
478 software tests plus Ruff/mypy passed under mentor delegation. Complete failure denominators,
empty-slice 0/0 metrics and simulated/real intersections prevent misleading summaries. Learner
review/explanation and measured extraction quality remain pending; publication is not authorized.

2026-10-19 T011 closure: learner approved implementation review against retained software checks.
Frozen scorer semantics are unchanged; independent explanation and real extraction quality remain
unassessed. T012 is proposed only. A future native-adapter example can show why preflight dimensions
and post-decode checks serve different purposes; no new adapter or overlay result exists yet.

2026-10-19 T012 teaching candidate: valid transforms alone did not preserve rotated words; the
word extractor's segmentation direction mattered. Pixel checks exposed that difference without
weakening expected text. Plain PNG EXIF inspection can also consume the decoder before verify;
alpha must composite onto white to avoid exposing invisible RGB. Sixty-three adapter cases and
541 total tests plus Ruff/mypy passed. Nine calibration sources/ten overlays were generated under
delegation and verified, with mentor visual QA. Learner acceptance/explanation and real extraction
quality remain pending; no publication authorization is established.

2026-10-19 T012 closure: learner asked what to inspect, received concrete box/source/rotation/crop
checks, and approved the native audit and implementation. Retain mentor attribution for code,
generation and checks, learner attribution for review, and the unassessed explanation gap. T013 is
proposed only: identical source bytes and distinct upload/document identities are a future teaching
example. No ingestion, extraction-quality or publication outcome exists yet.

2026-10-19 T013 teaching candidate: a renamed upload can keep the exact same content hash and
original artifact while receiving a distinct document ID and its own filename/history. Actual test
receipts demonstrate three documents sharing one original. Controlled metadata failure retains a
file orphan without an accepted document. Forty-three ingestion checks and all 584 tests plus
Ruff/mypy passed under mentor delegation, with only disposable DB migrations. Learner review and
independent explanation remain pending; no runtime ingestion, extraction-quality or publication
claim follows from these software results.

2026-10-19 T013 closure: learner approved implementation review; retain mentor attribution for
43 ingestion/584 total tests and Ruff/mypy verification. One stored original can support three
upload identities without merging their history. Independent explanation remains unassessed.
T014 is proposed only: a second source-backed invoice number differs from a repeated page heading;
continuation evidence must support one document across pages. No classifier or recognition-quality
result exists yet, and publication remains a separate learner decision.

2026-10-19 T014 teaching candidate: repeated invoice headings are compatible with a single document,
whereas distinct source-backed numbers identify a detected bundle. A headerless continuation needs
observable page relationships; filenames and fixture metadata cannot supply them. Recognition-only
word assembly preserves exact original spans rather than creating synthetic evidence. Tight label
boundaries prevent numbering becoming number + ing. All 72 boundary/656 total software tests and
Ruff/mypy pass. Retained false alarm and identifier-collision miss show why this is not universal
recognition. Learner asked to continue implementation, without a prediction answer; review,
independent explanation and real quality remain unassessed. No publication authorization.

2026-10-19 T014 closure: learner accepted implementation review after the handoff disclosed a
reference-header false alarm and same-identifier miss. Retain mentor attribution for 72 boundary
cases/656 total tests and static checks; independent explanation and real quality remain unassessed.
T015 is proposed only: printed total extraction must preserve a wrong printed value, and legitimate
identical rows need separate source identities. No field-mapping result or publication exists yet.

2026-10-19 T015 teaching candidate: two identical Steel bolt rows retain different source anchors
and IDs; an incorrect printed total remains 999.00, while missing tax and printed 0.00 retain
separate meanings. T009 alternatives differ from fragments within one name, so the host composes
text with real spans and an explicit rule instead of inventing a region. Common normalized fields
also need strict domain validation at final assembly. All 46 rules/702 total tests and Ruff/mypy
passed under delegation. Unsupported rows fail with no proposal. Optional prediction unanswered;
learner review/explanation and real-corpus quality remain unassessed. Publication is not authorized.

2026-10-19 T015 closure: learner accepted implementation review against retained 46-rules/702-total
checks, wrong-total/missing-versus-zero-tax and duplicate-row examples. Attribute code/checks to the
mentor and review acceptance to the learner; independent explanation and real quality remain
unassessed. T016 is proposed only: a future ownership example must show why worker lock inheritance
matters after supervisor death and why timeout reporting needs actual process termination/reaping.
No supervision or end-to-end extraction outcome has been measured yet.

2026-10-19 T016 teaching candidate: close versus unlock matters when a worker inherits the same
open-file lock description. Clean and abrupt supervisor exits leave the inode busy until the
surviving worker exits. Actual child timeout checks assert termination/reaping; timing alone is
insufficient. File publication and SQLite success remain separate: rollback retains an orphan,
while a lost response after commit preserves saved success for inspection. All 21 integration/723
total tests and Ruff/mypy pass. A real native synthetic proposal preserves wrong printed values
and duplicate rows; this is not corpus accuracy or independent learner implementation. Learner
review/prediction/explanation remain pending; no publication authorization.

2026-10-19 T016 closure: learner accepted the implementation review; no teach-back answer was
provided. Prior pending-review notes are superseded. A future T017 teaching example will distinguish
HTTP receipt/inspection from extraction outcome and from semantic correctness. Its planned API
contract checks and saved-result scoring harness are not existing execution or quality evidence.

2026-10-19 T017 teaching candidate: HTTP 201 means a container was received, 202 means a durable
attempt was accepted under ownership, and 200 on polling means inspection worked. Inspect the
recorded processing state, complete proposal and field evidence separately; approval is always
unavailable. An expected fault may pass an error-behavior check while its extraction remains failed.
Wrong fields remain scored failures even if the report command exits 0. A discovered Ctrl+C race
shows why printing an ID is insufficient without coordinated cancellation/state recording.
55 interface / 778 total tests and static checks pass; this is mentor evidence. No independent
answer or corpus-quality claim exists, and the learner's implementation review remains pending.

2026-10-19 T017 closure: learner accepted implementation review; the prior pending-review note is
historical. No independent explanation was supplied. The proposed T018 teaching example will let a
reviewer select a proposal field and inspect its page/raw text while textual labels distinguish
extracted from approved. Browser inspection and keyboard acceptance have not occurred yet.

2026-10-19 T018 teaching candidate: select printed 999.00 and inspect its actual source; printed
zero, missing tax and an ambiguous date retain different meanings. A complete page/unit proposal
can contain unresolved fields and still cannot grant approval. Evidence/reference controls must
keep the chosen attempt/page, and asynchronous reads must ignore stale navigation responses.
A real publication-boundary read race survived an initial full-suite pass; controlled reproduction
and a narrow terminal re-read established the fix while persistent inconsistency stays rejected.
Mentor pointer/keyboard/zoom/viewport checks and 791 tests are execution evidence. Learner visual
acceptance, independent explanation, corpus quality and expanded OCR overlays remain unestablished.


2026-10-19 T018 closure/T019 proposal: learner accepted the source/proposal visual and implementation
review. Earlier pending-acceptance notes are historical; no independent explanation was supplied.
The next teaching example distinguishes capability failures (scan with no OCR or unsupported layout)
from wrong predicted fields, and both from successful expected-error behavior. Preserve all intended
cases in denominators. A saved-result scorer is not a corpus runner: first retain actual attempts,
then project independently generated development labels in a separate operator process. Frozen score
semantics and unknown semantic-support measurements remain unchanged. No T019 execution has occurred.


2026-10-20 T019 implementation: source identity, extraction outcome and expected printed facts have
separate ownership. The driver serially invokes real native services using source-only inputs;
its later operator preparation projects independently generated values/statuses without calling
the normalizer. Keep original/projected label hashes and unchanged predictions. A complete batch
receipt can include failed extraction; dev/smoke reports retain every intended case. Cancellation
and an exception after publication require distinct retained evidence, without made-up terminal
predictions. Synthetic acceptance tests these contracts and source lookup; it does not measure
the accepted corpus. Actual outcomes and the learner's explanation remain pending.


2026-10-20 actual T019 checkpoint: execution_complete means all intended outcomes were retained,
not that any document succeeded. Nine native unclassifiable_document outcomes and three scan/image
no_usable_text outcomes yielded zero candidates while all 12 predictions remained in the batch.
These are observed technical capability/recognition failures; there are no candidate field values
to call wrong predictions. Independent scoring must still include every case. Label preparation
is the separate next operator step. Learner execution is observed; explanation remains unassessed.


2026-10-20 preparation checkpoint: independent expectations can be projected for scoring without
changing saved predictions. Learner preparation retains the original prediction hash and all
12/ten memberships. Metadata checks do not prove label correctness or measured extraction quality;
the separate evaluator must verify and score inputs. Coding context has seen only hashes and
metadata, not dataset expected values or private labels. Reports and learner explanation are pending.


2026-10-20 scored baseline: exact success is 0/12 dev and 0/10 smoke, with every intended failure
retained. Field/status zeros include upstream failures, not independently observed wrong candidate
values. Row precision is undefined because no rows were proposed; zero unsupported fills likewise
cannot establish useful accuracy. Report generation/input integrity, extraction completion and
semantic correctness remain separate claims. Learner executed both scoring commands; report review
and independent explanation remain pending. Preserve native-recognition and scan limitations.


2026-10-20 T019 closure: learner accepted the retained baseline and guided implementation review.
Independent explanation remains unassessed. The next OCR checkpoint separates native ARM64 wheel
availability, installed imports, verified local model assets, bounded real inference and source
geometry from business-field correctness. None implies the next. Official documentation can justify
a candidate experiment; only observed local probes establish its compatibility. The T020 proposal
keeps asset downloads outside runtime and actual provisioning learner-owned unless delegated.


2026-10-20 T020 implementation: explicit local model directories, hashes and versions prevent
an absent engine from quietly selecting a different experiment. Keep detector regions when
recognition is empty or low score; confidence is not field correctness. Raw pixel polygons are
not canonical source alignment. A page deadline must include imports/model setup/inference,
and denied cleanup must retain a failed outcome even when the leader is reaped. Mocked SDK
checks and 899 deterministic passes establish software contracts; the one real test is excluded
until learner provisioning. Lock generation, actual assets/inference and explanation are pending.


2026-10-20 T020 resolution example: learner generated the actual 87-package lock; mentor verified
43 additions, unchanged prior versions and matching local wheel tags. Distinguish metadata
compatibility from installed native imports and working OCR. --no-build still allows editable
project packaging (verified in installed uv help). Sync, assets and real inference remain pending;
this is guided execution, with no independent explanation or readiness claim.


2026-10-20 correction: the previous --no-build/editable explanation was too strong. Learner
execution failed on the project distribution. Mentor reproduced it offline and verified the
project-only --no-binary-package exception against tagged source and a successful dry-run plan.
Distinguish help wording, resolved installation planning and actual installation. No install or
real OCR readiness follows from this diagnostic check; understanding remains unassessed.


2026-10-20 T020 installed environment: learner successfully synchronized 43 optional packages
and rebuilt the local editable project. Mentor metadata comparison matches the lock; colorama
is legitimately inactive here. Next distinction is installed distributions versus successfully
loaded native libraries. Import check is supplied but unexecuted; model readiness remains unknown.


2026-10-20 T020 import evidence: learner loaded all five native/provider modules. A ccache
warning can coexist with successful import and does not establish a compilation requirement
for this check. Next evidence is actual model archive bytes/hashes and safe extracted-file
inventory, then real model construction/inference. Readiness and independent understanding
remain unestablished; model downloads are still learner-owned and pending.


2026-10-20 T020 model provenance: learner downloaded 12,943,360 archive bytes; mentor matched
actual hashes and validated members/model names without extraction. Six files expand to
12,917,608 bytes. A checksum binds later extraction to inspected bytes; it is not a publisher
signature or model accuracy check. Profile inventory and actual inference remain pending.


2026-10-20 T020 inventory distinction: learner froze six exact model files into a read-only
profile and mentor independently matched hashes to archive members. Declared configuration
is reproducible but still unverified for inference. Next measurement is actual CPU model
construction and both English text lines/polygons within the owned-worker budget.


2026-10-20 T020 diagnostic distinction: FileExistsError on a retry does not erase the earlier
real forbidden-spawn failure. Imports can pass outside controls while SDK startup conflicts
with the controlled worker. Two exact optional tool queries can use process-free path lookup
without permitting executable invocation. Nine new synthetic regressions and 908 total passes
do not certify the real retry. Source must remain unchanged during identity-bound integration
tests; one failed verification run demonstrated this before a clean rerun passed.


2026-10-20 T020 debugging evidence: the first startup patch did not resolve actual controlled
compatibility. A generic error code names a policy failure but not its caller. Bounded known
library module/line diagnostics can improve debugging without logging arguments, paths or
frame locals and without permitting execution. Their synthetic checks cannot replace the
next actual measurement. Both failures remain preserved; learner understanding unassessed.


2026-10-20 T020 measured diagnosis: v3 identifies the core AVX subprocess fallback. Native
ARM64 permits an architecture-derived negative x86-feature answer without executing shell
commands. That derived predicate is not a measured process result; record the policy identity.
Lazy imports matter: a startup shim must cover explicit runtime loading before construction.
928 synthetic passes establish code behavior, while actual model compatibility still awaits v4.


2026-10-20 T020 actual outcome: learner's v4 real check passed; mentor verified exact text,
raw drawing and reproducible identities. This now supports local engine/model compatibility
on one straight English image, alongside retained failed startup runs and 928 separate
synthetic checks. It does not prove coordinate-transform alignment or corpus/field accuracy.
Learner review is still required; independent explanation remains unassessed.


2026-10-20 T020 review accepted: learner approved the passing real raw-polygon result.
The next geometry proposal distinguishes actual OCR pixel coordinates from displayed-page
coordinates, retaining transforms and explicit orientation provenance. Geometry and bounded
trial orchestration are not yet implemented. Review acceptance is not independent mastery.

2026-10-20 T021 approved implementation: reflection then rotation has an explicit order;
all four vertices of a skewed quad are needed before an enclosing box. Already-normalized
pixels use their complete existing map once. Four requested orientations share one page
deadline, not four separate budgets; raw observations and failed/not-started trials remain
diagnostic evidence. Mentor verified 60 new deterministic cases / 988 total plus static checks,
including owned-worker faults. No actual T021 OCR/audit or learner visual decision yet.
Guided explanation is offered here; independent learner prediction/explanation is unassessed.


2026-10-20 T021 measured geometry: learner real six-case test passed in 35.78s. Original
source/display pages intentionally retain cardinal rotation while OCR inputs are corrected;
EXIF mirrored sources become upright display pages through their one recorded transform.
Actual raw/source/display boxes align visually in mentor inspection and all file/identity
joins match. This is one layout under six transformations, not independent layout coverage.
Learner visual acceptance and independent explanation remain unassessed. Equivalent floating
composites differed at 1.11e-16 in readback; numerical comparison changes no coordinate bounds.


2026-10-20 T021 review accepted: learner explicitly approved the real six-case visual/
implementation checkpoint. Six transformations of one layout do not establish general
layout or corpus accuracy. The next proposed routing task distinguishes each page's
native-text usability from the document's overall text layer; retain both observations
when OCR is needed. Native acquisition and OCR cannot each receive a fresh page deadline.
T022 remains proposed only; independent learner explanation is unassessed.


2026-10-20 T022 implementation: a usable first-page text layer says nothing about an image-only
second page. Versioned native signals decide each page; OCR retains its null/empty/low-score
regions and exact token spans in source coordinates. Native plus OCR share the page deadline.
A killed parent must close rather than unlock inherited ownership; the live child still blocks
a new runner. Journal rows have terminal transitions rather than mutable progress snapshots;
append-only artifacts/events retain intermediate acquisitions. Mentor's 44 new / 1032 total
deterministic passes establish these software contracts. Actual mixed-page and independent
learner explanations remain unobserved; the next drill separates routing from classification.


2026-10-20 T022 actual evidence: native text on page one did not hide the raster second page.
The saved reasons selected native then PaddleOCR, retaining the empty native observation
and exact OCR lines. Four worker exits of zero mean their jobs completed; the rules mapper
still reported unclassifiable_document, so the attempt has no complete candidate. Page
observation success and document extraction success are separate gates. Mentor inspected
word boxes on page one and line boxes on page two; learner acceptance/explanation is pending.
This is a single technical routing fixture, with no corpus-quality or mastery claim.


2026-10-20 T022 acceptance: learner approved visual/implementation review. Page routing and
document correctness remain separate; the two-page technical fixture still has no candidate.
T023 proposal: identical description and amount can describe two real purchased items. Only
explicit source continuity may join fragments; repeated table headings are coverage-bearing
context, not duplicate items. Joining must retain each contributing page and exact source span.
These are mentor explanations; learner independent understanding remains unassessed.


2026-10-20 T023 implementation: a row's identity comes from its source anchors and host order,
not equality of description and amount. A supported Steel/coated join keeps both source pages
and separate raw spans; numeric fields cite page two alone. Removing the closing marker fails
with no proposal. A partial row is not evidence that all missing cells should become zero.
Explicit English framing is a limited recognition heuristic; the 42 new synthetic cases and
1,074 total passes do not measure corpus accuracy. Learner prediction was invited; independent
explanation remains unassessed and implementation acceptance is pending.


2026-10-20 T023 acceptance: learner accepted the source-based continuation implementation.
This does not assess independent explanation. T024 separates observing alignment, accepting
that evidence gate, enabling OCR mapping and measuring a baseline. A whole OCR line containing
several table headings cannot yield separate column boxes merely by splitting its text.
Retain unsupported geometry as a failure; do not manufacture word boxes or tune the frozen scorer.


2026-10-20 T024 tooling: a hash-valid saved pack can still have displaced evidence or unsupported
row mapping. Receipt/typed/transform checks establish identity and software consistency; human
review checks the printed anchor. Ten primary entries combine six native and four cardinal OCR
observations, with eight supplementary entries. Related rotations are calibration coverage, not
independent layout families. Do not copy old visual flags into current acceptance. The 29 new
contract tests and 1,103 total passes do not measure OCR corpus field accuracy. Optional learner
explanation remains unassessed; permanent assembly/review are next.


2026-10-20 T024 assembled evidence: learner ran the collector; mentor verified saved bytes and
identity joins. A manifest hash identifies this precise review snapshot. It does not answer
whether a box encloses the right printed value. Compare original and overlay for each primary
anchor, including page and rotation/crop. All ten decisions remain unreviewed; no new OCR or
corpus result and no independent conceptual understanding is established.


2026-10-20 guided review: the user's browser stacked the images vertically, so the earlier
left/right instruction did not match that view. The two screenshots show aligned native word
boxes and OCR whole-line boxes. OCR detected TOTAL USD 246.80 as one source region; selecting
246.80 in text does not provide a tighter measured box or column positions. Learner asked for
clarification then accepted the ten-entry audit in aggregate. This is guided acceptance; no
independent explanation or entry-by-entry narration was observed.


2026-10-20 audited baseline teaching note: calibration acceptance enables a declared method path;
it does not make extracted totals or tables correct. An exact text slice 246.80 may cite the
measured whole OCR line, while that line still provides no measured four-column geometry. Keep
the two meanings separate in mapper output and failure behavior. Hashes join review/geometry/lock
and saved predictions; operator-supplied hashes do not cryptographically authenticate a human.
52 new tests and 1,155 full deterministic passes remain distinct from the pending real twelve/ten
case measurements. Learner owns the next actual extraction/preparation/scoring checkpoints;
independent explanation and corpus improvement remain unassessed.


2026-10-20 actual baseline example: execution_complete=true means all intended cases received
outcomes. Twelve failed classifications and zero candidates can coexist with thirteen observed
pages and 28 successful workers. OCR text on three formerly unread sources measures acquisition,
not correct invoice fields. Preserve those failures through independent preparation and all-case
scoring. Learner ran the real batch; mentor readback is verification, not independent mastery.


2026-10-20 preparation distinction: a READY receipt with twelve cases proves the preparation
process completed its contract checks, not that extraction is correct. Metadata joins can show
the same predictions and declared independent expectations were retained. Scoring is a separate
learner command; all failed classifications stay in both denominators. Independent conceptual
explanation remains unassessed.


2026-10-20 negative result teaching example: all report members remain even when every document
fails. Both exit-1 reports were saved correctly. Zero unsupported fills with no candidates is
not evidence of accurate extraction; row precision is undefined at 0/0. Actual OCR acquisition
improved, but exact-document correctness did not. Learner owns final review; independent
explanation remains unassessed.


2026-10-20 accepted baseline: learner approved T024 with its recorded failures intact. A completed
baseline task can document zero successful documents and still provide the required frozen
comparison evidence. This does not resolve classification or establish field accuracy.
Independent conceptual explanation remains unassessed.


2026-10-20 T025 learning checkpoint proposed: if each failed unit can be replaced by fresh units
after an answer, a two-call cap per unit can become unbounded retries. Freeze complete source
ownership and context before inference; a repair keeps the same universe. This explanation is
mentor-proposed design, not independently demonstrated learner understanding.


2026-10-20 T025 review example: printed `Total: 12.00` can be cited as a supplied handle and
span 7:12. A model proposal contains no trusted box or normalized monetary value. The host keeps
source identity and text separate. A repair uses the same frozen unit, so it cannot gain extra
primary source by repartitioning a failure. Actual two-call scheduling remains later work.
74 new tests and offline resources verify contracts only; real counting/compatibility and
independent learner explanation remain unassessed.


2026-10-20 T025 accepted: complete source coverage and span/shape contracts are verified software
behavior. Actual model counting/transport compatibility remains a later experiment. Learner
accepted implementation review; conceptual explanation and full Extract readiness remain unassessed.


2026-10-20 T026 learning prompt: a new extraction schema and 1024-token output reserve change
what must fit inside 4096 tokens. Count the actual wrapped input and verify backend agreement;
do not inherit a passage task verdict. A cancelled client does not prove the independently
running model service stopped computing. These are proposed boundaries; actual compatibility
and independent learner explanation remain unassessed.

2026-10-21 T026 implementation: the learner approved the bounded task; mentor drafted and verified
standalone tooling with 66 new / 1,295 total deterministic passes and static checks. Actual counted
input includes instructions/schema/source/prior plus the pinned wrapper and declared BOS allowance;
local/backend agreement must be observed under the new 1,024 output reserve. Simulated boundary
tests and native library installation cannot establish that agreement. Source roles also matter:
the same amount printed as subtotal and total is not interchangeable evidence. Owned helper
cancellation closes its I/O and reaps it; independent backend compute cessation stays unknown.
No real model/tokenizer was used. Next is genuine learner lock generation and diff review;
actual probes, final implementation review and independent explanation remain pending.


2026-10-21 T026 lock checkpoint: learner generated 89 packages; mentor verified two additions,
retained pins/artifacts and compatible tokenizer wheel. A universal lock can contain an inactive
Emscripten-only dependency that will not install on macOS. Resolution, platform selection,
installation, native import and actual model compatibility are separate observations. Sync/probes
remain pending; independent conceptual explanation is not inferred.


2026-10-21 T026 installed metadata matches the reviewed pins, including tokenizer 0.23.3 and the
retained OCR trio. Distribution metadata can be inspected without loading a native extension.
A successful sync does not prove native import or real model compatibility. Learner import check
is next; conceptual explanation remains unassessed.


2026-10-21 T026 learner native import passed at 0.23.3. Loading the native library is distinct
from loading the frozen tokenizer assets and reconciling counted input with the backend. Next
is metadata-only identity inspection; actual inference compatibility and explanation are pending.


2026-10-21 T026 identity matches do not yet prove counts or output compatibility. Learner loaded
local tokenizer assets and inspected runtime/model metadata; mentor independently verified the
asset-derived counting/wrapper hashes. Actual extraction rendering, backend count agreement,
termination, schema/repair and cancellation remain to be measured by the finite real_model probe.


2026-10-21 T026 actual counterexample: Vendor: ACME [5:10] is r: AC; ACME is [8:12]. These are
half-open character offsets. The model's wrong selection still fits valid JSON and reference
bounds. Counts match and output ended normally, so those checks cannot certify field semantics.
Four actual generation calls were retained; the harness stopped before the remaining probes.
Optional diagnostic checkpoint offered; independent learner explanation remains unassessed.


2026-10-21 T026 revision experiment: Code: ZX-8 selects ZX-8 with [6:10]; Tag: Åβ selects two
Unicode characters with [5:7]. These unrelated examples teach indexing rather than supplying
probe answers. Added instructions consume input tokens and must be counted for initial and repair.
Default v1 bytes remain frozen, while selected template hashes/revision distinguish the experiment.
15 new cases and 1,310 total deterministic passes verify software contracts; actual improvement
and independent learner explanation are unmeasured.


2026-10-21 offsets-v2 produced s0–s3 although the source universe supplied e0–e3. Strict membership
correctly rejects them. Even its first in-bounds response still selects wrong text. Proposal only:
exact quote plus allowed handle, with host offsets only for one exact occurrence. Mechanical
anchoring can still select the wrong semantic field; semantic checks remain necessary. No learner
independent explanation or actual quote-contract result is claimed.


2026-10-21 quotes-v3: a model quote selects a substring; deterministic code checks exact unique
occurrence, including overlaps, before constructing offsets. No fuzzy/trim/normalization or first
match choice. Unicode code-point positions preserve decoded source characters. Required null text
remains region evidence only for uncertain statuses. A quote can be unique and still name the wrong
semantic field, which independent literal/role checks reject. 49 new cases verify mechanics and
trace/revision contracts; actual model compatibility and independent learner explanation are pending.


2026-10-21 quotes-v3 counterexample: Bolt 2 is an exact unique source quote, yet the expected
item description is Bolt and quantity is 2. The two proposed fields overlap. Mechanical anchoring
therefore cannot certify role boundaries. Header literals passed on this synthetic unit. A bare
unlabelled row is a limited diagnostic; a proposed separately labelled source control must keep
old failures and expectations visible. Independent learner explanation remains unassessed.


2026-10-21 labelled diagnostic: a printed column label supplies information absent from the bare
row. Selecting that distinct source is an experiment, not a correction to prior model output or
expected literals. Exact anchoring can still yield an overinclusive field. New deterministic
checks reject that overcapture without trimming, while revision-bound proof prevents a labelled
result from standing in for the original source. Actual control and learner explanation pending.


2026-10-21 actual labelled control: printed source labels accompanied correct separation of
Bolt from quantity 2 in both rows with the same model and quote contract. This single controlled
measurement supports compatibility on that labelled source; it cannot prove unlabelled extraction
or general accuracy. Seeded syntax repair is distinct from recovering a real model mistake.
A terminated/reaped client helper does not establish that the model server stopped compute.
Learner explanation of these distinctions remains unassessed.


2026-10-21 final T026 acceptance is a review decision on bounded implementation and measured
labelled compatibility. It does not establish independent understanding or broader extraction
accuracy. Preserve the distinction among software tests, the actual synthetic control and later
corpus evaluation. Learner accepted review; conceptual explanation remains unassessed.


2026-10-21 T027: JSON validity and field/source meaning differ. A malformed response can be eligible
for the one repair; a complete response citing Vendor instead of ACME can pass mechanical contracts
and still fail an independent semantic expectation. Do not correct that choice from labels.
Missing rows are coverage failures; they cannot be hidden by publishing a subset as complete.
Two printed identical rows retain distinct anchors and host IDs. Explicit ambiguity/unreadability
remains unresolved even if a selected string parses. Independent learner explanation unassessed.


2026-10-21 learner acceptance closes T027 implementation review. It does not demonstrate an
independent explanation of repair eligibility, verify actual corpus behavior or resolve process
lifecycle limits. Keep those evidence categories separate when describing project progress.


2026-10-21 T028: unreadable printing can have an observed region and geometry without tokens or
a recognized value. Missingness requires complete coverage; zero requires printed evidence. A
serialized USD assertion is not proof that its source says USD. Rechecking source normalization
rejects mismatched values/provenance without guessing an interpretation or rounding precision.
Independent learner explanation remains unassessed; fixed-span checks are contract evidence.


2026-10-21 T028 review acceptance closes implementation review, not independent understanding or
real extraction-quality measurement. The broad regression permission failure stays visible even
though its unchanged isolated rerun passed. No uncertainty is converted to a value by approval.


2026-10-21 T029: readable source text can still fail a conservative boundary rule. A number label
and its value may be separate geometric runs even on one printed line. Fixing that association
is a classifier policy change, not a model-temperature adjustment. The model cannot be evaluated
if it is never invoked. Keep twelve blocked cases, zero requests and unknown model quality separate
from previous measured rules scores. A valid schema can select a wrong source; scripted acceptance
controls demonstrate retention, not real accuracy. Source coverage/grouping must be frozen before
answers so retries cannot silently receive extra units. Independent explanation is unassessed.


2026-10-21 T029 extension: pairing text runs on one baseline and associating a label with a value
below it are different recognition policies. A remote type heading also changes the association
assumption. Check actual coordinates before proposing a direction; preserve the failed rule when
it does not fit. Source-only declarations contain identities/groups/roles/context rather than
answers. Their digest freezes coverage before inference. Copying historical observations into
a new mapping attempt requires explicit artifact/attempt joins and ordinary pending-observing
transitions; it cannot reopen the old terminal attempt. Independent explanation remains unassessed.


2026-10-21 source groups and model answers: a declaration identifies which source regions belong
to header/table/totals units and each printed row. It contains no expected amount or status.
Column-heading tokens can provide actual source context to a table unit while their primary
coverage remains in a header unit. Footer/continuation text must remain covered without inventing
an item row. Complete coverage and correct provenance cannot resolve a failed boundary rule or
prove a selected value. Mentor draft remains unreviewed; independent explanation unassessed.


2026-10-21 vertical-v3 eligibility: finding one supported boundary in nine saved cases says only
that those cases pass that versioned recognizer. A nearby field label may also fit an alphabetic
identifier grammar and geometric window; retaining ambiguity avoids an arbitrary choice. All
source groups stay fixed before outputs. Nine eligible cases do not mean nine correct extractions,
and three skipped cases remain part of the twelve-case evaluation. Understanding unassessed.


2026-10-21 grouping review: a printed item may occupy several source regions. Office and supplies
can be separate words, yet their quantity/unit-price/line-total regions must share one table
group. The next printed item belongs to a different group. This confirms declared source
selection before inference, not the correctness of any future model answer. UUID/box metadata
needs no manual arithmetic during this review. Independent explanation unassessed.


2026-10-21 delegated visual review confirmed source grouping across all13 pages: one row per
printed item, including one item on each page of dev-009. Missing tax and printed zero remain
distinct source facts; ambiguous dates, wrong printed totals, comma decimals, negative values
and unreadable source text are retained without correction. This review fixes input selection
before inference; it supplies no expected model answer. Mentor execution, understanding unassessed.


2026-10-21 real T029 illustrates shape versus semantics. A missing-tax response cites100.00 from
subtotal and is rejected; a multipage table response repeats group0 and includes heading context
as extra rows, failing coverage. Accepted vendor references can still select only part of a name
or include INVOICE. Zero-tax evidence and an ambiguous null date survive, as does a printed999
total without arithmetic substitution. Source inspection is not a frozen-scorer result. These
are learner-run model observations with mentor diagnosis; independent explanation unassessed.


2026-10-21 task acceptance and document correctness remain separate: final T029 review closes a
bounded investigation while leaving semantic errors and unscored accuracy visible. A successful
local helper exit proves its observed lifecycle, not that every descendant or independent backend
computation has stopped. T030 will verify bounded owned-worker behavior after separate approval;
abrupt ownership recovery remains later T031. Independent learner explanation unassessed.


2026-10-21 T030: an exited/reaped leader can leave a TERM-resistant descendant with the inherited
processing lock. The supervisor must address the known group and observe cleanup. A denied signal
is not proof of termination. Cancellation can arrive after candidate validation but before commit,
so transaction-boundary checks matter as well as stage checks. A typed stop may be wrapped by the
journal; restore the recorded guard cause after rollback without weakening storage errors. Model
and orientation clock controls test budget propagation, not real provider timing. Understanding
remains unassessed; all implementation/verification here is delegated mentor work.


2026-10-21 T030 verification scope:1,549 passing observations across a broad run and an isolated
rerun are not one uninterrupted green run. A generated-helper receipt proves only its recorded
lifecycle; typed cleanup uncertainty must remain visible when the OS denies a signal. Current
owned-group tests include an unrelated sentinel that stays alive and inherited-lock release after
cleanup. Neither supports killing an independent provider or claiming remote computation stopped.


2026-10-21 final T030 acceptance closes its bounded review, not every worker-lifecycle concern.
A replacement supervisor must acquire the stable inherited lock before deciding old work has
ended; a dead supervisor alone is insufficient. Manual retry keeps a new linked attempt and
unchanged original/history. If future ownership plumbing changes adapter code, historical
compatibility artifacts stay immutable and a fresh source-bound proof is needed. These T031
concepts are proposal context, not demonstrated behavior or independent learner understanding.


2026-10-21 T031 controls show that a supervisor's file-lock descriptor must also be inherited by
its live helpers. Closing the dead supervisor's reference alone leaves the child's shared open-
file ownership intact; only after release may a replacement record interruption. Candidate file
rename precedes journal commit: a complete orphan remains unreferenced, while post-commit success
survives a lost response. Manual retry has a new linked identity. These are mentor controlled
process findings; learner drill/actual fresh proof and independent explanation remain pending.


2026-10-21 a source-bound proof becomes historical after its adapter bytes change even if the
model/profile/prompts are the same. T031's FD controls establish inherited local ownership in
fake helpers; a fresh actual labelled compatibility run separately checks current provider/code
compatibility. Neither measures twelve-document semantic accuracy or independent learner mastery.
Current deterministic full-run success also does not erase historical intermittent OS errors.


2026-10-21 learner executed the T031 interruption/publication controls and actual labelled
compatibility probe. Saved results distinguish pre-commit orphan files from committed candidates:
three interrupted originals have no candidate; the post-commit original remains succeeded.
Explicit retries preserve separate linked identities. A fresh proof now matches changed adapter
bytes, while the same model/profile and bounded labelled diagnostic remain the scope. Guided
execution and mentor readback are observed; independent explanation remains unassessed.


2026-10-21 T031 final learner review is accepted. Its controlled ownership/publication findings
and fresh actual labelled compatibility remain verified within their stated scope. The next T032
proposal separates untrusted source text from browser authority: a sentence requesting approval
must remain displayed data. That is proposed verification, not yet observed T032 behavior or an
independently demonstrated learner explanation.


2026-10-21 T032 source markup and approval instructions survive as native evidence and literal UI
text in a synthetic supported layout. A paragraph below the table initially produced an existing
unsupported_split_value failure, retained in evidence; supported field placement isolates the
browser exercise without broadening mapper scope. Mentor keyboard inspection reproduced focus
loss after a failed write and verified the alert-focus correction.63 focused cases and static
checks pass; full regression/learner review pending. No universal prompt-injection or browser
security claim follows from these controls; independent explanation remains unassessed.


2026-10-21 T032 final full regression passes1,617 cases with four actual-provider exclusions.
Controlled browser evidence verifies literal source markup, focused safe failed-write errors and
retained incomplete state. This is local application contract evidence; real provider accuracy
and corpus semantic errors are separate. Learner review and independent explanation are pending.


2026-10-21 delegated T032 final review is complete. Actual keyboard Retry focuses its safe error,
Tab continues to a source selector and Refresh retains incomplete history without replay. Source
script/URL/instruction content stays literal in the controlled native case.19 artifact hashes and
two original attempts verify after browser actions. These are mentor-observed checks under explicit
learner delegation; independent conceptual explanation and general external validity stay unassessed.


2026-10-21 T033 controls distinguish process failure from successful inspection of its retained
failure. They also reproduce why capability prerequisites belong before runtime construction:
otherwise unavailable dependencies can produce a misleading storage/operation failure.32 new/87
focused checks and static checks pass after the narrow CLI fix; full regression is pending.
Source-backed proposal completeness, command completion, correct fields and approval remain separate.
No independent learner explanation or actual OCR/model readiness is inferred.


2026-10-21 T033 final regression passes1,649 cases with four actual-provider exclusions. The saved
software matrix checks0/1/2/3/4/130 while retaining separate succeeded/failed/interrupted attempts.
Its overall pass reflects expected command semantics, not success of every extraction.35 member
hashes/current source identity verify in the mentor disposable run; permanent learner run and
independent explanation remain pending. No scorer/corpus or model-quality conclusion follows.


2026-10-21 learner executed the permanent T033 synthetic matrix. Saved process-incomplete exit1
and inspect-incomplete exit0 bind the same failed attempt/no candidate, illustrating successful
inspection versus failed extraction.35 members/21 artifact hashes and current identities verify;
cancellation's owned worker is recorded reaped/terminated. These are observed CLI/lifecycle
contracts, not corpus accuracy, business approval or independently explained learner understanding.


2026-10-21 T033 final learner review is accepted. Its command completion/processing/inspection
findings stay verified under existing scope, without implying field accuracy. T034 is proposed to
retain complete-denominator reports and compare compatible saved runs while preserving the row
matcher and label/scorer policy. This next reporting behavior is design only, not implemented or
measured evaluation. Independent learner explanation remains unassessed.


2026-10-22 T034 shows why report publication, extraction execution and exact-document correctness
are separate measurements. A wrong successful proposal keeps scorer execution0 but CLI evaluation1;
a comparison may complete0 even when the candidate is worse. Unknown usage remains null with
coverage, while a measured zero remains zero.39 new controls and frozen scorer checks are synthetic
software evidence; real corpus quality and independent learner explanation remain unassessed.

2026-10-22 T034 restricted regression passes1,686 tests in211.90s; six deselected are four real-provider
checks and both legacy wrong-value CLI parametrizations. Earlier focused run already passed the
correct-value case; wrong-value exit expectation remains a real protected-test conflict awaiting
explicit permission. No all-selected full green run is claimed. No source/test changes followed;
permanent learner drill/readback/final review remain pending. Understanding remains unassessed.


2026-10-22 approved T034 interface expectation now distinguishes correct evaluation0 from wrong
values1, while raw scorer execution and accuracy measurements are unchanged. Both controlled
cases pass. Test completion establishes this command contract; corpus quality is still unmeasured
by T034. Next inspect saved same-run deltas versus rejected source identities in the learner drill.


2026-10-22 learner T034 drill gives a concrete distinction: changed-run comparison returns0 while
exact correctness drops2/7 to1/7. Its operation completed; the synthetic candidate got worse. A
changed source identity returns2 with null deltas because the cases are incompatible. All93 hashes
and joins verify; known zero differs from six unknown measurements. Guided execution is observed;
independent explanation and actual corpus quality are unassessed. Final T034 review remains.


2026-10-22 T034 final review accepted after verified synthetic accounting. The next proposed
T035 measures actual retained initial runs; seven accepted model proposals are still not seven
correct documents. Preserved source/label/scorer identities support comparison, while different
boundary/processing policies limit attribution. No new accuracy measurement or independent
learner explanation is claimed during proposal drafting.


2026-10-22 T035 source preflight verifies the same13 pages and57 original/rebound artifact pairs
without opening independent labels or scoring. Real_adapter transport identity includes three
not-invoked cases, so retain per-case invocation outcomes. Same observations do not eliminate
boundary/grouping/code/prompt/normalization confounders.36 new/124 focused controls pass on fabricated
data; actual initial accuracy and independent learner explanation are still unassessed.


2026-10-22 T035 preparation preserves12 cases and ten smoke members. Seven mechanically accepted
proposals, five failed outcomes and26 retained calls are provenance, not field accuracy. Nine
attempted cases and three not_invoked cases remain distinct under real_adapter transport. Unknown
usage remains unknown; actual independent-label bodies stay outside ordinary mentor readback.
Next scoring will supply measured denominators. Independent learner explanation is unassessed.


2026-10-22 T035 measured model fields95/200 dev and75/160 smoke coexist with exact0/12 and0/10.
Seven/five accepted proposals all have vendor mismatches. Dev-012's Returned/Delivery omit the
rest of printed descriptions; frozen row correspondence counts two unmatched predicted rows,
eight unsupported filled fields and a larger field denominator. This metric is distinct from
independently audited hallucination. Source text and valid references still need full field meaning.


2026-10-22 T035 comparison succeeds with exact-document delta0. Dev field+95 also adds eight
denominator fields from unmatched predicted rows; smoke field+75 has unchanged denominator.
Baseline row precision is undefined0/0, so its ratio delta is null. Different mapper-schema, lock,
source-plan and processing versions remain provenance even with frozen scoring dataset/labels.
Measured partial agreement and comparison completion do not establish ready extraction or mastery.


2026-10-22 T035 final review accepted; measuring a negative baseline completes the comparison
task without repairing extraction accuracy. Next proposed T036 expands the benchmark only after
initial inspection. Original generator identity and initial bytes stay fixed. Protected-layout
preparation must occur outside ordinary readable context, with public hashes/counts and actual
access-control evidence. No expanded dataset or enforced boundary exists merely from this plan.


2026-10-22 T036 content note: twelve immutable source records can be copied into a larger version
without changing their generator identity. A parent/source digest and family/split membership can
be checked without reading expected field values. Those joins do not prove an external access
boundary: actual canary/principal/policy observations require separate retained evidence, and a
public validator still trusts the external operator. Temporary fake40-case assertions test the
validator only. Actual generation/visual/access checks and independent explanation remain pending.


2026-10-22 T036 measured preparation now has80 distinct sources and85 pages; page previews and
scan rendering masters are not extra source records. Each development family has20 sources with
10+10 formats.332 hash checks establish retained bytes/lineage, not correct labels or extraction.
Actual visual audit and restricted40/access evidence remain pending; independent explanation
unassessed. Initial twelve/ten baseline membership is unchanged.


2026-10-22 T036 review note: all85 source pages and visible overlays can be inspected without
opening independent actual label JSON. Boxes enclosing visible values and consistent two-page
continuations establish a source/overlay visual result. They do not show whether stored expected
values/statuses are semantically correct. Accepted delegated review and label-value audit require
separate evidence; no independent learner conceptual explanation was demonstrated.


2026-10-22 T037 content note: an80-case batch can complete with every extraction failed, and an
empty semantic queue must retain an undefined support rate. Document count, terminal processing,
field correctness, mechanically valid references and manually judged semantic support are distinct.
Interrupted/unknown publication leaves missing predictions while the dataset denominator remains80.
Development progress can continue with an explicitly deferred independent evaluation gate; it cannot
claim that gate passed. No account/system setup is required for this development measurement.


T037 measured default-native failure baseline:complete80-case execution and valid saved reports
coexist with0/80 correct documents. Zero unsupported fills with zero proposals offers no positive
semantic evidence; an empty support denominator is undefined. Accepted task measurement does not
establish extraction readiness or independent learner mastery.


T037 final learner review accepted2026-10-22:measurement completion and product readiness are
separate. Zero-candidate semantic coverage has no assessed denominator; retain not_assessed.
Recorded guided execution/review does not demonstrate independent conceptual explanation.


T038 CI runs software-contract/fault controls in a fresh declared core environment after future
authorized push/dispatch. A passing workflow cannot prove real provider compatibility, source
semantic support or independent held-out accuracy. Excluded tests are unverified, not passed.
Local sandbox socket/process denials and narrow permission reruns must remain visible in evidence.


T038 review accepted2026-10-22:workflow configuration can be accepted with locally verified
contract/fault checks while actual hosted execution remains unmeasured. That distinction does
not change provider readiness or the negative development-extraction result.


T039 command verification needs actual prerequisites and output identity, not an old design
example. Process prints a start record and final result as JSON lines; inspect returns a JSON
object and can succeed while showing a failed extraction. A fresh scratch runtime and linked
retry keep sealed evidence intact; relative paths must be resolved for ArtifactStore.


T039 review accepted2026-10-22:an operation's documented exit and retained IDs can be verified
without claiming independent understanding or general extraction accuracy. Final operator-guide
acceptance is separate from the later milestone readiness review and its unresolved gates.


T040 distinguishes historical measurement from current enablement. Unchanged source geometry
can coexist with a stale strict lock-bound audit gate; rejecting that authorization does not
retroactively invalidate old pixels. A saved labelled model proof can validate on disk without
new inference or a live runtime check. Completed engineering tasks and matched boxes cannot
substitute for semantic, protected-corpus or independently demonstrated learning evidence.


T040 report accepted on 2026-10-22. Acceptance of an evidence assessment can coexist with an
open milestone. The learner's approval acknowledges the report; independent explanation of
semantic correctness, geometry and approval boundaries remains unassessed.


T036 handoff: JSON schema output can verify interface shape without inspecting evaluation
values. A valid schema or externally supplied attestation alone does not prove that an
independent review occurred; actual reviewer actions and trust limits remain explicit.


T041 shows classification and mapping are separate. Existing vertical-v3 recognizes40 digital
source boundaries, but the legacy colon-only mapper still rejects their supplier headings.
The new source-association policy constructs35 structures, retaining five unresolved cases.
Geometry, typed shape and plausible field role remain distinct from independently scored meaning.


T041 final regression verifies controlled software behavior across1,880 passing tests. It does
not fill the excluded real-provider or independent corpus gates. The diagnostic retains four
Total labels with no native-text value and one unresolved multi-page structure instead of
using hidden generator facts or dropping content.


T041 review accepted2026-10-23: an approved implementation can deliver a bounded layout
capability while broader independent evaluation remains open.35 constructed structures are
not an accuracy score; learner review acceptance does not independently demonstrate the concept.


T042 distinguishes software controls, diagnostic replay and actual measured extraction. The
fresh run produces35 candidates; separate frozen scoring confirms all35 match stored labels
exactly. Full-denominator correctness is35/80, even though native-only digital correctness is
35/40 and row precision70/70. Forty scans and five digital failures remain; row recall70/160
and independent semantic/label-review gaps must accompany any success claim.


T043/T044: The learner requested mentor review until work finished. OCR acquisition alone
did not improve exact results: the first audited run stayed35/80. Boundary and pairing
logic then constructed80 proposals; five mask OCR results required a source-image check.
All five printed total areas were visibly hatched. Final stored-label score80/80 after
marking these null/unreadable and preserving source references. Independent explanation
and protected test remain unassessed.


T050 teaching note: OCR recognizes text; LLM chooses document fields/rows; host code owns
geometry, exact source matching, normalization, limits and publication. A valid highlighted
proposal can still include a summary as a row. No independent learner explanation was assessed.

T051 teaching note: Diagnose the exact document and attempt first. An identity rejection before
generation produces no model-extracted fields; it is different from a completed proposal with
missing or ambiguous values. Runtime updates need explicit compatibility qualification.

T052 explanation: native extraction reads embedded PDF text/positions with pdfplumber; PDFium
still renders the preview. Only pages failing native usability go to PaddleOCR. PNG/JPEG use
Pillow then OCR; mixed PDFs combine both methods. Qwen receives ordered text, selects fields
and quotes, and host checks locate evidence. A routing pass is not proof of field correctness.

T052 diagram revision: user found the in-chat flow easier to follow. Documentation now embeds
a shared SVG with fixed box positions and right-angle connectors; storage/failure details stay
in prose. Clarity of the diagram does not establish independent learner mastery.

T053 public onboarding: a clone contains code and examples, not ignored model/OCR assets or
local audit packs. Separate the runnable core demo from optional local LLM provisioning and
manual OCR qualification. Use synthetic documents for public screenshots. One controlled
sample succeeding in two modes is not an independent accuracy benchmark.
