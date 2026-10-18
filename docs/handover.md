# Document Extractor handover inventory

Inspected 2026-10-18 (Europe/Stockholm). Tool inventory and project setup are verified; constitution v1.0.0 is approved. Learner transfer exercises remain pending. No application implementation is authorized or completed by this inventory.

## Current position and evidence

- At inspection, this directory contained only `Document_Extraction_Workbench_Implementation_and_Learning_Guide.md`; no project-local `.git`, Spec Kit installation, Python scaffold, source or tests existed.
- Previous repository: `/Users/Yasir.Ali/yasir_docs/docs-assistant`. Inspected its `AGENTS.md`, `README.md`, `pyproject.toml`, Spec Kit integration manifests, setup record, source modules, test inventory and saved acceptance/gate reports. No checks, model calls or setup scripts were executed.
- Its `docs/evidence/p1-a/acceptance.md` and `gate.md`, dated 2026-10-17, report technical verification with 582 passing tests and pending human/curriculum acceptance. These are historical agent-reviewed reports, not checks rerun in this session or proof of learner mastery.
- The separate cumulative curriculum was not supplied or located in the inspected context. The current guide's transfer map supplies provisional continuity; do not assume the entire earlier curriculum was completed.

## Reuse inventory

Statuses describe the inspected asset or gap; they do not assert runtime readiness.

| Item | Status | Observed evidence | Reuse recommendation |
| --- | --- | --- | --- |
| Agent instructions | needs adaptation | Previous `AGENTS.md` protects expectations and bounds tasks, but contains a broader execution delegation for that repository | Draft extraction-specific rules later; follow the current learner-run command agreement |
| Spec Kit project integration | exists | Learner initialized the current project; inspected manifests record version 1.1.3 with ten Codex skills and six shell scripts | Retain this installed version and use the ratified constitution v1.0.0 for feature drafting |
| Local model adapter | needs adaptation | `generator.py` has runtime/usage records, provider identity checks and an Ollama implementation; `provider_output.py` selects at most two passages | Reuse provider-boundary ideas; replace question/passage contracts and retest nested extraction schemas rather than copying the adapter unchanged |
| Evaluation implementation | needs adaptation | `evaluation.py` imports question, evidence-span and retrieval contracts; focused evaluator/artifact tests exist | Preserve the earlier evaluator; design a field/row/status scorer and an extraction-specific interface |
| Reusable evaluation skill | not implemented | Project-local skill inventory contains Spec Kit skills; no dedicated evaluation skill was identified there | Check any user-supplied external skill later; do not assume this infrastructure exists |
| Run manifests and traces | needs adaptation | `evaluation.py` records portable results; `tracing.py` has a SQLite request/event journal and documentation-answer stages | Reuse identity, explicit failure and timing patterns; add document/page/OCR/schema/review-policy identities |
| Quality tests and operator workflow | exists | `pyproject.toml` configures pytest, Ruff and strict mypy; README supplies commands; saved gate records past checks | Adapt paths and assertions; let learner execute checks once prerequisites exist |
| Automated CI/release workflow | not implemented | No `.github` directory was present; saved acceptance explicitly leaves later release gates pending | Do not claim an inherited CI or completed release process; specify the required workflow when scoped |
| UI/API scaffolding | needs adaptation | `api.py`, Jinja template and JavaScript exist | Reuse simple framework conventions; design upload/page preview and field evidence without importing search modules |

## New responsibilities

The current guide introduces native-text/OCR routing per page, coordinate transforms, field missingness, decimal arithmetic, durable revision-bound approval, replay safety, export recovery and compatible schema evolution. These remain planned work in Document Extractor.

The first transfer exercise revisits two earlier concepts: evidence references versus semantic support, and software-contract checks versus measured model quality. Answers and independence are pending.

## Next exact step

Learner supplied the four tool-command outputs: Git 2.54.0 (Apple Git-157), uv 0.12.5 and Spec Kit CLI 1.1.3. The initialization help supports `--here`, Codex skills and shell scripts. See `setup-decisions.md`. Prediction and recall answers were not supplied; understanding is not inferred.

Initial learner-run root inspection returned `/Users/Yasir.Ali`. The learner initialized local Git and verified the intended root, but a later folder move left that metadata absent. With explicit learner delegation, the mentor restored metadata from the verified `yasali/document-extractor` GitHub repository, preserving initial commit `fc8d3e2`, README, LICENSE and all project records. The root is now `/Users/Yasir.Ali/yasir_docs/document-extractor`, with branch `main` and the correct GitHub origin. Git management and local commits for agreed work are delegated; other learning commands remain learner-run.

Learner completed in-place Spec Kit initialization and supplied successful output. Mentor inspected generated artifacts and drafted the constitution; the learner explicitly approved v1.0.0 on 2026-10-18. Following the learner's request to continue, the Extract specification and built-in quality checklist are drafted under `specs/001-extract-documents`. The next action is learner inspection and review of those documents before clarification or planning. See `feature-register.md`. The guide's `extract-workbench` commands remain future application commands and do not exist here.
