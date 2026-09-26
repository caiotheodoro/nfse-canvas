"""Four synthetic layout families modelled on the *structure* of real municipal NFS-e forms.

No logos, coats of arms, or real identifiers: every page carries a SINTÉTICA watermark,
parties and documents are generated, and any match with a real CPF/CNPJ is coincidental.
Each family declares which fields it prints (`visible`) and which oracle rules can be
checked from them (`injectable`), plus its ISS rounding (sp_like truncates, as São Paulo does).
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Callable

from nfse_canvas.oracle import FEDERAL, Note
from nfse_canvas.synth import Synth, generate

WATERMARK = "SINTÉTICA — SEM VALOR FISCAL"
FIRST = ["ANA", "BRUNO", "CARLA", "DIEGO", "ELISA", "FABIO", "GABRIELA", "HUGO", "IARA", "JOAO"]
LAST = ["ALVES", "BARROS", "CASTRO", "DIAS", "FARIAS", "GOMES", "LIMA", "MOURA", "NUNES", "PIRES"]
COMPANY = ["SERVICOS", "CONSULTORIA", "TECNOLOGIA", "CLINICA", "LOGISTICA", "MANUTENCAO"]
STREETS = ["RUA DAS ACACIAS", "AV. CENTRAL", "RUA DO COMERCIO", "AV. BEIRA MAR", "RUA SETE"]


@dataclass(frozen=True)
class Record:
    note: Note
    injected: frozenset[str]
    family: str
    seed: int
    descriptions: tuple[str, ...]
    parties: dict = field(default_factory=dict)
    number: int = 0
    date: str = ""


@dataclass(frozen=True)
class Family:
    rounding: str
    visible: tuple[str, ...]
    injectable: frozenset[str]
    scan: bool
    render: Callable


# ---------- helpers ----------

FONT = __import__("pathlib").Path(__file__).with_name("fonts") / "DejaVuSans.ttf"


def _font(size: int):
    from PIL import ImageFont

    # Shipped font (license in fonts/LICENSE_DEJAVU): identical pixels on every machine, with pt-BR glyphs.
    return ImageFont.truetype(str(FONT), size)


def brl(x: Decimal | None) -> str:
    if x is None:
        return "-"
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_doc(d: str) -> str:
    if len(d) == 11:
        return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"


def pct(x: Decimal) -> str:
    return f"{x:.2f}".replace(".", ",") + "%"


def _parties(seed: int) -> dict:
    r = random.Random(seed * 7919 + 17)
    person = lambda: f"{r.choice(FIRST)} {r.choice(LAST)} {r.choice(LAST)}"
    company = lambda: f"{r.choice(LAST)} {r.choice(COMPANY)} LTDA"
    addr = lambda: f"{r.choice(STREETS)}, {r.randrange(10, 2000)}"
    return {"prestador_nome": company(), "prestador_end": addr(),
            "tomador_nome": person() if r.random() < 0.5 else company(), "tomador_end": addr()}


def _canvas():
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (1240, 1754), "white")
    return img, ImageDraw.Draw(img)


def _watermark(img):
    from PIL import Image, ImageDraw

    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text((170, 820), WATERMARK, font=_font(60), fill=(150, 150, 150, 70))
    layer = layer.rotate(30, center=(620, 877))
    img.paste(layer, (0, 0), layer)
    return img


def _scan(img, seed: int):
    """Scan/print artefacts for image-only families: tilt, blur, JPEG, ~120 dpi."""
    import io

    from PIL import Image, ImageFilter

    r = random.Random(seed * 104729 + 3)
    img = img.rotate(r.uniform(-0.6, 0.6), fillcolor="white", resample=Image.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(r.uniform(0.3, 0.8)))
    img = img.resize((1016, 1437), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=r.randrange(60, 85))
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def _box(d, xy, title=None, f=None):
    d.rectangle(xy, outline="black", width=2)
    if title:
        d.text((xy[0] + 8, xy[1] + 4), title, font=f or _font(20), fill="black")


def _kv_below(d, x, y, label, value, lf=18, vf=22):
    d.text((x, y), label, font=_font(lf), fill="black")
    d.text((x, y + lf + 6), value, font=_font(vf), fill="black")


def _items_total(n: Note) -> Decimal:
    return sum((i.total for i in n.items), Decimal(0))


# ---------- families ----------

def _render_bc(rec: Record):
    img, d = _canvas()
    n, p = rec.note, rec.parties
    d.text((60, 40), "PREFEITURA MUNICIPAL (MODELO SINTÉTICO)", font=_font(30), fill="black")
    d.text((60, 80), "NOTA FISCAL DE SERVIÇOS ELETRÔNICA - NFS-E", font=_font(24), fill="black")
    d.text((900, 40), f"Número: {rec.number}", font=_font(22), fill="black")
    d.text((900, 72), f"Emissão: {rec.date}", font=_font(22), fill="black")
    for y0, title, nome, doc, end in ((130, "DADOS DO PRESTADOR", p["prestador_nome"], n.prestador_doc, p["prestador_end"]),
                                      (300, "DADOS DO TOMADOR", p["tomador_nome"], n.tomador_doc, p["tomador_end"])):
        _box(d, (40, y0, 1200, y0 + 150), title)
        d.text((60, y0 + 40), f"Nome/Razão Social: {nome}", font=_font(20), fill="black")
        d.text((60, y0 + 72), f"CNPJ/CPF: {fmt_doc(doc)}", font=_font(20), fill="black")
        d.text((60, y0 + 104), f"Endereço: {end}", font=_font(20), fill="black")
    _box(d, (40, 470, 1200, 760), "DISCRIMINAÇÃO DO SERVIÇO")
    d.text((60, 510), "Item                                   Qtde        Vl. Unitário        Total R$", font=_font(18), fill="black")
    for k, (it, desc) in enumerate(zip(n.items, rec.descriptions)):
        y = 540 + 30 * k
        d.text((60, y), desc, font=_font(20), fill="black")
        d.text((560, y), brl(it.qtde), font=_font(20), fill="black")
        d.text((730, y), brl(it.vl_unitario), font=_font(20), fill="black")
        d.text((1000, y), brl(it.total), font=_font(20), fill="black")
    y = 790
    cells = [("Valor Total das Deduções:", brl(n.deducoes)), ("Desconto Incondicionado:", brl(n.desconto_incondicionado)),
             ("Desconto Condicionado:", brl(n.desconto_condicionado)), ("Base de Cálculo:", brl(n.base_calculo)),
             ("Alíquota:", pct(n.aliquota_iss)), ("Valor do ISS:", brl(n.valor_iss))]
    for k, (lab, val) in enumerate(cells):
        _kv_below(d, 50 + k * 192, y, lab, "R$ " + val if "%" not in val else val, lf=13, vf=20)
    y = 880
    for k, t in enumerate(FEDERAL):
        _kv_below(d, 50 + k * 192, y, f"{t.upper()}: {pct(n.rates[t])}", "R$ " + brl(n.retencoes[t]), lf=13, vf=20)
    _kv_below(d, 50 + 5 * 192, y, "Outras Retenções:", "R$ " + brl(n.outras_retencoes), lf=13, vf=20)
    d.text((60, 980), f"VALOR BRUTO DA NOTA   R$ {brl(n.valor_bruto)}", font=_font(26), fill="black")
    d.text((60, 1030), f"VALOR LÍQUIDO DA NOTA   R$ {brl(n.valor_liquido)}", font=_font(26), fill="black")
    d.text((60, 1100), f"Recolhimento: {'Retido pelo tomador' if n.iss_retido else 'Sem Retenção'}",
           font=_font(20), fill="black")
    return img


def _render_sp(rec: Record):
    img, d = _canvas()
    n, p = rec.note, rec.parties
    d.text((300, 40), "MUNICÍPIO (MODELO SINTÉTICO) - SECRETARIA DA FAZENDA", font=_font(24), fill="black")
    d.text((330, 76), "NOTA FISCAL ELETRÔNICA DE SERVIÇOS - NFS-e", font=_font(26), fill="black")
    d.text((960, 110), f"Nº {rec.number:08d}", font=_font(22), fill="black")
    for y0, title, nome, doc, end in ((140, "PRESTADOR DE SERVIÇOS", p["prestador_nome"], n.prestador_doc, p["prestador_end"]),
                                      (330, "TOMADOR DE SERVIÇOS", p["tomador_nome"], n.tomador_doc, p["tomador_end"])):
        d.text((500, y0), title, font=_font(22), fill="black")
        d.text((40, y0 + 40), f"CPF/CNPJ: {fmt_doc(doc)}", font=_font(20), fill="black")
        d.text((40, y0 + 72), f"Nome/Razão Social: {nome}", font=_font(20), fill="black")
        d.text((40, y0 + 104), f"Endereço: {end}", font=_font(20), fill="black")
    d.text((480, 520), "DISCRIMINAÇÃO DOS SERVIÇOS", font=_font(22), fill="black")
    for k, (it, desc) in enumerate(zip(n.items, rec.descriptions)):
        d.text((40, 560 + 30 * k), f"{desc} QTD: {brl(it.qtde)} Preço: {brl(it.vl_unitario)}", font=_font(20), fill="black")
    d.rectangle((20, 1080, 1220, 1130), outline="black", width=2)
    d.text((330, 1090), f"VALOR TOTAL DO SERVIÇO = R$ {brl(n.valor_bruto)}", font=_font(26), fill="black")
    for k, t in enumerate(("inss", "ir", "csll", "cofins", "pis")):
        lab = {"ir": "IRRF"}.get(t, t.upper())
        _kv_below(d, 40 + k * 240, 1150, f"{lab} (R$)", brl(n.retencoes[t]) if n.retencoes[t] else "-")
    cells = [("Valor Total das Deduções (R$)", brl(n.deducoes)), ("Base de Cálculo (R$)", brl(n.base_calculo)),
             ("Alíquota (%)", pct(n.aliquota_iss)), ("Valor do ISS (R$)", brl(n.valor_iss))]
    for k, (lab, val) in enumerate(cells):
        _kv_below(d, 40 + k * 300, 1240, lab, val)
    return img


def _render_barueri(rec: Record):
    img, d = _canvas()
    n, p = rec.note, rec.parties
    d.text((420, 40), "PREFEITURA (MODELO SINTÉTICO)", font=_font(26), fill="black")
    d.text((60, 110), f"NOTA FISCAL ELETRÔNICA DE SERVIÇOS - NFE      Número {rec.number}      {rec.date}",
           font=_font(20), fill="black")
    _box(d, (40, 150, 1200, 300))
    d.text((60, 160), p["prestador_nome"], font=_font(22), fill="black")
    d.text((60, 196), p["prestador_end"], font=_font(20), fill="black")
    d.text((60, 230), fmt_doc(n.prestador_doc), font=_font(20), fill="black")
    _box(d, (40, 310, 1200, 440))
    d.text((60, 320), p["tomador_nome"], font=_font(22), fill="black")
    d.text((60, 356), p["tomador_end"], font=_font(20), fill="black")
    d.text((60, 390), fmt_doc(n.tomador_doc), font=_font(20), fill="black")
    d.text((60, 460), "Qtde   Descrição do Serviço                    Alíquota    Valor Unitário    Valor Total",
           font=_font(18), fill="black")
    for k, (it, desc) in enumerate(zip(n.items, rec.descriptions)):
        y = 490 + 30 * k
        d.text((60, y), brl(it.qtde), font=_font(20), fill="black")
        d.text((140, y), desc, font=_font(20), fill="black")
        d.text((640, y), pct(n.aliquota_iss), font=_font(20), fill="black")
        d.text((800, y), brl(it.vl_unitario), font=_font(20), fill="black")
        d.text((1030, y), brl(it.total), font=_font(20), fill="black")
    d.text((60, 700), f"VALOR INSS R$ {brl(n.retencoes['inss'])}", font=_font(20), fill="black")
    for k, (lab, t) in enumerate((("IRRF", "ir"), ("PIS/PASEP", "pis"), ("COFINS", "cofins"), ("CSLL", "csll"))):
        _kv_below(d, 60 + k * 220, 800, lab, brl(n.retencoes[t]))
    d.text((520, 900), f"VALOR TOTAL DA NOTA        {brl(n.valor_bruto)}", font=_font(26), fill="black")
    _kv_below(d, 60, 960, "Valor da Fatura R$", "R$ " + brl(n.valor_liquido))
    return img


def _render_osasco(rec: Record):
    img, d = _canvas()
    n, p = rec.note, rec.parties
    d.text((330, 40), "Prefeitura (modelo sintético) - Secretaria de Finanças", font=_font(24), fill="black")
    d.text((300, 90), "Nota Fiscal Eletrônica de Serviços Prestados - NF-e", font=_font(26), fill="black")
    d.text((60, 140), f"Nota No.: {rec.number}      Emissão: {rec.date}", font=_font(20), fill="black")
    for y0, title, nome, doc, end in ((190, "PRESTADOR DE SERVIÇOS", p["prestador_nome"], n.prestador_doc, p["prestador_end"]),
                                      (370, "TOMADOR DO SERVIÇO", p["tomador_nome"], n.tomador_doc, p["tomador_end"])):
        d.text((480, y0), title, font=_font(22), fill="black")
        d.text((60, y0 + 40), f"Razão Social/Nome: {nome}", font=_font(20), fill="black")
        d.text((60, y0 + 72), f"CPF/CNPJ: {fmt_doc(doc)}", font=_font(20), fill="black")
        d.text((60, y0 + 104), f"Endereço: {end}", font=_font(20), fill="black")
    d.text((60, 560), f"ATIVIDADE: {rec.descriptions[0]}", font=_font(20), fill="black")
    d.text((60, 620), "DESCRIÇÃO DOS SERVIÇOS E OUTRAS INFORMAÇÕES:", font=_font(20), fill="black")
    d.text((60, 1100), "(A)                 C = (A)              (E)              F = (C*E%)", font=_font(18), fill="black")
    cells = [("Valor Serviço", brl(n.valor_bruto)), ("Base de Cálculo", brl(n.base_calculo)),
             ("Aliq. (%):", brl(n.aliquota_iss)), ("Valor ISS", brl(n.valor_iss))]
    for k, (lab, val) in enumerate(cells):
        _kv_below(d, 60 + k * 280, 1130, lab, val)
    d.text((60, 1240), f"IR (R$): {brl(n.retencoes['ir'])}", font=_font(20), fill="black")
    return img


_BASE = ("prestador_doc", "tomador_doc", "valor_bruto")
FAMILIES: dict[str, Family] = {
    "bc_like": Family(ROUND_HALF_UP, _BASE + (
        "itens_total", "deducoes", "desconto_incondicionado", "desconto_condicionado", "base_calculo",
        "aliquota_iss", "valor_iss", "iss_retido", *[f"rate_{t}" for t in FEDERAL],
        *[f"ret_{t}" for t in FEDERAL], "outras_retencoes", "valor_liquido"),
        frozenset({f"ret_{t}" for t in FEDERAL} | {"iss", "base_calculo", "valor_liquido", "items_sum",
                                                    "item_total", "prestador_doc", "tomador_doc"}),
        scan=False, render=_render_bc),
    "sp_like": Family(ROUND_DOWN, _BASE + ("deducoes", "base_calculo", "aliquota_iss", "valor_iss"),
                      frozenset({"iss", "base_calculo", "prestador_doc", "tomador_doc"}),
                      scan=True, render=_render_sp),
    "barueri_like": Family(ROUND_HALF_UP, _BASE + ("itens_total", "ret_ir", "ret_pis", "ret_cofins",
                                                   "ret_csll", "ret_inss", "valor_liquido"),
                           frozenset({"items_sum", "item_total", "prestador_doc", "tomador_doc"}),
                           scan=False, render=_render_barueri),
    "osasco_like": Family(ROUND_HALF_UP, _BASE + ("base_calculo", "aliquota_iss", "valor_iss", "ret_ir"),
                          frozenset({"iss", "prestador_doc", "tomador_doc"}),
                          scan=True, render=_render_osasco),
}


def make_record(seed: int, family: str, inject: bool = False) -> Record:
    fam = FAMILIES[family]
    s: Synth = generate(seed=seed, inject=inject, rounding=fam.rounding, injectable=fam.injectable)
    r = random.Random(seed * 31 + 7)
    date = f"{r.randrange(1, 29):02d}/{r.randrange(1, 13):02d}/{r.choice([2023, 2024, 2025])}"
    return Record(note=s.note, injected=s.injected, family=family, seed=seed, descriptions=s.descriptions,
                  parties=_parties(seed), number=r.randrange(1, 99_999), date=date)


def render_family(rec: Record):
    fam = FAMILIES[rec.family]
    img = _watermark(fam.render(rec))
    return _scan(img, rec.seed) if fam.scan else img
