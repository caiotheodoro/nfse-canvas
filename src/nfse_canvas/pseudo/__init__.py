"""Pseudonymization: find PII spans, synthesize replacements, re-render the page.

Nothing produced before this step may leave the machine. Gate G1 (leak test)
re-OCRs every exported image and fails on any surviving original string.
"""
from __future__ import annotations

import hashlib
import hmac
import random
import re
import unicodedata
from dataclasses import dataclass

from nfse_canvas.parse.grid import Span, value_of
from nfse_canvas.profile import _key

DOC_RE = re.compile(r"\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}|\d{3}\.?\d{3}\.?\d{3}-?\d{2}")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"\(?\d{2}\)?\s?\d{4,5}-?\d{4}\b")

# Labels whose value is PII. "right" = value on same line; inline "Label: value" also caught.
PII_LABELS = [
    r"^Nome/Raz", r"^Raz[aã]o Social", r"^Nome Fantasia", r"^Endere[cç]o", r"^Bairro",
    r"^Compl", r"^N[°º]:", r"^E-?mail", r"^Telefone", r"^Fone", r"^CEP",
    r"^Insc(\.|ri[cç][aã]o) (Municipal|Estadual)", r"^Certifica[cç][aã]o",
    r"^C[oó]digo de Verifica", r"^C[oó]digo Autenticidade", r"^Recebi\(emos\) de",
]
# Tokens that are form vocabulary, not personal data.
LABEL_VOCAB = frozenset({
    "NOME", "RAZAO", "SOCIAL", "FANTASIA", "ENDERECO", "BAIRRO", "COMPL", "MAIL", "TELEFONE",
    "FONE", "CNPJ", "INSC", "INSCRICAO", "MUNICIPAL", "ESTADUAL", "MUNICIPIO", "CIDADE",
    "RECEBI", "EMOS", "EMITIDO", "EMITIDA", "SERIE", "LTDA", "CERTIFICACAO", "CODIGO",
    "VERIFICACAO", "AUTENTICIDADE", "TOMADOR", "PRESTADOR", "SERVICO", "SERVICOS", "DADOS",
    "NUMERO", "NOTA", "DATA", "HORA", "EMISSAO", "INTERMEDIARIO", "VENCIMENTO", "VALOR",
    "EXTENSO", "DESCONTO", "OUTRAS", "INFORMACOES", "FATURA", "PAGAMENTO", "FORMA", "TOTAL",
    "FISCAL", "ELETRONICA", "PREFEITURA", "SECRETARIA", "FAZENDA", "FINANCAS", "ESTADO", "PAGINA",
})
CODE_LABELS = [r"^Certifica[cç][aã]o", r"^C[oó]digo de Verifica", r"^C[oó]digo Autenticidade"]


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).upper()


def _rng(tag: str, value: str) -> random.Random:
    digest = hmac.new(_key(), f"{tag}:{value}".encode(), hashlib.sha256).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def _dv(nums: list[int], weights: list[int]) -> int:
    r = sum(n * w for n, w in zip(nums, weights)) % 11
    return 0 if r < 2 else 11 - r


def fake_doc(doc: str) -> str:
    """Deterministic, format-valid synthetic CPF/CNPJ of the same kind."""
    d = "".join(c for c in doc if c.isdigit())
    rng = _rng("doc", d)
    while True:
        if len(d) == 11:
            base = [rng.randrange(10) for _ in range(9)]
            d1 = _dv(base, list(range(10, 1, -1)))
            out = base + [d1, _dv(base + [d1], list(range(11, 1, -1)))]
        else:
            base = [rng.randrange(10) for _ in range(8)] + [0, 0, 0, 1]
            w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
            d1 = _dv(base, w1)
            out = base + [d1, _dv(base + [d1], [6] + w1)]
        s = "".join(map(str, out))
        if s != d and len(set(s)) > 1:
            return s


FIRST = ["ANA", "BRUNO", "CARLA", "DIEGO", "ELISA", "FABIO", "GABRIELA", "HUGO", "IARA", "JOAO"]
LAST = ["ALVES", "BARROS", "CASTRO", "DIAS", "FARIAS", "GOMES", "LIMA", "MOURA", "NUNES", "PIRES"]


def fake_text(original: str) -> str:
    """Same-shape filler: digits stay digits, letters become a synthetic name."""
    rng = _rng("txt", original)
    n_dig = sum(c.isdigit() for c in original)
    if n_dig > len(original) / 2 or (n_dig and " " not in original.strip()):
        return "".join(str(rng.randrange(10)) if c.isdigit()
                       else chr(65 + rng.randrange(26)) if c.isalpha() else c for c in original)
    used = set(re.findall(r"[A-Z]+", _fold(original)))
    first = [w for w in FIRST if w not in used] or ["ANA"]
    last = [w for w in LAST if w not in used] or ["LIMA"]
    words = [rng.choice(first)] + [rng.choice(last) for _ in range(max(1, len(original.split()) - 1))]
    return " ".join(words)[: max(len(original), 8)]


def _is_label_only(s: Span) -> bool:
    t = s.text.strip()
    if t.endswith(":") and ":" not in t[:-1]:
        return True
    if re.search(r"\d|@", t):
        return False
    words = re.findall(r"[A-Z]{4,}", _fold(t))
    return bool(words) and all(w in LABEL_VOCAB for w in words) or (
        len(t) < 30 and t.istitle() and bool(re.fullmatch(r"[A-Za-zÀ-ü/ .()%$-]+", t)))


def pii_spans(spans: list[Span], known: list[str] = (),
              regions: list[tuple[float, float, float, float]] = ()) -> list[tuple[Span, str]]:
    found: dict[int, tuple[Span, str]] = {}

    def add(s: Span | None, cat: str) -> None:
        if s is not None and id(s) not in found:
            found[id(s)] = (s, cat)

    by_text = {}
    for s in spans:
        by_text.setdefault(s.text.strip(), s)
        t = s.text
        if DOC_RE.search(t):
            add(s, "doc")
        elif EMAIL_RE.search(t):
            add(s, "email")
        elif PHONE_RE.search(t):
            add(s, "phone")

    for rx in PII_LABELS:
        for lab in (s for s in spans if re.search(rx, s.text.strip(), re.I)):
            rest = lab.text.split(":", 1)[1].strip() if ":" in lab.text else ""
            if rest:
                add(lab, "inline")
    for rx in PII_LABELS:
        for nth in range(4):
            val = value_of(spans, rx, "right", nth)
            if val is None:
                break
            add(by_text.get(val), "label")
    codes = set()
    for rx in CODE_LABELS:
        for nth in range(4):
            for direction in ("right", "below"):
                val = value_of(spans, rx, direction, nth)
                if val and re.search(r"\d", val) and len(val) >= 5:
                    codes.add(val)
    for s in spans:
        if any(c in s.text for c in codes):
            add(s, "code")

    keys = [_fold(k) for k in known if k and len(k.strip()) >= 5]
    key_tokens = [set(re.findall(r"[A-Z]{4,}", k)) - LABEL_VOCAB for k in keys]
    for s in spans:
        f = _fold(s.text)
        toks = set(re.findall(r"[A-Z]{4,}", f))
        if any(k in f for k in keys) or any(
                (len(kt & toks) >= min(2, len(kt)) or any(len(t) >= 6 for t in kt & toks)) and kt & toks
                for kt in key_tokens):
            add(s, "known")

    for x0, y0, x1, y1 in regions:
        for s in spans:
            cx, cy = (s.x0 + s.x1) / 2, (s.y0 + s.y1) / 2
            if x0 <= cx <= x1 and y0 <= cy <= y1 and not _is_label_only(s):
                add(s, "region")
    return list(found.values())


# Unlabelled PII blocks (points, top-left origin), per layout key.
REGIONS: dict[str, list[tuple[float, float, float, float]]] = {
    "BARUERI|text": [(40, 135, 570, 295)],
}
PAD = 2.0
PAGE_W, PAGE_H = 595.0, 842.0


@dataclass(frozen=True)
class Band:
    """Horizontal band wiped entirely: from below `start` header to above `end` header.

    None start = page top, None end = page bottom. Missing anchors fail closed.
    """
    start: str | None
    end: str | None
    x0: float = 0.0
    x1: float = PAGE_W
    include_start: bool = False  # wipe the anchor's own line too (value sits beside the label)


# Anchored on section headers: positions drift between notes of one layout.
BANDS: dict[str, list[Band]] = {
    "BALNEARIO CAMBORIU|text": [
        Band(r"^DADOS DO PRESTADOR", r"^DADOS DO TOMADOR"),
        Band(r"^DADOS DO TOMADOR", r"^DISCRIMINA"),
        Band(r"^Observa[cç][oõ]es:", r"^Impresso em"),
        Band(r"^Impresso em", None),
    ],
    "SAO PAULO|image": [
        Band(None, r"^PRESTADOR DE SERVI", x0=0, x1=130),
        Band(None, r"^PRESTADOR DE SERVI", x0=430),
        Band(r"^PRESTADOR DE SERVI", r"^TOMADOR DE SERVI"),
        Band(r"^TOMADOR DE SERVI", r"^DISCRIMINA"),
        Band(r"^DISCRIMINA", r"^VALOR TOTAL D"),
        Band(r"^OUTRAS INFORMA", None),
    ],
    "BARUERI|text": [
        Band(r"^C[oó]digo Autenticidade", r"^C[oó]digo Servi"),
        Band(r"^DISCRIMINA", r"^VALORES DE REPASSE"),
        Band(r"^Valor por Extenso", None),
    ],
    "OSASCO|image": [
        Band(None, r"^Nota Fiscal Eletr", x0=400),
        Band(r"^PRESTADOR DE SERVI", r"^TOMADOR DO SERVI"),
        Band(r"^TOMADOR DO SERVI", r"^ATIVIDADE"),
        Band(r"^DESCRI[CÇ][AÃ]O DOS SERVI", r"^Impostos Adicionais|^\(A\)"),
        Band(r"^Verifique a autenticidade", None, include_start=True),
    ],
}


def resolve_bands(spans: list[Span], bands: list[Band]) -> list[tuple[float, float, float, float]] | None:
    ordered = sorted(spans, key=lambda s: (s.y0, s.x0))
    rects = []
    for b in bands:
        top = 0.0
        if b.start is not None:
            st = next((s for s in ordered if re.search(b.start, s.text.strip(), re.I)), None)
            if st is None:
                return None
            top = st.y0 if b.include_start else st.y1
        bottom = PAGE_H
        if b.end is not None:
            en = next((s for s in ordered if s.y0 > top and re.search(b.end, s.text.strip(), re.I)), None)
            if en is None:
                return None
            bottom = en.y0
        rects.append((b.x0, top, b.x1, bottom))
    return rects


def _inside(s: Span, r: tuple[float, float, float, float]) -> bool:
    cx, cy = (s.x0 + s.x1) / 2, (s.y0 + s.y1) / 2
    return r[0] <= cx <= r[2] and r[1] <= cy <= r[3]


KEEP_RE = re.compile(r"(R\$\s*)?-?[\d.]*\d,\d{2}|\d{2}/\d{2}/\d{2,4}(\s+\d{2}:\d{2}(:\d{2})?)?")


def band_hits(spans: list[Span], rects, already: set[int]) -> list[tuple[Span, str]]:
    """Everything inside a wipe band except form labels, bare dates and bare amounts."""
    return [(s, "band") for s in spans
            if id(s) not in already and any(_inside(s, r) for r in rects)
            and not _is_label_only(s) and not KEEP_RE.fullmatch(s.text.strip())]


def is_small_image(bbox) -> bool:
    x0, y0, x1, y1 = bbox
    return (x1 - x0) * (y1 - y0) < 0.2 * PAGE_W * PAGE_H


WORD_RE = re.compile(r"[A-Za-zÀ-ÿ]{4,}")
REGEXES = {"doc": DOC_RE, "email": EMAIL_RE, "phone": PHONE_RE}


def _free_words(text: str) -> list[str]:
    return [w for w in WORD_RE.findall(text) if _fold(w) not in LABEL_VOCAB]


def original_values(s: Span, cat: str) -> list[str]:
    """The PII parts of a flagged span, as the leak test should look for them."""
    if cat == "inline" and ":" in s.text:
        return [s.text.split(":", 1)[1].strip()]
    if cat in REGEXES:
        rest = s.text
        for rx in REGEXES.values():
            rest = rx.sub(" ", rest)
        return [m.group(0) for rx in REGEXES.values() for m in rx.finditer(s.text)] + _free_words(rest)
    return [s.text.strip()]


def _replacement(s: Span, cat: str) -> str:
    t = s.text
    if cat in REGEXES or DOC_RE.search(t):
        t = re.sub(rf"{DOC_RE.pattern}|\d{{4,}}",
                   lambda m: _fmt_doc(fake_doc(m.group(0)), m.group(0)) if DOC_RE.fullmatch(m.group(0))
                   else fake_text(m.group(0)), t)
        t = EMAIL_RE.sub("contato@exemplo.com.br", t)
        t = PHONE_RE.sub(lambda m: fake_text(m.group(0)), t)
        return WORD_RE.sub(lambda m: m.group(0) if _fold(m.group(0)) in LABEL_VOCAB | {"CONTATO", "EXEMPLO"}
                           else fake_text(m.group(0)).split()[0], t)
    if cat == "inline" and ":" in t:
        label, rest = t.split(":", 1)
        return f"{label}: {fake_text(rest.strip())}"
    return fake_text(t)


def _fmt_doc(fake: str, like: str) -> str:
    if not any(c in like for c in "./-"):
        return fake
    if len(fake) == 11:
        return f"{fake[:3]}.{fake[3:6]}.{fake[6:9]}-{fake[9:]}"
    return f"{fake[:2]}.{fake[2:5]}.{fake[5:8]}/{fake[8:12]}-{fake[12:]}"


OCR_PAGE = (595.0, 842.0)  # must match parse.grid.ocr_spans defaults


def image_scale(img_w: int, img_h: int) -> tuple[float, float]:
    """points->pixels for OCR spans; the scan aspect need not match the page's."""
    return img_w / OCR_PAGE[0], img_h / OCR_PAGE[1]


def page_image(pdf_path, has_text: bool):
    """Returns (PIL image, kx, ky) mapping span points to pixels."""
    import io

    import pymupdf
    from PIL import Image

    doc = pymupdf.open(pdf_path)
    page = doc[0]
    if has_text:
        pix = page.get_pixmap(dpi=150)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples), 150 / 72, 150 / 72
    imgs = page.get_images()
    if imgs:
        img = Image.open(io.BytesIO(doc.extract_image(imgs[0][0])["image"])).convert("RGB")
    else:
        pix = page.get_pixmap(dpi=200)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    return (img, *image_scale(img.width, img.height))


def _qr_boxes(img) -> list[tuple[int, int, int, int]]:
    import cv2
    import numpy as np

    arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
    ok, pts = cv2.QRCodeDetector().detectMulti(arr)
    if not ok or pts is None:
        return []
    return [(int(p[:, 0].min()), int(p[:, 1].min()), int(p[:, 0].max()), int(p[:, 1].max())) for p in pts]


def _font(size: int):
    from PIL import ImageFont

    try:
        return ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def _draw_fitted(draw, s: Span, text: str, kx: float, ky: float) -> None:
    size = max(6, int((s.y1 - s.y0) * ky * 0.9))
    width = max((s.x1 - s.x0) * kx * 1.15, 20)
    font = _font(size)
    while size > 6 and draw.textlength(text, font=font) > width:
        size -= 1
        font = _font(size)
    draw.text((s.x0 * kx, s.y0 * ky), text, fill="black", font=font)


def render(pdf_path, has_text: bool, spans: list[Span], hits: list[tuple[Span, str]],
           wipe: list[tuple[float, float, float, float]] = ()):
    import pymupdf
    from PIL import ImageDraw

    img, kx, ky = page_image(pdf_path, has_text)
    draw = ImageDraw.Draw(img)
    boxes = []
    if has_text:  # QR codes / logos; never a full-page background image
        for info in pymupdf.open(pdf_path)[0].get_image_info():
            if is_small_image(info["bbox"]):
                x0, y0, x1, y1 = info["bbox"]
                boxes.append((x0 * kx, y0 * ky, x1 * kx, y1 * ky))
    boxes += _qr_boxes(img)
    for b in boxes:
        draw.rectangle([b[0] - 4, b[1] - 4, b[2] + 4, b[3] + 4], fill="white")
    for x0, y0, x1, y1 in wipe:
        draw.rectangle([x0 * kx, y0 * ky, x1 * kx, y1 * ky], fill="white")
    hit_ids = {id(s) for s, _ in hits}
    for s, cat in hits:
        box = [(s.x0 - PAD) * kx, (s.y0 - PAD) * ky, (s.x1 + PAD) * kx, (s.y1 + PAD) * ky]
        draw.rectangle(box, fill="white")
    for s, cat in hits:
        _draw_fitted(draw, s, _replacement(s, cat), kx, ky)
    for s in spans:  # labels erased by a wipe band are redrawn verbatim
        if id(s) not in hit_ids and any(_inside(s, r) for r in wipe):
            _draw_fitted(draw, s, s.text, kx, ky)
    return img


def export(gold: str = "data/gold.jsonl", pii: str = "private/pii.jsonl",
           root: str = "data/raw/NFS-e", out_dir: str = "data/pseudo",
           originals_out: str = "private/originals.jsonl") -> int:
    """Render pseudonymized images for gold notes; write remapped gold.

    private/originals.jsonl keeps, per exported id, every original string that
    was replaced (input to the leak test). It never leaves the machine.
    """
    import json
    from pathlib import Path

    from nfse_canvas.parse.grid import ocr_spans, pdf_spans

    names = {r["file_id"]: r for r in map(json.loads, open(pii))}
    out = Path(out_dir)
    (out / "img").mkdir(parents=True, exist_ok=True)
    n = skipped = 0
    for old in (out / "img").glob("*.png"):
        old.unlink()
    with open(out / "gold.jsonl", "w") as fg, open(originals_out, "w") as fo:
        for row in map(json.loads, open(gold)):
            if row["status"] != "gold":
                continue
            pdf = Path(root) / row["path"]
            has_text = row["layout"].endswith("|text")
            spans = pdf_spans(pdf) if has_text else ocr_spans(pdf)
            known = [v for k, v in names.get(row["file_id"], {}).items() if k != "file_id" and v]
            hits = pii_spans(spans, known=known, regions=REGIONS.get(row["layout"], []))
            wipe = resolve_bands(spans, BANDS.get(row["layout"], []))
            if wipe is None:  # fail closed: a missing anchor means we cannot vouch for the page
                skipped += 1
                continue
            hits += band_hits(spans, wipe, already={id(s) for s, _ in hits})
            render(pdf, has_text, spans, hits, wipe).save(out / "img" / f"{row['file_id']}.png")
            note = dict(row["note"])
            originals = [v for s, c in hits for v in original_values(s, c)] + known
            for role in ("prestador_doc", "tomador_doc"):
                if note.get(role):
                    originals.append(note[role])
                    note[role] = fake_doc(note[role])
            fg.write(json.dumps({"id": row["file_id"], "layout": row["layout"],
                                 "prestador": row["prestador"], "rounding": row["rounding"],
                                 "meta": {k: v for k, v in row["meta"].items()}, "note": note},
                                ensure_ascii=False) + "\n")
            band_tokens = sorted({t for s, c in hits if c == "band"
                                  for t in re.findall(r"[A-Z0-9]{4,}", _fold(s.text))
                                  if t not in LABEL_VOCAB})
            hit_ids = {id(s) for s, _ in hits}
            kept = sorted({t for s in spans if id(s) not in hit_ids
                           for t in re.findall(r"[A-Z]{4,}", _fold(s.text))})
            fo.write(json.dumps({"id": row["file_id"], "originals": originals, "kept": kept,
                                 "wipe": wipe, "band_tokens": band_tokens},
                                ensure_ascii=False) + "\n")
            n += 1
    print(f"exported {n}, skipped (missing anchor, fail-closed) {skipped}")
    return n
