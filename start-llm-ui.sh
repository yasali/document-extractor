#!/bin/zsh
set -eu

project_root=${0:A:h}
cd "$project_root"

python="$project_root/.venv/bin/python"
alembic="$project_root/.venv/bin/alembic"
workbench="$project_root/.venv/bin/extract-workbench"
profile="$project_root/var/ocr-paddle-profile-v1.toml"
audit="$project_root/var/t046-evidence-review-v1"
review="$project_root/var/t046-overlay-review-v1.json"
review_sha=fcd1b304d9a5e3edf38a8ec8da0cf7c277c937bc9361b53d5ed4f90391bf6b55
runtime="$project_root/var/local-llm-ui-v1"
port=${1:-8766}

for required in "$python" "$alembic" "$workbench" "$profile" "$audit/READY.json" "$review"; do
  if [[ ! -e "$required" ]]; then
    print -u2 "Required local setup is missing: $required"
    exit 3
  fi
done

if [[ -L "$runtime" ]]; then
  print -u2 "The local UI runtime path must be a directory, not a link: $runtime"
  exit 2
fi
if [[ ! -e "$runtime" ]]; then
  mkdir -m 700 "$runtime"
  mkdir -m 700 "$runtime/artifacts"
  "$alembic" -c "$project_root/alembic.ini" -x database="$runtime/journal.sqlite" upgrade head
fi
if [[ ! -f "$runtime/journal.sqlite" || ! -d "$runtime/artifacts" ]]; then
  print -u2 "Local UI storage is incomplete: $runtime"
  exit 3
fi

print "Open http://127.0.0.1:$port/ in your browser. Press Ctrl-C here to stop the server."
exec "$workbench" serve \
  --port "$port" \
  --config "$project_root/configs/extract-live-model.toml" \
  --extractor llm \
  --ocr-config "$profile" \
  --ocr-audit "$audit" \
  --ocr-review "$review" \
  --ocr-review-sha256 "$review_sha" \
  --database "$runtime/journal.sqlite" \
  --artifacts "$runtime/artifacts"
