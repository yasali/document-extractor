# Setup evidence and decisions

## 2026-10-18 — Learner-run tool inventory

Evidence: learner-pasted output from `git --version`, `uv --version`, `specify version` and `specify init --help`.

| Item | Observed value | Limit |
| --- | --- | --- |
| Git | 2.54.0 (Apple Git-157) | Project metadata restored from the verified GitHub repository after the folder move; root and origin checked |
| uv | 0.12.5; Homebrew 2026-08-14; aarch64-apple-darwin | No Document Extractor environment exists yet |
| Specify CLI | 1.1.3 | Learner initialized the project-local Codex skills integration successfully |
| Specify interpreter | Python 3.14.7 | This is the CLI interpreter; it does not establish the application Python version |
| Platform reported by CLI | Darwin, arm64 | No new hardware audit needed |
| Initialization options | `--here`, `--integration codex`, `--integration-options="--skills"`, `--script sh` | Learner executed initialization and supplied successful output |
| Overwrite behavior | Help describes `--force` as merge/overwrite in a nonempty directory | Avoid choosing overwrite behavior before reviewing scope and current files |

Keep the existing Spec Kit release. Proposed application Python remains 3.12 from the guide, with selection deferred to the approved foundation task. No installation or upgrade is needed to resolve the version check.

The learner ran `pwd` and `git rev-parse --show-toplevel`. The working directory is `/Users/Yasir.Ali/yasir_docs/document-extractor`, but Git reports `/Users/Yasir.Ali` as its repository root. This confirms ancestor-repository discovery; the branch indicator did not identify a project-local repository.

The learner then ran `git init -b main`; Git reported a new repository at `/Users/Yasir.Ali/yasir_docs/document-extractor/.git/`. Their verification returned `/Users/Yasir.Ali/yasir_docs/document-extractor`. This was correct at that checkpoint. The subsequent folder move left no local `.git`, so Git again discovered the home repository.

The learner delegated Git repair and local commits. The mentor verified the GitHub repository `https://github.com/yasali/document-extractor.git`, default branch `main`, and cloned it into `/private/tmp/document-extractor-git-recovery-20261018`. Its only tracked files were README and LICENSE, both identical to the current files. The mentor moved the clone's `.git` into this project without replacing working files. Read-only verification now reports the project root, correct origin, branch `main`, and existing initial commit `fc8d3e2`. The home repository was not modified. Local commits for agreed work are delegated; pushing is not included. Conceptual understanding remains unassessed.

## Project-local Spec Kit and constitution

The learner executed `specify init --here --integration codex --integration-options="--skills" --script sh` and accepted its nonempty-directory confirmation. Output reported successful installation. Mentor inspection confirmed ten `.agents/skills/` entries, six executable shell scripts, integration manifests at version 1.1.3, templates, bundled workflow and a placeholder constitution. Previously committed files were unchanged by initialization. No extension hook configuration was present. The agent directory currently contains the reusable skills, which belong in version control; no credential artifacts were identified there.

The learner invoked the Spec Kit skills in chat. Only the constitution was ready for drafting; the other workflows lacked prerequisites. The mentor resolved the active constitution template through `.specify/scripts/bash/resolve-template.sh constitution-template --json` and drafted the project principles from the guide. The learner explicitly approved the draft on 2026-10-18. Version 1.0.0 is now ratified with that date; the temporary impact report was removed before committing. No principle was changed during finalization.

The Extract specification and built-in quality checklist are approved; see `feature-register.md`. The learner requested continued drafting after a chat prompt was pasted into zsh. The mentor reproduced that parse error without executing the prompt, resolved the specification/checklist templates, and prepared the documents. Clarification is complete after the learner chose rejection of bundled business documents; multi-page single invoices remain supported. The learner then completed plan-template setup and approved the resulting design documents. A custom 32-item design requirements-quality checklist is generated for reviewer decisions; no task list, application scaffold or dependency installation exists.

## Proposed environment additions — not installed

The design proposes pdfplumber/pypdfium2, native ARM64 CPU PaddleOCR/PaddlePaddle with an explicit Tesseract alternative, and the existing local Ollama model through a new extraction adapter. Official platform support is documented; installed imports/inference and exact dependency compatibility remain unverified. Exact pins must come from learner-run resolution and be locked; no automatic upgrade, source build, Rosetta environment, hosted processing or model download was performed.

Proposed startup is the future `extract-workbench serve --port 8001`; it does not exist yet. Proposed finite policies are centralized in `specs/001-extract-documents/research.md` R7 and remain subject to design review and real experiments. See the feature quickstart for the separation between existing document-review commands and application commands requiring implementation.
