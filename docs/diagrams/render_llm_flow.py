"""Generate a documentation-only SVG with fixed, orthogonal connectors."""

from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).with_name("llm-extraction-flow.svg")
parts = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="1430" '
    'viewBox="0 0 1040 1430" role="img" aria-labelledby="title desc">',
    '<title id="title">Local LLM extraction: native text or PaddleOCR</title>',
    '<desc id="desc">Validate one upload. For each PDF page, use usable native text or '
    "OCR the rendered image. Images use OCR. Combine page text, prepare a bounded prompt, "
    "ask Qwen for fields and quotes, check references and show an unapproved proposal.</desc>",
    '<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" '
    'orient="auto"><path d="M0 0 L8 4 L0 8" fill="#46616f"/></marker></defs>',
    '<rect width="1040" height="1430" fill="#ffffff"/>',
    "<style>text{font-family:Arial,Helvetica,sans-serif;fill:#19323f;text-anchor:middle}"
    ".title{font-size:21px;font-weight:700}.body{font-size:18px}"
    ".label{font-size:17px;font-weight:700}.edge{fill:none;stroke:#46616f;stroke-width:2;"
    "stroke-linejoin:miter;marker-end:url(#arrow)}</style>",
]


def edge(points):
    parts.append(f'<polyline class="edge" points="{points}"/>')


def label(x, y, text):
    w = 9 * len(text) + 16
    parts.append(f'<rect x="{x - w / 2}" y="{y - 18}" width="{w}" height="25" fill="#fff"/>')
    parts.append(f'<text class="label" x="{x}" y="{y}">{escape(text)}</text>')


def box(x, y, w, h, title, lines, *, fill="#f6f9fa"):
    parts.append(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" '
        f'fill="{fill}" stroke="#91a6b1" stroke-width="1.5"/>'
    )
    cx = x + w / 2
    parts.append(f'<text class="title" x="{cx}" y="{y + 29}">{escape(title)}</text>')
    for n, line in enumerate(lines):
        parts.append(f'<text class="body" x="{cx}" y="{y + 56 + 24 * n}">{escape(line)}</text>')


def diamond(cx, cy, halfw, halfh, lines):
    parts.append(
        f'<polygon points="{cx},{cy - halfh} {cx + halfw},{cy} {cx},{cy + halfh} '
        f'{cx - halfw},{cy}" fill="#fff7e5" stroke="#aa9566" stroke-width="1.5"/>'
    )
    for n, line in enumerate(lines):
        y = cy - (len(lines) - 1) * 12 + 6 + n * 24
        parts.append(f'<text class="label" x="{cx}" y="{y}">{escape(line)}</text>')


# Each connector uses only horizontal/vertical straight segments.
for points in [
    "520,98 520,130",
    "520,214 520,242",
    "330,285 300,285 300,330",
    "710,285 830,285 830,330",
    "300,430 300,465",
    "300,575 300,690 520,690 520,730",
    "495,520 830,520 830,580",
    "830,406 830,580",
    "830,664 830,772 720,772",
    "520,814 520,858",
    "520,942 520,998",
    "520,1106 520,1150",
    "520,1258 520,1302",
]:
    edge(points)

box(320, 20, 400, 78, "Browser UI", ["Upload invoice or quotation"])
box(270, 130, 500, 84, "FastAPI / Workbench", ["Check file, retain original, start attempt"])
diamond(520, 285, 190, 43, ["File type?"])
label(300, 313, "PDF")
label(830, 313, "PNG / JPEG")
box(
    80,
    330,
    440,
    100,
    "PDF components",
    ["pdfplumber: embedded words + positions", "PDFium: page image for preview / OCR"],
)
box(680, 330, 300, 76, "Pillow", ["Decode image"])
diamond(300, 520, 195, 55, ["For each page:", "Embedded text usable?"])
label(407, 650, "YES: skip PaddleOCR")
label(677, 503, "NO: use page image")
box(680, 580, 300, 84, "PaddleOCR", ["Recognize text + polygons"])
box(320, 730, 400, 84, "Common page observations", ["Text, page numbers, source locations"])
box(270, 858, 500, 84, "Host prompt preparation", ["Arrange pages / lines; check token budget"])
label(520, 977, "Text + instructions + JSON schema")
box(
    270,
    998,
    500,
    108,
    "Local Qwen through Ollama",
    ["Classify document; select fields and rows", "Return exact source quotes"],
    fill="#edf5fa",
)
box(
    270,
    1150,
    500,
    108,
    "Host checks",
    ["Locate quotes in the original source", "Normalize dates, amounts and currency"],
)
box(
    270,
    1302,
    500,
    108,
    "Browser result",
    ["Proposed fields, rows and findings", "Clickable original-page highlights"],
)
parts.append("</svg>")
OUT.write_text("\n".join(parts) + "\n")
print(OUT)
