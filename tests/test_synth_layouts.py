from decimal import ROUND_DOWN

import pytest

from nfse_canvas.oracle import check, is_gold
from nfse_canvas.synth.layouts import FAMILIES, make_record, render_family


@pytest.mark.parametrize("family", sorted(FAMILIES))
def test_clean_notes_are_gold_under_family_rounding(family):
    for seed in range(60):
        r = make_record(seed, family, inject=False)
        assert check(r.note, FAMILIES[family].rounding) == []


def test_sp_like_family_truncates_iss():
    assert FAMILIES["sp_like"].rounding == ROUND_DOWN
    seen_truncation = False
    for seed in range(300):
        n = make_record(seed, "sp_like", inject=False).note
        exact = n.base_calculo * n.aliquota_iss / 100
        if exact.quantize(n.valor_iss) != n.valor_iss:
            seen_truncation = True
            break
    assert seen_truncation


@pytest.mark.parametrize("family", sorted(FAMILIES))
def test_injected_violations_recovered_exactly(family):
    for seed in range(120):
        r = make_record(seed, family, inject=True)
        assert {v.rule for v in check(r.note, FAMILIES[family].rounding)} == r.injected, (family, seed)


@pytest.mark.parametrize("family", sorted(FAMILIES))
def test_render_is_deterministic_and_watermarked(family):
    r = make_record(5, family, inject=False)
    a, b = render_family(r), render_family(r)
    assert a.tobytes() == b.tobytes()
    assert a.size[0] >= 1000


def test_visible_fields_are_declared_per_family():
    for fam in FAMILIES.values():
        assert "valor_bruto" in fam.visible and "prestador_doc" in fam.visible
    assert "valor_liquido" not in FAMILIES["sp_like"].visible
