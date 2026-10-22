# Independent review handoff for T036/T040

Prepared: 2026-10-22. Status: instructions prepared; independent review has not run.
Requirements remain EXT-021/022 and SC-007. No account creation or system configuration is
included. Use an existing separate environment that this coding session cannot access.

## Inputs for the independent reviewer

Use repository revision `10dd85ddd7d83054b1f9644023b0f1c489b3480e` or a later documentation-only
revision with the same generator/configuration/lock hashes. The GitHub Actions workflow is
removed. Use the existing locked Python 3.12 environment; OCR/model assets are unnecessary.

| Public input | SHA256 |
| --- | --- |
| `uv.lock` | c041113db29de99789205b725cf5e693a5caff599dbb28276aea4018daea1401 |
| `src/extraction_workbench/corpus.py` | 325a98f52934dea82ec3295a954973757971e0b5841dd48ae2db6188a27dbee7 |
| `configs/fixtures-full-dev.toml` | c3f1f65226e52eeb48ac5c4fba9dd0369cd806802c548fbfd735dd51ab9b91e0 |
| Existing development manifest/READY | ce932373169a82e03007a7f6963066fde12a274028847ddc9d77e769ed1b69e3 |

The learner's existing development pack is `var/t036-full-development-v1`. Its learner-only
`learner-review/index.html` and `review-template.json` support the label audit. Transfer the
existing pack directly to the independent reviewer through a learner-controlled channel if
needed; do not supply its expected-value contents to this coding conversation. Preserve the
original pack and prior source-only review. The source-only review is already accepted; it
cannot attest the label values.

## Reviewer work and expected outputs

1. Compare all 80 sources/85 pages against their observable labels and evidence overlays.
   Check missing versus zero, illegibility, ambiguous dates/currency, printed erroneous totals
   and every table row. Report any defect by source ID; do not alter labels to fit extraction.
   Save a separate completed review receipt only after actual inspection. Preserve the template.
2. Independently author held-out families `held-e` and `held-f`, 20 records each, ten digital
   and ten scan-like per family. Keep their definitions, values, layouts, seeds and private
   provenance in that separate environment. Use the public schema and existing renderer.
3. Retain actual access-boundary evidence using an inert canary. The exported attestation records
   an observed denial to the ordinary context and allowance to the restricted context. A folder
   name or schema-valid JSON is insufficient evidence. Keep raw policy/canary paths private.
4. Run the existing restricted preparation/export operators there. Export only the intended
   `public.json` plus the independent development-review receipt. Do not send private definitions,
   documents, labels, regenerating seeds, or locations to this coding session.

The public schemas can be inspected without preparing any actual data. From the restricted
checkout root, using its existing environment, run:

```sh
uv run --locked --no-sync --offline python -m extraction_workbench.corpus schema --kind definition
uv run --locked --no-sync --offline python -m extraction_workbench.corpus schema --kind boundary
uv run --locked --no-sync --offline python -m extraction_workbench.corpus schema --kind review
```

Each command prints one JSON schema and performs no extraction or provider acquisition.
These schemas are shapes only; validators also enforce family counts, unique IDs/seeds,
derivative joins and actual review membership. The full restricted operator sequence and
receipt semantics are in the [split audit guide](extract-split-audit.md#retained-future-boundary-design).
Supply actual private arguments only inside the restricted environment. No executable command
with an invented private path or prefilled acceptance receipt is provided here.

## What returns to the mentor

- The deliberately exported protected `public.json`: 40 opaque record identities, source/label/
  derivative/provenance digests, family/type/page counts and external boundary attestation.
- The independently completed 80-source review receipt, bound to the development READY digest.
- Any rejected source IDs or review issues, without gold values or private paths.

After those actual inputs arrive, the mentor can run the existing `assemble` operator against
the unchanged development pack, verify all 120 records/six families/80–40 membership and record
that access enforcement is externally attested. Assembly does not establish extraction quality.
No fake combined manifest or review receipt is created while those inputs are absent.

## T040 learner evidence

The engineering review is already accepted. The learner explanation remains unassessed. The
existing outstanding prompt is: explain why a correctly aligned source box alone does not prove
an extracted value correct or ready for approval. Record only an actual learner response;
generated teaching material and delegated mentor review are not independent learning evidence.
Other required concepts and remaining capability gaps are listed in the
[milestone review](extract-milestone-review.md#learner-evidence-and-teach-back).

This handoff completes the mentor's preparation of the remaining independent steps. It does not
mark T036/T040 complete, amend their requirements, run an external review or establish readiness.
