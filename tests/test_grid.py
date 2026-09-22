from nfse_canvas.parse.grid import Span, value_of, rows_between


def S(text, x0, y0, x1=None, bold=False):
    return Span(text, x0, y0, x1 if x1 is not None else x0 + 5 * len(text), y0 + 7, bold)


# Geometry mirrors the Balneario Camboriu layout; values are synthetic.
SPANS = [
    S("Base de Cálculo:", 327, 591, 380), S("R$ 500,00", 338, 599, 370, bold=True),
    S("Alíquota:", 418, 591, 445), S("3,0000%", 418, 599, 445, bold=True),
    S("Valor do ISS:", 486, 591, 527), S("R$ 15,00", 494, 599, 519, bold=True),
    S("CNPJ/CPF:", 106, 89, 142), S("11.222.333/0001-81", 150, 89, 220, bold=True),
    S("CNPJ/CPF:", 58, 147, 94), S("529.982.247-25", 100, 147, 160, bold=True),
    S("Recolhimento:", 58, 695, 102), S("Sem Retenção", 110, 695, 160, bold=True),
    S("PIS: 0,650%", 78, 611, 117), S("R$ 3,25", 85, 619, 110, bold=True),
    S("Item", 58, 360, 70), S("Tributável", 380, 360, 420),
    S("SERVICO A", 58, 371, 120), S("2,00", 421, 371, 432), S("100,0000", 464, 371, 489),
    S("200,00", 527, 371, 546),
    S("SERVICO B", 58, 381, 120), S("1,00", 421, 381, 432), S("300,0000", 464, 381, 489),
    S("300,00", 527, 381, 546),
    S("Valor Tributável:", 74, 572, 125),
]


def test_value_below_label():
    assert value_of(SPANS, r"^Base de C[aá]lculo:", "below") == "R$ 500,00"


def test_value_below_does_not_steal_neighbour_column():
    assert value_of(SPANS, r"^Al[ií]quota:", "below") == "3,0000%"
    assert value_of(SPANS, r"^Valor do ISS:", "below") == "R$ 15,00"


def test_value_right_of_label():
    assert value_of(SPANS, r"^Recolhimento:", "right") == "Sem Retenção"


def test_nth_occurrence_top_down():
    assert value_of(SPANS, r"^CNPJ/CPF:", "right", nth=0) == "11.222.333/0001-81"
    assert value_of(SPANS, r"^CNPJ/CPF:", "right", nth=1) == "529.982.247-25"


def test_label_with_embedded_rate():
    assert value_of(SPANS, r"^PIS:", "below") == "R$ 3,25"
    assert value_of(SPANS, r"^PIS:", "self") == "PIS: 0,650%"


def test_missing_label_returns_none():
    assert value_of(SPANS, r"^Nope:", "below") is None


def test_rows_between_headers_groups_by_line():
    rows = rows_between(SPANS, r"^Item$", r"^Valor Tribut[aá]vel:")
    assert [[s.text for s in r] for r in rows] == [
        ["SERVICO A", "2,00", "100,0000", "200,00"],
        ["SERVICO B", "1,00", "300,0000", "300,00"],
    ]
