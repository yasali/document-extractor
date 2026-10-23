#!/bin/zsh
set -eu

project_root=${0:A:h}
cd "$project_root"

python="$project_root/.venv/bin/python"
alembic="$project_root/.venv/bin/alembic"
workbench="$project_root/.venv/bin/extract-workbench"
profile="$project_root/var/ocr-paddle-profile-v1.toml"
audit="$project_root/var/t043-evidence-review-v1"
review="$project_root/var/t043-overlay-review-v1.json"
review_sha=69200bac51ab6a13a7063be3461151eac55f77972fee69567e19db24d1e2030b
runtime="$project_root/var/local-ui-v1"
port=${1:-8001}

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
  --config "$profile" \
  --native-layout stacked-v2 \
  --ocr-audit "$audit" \
  --ocr-review "$review" \
  --ocr-review-sha256 "$review_sha" \
  --database "$runtime/journal.sqlite" \
  --artifacts "$runtime/artifacts"
