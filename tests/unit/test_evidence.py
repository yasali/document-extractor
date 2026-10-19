"""Synthetic provenance and affine faults, not real-adapter overlay acceptance."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from extraction_workbench.contracts import (
    AffineTransform,
    Attempt,
    CanonicalBox,
    Document,
    EvidenceReference,
    Failure,
    MappingUnit,
    ModelCall,
    PageGeometry,
    PageObservation,
    Point,
    RawSpan,
    RoutingSignals,
    SourceObject,
    SourceRegion,
    TextToken,
    Usage,
    VersionIdentity,
    VersionManifest,
)
from extraction_workbench.evidence import (
    EvidenceError,
    EvidenceResolver,
    apply_transform,
    canonical_box,
    compose_transforms,
    inverse_transform,
    page_transform,
)


def matrix(a=1.0, b=0.0, c=0.0, d=1.0, e=0.0, f=0.0):
    return AffineTransform(a=a, b=b, c=c, d=d, e=e, f=f)


def polygon(x0=20.0, y0=30.0, x1=80.0, y1=50.0):
    return (Point(x=x0, y=y0), Point(x=x1, y=y0), Point(x=x1, y=y1), Point(x=x0, y=y1))


def geometry(*, frame="pdf_top_left_points", rotation=0, crop=None):
    transform = page_transform(
        source_width=200.0,
        source_height=100.0,
        source_frame=frame,
        crop_box=crop,
        rotation=rotation,
    )
    return PageGeometry(
        source_width=200.0,
        source_height=100.0,
        source_frame=frame,
        crop_box=crop,
        rotation=rotation,
        bitmap_width=400,
        bitmap_height=200,
        render_dpi=144,
        source_to_canonical=transform,
        preprocessing_transforms=(),
        orientation_normalized=False,
    )


@pytest.fixture
def records():
    source = SourceObject(
        content_sha256="a" * 64,
        byte_count=100,
        detected_media_type="application/pdf",
        artifact_id=uuid4(),
        page_count=2,
    )
    document = Document(
        document_id=uuid4(),
        source_sha256=source.content_sha256,
        original_filename="synthetic.pdf",
        created_at=datetime(2026, 10, 19, tzinfo=UTC),
    )
    attempt = Attempt(
        attempt_id=uuid4(),
        document_id=document.document_id,
        retry_of_attempt_id=None,
        profile_id="synthetic",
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
    observation_id = uuid4()
    region = SourceRegion(
        region_id=uuid4(),
        observation_id=observation_id,
        raw_polygon=polygon(),
        canonical_bbox=CanonicalBox(x0=0.1, y0=0.3, x1=0.4, y1=0.5),
        text="ACME  0.00",
        recognition_score=0.01,
    )
    tokens = tuple(
        TextToken(
            token_id=uuid4(),
            region_id=region.region_id,
            source_order=index,
            text=region.text[start:end],
            raw_span=RawSpan(start=start, end=end),
        )
        for index, (start, end) in enumerate(((0, 4), (6, 10)))
    )
    page = PageObservation(
        observation_id=observation_id,
        attempt_id=attempt.attempt_id,
        page_number=1,
        state="observed",
        method="native",
        routing_signals=RoutingSignals(
            nonspace_characters=8,
            word_count=2,
            printable_ratio=1.0,
            invalid_boxes=0,
            reason="synthetic",
        ),
        geometry=geometry(),
        text=region.text,
        regions=(region,),
        tokens=tokens,
        source_artifact_ids=(source.artifact_id,),
        error=None,
    )
    ref = EvidenceReference(
        document_sha256=source.content_sha256,
        attempt_id=attempt.attempt_id,
        observation_id=page.observation_id,
        page_number=1,
        region_id=region.region_id,
        token_ids=(tokens[0].token_id,),
        raw_span=RawSpan(start=0, end=4),
        method="native",
        unit_id=None,
        call_id=None,
    )
    return source, document, attempt, page, ref


def resolver(records, page=None):
    source, document, attempt, original, _ = records
    return EvidenceResolver(source, document, attempt, (page or original,))


def model_scope(records):
    _, _, attempt, page, ref = records
    unit = MappingUnit(
        unit_id=uuid4(),
        attempt_id=attempt.attempt_id,
        primary_page=1,
        page_numbers=(1,),
        kind="header",
        expected_roles=("vendor_name",),
        primary_region_ids=(ref.region_id,),
        primary_token_ids=tuple(t.token_id for t in page.tokens),
        context_token_ids=(),
        input_sha256="d" * 64,
        state="mapping",
        error=None,
    )
    call = ModelCall(
        call_id=uuid4(),
        unit_id=unit.unit_id,
        call_number=1,
        unit_input_sha256=unit.input_sha256,
        model_sha256="e" * 64,
        prompt_sha256="f" * 64,
        schema_sha256="b" * 64,
        request_artifact_id=uuid4(),
        response_artifact_id=uuid4(),
        usage=Usage(input_tokens=None, output_tokens=None),
        duration=1.0,
        finish_reason="stop",
        error=None,
        validation_error_kind=None,
    )
    return unit, call, ref.model_copy(update={"unit_id": unit.unit_id, "call_id": call.call_id})


@pytest.mark.parametrize(
    "frame,expected",
    [
        ("pdf_top_left_points", (0.1, 0.3, 0.4, 0.5)),
        ("image_top_left_pixels", (0.1, 0.3, 0.4, 0.5)),
        ("pdf_bottom_left_points", (0.1, 0.5, 0.4, 0.7)),
    ],
)
def test_source_frames_have_known_display_coordinates(frame, expected):
    box = canonical_box(polygon(), geometry(frame=frame))
    assert tuple(box.model_dump().values()) == pytest.approx(expected)


@pytest.mark.parametrize(
    "rotation,expected",
    [
        (0, (0.1, 0.3, 0.4, 0.5)),
        (90, (0.5, 0.1, 0.7, 0.4)),
        (180, (0.6, 0.5, 0.9, 0.7)),
        (270, (0.3, 0.6, 0.5, 0.9)),
    ],
)
def test_all_clockwise_cardinal_rotations(rotation, expected):
    box = canonical_box(polygon(), geometry(rotation=rotation))
    assert tuple(box.model_dump().values()) == pytest.approx(expected)


@pytest.mark.parametrize(
    "frame", ["pdf_top_left_points", "pdf_bottom_left_points", "image_top_left_pixels"]
)
@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_full_page_edges_are_inclusive_in_every_frame_and_rotation(frame, rotation):
    box = canonical_box(polygon(0.0, 0.0, 200.0, 100.0), geometry(frame=frame, rotation=rotation))
    assert box == CanonicalBox(x0=0.0, y0=0.0, x1=1.0, y1=1.0)


@pytest.mark.parametrize(
    "frame,expected",
    [
        ("pdf_top_left_points", (0.0, 0.25, 0.375, 0.75)),
        ("pdf_bottom_left_points", (0.0, 0.25, 0.375, 0.75)),
    ],
)
def test_crop_offsets_are_applied_in_the_declared_frame(frame, expected):
    box = canonical_box(polygon(), geometry(frame=frame, crop=(20.0, 20.0, 180.0, 60.0)))
    assert tuple(box.model_dump().values()) == pytest.approx(expected)


def test_all_polygon_vertices_are_used_and_stored_bbox_is_not_authoritative():
    page = geometry().model_copy(
        update={"source_to_canonical": matrix(a=0.004, c=-0.002, d=0.005, e=0.3)}
    )
    box = canonical_box(polygon(), page)
    assert tuple(box.model_dump().values()) == pytest.approx((0.28, 0.15, 0.56, 0.25))


def test_inverse_and_composition_restore_points_in_chronological_order():
    first, second = matrix(a=2.0, d=3.0, e=7.0), matrix(b=0.2, c=0.1, f=-5.0)
    point = Point(x=12.0, y=23.0)
    combined = compose_transforms((first, second))
    actual = apply_transform(combined, point)
    expected = apply_transform(second, apply_transform(first, point))
    assert (actual.x, actual.y) == pytest.approx((expected.x, expected.y), rel=1e-12, abs=1e-12)
    restored = apply_transform(inverse_transform(combined), apply_transform(combined, point))
    assert (restored.x, restored.y) == pytest.approx((point.x, point.y))


def test_preprocessing_is_preserved_and_never_applied_twice(records):
    page = records[3]
    changed = page.model_copy(
        update={
            "geometry": page.geometry.model_copy(
                update={"preprocessing_transforms": (matrix(a=2.0, d=2.0),)}
            )
        }
    )
    result = resolver(records, changed).resolve(records[4])
    assert result.canonical_bbox == page.regions[0].canonical_bbox
    assert len(result.geometry.preprocessing_transforms) == 1


@pytest.mark.parametrize(
    "points",
    [
        polygon(-1.0),
        polygon(x1=201.0),
        polygon(y1=101.0),
        (Point(x=1.0, y=1.0), Point(x=2.0, y=2.0), Point(x=3.0, y=3.0)),
        (Point(x=1.0, y=1.0),) * 3,
    ],
)
def test_outside_or_degenerate_source_polygons_fail(points):
    with pytest.raises(EvidenceError, match="invalid_geometry"):
        canonical_box(points, geometry())


@pytest.mark.parametrize(
    "change",
    [
        {"source_to_canonical": matrix(e=2.0)},
        {"source_to_canonical": matrix().model_copy(update={"a": float("nan")})},
        {"source_to_canonical": matrix().model_copy(update={"a": 0.0})},
        {"source_to_canonical": matrix(a=1e-310, d=1.0)},
        {"crop_box": (-1.0, 0.0, 10.0, 10.0)},
    ],
)
def test_bad_or_noninvertible_geometry_fails_without_clipping(change):
    with pytest.raises(EvidenceError, match="invalid_geometry"):
        canonical_box(polygon(), geometry().model_copy(update=change))


def test_finite_inverse_still_needs_a_valid_numerical_roundtrip():
    # Translation destroys the tiny x differences at float precision despite a finite inverse.
    changed = geometry().model_copy(update={"source_to_canonical": matrix(a=1e-20, d=0.005, e=0.1)})
    with pytest.raises(EvidenceError, match="invalid_geometry"):
        canonical_box(polygon(), changed)


def test_points_inside_media_extent_but_outside_crop_are_rejected():
    with pytest.raises(EvidenceError, match="invalid_geometry"):
        canonical_box(polygon(), geometry(crop=(40.0, 20.0, 180.0, 80.0)))


@pytest.mark.parametrize(
    "change",
    [
        {"rotation": 45},
        {"source_width": True},
        {"source_height": float("inf")},
        {"crop_box": (20.0, 0.0, 10.0, 50.0)},
        {"source_frame": "unknown"},
    ],
)
def test_invalid_transform_metadata_is_rejected(change):
    args = dict(
        source_width=200.0,
        source_height=100.0,
        source_frame="pdf_top_left_points",
        crop_box=None,
        rotation=0,
    )
    with pytest.raises(EvidenceError, match="invalid_geometry"):
        page_transform(**(args | change))


def test_raw_span_and_token_reconstruction_preserve_source_whitespace(records):
    record = resolver(records)
    result = record.resolve(records[4])
    assert result.raw_text == "ACME"
    assert result.canonical_bbox == records[3].regions[0].canonical_bbox
    token_only = records[4].model_copy(
        update={"raw_span": None, "token_ids": tuple(t.token_id for t in records[3].tokens)}
    )
    assert record.resolve(token_only).raw_text == "ACME  0.00"


def test_token_selection_must_not_invent_unselected_words(records):
    page = records[3]
    region = page.regions[0].model_copy(update={"text": "ACME SECRET 0.00"})
    tokens = (
        page.tokens[0],
        page.tokens[1].model_copy(update={"raw_span": RawSpan(start=12, end=16)}),
    )
    page = page.model_copy(update={"text": region.text, "regions": (region,), "tokens": tokens})
    ref = records[4].model_copy(
        update={"raw_span": None, "token_ids": tuple(t.token_id for t in tokens)}
    )
    with pytest.raises(EvidenceError, match="invalid_evidence") as caught:
        resolver(records, page).resolve(ref)
    assert "SECRET" not in str(caught.value)


@pytest.mark.parametrize(
    "change",
    [
        {"document_sha256": "b" * 64},
        {"attempt_id": uuid4()},
        {"observation_id": uuid4()},
        {"page_number": 2},
        {"region_id": uuid4()},
        {"token_ids": (uuid4(),)},
        {"method": "tesseract"},
        {"raw_span": RawSpan(start=0, end=100)},
        {"raw_span": RawSpan(start=6, end=10)},
    ],
)
def test_foreign_scope_unknown_ids_and_invalid_spans_are_rejected(records, change):
    with pytest.raises(EvidenceError, match="invalid_evidence"):
        resolver(records).resolve(records[4].model_copy(update=change))


def test_wrong_saved_bbox_is_detected(records):
    page = records[3]
    region = page.regions[0].model_copy(
        update={"canonical_bbox": CanonicalBox(x0=0.2, y0=0.3, x1=0.4, y1=0.5)}
    )
    with pytest.raises(EvidenceError, match="invalid_geometry"):
        resolver(records, page.model_copy(update={"regions": (region,)})).resolve(records[4])


def test_unrecognized_region_without_tokens_is_retained(records):
    page = records[3]
    unreadable = page.regions[0].model_copy(update={"text": None, "recognition_score": 0.0})
    page = page.model_copy(update={"regions": (unreadable,), "tokens": ()})
    ref = records[4].model_copy(update={"token_ids": (), "raw_span": None})
    result = resolver(records, page).resolve(ref)
    assert result.raw_text is None
    assert result.reference.region_id == unreadable.region_id
    assert result.canonical_bbox == unreadable.canonical_bbox


@pytest.mark.parametrize(
    "index,change",
    [
        (1, {"source_sha256": "b" * 64}),
        (2, {"document_id": uuid4()}),
        (3, {"attempt_id": uuid4()}),
        (3, {"page_number": 3}),
    ],
)
def test_foreign_trusted_records_fail_at_construction(records, index, change):
    inputs = list(records)
    inputs[index] = inputs[index].model_copy(update=change)
    with pytest.raises(EvidenceError, match="invalid_evidence"):
        resolver(inputs)


def test_reused_page_or_region_identity_is_rejected(records):
    source, document, attempt, page, _ = records
    other = page.model_copy(update={"page_number": 2})
    with pytest.raises(EvidenceError, match="invalid_evidence"):
        EvidenceResolver(source, document, attempt, (page, other))


@pytest.mark.parametrize("reuse", ["region", "token"])
def test_source_identity_cannot_be_reused_across_distinct_observations(records, reuse):
    source, document, attempt, page, _ = records
    observation_id = uuid4()
    region = page.regions[0].model_copy(
        update={
            "observation_id": observation_id,
            "region_id": page.regions[0].region_id if reuse == "region" else uuid4(),
        }
    )
    tokens = tuple(
        token.model_copy(update={"region_id": region.region_id}) for token in page.tokens
    )
    second = page.model_copy(
        update={
            "observation_id": observation_id,
            "page_number": 2,
            "regions": (region,),
            "tokens": tokens,
        }
    )
    with pytest.raises(EvidenceError, match="invalid_evidence"):
        EvidenceResolver(source, document, attempt, (page, second))


def test_existing_token_in_another_region_cannot_be_cited(records):
    page = records[3]
    other = page.regions[0].model_copy(update={"region_id": uuid4()})
    token = page.tokens[0].model_copy(
        update={"region_id": other.region_id, "token_id": uuid4(), "source_order": 2}
    )
    page = page.model_copy(
        update={"regions": page.regions + (other,), "tokens": page.tokens + (token,)}
    )
    ref = records[4].model_copy(update={"token_ids": (token.token_id,)})
    with pytest.raises(EvidenceError, match="invalid_evidence"):
        resolver(records, page).resolve(ref)


def test_successful_model_reference_must_be_bound_to_exact_unit_and_call(records):
    unit, call, ref = model_scope(records)
    record = resolver(records)
    assert record.resolve_model(ref, unit=unit, call=call, role="vendor_name").raw_text == "ACME"
    with pytest.raises(EvidenceError):
        record.resolve(ref)
    with pytest.raises(EvidenceError):
        record.resolve_model(records[4], unit=unit, call=call, role="vendor_name")


@pytest.mark.parametrize(
    "target,change",
    [
        ("unit", {"attempt_id": uuid4()}),
        ("unit", {"unit_id": uuid4()}),
        ("unit", {"primary_region_ids": (uuid4(),)}),
        ("unit", {"primary_token_ids": (uuid4(),)}),
        ("call", {"call_id": uuid4()}),
        ("call", {"unit_id": uuid4()}),
        ("call", {"unit_input_sha256": "9" * 64}),
    ],
)
def test_model_scope_mismatches_fail(records, target, change):
    unit, call, ref = model_scope(records)
    if target == "unit":
        unit = unit.model_copy(update=change)
    else:
        call = call.model_copy(update=change)
    with pytest.raises(EvidenceError, match="invalid_evidence"):
        resolver(records).resolve_model(ref, unit=unit, call=call, role="vendor_name")


def test_undeclared_role_is_rejected(records):
    unit, call, ref = model_scope(records)
    with pytest.raises(EvidenceError, match="invalid_evidence"):
        resolver(records).resolve_model(ref, unit=unit, call=call, role="printed_total")


def test_failed_model_call_cannot_supply_accepted_evidence(records):
    unit, call, ref = model_scope(records)
    error = Failure(
        code="invalid_model_output",
        message="SECRET_RESPONSE",
        stage="model",
        document_id=records[1].document_id,
        attempt_id=records[2].attempt_id,
        page_number=1,
        unit_id=unit.unit_id,
        limit_name=None,
        configured_limit=None,
        observed_value=None,
        retryable=False,
    )
    call = call.model_copy(update={"error": error})
    with pytest.raises(EvidenceError, match="invalid_evidence") as caught:
        resolver(records).resolve_model(ref, unit=unit, call=call, role="vendor_name")
    assert "SECRET" not in str(caught.value)


def test_context_cannot_cite_text_that_was_not_supplied(records):
    source, document, attempt, page, ref = records
    second_id = uuid4()
    primary = page.regions[0].model_copy(update={"region_id": uuid4(), "observation_id": second_id})
    second = page.model_copy(
        update={"observation_id": second_id, "page_number": 2, "regions": (primary,), "tokens": ()}
    )
    unit, call, model_ref = model_scope(records)
    unit = unit.model_copy(
        update={
            "primary_page": 2,
            "page_numbers": (1, 2),
            "primary_region_ids": (primary.region_id,),
            "primary_token_ids": (),
            "context_token_ids": (page.tokens[0].token_id,),
        }
    )
    record = EvidenceResolver(source, document, attempt, (page, second))
    assert (
        record.resolve_model(model_ref, unit=unit, call=call, role="vendor_name").raw_text == "ACME"
    )
    hidden = model_ref.model_copy(update={"token_ids": (), "raw_span": RawSpan(start=6, end=10)})
    with pytest.raises(EvidenceError):
        record.resolve_model(hidden, unit=unit, call=call, role="vendor_name")


def test_valid_membership_does_not_establish_correct_field_meaning(records):
    unit, call, ref = model_scope(records)
    wrong_meaning = ref.model_copy(
        update={"raw_span": RawSpan(start=6, end=10), "token_ids": (records[3].tokens[1].token_id,)}
    )
    result = resolver(records).resolve_model(
        wrong_meaning, unit=unit, call=call, role="vendor_name"
    )
    assert result.raw_text == "0.00"  # Mechanically valid; semantic audit must reject this vendor.
