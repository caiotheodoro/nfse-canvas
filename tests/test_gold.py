from nfse_canvas.gold import LAYOUTS, note_from_dict, note_to_dict
from test_oracle import clean_note


def test_note_roundtrip():
    n = clean_note()
    assert note_from_dict(note_to_dict(n)) == n


def test_registry_covers_the_four_fold_layouts():
    assert {("BALNEARIO CAMBORIU", True), ("SAO PAULO", False),
            ("BARUERI", True), ("OSASCO", False)} <= set(LAYOUTS)


def test_signature_is_stable_and_order_independent():
    from nfse_canvas.gold import signature
    a = {"note": {"b": "2", "a": "1"}}
    b = {"note": {"a": "1", "b": "2"}}
    assert signature(a) == signature(b) and len(signature(a)) == 64


def test_signature_changes_with_any_field():
    from nfse_canvas.gold import signature
    assert signature({"note": {"a": "1"}}) != signature({"note": {"a": "2"}})
