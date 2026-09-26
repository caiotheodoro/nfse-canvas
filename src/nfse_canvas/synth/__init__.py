"""Seeded synthetic NFS-e: true facts, optional known violations, "as printed" fields.

Keyless and public: no real data or local secrets are involved. Each injected
rule is realised so that it breaks exactly that oracle rule (dependent printed
fields are recomputed from the printed, not the true, values).
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from nfse_canvas.oracle import FEDERAL, Item, Note, money, pct

INJECTABLE = frozenset({f"ret_{t}" for t in FEDERAL} | {
    "iss", "base_calculo", "valor_liquido", "items_sum", "item_total", "prestador_doc", "tomador_doc"})

SERVICES = ["CONSULTA MEDICA", "EXAME LABORATORIAL", "MANUTENCAO DE SOFTWARE", "LICENCA DE USO",
            "CONSULTORIA TRIBUTARIA", "LIMPEZA PREDIAL", "TREINAMENTO", "FRANQUIA"]


@dataclass(frozen=True)
class Synth:
    note: Note
    injected: frozenset[str]
    descriptions: tuple[str, ...]


def _dv(nums: list[int], weights: list[int]) -> int:
    r = sum(n * w for n, w in zip(nums, weights)) % 11
    return 0 if r < 2 else 11 - r


def _doc(rng: random.Random, cnpj: bool) -> str:
    if cnpj:
        base = [rng.randrange(10) for _ in range(8)] + [0, 0, 0, 1]
        w = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
        d1 = _dv(base, w)
        return "".join(map(str, base + [d1, _dv(base + [d1], [6] + w)]))
    base = [rng.randrange(1, 10)] + [rng.randrange(10) for _ in range(8)]
    d1 = _dv(base, list(range(10, 1, -1)))
    return "".join(map(str, base + [d1, _dv(base + [d1], list(range(11, 1, -1)))]))


def _break_dv(doc: str) -> str:
    return doc[:-1] + str((int(doc[-1]) + 1) % 10)


def _delta(rng: random.Random) -> Decimal:
    return Decimal(rng.choice([1, 1, 2, 5, 10, 100, 250])) / 100 * rng.choice([-1, 1])


def generate(seed: int, inject: bool = False, rounding: str = ROUND_HALF_UP,
             injectable: frozenset[str] = INJECTABLE) -> Synth:
    rng = random.Random(seed)
    n_items = rng.choice([1, 1, 1, 2, 3])
    items, descs = [], []
    for _ in range(n_items):
        qtde = Decimal(rng.choice([1, 1, 1, 2, 3, 10]))
        unit = Decimal(rng.randrange(1500, 900000)) / 100
        items.append(Item(qtde=qtde, vl_unitario=unit, total=money(qtde * unit)))
        descs.append(rng.choice(SERVICES))
    bruto = sum((i.total for i in items), Decimal(0))
    deducoes = rng.choice([Decimal(0)] * 4 + [money(bruto * Decimal("0.05"))])
    desc_incond = Decimal(0)
    desc_cond = Decimal(0)
    base = bruto - deducoes - desc_incond
    aliquota = Decimal(rng.choice(["2.00", "2.50", "3.00", "5.00"]))
    simples = rng.random() < 0.3
    rates = {t: Decimal(0) for t in FEDERAL} if simples else {
        "pis": Decimal("0.65"), "cofins": Decimal("3.00"), "csll": Decimal("1.00"),
        "ir": Decimal(rng.choice(["1.00", "1.50"])), "inss": Decimal(rng.choice(["0.00", "11.00"]))}
    iss_retido = rng.random() < 0.3
    prestador, tomador = _doc(rng, True), _doc(rng, rng.random() < 0.5)

    injected: set[str] = set()
    if inject:
        injected = set(rng.sample(sorted(injectable), rng.choice([1, 1, 2])))

    retencoes = {t: pct(bruto, r, rounding) for t, r in rates.items()}
    for t in FEDERAL:
        if f"ret_{t}" in injected:
            retencoes[t] += _delta(rng) if retencoes[t] > Decimal("5") else Decimal("0.01")
    p_base = base + (_delta(rng) if "base_calculo" in injected else 0)
    p_iss = pct(p_base, aliquota, rounding) + (_delta(rng) if "iss" in injected else 0)
    if "items_sum" in injected:
        d = abs(_delta(rng))
        i0 = items[0]
        unit = i0.vl_unitario + d / i0.qtde if i0.qtde == 1 else i0.vl_unitario + d
        items[0] = Item(qtde=i0.qtde, vl_unitario=unit, total=money(i0.qtde * unit))
    if "item_total" in injected:
        i0 = items[0]
        items[0] = Item(qtde=i0.qtde, vl_unitario=i0.vl_unitario + Decimal("0.37"), total=i0.total)
    if "prestador_doc" in injected:
        prestador = _break_dv(prestador)
    if "tomador_doc" in injected:
        tomador = _break_dv(tomador)
    liquido = (bruto - sum(retencoes.values(), Decimal(0)) - (p_iss if iss_retido else 0)
               - desc_cond - desc_incond)
    liquido = money(liquido) + (_delta(rng) if "valor_liquido" in injected else 0)

    note = Note(
        prestador_doc=prestador, tomador_doc=tomador, valor_bruto=bruto, deducoes=deducoes,
        desconto_incondicionado=desc_incond, desconto_condicionado=desc_cond, base_calculo=p_base,
        aliquota_iss=aliquota, valor_iss=p_iss, iss_retido=iss_retido, rates=rates,
        retencoes=retencoes, outras_retencoes=Decimal(0), valor_liquido=liquido, items=items)
    return Synth(note=note, injected=frozenset(injected), descriptions=tuple(descs))


def _brl(x: Decimal) -> str:
    s = f"{x:,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def _fmt_doc(d: str) -> str:
    if len(d) == 11:
        return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"


def render(s: Synth):
    """A generic NFS-e-like page at 150 dpi (A4). Deliberately not any real municipality's layout."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (1240, 1754), "white")
    d = ImageDraw.Draw(img)
    try:
        f = lambda size: ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", size)
        big, lab, val = f(34), f(20), f(24)
    except OSError:
        big = lab = val = ImageFont.load_default()
    n = s.note
    d.text((60, 50), "NOTA FISCAL DE SERVIÇOS ELETRÔNICA - NFS-e (SINTÉTICA)", font=big, fill="black")
    y = 130

    def field(x, y, label, value):
        d.text((x, y), label, font=lab, fill="black")
        d.text((x, y + 26), value, font=val, fill="black")

    d.rectangle([40, y - 10, 1200, y + 150], outline="black")
    field(60, y, "PRESTADOR CNPJ/CPF:", _fmt_doc(n.prestador_doc))
    field(640, y, "TOMADOR CNPJ/CPF:", _fmt_doc(n.tomador_doc))
    y += 200
    d.text((60, y), "Descrição   Qtde   Vl. Unitário   Total", font=lab, fill="black")
    for i, (it, desc) in enumerate(zip(n.items, s.descriptions)):
        yy = y + 34 + i * 34
        d.text((60, yy), desc, font=val, fill="black")
        d.text((560, yy), f"{it.qtde}", font=val, fill="black")
        d.text((700, yy), _brl(it.vl_unitario), font=val, fill="black")
        d.text((980, yy), _brl(it.total), font=val, fill="black")
    y += 260
    d.rectangle([40, y - 10, 1200, y + 400], outline="black")
    field(60, y, "VALOR BRUTO:", _brl(n.valor_bruto))
    field(420, y, "DEDUÇÕES:", _brl(n.deducoes))
    field(780, y, "BASE DE CÁLCULO:", _brl(n.base_calculo))
    y += 90
    field(60, y, "ALÍQUOTA ISS:", f"{n.aliquota_iss}%".replace(".", ","))
    field(420, y, "VALOR DO ISS:", _brl(n.valor_iss))
    field(780, y, "ISS RETIDO:", "SIM" if n.iss_retido else "NÃO")
    y += 90
    for j, t in enumerate(FEDERAL):
        field(60 + j * 225, y, f"{t.upper()} {str(n.rates[t]).replace('.', ',')}%", _brl(n.retencoes[t]))
    y += 90
    field(60, y, "OUTRAS RETENÇÕES:", _brl(n.outras_retencoes))
    field(640, y, "VALOR LÍQUIDO:", _brl(n.valor_liquido))
    return img
