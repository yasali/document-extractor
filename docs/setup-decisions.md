# Setup evidence and decisions

## 2026-10-18 — Learner-run tool inventory

Evidence: learner-pasted output from `git --version`, `uv --version`, `specify version` and `specify init --help`.

| Item | Observed value | Limit |
| --- | --- | --- |
| Git | 2.54.0 (Apple Git-157) | Project metadata restored from the verified GitHub repository after the folder move; root and origin checked |
| uv | 0.12.5; Homebrew 2026-08-14; aarch64-apple-darwin | No Document Extractor environment exists yet |
| Specify CLI | 1.1.3 | Project-local Spec Kit files still absent |
| Specify interpreter | Python 3.14.7 | This is the CLI interpreter; it does not establish the application Python version |
| Platform reported by CLI | Darwin, arm64 | No new hardware audit needed |
| Initialization options | `--here`, `--integration codex`, `--integration-options="--skills"`, `--script sh` | Supported syntax observed; initialization has not been run |
| Overwrite behavior | Help describes `--force` as merge/overwrite in a nonempty directory | Avoid choosing overwrite behavior before reviewing scope and current files |

Keep the existing Spec Kit release. Proposed application Python remains 3.12 from the guide, with selection deferred to the approved foundation task. No installation or upgrade is needed to resolve the version check.

The learner ran `pwd` and `git rev-parse --show-toplevel`. The working directory is `/Users/Yasir.Ali/yasir_docs/document-extractor`, but Git reports `/Users/Yasir.Ali` as its repository root. This confirms ancestor-repository discovery; the branch indicator did not identify a project-local repository.

The learner then ran `git init -b main`; Git reported a new repository at `/Users/Yasir.Ali/yasir_docs/document-extractor/.git/`. Their verification returned `/Users/Yasir.Ali/yasir_docs/document-extractor`. This was correct at that checkpoint. The subsequent folder move left no local `.git`, so Git again discovered the home repository.

The learner delegated Git repair and local commits. The mentor verified the GitHub repository `https://github.com/yasali/document-extractor.git`, default branch `main`, and cloned it into `/private/tmp/document-extractor-git-recovery-20261018`. Its only tracked files were README and LICENSE, both identical to the current files. The mentor moved the clone's `.git` into this project without replacing working files. Read-only verification now reports the project root, correct origin, branch `main`, and existing initial commit `fc8d3e2`. The home repository was not modified. Local commits for agreed work are delegated; pushing is not included. Conceptual understanding remains unassessed.

Next learner action: run `specify init --here --integration codex --integration-options="--skills" --script sh` in the project terminal. Use the current directory because it already contains the guide and records. The root was inspected: no `.specify/`, `.agents/` or root `AGENTS.md` exists. Use the normal interactive nonempty-directory confirmation; no forced overwrite option is supplied. Inspect generated files and instructions before constitution work. The command is pending.

OCR, renderer, model compatibility, dependency versions and startup commands remain unselected/unverified for Document Extractor.
