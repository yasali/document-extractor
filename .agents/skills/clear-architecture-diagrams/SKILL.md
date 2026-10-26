---
name: clear-architecture-diagrams
description: "Create or simplify architecture and component flow diagrams with named technologies, explicit routing decisions, and straight right-angle connectors. Use for explaining a project's real input-to-result flow in documentation; not sequence diagrams or application implementation."
---

# Clear Architecture Diagrams

Create the simplest accurate component/data-flow view of the requested system. Prefer a
top-to-bottom layout with a clear main path and visible conditional branches. Preserve a user's
explicit format or layout choice. This task does not authorize changing application behavior.

## Establish what actually runs

- For an existing project, inspect the relevant entry point, configuration, routing and adapters.
  Distinguish the selected/current path from historical experiments and alternative modes.
- Label planned or unknown behavior rather than inventing missing components. For a proposed
  system, distinguish intended design from implemented behavior.
- Trace input to result. Identify each component's real technology, job, input and output.
  Separate technologies doing different jobs, such as reading embedded text, OCR, rendering,
  LLM field selection, source checks and persistence. These are examples, not mandatory components.

## Keep the main picture easy to follow

- Use a component/flow graph, not sequence-diagram lifelines or a timeline.
- Aim for roughly 8–12 main nodes when that fits the system. Split a crowded graph into an
  overview and a focused detail view rather than squeezing labels or hiding necessary behavior.
- Use short labels: component/technology name plus one or two concrete responsibility lines.
  Put source-file mappings and implementation detail in adjacent prose or a small table.
- Draw real decisions as diamonds with explicit branch labels such as YES/NO, hit/miss or
  file types. State the condition and its scope: per page, per request, per item, etc.
- Show bypasses and merges. If a successful check skips an expensive component, the arrow must
  visibly bypass it. Label important arrows with the data passed, not just "next".
- Align boxes on a small number of lanes. Use horizontal/vertical straight segments and
  right-angle bends, consistent spacing, and no overlapping labels or crossing arrows where
  practical. Avoid curved, decorative or unnecessarily circuitous connectors.
- Keep the main result path prominent. Put storage, logging, deployment and failure details in
  prose or a separate view unless they are central to the question. Retain any failure or
  security boundary that materially changes the flow the user is asking about.

## Make documentation match the displayed diagram

- Mermaid is useful editable source; use linear connectors rather than default curved edges:
  `%%{init: {"flowchart": {"curve": "linear"}}}%%` followed by `flowchart TD`.
- Mermaid auto-layout can still change across renderers. When the user wants a stable document
  layout or exact right-angle routing, create an SVG with explicit box coordinates and
  orthogonal polylines. Use a small reproducible generator if it improves maintainability.
- Embed the same shared SVG in all relevant documents instead of maintaining independent
  rendered copies. Keep editable source alongside it, and label any simplified view as such.
- Fit label text inside nodes, reserve space for branch labels/arrowheads, and use legible type
  and restrained contrast. Include an SVG title/description and meaningful Markdown alt text.
  Prefer a zoomable SVG over a small raster screenshot or diagram drawn by image generation.
- A new layout is not a reason to install a rendering tool or contact a hosted service without
  need. Use available local tools and respect the task's existing permissions.

## Inspect before delivering

Compare nodes and branch conditions with the inspected code/design. Confirm data entering an
AI component is described accurately (text, images, structured records, etc.), and do not equate
a routing/usability check with semantic correctness. Do not add an LLM fallback if none exists.

Render or preview the diagram using available local tools. Inspect the full image, including
the bottom and narrow branch labels; a square thumbnail may crop a portrait SVG. Fix overlaps,
clipping, missing arrowheads or ambiguous direction. Check document links and, when generating
an orthogonal SVG, verify every connector segment is horizontal or vertical. If no visual
preview is available, disclose that limitation rather than claiming visual verification.

Deliver the updated diagram and relevant document links with a brief explanation of the main
decision. Follow the project's existing Git policy; this skill grants no push/merge permission.

## Reusable request

"Inspect this project and draw its actual input-to-result component flow. Name the technologies
and explain their roles. Show conditional routes, bypasses and merges. Use a simple top-to-bottom
layout with straight right-angle arrows, not a sequence diagram. Embed one shared SVG in the
architecture documentation, retain editable source, and visually check it. Keep secondary
operational details in the text. Do not change application behavior."
