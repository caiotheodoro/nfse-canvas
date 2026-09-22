from decimal import ROUND_DOWN, Decimal as D

from nfse_canvas.oracle import is_gold
from nfse_canvas.parse.grid import Span
from nfse_canvas.parse.layouts import SP_CORE, parse_sp


def S(text, x0, y0, x1):
    return Span(text, x0, y0, x1, y0 + 10)


def sp_spans(iss="168,34"):
    # Real SP OCR geometry, synthetic identifiers.
    return [
        S("CPF/CNPJ: 11.222.333/0001-81", 12, 111, 154),
        S("Nome/Razão Social: EMPRESA FICTICIA LTDA", 12, 125, 256),
        S("CPF/CNPJ: 529.982.247-25", 11, 213, 154),
        S("Nome/Razão Social: TOMADOR FICTICIO", 11, 199, 286),
        S("VALOR TOTAL DO SERVIÇO = R$ 8.417,39", 171, 593, 424),
        S("Código do Serviço", 5, 638, 78),
        S("06522 - Franquia (\"franchising\").", 7, 650, 158),
        S("Alíquota (%)", 265, 661, 315), S("2,00%", 296, 674, 330),
        S("Valor Total das Deduções (R$)", 5, 663, 127), S("0,00", 103, 677, 128),
        S("Base de Cálculo (R$)", 145, 663, 230), S("8.417,39", 204, 677, 243),
        S("Valor do ISS (R$)", 366, 663, 436), S(iss, 436, 674, 469),
    ]


def test_sp_parse_fields():
    p = parse_sp(sp_spans())
    n = p.note
    assert n.valor_bruto == D("8417.39") and n.base_calculo == D("8417.39")
    assert n.aliquota_iss == D("2.00") and n.valor_iss == D("168.34")
    assert n.prestador_doc == "11222333000181" and n.tomador_doc == "52998224725"
    assert p.meta["municipal_code"] == "06522"
    assert p.pii["prestador_nome"] == "EMPRESA FICTICIA LTDA"


def test_sp_gold_uses_layout_core():
    assert is_gold(parse_sp(sp_spans()).note, SP_CORE, ROUND_DOWN)
    assert not is_gold(parse_sp(sp_spans("168,35")).note, SP_CORE, ROUND_DOWN)
