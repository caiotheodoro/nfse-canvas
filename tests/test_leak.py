from nfse_canvas.pseudo.leak import leaks


def test_doc_digits_leak_detected_across_formatting():
    assert leaks(["529.982.247-25"], ocr_boxes=["CPF 52998224725"], kept=set())


def test_full_name_leak_detected_case_and_accent_insensitive():
    assert leaks(["José Fulano"], ocr_boxes=["TOMADOR: JOSE FULANO"], kept=set())


def test_single_token_leak_detected():
    assert leaks(["MARIA FULANA FULANESCO"], ocr_boxes=["ATEND. FULANESCO"], kept=set())


def test_kept_tokens_are_not_leaks():
    assert not leaks(["RUA BALNEARIO 12"], ocr_boxes=["BALNEARIO CAMBORIU"], kept={"BALNEARIO"})


def test_clean_output():
    assert not leaks(["52998224725", "FULANO DE TAL"], ocr_boxes=["CPF 11144477735", "ANA LIMA"], kept=set())


def test_label_vocabulary_is_not_a_leak():
    assert not leaks(["E-mail CNPJ Fone Cidade"], ocr_boxes=["E-mail: x", "CNPJ", "Fone", "Cidade"], kept=set())


def test_bare_dates_are_not_identifiers():
    assert not leaks(["10/08/2022"], ocr_boxes=["Vencimento 10/08/2022"], kept=set())


def test_band_survival_detects_short_code_reappearing_inside_band():
    from nfse_canvas.pseudo.leak import band_survivors
    boxes = [("2919 - FULANO", 10, 300, 100, 310), ("VALOR 2919", 10, 600, 100, 610)]
    assert band_survivors(["2919"], boxes, rects=[(0, 290, 595, 400)]) == ["2919"]
    assert band_survivors(["2919"], boxes[1:], rects=[(0, 290, 595, 400)]) == []


def test_band_survivors_ignore_years_vocab_and_kept_text():
    from nfse_canvas.pseudo.leak import band_survivors
    boxes = [("2022 BARUERI PAGINA", 10, 300, 100, 310)]
    assert band_survivors(["2022", "BARUERI", "PAGINA"], boxes, rects=[(0, 290, 595, 400)],
                          kept={"BARUERI"}) == []
