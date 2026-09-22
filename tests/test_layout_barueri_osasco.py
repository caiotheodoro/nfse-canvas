from decimal import Decimal as D

from nfse_canvas.oracle import is_gold
from nfse_canvas.parse.grid import Span
from nfse_canvas.parse.layouts import (BARUERI_CORE, OSASCO_CORE, parse_barueri,
                                       parse_osasco)


def S(text, x0, y0, x1, bold=False):
    return Span(text, x0, y0, x1, y0 + 7, bold)


def barueri_spans(fatura="R$ 186,78", inss_text="VALOR INSS R$ 24,36 -VALOR APROX"):
    # Real Barueri geometry, synthetic identifiers.
    return [
        S("11.222.333/0001-81", 184, 177, 255, True),
        S("529.982.247-25", 400, 217, 463, True),
        S("Código Serviço", 357, 302, 389), S("Alíquota", 414, 302, 431),
        S("Valor Unitário", 442, 302, 471), S("Valor Total", 499, 302, 522),
        S("1", 45, 310, 49), S("071304211", 357, 310, 387), S("2,00", 414, 310, 425),
        S("221,43", 442, 310, 460), S("221,43", 499, 310, 517),
        S(inss_text, 45, 365, 306),
        S("VALORES DE REPASSE A TERCEIROS", 45, 539, 156, True),
        S("IRRF", 45, 579, 56), S("PIS/PASEP", 130, 579, 155), S("COFINS", 215, 579, 233),
        S("CSLL", 300, 579, 312),
        S("0,00", 45, 596, 57), S("1,44", 130, 596, 142), S("6,64", 215, 596, 227),
        S("2,21", 300, 596, 312),
        S("VALOR TOTAL DA NOTA", 255, 616, 373, True), S("221,43", 482, 616, 512, True),
        S("Valor da Fatura R$", 130, 635, 170), S(fatura, 130, 643, 158),
    ]


def osasco_spans(iss="80,83"):
    return [
        S("CPF/CNPJ: 11.222.333/0001-81", 63, 167, 235),
        S("CPF/CNPJ: 529.982.247-25", 0, 268, 175),
        S("ATIVIDADE: 10.02 - Agenciamento, corretagem", 0, 330, 547),
        S("Valor Serviço", 5, 657, 81), S("Base de Cálculo", 175, 657, 250),
        S("Aliq. (%):", 357, 657, 406), S("Valor ISS", 442, 657, 492),
        S("4.041,57", 17, 671, 67), S("4.041,57", 190, 671, 235),
        S("2,00", 371, 671, 396), S(iss, 452, 673, 483),
        S("IR (R$): 60,62", 43, 710, 107),
    ]


def test_barueri_fields():
    n = parse_barueri(barueri_spans()).note
    assert n.valor_bruto == D("221.43") and n.valor_liquido == D("186.78")
    assert n.retencoes == {"ir": D("0.00"), "pis": D("1.44"), "cofins": D("6.64"),
                           "csll": D("2.21"), "inss": D("24.36")}
    assert n.items[0].total == D("221.43")
    assert n.prestador_doc == "11222333000181"


def test_barueri_inss_defaults_to_zero_when_not_in_text():
    n = parse_barueri(barueri_spans(fatura="R$ 211,14", inss_text="SEM RETENCAO")).note
    assert n.retencoes["inss"] == D("0") and is_gold(n, BARUERI_CORE)


def test_barueri_gold_and_violation():
    assert is_gold(parse_barueri(barueri_spans()).note, BARUERI_CORE)
    assert not is_gold(parse_barueri(barueri_spans("R$ 186,79")).note, BARUERI_CORE)


def test_osasco_fields_and_gold():
    p = parse_osasco(osasco_spans())
    assert p.note.valor_iss == D("80.83") and p.note.base_calculo == D("4041.57")
    assert p.meta["lc116"] == "10.02"
    assert is_gold(p.note, OSASCO_CORE)
    assert not is_gold(parse_osasco(osasco_spans("80,84")).note, OSASCO_CORE)


def test_osasco_tolerates_ocr_misread_of_aliq_label():
    spans = [s if s.text != "Aliq. (%):" else S("Alia. (%):", 357, 657, 406) for s in osasco_spans()]
    assert parse_osasco(spans).note.aliquota_iss == D("2.00")
