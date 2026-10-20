# Extract evidence audit — T024 first checkpoint

**Date**: 2026-10-20. **Status**: Learner assembly and mentor readback verified; learner accepted
the ten-entry calibration gate after screenshot-assisted guidance. The T024 audit checkpoint is
complete. The OCR rules baseline remains unimplemented and unmeasured.

T023 is complete. The approved T024 checkpoint assembles saved calibration evidence only.
It changes no production mapper, provider, pipeline, default app, corpus, label or scorer.
The later mapping/baseline checkpoint still needs its own concrete approval.

## Source evidence and declared ten

| Input pack | Saved evidence | Receipt identity |
|---|---|---|
| T012 native | Nine PDFs / ten overlays; straight, cardinal rotations, crops and two-page source | Manifest SHA-256 91ff57e81a807d9a2c201f777e24345708c589d25d65be7b2b68297694b78fab |
| T021 OCR geometry | Six actual OCR cases of one transformed layout | READY SHA-256 c73fbfe9ed9679583e5b763ab29b5f03a7fa72c6e1dd8910a3524e5107d81180 |
| T022 mixed routing | Native and OCR pages; retained failed document classification | READY SHA-256 c1287fb1c69bcd895cab7077aab0cb1c61602b313fe4ff04786cc20a6c44addc |

The harness verifies original receipt/file hashes and typed captures/observations/trials, source
and page identities, raw token spans, preview dimensions and geometry. Current recomputation of
saved OCR alignment must agree within 1e-9 numeric tolerance; source bounds remain strict.
It copies 85 selected PNG/PDF/JSON members (1,301,540 bytes in the saved inputs), with no old HTML
or SQLite database. The index displays all 18 overlays and puts the following ten first:

| Primary ID | Method and coverage | Printed anchor | Current T024 decision |
|---|---|---|---|
| native-01 | Native, straight | 100.00 | Accepted (guided aggregate) |
| native-02 | Native, 90 degrees | 100.00 | Accepted (guided aggregate) |
| native-07 | Native, cropped / 180 degrees | 100.00 | Accepted (guided aggregate) |
| native-08 | Native, cropped / 270 degrees | 100.00 | Accepted (guided aggregate) |
| native-09 | Native, two-page source / page 1 | 100.00 | Accepted (guided aggregate) |
| native-10 | Native, same source / page 2 | 100.00 | Accepted (guided aggregate) |
| ocr-cardinal-0 | OCR, straight | TOTAL USD 246.80 | Accepted (guided aggregate) |
| ocr-cardinal-90 | OCR, source rotated 90 / explicit correction 270 | TOTAL USD 246.80 | Accepted (guided aggregate) |
| ocr-cardinal-180 | OCR, source rotated 180 / explicit correction 180 | TOTAL USD 246.80 | Accepted (guided aggregate) |
| ocr-cardinal-270 | OCR, source rotated 270 / explicit correction 90 | TOTAL USD 246.80 | Accepted (guided aggregate) |

The other eight are supplementary: four native, two mirrored EXIF OCR and the two mixed routing
pages. They do not replace any primary decision. This is calibration coverage, not ten independent
layout families or successful corpus extractions. OCR is shown at line granularity; no word boxes
or table columns are invented. The T022 technical document remains failed/unclassifiable_document
with no candidate.

## Historical code compatibility and limits

Read-only local Git/AST inspection establishes unchanged native-adapter code from 3ac0d2a,
ten original evidence definitions and 48 pre-existing OCR definitions other than the three
process/trial orchestration definitions changed for T022 lock inheritance. Current OCR/evidence
file hashes must match the actual T022/T021 records; uv.lock must match both OCR and routing
receipts. New mapping code is outside these geometry components.

T012 did not embed a whole-package code hash. Its historical implementation association comes
from its dated evidence/Git record, while captures retain parser versions. The collection
preserves this limitation and original receipt provenance. Static code comparison is not a new
provider execution or universal compatibility proof. No historical visual flags are rewritten.

## Learner assembly command

Run in **Terminal**, from this repository, after the tooling commit/check handoff. No new
provider inference, model acquisition or database migration occurs. Use a fresh destination;
an existing or partial directory is rejected and retained.

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
uv run --locked --no-sync python tests/integration/test_mixed_acceptance.py \
  --native var/t012-native-audit-v1/test_native_overlay_audit0/native-review \
  --ocr var/t021-ocr-geometry-audit-v1 \
  --mixed var/t022-routing-drill-v1 \
  --output var/t024-evidence-review-v1
```

Expected exit 0 and one concise JSON receipt: overlay_count 18, primary_count 10,
visual_review unreviewed, quality_gate not_assessed, approval_available false, file_count 88,
a collection_sha256 and index path. READY.json binds the 88 collection files; READY itself
is an additional file. Paste the receipt at this checkpoint. Mentor will verify it and open
the new read-only gallery. An assembly pass is not a visual acceptance decision.

## What to inspect next

For each of the ten Primary entries, compare the original displayed page on the left with the
saved overlay on the right. Click either image for full size. Check that the printed anchor is
fully enclosed on the correct page and remains aligned through rotation/crop. Inspect nearby
text too for systematic shift or clipped edges. The original source link and manifest preserve
source/capture/observation identities.

Report the primary IDs with any problem. If every primary entry is satisfactory, explicitly
accept all ten after viewing them. Acceptance is recorded per ID with reasons and the exact
collection hash, separately from the immutable packs. review-template.json starts unreviewed;
copy it to a separate new review record if using JSON, never edit the hash-bound template or
original receipts. The review validator requires all ten exact decisions, nonempty reasons and
systematic_displacement=false. Any unresolved/rejected entry or systematic displacement keeps
the gate open. Prior T012/T021/T022 approvals remain historical and are not automatically copied
into this gate.

After gate acceptance, a second T024 proposal will address actual OCR mapping/baseline wiring.
The frozen 12/10 corpus baseline has not run with OCR; its results remain unknown. No model work
or extraction-quality claim follows from this review collection.


## Observed learner assembly — 2026-10-20

The learner returned the expected 18/10/88 receipt. Mentor verified all collection hashes,
85 exact copied source members, typed entries/provenance and code-history joins without
rerunning OCR. Collection hash b984d7e2e56cdaae99ffed51cd591e5429c743890d0e1bcb238504da75031dfb;
READY hash 1ecb0d35433de045aefb5296699b852d9dc7b3a4447bd7c908ff71ff209d8588.

[Open the T024 gallery](http://127.0.0.1:58380/index.html). Ten Primary entries remain
unreviewed as shown in the table. No input/collection flag was rewritten. Next: visual
acceptance or rejected IDs/reasons, then a separate second-checkpoint proposal.


## Subsequent gate acceptance — 2026-10-20

Learner replied approve after guided screenshot review and the line-box explanation. Recorded
ten accepted primary entries in var/t024-overlay-review-v1.json, hash
cb28ac8b0455536f3fe7843c32e99b8fc9c357d775b5cbed5cc431e6174d63d6; the review validator
accepts its exact collection/decision joins. The immutable collection and template still say
unreviewed; this separate dated record captures the subsequent decision.

Acceptance is aggregate and guided; independent per-entry narration and conceptual understanding
are unassessed. The first checkpoint is complete, while the full T024 task awaits its retained
12/10 baseline and review. See the [second-checkpoint proposal](../evidence/extract/T024-baseline-proposal.md).
