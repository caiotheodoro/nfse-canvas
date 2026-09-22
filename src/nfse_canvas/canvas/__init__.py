"""Pinned-skeleton decoding for DiffusionGemma.

The output of DiffusionGemma's generate() is the argmax canvas, so pinning is done
in logit space: at every denoising step a LogitsProcessor makes each skeleton
position a one-hot. Sampling, argmax and entropy-bound acceptance then all agree
on the skeleton token, and pinned positions add zero entropy, so they never
consume the acceptance budget. Only value slots are denoised. The processor also
records per-position entropy at the last step it saw (H3's confidence signal).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Callable

from nfse_canvas.oracle import FEDERAL, Item, Note

# (name, kind, slot width in tokens). Order is the order in the skeleton.
FIELDS: list[tuple[str, str, int]] = [
    ("prestador_doc", "doc", 22), ("tomador_doc", "doc", 22),
    ("valor_bruto", "money", 14), ("itens_total", "money", 14), ("deducoes", "money", 14),
    ("desconto_incondicionado", "money", 14), ("desconto_condicionado", "money", 14),
    ("base_calculo", "money", 14), ("aliquota_iss", "rate", 10), ("valor_iss", "money", 14),
    ("iss_retido", "bool", 4),
    *[(f"rate_{t}", "rate", 10) for t in FEDERAL],
    *[(f"ret_{t}", "money", 14) for t in FEDERAL],
    ("outras_retencoes", "money", 14), ("valor_liquido", "money", 14),
]
KIND = {name: kind for name, kind, _ in FIELDS}


@dataclass
class Skeleton:
    tokens: list[int]  # -1 marks a free (slot) position
    slots: dict[str, list[int]]
    canvas_length: int

    @classmethod
    def build(cls, fields: list[tuple[str, int]], encode: Callable[[str], list[int]],
              eos: int, pad: int, canvas_length: int) -> "Skeleton":
        toks: list[int] = []
        slots: dict[str, list[int]] = {}
        for name, width in fields:
            toks += encode(f"{name}: ")
            slots[name] = list(range(len(toks), len(toks) + width))
            toks += [-1] * width
            toks += encode("\n")
        toks.append(eos)
        toks += [pad] * (-len(toks) % canvas_length)
        return cls(tokens=toks, slots=slots, canvas_length=canvas_length)

    def pinned(self, canvas_idx: int):
        import torch

        lo = canvas_idx * self.canvas_length
        chunk = self.tokens[lo:lo + self.canvas_length]
        pos = [i for i, t in enumerate(chunk) if t != -1]
        return torch.tensor(pos, dtype=torch.long), torch.tensor([chunk[i] for i in pos], dtype=torch.long)

    def initial_canvas(self, vocab_size: int, generator=None):
        import torch

        c = torch.randint(0, vocab_size, (1, self.canvas_length), generator=generator)
        pos, tok = self.pinned(0)
        c[0, pos] = tok
        return c


class PinProcessor:
    """LogitsProcessor: force skeleton tokens; record per-position entropy per canvas."""

    def __init__(self, skeleton: Skeleton, prompt_len: int):
        self.sk = skeleton
        self.prompt_len = prompt_len
        self.entropy: dict[int, "torch.Tensor"] = {}

    def __call__(self, input_ids, scores, cur_step=None):
        import torch

        idx = (input_ids.shape[1] - self.prompt_len) // self.sk.canvas_length
        pos, tok = self.sk.pinned(idx)
        scores = scores.clone()
        if len(pos):
            pos, tok = pos.to(scores.device), tok.to(scores.device)
            scores[:, pos, :] = float("-inf")
            scores[:, pos, tok] = 0.0
        ent = torch.distributions.Categorical(logits=scores.float()).entropy()
        self.entropy[idx] = ent[0].detach().cpu()
        return scores


NUM_RE = re.compile(r"-?\d{1,3}(?:\.\d{3})+(?:,\d+)?|-?\d+(?:[.,]\d+)?")


def parse_value(raw: str | None, kind: str):
    if raw is None:
        return None
    s = raw.strip()
    if not s or s.lower().startswith(("null", "none", "n/a", "-")) and not re.search(r"\d", s):
        return None
    if kind == "bool":
        low = s.lower()
        if low.startswith(("sim", "true", "yes", "s ")) or low == "s":
            return True
        if low.startswith(("nao", "não", "false", "no")) or low == "n":
            return False
        return None
    if kind == "doc":
        d = "".join(c for c in s if c.isdigit())
        return d if len(d) in (11, 14) else None
    m = NUM_RE.search(s.replace("R$", " "))
    if not m:
        return None
    num = m.group(0)
    if "," in num:
        num = num.replace(".", "").replace(",", ".")
    elif num.count(".") > 1:
        num = num.replace(".", "")
    try:
        return Decimal(num)
    except InvalidOperation:
        return None


def parse_free(text: str) -> dict:
    out = {}
    for line in text.splitlines():
        m = re.match(r"\s*[\"']?([a-z_]+)[\"']?\s*[:=]\s*(.*)", line)
        if m and m.group(1) in KIND:
            out[m.group(1)] = parse_value(m.group(2).strip().strip('",'), KIND[m.group(1)])
    return out


def parse_slots(generated: list[int], skeleton: Skeleton, decode: Callable[[list[int]], str]) -> dict:
    return {name: parse_value(decode([generated[p] for p in pos if p < len(generated)]), KIND[name])
            for name, pos in skeleton.slots.items()}


def slot_entropy(proc: PinProcessor, skeleton: Skeleton, generated: list[int],
                 decode: Callable[[list[int]], str]) -> dict[str, float]:
    """Mean final-step entropy over a slot's non-blank tokens (H3 confidence)."""
    C = skeleton.canvas_length
    out = {}
    for name, pos in skeleton.slots.items():
        vals = [float(proc.entropy[p // C][p % C]) for p in pos
                if p // C in proc.entropy and p < len(generated) and decode([generated[p]]).strip()]
        out[name] = sum(vals) / len(vals) if vals else float("nan")
    return out


def fields_to_note(v: dict) -> Note:
    g = lambda k: v.get(k)
    items = [Item(qtde=Decimal(1), vl_unitario=g("itens_total"), total=g("itens_total"))] if g("itens_total") is not None else []
    return Note(
        prestador_doc=g("prestador_doc"), tomador_doc=g("tomador_doc"), valor_bruto=g("valor_bruto"),
        deducoes=g("deducoes"), desconto_incondicionado=g("desconto_incondicionado"),
        desconto_condicionado=g("desconto_condicionado"), base_calculo=g("base_calculo"),
        aliquota_iss=g("aliquota_iss"), valor_iss=g("valor_iss"), iss_retido=g("iss_retido"),
        rates={t: g(f"rate_{t}") for t in FEDERAL if g(f"rate_{t}") is not None},
        retencoes={t: g(f"ret_{t}") for t in FEDERAL if g(f"ret_{t}") is not None},
        outras_retencoes=g("outras_retencoes"), valor_liquido=g("valor_liquido"), items=items)
