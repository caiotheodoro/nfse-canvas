from nfse_canvas.profile import municipio, lc116_item, doc_hash


def test_municipio_from_prefeitura_header():
    assert municipio("PREFEITURA MUNICIPAL DE BALNEÁRIO CAMBORIÚ\nSECRETARIA") == "BALNEARIO CAMBORIU"


def test_municipio_sao_paulo_variant():
    assert municipio("PREFEITURA DO MUNICÍPIO DE SÃO PAULO\n") == "SAO PAULO"


def test_municipio_osasco_variant():
    assert municipio("Prefeitura do Município de Osasco\nSecretaria") == "OSASCO"


def test_municipio_unknown():
    assert municipio("NOTA FISCAL") is None


def test_lc116_item_parsed_from_enquadramento():
    assert lc116_item("ENQUADRAMENTO\n4.03 - Hospitais, clínicas") == "4.03"


def test_lc116_item_sp_codigo_servico():
    assert lc116_item("Código do Serviço\n02919 - Serviços de ...") is None


def test_doc_hash_ignores_formatting():
    assert doc_hash("11.222.333/0001-81") == doc_hash("11222333000181")
    assert len(doc_hash("11222333000181")) == 12
