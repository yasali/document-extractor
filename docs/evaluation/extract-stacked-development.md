# Stacked-native development measurement — T042

Measured on 2026-10-23 under the learner's explicit delegation. Actual full extraction and
separate frozen scoring are complete; final learner task review is pending. This measures the
opt-in stacked-native path, not a change to legacy defaults or an independent held-out grade.

## Result against unchanged labels

| Measure | Original legacy native | Stacked native |
| --- | ---: | ---: |
| Exact documents, all development | 0/80 | **35/80 (43.75%)** |
| Exact documents, original smoke subset | 0/10 | **6/10 (60%)** |
| Exact digital documents | 0/40 | **35/40 (87.5%)** |
| Exact scanned documents | 0/40 | **0/40** |
| Field correctness, full development denominator | 0/1,280 | **560/1,280** |
| Field-status correctness, full development denominator | 0/1,280 | **560/1,280** |
| Row recall, full development | 0/160 | **70/160** |
| Row precision | Undefined (no proposals) | **70/70** |
| Unsupported fills counted by frozen scorer | 0 | **0** |

All 35 successful processing attempts match their stored document expectations exactly. There
are no partially wrong successful documents in this run. The row-precision denominator contains
only 70 proposed rows; recall retains all 160 expected rows, including failed documents. Zero
unsupported fills is a matcher result, not independent semantic certification.

All 80 intended cases and the same ten smoke IDs remain in the reports. Each development family
has 20 cases: dev-a scores 8/20 and dev-b/c/d each 9/20. The smoke report retains seven digital and
three scanned sources, with 6/7 and 0/3 exact matches respectively. Both reports retain18 slices
and 50 aggregate metrics; no expected-error waivers or failing-case intersections were used.

## Remaining failures

| Failure | Cases | Next limitation |
| --- | ---: | --- |
| no_usable_text | 40 | Scanned inputs remain unsupported by this native-only execution; no OCR fallback occurred |
| unresolved_field_value | 4 | dev-018/035/052/069 retain a Total label without a usable native-text value |
| unsupported_split_value | 1 | dev-009 retains unresolved multi-page table/footer structure |

No hidden generation values were used to fill missing text, and no troublesome source content
was deleted to increase the result. Original baseline reports remain unchanged. Further fixes
need separately bounded work; neither current API/UI defaults nor OCR/model enablement changed.

## What actually ran

The learner authorized this operation with “do it”; the mentor executed it. The existing T037
batch harness gained an explicit stacked-native selector. Existing default/native/routed choices
and all 23 old test function bodies remain unchanged. Production source code is exactly T041.
Four new controls plus relevant existing batch/scoring/report/corpus checks passed: 263 tests in
78.66s. Ruff,73-file formatting and strict mypy26 sources pass. The unchanged production code's
latest full regression remains T041's 1,880 passes/four real-provider exclusions.

Actual batch revision:97c06e2307931ac6c24210c7d7c5179c824c0313.
Package identity:4caf0625bdbe9669bad3bc3ce3fb36748c5722b4b40bad688bd19f57df0c8855.
Configuration:f395d1e55a6d9bc57097319ffd42d103acc7a26348c0a64f3376b8bebd824a85.
Source corpus READY:ce932373169a82e03007a7f6963066fde12a274028847ddc9d77e769ed1b69e3.
The run binds stacked pipeline/owned-worker/rules versions and vertical-v3 boundary selection.

Fresh source ingestion/acquisition/mapping produced 80 new documents/attempts, 35 persisted
candidates and 85 page observations in var/t042-stacked-development-v1. All 80 terminal predictions
are retained, with no unpredicted IDs or cancellation. All 121 worker receipts returned0 and were
reaped. Read-only journal integrity and foreign-key checks pass; model_calls is 0. READY binds 325
pack members; typed source/prediction/attempt/profile/version and artifact-byte joins verify.

Before scoring, predictions were frozen. The separate authorized preparer consumed development
labels without exposing their contents to ordinary mentor context. The complete expected dataset
and all 80 projected label hashes are byte-identical to the accepted T037 inputs. Predictions copy
byte-for-byte from the new batch. Dataset identity remains
bba5b633bd27e6d91927d3b2d134ef7b77af6cb82ea562350086a8de6c1dbe27;
dataset file SHA256 remains8da004a40ee964e6741cc9f5cb717ef4cc25b69d6c285fc116f7c49878d7f09e.

Frozen eval then scored development and smoke in separate processes. Extraction and both report
commands exit1 because 45 development/four smoke cases fail; both reports are fully published.
Preparation exits0, and both retained compatible comparisons exit0. No exit or quality policy
was weakened. Aggregate token usage and peak memory remain unknown. Recorded duration coverage
is 80/80 and 10/10 (sums 71.8075s and11.6240s); this is not a controlled speed comparison.

## Comparison integrity and interpretation

Both saved comparisons are compatible on scorer/label versions, exact case/source/label membership
and dataset identity. They record changed code identity/provenance. Independent readback also
compares every case's acquired native page state/method/text, geometry, raw/canonical region boxes
and token text/order/spans after rebinding IDs: all 80 cases match the original observations.
This supports a measured improvement of the selected stacked-native path on this fixed development
set. It is not a proof of generalization or the isolated effect of one individual code change.

All 1,557 fingerprinted files in the original corpus and six known earlier evidence roots remain
byte-identical after extraction/preparation/scoring/comparison. No old database was migrated;
only the new dedicated runtime was initialized. No source, label, scorer, normalizer, profile,
lock, provider asset or earlier report was edited. No actual OCR/model call, protected-data lookup,
account/system setup, workflow restoration, hosted action or push occurred.

Stored development labels have not received the missing independent full-label visual audit.
Semantic evidence support remains not_assessed; exact reference matches do not substitute for
that separate review. quality_gate remains not_assessed because no independent release gate or
numerical target has been declared passed. T036/SC-007 and T040 remain open.

## Saved pack identities

These local ignored roots already exist; preserve them rather than rerunning into the same path.

| Local pack | READY SHA256 |
| --- | --- |
| var/t042-stacked-development-v1 | 74d19ed180f38eb627484fcffaa64ad55947c7b7bab192ae4ab8a87e87485f79 |
| var/t042-stacked-evaluation-input-v1 | 4af57f65dee748b89b4ce0e205784245f905320ee2a5840c017b359d47007707 |
| var/t042-stacked-dev-report-v1 | 16c1e92fea8fffa8877eba8fa16dec4792d61aee5b3922e45a884fcdda048cc5 |
| var/t042-stacked-dev-report-v1/report | 1f400796bfb3e133407f180e5798904e2a0489bc1286c5a4436ad6f90783c04e |
| var/t042-stacked-smoke-report-v1 | 2a6b13cdde96d93210d9712de3d687a8d2d94be10dc9bd04427e8fee3f6f62b7 |
| var/t042-stacked-smoke-report-v1/report | 76426b1c3fe2d011aa62743b334fc41a13ab4925a7dc15bf0abb4c8a2c95eafb |
| var/t042-stacked-compare-dev-v1 | e541799619e817e93f009d62baadfdca623991ad9e5360934deddfcd0a548ebd |
| var/t042-stacked-compare-smoke-v1 | 29c2c78c39107390d2908d91b790a672db974d66f1ca1089799df1a89a801860 |

See [T042 scope and verification](../evidence/extract/T042.md),
[original native measurement](extract-development-audit.md),
[T041 implementation](../evidence/extract/T041.md) and
[independent-review handoff](extract-independent-review-handoff.md).
