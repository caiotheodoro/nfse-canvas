"""Corpus profiling: one manifest row per PDF, no model, no PII in output.

Identifiers are HMAC'd with a local key (private/hmac.key, gitignored):
a bare SHA of a CPF is brute-forceable (~1e9 space).
"""
from __future__ import annotations

import hashlib
import hmac
import io
import re
import secrets
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path

KEY_PATH = Path("private/hmac.key")
CNPJ_RE = re.compile(r"\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}")
YEAR_RE = re.compile(r"\b\d{2}/\d{2}/(20\d{2})\b")


def _key() -> bytes:
    if not KEY_PATH.exists():
        KEY_PATH.parent.mkdir(parents=True, exist_ok=True)
        KEY_PATH.write_bytes(secrets.token_bytes(32))
    return KEY_PATH.read_bytes()


def doc_hash(doc: str) -> str:
    digits = "".join(c for c in doc if c.isdigit())
    return hmac.new(_key(), digits.encode(), hashlib.sha256).hexdigest()[:12]


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).upper()


def municipio(text: str) -> str | None:
    m = re.search(r"PREFEITURA (?:MUNICIPAL |DO MUNICIPIO )?D[EOA]\s+([A-Z' ]+?)\s*(?:\n|$|-|SECRETARIA)",
                  _fold(text))
    return m.group(1).strip() if m else None


def lc116_item(text: str) -> str | None:
    m = re.search(r"(?m)^\s*(\d{1,2}\.\d{2})\s*-\s", text)
    return m.group(1) if m else None


@dataclass
class Row:
    file_id: str
    n_pages: int
    text_layer: bool
    municipio: str | None
    prestador: str | None
    year: str | None
    lc116: str | None


def page_text(pdf_path: Path, ocr: bool = True) -> tuple[str, bool]:
    import pymupdf

    doc = pymupdf.open(pdf_path)
    text = doc[0].get_text()
    if len(text.strip()) > 50 or not ocr:
        return text, True
    from ocrmac import ocrmac
    from PIL import Image

    imgs = doc[0].get_images()
    if imgs:
        img = Image.open(io.BytesIO(doc.extract_image(imgs[0][0])["image"])).convert("RGB")
    else:
        pix = doc[0].get_pixmap(dpi=200)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    boxes = ocrmac.OCR(img, language_preference=["pt-BR"], recognition_level="accurate").recognize()
    # Vision boxes are (text, conf, (x, y_from_bottom, w, h)); sort top-down, left-right
    boxes.sort(key=lambda b: (-round(b[2][1], 2), b[2][0]))
    return "\n".join(b[0] for b in boxes), False


def profile(pdf_path: Path, ocr: bool = True) -> Row:
    import pymupdf

    text, has_layer = page_text(pdf_path, ocr)
    docs = CNPJ_RE.findall(text)
    year = YEAR_RE.search(text)
    return Row(
        file_id=hashlib.sha256(pdf_path.read_bytes()).hexdigest()[:12],
        n_pages=pymupdf.open(pdf_path).page_count,
        text_layer=has_layer,
        municipio=municipio(text),
        prestador=doc_hash(docs[0]) if docs else None,
        year=year.group(1) if year else None,
        lc116=lc116_item(text),
    )


def main(root: str = "data/raw/NFS-e", out: str = "data/manifest.csv") -> None:
    import csv

    rows = [profile(p) for p in sorted(Path(root).iterdir()) if p.suffix.lower() == ".pdf"]
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(asdict(rows[0])))
        w.writeheader()
        w.writerows(asdict(r) for r in rows)
    print(f"{len(rows)} rows -> {out}")


