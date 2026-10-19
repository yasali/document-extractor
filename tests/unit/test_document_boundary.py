"""Independent synthetic observations, not corpus labels or real recognition-quality evidence."""

import re
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from extraction_workbench.contracts import (
    Attempt,
    CanonicalBox,
    Document,
    Failure,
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
from extraction_workbench.mapping import BOUNDARY_VERSION, BoundaryError, check_document_boundary


def snapshot(*page_lines, words=True, filename="untrusted.pdf", method="native"):
    source = SourceObject(
        content_sha256="a" * 64,
        byte_count=100,
        detected_media_type="application/pdf",
        artifact_id=uuid4(),
        page_count=len(page_lines),
    )
    document = Document(
        document_id=uuid4(),
        source_sha256=source.content_sha256,
        original_filename=filename,
        created_at=datetime(2026, 10, 19, tzinfo=UTC),
    )
    attempt = Attempt(
        attempt_id=uuid4(),
        document_id=document.document_id,
        retry_of_attempt_id=None,
        profile_id="synthetic-boundary",
        configuration_sha256="b" * 64,
        version_manifest=VersionManifest(
            pipeline_id="c" * 64,
            identities=(
                VersionIdentity(component="code", version="synthetic", content_sha256=None),
            ),
        ),
        state="running",
        started_at=document.created_at,
        finished_at=None,
        reason=None,
    )
    geometry = PageGeometry.model_validate_json("""{
        "source_width":600,"source_height":800,"source_frame":"pdf_top_left_points",
        "crop_box":null,"rotation":0,"bitmap_width":1200,"bitmap_height":1600,
        "render_dpi":144,"source_to_canonical":{"a":0.0016666666666666668,"b":0,"c":0,
        "d":0.00125,"e":0,"f":0},"preprocessing_transforms":[],
        "orientation_normalized":false}""")
    pages = []
    for page_number, lines in enumerate(page_lines, 1):
        observation_id = uuid4()
        regions, tokens = [], []
        for line_number, line in enumerate(lines):
            # A tuple permits independent positions, e.g. two columns or an inline mention.
            text, x, y = line if isinstance(line, tuple) else (line, 40.0, 40.0 + line_number * 25)
            character_width = min(6.0, (560.0 - x) / max(len(text), 1))
            parts = [(m.group(), m.start() * character_width) for m in re.finditer(r"\S+", text)]
            if not words:
                parts = [(text, 0.0)]
            for part, offset in parts:
                x0, y0 = x + offset, y
                x1, y1 = x0 + max(len(part), 1) * character_width, y + 12
                region = SourceRegion(
                    region_id=uuid4(),
                    observation_id=observation_id,
                    raw_polygon=(
                        Point(x=x0, y=y0),
                        Point(x=x1, y=y0),
                        Point(x=x1, y=y1),
                        Point(x=x0, y=y1),
                    ),
                    canonical_bbox=CanonicalBox(x0=x0 / 600, y0=y0 / 800, x1=x1 / 600, y1=y1 / 800),
                    text=part,
                    recognition_score=None,
                )
                regions.append(region)
                for match in re.finditer(r"\S+", part):
                    tokens.append(
                        TextToken(
                            token_id=uuid4(),
                            region_id=region.region_id,
                            source_order=len(tokens),
                            text=match.group(),
                            raw_span=RawSpan(start=match.start(), end=match.end()),
                        )
                    )
        pages.append(
            PageObservation(
                observation_id=observation_id,
                attempt_id=attempt.attempt_id,
                page_number=page_number,
                state="observed",
                method=method,
                geometry=geometry,
                routing_signals=RoutingSignals(
                    nonspace_characters=50,
                    word_count=len(tokens),
                    printable_ratio=1.0,
                    invalid_boxes=0,
                    reason="synthetic",
                ),
                text="\n".join(line[0] if isinstance(line, tuple) else line for line in lines),
                regions=tuple(regions),
                tokens=tuple(tokens),
                source_artifact_ids=(source.artifact_id,),
                error=None,
            )
        )
    return source, document, attempt, tuple(pages)


def check(*lines, **kwargs):
    return check_document_boundary(*snapshot(*lines, **kwargs))


@pytest.mark.parametrize(
    "heading,kind,number",
    [
        ("Invoice No: INV-100", "invoice", "INV-100"),
        ("INVOICE # INV-100", "invoice", "INV-100"),
        ("Tax Invoice INV-100", "invoice", "INV-100"),
        ("Invoice 00100", "invoice", "00100"),
        ("Quotation Number: Q/12.4", "quotation", "Q/12.4"),
        ("Quote No. ABC", "quotation", "ABC"),
    ],
)
@pytest.mark.parametrize("words", [True, False])
def test_supported_anchors_preserve_number_and_real_source_evidence(heading, kind, number, words):
    records = snapshot([heading, "Service 20.00"], words=words)
    result = check_document_boundary(*records)
    assert result.accepted and result.failure is None
    assert (result.document_type, result.document_number) == (kind, number)
    assert result.policy_version == BOUNDARY_VERSION
    resolver = EvidenceResolver(*records)
    identity = next(a for a in result.anchors if a.kind == "identity")
    resolved = [resolver.resolve(ref) for ref in identity.evidence]
    assert " ".join(r.raw_text.strip() for r in resolved) == heading
    for item in resolved:
        assert item.reference.unit_id is None and item.reference.call_id is None
        assert item.reference.document_sha256 == records[0].content_sha256
        assert item.reference.raw_span is not None
        assert item.reference.token_ids
    assert result.page_links[0].relationship == "identity"


def test_adjacent_standalone_heading_and_generic_number_form_bound_identity():
    result = check(["Quotation", "Document No: Q-12", "Service 20.00"])
    assert result.accepted and result.document_number == "Q-12"
    identity = next(a for a in result.anchors if a.kind == "identity")
    assert len(identity.evidence) == 4  # Quotation + Document + No: + Q-12


def test_numberless_single_heading_does_not_invent_required_field_value():
    result = check(["Invoice", "Service 20.00", "Total 20.00"])
    assert result.accepted and result.document_type == "invoice"
    assert result.document_number is None
    assert result.page_links[0].relationship == "single_page_heading"


def test_label_words_must_end_before_the_identifier():
    # The service description "Invoice numbering" must not create identity "ing".
    result = check(["Invoice INV-100", "Invoice numbering"])
    assert result.accepted and result.document_number == "INV-100"
    title_only = check(["Invoice", "Numbering"])
    assert title_only.accepted and title_only.document_number is None


@pytest.mark.parametrize("broken", ["Invoice (continued", "Invoice continued)"])
def test_unbalanced_continuation_heading_does_not_establish_a_page_relationship(broken):
    result = check(["Invoice INV-100", "Page 1 of 2"], [broken, "Page 2 of 2"])
    assert result.failure.code == "unclassifiable_document"


@pytest.mark.parametrize(
    "pages",
    [
        (["Invoice INV-100"], ["Invoice INV-200"]),
        (["Invoice INV-100", "Invoice INV-200"],),
        (["Invoice INV-100", "Quotation Q-200"],),
        (["Invoice INV-100"], ["Quotation Q-200"]),
        (["Invoice No: ABC", "Invoice No: abc"],),
    ],
)
def test_distinct_numbers_or_types_reject_with_inspectable_anchors(pages):
    records = snapshot(*pages)
    result = check_document_boundary(*records)
    assert not result.accepted and result.failure.code == "multiple_documents"
    assert result.document_type is None and result.document_number is None
    assert result.page_links == ()
    assert result.failure.document_id == records[1].document_id
    assert result.failure.attempt_id == records[2].attempt_id
    assert result.failure.stage == "document_boundary" and not result.failure.retryable
    resolver = EvidenceResolver(*records)
    assert all(resolver.resolve(ref).raw_text for a in result.anchors for ref in a.evidence)


def test_same_number_with_different_types_is_still_a_bundle():
    result = check(["Invoice No: 100", "Quotation No: 100"])
    assert result.failure.code == "multiple_documents"


def test_repeated_identical_headers_and_legitimate_duplicate_rows_are_not_a_bundle():
    result = check(
        ["Invoice INV-100", "Service 20.00"],
        ["Invoice INV-100", "Description Quantity Amount", "Service 20.00"],
    )
    assert result.accepted
    assert [p.relationship for p in result.page_links] == ["identity", "identity"]
    assert [p.page_number for p in result.page_links] == [1, 2]


@pytest.mark.parametrize("second", ["Invoice (continued)", "Continued", "Invoice"])
def test_complete_pagination_links_a_page_without_repeated_number(second):
    result = check(["Invoice INV-100", "Page 1 of 2"], [second, "Service 20.00", "Page 2 of 2"])
    assert result.accepted and result.document_number == "INV-100"
    assert result.page_links[1].relationship == "pagination_continuation"
    assert result.page_links[1].evidence


def test_numberless_document_can_continue_with_explicit_pagination():
    result = check(["Quotation", "Page 1/2"], ["Continued", "Page 2/2"])
    assert result.accepted and result.document_number is None


@pytest.mark.parametrize(
    "pages",
    [
        (["Invoice"], ["Invoice"]),
        (["Invoice INV-100"], ["Description Quantity Amount", "Service 20.00"]),
        (["Invoice INV-100", "Page 1 of 2"], ["Continued", "Page 1 of 2"]),
        (["Invoice INV-100", "Page 1 of 3"], ["Continued", "Page 2 of 3"]),
        (["Invoice INV-100"], ["Continued", "Page 2 of 2"]),
        (["Invoice INV-100", "Page 1 of 2"], ["Service 20.00", "Page 2 of 2"]),
        (["Invoice", "Invoice"],),
        (["Invoice INV-100", "Invoice No: ???"],),
        (["Invoice No: ???"],),
        (["Invoice", "Service 20.00", "Number: 100"],),
        (["Invoice", ("Number: 100", 350.0, 65.0)],),
        (["Service 20.00", "Total 20.00"],),
    ],
)
def test_unresolved_boundaries_fail_without_guessing_or_auto_splitting(pages):
    result = check(*pages)
    assert not result.accepted and result.failure.code == "unclassifiable_document"
    assert result.document_type is None and result.page_links == ()
    assert result.diagnostics


def test_incidental_prose_and_filename_do_not_classify_or_supply_identity():
    result = check(
        ["Please pay invoice INV-200 promptly", "Description: quotation preparation"],
        filename="Invoice INV-100.pdf",
    )
    assert result.failure.code == "unclassifiable_document"
    accepted = check(
        ["Invoice INV-100", "Please refer to quotation Q-200", "Invoice processing 20.00"]
    )
    assert accepted.accepted and accepted.document_number == "INV-100"


def test_far_apart_columns_are_not_fabricated_into_a_number_anchor():
    result = check([("Invoice", 40.0, 40.0), ("INV-100", 350.0, 40.0)])
    assert result.accepted and result.document_number is None
    assert len(result.anchors) == 1  # no joining across the wide column gap


def test_two_complete_side_by_side_invoice_headers_are_a_bundle():
    result = check([("Invoice INV-100", 40.0, 40.0), ("Invoice INV-200", 350.0, 40.0)])
    assert result.failure.code == "multiple_documents"
    assert {a.document_number for a in result.anchors} == {"INV-100", "INV-200"}


@pytest.mark.parametrize(
    "malformed", ["Invoice#: ???", "Invoice No: INV 100", "Invoice Number: " + "A" * 129]
)
def test_second_explicit_but_unresolved_header_cannot_be_silently_ignored(malformed):
    result = check(["Invoice INV-100", malformed], words=False)
    assert result.failure.code == "unclassifiable_document"
    assert any(a.kind == "unresolved" for a in result.anchors)


def test_untyped_number_in_far_column_is_unresolved_instead_of_borrowing_a_title():
    result = check([("Invoice", 40.0, 40.0), ("Number: 100", 350.0, 65.0)])
    assert result.failure.code == "unclassifiable_document"


def test_repeated_headings_without_numbers_remain_uncertain_instead_of_becoming_a_bundle():
    result = check(["Invoice", "Invoice"])
    assert result.failure.code == "unclassifiable_document"
    assert len(result.anchors) == 2


def test_second_page_generic_number_does_not_borrow_first_pages_type_anchor():
    result = check(["Invoice INV-100"], ["No: INV-200", "Continued"])
    assert result.failure.code == "unclassifiable_document"


def test_serialized_observations_keep_the_same_boundary_and_evidence_identities():
    source, document, attempt, pages = snapshot(["Invoice INV-100"], ["Invoice INV-100"])
    restored = tuple(PageObservation.model_validate_json(p.model_dump_json()) for p in pages)
    first = check_document_boundary(source, document, attempt, pages)
    second = check_document_boundary(source, document, attempt, restored)
    assert first == second


def test_input_tuple_and_content_stream_order_do_not_replace_geometric_page_order():
    records = snapshot(["Invoice", "No: INV-100"], ["Invoice INV-100"])
    source, document, attempt, pages = records
    first = pages[0].model_copy(update={"regions": tuple(reversed(pages[0].regions))})
    result = check_document_boundary(source, document, attempt, (pages[1], first))
    assert result.accepted and [p.page_number for p in result.page_links] == [1, 2]
    assert result.document_number == "INV-100"


@pytest.mark.parametrize("method", ["paddleocr", "tesseract"])
def test_saved_observation_methods_are_preserved_without_calling_a_provider(method):
    result = check(["Invoice INV-100"], method=method)
    assert result.accepted
    assert all(r.method == method for a in result.anchors for r in a.evidence)


def test_trimmed_line_region_retains_exact_nonspace_span():
    records = snapshot(["  Invoice No: INV-100  "], words=False)
    result = check_document_boundary(*records)
    ref = result.anchors[0].evidence[0]
    assert (ref.raw_span.start, ref.raw_span.end) == (2, 21)
    assert EvidenceResolver(*records).resolve(ref).raw_text == "Invoice No: INV-100"


@pytest.mark.parametrize("state", ["pending", "observing", "failed"])
def test_unfinished_or_failed_required_page_cannot_disappear(state):
    source, document, attempt, pages = snapshot(["Invoice INV-100"], ["Invoice INV-100"])
    error = (
        Failure(
            code="no_usable_text",
            message="Synthetic failure.",
            stage="observation",
            document_id=document.document_id,
            attempt_id=attempt.attempt_id,
            page_number=2,
            unit_id=None,
            limit_name=None,
            configured_limit=None,
            observed_value=None,
            retryable=False,
        )
        if state == "failed"
        else None
    )
    second = pages[1].model_copy(update={"state": state, "error": error})
    result = check_document_boundary(source, document, attempt, (pages[0], second))
    assert result.failure.code == "unclassifiable_document"
    assert "incomplete_page_coverage" in result.diagnostics


def test_missing_page_is_not_a_successful_single_page_document():
    source, document, attempt, pages = snapshot(["Invoice INV-100"], ["Invoice INV-100"])
    result = check_document_boundary(source, document, attempt, pages[:1])
    assert result.failure.code == "unclassifiable_document"


@pytest.mark.parametrize(
    "fault",
    [
        "foreign_attempt",
        "duplicate_page",
        "duplicate_region",
        "foreign_document",
        "invalid_nested",
        "not_tuple",
    ],
)
def test_corrupt_or_foreign_trusted_snapshots_raise_safe_input_errors(fault):
    source, document, attempt, pages = snapshot(["Invoice INV-100"], ["Invoice INV-100"])
    if fault == "foreign_attempt":
        pages = (pages[0], pages[1].model_copy(update={"attempt_id": uuid4()}))
    elif fault == "duplicate_page":
        pages = (pages[0], pages[0])
    elif fault == "duplicate_region":
        second = pages[1]
        region = second.regions[0].model_copy(update={"region_id": pages[0].regions[0].region_id})
        second = second.model_copy(update={"regions": (region,) + second.regions[1:], "tokens": ()})
        pages = (pages[0], second)
    elif fault == "foreign_document":
        document = document.model_copy(update={"source_sha256": "d" * 64})
    elif fault == "invalid_nested":
        pages = (pages[0].model_copy(update={"page_number": True}), pages[1])
    elif fault == "not_tuple":
        pages = list(pages)
    with pytest.raises(BoundaryError, match="^invalid_evidence$"):
        check_document_boundary(source, document, attempt, pages)


@pytest.mark.parametrize(
    "fault,diagnostic",
    [
        ("unanchored", "unanchored_page_text"),
        ("unreadable", "unreadable_region"),
        ("multiline", "unsupported_multiline_region"),
        ("overlap", "overlapping_text_regions"),
    ],
)
def test_unrepresented_or_ambiguous_observation_content_fails_explicitly(fault, diagnostic):
    source, document, attempt, pages = snapshot(["Invoice INV-100"])
    page = pages[0]
    if fault == "unanchored":
        page = page.model_copy(update={"text": page.text + " Invoice INV-200"})
    elif fault == "unreadable":
        region = page.regions[0].model_copy(update={"text": None})
        page = page.model_copy(update={"regions": (region,) + page.regions[1:], "tokens": ()})
    elif fault == "multiline":
        region = page.regions[0].model_copy(update={"text": "Invoice\nQuotation"})
        page = page.model_copy(
            update={
                "regions": (region,) + page.regions[1:],
                "tokens": (),
                "text": "Invoice\nQuotation INV-100",
            }
        )
    elif fault == "overlap":
        region = page.regions[0].model_copy(update={"region_id": uuid4()})
        page = page.model_copy(
            update={"regions": page.regions + (region,), "text": page.text + " Invoice"}
        )
    result = check_document_boundary(source, document, attempt, (page,))
    assert result.failure.code == "unclassifiable_document"
    assert diagnostic in result.diagnostics


def test_bad_saved_box_cannot_become_classification_evidence():
    source, document, attempt, pages = snapshot(["Invoice INV-100"])
    page = pages[0]
    region = page.regions[0].model_copy(
        update={
            "canonical_bbox": CanonicalBox(x0=0.0, y0=0.0, x1=0.1, y1=0.1),
        }
    )
    page = page.model_copy(update={"regions": (region,) + page.regions[1:]})
    result = check_document_boundary(source, document, attempt, (page,))
    assert result.failure.code == "invalid_geometry"
    assert result.document_type is None


def test_known_false_alarm_standalone_reference_is_not_semantically_disambiguated():
    # Intended one invoice referencing an old invoice. Exact standalone headers look like a bundle.
    result = check(["Invoice INV-100", "Previous document", "Invoice No: INV-099"])
    assert result.failure.code == "multiple_documents"


def test_known_miss_separate_documents_reusing_same_type_and_number_are_indistinguishable():
    # Intended two invoices with colliding IDs. The grammar sees a repeated same-document heading.
    result = check(["Invoice INV-100", "Service A 20.00"], ["Invoice INV-100", "Service B 30.00"])
    assert result.accepted  # retained limitation, not evidence of perfect bundle detection


def test_decision_is_frozen_and_diagnostics_do_not_echo_document_content():
    result = check(["Invoice No: <script>alert-secret</script>"])
    assert result.failure.code == "unclassifiable_document"
    assert "secret" not in result.failure.model_dump_json()
    assert "secret" not in " ".join(result.diagnostics)
    with pytest.raises(ValidationError):
        result.document_type = "invoice"
