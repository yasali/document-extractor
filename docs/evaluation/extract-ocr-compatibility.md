# Paddle CPU OCR compatibility checkpoint

**State (2026-10-20)**: Learner actual v4 passed: one real_ocr test in 10.52s, two exact
printed lines and raw polygons retained. Mentor verified all receipt/code/lock/profile/model/
bitmap identities and visually inspected the raw drawing. This establishes local compatibility
for the pinned native ARM64 setup with the recorded startup policy on this straight English
bitmap only. V1/v2/v3 failures remain preserved. Learner explicitly approved T020 visual/
implementation review on 2026-10-20; T020 complete. Canonical alignment/rotations (T021),
mixed-page routing (T022) and corpus quality
remain unverified. 928 earlier deterministic tests/static checks passed on the same code.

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

Actual archive hashes are recorded below from learner downloads and mentor readback; retain
source URLs and exact downloaded bytes, then freeze the extracted-file inventory. Model directories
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

## Completed learner checkpoint: acquire the selected model archives

The learner executed this group into the new ignored destination:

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
originally unobserved downloaded bytes or cryptographic identities. Actual receipts now follow.
Commands allow only HTTPS (including redirects), bound each transfer by time and bytes, and
stop on the first failure. A fresh mkdir prevents reruns from overwriting existing archives;
keep partial downloads on error and return the diagnostic rather than deleting or rerunning.
The mentor has checked installed curl flags and shell syntax without acquiring model bytes.

This step downloads only the two explicitly selected official archives. It neither extracts
archives nor constructs an OCR engine. After actual receipts, inspect bounded archive members
and reject links/traversal/nonregular entries before extracting into new det/rec directories.
Then inventory every extracted file and freeze the operator profile. An observed checksum
identifies the downloaded bytes; it is not a publisher-signed authenticity claim.

## Observed archives and member validation — 2026-10-20

| Archive | Actual bytes | Actual SHA-256 |
|---|---:|---|
| det.tar | 4,935,680 | 50446e5d01ac2a73d5319c89513281f6578414c888c602f9af13f93feefffc58 |
| rec.tar | 8,007,680 | e595b4cf2ffad19fbb5a61ba345d63939577a3ab8717b6e5995642590c9101b4 |

Learner supplied download/hash/byte output (total 12,943,360 bytes); mentor independently
read the same local archives and reproduced both hashes. Each archive contains one expected
model root directory and exactly inference.json, inference.pdiparams and inference.yml.
Names are unique and relative with no traversal; no symlinks, hard links, special/sparse
files or PAX overrides. Both safe-parsed YAML Global.model_name values match the selected
models. Six regular files expand to 12,917,608 bytes, below the 256-file/500,000,000-byte
inventory limits. No extraction, inventory or provider call occurred during inspection.

## Completed learner checkpoint: extract the verified archives and freeze inventory

Learner executed the following group into new directories/profile:

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor && \
printf '%s\n' \
  '50446e5d01ac2a73d5319c89513281f6578414c888c602f9af13f93feefffc58  var/ocr-paddle-assets-v1/det.tar' \
  'e595b4cf2ffad19fbb5a61ba345d63939577a3ab8717b6e5995642590c9101b4  var/ocr-paddle-assets-v1/rec.tar' | shasum -a 256 -c - && \
mkdir var/ocr-paddle-assets-v1/det var/ocr-paddle-assets-v1/rec && \
tar -xf var/ocr-paddle-assets-v1/det.tar --strip-components 1 -C var/ocr-paddle-assets-v1/det && \
tar -xf var/ocr-paddle-assets-v1/rec.tar --strip-components 1 -C var/ocr-paddle-assets-v1/rec && \
uv run --locked --no-sync python -m extraction_workbench.adapters.ocr inventory \
  --config configs/extract-rules.toml \
  --det-dir var/ocr-paddle-assets-v1/det \
  --rec-dir var/ocr-paddle-assets-v1/rec \
  --output var/ocr-paddle-profile-v1.toml
```

Expect both archive checks to print OK and inventory to print `assets: 6`,
`readiness: unverified` and a configuration SHA-256. Return the complete output. Hash checks
bind extraction to the exact member-validated archives above; a changed hash stops the group.
Fresh directories prevent overwrites on a rerun, and each later command requires the previous
step to succeed. Leave partial outputs in place on error and return the diagnostic. The
archive root is stripped once, placing only the three inspected files in each new component
directory. Inventory verifies/hashes all files and writes a new read-only operator profile;
the default rules profile remains unmodified. No engine construction/inference is requested.

Mentor verified checksum command execution, bsdtar member listing/flags, inventory argument
help and shell syntax only. A sandbox uv cache-access denial during help inspection was
avoided by using the installed .venv interpreter for help; no permission change or installation
was needed. Learner subsequently executed the group successfully; observed identities follow.

## Observed extracted inventory and profile — 2026-10-20

Learner reported both archive checks OK and inventory `assets: 6`, `readiness: unverified`.
Mentor loaded the saved profile and independently verified all file hashes against both
the declared inventory and original archive-member bytes. Combined six files: 12,917,608 bytes.
Profile file is read-only (0400), profile ID extract-paddle-v1, rules mode, declared CPU
English PaddleOCR with runtime 3.3.1. Default configs/extract-rules.toml stays unprovisioned.

| Identity | Observed SHA-256 |
|---|---|
| Canonical configuration | dc284f2bcdf0fc0fc0b8b561fe9fe1c12b4165f8c2aecb0660fd80fd7e882c82 |
| var/ocr-paddle-profile-v1.toml bytes | 5ec7e6f0b52a4b6dde0b9b4cbfda64ce326f69a550f25883f528779d0425410c |
| Complete asset manifest | 77d1ad83ae5be60da418b76a411296635173e9f09f6d024b8dbe28fb4129891c |

Inventory proves declared local asset identity, not SDK construction or inference. No provider
was imported or run by mentor readback. The lock SHA-256 remains unchanged.

## First actual probe: retained failure and guarded lookup correction

The first handed-off command used this now-preserved output directory:

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor && \
EXTRACT_OCR_PROFILE=/Users/Yasir.Ali/yasir_docs/document-extractor/var/ocr-paddle-profile-v1.toml \
EXTRACT_OCR_PROBE_OUTPUT=/Users/Yasir.Ali/yasir_docs/document-extractor/var/t020-real-ocr-probe-v1 \
uv run --locked --no-sync pytest -q -m real_ocr tests/real/test_ocr.py
```

The learner subsequently supplied a pytest failure at output.mkdir: FileExistsError,
1 failed in 0.96s. That invocation did not reach provider execution. Readback found an
earlier failed v1 probe, with no capture or raw polygon drawing:

- Probe ID b4d24084-c3be-4b2d-b5ae-646555497824; status failed, provider_readiness false.
- error_code ocr_runtime_spawn_forbidden; diagnostic_type OCRError; zero regions, text_check false.
- Worker elapsed 10.757256624987349s, reaped true, returncode 0 (caught failure), no termination.
- READY.json SHA-256 d7f7337a3272aabfc9a5dba9c63b4306b4ae5fe980dbb856fa7a62143ada885a.
- Original adapter SHA-256 48ee38e7371cb4e5a9fa01fe3a1e0d1ded571dc72415ed12cb8364e2a27d79c4.

Receipt input/profile hashes, current lock and earlier code match readback. The first receipt
retains only the error class, so it does not identify the exact offending subprocess request.
Installed and tagged Paddle 3.3.1 sources expose two definite import-time conflicts with
our guard: [module startup](https://github.com/PaddlePaddle/Paddle/blob/v3.3.1/python/paddle/utils/cpp_extension/cpp_extension.py)
invokes [optional nvcc/ccache discovery](https://github.com/PaddlePaddle/Paddle/blob/v3.3.1/python/paddle/utils/cpp_extension/extension_utils.py)
using which subprocesses, even for this CPU candidate. Their caught errors still count as
forbidden spawn attempts. These source-identified paths are corrected; actual retry evidence
is needed to determine whether any other compatibility issue remains.

Only the two exact list queries [which, nvcc] and [which, ccache], with no extra positional
arguments and only optional stderr, now use shutil.which in-process during SDK imports.
Missing tools remain CalledProcessError(1), allowing the SDK's normal optional-tool absence
handling. No tool is installed or executed. All other requests still reach the spawn guard.
The patch restores check_output even after import errors and before model construction.
Network/download/model-lookup guards, deadlines, assets, versions and text checks are unchanged.

Nine added deterministic cases cover found/missing tools, restoration after exceptions,
other commands/options remaining blocked, swallowed optional-tool absence, and shim removal
before constructor calls. Final verification: 908 passed / one real_ocr deselected (56.00s),
Ruff/format (40 files) and mypy (20 source files) pass. An initial full run had one native
pipeline_identity_changed failure because the mentor edited source during execution;
the unchanged-source rerun passed. These are synthetic checks, not actual OCR success.

## Second actual probe: startup correction insufficient

The learner executed the following fresh-v2 command; v1 remains preserved:

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor && \
EXTRACT_OCR_PROFILE=/Users/Yasir.Ali/yasir_docs/document-extractor/var/ocr-paddle-profile-v1.toml \
EXTRACT_OCR_PROBE_OUTPUT=/Users/Yasir.Ali/yasir_docs/document-extractor/var/t020-real-ocr-probe-v2 \
uv run --locked --no-sync pytest -q -m real_ocr tests/real/test_ocr.py
```

Learner reported 1 failed in 14.07s, with ocr_runtime_spawn_forbidden at the test's status
assertion. Actual v2 READY.json independently confirms the same controlled failure:

| Observation | Retained value |
|---|---|
| Probe ID | 2ebbd78a-4e32-48a6-82df-2da31df0fb23 |
| Error / diagnostic | ocr_runtime_spawn_forbidden / OCRError |
| Readiness / text / regions | false / false / 0 |
| Worker | elapsed 13.860116958006984s; reaped true; returncode 0; terminated false |
| READY.json SHA-256 | 3ac89e498233c33881fcf09520bcd6811f3d40d0eedc1db104cbcc0b4e71e49d |
| Adapter SHA-256 | 2d005d9624f84070e01e4d5ba6b1a5c11216183d0fe570ff987b71a39e5771b9 |

Saved input/profile/lock/code identities match readback; no capture/raw-polygons exists.
The first patch was insufficient; neither generic receipt names the blocked source. Further
read-only inspection found other potential import-time subprocess paths, including Paddle's
[Darwin AVX probes](https://github.com/PaddlePaddle/Paddle/blob/v3.3.1/python/paddle/base/core.py)
and standard-library platform helpers used by CPU-info imports. These are candidates from
source, not an observed v2 call trace; no additional bypass is justified by this receipt.

## Safe diagnostic change and verification

All existing guarded process requests remain rejected. A blocked spawn carries a bounded diagnostic
with the guarded API (Popen/system/posix_spawn) plus a known library module and source line.
The walker inspects at most 32 frames, checks an explicit public-library root set and ASCII
identifier module components, and emits at most 64 characters. Unknown sources become other.
It does not serialize command arguments, shell strings, full paths or frame locals.

Direct failures propagate that source; swallowed attempts retain their first diagnostic so
the later audit failure remains informative. The worker preserves the safe diagnostic in
ProbeReply and READY.json. The real pytest assertion now prints error_code and diagnostic_type
together; its success/accuracy criteria are unchanged. Model files, dependency versions,
provider guards, expected text, limits and source handling remain unchanged.

Ten new deterministic cases cover three guarded APIs, omitted unknown/malformed module labels,
direct/swallowed requests, worker reply propagation and failed READY retention. Final checks:
918 passed / one real_ocr deselected (58.02s), Ruff/format (40 files) and mypy (20 source files)
pass. No actual provider import/construction/inference was executed by mentor verification.
This improves diagnosis; the controlled provider incompatibility remains unresolved.

## Third actual probe: measured caller

The learner executed this diagnostic command into fresh v3:

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor && \
EXTRACT_OCR_PROFILE=/Users/Yasir.Ali/yasir_docs/document-extractor/var/ocr-paddle-profile-v1.toml \
EXTRACT_OCR_PROBE_OUTPUT=/Users/Yasir.Ali/yasir_docs/document-extractor/var/t020-real-ocr-probe-v3 \
uv run --locked --no-sync pytest -q -m real_ocr tests/real/test_ocr.py
```

Learner reported 1 failed in 2.89s. The diagnostic is now measured rather than inferred:
`spawn:Popen:paddle.base.core:97`. Local READY readback confirms:

| Observation | Retained value |
|---|---|
| Probe ID | 87aaf281-32ce-4ee3-875a-70053eeb43eb |
| Error / diagnostic | ocr_runtime_spawn_forbidden / spawn:Popen:paddle.base.core:97 |
| Readiness / text / regions | false / false / 0 |
| Worker | elapsed 2.6293342910066713s; reaped true; returncode 0; terminated false |
| READY.json SHA-256 | f29acefa2c41e334aebcf891b9bbf3d0c04c1b1851168a19cb62970133f1fad9 |
| Adapter SHA-256 | e3cf1bed87073d6cd1384d8e957e12feb738fa7e5d0b243c9e182a407dfa4f74 |

Installed core.py line 97 invokes Popen for the fixed leaf7_features/grep AVX query. Its
avx_supported function first tries a similar os.popen features/grep query, then the fallback.
The [tagged Paddle core source](https://github.com/PaddlePaddle/Paddle/blob/v3.3.1/python/paddle/base/core.py)
confirms both paths; installed line numbers differ from the tagged file. This is now a known
startup integration defect for the declared worker controls, not a model/text mismatch.

## Native ARM64 startup correction

The [Intel instruction-set documentation](https://www.intel.com/content/www/us/en/support/articles/000005779/processors.html)
describes AVX in the Intel architecture family. For the already required native Darwin/arm64
process, x86 AVX absence is derived from architecture, not measured by executing sysctl.
The shim handles only the exact two pinned core command shapes, with caller module exactly
paddle.base.core, during the explicit guarded import phase. It does not apply to other
platforms/callers, changed commands/options or model construction.

The first query returns an empty memory stream; the second returns a small memory query
result consumed through communicate and returncode=1, meaning no AVX match. It has no PID
and launches no process; this is not a measured shell/sysctl exit status or worker receipt.
All other invocations fall through to existing guards. Both API replacements restore on
exceptions and before constructor execution. Successful captures identify the derived policy
as `architecture_policy: native-arm64-no-x86-avx-v1`, alongside actual model/runtime identities.

PaddleX can [defer the Paddle import](https://github.com/PaddlePaddle/PaddleX/blob/v3.4.3/paddlex/utils/device.py)
until device/predictor initialization. The adapter now explicitly imports Paddle inside the
guarded startup scope before importing PaddleOCR/constructing a model. A regression verifies
that ordering; fake-provider tests provide a fake Paddle module and import no real SDK.

Ten new cases cover architecture-derived answers/restoration, other platforms/callers, changed
commands/options, explicit runtime priming and constructor scope. Final finalized-source run:
928 passed / one real_ocr excluded (57.71s), Ruff/format (40 files) and mypy (20 source files)
pass. An earlier synthetic run passed before the added lazy-import ordering assertion exposed
missing explicit priming; it was fixed and the full suite rerun. No SDK files, model/profile,
dependency versions, guard denial, budgets, text expectations or frozen corpus/scorer changed.
Actual model compatibility after this correction is still unmeasured.

## Fourth actual probe: passed under the measured correction

Learner executed this command into fresh v4; do not rerun it into the existing output:

```sh
cd /Users/Yasir.Ali/yasir_docs/document-extractor && \
EXTRACT_OCR_PROFILE=/Users/Yasir.Ali/yasir_docs/document-extractor/var/ocr-paddle-profile-v1.toml \
EXTRACT_OCR_PROBE_OUTPUT=/Users/Yasir.Ali/yasir_docs/document-extractor/var/t020-real-ocr-probe-v4 \
uv run --locked --no-sync pytest -q -m real_ocr tests/real/test_ocr.py
```

Learner supplied `1 passed in 10.52s`. Mentor read the actual receipt/capture and validated
the typed result, exact two recognized strings, four retained file hashes, source/lock/profile/
asset/bitmap joins, bounded successful worker and image dimensions. No provider was rerun
by the mentor; readback/visual inspection is distinct from learner real execution.

| Observation | Actual value |
|---|---|
| Probe ID | 561be268-4158-4327-a79d-6aae9fdb45df |
| Capture ID | 32a2edea-7b83-43e4-a05f-4179e1d4064b |
| Status / error / diagnostic | passed / null / null |
| Provider readiness / text check / regions | true / true / 2 |
| Worker | elapsed 10.253030166000826s; 1,294 output bytes; reaped true; returncode 0; not terminated |
| Bitmap / frame | 1200 x 400; input-bitmap-pixels |
| Adapter code SHA-256 | 9ee6a39643e0db8c34dae5c18a55ebf02b401f126c3c134e311d81d22f512393 |
| READY.json SHA-256 | 24de2f28ddd6c42ad635d1c1338c4422b35634db6563816e00de88822c7fc773 |
| capture.json SHA-256 | e919992b3996d523e49ff2d9e0f54062ad25132e38319f165128241dd25af9a1 |
| raw-polygons.png SHA-256 | 6da8496c8c11cd7a08c075fafaee829ee88d0a0164b5ca72f0d16433ed492a29 |

Recognized text in order is exactly INVOICE TEST 2048 and TOTAL USD 123.45. Provider scores
are 0.9997925758361816 and 0.994655430316925; these are SDK scores, not accuracy estimates.
Mentor inspected the 1200x400 drawing: each red quadrilateral encloses its complete printed
line without visible clipping/displacement. All six actual local asset hashes remain verified;
manifest 77d1ad83ae5be60da418b76a411296635173e9f09f6d024b8dbe28fb4129891c, canonical
profile dc284f2bcdf0fc0fc0b8b561fe9fe1c12b4165f8c2aecb0660fd80fd7e882c82.

Identities retain PaddleOCR 3.4.0, PaddlePaddle 3.3.1, PaddleX 3.4.3, Python 3.12.14,
PP-OCRv5_mobile_det / en_PP-OCRv5_mobile_rec and architecture_policy
native-arm64-no-x86-avx-v1. The lock matches the pinned 87-package artifact. Worker completion
used existing local assets/controls and the 60-second budget. This measures the adapter with
its explicit startup compatibility policy, not an unmodified upstream startup under the guard.
It does not certify OS-wide network/process isolation.

## Completed learner checkpoint: inspect raw result and review T020

Open the displayed raw-polygons image (var/t020-real-ocr-probe-v4/raw-polygons.png). Check:

1. Both displayed lines match the two recognized strings exactly, including 2048 and 123.45.
2. Each red polygon encloses its entire corresponding text line; no shifted/cropped box or
   unrelated extra region appears.

The receipt/capture remain inspectable in the same directory. After inspection, learner
explicitly accepts or rejects the T020 result/implementation review. No more real command
is required for this checkpoint and no output directory should be overwritten. Under the
working agreement, learner explicitly replied Approve T020 on 2026-10-20; the review is
accepted and T020 is complete. T021 remains unapproved.
Independent explanation remains unassessed. Canonical source-to-preview transforms, EXIF/
rotation and mixed-page/corpus behavior need their later scoped verification. The default
rules profile remains unprovisioned and frozen T019 negative corpus results are unchanged.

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
| Deterministic adapter/controller checks | 82 adapter cases; 928 total passed / one real_ocr deselected; simulated provider paths only |
| Learner-generated lock and pin review | Observed; 87 packages, 43 additions, no prior-pin changes/removals |
| Installed optional distributions | Learner sync succeeded; version/editable metadata matches |
| Native import compatibility | Learner observed all five exact-version imports OK; ccache warning non-blocking |
| Acquired archive identities/members | Learner downloads and mentor readback verified; two exact hashes retained |
| Extracted local asset inventory/profile | Learner completed; six file hashes/profile identity verified by mentor |
| Actual bounded OCR text/polygon probe | v4 learner-run passed; two exact lines/raw regions, joined identities and successful owned worker verified; prior failures retained |
| Learner raw-result/implementation review | Accepted by explicit Approve T020 on 2026-10-20 |
| Canonical alignment / mixed-page extraction | Later T021/T022; unverified |
| Independent learner explanation | Unassessed |

T020 is complete after learner acceptance of the measured passing outcome and raw-result
review. Failed prior runs remain failed and retained. No full Extract
readiness, OCR accuracy improvement or native classification repair is established by this tooling.
