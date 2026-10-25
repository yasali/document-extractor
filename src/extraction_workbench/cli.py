"""Side-effect-free standard-library CLI parsing; services are imported only on demand."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import signal
import socket
import sys
import threading
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

if TYPE_CHECKING:
    from extraction_workbench.config import ProcessingProfile

ROOT = Path(__file__).resolve().parents[2]
NATIVE_DISTRIBUTIONS = ("pdfplumber", "pypdfium2", "pillow")


def doctor_report(profile: ProcessingProfile | None = None) -> dict[str, Any]:
    """Read metadata/assets only. Installed is not a provider compatibility certificate."""
    from extraction_workbench.config import DeclaredOCR, OllamaSettings

    versions: dict[str, str | None] = {}
    for name in (
        "document-extractor",
        "fastapi",
        "uvicorn",
        "pdfplumber",
        "pypdfium2",
        "pillow",
        "sqlalchemy",
        "pydantic",
        "paddleocr",
        "paddlepaddle",
        "tokenizers",
    ):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    assets = []
    if profile is not None:
        declared = list(profile.ocr.assets) if isinstance(profile.ocr, DeclaredOCR) else []
        if isinstance(profile.model, OllamaSettings):
            declared.extend(profile.model.assets)
        for asset in declared:
            try:
                digest = hashlib.sha256()
                with Path(asset.path).open("rb") as stream:
                    while piece := stream.read(65536):
                        digest.update(piece)
                state = "hash_matches" if digest.hexdigest() == asset.sha256 else "hash_mismatch"
            except OSError:
                state = "unavailable"
            assets.append({"name": asset.name, "sha256": asset.sha256, "state": state})
    return {
        "versions": versions,
        "native": {
            "installed": all(versions[n] for n in NATIVE_DISTRIBUTIONS),
            "scope": "native rules only; per-page eligibility still required",
        },
        "ocr": {"available": False, "compatibility": "unverified"},
        "model": {"available": False, "compatibility": "unverified"},
        "assets": assets,
        "profile": profile.redacted_summary() if profile else None,
        "approval_available": False,
        "quality_gate": "not_assessed",
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="extract-workbench", description="Local document extraction workbench."
    )
    commands = parser.add_subparsers(dest="command")
    doctor = commands.add_parser("doctor", help="Read-only versions and declared capabilities")
    doctor.add_argument("--config", type=Path)
    fixtures = commands.add_parser("fixtures", help="Generate the reviewed development subset")
    fixtures.add_argument("--split", choices=("dev",), required=True)
    fixtures.add_argument("--output", type=Path)
    ingest = commands.add_parser("ingest", help="Accept an original container; no extraction claim")
    ingest.add_argument("--file", type=Path, required=True)
    ingest.add_argument("--config", type=Path, default=ROOT / "configs/extract-rules.toml")
    process = commands.add_parser("process", help="Run native rules in foreground")
    process.add_argument("--document", type=UUID, required=True)
    process.add_argument("--config", type=Path, required=True)
    process.add_argument("--retry-of", type=UUID)
    process.add_argument(
        "--native-layout",
        choices=("legacy", "stacked-v1", "stacked-v2"),
        default="legacy",
        help="Explicit native rules layout policy (default: legacy; no OCR/model fallback)",
    )
    process.add_argument("--ocr-audit", type=Path)
    process.add_argument("--ocr-review", type=Path)
    process.add_argument("--ocr-review-sha256")
    inspect = commands.add_parser("inspect", help="Inspect proposal/diagnostic records")
    inspect.add_argument("--document", type=UUID, required=True)
    inspect.add_argument("--attempt", type=UUID)
    evaluate = commands.add_parser(
        "eval", help="Score an explicit saved-result bundle; no extraction"
    )
    evaluate.add_argument("--split", choices=("smoke", "dev"), required=True)
    evaluate.add_argument("--config", type=Path, required=True)
    evaluate.add_argument("--input", type=Path, required=True)
    evaluate.add_argument("--output", type=Path, required=True)
    compare = commands.add_parser("compare", help="Compare two compatible saved evaluation runs")
    compare.add_argument("--baseline", type=UUID, required=True)
    compare.add_argument("--candidate", type=UUID, required=True)
    compare.add_argument("--baseline-dir", type=Path, required=True)
    compare.add_argument("--candidate-dir", type=Path, required=True)
    serve = commands.add_parser("serve", help="Start the loopback JSON API and HTML preview")
    serve.add_argument("--port", type=int, default=8001)
    serve.add_argument("--config", type=Path, default=ROOT / "configs/extract-rules.toml")
    serve.add_argument(
        "--native-layout", choices=("legacy", "stacked-v1", "stacked-v2"), default="legacy"
    )
    serve.add_argument("--ocr-audit", type=Path)
    serve.add_argument("--ocr-review", type=Path)
    serve.add_argument("--ocr-review-sha256")
    for command in (process, serve):
        command.add_argument("--extractor", choices=("rules", "llm"), default="rules")
        command.add_argument(
            "--ocr-config", type=Path, help="Reviewed OCR observation profile for LLM extraction"
        )
    for command in (ingest, process, inspect, serve):
        command.add_argument("--database", type=Path, default=ROOT / "var/workbench.sqlite3")
        command.add_argument("--artifacts", type=Path, default=ROOT / "var/artifacts")
    return parser


def _print(value: Any, *, diagnostic: bool = False) -> None:
    print(
        json.dumps(value, ensure_ascii=False, sort_keys=True),
        file=sys.stderr if diagnostic else sys.stdout,
        flush=True,
    )


def _execute(args: argparse.Namespace) -> int:
    from extraction_workbench.config import load_profile

    if args.command == "doctor":
        profile = load_profile(args.config) if args.config else None
        report = doctor_report(profile)
        _print(report)
        return (
            3 if profile and (profile.mode == "model" or not report["native"]["installed"]) else 0
        )
    if args.command == "fixtures":
        from uuid import uuid4

        from extraction_workbench.fixtures import generate

        output = (args.output or ROOT / "var/fixtures" / str(uuid4())).resolve()
        if not output.is_relative_to(ROOT / "var"):
            from extraction_workbench.api import fail

            raise fail("invalid_fixture_output", exit_code=2)
        manifest = generate(
            ROOT / "configs/fixtures-initial.toml",
            output,
            reference_manifest=ROOT / "data/manifests/extract-initial.json",
        )
        _print({"generated": True, "output": str(output), "case_count": len(manifest["records"])})
        return 0
    from extraction_workbench.api import Workbench, create_app, fail

    if args.command in {"eval", "compare"}:
        from extraction_workbench.evaluation import ReportError, compare_runs, evaluate_retained

        try:
            if args.command == "eval":
                receipt, exit_code = evaluate_retained(
                    args.input, args.output, args.split, load_profile(args.config)
                )
            else:
                receipt, exit_code = compare_runs(
                    args.baseline_dir, args.candidate_dir, args.baseline, args.candidate
                )
        except ReportError as error:
            raise fail(error.code, exit_code=error.exit_code, stage="evaluation") from None
        _print(receipt)
        return exit_code
    if args.command == "serve" and not 1 <= args.port <= 65535:
        raise fail("invalid_port", exit_code=2)
    profile = (
        load_profile(args.config)
        if hasattr(args, "config")
        else load_profile(ROOT / "configs/extract-rules.toml")
    )
    live_llm = args.command in {"process", "serve"} and args.extractor == "llm"
    observation_profile = None
    if live_llm:
        if profile.mode != "model":
            raise fail("invalid_model_configuration", exit_code=2)
        if args.ocr_config is not None:
            observation_profile = load_profile(args.ocr_config)
            if observation_profile.mode != "rules":
                raise fail("invalid_ocr_configuration", exit_code=2)
            profile = type(profile).model_validate(
                {
                    **profile.model_dump(),
                    "ocr": observation_profile.ocr,
                    "routing": observation_profile.routing,
                }
            )
    if not live_llm and (
        args.command == "process" or (args.command == "serve" and args.native_layout != "legacy")
    ):
        # The public command supports native rules only. Check its declared prerequisites
        # before opening runtime storage; package presence is not a compatibility proof.
        if profile.mode != "rules":
            raise fail("provider_unavailable", exit_code=3)
        try:
            installed = all(importlib.metadata.version(name) for name in NATIVE_DISTRIBUTIONS)
        except importlib.metadata.PackageNotFoundError:
            installed = False
        if not installed:
            raise fail("provider_unavailable", exit_code=3)
    audit = None
    if args.command in {"process", "serve"}:
        audit_inputs = (args.ocr_audit, args.ocr_review, args.ocr_review_sha256)
        if any(v is not None for v in audit_inputs):
            if not all(v is not None for v in audit_inputs) or (
                args.native_layout == "legacy" and not live_llm
            ):
                raise fail("invalid_ocr_audit_selection", exit_code=2)
            from extraction_workbench.audit_gate import AuditGateError, load_audit

            try:
                audit = load_audit(
                    args.ocr_audit,
                    args.ocr_review,
                    observation_profile
                    if live_llm and observation_profile is not None
                    else profile,
                    expected_review_sha256=args.ocr_review_sha256,
                )
            except AuditGateError:
                raise fail("audit_gate_rejected", exit_code=3) from None
    if live_llm and ((observation_profile is None) != (audit is None)):
        raise fail("invalid_ocr_audit_selection", exit_code=2)
    with Workbench(args.database, args.artifacts, (profile,)) as service:
        if live_llm:
            from extraction_workbench.llm_pipeline import LiveLLMPipeline

            service.pipeline = LiveLLMPipeline(
                service.journal, service.files, observation_profile=observation_profile, audit=audit
            )
        if not live_llm and args.command in {"process", "serve"} and args.native_layout != "legacy":
            from extraction_workbench.pipeline import (
                AuditedStackedRoutedPipeline,
                RobustAuditedRoutedPipeline,
                RobustNativePipeline,
                StackedNativePipeline,
            )

            native_class = (
                RobustNativePipeline
                if args.native_layout == "stacked-v2"
                else StackedNativePipeline
            )
            ocr_class = (
                RobustAuditedRoutedPipeline
                if args.native_layout == "stacked-v2"
                else AuditedStackedRoutedPipeline
            )
            service.pipeline = (
                ocr_class(service.journal, service.files, audit=audit)
                if audit is not None
                else native_class(service.journal, service.files)
            )
        if args.command == "ingest":
            with args.file.open("rb") as stream:
                _print(
                    service.ingest(
                        iter(lambda: stream.read(65536), b""), args.file.name
                    ).model_dump(mode="json")
                )
        elif args.command == "process":
            cancelled = threading.Event()
            previous = signal.signal(signal.SIGINT, lambda *_: cancelled.set())
            try:
                result = service.process(
                    args.document,
                    profile,
                    retry_of_attempt_id=args.retry_of,
                    on_started=lambda attempt: _print(
                        {"attempt_id": str(attempt.attempt_id), "state": attempt.state}
                    ),
                    cancelled=cancelled,
                )
            finally:
                signal.signal(signal.SIGINT, previous)
            _print(
                {
                    **result.model_dump(mode="json"),
                    "proposal_only": True,
                    "approval_available": False,
                }
            )
            return (
                130
                if result.attempt.state == "interrupted"
                else 0
                if result.attempt.state == "succeeded"
                else (
                    3
                    if result.attempt.reason
                    and result.attempt.reason.code == "provider_unavailable"
                    else 1
                )
            )
        elif args.command == "inspect":
            result_doc = service.document(args.document)
            selected_id = args.attempt or (
                UUID(result_doc["attempts"][-1]["attempt_id"]) if result_doc["attempts"] else None
            )
            if selected_id is not None:
                attempt = service.journal.get_attempt(selected_id)
                if attempt is None or attempt.document_id != args.document:
                    raise fail("unknown_attempt", status=404)
                result_doc["inspection"] = service.inspect_attempt(selected_id)
            _print(result_doc)
        elif args.command == "serve":
            import uvicorn

            # Bind ourselves: a failed bind never targets an occupied listener, and the same
            # owned socket is handed to Uvicorn rather than racing a preflight port check.
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
                try:
                    listener.bind(("127.0.0.1", args.port))
                    listener.listen(128)
                except OSError:
                    raise fail("port_unavailable", stage="server") from None
                server = uvicorn.Server(
                    uvicorn.Config(
                        create_app(service, port=args.port),
                        host="127.0.0.1",
                        port=args.port,
                        access_log=False,
                        log_level="warning",
                    )
                )
                server.run(sockets=[listener])
        return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as error:
        return int(error.code or 0)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        return _execute(args)
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        from extraction_workbench.api import safe_error

        safe = safe_error(error)
        _print(safe.failure.model_dump(mode="json"), diagnostic=True)
        return safe.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
