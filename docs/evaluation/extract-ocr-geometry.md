# T021 OCR geometry checkpoint

**State, 2026-10-20**: Explicit learner implementation approval received. Standalone
geometry/trial tooling is implemented; real six-case execution and visual/implementation
review remain pending. T021 stays unchecked. T022 routing is not authorized or implemented.
This report does not amend frozen labels, scorer semantics or quality thresholds.

## Coordinate contract

The trusted host supplies an `OCRInput` with source SHA-256, page number, input bytes SHA-256,
the complete existing `PageGeometry`, and an explicit input state:

| State | Pixels supplied | Geometry use |
|---|---|---|
| encoded_source | Original PNG/JPEG image, with original EXIF | Check source identity/dimensions and the complete EXIF display map; normalize all eight EXIF states once |
| rendered_bitmap | Existing normalized RGB PNG from a trusted renderer | Use the recorded complete source-to-canonical display map and bitmap dimensions; do not transpose pixels or replay its preprocessing list |

These bindings are trusted host inputs, not proof of persisted journal membership. T022 must
join the actual source/page/attempt and artifacts before publication. No pipeline, application
CLI/API/UI, contracts, native renderer or default profile is changed here. The optional module
command is standalone audit tooling.

Encoded source alpha is composited onto white to match the native displayed page, then stripped
along with original EXIF/ICC/text metadata from the new OCR RGB PNG. Rendered pixels are already
normalized and are copied without a second EXIF action. Whole display extent, dimensions,
source/input identity, finite invertibility and every derived polygon are checked. No clipping
or coordinate-bound tolerance hides displacement; numerical tolerance applies to roundtrips
and equivalent expected map coefficients only. Invalid geometry can fail even with zero regions.

The ordered edge-coordinate frames are:

1. Original source coordinates -> normalized input bitmap pixels. For rendered input this
   is the complete existing display map followed by display pixel scaling.
2. Input pixels -> crop pixels, with explicit integer crop offsets in that input frame.
3. Crop pixels -> scaled pixels, using explicit positive integer target dimensions.
4. Scaled pixels -> clockwise cardinal OCR pixels (0/90/180/270).

Pixel centers use the same continuous affine map as pixel edges. All coefficients use
`x'=a*x+c*y+e; y'=b*x+d*y+f`, and chronological composition is explicit. The geometry record
retains each frame/transform, actual EXIF action (null for rendered input), crop, size, rotation,
dimensions, complete source-to-OCR map, its inverse, and OCR-to-canonical-display composite.

Alignment verifies capture bitmap hash/dimensions, detector-index/polygon joins and observation
limits. Every one of the four raw vertices is mapped through the inverse to source coordinates,
then to the displayed unit square before taking the enclosing box. A skewed quad's other
vertices can exceed the bounds of its first/third pair. Raw capture, detector order, recognition
order, duplicate polygons, empty/null/low-score text observations and provider scores stay intact.
Aligned records are separate, `visual_alignment: unreviewed`, proposal-only. The raw capture's
`canonical_alignment_verified: false` remains unchanged.

## Trial and deadline contract

The caller explicitly requests a unique, nonempty tuple of cardinal rotations, capped by the
profile's orientation allowance and four possible values. Trial order is retained. There is
no classifier, confidence comparison, guessed orientation, automatic winner or model download.
An explicit `select_trial(batch, rotation)` can select only a requested successful trial from
a complete batch. An incomplete page cannot silently become a complete proposal through selection.

At entry, one absolute monotonic deadline is capped by the smaller of 60 seconds, the configured
page budget, and an optional caller deadline. Profile identity is unchanged. Input preparation,
optional audit persistence, local asset/version verification, provider imports/construction,
inference and alignment consume that same budget. Each worker receives the identical absolute
deadline; it cannot restart a fresh page allowance. Owned worker cleanup retains the existing
additional bounded wait allowance (0.2 + 1 seconds); this is not extra inference time.

Preparation/alignment are synchronous, pixel/region-bounded host operations with budget and
cancellation checks around them. They are not separately preempted host threads. An overrun
fails the page before further inference/selection; the shared deadline is an accounting and
worker supervision boundary, not a hard OS wall-clock guarantee for image decoding, process
creation or filesystem calls. Existing Python network/spawn/download guards and owned group
cleanup are retained; no OS-wide isolation guarantee is introduced.

Failure, timeout or cancellation stops further trials. Every requested orientation remains
represented as succeeded, failed or not_started. Completed captures, alignment, geometry,
worker receipts and safe diagnostics remain attached. If a provider returns after its budget,
that raw result/receipt is retained but the page is incomplete. Response, pixel, text and region
limits remain enforced per trial; the bounded trial count also bounds alternate observations.

## Deterministic evidence

New independent tests were written before the initial implementation; the initial collection
failed because `exif_pixel_transform` did not exist. Current focused run: **60 passed / one
real_ocr deselected**. Cases cover all eight independent EXIF pixel landmarks and inverse maps,
all four cardinal orientations, nonsquare images, reflection/crop/scale/rotation order,
already-normalized inputs, white alpha compositing, PDF bottom-origin crop geometry, all-corner
quad bounds, raw observation preservation, source/page/bitmap joins, invalid/singular/nonfinite/
out-of-frame geometry, explicit selection, profile allowance and 60-second cap, cumulative
preparation/startup budget, cancellation between trials and retained partial outcomes.

Actual owned disposable Python workers exercise timeout/cancellation/crash cleanup without
importing any OCR SDK. Fake-provider audit tests verify six-case artifacts, immutable output,
hash manifest and retained failures. They do not establish OCR text or physical alignment.

An initial focused regression run returned 137 passed and one failure because the sandbox
blocked an existing test's `ps` inspection of its owned helper. No expectations or guards were
weakened; the full regression uses the already delegated owned-process/socket permission.
Final unchanged-source regression with that permission: **988 passed, 2 real_ocr deselected
in 60.08s**. Ruff, formatting (41 files), mypy (20 source files) and diff whitespace checks
pass. These are mentor-executed delegated checks; no actual OCR SDK ran.

## Six-case real audit: learner execution pending

The audit independently draws GEOMETRY CASE 021 and TOTAL USD 246.80 on a 1200x600 page.
No T010 sources/labels, T019 baseline or T020 input/capture is read. Each page requests one
known correction chosen from the generator's declared pixel operation. This exercises actual
source-to-OCR-to-display geometry without claiming a measured four-startup performance result.

| Case | Encoded pixel operation | EXIF | Explicit requested/selected clockwise correction |
|---|---|---:|---:|
| cardinal-0 | upright | 1 | 0 |
| cardinal-90 | clockwise 90 | 1 | 270 |
| cardinal-180 | 180 | 1 | 180 |
| cardinal-270 | clockwise 270 | 1 | 90 |
| exif-2 | left-right reflection | 2 | 0 after EXIF |
| exif-7 | transverse reflection | 7 | 0 after EXIF |

Display pixels use Pillow's EXIF action independently of matrix construction. The real audit
retains original source/display/actual OCR PNGs, transform and trial JSON (including raw captures
and worker receipts), selected aligned JSON, raw/source/display overlay PNGs and index.html.
Red lines show polygons; blue boxes enclose canonical displayed polygons. READY.json binds all
files plus adapter/evidence code, lock, profile and each source identity. Each raw capture also
retains actual provider/model/asset identities. All outputs are created new; partial or failed
runs must be preserved. Success requires all six complete and both literal phrases in recognized
order after uppercase/whitespace normalization, with visual review still explicitly pending.
This small text sanity check is separate from frozen corpus scoring and semantic correctness.

Prerequisites verified by mentor read-only inspection, without provider construction:

- Configuration: dc284f2bcdf0fc0fc0b8b561fe9fe1c12b4165f8c2aecb0660fd80fd7e882c82.
- Six local assets, manifest: 77d1ad83ae5be60da418b76a411296635173e9f09f6d024b8dbe28fb4129891c.
- Installed distribution metadata: PaddleOCR 3.4.0, PaddlePaddle 3.3.1, PaddleX 3.4.3.
- Unchanged lock: 45a3dd91fa2c5791c55c8433be92d18d1a9938f1e041483b8d35bfafded8e343.
- Proposed output root absent; module command help verified with installed Python.

Run in **Terminal**, once, using the existing environment and local assets:

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor && \
EXTRACT_OCR_PROFILE=/Users/Yasir.Ali/yasir_docs/document-extractor/var/ocr-paddle-profile-v1.toml \
EXTRACT_OCR_GEOMETRY_OUTPUT=/Users/Yasir.Ali/yasir_docs/document-extractor/var/t021-ocr-geometry-audit-v1 \
uv run --locked --no-sync pytest -q -m real_ocr \
  tests/integration/test_ocr_geometry.py::test_real_six_case_geometry_audit
```

Expected successful outcome: **1 passed**, representing six independent actual pages, and a
new `var/t021-ocr-geometry-audit-v1/READY.json`. Runtime depends on six cold worker startups.
Each page has its own capped budget; the command does not download/install anything or run
the old T020 test. A failed/unavailable provider is a failure, never a skip. Return complete
pytest output. Do not precreate, delete or reuse the output directory; retain failures and
request a fresh numbered destination for a diagnosed retry.

After execution, inspect all six cases in the generated index. Compare each raw OCR polygon
with its text, then the source/display overlays; check all four edges for shifted, mirrored,
cropped, omitted or extra regions. Click full-size images when needed. Boxes on deliberately
rotated source/display pages should follow that rotation; only the OCR input is corrected.
Any systematic displacement blocks acceptance. Actual receipts and learner overlay decisions
will be appended here when observed; neither exists yet. Six synthetic pages do not fulfill
T024's later ten-overlay/corpus gate. Independent learner explanation remains unassessed.
