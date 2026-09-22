"""Deterministic NFS-e oracle: recompute the internal constraints a note must satisfy.

No model, no judge. A rule whose inputs are missing (None) is not scored.
Rule numbering follows docs/PREREG.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
FEDERAL = ("pis", "cofins", "inss", "ir", "csll")


@dataclass(frozen=True)
class Item:
    qtde: Decimal
    vl_unitario: Decimal
    total: Decimal


@dataclass(frozen=True)
class Note:
    prestador_doc: str | None = None
    tomador_doc: str | None = None
    valor_bruto: Decimal | None = None
    deducoes: Decimal | None = None
    desconto_incondicionado: Decimal | None = None
    desconto_condicionado: Decimal | None = None
    base_calculo: Decimal | None = None
    aliquota_iss: Decimal | None = None  # percent, e.g. 2.0000
    valor_iss: Decimal | None = None
    iss_retido: bool | None = None
    rates: dict[str, Decimal] = field(default_factory=dict)  # percent
    retencoes: dict[str, Decimal] = field(default_factory=dict)
    outras_retencoes: Decimal | None = None
    valor_liquido: Decimal | None = None
    items: list[Item] = field(default_factory=list)


@dataclass(frozen=True)
class Violation:
    rule: str
    expected: object
    got: object


def money(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def pct(base: Decimal, rate: Decimal) -> Decimal:
    return money(base * rate / 100)


def _digits(doc: str) -> list[int] | None:
    ds = [int(c) for c in doc if c.isdigit()]
    return ds or None


def _dv(nums: list[int], weights: list[int]) -> int:
    r = sum(n * w for n, w in zip(nums, weights)) % 11
    return 0 if r < 2 else 11 - r


def valid_cpf(doc: str) -> bool:
    d = _digits(doc)
    if not d or len(d) != 11 or len(set(d)) == 1:
        return False
    d1 = _dv(d[:9], list(range(10, 1, -1)))
    d2 = _dv(d[:9] + [d1], list(range(11, 1, -1)))
    return d[9:] == [d1, d2]


def valid_cnpj(doc: str) -> bool:
    d = _digits(doc)
    if not d or len(d) != 14 or len(set(d)) == 1:
        return False
    w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    d1 = _dv(d[:12], w1)
    d2 = _dv(d[:12] + [d1], [6] + w1)
    return d[12:] == [d1, d2]


def valid_doc(doc: str) -> bool:
    n = len(_digits(doc) or [])
    return valid_cpf(doc) if n == 11 else valid_cnpj(doc) if n == 14 else False


def _eq(out: list[Violation], rule: str, expected: Decimal | None, got: Decimal | None) -> None:
    if expected is not None and got is not None and expected != got:
        out.append(Violation(rule, expected, got))


def _all(*xs: object) -> bool:
    return all(x is not None for x in xs)


def check(n: Note) -> list[Violation]:
    out: list[Violation] = []

    # 1. federal withholdings = base x rate
    if n.valor_bruto is not None:
        for tax in FEDERAL:
            if tax in n.rates and tax in n.retencoes:
                _eq(out, f"ret_{tax}", pct(n.valor_bruto, n.rates[tax]), n.retencoes[tax])

    # 2. ISS = base_calculo x aliquota
    if _all(n.base_calculo, n.aliquota_iss):
        _eq(out, "iss", pct(n.base_calculo, n.aliquota_iss), n.valor_iss)

    # 3. base_calculo = bruto - deducoes - desconto incondicionado
    if _all(n.valor_bruto, n.deducoes, n.desconto_incondicionado):
        _eq(out, "base_calculo",
            n.valor_bruto - n.deducoes - n.desconto_incondicionado, n.base_calculo)

    # 4. liquido = bruto - withholdings - descontos - ISS if retained
    if (_all(n.valor_bruto, n.outras_retencoes, n.desconto_condicionado,
             n.desconto_incondicionado, n.iss_retido)
            and all(t in n.retencoes for t in FEDERAL)):
        iss = n.valor_iss if n.iss_retido else Decimal(0)
        if iss is not None:
            expected = (n.valor_bruto - sum(n.retencoes[t] for t in FEDERAL)
                        - n.outras_retencoes - iss
                        - n.desconto_condicionado - n.desconto_incondicionado)
            _eq(out, "valor_liquido", money(expected), n.valor_liquido)

    # 5. items
    for i, it in enumerate(n.items):
        _eq(out, "item_total", money(it.qtde * it.vl_unitario), it.total)
    if n.items and n.valor_bruto is not None:
        _eq(out, "items_sum", sum((it.total for it in n.items), Decimal(0)), n.valor_bruto)

    # 6. document check digits
    for role in ("prestador_doc", "tomador_doc"):
        doc = getattr(n, role)
        if doc and not valid_doc(doc):
            out.append(Violation(role, "valid DV", doc))

    return out
