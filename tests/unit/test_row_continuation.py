"""Independent saved-native row cases; no corpus, provider or quality measurement."""

import json
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest

from extraction_workbench.config import load_profile
from extraction_workbench.contracts import (
    Attempt,
    CanonicalBox,
    Document,
    PageGeometry,
    PageObservation,
    Point,
    RawSpan,
    RoutingSignals,
    SourceObject,
    SourceRegion,
    TextToken,
    VersionIdentity,
    VersionManifest,
)
from extraction_workbench.evidence import EvidenceResolver
from extraction_workbench.mapping import RulesMapper, RulesMappingError

ROOT = Path(__file__).resolve().parents[2]


def profile(**limits):
    selected = load_profile(ROOT / "configs/extract-rules.toml")
    return selected.model_copy(update={"limits": selected.limits.model_copy(update=limits)})


def table(y=100):
    return [("Description", 30, y), ("Qty", 270, y), ("Unit Price", 350, y), ("Amount", 470, y)]


def item(y, description="Bolt", quantity="2", price="7.00", amount="14.00"):
    return [(description, 30, y), (quantity, 280, y), (price, 370, y), (amount, 490, y)]


def opening():
    return [("Invoice INV-23", 30, 20), ("Currency: USD", 30, 50)] + table()


def split_pages(tail="coated", numbers=True):
    first = opening() + item(130) + [("Steel", 30, 160), ("continued", 30, 185)]
    second = [
        ("Invoice INV-23", 30, 20),
        ("continued from previous page", 30, 50),
    ] + table()
    second += item(
        130, tail, "2" if numbers else "", "7.00" if numbers else "", "14.00" if numbers else ""
    )
    return first, second


def snapshot(*entries_by_page, selected=None, dimensions=None):
    """Build valid source-bound snapshots, without calling mapper assembly helpers."""
    selected = selected or profile()
    source = SourceObject(
        content_sha256="c" * 64,
        byte_count=123,
        detected_media_type="application/pdf",
        artifact_id=uuid4(),
        page_count=len(entries_by_page),
    )
    document = Document(
        document_id=uuid4(),
        source_sha256=source.content_sha256,
        original_filename="saved-row-case.pdf",
        created_at=datetime(2026, 10, 20, tzinfo=UTC),
    )
    attempt = Attempt(
        attempt_id=uuid4(),
        document_id=document.document_id,
        retry_of_attempt_id=None,
        profile_id=selected.profile_id,
        configuration_sha256=selected.configuration_sha256,
        version_manifest=VersionManifest(
            pipeline_id="d" * 64,
            identities=(
                VersionIdentity(component="code", version="saved-case", content_sha256=None),
            ),
        ),
        state="running",
        started_at=document.created_at,
        finished_at=None,
        reason=None,
    )
    pages = []
    for n, entries in enumerate(entries_by_page, 1):
        width, height = (dimensions or {}).get(n, (600, 800))
        geometry = PageGeometry.model_validate_json(
            json.dumps(
                {
                    "source_width": width,
                    "source_height": height,
                    "source_frame": "pdf_top_left_points",
                    "crop_box": None,
                    "rotation": 0,
                    "bitmap_width": width * 2,
                    "bitmap_height": height * 2,
                    "render_dpi": 144,
                    "source_to_canonical": {
                        "a": 1 / width,
                        "b": 0,
                        "c": 0,
                        "d": 1 / height,
                        "e": 0,
                        "f": 0,
                    },
                    "preprocessing_transforms": [],
                    "orientation_normalized": False,
                }
            )
        )
        oid = uuid4()
        regions, tokens = [], []
        for text, x, y in entries:
            for match in re.finditer(r"\S+", text):
                word = match.group()
                left, right = x + match.start() * 5, x + match.end() * 5
                region = SourceRegion(
                    region_id=uuid4(),
                    observation_id=oid,
                    raw_polygon=(
                        Point(x=left, y=y),
                        Point(x=right, y=y),
                        Point(x=right, y=y + 10),
                        Point(x=left, y=y + 10),
                    ),
                    canonical_bbox=CanonicalBox(
                        x0=left / width, y0=y / height, x1=right / width, y1=(y + 10) / height
                    ),
                    text=word,
                    recognition_score=None,
                )
                regions.append(region)
                tokens.append(
                    TextToken(
                        token_id=uuid4(),
                        region_id=region.region_id,
                        source_order=len(tokens),
                        text=word,
                        raw_span=RawSpan(start=0, end=len(word)),
                    )
                )
        pages.append(
            PageObservation(
                observation_id=oid,
                attempt_id=attempt.attempt_id,
                page_number=n,
                state="observed",
                method="native",
                geometry=geometry,
                text=" ".join(r.text for r in regions),
                regions=tuple(regions),
                tokens=tuple(tokens),
                routing_signals=RoutingSignals(
                    nonspace_characters=100,
                    word_count=len(tokens),
                    printable_ratio=1.0,
                    invalid_boxes=0,
                    reason="saved-case",
                ),
                source_artifact_ids=(source.artifact_id,),
                error=None,
            )
        )
    return source, document, attempt, tuple(pages)


def mapped(*pages, selected=None, **kwargs):
    selected = selected or profile()
    return RulesMapper(selected).map(*snapshot(*pages, selected=selected, **kwargs))


def assert_failure(result, code="unresolved_row_boundary"):
    assert result.proposal is None and not result.mapped
    assert result.failure.code == code
    if code == "unresolved_row_boundary":
        assert result.findings[-1].evidence


@pytest.mark.parametrize("tail", ["coated", ""])
def test_explicit_join_keeps_all_pages_exact_spans_and_scalar_sources(tail):
    records = snapshot(*split_pages(tail))
    mapper = RulesMapper(profile())
    result = mapper.map(*records)
    assert result.mapped
    assert result.rules_version == "extract-native-rules-v2"
    rows = result.proposal.line_items
    assert [row.description.value for row in rows] == ["Bolt", "Steel coated" if tail else "Steel"]
    assert [row.source_order for row in rows] == [0, 1]
    joined = rows[1]
    assert joined.page_numbers == (1, 2)
    assert {ref.page_number for ref in joined.evidence} == {1, 2}
    assert joined.quantity.value == "2"
    assert joined.unit_price.value == "7.00"
    assert joined.printed_line_total.value == "14.00"
    assert {r.page_number for r in joined.quantity.evidence} == {2}
    assert {r.page_number for r in joined.description.evidence} == ({1, 2} if tail else {1})
    assert joined.description.raw_text == ("Steel\ncoated" if tail else "Steel")
    resolver = EvidenceResolver(*records)
    assert [resolver.resolve(ref).raw_text for ref in joined.description.evidence] == (
        ["Steel", "coated"] if tail else ["Steel"]
    )
    for field in result.proposal.fields():
        for ref in field.evidence:
            resolved = resolver.resolve(ref)
            assert ref.attempt_id == records[2].attempt_id
            assert ref.document_sha256 == records[0].content_sha256
            assert (
                resolved.raw_text
                == next(
                    r.text for p in records[3] for r in p.regions if r.region_id == ref.region_id
                )[ref.raw_span.start : ref.raw_span.end]
            )
    assert Counter(c.region_id for c in result.coverage) == Counter(
        {r.region_id: 1 for p in records[3] for r in p.regions}
    )
    assert Counter(t for c in result.coverage for t in c.token_ids) == Counter(
        {t.token_id: 1 for p in records[3] for t in p.tokens}
    )
    replay = tuple(PageObservation.model_validate_json(p.model_dump_json()) for p in records[3])
    assert result == mapper.map(*records[:3], tuple(reversed(replay)))
    assert rows[0].row_id != rows[1].row_id


@pytest.mark.parametrize("across_pages", [False, True])
def test_identical_items_are_not_deduplicated_and_headers_have_coverage(across_pages):
    first = opening() + item(130)
    if across_pages:
        pages = [first, [("Invoice INV-23", 30, 20)] + table() + item(130)]
    else:
        pages = [first + table(160) + item(190)]
    result = mapped(*pages)
    assert result.mapped
    a, b = result.proposal.line_items
    assert a.description.value == b.description.value == "Bolt"
    assert a.printed_line_total.value == b.printed_line_total.value == "14.00"
    assert (a.source_order, b.source_order) == (0, 1)
    assert a.row_id != b.row_id
    assert a.page_numbers == (1,) and b.page_numbers == ((2,) if across_pages else (1,))
    assert sum(c.purpose == "table_header" for c in result.coverage) == 10


def test_equal_items_surround_join_and_columns_are_recomputed_on_new_page():
    first, second = split_pages()
    second += item(160)
    # Only page two moves its numeric columns; its wider bitmap changes pixel coordinates too.
    shifted = [(text, x + (60 if x >= 270 else 0), y) for text, x, y in second]
    result = mapped(first, shifted, dimensions={2: (750, 900)})
    assert result.mapped
    rows = result.proposal.line_items
    assert [r.description.value for r in rows] == ["Bolt", "Steel coated", "Bolt"]
    assert [r.page_numbers for r in rows] == [(1,), (1, 2), (2,)]
    assert [r.source_order for r in rows] == [0, 1, 2]
    assert len({r.row_id for r in rows}) == 3
    assert rows[0].printed_line_total.value == rows[2].printed_line_total.value == "14.00"


@pytest.mark.parametrize(
    "fault",
    [
        "missing_close",
        "missing_open",
        "missing_header",
        "open_after_header",
        "duplicate_open",
        "duplicate_header",
        "no_numeric_successor",
        "two_fragments",
        "intervening_row",
        "total_before_close",
        "total_after_close",
        "total_before_successor",
        "context_before_successor",
        "close_not_immediate",
        "orphan_numeric",
        "same_page_split",
        "pending_at_end",
        "third_page",
    ],
)
def test_unresolved_continuations_fail_without_partial_proposals(fault):
    first, second = split_pages()
    if fault == "missing_close":
        first = first[:-1]
    elif fault == "missing_open":
        second = [e for e in second if e[0] != "continued from previous page"]
    elif fault == "missing_header":
        second = [e for e in second if e not in table()]
    elif fault == "open_after_header":
        second = [
            (text, x, 115 if text == "continued from previous page" else y) for text, x, y in second
        ]
    elif fault == "duplicate_open":
        second += [("continued from previous page", 30, 75)]
    elif fault == "duplicate_header":
        second += table(115)
    elif fault == "no_numeric_successor":
        first, second = split_pages(numbers=False)
    elif fault == "two_fragments":
        first += [("other fragment", 30, 170)]
    elif fault == "intervening_row":
        first += item(175)
    elif fault == "total_before_close":
        first += [("Total: 14.00", 30, 175)]
    elif fault == "total_after_close":
        first += [("Total: 14.00", 30, 210)]
    elif fault == "total_before_successor":
        second += [("Total: 14.00", 30, 115)]
    elif fault == "context_before_successor":
        second += [("Notes: gap", 30, 115)]
    elif fault == "close_not_immediate":
        first += [("Invoice INV-23", 30, 175)]
    elif fault == "orphan_numeric":
        first = opening()
        second = second[:2] + table() + item(130, "")
    elif fault == "same_page_split":
        return assert_failure(mapped(first + item(220, "coated")))
    elif fault == "pending_at_end":
        return assert_failure(mapped(first))
    elif fault == "third_page":
        return assert_failure(
            mapped(first, second[:2] + table() + [("continued", 30, 130)], second)
        )
    assert_failure(mapped(first, second))


@pytest.mark.parametrize(
    "fault,code",
    [
        ("foreign_attempt", "invalid_evidence"),
        ("missing_page", "unclassifiable_document"),
        ("bad_geometry", "invalid_geometry"),
        ("conflicting_identity", "multiple_documents"),
        ("ocr", "unsupported_observation_method"),
    ],
)
def test_original_membership_boundary_and_method_gates_are_preserved(fault, code):
    records = list(snapshot(*split_pages()))
    first, second = records[3]
    if fault == "foreign_attempt":
        second = second.model_copy(update={"attempt_id": uuid4()})
    elif fault == "missing_page":
        records[3] = (first,)
    elif fault == "bad_geometry":
        region = second.regions[-1]
        bad = region.model_copy(
            update={"canonical_bbox": CanonicalBox(x0=0.01, y0=0.01, x1=0.02, y1=0.02)}
        )
        second = second.model_copy(update={"regions": second.regions[:-1] + (bad,)})
    elif fault == "conflicting_identity":
        return assert_failure(
            mapped(split_pages()[0], [("Invoice OTHER-99", 30, 20)] + table() + item(130)), code
        )
    elif fault == "ocr":
        second = second.model_copy(update={"method": "paddleocr"})
    if fault != "missing_page":
        records[3] = (first, second)
    if fault == "foreign_attempt":
        with pytest.raises(RulesMappingError, match="^invalid_evidence$"):
            RulesMapper(profile()).map(*records)
    else:
        assert_failure(RulesMapper(profile()).map(*records), code)


@pytest.mark.parametrize("maximum,success", [(2, True), (1, False)])
def test_logical_row_limit_counts_join_once_and_headers_zero(maximum, success):
    result = mapped(*split_pages(), selected=profile(max_document_rows=maximum))
    if success:
        assert result.mapped and len(result.proposal.line_items) == 2
    else:
        assert_failure(result, "row_limit_exceeded")
        assert (result.failure.configured_limit, result.failure.observed_value) == (1, 2)


@pytest.mark.parametrize(
    "limit,maximum,success",
    [
        ("max_description_characters", 12, True),
        ("max_description_characters", 11, False),
        ("max_raw_text_characters", 12, True),
        ("max_raw_text_characters", 11, False),
    ],
)
def test_joined_description_respects_inclusive_original_text_bounds(limit, maximum, success):
    limits = {limit: maximum}
    if limit == "max_raw_text_characters":
        limits.update(
            max_vendor_characters=maximum,
            max_document_number_characters=maximum,
            max_description_characters=maximum,
        )
    pages = [
        [(text.replace("INV-23", "X1"), x, y) for text, x, y in page] for page in split_pages()
    ]
    result = mapped(*pages, selected=profile(**limits))
    if success:
        assert result.mapped and result.proposal.line_items[1].description.value == "Steel coated"
    else:
        assert_failure(result, "original_text_limit_exceeded")
        assert result.failure.limit_name == limit
        assert result.failure.observed_value == 12


@pytest.mark.parametrize("frame", ["Invoice INV-23", "Invoice (continued)"])
def test_identity_and_heading_frames_do_not_break_explicit_continuity(frame):
    first, second = split_pages()
    first += [(frame, 30, 210)]
    second += [(frame, 30, 75)]
    result = mapped(first, second)
    assert result.mapped
    assert [r.description.value for r in result.proposal.line_items] == ["Bolt", "Steel coated"]


@pytest.mark.parametrize("fault", ["reordered_header", "crossing_cell", "split_scalar"])
def test_unsupported_successor_geometry_or_scalar_split_cannot_be_joined(fault):
    first, second = split_pages()
    if fault == "reordered_header":
        second = [
            (text, 350 if text == "Qty" else 270 if text == "Unit Price" else x, y)
            for text, x, y in second
        ]
    elif fault == "crossing_cell":
        second = [(text, 165 if text == "coated" else x, y) for text, x, y in second]
    else:
        second += [("3", 300, 130)]
    result = mapped(first, second)
    expected = {
        "reordered_header": "unresolved_row_boundary",
        "crossing_cell": "unresolved_column_boundary",
        "split_scalar": "unsupported_split_value",
    }
    assert_failure(result, expected[fault])


def test_join_does_not_fill_missing_numbers_or_replace_printed_zero():
    first, second = split_pages()
    second = [entry for entry in second if entry[0] not in {"2", "7.00"}]
    second = [("0.00" if text == "14.00" else text, x, y) for text, x, y in second]
    result = mapped(first, second)
    assert result.mapped
    row = result.proposal.line_items[1]
    assert row.quantity.value is row.unit_price.value is None
    assert row.quantity.status == row.unit_price.status == "missing"
    assert row.quantity.evidence == row.unit_price.evidence == ()
    assert row.printed_line_total.value == "0.00"
    assert row.printed_line_total.raw_text == "0.00"
    assert {ref.page_number for ref in row.printed_line_total.evidence} == {2}


def test_row_id_binds_successor_anchor_without_changing_other_rows():
    records = snapshot(*split_pages())
    mapper = RulesMapper(profile())
    before = mapper.map(*records)
    first, second = records[3]
    old = second.regions[-1]
    replacement = uuid4()
    second = second.model_copy(
        update={
            "regions": second.regions[:-1] + (old.model_copy(update={"region_id": replacement}),),
            "tokens": tuple(
                t.model_copy(update={"region_id": replacement})
                if t.region_id == old.region_id
                else t
                for t in second.tokens
            ),
        }
    )
    after = mapper.map(*records[:3], (first, second))
    assert before.mapped and after.mapped
    assert before.proposal.line_items[0] == after.proposal.line_items[0]
    a, b = before.proposal.line_items[1], after.proposal.line_items[1]
    assert a.description.value == b.description.value == "Steel coated"
    assert a.row_id != b.row_id
    assert old.region_id in {ref.region_id for ref in a.evidence}
    assert replacement in {ref.region_id for ref in b.evidence}


def test_markers_are_not_stripped_from_ordinary_row_descriptions():
    result = mapped(opening() + item(130, "continued") + item(160, "continued"))
    assert result.mapped
    assert [r.description.value for r in result.proposal.line_items] == ["continued", "continued"]
    assert result.proposal.line_items[0].row_id != result.proposal.line_items[1].row_id
