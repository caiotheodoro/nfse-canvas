"""Build the public synthetic NFS-e dataset in Hugging Face `imagefolder` layout.

  PYTHONPATH=src python -m nfse_canvas.synth.dataset --out release/nfse-synth --per-family 2500

Fully synthetic and keyless: same arguments -> byte-identical metadata and images.
"""
from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal
from pathlib import Path

from nfse_canvas.canvas import FIELDS
from nfse_canvas.oracle import FEDERAL, Item, Note, check
from nfse_canvas.synth.layouts import FAMILIES, make_record, render_family

FAMILY_OFFSET = {f: k * 1_000_000 for k, f in enumerate(sorted(FAMILIES))}


def _split(i: int, n: int) -> str:
    return "train" if i < int(n * 0.8) else "validation" if i < int(n * 0.9) else "test"


def gold_dict(n: Note) -> dict:
    s = lambda x: None if x is None else str(x)
    return {
        "prestador_doc": n.prestador_doc, "tomador_doc": n.tomador_doc, "valor_bruto": s(n.valor_bruto),
        "itens_total": s(sum((i.total for i in n.items), Decimal(0))), "deducoes": s(n.deducoes),
        "desconto_incondicionado": s(n.desconto_incondicionado), "desconto_condicionado": s(n.desconto_condicionado),
        "base_calculo": s(n.base_calculo), "aliquota_iss": s(n.aliquota_iss), "valor_iss": s(n.valor_iss),
        "iss_retido": n.iss_retido, **{f"rate_{t}": s(n.rates.get(t)) for t in FEDERAL},
        **{f"ret_{t}": s(n.retencoes.get(t)) for t in FEDERAL}, "outras_retencoes": s(n.outras_retencoes),
        "valor_liquido": s(n.valor_liquido),
        "items": [{"qtde": str(i.qtde), "vl_unitario": str(i.vl_unitario), "total": str(i.total)} for i in n.items],
    }


def row_to_note(g: dict) -> Note:
    d = lambda k: None if g.get(k) is None else Decimal(g[k])
    return Note(
        prestador_doc=g["prestador_doc"], tomador_doc=g["tomador_doc"], valor_bruto=d("valor_bruto"),
        deducoes=d("deducoes"), desconto_incondicionado=d("desconto_incondicionado"),
        desconto_condicionado=d("desconto_condicionado"), base_calculo=d("base_calculo"),
        aliquota_iss=d("aliquota_iss"), valor_iss=d("valor_iss"), iss_retido=g["iss_retido"],
        rates={t: d(f"rate_{t}") for t in FEDERAL if g.get(f"rate_{t}") is not None},
        retencoes={t: d(f"ret_{t}") for t in FEDERAL if g.get(f"ret_{t}") is not None},
        outras_retencoes=d("outras_retencoes"), valor_liquido=d("valor_liquido"),
        items=[Item(Decimal(i["qtde"]), Decimal(i["vl_unitario"]), Decimal(i["total"])) for i in g["items"]])


def _one(args):
    out, family, i, per_family, inject_frac = args
    seed = FAMILY_OFFSET[family] + i
    inject = random.Random(seed ^ 0x5EED).random() < inject_frac
    rec = make_record(seed, family, inject=inject)
    split = _split(i, per_family)
    fam = FAMILIES[family]
    ext = "jpg" if fam.scan else "png"
    name = f"{family}-{seed:07d}.{ext}"
    img = render_family(rec)
    path = Path(out) / "data" / split / name
    if fam.scan:
        img.save(path, format="JPEG", quality=92)
    else:
        img.convert("L").save(path, format="PNG", optimize=True)
    row = {
        "file_name": name, "id": f"{family}-{seed:07d}", "family": family, "seed": seed,
        "iss_rounding": "truncate" if fam.rounding == "ROUND_DOWN" else "half_up",
        "visible_fields": list(fam.visible), "gold": gold_dict(rec.note),
        "violations": sorted(v.rule for v in check(rec.note, fam.rounding)),
        "has_violation": bool(rec.injected), "descriptions": list(rec.descriptions),
        "parties": rec.parties, "number": rec.number, "date": rec.date,
    }
    assert sorted(rec.injected) == row["violations"], (name, rec.injected, row["violations"])
    return split, row


def build(out, per_family: int = 2500, inject_frac: float = 0.2, workers: int = 8) -> Counter:
    out = Path(out)
    for split in ("train", "validation", "test"):
        (out / "data" / split).mkdir(parents=True, exist_ok=True)
    jobs = [(str(out), f, i, per_family, inject_frac) for f in sorted(FAMILIES) for i in range(per_family)]
    if workers > 1:
        with ProcessPoolExecutor(workers) as ex:
            results = list(ex.map(_one, jobs, chunksize=32))
    else:
        results = [_one(j) for j in jobs]
    stats: Counter = Counter()
    handles = {s: open(out / "data" / s / "metadata.jsonl", "w") for s in ("train", "validation", "test")}
    for split, row in results:  # job order is fixed, so files are byte-identical across runs
        handles[split].write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        stats[split] += 1
    for h in handles.values():
        h.close()
    return stats


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="release/nfse-synth")
    ap.add_argument("--per-family", type=int, default=2500)
    ap.add_argument("--inject-frac", type=float, default=0.2)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    print(dict(build(a.out, a.per_family, a.inject_frac, a.workers)))
