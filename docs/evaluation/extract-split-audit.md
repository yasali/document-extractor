# Extract corpus preparation and split audit — T036

Date: 2026-10-22. Requirements: EXT-021–022, SC-007. T036 is approved and its tooling is
implemented. Learner80-source preparation and mentor saved hash/lineage readback are verified.
Mentor source/overlay review of all85 pages is accepted under explicit learner delegation and
approval. Independent label-value audit and restricted40 preparation/access evidence remain pending.
T037 development-only measurement is now complete; T036 remains open. The
[independent-review handoff](extract-independent-review-handoff.md) lists the outstanding inputs.

## Current measured state

The accepted initial corpus remains twelve sources and ten smoke members. Its generator,
configuration, public reference, source/preview/label bytes and all prior evaluation versions are
protected. The full-development configuration adds 68 cases. The learner executed actual development preparation; saved readback
verifies80 distinct sources/85 pages and20 records with10+10 formats in each family. Temporary software controls generate 80 development records and fabricate the
40-record public export. Those controls establish software behavior only. They are not a real
protected corpus, independent visual audit, access-control test or extraction-quality measurement.

The actual root is `var/t036-full-development-v1`; manifest/READY is
`ce932373169a82e03007a7f6963066fde12a274028847ddc9d77e769ed1b69e3`.
Source/preview/label/overlay/gallery hashes and unchanged12/10 lineage are verified.
`data/manifests/extract-full.json` remains absent pending actual protected preparation/evidence. No actual protected path,
layout, seed, label body or source was requested or opened. Do not fill the tracked full manifest
with placeholders. Keep T036 and SC-007 open until the actual checkpoints below are observed.

## Development preparation

The learner already ran the following command successfully on2026-10-22. Do not rerun it against
the same root. It is retained here as execution provenance. It uses the existing locked environment
and requires a **new** root.
The accepted initial root must retain its original `manifest.json`, `READY`, sources, previews and
labels. The command verifies and copies their bytes; it does not regenerate the original twelve.

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
uv run --locked --no-sync python -m extraction_workbench.corpus development \
  --config configs/fixtures-full-dev.toml \
  --initial var/fixtures/extract-initial-v1 \
  --output var/t036-full-development-v1
```

Expected JSON: `case_count: 80`, `smoke_case_count: 10`, `status: protected_unverified`,
`visual_review: unreviewed`, `quality_gate: not_assessed`. It may take a little time to render all
pages and overlays. If a command fails, retain its partial root and error. Never delete/reuse it to
hide a failure; agree a new explicit version before retrying. No OCR, local model, scorer, database
or extraction command is run.

The manifest contains all 80 source records. A–D each have twenty, with ten digital and ten
scan-like sources. Native PDF is digital; raster PDF, PNG and JPEG are scan-like. A adds seven
digital/ten scan-like; B/C/D each add eight/nine. New identities are dev-013 through dev-080;
seeds and document numbers are distinct. Smoke stays dev-001 through dev-010. A scan's intermediate
rendering master and page previews are not extra source records.

New sources reuse the four public development layouts and independent generation facts. They cover
ordinary, missing-tax, zero-tax, ambiguous-date, incorrect-printed-total, unreadable-total,
decimal-comma, negative and multi-page cases. They deliberately do not create new held-out layouts.
Original generator/reference identity is preserved by the separate `corpus.py` module.

## Visual review and its recorded scope

The learner subsequently delegated review and approved from their side. Mentor completed the
source/overlay review of all85 pages, with no visible defects found. That source review is accepted
and does not need repeating. Independent actual label-value audit remains pending: the approved
boundary keeps those label contents outside ordinary mentor context. The following checklist
describes the separate complete label audit; do not mark it satisfied by source-only review.

After successful generation, open the learner-only gallery locally:

```sh
open var/t036-full-development-v1/learner-review/index.html
```

For each source and every page:

1. Read the original; verify its supplier, identifier, date/currency, rows and printed totals.
2. Compare the observable-label table with the printed source. Missing tax must remain missing;
   an unreadable mark must not have a hidden expected numeral; an ambiguous date remains null.
   A visibly wrong printed total stays that printed value. Do not replace it with arithmetic.
3. Expand the evidence overlay. Boxes must cover the relevant printed text or visible unreadable
   mark on the correct page. Check every row and both pages of multi-page cases.
4. Report any suspected generation/label defect separately. Do not edit source or label bytes.

Send only the review outcome and affected source IDs here, without actual expected-label bodies.
The separate `review/index.html` contains source previews and original-source links only; it may
be inspected by the mentor if the learner explicitly delegates source review. Source inspection
does not substitute for independent label review. Local gallery folders provide procedural
separation, not OS-enforced isolation.

The generated `review-template.json` is deliberately **unreviewed**, has null reviewer/time/manifest
binding and false `labels_and_overlays_reviewed`. Copy it to a new separate receipt file after
inspection. Bind `manifest_sha256` to the development READY value, preserve all eighty unique
source IDs, identify the reviewer with a non-sensitive identifier, set actual UTC `reviewed_at`
(`YYYY-MM-DDTHH:MM:SSZ`), and record `accepted`/true only after the audit is complete. The `assemble`
operator rejects an unreviewed, incomplete, duplicated or wrong-manifest receipt. Never change the
immutable generation root or manufacture acceptance from passing tests.

## Protected preparation — deferred by learner direction

On2026-10-22 the learner declined account/system setup and instructed moving on with development.
The following design remains an unmet future requirement, not a current setup request. Do not
repeat account/environment questions or request private paths. Development-only T037 may proceed
from the accepted80-source checkpoint; SC-007/full milestone remain open.

### Retained future boundary design

Choose and control an environment that this ordinary coding session cannot read, for example a
separate offline computer with no shared filesystem. A different folder, ignored file or another
chat with identical permissions is not an access boundary. This task does not authorize account,
ACL, mount or network changes by the mentor. Do not send private locations or contents here.

Use a copy of the same public code/lock in that restricted environment. Independently author
families E/F, twenty source definitions each, ten digital and ten scan-like. Each explicit
source definition supplies an opaque record ID, seed, document type, format and complete layout:
observable fields/statuses, row count, page count, text placements and captions. No private family
layout, seed or expected-value default is supplied by this repository. The renderer executes
no supplied code and follows no document URLs. It supports visible ASCII, Helvetica, A4, one to
five pages, zero to twenty rows, eight base fields and four fields per row; font sizes 8–24,
240-character strings, eighty-eight field placements and one hundred captions. It rejects clipped
text, non-finite coordinates, lost image pages and incomplete/duplicate field placements. Facts
and canonical evidence are explicit generation inputs, never inferred by the production scorer
or normalizer. Seed is provenance for independently authored explicit facts, not a hidden random
layout algorithm in the renderer.

Public structural schemas are available without reading private data:

```sh
uv run --locked --no-sync python -m extraction_workbench.corpus schema --kind definition
uv run --locked --no-sync python -m extraction_workbench.corpus schema --kind boundary
uv run --locked --no-sync python -m extraction_workbench.corpus schema --kind review
```

`prepare-protected --definition ... --output ...` and `export-protected --prepared ... --boundary
... --output ...` are restricted-environment operators. Their arguments must be supplied there by
the learner, never pasted here. Outputs must be new directories below that restricted checkout's
existing `var/`. The first operation creates actual private sources/labels/previews, a learner
review gallery, full private definition/transform/runtime provenance and READY. Its boundary is
explicitly unverified; it creates no public export. Audit the protected sources/labels locally.

Then perform an **actual** access check with an inert canary: show that the restricted principal
can read it and the ordinary principal cannot access the protected environment under the chosen
policy. Keep locations, commands and raw evidence restricted. Retain the real principal/policy/
result receipt there and hash it. No private canary or path is requested by this agent, and this
agent does not try to access it. Use non-sensitive principal/operator identifiers in the public
boundary attestation. The attestation records separate principals, actual UTC observation time,
policy (`separate_environment` or `enforced_account_boundary`), the observed
`ordinary_denied_restricted_allowed` outcome, `learner_observed_external` execution kind, hashes
of the canary and policy receipts, and the exact prepared private-manifest digest from READY.

Only after that observation, run the export operator inside the restricted environment. It
verifies all source/preview/label bytes and configuration-to-public provenance joins before
writing a fresh `public.json`. Intentionally export **only that file** to the ordinary context.
It carries forty opaque source/record/derivative identities, families/splits, types/page counts,
hashes, generator/configuration/runtime identities and the boundary attestation. It rejects
private layout, value, path, seed and transform fields; private provenance is represented by
hashes. Complete regenerating provenance stays restricted. Keep subsequent extraction/tuning out
of that environment unless separately authorized for held-out execution.

The public validator cannot authenticate an external environment, replay its access check or
prove its labels correct. An accepted public structure means **external learner attestation**,
not mentor-observed enforcement. Record this trust limit even after real evidence arrives.

## Assemble only after both preparations and review

`assemble --development ... --public-export ... --review ... --output ...` consumes the completed
80-record development root, intentionally exported public file and actual learner review receipt.
Use a fresh explicit output version under this checkout's `var/`. Supply concrete commands only
when these actual inputs exist; no private location is needed.

Checks enforce 120 distinct source/record identities, six families, 80/40 split, twenty per family,
ten digital/ten scan-like per family, complete page membership and no derivative alias/crossing.
They verify initial twelve records against the frozen public reference, ten unchanged smoke IDs,
development source/preview/label hashes, review/overlay hashes and complete review-to-READY joins.
The full public manifest records development seed/transform provenance and protected private
provenance digests without protected regenerating detail. `preparation: attested_complete` still
has `quality_gate: not_assessed` and `access_control_verification:
external_learner_attestation_only`.

After actual saved readback and learner review, copy only the measured public manifest into
`data/manifests/extract-full.json` and commit it. Do not copy private files or fabricate forty
records to reach 120. No quality evaluation, threshold changes, model inference or T037 work is
included in T036.

## Audit ledger

- Tooling: mentor implementation and temporary software controls, 2026-10-22; see T036 evidence.
- Actual development generation/READY: learner executed; mentor332-member hash/public-lineage
  readback verified80 sources/85 pages and unchanged12/10 on2026-10-22; see T036 evidence.
- Actual source/overlay review: all85 pages/80 records accepted through explicitly delegated mentor
  inspection and learner approval; review READY
  c2183a59608960185eb1f74e16502a05a091e38b39c85d1e7f56409b58617b0b.
- Independent observable-label-value audit: not performed; full-development receipt not created.
- Actual restricted forty-source preparation/private-provenance digest: deferred/unmet by learner
  instruction; no account or system setup requested.
- Actual canary/policy receipt and public boundary attestation: not observed.
- Actual combined public manifest/READY and tracked measured provenance: not published.
- Final T036 review: pending. Independent conceptual explanation: unassessed.

Learning checkpoint: counts and parent/hash joins can be checked without seeing private expected
values. Access evidence has a separate purpose: count consistency alone cannot show that this
coding session was unable to read a protected layout. Guided command execution and mentor-designed
software controls do not establish independent understanding.
