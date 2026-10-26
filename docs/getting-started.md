# Set up Document Extractor

The [README quickstart](../README.md#quickstart) is the first-run route for a fresh clone:
Python 3.12 + uv, locked core dependencies, a new SQLite journal, then the browser in native-rules
mode. It requires no model assets. The walkthrough uses [a synthetic invoice](../examples/demo-invoice.pdf).
The commands below assume the repository root and a POSIX shell.

## Enable local LLM extraction

The LLM implementation is in `main`. This setup enables **native PDF text → local Qwen → source
checks → UI**. It does not enable OCR, and it does not require the maintainer's `var/` contents.
The current verified target is macOS ARM64/Python 3.12. Other environments need their own
compatibility checks; this is not a packaged one-click desktop release.

### 1. Install the optional tokenizer dependency

After the core quickstart installation, add the model extra:

```sh
uv sync --locked --extra model-ollama --python 3.12 --no-python-downloads
```

On an environment already provisioned with OCR, include `--extra ocr-paddle` as well if those
packages must be retained. A plain core sync can remove optional packages.

### 2. Provision the local model

Install [Ollama from its official source](https://docs.ollama.com/quickstart), then start its
local service. The desktop app can manage this; `ollama serve` is an alternative in a separate
terminal when no Ollama service is already running. Use local models, not a cloud endpoint.

Download the selected model:

```sh
ollama pull qwen3:4b-instruct-2507-q4_K_M
ollama --version
```

This is an explicit model download. The runtime stays independent of the workbench; stopping the
workbench does not stop Ollama. The live profile currently pins:

| Identity | Declared value |
| --- | --- |
| Endpoint | `http://127.0.0.1:11434` |
| Runtime | `0.40.11` |
| Model tag | `qwen3:4b-instruct-2507-q4_K_M` |
| Model digest | `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0` |
| Tokenizer revision | `cdbee75f17c01a7cc42f958dc650907174af0554` |
| Tokenizer library | `tokenizers==0.23.3` |

The upstream tag or installed runtime can change. A different version/digest is not silently
accepted. Use a compatible pinned installation or deliberately requalify a new local profile
with retained compatibility evidence; changing a pin alone does not establish compatibility.

### 3. Create your local asset profile

`configs/extract-live-model.toml` is a reference profile whose asset paths reflect the development
machine. Do not use those paths on your machine. The following one-time setup downloads only the
four declared tokenizer/config/license files from the pinned official Qwen repository revision,
verifies their expected SHA-256 hashes and writes `var/model-local.toml` with your absolute paths.
It downloads data files, not model Python code. Existing asset bytes are checked; an existing
local profile is preserved by stopping before any edits.

```sh
uv run --locked --no-sync python - <<'PY'
import hashlib
import tomllib
import urllib.request
from pathlib import Path

reference = Path("configs/extract-live-model.toml")
local = Path("var/model-local.toml")
if local.exists():
    raise SystemExit("var/model-local.toml exists; inspect it before changing your setup.")
text = reference.read_text()
model = tomllib.loads(text)["model"]
assets = Path("var/model-assets/qwen3-instruct").resolve()
assets.mkdir(parents=True, exist_ok=True)
base = "https://huggingface.co/" + model["tokenizer_repository"]
base += "/resolve/" + model["tokenizer_revision"] + "/"
for asset in model["assets"]:
    target = assets / asset["name"]
    if target.exists():
        data = target.read_bytes()
    else:
        with urllib.request.urlopen(base + asset["name"], timeout=60) as response:
            data = response.read(128 * 1024 * 1024 + 1)
    if len(data) > 128 * 1024 * 1024:
        raise SystemExit("Asset exceeds setup size limit: " + asset["name"])
    if hashlib.sha256(data).hexdigest() != asset["sha256"]:
        raise SystemExit("Asset hash mismatch: " + asset["name"])
    if not target.exists():
        with target.open("xb") as output:
            output.write(data)
    # TOML string escaping keeps Windows backslashes valid if adapting this recipe.
    text = text.replace(asset["path"], str(target).replace("\\", "\\\\"))
    print("Verified:", asset["name"])
with local.open("x") as output:
    output.write(text)
print("Created:", local.resolve())
PY
```

Review the [pinned Qwen assets](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554)
and their licenses before use. The four expected hashes are in the reference profile.

Inspect the exact local identity without generating an invoice result:

```sh
uv run --locked --no-sync python -m extraction_workbench.adapters.ollama inspect \
  --config var/model-local.toml
```

A successful inspect still reports `readiness: unverified`; it verifies declared identity, not
invoice extraction quality. `doctor` also reports model readiness as unverified and can return
exit3 for a model profile by design. Neither is a substitute for a real processing attempt.

### 4. Run the LLM browser

Stop the native quickstart server with Ctrl+C, then reuse its explicitly initialized storage:

```sh
uv run --locked --no-sync extract-workbench serve \
  --port 8001 \
  --config var/model-local.toml \
  --extractor llm \
  --database var/quickstart/journal.sqlite \
  --artifacts var/quickstart/artifacts
```

Open http://127.0.0.1:8001/. The session description says **local Qwen field extraction**.
Upload the included sample, click **Add document**, then **Start new attempt**. Confirm a terminal
outcome, inspect proposed values/statuses and use source buttons. All earlier native attempts
remain in storage. Runtime/model identity, token counts, full-input budgets and exact source
quotes are checked; failures are retained and do not trigger a rules fallback.

## Scans and photographs

Image upload acceptance is not OCR availability. Native-only modes can accept a PNG/JPEG
container but cannot produce its text. The optional reviewed OCR path needs:

- macOS ARM64 and the locked `ocr-paddle` extra;
- matching PaddleOCR/Paddle/PaddleX versions and locally hash-verified detection/recognition assets;
- an explicit OCR profile, source-geometry qualification and a current hash-bound audit/review;
- `--ocr-config` plus all three audit/review arguments for the LLM CLI.

This project does **not** yet include a portable, end-to-end OCR provisioning wizard. The scripts
`start-llm-ui.sh` and `start-local-ui.sh` use the maintainer's ignored OCR profile and review packs.
They are useful on that provisioned host, but a clone does not contain their prerequisites.
Do not copy another machine's audit and treat it as current qualification.

See [OCR compatibility](evaluation/extract-ocr-compatibility.md),
[geometry qualification](evaluation/extract-ocr-geometry.md),
[the current LLM guide](llm-extraction.md) and [the CLI runbook](extract-runbook.md).
The configured OCR language is English; recognition of other languages is not certified.
