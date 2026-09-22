"""Per-layout parsers: positioned spans -> Parsed(note, meta, pii)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from nfse_canvas.oracle import FEDERAL, Item, Note
from nfse_canvas.parse.grid import Span, rows_between, value_of

NUM_RE = re.compile(r"-?\d{1,3}(?:\.\d{3})*,\d+|-?\d+,\d+|-?\d+")


@dataclass
class Parsed:
    note: Note
    meta: dict[str, str | None] = field(default_factory=dict)
    pii: dict[str, str | None] = field(default_factory=dict)


def brl(s: str | None) -> Decimal | None:
    if not s:
        return None
    m = NUM_RE.search(s.replace("R$", ""))
    if not m:
        return None
    try:
        return Decimal(m.group(0).replace(".", "").replace(",", "."))
    except InvalidOperation:
        return None


def rate(s: str | None) -> Decimal | None:
    if not s or "%" not in s:
        return None
    return brl(s.split(":")[-1])


def digits(s: str | None) -> str | None:
    d = "".join(c for c in s or "" if c.isdigit())
    return d or None


def _items(spans: list[Span], start: str, end: str) -> list[Item]:
    out = []
    for row in rows_between(spans, start, end):
        nums = [brl(s.text) for s in row if NUM_RE.fullmatch(s.text.strip())]
        if len(nums) >= 3:
            out.append(Item(qtde=nums[-3], vl_unitario=nums[-2], total=nums[-1]))
    return out


def parse_bc(spans: list[Span]) -> Parsed:
    """Balneario Camboriu municipal layout (text layer)."""
    v = lambda rx, d="below", nth=0: value_of(spans, rx, d, nth)
    recolh = v(r"^Recolhimento:", "right")
    lc = next((m.group(1) for s in spans if (m := re.match(r"^(\d{1,2}\.\d{2})\s*-\s", s.text.strip()))), None)
    note = Note(
        prestador_doc=digits(v(r"^CNPJ/CPF:", "right", 0)),
        tomador_doc=digits(v(r"^CNPJ/CPF:", "right", 1)),
        valor_bruto=brl(v(r"^VALOR BRUTO DA NOTA", "right")),
        deducoes=brl(v(r"^Valor Total das Dedu")),
        desconto_incondicionado=brl(v(r"^Desconto Incondicionado:")),
        desconto_condicionado=brl(v(r"^Desconto Condicionado:")),
        base_calculo=brl(v(r"^Base de C[aá]lculo:")),
        aliquota_iss=rate(v(r"^Al[ií]quota:")),
        valor_iss=brl(v(r"^Valor do ISS:")),
        iss_retido=None if recolh is None else not recolh.lower().startswith("sem"),
        rates={t: rate(v(rf"^{t}:", "self")) for t in FEDERAL},
        retencoes={t: brl(v(rf"^{t}:")) for t in FEDERAL},
        outras_retencoes=brl(v(r"^Outras Reten")),
        valor_liquido=brl(v(r"^VALOR L[IÍ]QUIDO DA NOTA", "right")),
        items=_items(spans, r"^Item$", r"^Valor Tribut[aá]vel:"),
    )
    note = _drop_none_taxes(note)
    return Parsed(
        note=note,
        meta={"lc116": lc, "cnae": v(r"^CNAE:", "right"), "municipio": "BALNEARIO CAMBORIU"},
        pii={"prestador_nome": v(r"^Nome/Raz", "right", 0), "tomador_nome": v(r"^Nome/Raz", "right", 1)},
    )


def _drop_none_taxes(n: Note) -> Note:
    from dataclasses import replace

    return replace(n, rates={k: x for k, x in n.rates.items() if x is not None},
                   retencoes={k: x for k, x in n.retencoes.items() if x is not None})
