# Design Requirements Quality Checklist: Extract

**Purpose**: Review the completeness, clarity, consistency and measurability of Extract requirements
and their approved design interpretation before task generation.
**Created**: 2026-10-18
**Feature**: [Extract specification](../spec.md)
**Design**: [Plan](../plan.md), [research](../research.md), [data model](../data-model.md),
[interfaces](../contracts/interfaces.md), [verification guide](../quickstart.md)
**Focus**: Field/evidence meaning; failure/resource boundaries; evaluation integrity and scope.
**Depth**: Standard. **Reviewer/timing**: Learner, before bounded task generation.

**Note**: Generated with speckit-checklist; this evaluates written requirements, not application behavior.
**Review Ownership**: The reviewer owns checkbox decisions. The learner explicitly approved this checklist on 2026-10-18; its 32 criteria are recorded as satisfied.
**Marker Semantics**: `[x]` means the requirements-quality criterion was reviewed and satisfied;
it does not mean code exists, a test passed, a provider is ready or extraction is correct.

## Requirement Completeness

- [x] CHK001 Are supported document types, upload formats, inclusive limits and the one-business-document boundary explicitly defined? [Completeness, Spec §EXT-001–004]
- [x] CHK002 Are all required document, field and row attributes specified, including required nullable keys and source-versus-derived meaning? [Completeness, Spec §EXT-008–011; Data Model §FieldProposal]
- [x] CHK003 Are source identity, page membership, coordinate frame and transformation requirements defined for every proposed extracted value? [Completeness, Spec §EXT-007, EXT-012]
- [x] CHK004 Are document completeness, page/unit failure and uncertain field values defined as separate concepts? [Completeness, Spec §EXT-009, EXT-015–017; Data Model §States and transitions]
- [x] CHK005 Are approval, persisted corrections, final export and later milestone responsibilities explicitly excluded from Extract? [Completeness, Spec §EXT-024; Plan §Summary]

## Requirement Clarity

- [x] CHK006 Are missing, unreadable, ambiguous, extracted and derived statuses defined with unambiguous value/evidence conditions? [Clarity, Spec §EXT-009–010; Data Model §FieldProposal]
- [x] CHK007 Are number/date/currency conventions, unsupported precision and normalization-rule provenance explicitly described? [Clarity, Spec §EXT-010–011; Data Model §Domain values]
- [x] CHK008 Are byte/page/pixel limits, units, inclusive boundaries and over-limit outcomes specified without silent truncation? [Clarity, Spec §EXT-002, EXT-016; Research §R7]
- [x] CHK009 Are the extraction unit, complete source coverage and the maximum eligible repair allowance defined precisely enough to prevent unbounded retries? [Clarity, Spec §EXT-014–016; Data Model §Mapping unit and merge invariants]

## Requirement Consistency

- [x] CHK010 Are raw text, normalized values, field statuses and evidence requirements consistent across the specification and public record descriptions? [Consistency, Spec §EXT-008–012, EXT-018; Data Model §FieldProposal]
- [x] CHK011 Are printed amounts consistently preserved as source proposals without implying completed arithmetic validation? [Consistency, Spec §EXT-010, EXT-024; Plan §Constitution Check]
- [x] CHK012 Are retained attempts and manual retries consistently distinguished from later durable workflow recovery and approval services? [Consistency, Spec §EXT-004, EXT-019, EXT-024; Plan §Persistence and Execution Boundaries]
- [x] CHK013 Are deadlines, source coverage, provider budgets and failure outcomes consistent across the plan, research and interface descriptions? [Consistency, Spec §EXT-014–017; Research §R6–R7; Interfaces §Provider and adapter boundary]

## Acceptance Criteria Quality

- [x] CHK014 Do the success criteria distinguish valid record shape, valid evidence membership and semantic source support? [Measurability, Spec §SC-002–004, SC-006; Spec §EXT-012, EXT-015]
- [x] CHK015 Are the initial 12-document subset, ten-case smoke set and full 120-record/six-family 80/40 split specified as distinct completion obligations? [Measurability, Spec §EXT-021–023, SC-006–007]
- [x] CHK016 Are failure, unavailable-provider and incomplete-run accounting requirements measurable with explicit denominators and no implied quality pass? [Measurability, Spec §EXT-023, SC-004, SC-006]
- [x] CHK017 Is the minimum ten-source-overlay inspection gate defined separately from mapping accuracy or approval? [Measurability, Spec §SC-002, SC-005; Plan §Verification and Delivery Sequence]

## Scenario Coverage

- [x] CHK018 Are primary and alternate requirements defined for digital, scanned and mixed-page documents with page-specific method decisions? [Coverage, Spec §User Story 1–2, EXT-005–007]
- [x] CHK019 Are exception requirements defined for invalid output, invalid references, unavailable required capabilities and exhausted processing bounds? [Coverage, Spec §User Story 3–4, EXT-014–017]
- [x] CHK020 Are requirements specified for interrupted attempts, deliberate retries, retained history and a busy processing owner? [Coverage, Spec §EXT-004, EXT-019; Plan §Persistence and Execution Boundaries]
- [x] CHK021 Are authority boundaries for untrusted source/model content documented without allowing that content to alter processing permissions or approval? [Coverage, Spec §EXT-020, EXT-024; Plan §Interface and Configuration Decisions]

## Edge Case Coverage

- [x] CHK022 Are repeated headings, legitimate identical rows and continuation rows distinguished explicitly, without relying on hidden fixture identities? [Coverage, Spec §EXT-013; Spec §Edge Cases]
- [x] CHK023 Are bundled invoices/quotations distinguished from multiple pages belonging to one business document, with the chosen rejection policy stated consistently? [Coverage, Spec §Clarifications, EXT-001; Research §R9]
- [x] CHK024 Are requirements for sparse/unusable page evidence, damaged native text, orientation and unresolved source regions defined without silently treating them as absent fields? [Coverage, Spec §EXT-005–007, EXT-009, EXT-017; Research §R4]

## Non-Functional Requirements

- [x] CHK025 Are finite resource bounds and observable overrun requirements stated separately from unmeasured speed or quality claims? [Clarity, Spec §EXT-016, Assumptions; Research §R7]
- [x] CHK026 Are keyboard access, labeled controls, text statuses and empty/loading/failure presentation requirements documented? [Completeness, Spec §EXT-018, SC-005]
- [x] CHK027 Are local-access, source confidentiality and operational-log boundaries described consistently with the single-operator scope? [Consistency, Spec §EXT-020, Assumptions; Plan §Interface and Configuration Decisions]

## Dependencies & Assumptions

- [x] CHK028 Are documented platform support, selected provider candidates and unverified runtime compatibility clearly separated? [Assumption, Spec §Assumptions; Research §R3, R5, Research disposition]
- [x] CHK029 Are identity, artifact integrity, publication visibility and retained-evidence requirements explicit without claiming atomicity across unrelated storage boundaries? [Clarity, Spec §EXT-003–004, EXT-019; Plan §Persistence and Execution Boundaries]
- [x] CHK030 Are development/held-out separation requirements and limitations of actual access controls documented without treating ignore rules or directory placement as enforcement? [Assumption, Spec §EXT-022; Research §R10]

## Ambiguities & Conflicts

- [x] CHK031 Is unsupported or unresolved source interpretation consistently distinguished from permission to invent a value, default a currency or modify a printed fact? [Consistency, Spec §EXT-009–011, EXT-015; Data Model §Domain values]
- [x] CHK032 Are scoring scope, row correspondence, label protection and the distinction between development evidence and independent quality claims declared before tuning? [Clarity, Spec §EXT-021–023; Data Model §Evaluation records; Research §R10]

## Notes

- Initial generation left 0/32 items checked. The learner subsequently replied "approved" to the checklist review handoff; 32/32 reviewer decisions are now recorded (2026-10-18).
- Checklist approval concerns written requirements and design interpretation. It establishes no application behavior, provider readiness, test result or independent mastery.
- All 32 items reference actual requirements/design sections. No new product requirement, acceptance
  threshold, label or implementation task is introduced by this checklist.
- Mark an item `[x]` only after reviewer approval of that written criterion. Record a gap instead of
  treating an unclear requirement as satisfied. The mentor may assist evaluation when explicitly asked.
- speckit-implement reads checklist state as a gate and must not alter markers. The built-in
  `requirements.md` has its own specify/clarify lifecycle and remains unchanged here.
