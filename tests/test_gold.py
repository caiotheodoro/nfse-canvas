from nfse_canvas.gold import LAYOUTS, note_from_dict, note_to_dict
from test_oracle import clean_note


def test_note_roundtrip():
    n = clean_note()
    assert note_from_dict(note_to_dict(n)) == n


def test_registry_covers_the_four_fold_layouts():
    assert {("BALNEARIO CAMBORIU", True), ("SAO PAULO", False),
            ("BARUERI", True), ("OSASCO", False)} <= set(LAYOUTS)
