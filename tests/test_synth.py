from nfse_canvas.oracle import CORE_RULES, check, is_gold, scored_rules
from nfse_canvas.synth import INJECTABLE, generate


def test_same_seed_same_note():
    assert generate(seed=7).note == generate(seed=7).note


def test_clean_notes_are_gold():
    for seed in range(200):
        s = generate(seed=seed)
        assert s.injected == set()
        assert is_gold(s.note), (seed, check(s.note))


def test_injected_violations_are_exactly_recovered():
    # G2: oracle precision = recall = 1.0 on known injected violations
    for seed in range(300):
        s = generate(seed=seed, inject=True)
        assert s.injected, seed
        assert {v.rule for v in check(s.note)} == s.injected, (seed, s.injected, check(s.note))


def test_injection_covers_every_injectable_rule():
    seen = set()
    for seed in range(300):
        seen |= generate(seed=seed, inject=True).injected
    assert seen == INJECTABLE


def test_generated_notes_score_all_core_rules():
    assert CORE_RULES <= scored_rules(generate(seed=1).note)


def test_render_produces_page_with_values(tmp_path):
    from nfse_canvas.synth import render
    img = render(generate(seed=3))
    assert img.size == (1240, 1754)
    assert img.getbbox() is not None
