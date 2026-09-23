"""Scoring for Track A (PREREG H1-H3, amendments A3, A4, A8). Runs locally only."""
from __future__ import annotations

import random
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

from nfse_canvas.canvas import fields_to_note
from nfse_canvas.oracle import FEDERAL, _run

# Fields visible on the pseudonymized page and present in gold, per layout (A8).
SCORED: dict[str, list[str]] = {
    "BALNEARIO CAMBORIU|text": [
        "prestador_doc", "tomador_doc", "valor_bruto", "itens_total", "deducoes",
        "desconto_incondicionado", "desconto_condicionado", "base_calculo", "aliquota_iss", "valor_iss",
        "iss_retido", *[f"rate_{t}" for t in FEDERAL], *[f"ret_{t}" for t in FEDERAL],
        "outras_retencoes", "valor_liquido"],
    "SAO PAULO|image": ["prestador_doc", "tomador_doc", "valor_bruto", "deducoes", "base_calculo",
                        "aliquota_iss", "valor_iss"],
    "BARUERI|text": ["prestador_doc", "tomador_doc", "valor_bruto", "itens_total",
                     "ret_ir", "ret_pis", "ret_cofins", "ret_csll", "valor_liquido"],
    "OSASCO|image": ["prestador_doc", "tomador_doc", "valor_bruto", "base_calculo", "aliquota_iss", "valor_iss"],
}
# H1 core rules computable from visible fields (A8: Barueri loses valor_liquido, INSS is not visible).
CORE: dict[str, set[str]] = {
    "BALNEARIO CAMBORIU|text": {"ret_pis", "ret_cofins", "ret_inss", "ret_ir", "ret_csll", "iss",
                                "base_calculo", "valor_liquido", "items_sum", "prestador_doc"},
    "SAO PAULO|image": {"iss", "base_calculo", "prestador_doc"},
    "BARUERI|text": {"items_sum", "prestador_doc"},
    "OSASCO|image": {"iss", "base_calculo", "prestador_doc"},
}


def _d(x):
    return None if x is None else Decimal(x)


def gold_fields(note: dict) -> dict:
    g = {k: note.get(k) for k in ("prestador_doc", "tomador_doc", "iss_retido")}
    for k in ("valor_bruto", "deducoes", "desconto_incondicionado", "desconto_condicionado", "base_calculo",
              "aliquota_iss", "valor_iss", "outras_retencoes", "valor_liquido"):
        g[k] = _d(note.get(k))
    g["itens_total"] = sum((Decimal(i["total"]) for i in note.get("items", [])), Decimal(0)) \
        if note.get("items") else None
    for t in FEDERAL:
        g[f"rate_{t}"] = _d(note.get("rates", {}).get(t))
        g[f"ret_{t}"] = _d(note.get("retencoes", {}).get(t))
    return g


def field_scores(pred: dict, gold: dict, scored: list[str]) -> dict[str, int]:
    return {f: int(pred.get(f) is not None and pred.get(f) == gold[f])
            for f in scored if gold.get(f) is not None}


def constraint_satisfaction(pred: dict, core: set[str], rounding: str = ROUND_HALF_UP) -> float:
    r = _run(fields_to_note(pred), rounding)
    violated = {v.rule for v in r.violations}
    return sum(1 for rule in core if rule in r.scored and rule not in violated) / len(core)


# Inputs a layout never prints; gold carries the parser's 0 default (bug fix, RED-TEAM §8).
UNPRINTED_ZERO: dict[str, tuple[str, ...]] = {
    "SAO PAULO|image": ("desconto_incondicionado",),
    "OSASCO|image": ("desconto_incondicionado", "deducoes"),
}


def constraint_satisfaction_for(pred: dict, layout: str, rounding: str = ROUND_HALF_UP) -> float:
    filled = dict(pred)
    for f in UNPRINTED_ZERO.get(layout, ()):
        filled[f] = Decimal(0)
    return constraint_satisfaction(filled, CORE[layout], rounding)


def auroc(scores: list[float], labels: list[int]) -> float:
    pos = [s for s, y in zip(scores, labels) if y]
    neg = [s for s, y in zip(scores, labels) if not y]
    if not pos or not neg:
        return float("nan")
    wins = sum((p > q) + 0.5 * (p == q) for p in pos for q in neg)
    return wins / (len(pos) * len(neg))


def _fold_means(units: list[tuple[str, str, float]]) -> dict[str, float]:
    by = defaultdict(list)
    for fold, _, v in units:
        by[fold].append(v)
    return {f: sum(v) / len(v) for f, v in by.items()}


def two_stage_bootstrap(units: list[tuple[str, str, float]], n: int = 10_000, seed: int = 0,
                        alpha: float = 0.05) -> tuple[float, float, float]:
    """Macro over folds of the unit mean; CI by resampling prestadores within fold, then units."""
    est = sum(_fold_means(units).values()) / len(_fold_means(units))
    tree: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for fold, cl, v in units:
        tree[fold][cl].append(v)
    rng = random.Random(seed)
    draws = []
    for _ in range(n):
        means = []
        for clusters in tree.values():
            keys = list(clusters)
            vals = []
            for c in (rng.choice(keys) for _ in keys):
                vs = clusters[c]
                vals += [rng.choice(vs) for _ in vs]
            means.append(sum(vals) / len(vals))
        draws.append(sum(means) / len(means))
    draws.sort()
    lo, hi = draws[int(alpha / 2 * n)], draws[min(n - 1, int((1 - alpha / 2) * n))]
    return round(est, 12), round(lo, 12), round(hi, 12)


def escalate(pred: dict, gold: dict, entropy: dict, coverage: float) -> dict:
    """Send the (1 - coverage) highest-entropy field instances to a human (replaced by gold)."""
    inst = sorted(((e, u, f) for u, fe in entropy.items() for f, e in fe.items()
                   if f in gold.get(u, {}) and e == e), reverse=True)
    k = round(len(inst) * (1 - coverage))
    out = {u: dict(p) for u, p in pred.items()}
    for _, u, f in inst[:k]:
        out[u][f] = gold[u][f]
    return out
