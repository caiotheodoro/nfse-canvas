from nfse_canvas.oracle import valid_cnpj, valid_cpf
from nfse_canvas.parse.grid import Span
from nfse_canvas.pseudo import fake_doc, pii_spans


def S(text, x0, y0, x1, bold=False):
    return Span(text, x0, y0, x1, y0 + 7, bold)


def test_fake_doc_keeps_kind_and_valid_dv():
    cpf, cnpj = fake_doc("52998224725"), fake_doc("11222333000181")
    assert valid_cpf(cpf) and cpf != "52998224725"
    assert valid_cnpj(cnpj) and cnpj != "11222333000181"


def test_fake_doc_is_deterministic():
    assert fake_doc("52998224725") == fake_doc("529.982.247-25")


def test_pii_spans_regex_categories():
    spans = [S("11.222.333/0001-81", 150, 89, 220), S("fiscal@empresa.com.br", 150, 121, 260),
             S("(11) 3498-8402", 300, 121, 360), S("R$ 230,00", 338, 599, 370)]
    cats = {s.text: c for s, c in pii_spans(spans)}
    assert cats == {"11.222.333/0001-81": "doc", "fiscal@empresa.com.br": "email",
                    "(11) 3498-8402": "phone"}


def test_pii_spans_label_driven_right_and_inline():
    spans = [S("Nome/Razão Social:", 106, 74, 170), S("FULANO DE TAL", 175, 74, 300, True),
             S("Endereço: RUA X 12", 12, 138, 200), S("Certificação:", 415, 58, 459),
             S("1546F-53658", 478, 58, 526, True), S("Base de Cálculo:", 327, 591, 380)]
    got = {s.text for s, _ in pii_spans(spans)}
    assert got == {"FULANO DE TAL", "Endereço: RUA X 12", "1546F-53658"}


def test_pii_spans_known_strings_anywhere():
    spans = [S("ATENDIMENTO FULANO DE TAL", 58, 371, 300), S("CONSULTA", 58, 381, 100)]
    got = {s.text for s, _ in pii_spans(spans, known=["FULANO DE TAL"])}
    assert got == {"ATENDIMENTO FULANO DE TAL"}


def test_every_occurrence_of_a_verification_code_is_flagged():
    spans = [S("Certificação:", 415, 58, 459), S("1546F-53658", 478, 58, 526, True),
             S("Certificação", 452, 797, 494), S("1546F-53658", 452, 807, 494),
             S("Número: 1", 457, 787, 489), S("Cod 1546F-53658 repetido", 60, 820, 200)]
    got = [s.text for s, _ in pii_spans(spans)]
    assert got.count("1546F-53658") == 2 and "Cod 1546F-53658 repetido" in got


def test_original_values_strip_inline_label():
    from nfse_canvas.pseudo import original_values
    assert original_values(S("Nome/Razão Social: FULANO", 0, 0, 90), "inline") == ["FULANO"]
    assert original_values(S("FULANO", 0, 0, 90), "label") == ["FULANO"]


def test_doc_span_with_name_scrubs_name_too():
    from nfse_canvas.pseudo import _replacement, original_values
    s = S("MARIA FICTICIA 529.982.247-25", 0, 0, 120)
    out = _replacement(s, "doc")
    assert "FICTICIA" not in out and "MARIA" not in out and "529.982.247-25" not in out
    assert set(original_values(s, "doc")) == {"529.982.247-25", "MARIA", "FICTICIA"}


def test_regex_span_keeps_form_vocabulary():
    from nfse_canvas.pseudo import _replacement
    assert _replacement(S("CPF/CNPJ: 529.982.247-25", 0, 0, 120), "doc").startswith("CPF/CNPJ: ")


def test_image_scale_uses_independent_axes():
    from nfse_canvas.pseudo import image_scale
    kx, ky = image_scale(img_w=1016, img_h=1406)
    assert abs(800 * ky - 800 / 842 * 1406) < 1e-6
    assert abs(595 * kx - 1016) < 1e-6


def test_fake_text_code_randomizes_letters_too():
    from nfse_canvas.pseudo import fake_text
    out = fake_text("1546F-BEFE3")
    assert "BEFE" not in out and "1546" not in out
    assert len(out) == len("1546F-BEFE3") and out[5] == "-"


def test_known_name_matched_by_tokens_when_split_across_spans():
    spans = [S("ACME TECNOLOGIA E", 10, 300, 120), S("INSTITUICAO FICTICIA LTDA", 10, 310, 200),
             S("CONSULTA", 10, 320, 60)]
    got = {s.text for s, _ in pii_spans(spans, known=["ACME TECNOLOGIA E INSTITUICAO FICTICIA LTDA"])}
    assert got == {"ACME TECNOLOGIA E", "INSTITUICAO FICTICIA LTDA"}


def test_resolve_bands_between_anchors():
    from nfse_canvas.pseudo import Band, resolve_bands
    spans = [S("PRESTADOR DE SERVIÇOS", 200, 100, 300), S("ACME LTDA", 20, 120, 90),
             S("TOMADOR DE SERVIÇOS", 200, 180, 300)]
    rects = resolve_bands(spans, [Band(r"^PRESTADOR DE SERVI", r"^TOMADOR DE SERVI")])
    assert rects == [(0.0, 107.0, 595.0, 180.0)]


def test_resolve_bands_fails_closed_on_missing_anchor():
    from nfse_canvas.pseudo import Band, resolve_bands
    spans = [S("PRESTADOR DE SERVIÇOS", 200, 100, 300)]
    assert resolve_bands(spans, [Band(r"^PRESTADOR DE SERVI", r"^TOMADOR DE SERVI")]) is None


def test_band_to_page_end_and_x_limits():
    from nfse_canvas.pseudo import Band, resolve_bands
    spans = [S("OUTRAS INFORMAÇÕES", 200, 700, 300)]
    assert resolve_bands(spans, [Band(r"^OUTRAS INFORMA", None, x0=10, x1=500)]) == [(10, 707.0, 500, 842.0)]


def test_band_from_page_top():
    from nfse_canvas.pseudo import Band, resolve_bands
    spans = [S("PRESTADOR DE SERVIÇOS", 200, 100, 300)]
    assert resolve_bands(spans, [Band(None, r"^PRESTADOR", x0=0, x1=120)]) == [(0, 0.0, 120, 100.0)]


def test_spans_inside_wiped_band_are_all_flagged_except_labels():
    from nfse_canvas.pseudo import band_hits
    spans = [S("Inscrição Municipal:", 20, 130, 90), S("1.234.56-7", 100, 130, 150),
             S("SAC 0800-000-0000", 20, 140, 120)]
    got = {s.text for s, _ in band_hits(spans, [(0, 107, 595, 180)], already=set())}
    assert got == {"1.234.56-7", "SAC 0800-000-0000"}


def test_small_images_are_qr_like_but_page_backgrounds_are_not():
    from nfse_canvas.pseudo import is_small_image
    assert is_small_image((450, 10, 540, 100))
    assert not is_small_image((0, 0, 595, 842))


def test_band_can_include_anchor_line():
    from nfse_canvas.pseudo import Band, resolve_bands
    spans = [S("Verifique a autenticidade ... através do código:", 0, 760, 400), S("QWERTZUI", 420, 760, 480)]
    rects = resolve_bands(spans, [Band(r"^Verifique a autenticidade", None, include_start=True)])
    assert rects == [(0.0, 760, 595.0, 842.0)]
    from nfse_canvas.pseudo import band_hits
    assert [s.text for s, _ in band_hits(spans, rects, already=set())] == ["QWERTZUI"]


def test_band_keeps_bare_dates_amounts_and_form_labels():
    from nfse_canvas.pseudo import band_hits
    spans = [S("16/03/2022 11:43:33", 0, 120, 60), S("R$ 126,00", 0, 130, 40),
             S("Número da Nota", 0, 140, 60), S("Data e Hora de Emissão", 0, 150, 90),
             S("ACME", 0, 160, 30)]
    assert [s.text for s, _ in band_hits(spans, [(0, 100, 595, 200)], already=set())] == ["ACME"]


def test_doc_span_other_long_digit_runs_are_randomized():
    from nfse_canvas.pseudo import _replacement
    out = _replacement(S("20220624U11222333000181 RPS 123456", 0, 0, 100), "doc")
    assert "11222333000181" not in out and "123456" not in out


def test_fake_name_never_reuses_an_original_token():
    from nfse_canvas.pseudo import FIRST, LAST, fake_text
    for first in FIRST:
        for last in LAST:
            orig = f"{first} {last} FULANESCO"
            assert not set(fake_text(orig).split()) & {first, last}
