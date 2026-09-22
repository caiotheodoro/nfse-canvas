from dataclasses import replace
from decimal import Decimal as D

import pytest

from nfse_canvas.oracle import Item, Note, check, valid_cnpj, valid_cpf


def clean_note() -> Note:
    # Amounts mirror the reference sample note; identifiers are synthetic.
    return Note(
        prestador_doc="11222333000181",
        tomador_doc="52998224725",
        valor_bruto=D("230.00"),
        deducoes=D("0.00"),
        desconto_incondicionado=D("0.00"),
        desconto_condicionado=D("0.00"),
        base_calculo=D("230.00"),
        aliquota_iss=D("2.0000"),
        valor_iss=D("4.60"),
        iss_retido=False,
        rates={"pis": D("0.650"), "cofins": D("3.000"), "inss": D("0.000"),
               "ir": D("1.500"), "csll": D("1.000")},
        retencoes={"pis": D("1.50"), "cofins": D("6.90"), "inss": D("0.00"),
                   "ir": D("3.45"), "csll": D("2.30")},
        outras_retencoes=D("0.00"),
        valor_liquido=D("215.85"),
        items=[Item(qtde=D("1.00"), vl_unitario=D("230.0000"), total=D("230.00"))],
    )


def rules(note: Note) -> set[str]:
    return {v.rule for v in check(note)}


def test_clean_note_has_no_violations():
    assert check(clean_note()) == []


def test_pis_uses_round_half_up():
    # 230 * 0.65% = 1.495 -> 1.50 (banker's rounding would give 1.50 too; 1.505 case below)
    n = replace(clean_note(), retencoes={**clean_note().retencoes, "pis": D("1.49")})
    assert "ret_pis" in rules(n)


def test_round_half_up_not_bankers():
    n = replace(clean_note(), valor_bruto=D("100.00"), base_calculo=D("100.00"),
                valor_iss=D("2.00"),
                rates={**clean_note().rates, "pis": D("0.025")},
                retencoes={**clean_note().retencoes, "pis": D("0.03"), "cofins": D("3.00"),
                           "ir": D("1.50"), "csll": D("1.00")},
                valor_liquido=D("94.47"),
                items=[Item(D("1"), D("100"), D("100.00"))])
    # 100 * 0.025% = 0.025 -> 0.03 half-up (bankers -> 0.02)
    assert check(n) == []


def test_iss_mismatch_flagged():
    n = replace(clean_note(), valor_iss=D("4.50"))
    assert rules(n) == {"iss"}


def test_base_calculo_mismatch_flagged():
    n = replace(clean_note(), deducoes=D("10.00"))
    assert "base_calculo" in rules(n)


def test_liquido_mismatch_flagged():
    n = replace(clean_note(), valor_liquido=D("211.25"))
    assert rules(n) == {"valor_liquido"}


def test_iss_retido_is_subtracted_from_liquido():
    n = replace(clean_note(), iss_retido=True, valor_liquido=D("211.25"))
    assert check(n) == []


def test_items_must_sum_to_bruto():
    n = replace(clean_note(), items=[Item(D("1"), D("200"), D("200.00"))])
    assert "items_sum" in rules(n)


def test_item_total_is_qty_times_unit():
    n = replace(clean_note(), items=[Item(D("2"), D("100"), D("230.00"))])
    assert "item_total" in rules(n)


def test_bad_tomador_cpf_flagged():
    n = replace(clean_note(), tomador_doc="52998224724")
    assert rules(n) == {"tomador_doc"}


def test_missing_field_is_not_scored():
    n = replace(clean_note(), valor_iss=None)
    assert check(n) == []


@pytest.mark.parametrize("doc,ok", [
    ("52998224725", True), ("52998224724", False), ("11111111111", False), ("123", False)])
def test_valid_cpf(doc, ok):
    assert valid_cpf(doc) is ok


@pytest.mark.parametrize("doc,ok", [
    ("11222333000181", True), ("11222333000180", False), ("00000000000000", False)])
def test_valid_cnpj(doc, ok):
    assert valid_cnpj(doc) is ok


def test_scored_rules_full_note_covers_core():
    from nfse_canvas.oracle import CORE_RULES, scored_rules
    assert CORE_RULES <= scored_rules(clean_note())


def test_scored_rules_missing_field_drops_rule():
    from nfse_canvas.oracle import scored_rules
    assert "iss" not in scored_rules(replace(clean_note(), valor_iss=None))


def test_is_gold_requires_complete_and_clean():
    from nfse_canvas.oracle import is_gold
    assert is_gold(clean_note())
    assert not is_gold(replace(clean_note(), valor_iss=None))
    assert not is_gold(replace(clean_note(), valor_iss=D("9.99")))


def test_truncating_layout_rounding_mode():
    from decimal import ROUND_DOWN
    n = replace(clean_note(), base_calculo=D("8417.39"), aliquota_iss=D("2.00"), valor_iss=D("168.34"))
    assert "iss" in rules(n)  # half-up expects 168.35
    assert "iss" not in {v.rule for v in check(n, rounding=ROUND_DOWN)}
