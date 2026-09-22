"""Label -> value lookup over positioned text spans.

Spans come from a PDF text layer (pymupdf) or from OCR boxes; both are
top-left origin, points. Text-layer reading order is scrambled on these
layouts, so binding is purely geometric.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

LINE_TOL = 3.0  # same-line tolerance
BELOW_MAX = 14.0  # max gap from label bottom to value top
COL_PAD = 10.0  # horizontal slack when matching a value under its label


@dataclass(frozen=True)
class Span:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    bold: bool = False


def _is_label(s: Span) -> bool:
    return s.text.rstrip().endswith(":")


def _labels(spans: list[Span], label_re: str) -> list[Span]:
    rx = re.compile(label_re, re.I)
    return sorted((s for s in spans if rx.search(s.text.strip())), key=lambda s: (s.y0, s.x0))


def value_of(spans: list[Span], label_re: str,
             direction: Literal["below", "right", "self"], nth: int = 0) -> str | None:
    labels = _labels(spans, label_re)
    if len(labels) <= nth:
        return None
    lab = labels[nth]
    if direction == "self":
        return lab.text.strip()
    cands = [s for s in spans if s is not lab and not _is_label(s)]
    if direction == "right":
        cands = [s for s in cands if abs(s.y0 - lab.y0) <= LINE_TOL and s.x0 >= lab.x1 - 1]
        key = lambda s: s.x0 - lab.x1
    else:
        cands = [s for s in cands
                 if lab.y0 + LINE_TOL < s.y0 <= lab.y1 + BELOW_MAX
                 and s.x1 > lab.x0 - COL_PAD and s.x0 < lab.x1 + COL_PAD]
        mid = (lab.x0 + lab.x1) / 2
        key = lambda s: (round(s.y0 - lab.y0), abs((s.x0 + s.x1) / 2 - mid))
    return min(cands, key=key).text.strip() if cands else None


def rows_between(spans: list[Span], start_re: str, end_re: str) -> list[list[Span]]:
    start, end = _labels(spans, start_re), _labels(spans, end_re)
    if not start or not end:
        return []
    top, bottom = start[0].y0 + LINE_TOL, end[0].y0 - LINE_TOL
    body = sorted((s for s in spans if top < s.y0 < bottom), key=lambda s: (s.y0, s.x0))
    rows: list[list[Span]] = []
    for s in body:
        if rows and abs(rows[-1][0].y0 - s.y0) <= LINE_TOL:
            rows[-1].append(s)
        else:
            rows.append([s])
    return [sorted(r, key=lambda s: s.x0) for r in rows]


def pdf_spans(pdf_path) -> list[Span]:
    import pymupdf

    out = []
    for b in pymupdf.open(pdf_path)[0].get_text("dict")["blocks"]:
        for line in b.get("lines", []):
            for s in line["spans"]:
                if s["text"].strip():
                    x0, y0, x1, y1 = s["bbox"]
                    out.append(Span(s["text"], x0, y0, x1, y1, bool(s["flags"] & 16)))
    return out


def ocr_spans(pdf_path, page_w: float = 595.0, page_h: float = 842.0) -> list[Span]:
    """Apple Vision OCR of the page image -> spans in top-left point coordinates."""
    import io

    import pymupdf
    from ocrmac import ocrmac
    from PIL import Image

    doc = pymupdf.open(pdf_path)
    page = doc[0]
    imgs = page.get_images()
    if imgs:
        img = Image.open(io.BytesIO(doc.extract_image(imgs[0][0])["image"])).convert("RGB")
    else:
        pix = page.get_pixmap(dpi=200)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    boxes = ocrmac.OCR(img, language_preference=["pt-BR"], recognition_level="accurate").recognize()
    out = []
    for text, _conf, (x, y, w, h) in boxes:
        top = (1 - y - h) * page_h
        out.append(Span(text, x * page_w, top, (x + w) * page_w, top + h * page_h))
    return out
