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


SP_CORE = frozenset({"iss", "base_calculo", "prestador_doc"})


def _after_colon(s: str | None) -> str | None:
    if not s or ":" not in s:
        return None
    rest = s.split(":", 1)[1].strip()
    return rest if rest and set(rest) - set("-* ") else None


def parse_sp(spans: list[Span]) -> Parsed:
    """Sao Paulo NFS-e (image-only, OCR spans). No federal rates, no valor liquido."""
    v = lambda rx, d="below", nth=0: value_of(spans, rx, d, nth)
    total = v(r"^VALOR TOTAL D[OA]S? SERVI", "self")
    code = next((m.group(1) for s in spans if (m := re.match(r"^(\d{5})\s*-\s", s.text.strip()))), None)
    note = Note(
        prestador_doc=digits(_after_colon(v(r"^CPF/CNPJ:", "self", 0))),
        tomador_doc=digits(_after_colon(v(r"^CPF/CNPJ:", "self", 1))),
        valor_bruto=brl(total.split("R$")[-1]) if total else None,
        deducoes=brl(v(r"^Valor Total das Dedu")),
        desconto_incondicionado=Decimal("0"),  # not printed on this layout
        base_calculo=brl(v(r"^Base de C[aá]lculo")),
        aliquota_iss=rate(v(r"^Al[ií]quota")),
        valor_iss=brl(v(r"^Valor do ISS")),
    )
    return Parsed(
        note=note,
        meta={"municipal_code": code, "municipio": "SAO PAULO"},
        pii={"prestador_nome": _after_colon(v(r"^Nome/Raz", "self", 0)),
             "tomador_nome": _after_colon(v(r"^Nome/Raz", "self", 1))},
    )


DOC_RE = re.compile(r"\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}|\d{3}\.\d{3}\.\d{3}-\d{2}")


def docs_in_order(spans: list[Span]) -> list[str]:
    """CPF/CNPJ strings top-down; first is prestador, second tomador on these layouts."""
    found = []
    for s in sorted(spans, key=lambda s: (s.y0, s.x0)):
        found += [digits(m) for m in DOC_RE.findall(s.text)]
    return [d for d in found if d]


BARUERI_CORE = frozenset({"valor_liquido", "items_sum", "prestador_doc"})


def parse_barueri(spans: list[Span]) -> Parsed:
    """Barueri NFS-e (text layer). No printed rates; INSS only in free text."""
    v = lambda rx, d="below", nth=0: value_of(spans, rx, d, nth)
    docs = docs_in_order(spans)
    inss = next((brl(m.group(1)) for s in spans
                 if (m := re.search(r"VALOR INSS R\$\s*([\d.,]+)", s.text, re.I))), Decimal("0"))
    items = []
    for row in rows_between(spans, r"^C[oó]digo Servi", r"^VALORES DE REPASSE"):
        nums = [brl(s.text) for s in row if NUM_RE.fullmatch(s.text.strip())]
        if len(nums) >= 4:
            items.append(Item(qtde=nums[0], vl_unitario=nums[-2], total=nums[-1]))
    note = Note(
        prestador_doc=docs[0] if docs else None,
        tomador_doc=docs[1] if len(docs) > 1 else None,
        valor_bruto=brl(v(r"^VALOR TOTAL DA NOTA", "right")),
        desconto_condicionado=Decimal("0"),
        desconto_incondicionado=Decimal("0"),
        iss_retido=False,
        retencoes={k: x for k, x in {
            "ir": brl(v(r"^IRRF$")), "pis": brl(v(r"^PIS/PASEP$")), "cofins": brl(v(r"^COFINS$")),
            "csll": brl(v(r"^CSLL$")), "inss": inss}.items() if x is not None},
        outras_retencoes=Decimal("0"),
        valor_liquido=brl(v(r"^Valor da Fatura")),
        items=items,
    )
    return Parsed(note=note, meta={"municipio": "BARUERI"}, pii={})


OSASCO_CORE = frozenset({"iss", "base_calculo", "prestador_doc"})


def parse_osasco(spans: list[Span]) -> Parsed:
    """Osasco NFS-e (image-only, OCR spans)."""
    v = lambda rx, d="below", nth=0: value_of(spans, rx, d, nth)
    docs = docs_in_order(spans)
    lc = next((m.group(1) for s in spans
               if (m := re.search(r"ATIVIDADE:\s*(\d{1,2}\.\d{2})", s.text))), None)
    note = Note(
        prestador_doc=docs[0] if docs else None,
        tomador_doc=docs[1] if len(docs) > 1 else None,
        valor_bruto=brl(v(r"^Valor Servi")),
        deducoes=Decimal("0"),
        desconto_incondicionado=Decimal("0"),
        base_calculo=brl(v(r"^Base de C[aá]lculo")),
        aliquota_iss=brl(v(r"^Al[ií]?[aq][.\s]")),
        valor_iss=brl(v(r"^Valor ISS")),
    )
    return Parsed(note=note, meta={"lc116": lc, "municipio": "OSASCO"}, pii={})
