import json

from nfse_canvas.oracle import check
from nfse_canvas.synth.dataset import build, row_to_note
from nfse_canvas.synth.layouts import FAMILIES


def test_build_small_imagefolder(tmp_path):
    stats = build(tmp_path, per_family=5, inject_frac=0.4, workers=1)
    rows = [json.loads(l) for split in ("train", "validation", "test")
            for l in open(tmp_path / "data" / split / "metadata.jsonl")]
    assert len(rows) == 20 == sum(stats.values())
    for r in rows:
        split = next(s for s in ("train", "validation", "test") if (tmp_path / "data" / s / r["file_name"]).exists())
        assert r["family"] in FAMILIES
        # the published gold reproduces exactly the published violations under the family rounding
        n = row_to_note(r["gold"])
        assert sorted(v.rule for v in check(n, FAMILIES[r["family"]].rounding)) == sorted(r["violations"])
        assert set(r["visible_fields"]) == set(FAMILIES[r["family"]].visible)


def test_build_is_deterministic(tmp_path):
    build(tmp_path / "a", per_family=2, workers=1)
    build(tmp_path / "b", per_family=2, workers=1)
    a = (tmp_path / "a" / "data" / "train" / "metadata.jsonl").read_text()
    assert a == (tmp_path / "b" / "data" / "train" / "metadata.jsonl").read_text()
