"""Build gold labels: layout parser + oracle acceptance, over the private corpus.

Outputs (all gitignored):
  data/gold.jsonl        one row per unique PDF: layout, status, note fields
  private/pii.jsonl      names per file_id, only for pseudonymization
"""
from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from dataclasses import asdict
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Callable

from nfse_canvas.oracle import CORE_RULES, Item, Note, check, is_gold, scored_rules
from nfse_canvas.parse.grid import ocr_spans, pdf_spans
from nfse_canvas.parse.layouts import (BARUERI_CORE, OSASCO_CORE, SP_CORE, Parsed,
                                       parse_barueri, parse_bc, parse_osasco, parse_sp)

# (municipio, has_text_layer) -> (spans_fn, parser, core_rules, rounding)
LAYOUTS: dict[tuple[str, bool], tuple[Callable, Callable[..., Parsed], frozenset[str], str]] = {
    ("BALNEARIO CAMBORIU", True): (pdf_spans, parse_bc, CORE_RULES, ROUND_HALF_UP),
    ("SAO PAULO", False): (ocr_spans, parse_sp, SP_CORE, ROUND_DOWN),
    ("BARUERI", True): (pdf_spans, parse_barueri, BARUERI_CORE, ROUND_HALF_UP),
    ("OSASCO", False): (ocr_spans, parse_osasco, OSASCO_CORE, ROUND_HALF_UP),
}


def _dec(x):
    return None if x is None else str(x)


def note_to_dict(n: Note) -> dict:
    d = asdict(n)
    for k, x in d.items():
        if isinstance(x, Decimal):
            d[k] = str(x)
    d["rates"] = {k: _dec(x) for k, x in n.rates.items()}
    d["retencoes"] = {k: _dec(x) for k, x in n.retencoes.items()}
    d["items"] = [{k: str(x) for k, x in asdict(i).items()} for i in n.items]
    return d


def note_from_dict(d: dict) -> Note:
    money = {k: Decimal(x) if isinstance(x, str) and k not in ("prestador_doc", "tomador_doc") else x
             for k, x in d.items() if k not in ("rates", "retencoes", "items")}
    return Note(**money,
                rates={k: Decimal(x) for k, x in d["rates"].items()},
                retencoes={k: Decimal(x) for k, x in d["retencoes"].items()},
                items=[Item(**{k: Decimal(x) for k, x in i.items()}) for i in d["items"]])


def build(root: str = "data/raw/NFS-e", manifest: str = "data/manifest.csv",
          out: str = "data/gold.jsonl", pii_out: str = "private/pii.jsonl") -> Counter:
    rows = {r["file_id"]: r for r in csv.DictReader(open(manifest))}
    seen: set[str] = set()
    stats: Counter = Counter()
    Path(pii_out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w") as fo, open(pii_out, "w") as fp:
        for pdf in sorted(Path(root).iterdir()):
            fid = hashlib.sha256(pdf.read_bytes()).hexdigest()[:12]
            if fid in seen:
                stats["duplicate"] += 1
                continue
            seen.add(fid)
            r = rows[fid]
            key = (r["municipio"], r["text_layer"] == "True")
            if key not in LAYOUTS:
                stats[("unsupported", *key)] += 1
                continue
            spans_fn, parser, core, rounding = LAYOUTS[key]
            parsed = parser(spans_fn(pdf))
            n = parsed.note
            status = ("gold" if is_gold(n, core, rounding)
                      else "review" if check(n, rounding) else "incomplete")
            stats[(key[0], status)] += 1
            fo.write(json.dumps({
                "file_id": fid, "path": pdf.name, "layout": f"{key[0]}|{'text' if key[1] else 'image'}",
                "prestador": r["prestador"], "status": status, "rounding": rounding,
                "missing_core": sorted(core - scored_rules(n)),
                "violations": [v.rule for v in check(n, rounding)],
                "meta": parsed.meta, "note": note_to_dict(n)}, ensure_ascii=False) + "\n")
            fp.write(json.dumps({"file_id": fid, **parsed.pii}, ensure_ascii=False) + "\n")
    return stats


def main() -> None:
    for k, v in sorted(build().items(), key=str):
        print(k, v)


def signature(row: dict) -> str:
    """HMAC-SHA256 over the sorted gold note; keyed so membership can't be confirmed."""
    import hmac

    from nfse_canvas.profile import _key

    payload = json.dumps(row["note"], sort_keys=True, ensure_ascii=False).encode()
    return hmac.new(_key(), payload, hashlib.sha256).hexdigest()


def write_signatures(gold: str = "data/gold.jsonl", out: str = "docs/SIGNATURES.txt") -> int:
    rows = [json.loads(line) for line in open(gold)]
    lines = sorted(f"{r['layout']}\t{signature(r)}" for r in rows if r["status"] == "gold")
    Path(out).write_text("# layout\thmac_sha256(gold note) — frozen before any model run\n"
                         + "\n".join(lines) + "\n")
    return len(lines)
