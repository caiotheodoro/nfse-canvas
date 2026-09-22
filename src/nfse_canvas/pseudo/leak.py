"""Gate G1: re-OCR every exported image; any surviving original string fails the gate."""
from __future__ import annotations

import json
import re
from pathlib import Path

from nfse_canvas.pseudo import FIRST, LABEL_VOCAB, LAST, _fold

DATE_RE = re.compile(r"\d{2}/\d{2}/\d{2,4}(\s+\d{2}:\d{2}(:\d{2})?)?")
SYNTH = set(FIRST) | set(LAST) | {"CONTATO", "EXEMPLO"} | LABEL_VOCAB


def _tokens(s: str) -> set[str]:
    return {t for t in re.findall(r"[A-Z]{4,}", _fold(s))}


def leaks(originals: list[str], ocr_boxes: list[str], kept: set[str]) -> list[str]:
    box_digits = ["".join(c for c in b if c.isdigit()) for b in ocr_boxes]
    text = _fold(" ".join(ocr_boxes))
    toks = _tokens(text)
    allowed = {_fold(k) for k in kept} | SYNTH
    found = []
    for o in originals:
        if DATE_RE.fullmatch(o.strip()):
            continue  # a date alone does not identify anyone
        d = "".join(c for c in o if c.isdigit())
        if len(d) >= 8 and any(d in bd for bd in box_digits):
            found.append(f"digits:{o}")
            continue
        f = _fold(o).strip()
        if len(f) >= 5 and not re.search(r"\d", f) and f in text and not _tokens(f) <= allowed:
            found.append(f"string:{o}")
            continue
        hit = (_tokens(o) - allowed) & toks
        if hit:
            found.append(f"token:{sorted(hit)}")
    return found


def band_survivors(tokens: list[str], boxes, rects, kept: set[str] = frozenset()) -> list[str]:
    """Original tokens from inside a wipe band that reappear inside that band."""
    inside = " ".join(t for t, x0, y0, x1, y1 in boxes
                      if any(r[0] <= (x0 + x1) / 2 <= r[2] and r[1] <= (y0 + y1) / 2 <= r[3] for r in rects))
    found = set(re.findall(r"[A-Z0-9]{4,}", _fold(inside)))
    skip = SYNTH | {_fold(k) for k in kept}
    return [t for t in tokens if _fold(t) in found and _fold(t) not in skip
            and not re.fullmatch(r"(19|20)\d{2}", t)]


def run(pseudo_dir: str = "data/pseudo", originals: str = "private/originals.jsonl",
        report: str = "private/leak_report.jsonl") -> tuple[int, int]:
    from ocrmac import ocrmac
    from PIL import Image

    n = bad = 0
    with open(report, "w") as fr:
        for row in map(json.loads, open(originals)):
            img = Image.open(Path(pseudo_dir) / "img" / f"{row['id']}.png")
            raw = ocrmac.OCR(img, language_preference=["pt-BR"], recognition_level="accurate").recognize()
            boxes = [b[0] for b in raw]
            found = leaks(row["originals"], boxes, set(row.get("kept", [])))
            pos = [(t, x * 595, (1 - y - h) * 842, (x + w) * 595, (1 - y) * 842) for t, _, (x, y, w, h) in raw]
            found += [f"band:{t}" for t in band_survivors(row.get("band_tokens", []), pos, row.get("wipe", []),
                                                                 set(row.get("kept", [])))]
            n += 1
            if found:
                bad += 1
                fr.write(json.dumps({"id": row["id"], "leaks": found}, ensure_ascii=False) + "\n")
    return n, bad
