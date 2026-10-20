# Paddle CPU OCR compatibility checkpoint

**State (2026-10-20)**: T020 tooling is implemented; learner lock resolution is observed and reviewed;
learner installation and all five native/provider imports succeeded. Model provisioning, actual
OCR inference and learner review remain pending. No OCR readiness is claimed.

## Candidate and primary evidence

The candidate extra is `ocr-paddle`, restricted to Darwin arm64 under the project's Python 3.12:

| Distribution | Selected version | Read-only evidence |
|---|---|---|
| PaddleOCR | 3.4.0 | Universal Python wheel; requires PaddleX ocr-core >=3.4,<3.5 |
| PaddlePaddle | 3.3.1 | CPython 3.12 macOS 11+ ARM64 wheel published |
| PaddleX ocr-core | 3.4.3 | Compatible declared requirement range; tagged API inspected |

The [PaddleOCR metadata](https://pypi.org/pypi/paddleocr/3.4.0/json),
[PaddlePaddle metadata](https://pypi.org/pypi/paddlepaddle/3.3.1/json) and
[PaddleX metadata](https://pypi.org/pypi/paddlex/3.4.3/json) establish published distribution
properties, not installed compatibility. Only ocr-core is selected; no all/VL/structure extra.
The learner-generated lock now records all 87 packages: 43 additions, no existing-version
changes and no removals. Candidate pins match the declared extra.

The published Paddle runtime wheel is
`paddlepaddle-3.3.1-cp312-cp312-macosx_11_0_arm64.whl`, 104,546,703 bytes, SHA-256
`d7827d867503b502a881c718e3743d9b91648a62d01f93bcd5ba3d7846de5ab5`.
The PaddleOCR wheel is 87,786 bytes, SHA-256
`67b28a98c8ce58668473702fa22a6053d959df1105ec430a578280356b889ba1`.
These are metadata observations; no wheel was downloaded/imported by the mentor.

Tagged [PaddleOCR API source](https://github.com/PaddlePaddle/PaddleOCR/blob/v3.4.0/paddleocr/_pipelines/ocr.py)
and [PaddleX pipeline source](https://github.com/PaddlePaddle/PaddleX/blob/v3.4.3/paddlex/inference/pipelines/ocr/pipeline.py)
were read to select explicit local model names/directories, CPU settings and raw detector and
recognition results. SDK defaults are not treated as immutable configuration.

The chosen assets are the small detection model `PP-OCRv5_mobile_det` and English recognizer
`en_PP-OCRv5_mobile_rec`. HEAD requests to their official archives returned HTTP 200:

- [Detection archive](https://paddle-model-ecology.bj.bcebos.com/paddlex/official_inference_model/paddle3.0.0/PP-OCRv5_mobile_det_infer.tar): 4,935,680 bytes.
- [English recognition archive](https://paddle-model-ecology.bj.bcebos.com/paddlex/official_inference_model/paddle3.0.0/en_PP-OCRv5_mobile_rec_infer.tar): 8,007,680 bytes.

Archive/file hashes are **not known yet**; obtain them from actual learner provisioning, retain
source URLs and exact downloaded bytes, and freeze the complete file inventory. Model directories
must include inference.json, inference.pdiparams and inference.yml. Hash all other included files
as well. Never fabricate asset identities from filenames or HEAD metadata. The adapter bounds
the complete inventory to 256 files/500,000,000 bytes; no silent trimming.

## Completed learner checkpoint: lock resolution

Learner ran `uv lock --python 3.12 --no-python-downloads --no-build` on 2026-10-20:
87 packages resolved in 2.07s. Mentor compared the actual lock against b1ee9ab: all 44 prior
package versions retained, 43 added, zero removed. Lock SHA-256:
`45a3dd91fa2c5791c55c8433be92d18d1a9938f1e041483b8d35bfafded8e343`.

All 43 additions contain a wheel with tags matching the current interpreter via packaging.tags.
In particular the runtime is CPython 3.12 macOS ARM64, OpenCV uses its macOS ARM64 abi3 wheel,
and NumPy has CPython 3.12 ARM64 wheels. These are lock metadata observations; package loading
and native library/NumPy compatibility still require actual checks after installation.
No package bytes or model assets were downloaded by this inspection.

## Completed learner checkpoint: install the reviewed optional extra

Run in **Terminal**:

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
uv sync --locked --extra ocr-paddle --python 3.12 --no-python-downloads --no-build \
  --no-binary-package document-extractor
```

Return the complete output. Expect project-local `.venv` synchronization, the three pinned
optional distributions and their dependencies. The local editable project may be built.
The original command without the project exception failed during learner execution:
`document-extractor ... editable+.` was marked --no-build with no binary distribution.
The installed help's editable wording did not establish successful planning; the earlier
interpretation was wrong. Mentor reproduced that exact failure with an offline dry run.

The corrected command keeps --no-build and adds --no-binary-package document-extractor.
The [tagged uv 0.12.5 build-policy source](https://github.com/astral-sh/uv/blob/0.12.5/crates/uv-configuration/src/build_options.rs#L65)
explicitly exempts a named no-binary package from the global build ban. Thus only the local
project is allowed to build; dependency source builds remain blocked. Cached previously built
wheels may still be reused. No --no-editable or --upgrade is requested.

Observed mentor check: same installed uv, project and lock, with --offline --dry-run and a
new temporary cache. Original command exits 2 with the learner's error; adding only the
project exception exits 0 and plans 44 installs (43 added packages plus project replacement),
one uninstall. No environment mutation, downloads, provider import or build was performed.
That check established planning only. The learner subsequently executed the corrected sync:
87 packages resolved in 25ms; project built; 30 packages prepared in 30.14s; one package
uninstalled in 16ms; 44 packages installed in 350ms. Mentor metadata readback confirms all
86 installed lock distributions match their versions, including the editable project. The
remaining locked colorama distribution is excluded here by dependency markers. No provider
module was imported by this readback. Lock hash is unchanged.

## Completed learner checkpoint: native imports

Run in **Terminal** and return all output, including warnings or tracebacks:

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor
PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True HF_HUB_OFFLINE=1 \
uv run --locked --no-sync python - <<'PYIMPORT'
import importlib
from importlib.metadata import version

for module, distribution in [
    ("numpy", "numpy"), ("cv2", "opencv-contrib-python"),
    ("paddle", "paddlepaddle"), ("paddlex", "paddlex"),
    ("paddleocr", "paddleocr"),
]:
    importlib.import_module(module)
    print(f"{module}: {version(distribution)} OK", flush=True)
print("All 5 OCR imports OK", flush=True)
PYIMPORT
```

Expected: each of the five modules reports its locked version and OK, followed by
`All 5 OCR imports OK`. The command uses the installed environment without syncing. It
imports libraries only, constructs no OCR engine and requests no model or inference. The
PaddleX hoster connectivity check is disabled; Hugging Face is set offline. A failed import
is a compatibility result to diagnose before asset acquisition; do not upgrade/downgrade
packages or suppress an ABI error to force success. This checkpoint is learner-run and has
not been executed by the mentor. Learner reported all five exact-version imports OK, ending
`All 5 OCR imports OK`. Paddle emitted a missing-ccache warning; it did not prevent import.
PaddleX explicitly reported the hoster check skipped as configured. No ccache installation
is needed for this completed import check. Successful imports do not certify model loading,
CPU inference, runtime network/process guards, source alignment or OCR accuracy.

## Next learner checkpoint: acquire the selected model archives

The new ignored destination does not yet exist. Run this complete group in **Terminal**:

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor && \
mkdir var/ocr-paddle-assets-v1 && \
curl --fail --location --proto '=https' --proto-redir '=https' \
  --max-time 120 --max-filesize 6000000 \
  --output var/ocr-paddle-assets-v1/det.tar \
  'https://paddle-model-ecology.bj.bcebos.com/paddlex/official_inference_model/paddle3.0.0/PP-OCRv5_mobile_det_infer.tar' && \
curl --fail --location --proto '=https' --proto-redir '=https' \
  --max-time 120 --max-filesize 10000000 \
  --output var/ocr-paddle-assets-v1/rec.tar \
  'https://paddle-model-ecology.bj.bcebos.com/paddlex/official_inference_model/paddle3.0.0/en_PP-OCRv5_mobile_rec_infer.tar' && \
shasum -a 256 var/ocr-paddle-assets-v1/*.tar && \
wc -c var/ocr-paddle-assets-v1/*.tar
```

Return the download output, both SHA-256 lines and byte counts. Prior official HEAD observations
were det 4,935,680 bytes and rec 8,007,680 bytes (total 12,943,360); these are expected sizes,
not observed downloaded bytes or cryptographic identities. The actual hashes are still unknown.
Commands allow only HTTPS (including redirects), bound each transfer by time and bytes, and
stop on the first failure. A fresh mkdir prevents reruns from overwriting existing archives;
keep partial downloads on error and return the diagnostic rather than deleting or rerunning.
The mentor has checked installed curl flags and shell syntax without acquiring model bytes.

This step downloads only the two explicitly selected official archives. It neither extracts
archives nor constructs an OCR engine. After actual receipts, inspect bounded archive members
and reject links/traversal/nonregular entries before extracting into new det/rec directories.
Then inventory every extracted file and freeze the operator profile. An observed checksum
identifies the downloaded bytes; it is not a publisher-signed authenticity claim.

## Remaining learner checkpoints (after prerequisite receipts)

1. Native import checkpoint is learner-observed and complete. Acquire the two archives above
   and inspect their actual byte/hash receipts before safe extraction or profile inventory.
2. Acquire the two explicit official archives into a new ignored `var/` root, hash them and safely
   extract into dedicated det/rec directories. Reject links/traversal/nonregular members and
   over-limit archives/expanded inventories. Preserve partial downloads for diagnosis. Asset
   acquisition is a separate operator action, never an effect of OCR construction or inference.
3. Freeze a declared operator profile with the implemented inventory command. With the prepared
   directories at the exact new paths below, the subsequent command is:

```sh
uv run --locked --no-sync python -m extraction_workbench.adapters.ocr inventory \
  --config configs/extract-rules.toml \
  --det-dir var/ocr-paddle-assets-v1/det \
  --rec-dir var/ocr-paddle-assets-v1/rec \
  --output var/ocr-paddle-profile-v1.toml
```

This command must wait for dependency/asset receipts. It hashes regular local files, rejects
unlisted/missing/changed assets and writes a new read-only TOML profile. It does not import a
provider or acquire anything. `readiness: unverified` is expected. The default rules profile
remains unchanged and unprovisioned. Existing output profiles are never overwritten.

4. Run the explicit real probe after package and asset verification. The exact selected marker
   overrides the default `not real_ocr` selection (collection behavior was inspected):

```sh
EXTRACT_OCR_PROFILE=/Users/Yasir.Ali/yasir_docs/document-extractor/var/ocr-paddle-profile-v1.toml \
EXTRACT_OCR_PROBE_OUTPUT=/Users/Yasir.Ali/yasir_docs/document-extractor/var/t020-real-ocr-probe-v1 \
uv run --locked --no-sync pytest -q -m real_ocr tests/real/test_ocr.py
```

Only the model-archive acquisition group is ready at this handoff. The remaining stages require their actual
prerequisite results and new destinations. They remain learner-run unless explicitly delegated.
An explicitly requested real check fails when its configuration/provider/assets are missing;
there is no skip-to-pass behavior, implicit acquisition or hidden Tesseract fallback.

## Adapter/probe behavior and interpretation

Provider imports are lazy. Version checks and complete asset hash verification precede provider
construction. Both named local components run on CPU with orientation classifiers, unwarping,
HPI and MKL-DNN disabled; recognition score threshold is explicitly 0.0. Preserve raw detector
polygons and matching recognition text/scores, including unrecognized/empty/low-score regions.
Duplicate polygons keep distinct detector indices. Reject mismatched responses, invalid geometry,
nonfinite scores and exceeded observation/response limits without dropping regions.

The actual SDK call runs only inside a newly owned subprocess/group. Its one page budget includes
asset verification, optional imports, model initialization and inference; cleanup has an additional
bounded 1.2-second wait allowance. Transport has finite request/response limits and RLIMIT_FSIZE
also constrains unexpected child writes. A denied cleanup signal is a failed probe with a receipt,
never a successful readiness result. `reaped` describes the leader, not a universal orphan-reaping
guarantee. Existing pipelines/workers and unrelated processes are not targeted.

The [pinned model-manager source](https://github.com/PaddlePaddle/PaddleX/blob/v3.4.3/paddlex/inference/utils/official_models.py)
was inspected for its implicit model lookup. The child disables hoster connectivity checking,
uses a private PaddleX cache, denies that lookup and uses Python socket/spawn guards throughout
provider import/construction/inference. Blocked attempts remain failures even if a provider catches
the immediate exception. This is software enforcement for the pinned Python path, not OS-wide
network/process isolation. A native library bypass is not certified absent by mocked checks.

The probe renders its own 1200x400 RGB English PNG. It requires both literal phrases
`INVOICE TEST 2048` and `TOTAL USD 123.45` after uppercasing and whitespace-joining recognized
text in provider recognition order. This is a small functional compatibility check, not a corpus
accuracy threshold. It retains the input, frozen profile, raw capture and polygon drawing when
available, plus READY identities, hashes, platform, observed distribution versions, safe diagnostic
class and worker outcome. Inspect the actual recognized text and raw pixel boxes in those files.

Canonical source-to-preview alignment stays explicitly unverified. T021 owns EXIF/transforms/
rotations; T022 owns per-page routing/pipeline publication. No baseline corpus rerun or classifier
repair is included. T019's nine native recognition failures remain unresolved; its dev/smoke
reports, sources, labels and scorer are protected.

## Evidence still needed

| Gate | Current state |
|---|---|
| Candidate metadata/tagged API inspection | Observed; no installation |
| Deterministic adapter/controller checks | Recorded in T020 evidence; simulated provider paths only |
| Learner-generated lock and pin review | Observed; 87 packages, 43 additions, no prior-pin changes/removals |
| Installed optional distributions | Learner sync succeeded; version/editable metadata matches |
| Native import compatibility | Learner observed all five exact-version imports OK; ccache warning non-blocking |
| Acquired local asset identities/profile | Pending |
| Actual bounded OCR text/polygon probe | Pending |
| Learner raw-result/implementation review | Pending |
| Canonical alignment / mixed-page extraction | Later T021/T022; unverified |
| Independent learner explanation | Unassessed |

T020 stays open until the measured platform outcome and learner review. A failed candidate
requires an explicit alternative decision; it cannot be relabeled compatible. No full Extract
readiness, OCR accuracy improvement or native classification repair is established by this tooling.
