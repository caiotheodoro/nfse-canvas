from decimal import Decimal as D

import pytest

from nfse_canvas.eval import (auroc, constraint_satisfaction, field_scores, gold_fields,
                              two_stage_bootstrap)


GOLD_NOTE = {
    "prestador_doc": "11222333000181", "tomador_doc": "52998224725", "valor_bruto": "230.00",
    "deducoes": "0.00", "desconto_incondicionado": "0.00", "desconto_condicionado": "0.00",
    "base_calculo": "230.00", "aliquota_iss": "2.0000", "valor_iss": "4.60", "iss_retido": False,
    "rates": {"pis": "0.650"}, "retencoes": {"pis": "1.50"}, "outras_retencoes": "0.00",
    "valor_liquido": "228.50", "items": [{"qtde": "1", "vl_unitario": "230", "total": "230.00"}],
}


def test_gold_fields_flattens_note():
    g = gold_fields(GOLD_NOTE)
    assert g["valor_bruto"] == D("230.00") and g["itens_total"] == D("230.00")
    assert g["rate_pis"] == D("0.650") and g["ret_pis"] == D("1.50") and g["iss_retido"] is False


def test_field_scores_numeric_equality_and_scope():
    gold = gold_fields(GOLD_NOTE)
    pred = {"valor_bruto": D("230"), "valor_iss": D("4.61"), "rate_pis": D("0.65"), "tomador_doc": None}
    s = field_scores(pred, gold, scored=["valor_bruto", "valor_iss", "rate_pis", "tomador_doc"])
    assert s == {"valor_bruto": 1, "valor_iss": 0, "rate_pis": 1, "tomador_doc": 0}


def test_constraint_satisfaction_counts_unscorable_core_rules_as_failed():
    pred = {"valor_bruto": D("230.00"), "base_calculo": D("230.00"), "aliquota_iss": D("2.00"),
            "valor_iss": D("4.60"), "deducoes": D("0"), "desconto_incondicionado": D("0"),
            "prestador_doc": "11222333000181"}
    assert constraint_satisfaction(pred, core={"iss", "base_calculo", "prestador_doc"}) == 1.0
    pred["valor_iss"] = None
    assert constraint_satisfaction(pred, core={"iss", "base_calculo", "prestador_doc"}) == pytest.approx(2 / 3)


def test_auroc_basic():
    assert auroc([0.9, 0.8, 0.1, 0.2], [1, 1, 0, 0]) == 1.0
    assert auroc([0.1, 0.2, 0.9, 0.8], [1, 1, 0, 0]) == 0.0
    assert auroc([0.5, 0.5], [1, 0]) == 0.5


def test_two_stage_bootstrap_macro_over_folds_and_degenerate_folds():
    # fold A: two prestadores; fold B: one prestador. unit value = arm difference.
    units = [("A", "p1", 1.0), ("A", "p1", 1.0), ("A", "p2", 0.0), ("B", "q", 0.5), ("B", "q", 0.5)]
    est, lo, hi = two_stage_bootstrap(units, n=2000, seed=0)
    assert est == pytest.approx((0.6666666 + 0.5) / 2, abs=1e-3)  # macro of fold means
    assert lo <= est <= hi
    single = [("B", "q", 0.5), ("B", "q", 0.5)]
    assert two_stage_bootstrap(single, n=200, seed=0) == (0.5, 0.5, 0.5)


def test_escalation_replaces_least_confident_fields_with_gold():
    from nfse_canvas.eval import escalate
    gold = {"u1": {"a": 1, "b": 2}, "u2": {"a": 3, "b": 4}}
    pred = {"u1": {"a": 1, "b": 99}, "u2": {"a": 0, "b": 4}}
    ent = {"u1": {"a": 0.1, "b": 0.9}, "u2": {"a": 0.2, "b": 0.3}}
    # coverage 0.75 of 4 field instances -> escalate the single highest-entropy one (u1.b)
    fixed = escalate(pred, gold, ent, coverage=0.75)
    assert fixed["u1"]["b"] == 2 and fixed["u2"]["a"] == 0


def test_unprinted_inputs_take_the_gold_default_not_a_failure():
    # SP never prints desconto_incondicionado; gold uses 0 by parser convention (A8 bug fix)
    from nfse_canvas.eval import CORE, constraint_satisfaction_for
    pred = {"valor_bruto": D("8417.39"), "deducoes": D("0"), "base_calculo": D("8417.39"),
            "aliquota_iss": D("2.00"), "valor_iss": D("168.34"), "prestador_doc": "11222333000181",
            "desconto_incondicionado": None}
    from decimal import ROUND_DOWN
    assert constraint_satisfaction_for(pred, "SAO PAULO|image", ROUND_DOWN) == 1.0
    # a visible field left empty still fails its rule
    pred["valor_iss"] = None
    assert constraint_satisfaction_for(pred, "SAO PAULO|image", ROUND_DOWN) == pytest.approx(2 / 3)
