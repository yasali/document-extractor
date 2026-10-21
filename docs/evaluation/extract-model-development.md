# Fixed-observation model development evaluation — T029

Status on 2026-10-21: prerequisite inspection and simulated controls only. Real model behavior
on the T024 corpus is **unmeasured**. T029 is incomplete.

## What is frozen

The source extraction run is `var/t024-ocr-rules-baseline-v1`, batch
`2d6cb631-337c-4eb0-95b8-dc78e2033f20`. Its READY SHA256 is
`d84ca914a451c003aaca00c9a2ae9d586c50af0809192f5347e3f04cebbc5ad0`.
All 61 declared members match. All twelve cases remain in the denominator, including failures.
There are thirteen observed pages: ten native and three paddleocr. No OCR rerun is needed for
this comparison. Source bytes, observations, old attempts, predictions, independent labels,
scorer semantics and thresholds remain unchanged.

The read-only `fixed_observation_preflight` helper in
`tests/integration/test_uncertainty_acceptance.py` verifies the explicit READY digest, every
declared member, complete execution/counts, source/document/attempt joins, distinct document and
attempt identities, ordered complete observed pages and the original source-artifact membership.
It runs the existing pure boundary check. It neither loads labels nor invokes a provider, creates
a runtime or writes results. Its `boundary_eligible_count` is not model readiness: host declarations,
current manifest/proof and runtime ownership would still have to be verified.

## Actual read-only result

| Cases | Pages | Existing boundary outcome | Model requests |
|---|---:|---|---:|
| dev-001, dev-002, dev-005–dev-008, dev-011, dev-012 | 8 native | unclassifiable_document | 0 |
| dev-003, dev-004, dev-010 | 3 paddleocr | unclassifiable_document | 0 |
| dev-009 | 2 native | unclassifiable_document | 0 |

Every diagnostic is `unresolved_type_or_identity`. Boundary eligible: **0/12**. Actual model
accuracy, status correctness, evidence support and exact-document correctness are unmeasured.
T024's historical zero-success development/smoke scores remain historical rules results.

The retained observations include a document-type heading, but sampled native/OCR/multipage
diagnostics identify the printed `Document no.` label separately from its identifier. Existing
line segmentation splits wide gaps; `_scan` requires a number on the same supported number line.
T027 deliberately also requires explicit host `UnitDeclaration`s, which this corpus does not yet
have. Asking the model to infer a type before this check, forcing invoice, increasing a global
spacing threshold or implementing a hidden planner inside the test would change the experiment.
The separate [prerequisite proposal](../evidence/extract/T029-prerequisites-proposal.md) records
the proposed production/design extension before any such change.

## Simulated acceptance controls

These controls reuse T027's scripted provider on fixed **synthetic** observations. They do not
run the twelve real saved cases through a model and do not count as extraction-quality evidence.

| Scripted response | Expected software behavior |
|---|---|
| Invalid JSON or schema | One eligible repair on the same frozen unit; no added source coverage |
| Foreign evidence or truncated response | Terminal failure; no candidate or semantic retry |
| Explicit ambiguous/unreadable field | Preserve null status and evidence rather than inventing a value |
| Valid but wrong source selection | Retain the mechanically accepted wrong proposal for semantic evaluation |

The preflight controls retain both eligible and blocked synthetic cases; altered READY/member
bytes, missing members, shortened counts, duplicate cases, foreign source joins and missing page
coverage reject rather than silently producing a smaller result. All control directories and
journals are disposable. Observation hashes must match before and after each simulated mapping.
Existing T028 tests separately cover missing versus zero, ambiguous currency/date, tokenless
unreadable evidence and source-bound currency normalization.

For an optional rerun, use **Terminal**, at `/Users/Yasir.Ali/yasir_docs/document-extractor`:

```sh
uv run --locked --no-sync pytest -q -m 'not real_ocr and not real_model' tests/integration/test_uncertainty_acceptance.py
```

Expected: sixteen simulated/read-only checks pass. No real provider runs. Mentor verification
is recorded separately in [T029 evidence](../evidence/extract/T029.md); learner rerun is optional.

## Conditions before a meaningful real-model command

Review the separate prerequisite extension, then freeze a versioned source-only mapping plan
before inference. Retain all twelve cases, complete relevant region/context coverage and every
unresolved plan/boundary outcome. Preserve the old-policy result alongside any opt-in new policy.
New attempts must bind the old observation identities and any explicit attempt-identity rebinding;
they must not mutate/reopen T024's terminal attempts or pretend the old version manifest is current.

Only after preparation and software checks should a learner-run real-model command be supplied.
It must use the accepted labelled-v2/quotes-v3 compatibility proof, fixed model/profile/prompt and
existing limits, a new dedicated runtime/output, and explicit source/plan/code identities. Retain
every initial/eligible repair response, timeout, truncation, invalid reference, unresolved field,
semantic error and non-invoked case. Compare on the same frozen observations with complete input
and output identities. Independent scoring stays learner-owned, with unchanged scorer/labels and
no dropped cases or expected-error waivers. Do not claim measured quality from mere publication.

There is no ready real-model corpus command at this checkpoint: the existing boundary rejects
every case and no source-only plan is frozen. Compatibility on a labelled diagnostic is not
general corpus accuracy. Parent-death helper ownership and backend compute-stop remain explicit
T027/T026 limitations; this preflight does not resolve them.

Learning checkpoint: a schema repair restores response shape. Separately inspect whether the
selected source actually supports each value. A syntactically valid wrong span can still be a
semantic failure. Independent learner explanation remains unassessed.
