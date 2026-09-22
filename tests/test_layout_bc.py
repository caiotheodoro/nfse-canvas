from decimal import Decimal as D

from nfse_canvas.oracle import check
from nfse_canvas.parse.grid import Span
from nfse_canvas.parse.layouts import parse_bc, brl, rate


def S(text, x0, y0, x1, bold=False):
    return Span(text, x0, y0, x1, y0 + 7, bold)


def bc_spans(liquido="R$ 215,85"):
    # Real BC geometry, synthetic identifiers.
    return [
        S("CNPJ/CPF:", 106, 89, 142), S("11.222.333/0001-81", 150, 89, 220, True),
        S("Nome/Razão Social:", 106, 74, 170), S("CLINICA FICTICIA LTDA", 175, 74, 300, True),
        S("Nome/Razão Social:", 58, 138, 121), S("FULANO DE TAL", 125, 138, 200, True),
        S("CNPJ/CPF:", 58, 147, 94), S("529.982.247-25", 100, 147, 160, True),
        S("Item", 58, 360, 70),
        S("CONSULTA", 58, 371, 120), S("Sim", 395, 371, 405), S("1,00", 421, 371, 432),
        S("230,0000", 464, 371, 489), S("230,00", 527, 371, 546),
        S("Valor Tributável:", 74, 572, 125), S("R$ 230,00", 83, 580, 116, True),
        S("VALOR BRUTO DA NOTA", 380, 575, 480), S("R$ 230,00", 507, 575, 544, True),
        S("Valor Total das Deduções:", 58, 591, 141), S("R$ 0,00", 87, 599, 112, True),
        S("Desconto Incondicionado:", 145, 591, 226), S("R$ 0,00", 173, 599, 198, True),
        S("Desconto Condicionado:", 231, 591, 307), S("R$ 0,00", 256, 599, 281, True),
        S("Base de Cálculo:", 327, 591, 380), S("R$ 230,00", 338, 599, 370, True),
        S("Alíquota:", 418, 591, 445), S("2,0000%", 418, 599, 445, True),
        S("Valor do ISS:", 486, 591, 527), S("R$ 4,60", 494, 599, 519, True),
        S("PIS: 0,650%", 78, 611, 117), S("R$ 1,50", 85, 619, 110, True),
        S("COFINS: 3,000%", 158, 611, 212), S("R$ 6,90", 173, 619, 198, True),
        S("INSS: 0,000%", 248, 611, 292), S("R$ 0,00", 257, 619, 282, True),
        S("IR: 1,500%", 336, 611, 370), S("R$ 3,45", 341, 619, 365, True),
        S("CSLL: 1,000%", 408, 611, 453), S("R$ 2,30", 419, 619, 443, True),
        S("Outras Retenções:", 478, 611, 536), S("R$ 0,00", 495, 619, 520, True),
        S("VALOR LÍQUIDO DA NOTA", 380, 633, 480), S(liquido, 505, 633, 542, True),
        S("4.03 - Hospitais, clínicas", 58, 653, 451),
        S("Recolhimento:", 58, 695, 102), S("Sem Retenção", 110, 695, 160, True),
        S("CNAE:", 58, 705, 79), S("8630503", 86, 705, 113, True),
    ]


def test_brl_parses_thousands_and_cents():
    assert brl("R$ 1.234,56") == D("1234.56")
    assert brl("230,0000") == D("230.0000")
    assert brl(None) is None


def test_rate_from_label():
    assert rate("COFINS: 3,000%") == D("3.000")
    assert rate("2,0000%") == D("2.0000")


def test_bc_parse_fields():
    p = parse_bc(bc_spans())
    n = p.note
    assert n.valor_bruto == D("230.00") and n.valor_liquido == D("215.85")
    assert n.rates["cofins"] == D("3.000") and n.retencoes["ir"] == D("3.45")
    assert n.iss_retido is False and n.aliquota_iss == D("2.0000")
    assert n.prestador_doc == "11222333000181" and n.tomador_doc == "52998224725"
    assert len(n.items) == 1 and n.items[0].total == D("230.00")
    assert p.meta["lc116"] == "4.03" and p.meta["cnae"] == "8630503"
    assert p.pii["tomador_nome"] == "FULANO DE TAL"


def test_bc_parse_is_oracle_clean():
    assert check(parse_bc(bc_spans()).note) == []


def test_bc_parse_surfaces_inconsistency():
    assert {v.rule for v in check(parse_bc(bc_spans("R$ 215,80")).note)} == {"valor_liquido"}
