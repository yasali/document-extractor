"""T024 saved-overlay collection. Operator assembly is explicit; no OCR or corpus run."""

import argparse
import ast
import hashlib
import html
import io
import json
import math
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

from extraction_workbench.adapters import ocr
from extraction_workbench.adapters.pdf import NativeCapture
from extraction_workbench.config import load_profile
from extraction_workbench.contracts import PageObservation
from extraction_workbench.evidence import canonical_box
from extraction_workbench.pipeline import PipelineRun

ROOT = Path(__file__).resolve().parents[2]


def test_member_rejects_traversal_and_links(tmp_path):
    (tmp_path / "a").write_text("inert")
    assert read_member(tmp_path, "a") == b"inert"
    for name in ("../a", "/a", "a/../a", "https://a", "a\\b", "./a"):
        with pytest.raises(AuditError):
            read_member(tmp_path, name)
    (tmp_path / "link").symlink_to(tmp_path / "a")
    with pytest.raises(AuditError):
        read_member(tmp_path, "link")


def test_review_requires_exact_bound_decisions_and_complete_coverage():
    entries = sample_entries()
    decisions = {e["id"]: {"decision": "accepted", "reason": "aligned"} for e in entries}
    record = {
        "collection_sha256": "a" * 64,
        "decisions": decisions,
        "systematic_displacement": False,
    }
    assert review_gate(entries, "a" * 64, record) == "accepted"
    record["collection_sha256"] = "b" * 64
    with pytest.raises(AuditError):
        review_gate(entries, "a" * 64, record)


@pytest.mark.parametrize(
    "fault", ["duplicate", "coverage", "pending", "rejected", "missing", "extra"]
)
def test_incomplete_or_ambiguous_review_cannot_pass(fault):
    entries = sample_entries()
    decisions = {e["id"]: {"decision": "accepted", "reason": "aligned"} for e in entries}
    if fault == "duplicate":
        entries[-1] = entries[0].copy()
    elif fault == "coverage":
        for e in entries:
            e["multipage"] = False
    elif fault in {"pending", "rejected"}:
        decisions[entries[0]["id"]]["decision"] = fault
    elif fault == "missing":
        decisions.pop(entries[0]["id"])
    else:
        decisions["foreign"] = {"decision": "accepted", "reason": "extra"}
    with pytest.raises(AuditError):
        review_gate(
            entries,
            "a" * 64,
            {
                "collection_sha256": "a" * 64,
                "decisions": decisions,
                "systematic_displacement": False,
            },
        )


def test_assembly_never_overwrites_or_marks_human_review(tmp_path):
    entries = sample_entries()
    payloads = {"assets/native/source.png": b"saved-image"}
    for e in entries:
        e.update(
            source="assets/native/source.png",
            preview="assets/native/source.png",
            overlay="assets/native/source.png",
            text="<script>alert(1)</script>",
        )
    output = tmp_path / "collection"
    receipt = write_collection(output, entries, payloads, {"fixture": "simulated"})
    assert receipt["visual_review"] == "unreviewed"
    assert receipt["quality_gate"] == "not_assessed"
    assert b"<script>" not in (output / "index.html").read_bytes()
    assert b"&lt;script&gt;" in (output / "index.html").read_bytes()
    assert all(
        hashlib.sha256((output / name).read_bytes()).hexdigest() == digest
        for name, digest in receipt["files"].items()
    )
    with pytest.raises(AuditError):
        write_collection(output, entries, payloads, {})
    partial = tmp_path / "partial"
    partial.mkdir()
    with pytest.raises(AuditError):
        write_collection(partial, entries, payloads, {})


def sample_entries():
    return [
        dict(
            id=f"entry-{n}",
            source_sha256=hashlib.sha256(str(n).encode()).hexdigest(),
            page_number=1,
            observation_id=str(n),
            primary=True,
            method="native" if n < 6 else "paddleocr",
            rotation=90 if n == 1 else 0,
            cropped=n == 2,
            multipage=n in (4, 5),
            anchor="100.00",
        )
        for n in range(10)
    ]


class AuditError(ValueError):
    """Fixed diagnostic codes; original records remain untouched."""


def require(condition, code="audit_identity_mismatch"):
    if not condition:
        raise AuditError(code)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2).encode()


def safe_path(root, name):
    require(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_./-]+", name), "unsafe_member")
    relative = Path(name)
    require(
        not relative.is_absolute() and all(p not in {"", ".", ".."} for p in name.split("/")),
        "unsafe_member",
    )
    path = root / relative
    require(not any(p.is_symlink() for p in (path, *path.parents)), "symlink_member")
    return path


def read_member(root, name, maximum=20_000_000):
    path = safe_path(root, name)
    try:
        with path.open("rb") as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_size <= maximum, "invalid_member")
            payload = stream.read(maximum + 1)
            require(len(payload) == info.st_size, "member_size_changed")
            return payload
    except OSError:
        raise AuditError("missing_member") from None


def read_json(root, name):
    try:
        return json.loads(read_member(root, name, 4_000_000))
    except (ValueError, TypeError):
        raise AuditError("invalid_json_record") from None


def load_pack(root, kind, expected=None):
    root = Path(root).absolute()
    if kind == "native":
        payload = read_member(root, "manifest.json")
        marker = read_member(root, "READY").decode()
        require(digest(payload) == marker, "manifest_hash_mismatch")
        require(expected is None or marker == expected, "historical_receipt_mismatch")
        record = json.loads(payload)
        require(record["schema_version"] == "native-audit-v1")
        files = {a["path"]: a["sha256"] for a in record["artifacts"]}
        require(len(files) == len(record["artifacts"]), "duplicate_member")
        for a in record["artifacts"]:
            require(len(read_member(root, a["path"])) == a["byte_count"], "member_size_mismatch")
    else:
        payload = read_member(root, "READY.json")
        require(expected is None or digest(payload) == expected, "historical_receipt_mismatch")
        record = json.loads(payload)
        require(
            record["version"]
            == {"ocr": "extract-ocr-geometry-audit-v1", "mixed": "extract-routing-drill-v1"}[kind]
        )
        files = record["files"]
    require(isinstance(files, dict) and 0 < len(files) <= 256, "invalid_member_inventory")
    total = 0
    for name, sha in files.items():
        data = read_member(root, name)
        total += len(data)
        require(total <= 100_000_000, "pack_limit_exceeded")
        require(digest(data) == sha, "member_hash_mismatch")
    return record, files, digest(payload)


def image_size(data):
    with Image.open(io.BytesIO(data)) as image:
        require(image.format == "PNG" and image.width * image.height <= 20_000_000, "invalid_image")
        image.load()
        return image.size


def same(a, b):
    if isinstance(a, float) or isinstance(b, float):
        return (
            isinstance(a, (float, int))
            and isinstance(b, (float, int))
            and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
        )
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b, strict=True))
    return a == b


def check_observation(page, source_sha, capture=None):
    require(page.geometry is not None and page.method in {"native", "paddleocr"})
    for region in page.regions:
        require(
            same(
                canonical_box(region.raw_polygon, page.geometry).model_dump(),
                region.canonical_bbox.model_dump(),
            ),
            "geometry_mismatch",
        )
    require(all(t.region_id in {r.region_id for r in page.regions} for t in page.tokens))
    for token in page.tokens:
        text = next(r.text for r in page.regions if r.region_id == token.region_id)
        require(text is not None and text[token.raw_span.start : token.raw_span.end] == token.text)
    if capture is not None:
        require(
            capture.observation_id == page.observation_id and capture.source_sha256 == source_sha
        )
        visible = [w.text for w in capture.words if w.visibility == "visible"]
        require(visible == [r.text for r in page.regions])


def inventory(native_root, ocr_root, mixed_root, expected=None):
    roots = {"native": Path(native_root), "ocr": Path(ocr_root), "mixed": Path(mixed_root)}
    entries, payloads, provenance = [], {}, {}

    def retain(kind, name, files):
        require(name in files, "unlisted_member")
        target = f"assets/{kind}/{name}"
        if target not in payloads:
            payloads[target] = read_member(roots[kind], name)
            require(digest(payloads[target]) == files[name], "member_changed_after_verification")
        return target

    for kind, root in roots.items():
        record, files, receipt_sha = load_pack(root, kind, (expected or {}).get(kind))
        provenance[kind] = {"receipt_sha256": receipt_sha, "original_receipt": record}
        if kind == "native":
            require(len(record["pages"]) == 10)
            for n, item in enumerate(record["pages"]):
                page = PageObservation.model_validate_json(read_member(root, item["observation"]))
                capture = NativeCapture.model_validate_json(read_member(root, item["capture"]))
                require(
                    str(page.observation_id) == item["observation_id"]
                    and page.page_number == item["page_number"]
                )
                require(
                    page.method == "native"
                    and str(page.source_artifact_ids[0]) == item["source_artifact_id"]
                )
                require(page.geometry.rotation == item["rotation"])
                check_observation(page, item["source_sha256"], capture)
                entry = dict(
                    id=f"native-{n + 1:02}",
                    primary=n in (0, 1, 6, 7, 8, 9),
                    method="native",
                    source_sha256=item["source_sha256"],
                    page_number=page.page_number,
                    observation_id=str(page.observation_id),
                    rotation=item["rotation"],
                    cropped=n in range(4, 8),
                    multipage=n >= 8,
                    anchor="100.00",
                    text=page.text,
                    transform=page.geometry.model_dump(mode="json"),
                    versions=capture.model_dump(mode="json")["versions"],
                )
                for role in ("source", "preview", "overlay", "observation", "capture"):
                    entry[role] = retain(kind, item[role], files)
                require(digest(payloads[entry["source"]]) == entry["source_sha256"])
                require("100.00" in (page.text or ""), "anchor_missing")
                require(
                    image_size(payloads[entry["preview"]])
                    == image_size(payloads[entry["overlay"]])
                    == (page.geometry.bitmap_width, page.geometry.bitmap_height)
                )
                entries.append(entry)
        elif kind == "ocr":
            require(record["status"] == "passed" and len(record["cases"]) == 6)
            profile = load_profile(safe_path(root, "profile.toml"))
            require(profile.configuration_sha256 == record["configuration_sha256"])
            require(
                {c["case"] for c in record["cases"]}
                == {"cardinal-0", "cardinal-90", "cardinal-180", "cardinal-270", "exif-2", "exif-7"}
            )
            for case in record["cases"]:
                name = case["case"]
                aligned = ocr.AlignedCapture.model_validate_json(
                    read_member(root, f"{name}/selected.json")
                )
                geom = aligned.geometry
                require(
                    case["status"] == "passed"
                    and case["text_check"]
                    and geom.input.source_sha256 == case["source_sha256"]
                    and geom.input.page_number == case["page_number"]
                )
                require(geom.rotation == case["selected_rotation"])
                trials = ocr.OCRTrials.model_validate_json(read_member(root, f"{name}/trials.json"))
                require(
                    trials.configuration_sha256 == record["configuration_sha256"]
                    and trials.input == geom.input
                    and ocr.select_trial(trials, geom.rotation) == aligned
                )
                bitmap = read_member(root, f"{name}/ocr-input.png")
                require(digest(bitmap) == geom.bitmap_sha256 == aligned.raw.bitmap_sha256)
                recalculated = ocr.align_capture(
                    ocr.PreparedOCR(bitmap, geom), aligned.raw, profile
                )
                require(
                    same(recalculated.model_dump(mode="json"), aligned.model_dump(mode="json")),
                    "geometry_mismatch",
                )
                text = " ".join(r.text or "" for r in aligned.raw.regions)
                require("TOTAL USD 246.80" in text, "anchor_missing")
                entry = dict(
                    id=f"ocr-{name}",
                    primary=name.startswith("cardinal"),
                    method="paddleocr",
                    source_sha256=case["source_sha256"],
                    page_number=case["page_number"],
                    capture_id=str(aligned.raw.capture_id),
                    rotation=geom.rotation,
                    cropped=False,
                    multipage=False,
                    anchor="TOTAL USD 246.80",
                    text=text,
                    transform=geom.model_dump(mode="json"),
                    provider=aligned.raw.identities,
                )
                for role, filename in {
                    "source": "source.png",
                    "preview": "display.png",
                    "overlay": "display-overlay.png",
                    "selected": "selected.json",
                    "trials": "trials.json",
                }.items():
                    entry[role] = retain(kind, f"{name}/{filename}", files)
                require(digest(payloads[entry["source"]]) == entry["source_sha256"])
                require(
                    image_size(payloads[entry["preview"]])
                    == image_size(payloads[entry["overlay"]])
                    == (geom.input.geometry.bitmap_width, geom.input.geometry.bitmap_height)
                )
                entries.append(entry)
        else:
            result = PipelineRun.model_validate_json(read_member(root, "result.json"))
            require(
                str(result.attempt.attempt_id) == record["attempt_id"]
                and str(result.attempt.document_id) == record["document_id"]
            )
            require(result.attempt.configuration_sha256 == record["configuration_sha256"])
            require(
                result.candidate is None
                and result.attempt.state == "failed"
                and result.attempt.reason.code
                == record["attempt_error"]
                == "unclassifiable_document"
            )
            require(
                [p.method for p in result.observations]
                == record["methods"]
                == ["native", "paddleocr"]
            )
            require(
                [p.state for p in result.observations]
                == record["states"]
                == ["observed", "observed"]
            )
            source = retain(kind, "input.pdf", files)
            require(digest(payloads[source]) == record["source_sha256"])
            for page in result.observations:
                require(page.attempt_id == result.attempt.attempt_id)
                check_observation(page, record["source_sha256"])
                entry = dict(
                    id=f"mixed-{page.page_number}",
                    primary=False,
                    method=page.method,
                    source_sha256=record["source_sha256"],
                    page_number=page.page_number,
                    observation_id=str(page.observation_id),
                    rotation=page.geometry.rotation,
                    cropped=False,
                    multipage=True,
                    anchor="routing context only",
                    text=page.text,
                    transform=page.geometry.model_dump(mode="json"),
                    source=source,
                )
                for role, filename in {
                    "preview": f"page-{page.page_number}.png",
                    "overlay": f"page-{page.page_number}-overlay.png",
                    "result": "result.json",
                }.items():
                    entry[role] = retain(kind, filename, files)
                require(
                    image_size(payloads[entry["preview"]])
                    == image_size(payloads[entry["overlay"]])
                    == (page.geometry.bitmap_width, page.geometry.bitmap_height)
                )
                entries.append(entry)
    require(len(entries) == 18)
    validate_entries(entries)
    for entry in entries:
        entry["member_sha256"] = {
            role: digest(payloads[entry[role]]) for role in ("source", "preview", "overlay")
        }
    return entries, payloads, provenance


def validate_entries(entries):
    primary = [e for e in entries if e["primary"]]
    require(
        len(primary) == 10 and len({e["id"] for e in entries}) == len(entries), "duplicate_count"
    )
    identities = {(e["source_sha256"], e["page_number"]) for e in primary}
    require(len(identities) == 10, "duplicate_source_page")
    require(
        sum(e["method"] == "native" for e in primary) == 6
        and sum(e["method"] == "paddleocr" for e in primary) == 4,
        "coverage_missing",
    )
    require(
        any(e["rotation"] for e in primary)
        and any(e["cropped"] for e in primary)
        and sum(e["multipage"] for e in primary) >= 2,
        "coverage_missing",
    )


def review_gate(entries, collection_sha, record):
    validate_entries(entries)
    require(record.get("systematic_displacement") is False, "displacement_unresolved")
    primary = {e["id"] for e in entries if e["primary"]}
    require(record.get("collection_sha256") == collection_sha, "review_identity_mismatch")
    require(set(record.get("decisions", {})) == primary, "review_membership_mismatch")
    require(
        all(
            d.get("decision") == "accepted"
            and isinstance(d.get("reason"), str)
            and d["reason"].strip()
            for d in record["decisions"].values()
        ),
        "review_incomplete",
    )
    return "accepted"


def write_collection(output, entries, payloads, provenance):
    output = Path(output).absolute()
    validate_entries(entries)
    safe_path(output.parent, output.name)
    require(output.parent.is_dir(), "output_parent_missing")
    require(not output.exists(), "output_exists")
    for entry in entries:
        for role in ("source", "preview", "overlay"):
            require(entry[role] in payloads, "unlisted_collection_member")
            safe_path(output, entry[role])
    output.mkdir(mode=0o700)
    hashes = {}

    def store(name, data):
        path = safe_path(output, name)
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with path.open("xb") as stream:
            stream.write(data)
        hashes[name] = digest(data)

    for name, data in payloads.items():
        require(Path(name).suffix in {".png", ".pdf", ".json"}, "unsafe_content_type")
        store(name, data)
    manifest = dict(
        version="extract-evidence-review-v1",
        entries=entries,
        provenance=provenance,
        visual_review="unreviewed",
        calibration_only=True,
    )
    store("manifest.json", encoded(manifest))
    collection_sha = hashes["manifest.json"]
    store(
        "review-template.json",
        encoded(
            dict(
                collection_sha256=collection_sha,
                systematic_displacement=None,
                decisions={
                    e["id"]: dict(decision="unreviewed", reason="") for e in entries if e["primary"]
                },
            )
        ),
    )
    articles = []
    for entry in sorted(entries, key=lambda e: not e["primary"]):

        def esc(value):
            return html.escape(str(value), quote=True)

        articles.append(
            f"<section><h2>{esc(entry['id'])} — "
            f"{'Primary' if entry['primary'] else 'Supplementary'}</h2>"
            f"<p>Method: {esc(entry['method'])}; page {entry['page_number']}; "
            f"anchor: {esc(entry['anchor'])}</p>"
            f"<p>Source {esc(entry['source_sha256'])}</p>"
            f'<p><a href="{esc(entry["source"])}">Original source</a></p>'
            "<figure><figcaption>Original displayed page</figcaption>"
            f'<a href="{esc(entry["preview"])}"><img src="{esc(entry["preview"])}" '
            'alt="Original page"></a></figure>'
            "<figure><figcaption>Saved overlay</figcaption>"
            f'<a href="{esc(entry["overlay"])}"><img src="{esc(entry["overlay"])}" '
            'alt="Evidence overlay"></a></figure>'
            f"<pre>{esc(entry['text'])}</pre></section>"
        )
    page = (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "img-src 'self'; style-src 'unsafe-inline'; base-uri 'none'; form-action "
        "'none'\">"
        '<title>T024 evidence review</title><meta name="viewport" content="width=device-width">'
        "<style>body{font:16px system-ui;margin:2rem;overflow-wrap:anywhere}"
        "section{border-top:1px solid #999}"
        "figure{display:inline-block;width:44%;vertical-align:top}"
        "img{max-width:100%;max-height:850px}pre{white-space:pre-wrap}</style>"
        "<h1>T024: ten-overlay review pending</h1><p>Compare the printed anchor in "
        "each primary pair. Check complete enclosure, correct page, rotation/crop "
        "and displacement. Click for full size. All decisions start unreviewed.</p>"
        "<p>Calibration sources and historical actual OCR; no new inference, corpus "
        "score or mapping readiness claim. Supplementary mixed pages retain failed "
        "document classification.</p>" + "".join(articles) + "</html>"
    )
    store("index.html", page.encode())
    receipt = dict(
        version="extract-evidence-review-ready-v1",
        collection_sha256=collection_sha,
        primary_count=10,
        overlay_count=len(entries),
        visual_review="unreviewed",
        quality_gate="not_assessed",
        approval_available=False,
        files=hashes,
    )
    with (output / "READY.json").open("xb") as stream:
        stream.write(encoded(receipt))
    return receipt


def history_check(*, pdf_precision_fix=False):
    """Read trusted local Git objects only; never execute historical code."""
    records = {}
    for relative, commit, names in (
        ("adapters/pdf.py", "3ac0d2a", None),
        ("evidence.py", "3ac0d2a", None),
        (
            "adapters/ocr.py",
            "1d2854d",
            {
                "prepare_ocr",
                "align_capture",
                "OCRInput",
                "OCRGeometry",
                "AlignedCapture",
                "AlignedRegion",
                "exif_pixel_transform",
            },
        ),
    ):
        path = "src/extraction_workbench/" + relative
        old = subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=ROOT)
        current = (ROOT / path).read_bytes()
        old_defs = {
            n.name: ast.dump(n, include_attributes=False)
            for n in ast.parse(old).body
            if isinstance(n, (ast.FunctionDef, ast.ClassDef))
        }
        new_defs = {
            n.name: ast.dump(n, include_attributes=False)
            for n in ast.parse(current).body
            if isinstance(n, (ast.FunctionDef, ast.ClassDef))
        }
        checked = set(old_defs) if names is None else set(old_defs) & names
        if relative == "adapters/ocr.py":
            checked = set(old_defs) - {"OCRProbe", "run_trials", "_worker"}
        if relative == "adapters/pdf.py" and pdf_precision_fix:
            changed = {name for name in old_defs if old_defs[name] != new_defs.get(name)}
            added = set(new_defs) - set(old_defs)
            require(
                changed == {"_pdf_info"} and added == {"_reconcile_pdf_crop"},
                "unexpected_pdf_change",
            )
            checked.remove("_pdf_info")
        require(
            checked and all(old_defs[n] == new_defs.get(n) for n in checked),
            "geometry_implementation_changed",
        )
        records[relative] = dict(
            historical_commit=commit,
            historical_sha256=digest(old),
            current_sha256=digest(current),
            unchanged_definitions=sorted(checked),
            reviewed_precision_fix=relative == "adapters/pdf.py" and pdf_precision_fix,
        )
    return records


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--ocr", type=Path, required=True)
    parser.add_argument("--mixed", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pdf-precision-fix", action="store_true")
    args = parser.parse_args(argv)
    try:
        destination = args.output.absolute()
        require(".." not in destination.parts, "unsafe_output")
        for source in (args.native, args.ocr, args.mixed):
            source = source.absolute()
            require(
                destination != source
                and source not in destination.parents
                and destination not in source.parents,
                "overlapping_output",
            )
        history = history_check(pdf_precision_fix=args.pdf_precision_fix)
        entries, payloads, provenance = inventory(
            args.native,
            args.ocr,
            args.mixed,
            expected=(
                {
                    "native": "546ffc15f0bcc34065a401d0de88a77f1ff18521eea9ddc349f79c99ba19b8cf",
                    "ocr": "edcd675ad624f801c2259cb28e1815a2625ac8275e1ffbbe6da75b59e4f05ae2",
                    "mixed": "59165a7884ce3c4d3eed43045d0475af9a2ee092f6a33ac2273179a11e73e2e3",
                }
                if args.pdf_precision_fix
                else {
                    "native": "91ff57e81a807d9a2c201f777e24345708c589d25d65be7b2b68297694b78fab",
                    "ocr": "c73fbfe9ed9679583e5b763ab29b5f03a7fa72c6e1dd8910a3524e5107d81180",
                    "mixed": "c1287fb1c69bcd895cab7077aab0cb1c61602b313fe4ff04786cc20a6c44addc",
                }
            ),
        )
        if args.pdf_precision_fix:
            require(
                history["adapters/pdf.py"]["current_sha256"]
                == "6dd8b8b5770832429b0b7451750329f50953a5adda8ad6bc91607f11f03b5442",
                "unreviewed_pdf_change",
            )
        else:
            require(
                history["adapters/pdf.py"]["current_sha256"]
                == history["adapters/pdf.py"]["historical_sha256"],
                "native_code_changed",
            )
        require(
            history["adapters/ocr.py"]["current_sha256"]
            == provenance["mixed"]["original_receipt"]["code_sha256"]["adapters/ocr.py"],
            "ocr_code_changed",
        )
        require(
            history["evidence.py"]["current_sha256"]
            == provenance["ocr"]["original_receipt"]["evidence_code_sha256"],
            "evidence_code_changed",
        )
        require(
            digest((ROOT / "uv.lock").read_bytes())
            == provenance["ocr"]["original_receipt"]["lock_sha256"]
            == provenance["mixed"]["original_receipt"]["lock_sha256"],
            "lock_changed",
        )
        provenance["harness_sha256"] = digest(Path(__file__).read_bytes())
        provenance["history"] = history
        receipt = write_collection(args.output, entries, payloads, provenance)
        summary = {key: value for key, value in receipt.items() if key != "files"}
        summary.update(
            file_count=len(receipt["files"]),
            index=str(args.output.absolute() / "index.html"),
        )
        print(json.dumps(summary, sort_keys=True))
        return 0
    except (
        AuditError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.CalledProcessError,
    ) as error:
        print(f"Audit collection failed: {type(error).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())


@pytest.fixture(scope="module")
def saved_packs(tmp_path_factory):
    """Disposable native calibration and simulated OCR records, never actual-provider evidence."""
    from datetime import UTC, datetime
    from uuid import uuid4

    from reportlab.pdfgen.canvas import Canvas

    from extraction_workbench.adapters.pdf import write_native_review
    from extraction_workbench.contracts import Point

    root = tmp_path_factory.mktemp("saved-overlay-fixtures")
    profile = load_profile(ROOT / "configs/extract-rules.toml")
    sources = []
    for cropped in (False, True):
        for rotation in (0, 90, 180, 270):
            stream = io.BytesIO()
            doc = Canvas(stream, pagesize=(400, 300), invariant=1)
            doc.setPageRotation(rotation)
            if cropped:
                doc.setCropBox((20, 20, 380, 280))
            doc.drawString(60, 120, "Invoice TEST 100.00")
            doc.showPage()
            doc.save()
            sources.append(stream.getvalue())
    stream = io.BytesIO()
    doc = Canvas(stream, pagesize=(400, 300), invariant=1)
    for n in (1, 2):
        doc.drawString(60, 120, f"Invoice TEST 100.00 page {n}")
        doc.showPage()
    doc.save()
    sources.append(stream.getvalue())
    native = root / "native"
    write_native_review(tuple(sources), output=native, limits=profile.limits)

    class FixedProbe:
        def run(self, bitmap, settings, **kwargs):
            width, height = ocr.bitmap_info(bitmap, settings)
            polygons = tuple(
                tuple(Point(x=x, y=y) for x, y in points)
                for points in (
                    ((100, 120), (600, 120), (600, 180), (100, 180)),
                    ((300, 360), (740, 360), (740, 420), (300, 420)),
                )
            )
            raw = ocr.OCRCapture(
                capture_id=uuid4(),
                adapter_version=ocr.ADAPTER_VERSION,
                bitmap_sha256=digest(bitmap),
                width=width,
                height=height,
                coordinate_frame="input-bitmap-pixels",
                detector_polygons=polygons,
                regions=tuple(
                    ocr.OCRRegion(
                        detector_index=n, polygon=p, text=text, score=0.5, recognition_order=n
                    )
                    for n, (p, text) in enumerate(
                        zip(polygons, ("GEOMETRY CASE 021", "TOTAL USD 246.80"), strict=True)
                    )
                ),
                identities={"fixture": "simulated-not-real"},
                canonical_alignment_verified=False,
                proposal_only=True,
            )
            return raw, ocr.ProbeReceipt(
                pid=123,
                returncode=0,
                elapsed_seconds=0.01,
                output_bytes=123,
                terminated=False,
                reaped=True,
            )

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(ocr, "OCRProbe", FixedProbe)
        ocr.geometry_audit(profile, root / "ocr")
    manifest = json.loads((native / "manifest.json").read_bytes())
    pages = [json.loads((native / p["observation"]).read_bytes()) for p in manifest["pages"][-2:]]
    pages[1]["method"] = "paddleocr"
    for page in pages:
        page["state"] = "observed"
    aid, did = pages[0]["attempt_id"], str(uuid4())
    source_sha = manifest["pages"][-1]["source_sha256"]
    now = datetime(2026, 10, 20, tzinfo=UTC).isoformat()
    failure = dict(
        code="unclassifiable_document",
        message="Simulated classification failure.",
        stage="rules_mapping",
        document_id=did,
        attempt_id=aid,
        page_number=None,
        unit_id=None,
        limit_name=None,
        configured_limit=None,
        observed_value=None,
        retryable=False,
    )
    result = dict(
        attempt=dict(
            attempt_id=aid,
            document_id=did,
            retry_of_attempt_id=None,
            profile_id=profile.profile_id,
            configuration_sha256=profile.configuration_sha256,
            version_manifest=dict(
                pipeline_id="a" * 64,
                identities=[
                    dict(component="code", version="simulated-not-real", content_sha256=None)
                ],
            ),
            state="failed",
            started_at=now,
            finished_at=now,
            reason=failure,
        ),
        candidate=None,
        observations=pages,
        workers=[],
        artifacts=[],
    )
    mixed = root / "mixed"
    mixed.mkdir()
    (mixed / "result.json").write_bytes(encoded(result))
    (mixed / "input.pdf").write_bytes(sources[-1])
    for n, item in enumerate(manifest["pages"][-2:], 1):
        (mixed / f"page-{n}.png").write_bytes((native / item["preview"]).read_bytes())
        (mixed / f"page-{n}-overlay.png").write_bytes((native / item["overlay"]).read_bytes())
    receipt = dict(
        version="extract-routing-drill-v1",
        attempt_id=aid,
        document_id=did,
        configuration_sha256=profile.configuration_sha256,
        source_sha256=source_sha,
        attempt_error="unclassifiable_document",
        methods=["native", "paddleocr"],
        states=["observed", "observed"],
        simulation=True,
        code_sha256={
            "adapters/ocr.py": digest(
                (ROOT / "src/extraction_workbench/adapters/ocr.py").read_bytes()
            )
        },
        lock_sha256=digest((ROOT / "uv.lock").read_bytes()),
        files={p.name: digest(p.read_bytes()) for p in mixed.iterdir()},
    )
    (mixed / "READY.json").write_bytes(encoded(receipt))
    return native, root / "ocr", mixed


def test_saved_formats_and_eighteen_overlay_collection(saved_packs, tmp_path):
    entries, payloads, provenance = inventory(*saved_packs)
    assert len(entries) == 18 and sum(e["primary"] for e in entries) == 10
    assert [e["id"] for e in entries if e["primary"]] == [
        "native-01",
        "native-02",
        "native-07",
        "native-08",
        "native-09",
        "native-10",
        "ocr-cardinal-0",
        "ocr-cardinal-90",
        "ocr-cardinal-180",
        "ocr-cardinal-270",
    ]
    assert len({e.get("observation_id", e.get("capture_id")) for e in entries}) == 16
    # The supplemental mixed fixtures intentionally reuse two saved native observation IDs.
    assert all(
        e["provider"]["fixture"] == "simulated-not-real"
        for e in entries
        if e["id"].startswith("ocr-")
    )
    receipt = write_collection(tmp_path / "review", entries, payloads, provenance)
    assert receipt["primary_count"] == 10 and receipt["overlay_count"] == 18
    assert receipt["visual_review"] == "unreviewed"
    assert not any(name.endswith("index.html") for name in payloads)


@pytest.mark.parametrize(
    "fault",
    ["corrupt", "missing", "unlisted", "traversal", "symlink", "identity", "geometry", "duplicate"],
)
def test_saved_pack_faults_cannot_become_a_review_collection(saved_packs, tmp_path, fault):
    import shutil

    native, provider, mixed = saved_packs
    copy = tmp_path / "native"
    shutil.copytree(native, copy)
    manifest = json.loads((copy / "manifest.json").read_bytes())
    member = manifest["pages"][0]["observation"]
    if fault == "corrupt":
        (copy / member).write_bytes(b"corrupt")
    elif fault == "missing":
        (copy / member).unlink()
    elif fault == "unlisted":
        manifest["artifacts"] = [a for a in manifest["artifacts"] if a["path"] != member]
    elif fault == "traversal":
        manifest["artifacts"][0]["path"] = "../outside"
    elif fault == "symlink":
        (copy / member).unlink()
        (copy / member).symlink_to(native / member)
    elif fault == "duplicate":
        manifest["pages"][0] = manifest["pages"][1].copy()
    else:
        page = json.loads((copy / member).read_bytes())
        if fault == "identity":
            page["page_number"] = 2
        else:
            page["regions"][0]["canonical_bbox"] = dict(x0=0.01, y0=0.01, x1=0.02, y1=0.02)
        (copy / member).write_bytes(encoded(page))
        for artifact in manifest["artifacts"]:
            if artifact["path"] == member:
                artifact.update(sha256=digest(encoded(page)), byte_count=len(encoded(page)))
    (copy / "manifest.json").write_bytes(encoded(manifest))
    (copy / "READY").write_text(digest(encoded(manifest)))
    with pytest.raises((AuditError, ValueError)):
        inventory(copy, provider, mixed)


def test_operator_pin_rejects_simulated_pack(saved_packs):
    with pytest.raises(AuditError, match="historical_receipt_mismatch"):
        load_pack(saved_packs[1], "ocr", "a" * 64)


def test_output_overlap_is_rejected_before_reading_inputs(tmp_path):
    assert (
        main(
            [
                "--native",
                str(tmp_path),
                "--ocr",
                str(tmp_path),
                "--mixed",
                str(tmp_path),
                "--output",
                str(tmp_path / "inside"),
            ]
        )
        == 1
    )


@pytest.mark.parametrize("displacement", [True, None, "false"])
def test_systematic_or_unreviewed_displacement_blocks_gate(displacement):
    entries = sample_entries()
    decisions = {e["id"]: {"decision": "accepted", "reason": "inspected"} for e in entries}
    with pytest.raises(AuditError, match="displacement_unresolved"):
        review_gate(
            entries,
            "a" * 64,
            dict(
                collection_sha256="a" * 64,
                decisions=decisions,
                systematic_displacement=displacement,
            ),
        )


@pytest.mark.parametrize("fault", ["duplicate_source", "crop", "methods"])
def test_required_coverage_is_not_just_a_count(fault):
    entries = sample_entries()
    if fault == "duplicate_source":
        entries[-1]["source_sha256"] = entries[0]["source_sha256"]
    elif fault == "crop":
        for e in entries:
            e["cropped"] = False
    else:
        entries[-1]["method"] = "native"
    with pytest.raises(AuditError):
        validate_entries(entries)


def test_unlisted_collection_link_is_rejected(tmp_path):
    entries = sample_entries()
    for e in entries:
        e.update(source="javascript:alert(1)", preview="assets/a.png", overlay="assets/a.png")
    with pytest.raises(AuditError):
        write_collection(tmp_path / "review", entries, {"assets/a.png": b"fixed"}, {})


def test_changed_geometry_definition_is_rejected(monkeypatch):
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **k: b"def observe_page(): return 0")
    with pytest.raises(AuditError, match="geometry_implementation_changed"):
        history_check()


def test_operator_argument_path_in_disposable_simulation(
    saved_packs, tmp_path, monkeypatch, capsys
):
    original = inventory
    monkeypatch.setitem(globals(), "inventory", lambda a, b, c, **kwargs: original(a, b, c))
    native, provider, mixed = saved_packs
    destination = tmp_path / "operator-output"
    args = [
        "--native",
        str(native),
        "--ocr",
        str(provider),
        "--mixed",
        str(mixed),
        "--output",
        str(destination),
        "--pdf-precision-fix",
    ]
    assert main(args) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["primary_count"] == 10 and summary["visual_review"] == "unreviewed"
    assert "files" not in summary and Path(summary["index"]).is_file()
    before = (destination / "READY.json").read_bytes()
    assert main(args) == 1
    assert before == (destination / "READY.json").read_bytes()
