"""Provider-neutral model runners (DG-pin, DG-free, AR). Used by modal_app.py and run_local.py.

Only pseudonymized unit images are read; results append to a resumable JSONL.
"""
from __future__ import annotations

import io
import json
import time
from pathlib import Path

DG_ID = "google/diffusiongemma-26B-A4B-it"
AR_ID = "google/gemma-4-26B-A4B-it"


def _pil(png: bytes):
    from PIL import Image

    return Image.open(io.BytesIO(png)).convert("RGB")


class Runner:
    model_id: str
    cls_name: str

    def __init__(self, device: str = "cuda"):
        import torch
        import transformers
        from transformers import AutoProcessor

        self.torch, self.device = torch, device
        self.proc = AutoProcessor.from_pretrained(self.model_id)
        self.tok = self.proc.tokenizer
        self.model = getattr(transformers, self.cls_name).from_pretrained(
            self.model_id, dtype=torch.bfloat16, device_map=device).eval()

    def _inputs(self, png: bytes):
        from nfse_canvas.arms.prompt import messages

        return self.proc.apply_chat_template(messages(_pil(png)), add_generation_prompt=True, tokenize=True,
                                             return_dict=True, return_tensors="pt").to(self.device)

    def _encode(self, s: str) -> list[int]:
        return self.tok.encode(s, add_special_tokens=False)

    def _eos(self) -> int:
        eos = self.model.generation_config.eos_token_id
        return eos[0] if isinstance(eos, list) else eos

    @staticmethod
    def _fields():
        from nfse_canvas.canvas import FIELDS

        return [(n, w) for n, _, w in FIELDS]

    def one(self, png: bytes, arm: str, seed: int) -> dict:
        raise NotImplementedError

    def run(self, ids: list[str], img_dir: str, arm: str, seed: int, out: str,
            deadline_s: float | None = None, on_commit=None) -> int:
        p = Path(out)
        p.parent.mkdir(parents=True, exist_ok=True)
        done = {json.loads(l)["id"] for l in open(p)} if p.exists() else set()
        n, t0 = 0, time.time()
        for uid in ids:
            if uid in done:
                continue
            if deadline_s is not None and time.time() - t0 > deadline_s:
                print(f"deadline reached after {n} notes; stopping cleanly (resumable)", flush=True)
                break
            rec = self.one((Path(img_dir) / f"{uid}.png").read_bytes(), arm, seed)
            with open(p, "a") as f:
                f.write(json.dumps({"id": uid, **rec}, ensure_ascii=False) + "\n")
            n += 1
            if on_commit and n % 10 == 0:
                on_commit()
        if on_commit:
            on_commit()
        return n


class DGRunner(Runner):
    model_id, cls_name = DG_ID, "DiffusionGemmaForBlockDiffusion"

    def one(self, png: bytes, arm: str, seed: int) -> dict:
        from transformers import LogitsProcessorList

        from nfse_canvas.canvas import PinProcessor, Skeleton, slot_entropy

        torch = self.torch
        inputs = self._inputs(png)
        plen = inputs["input_ids"].shape[1]
        sk = Skeleton.build(self._fields(), self._encode, eos=self._eos(), pad=self.tok.pad_token_id,
                            canvas_length=self.model.config.canvas_length)
        torch.manual_seed(seed)
        g = torch.Generator().manual_seed(seed)
        kw = dict(max_new_tokens=len(sk.tokens), return_dict_in_generate=True)
        proc = None
        if arm == "dg-pin":
            proc = PinProcessor(sk, prompt_len=plen)
            kw.update(logits_processor=LogitsProcessorList([proc]),
                      decoder_input_ids=sk.initial_canvas(self.model.config.text_config.vocab_size, g).to(self.device))
        t0 = time.time()
        with torch.inference_mode():
            out = self.model.generate(**inputs, **kw)
        dt = time.time() - t0
        gen = out.sequences[0, plen:].tolist()
        dec = lambda ids: self.tok.decode(ids, skip_special_tokens=True)
        tpf = getattr(out, "tokens_per_forward", None)
        rec = {"arm": arm, "seed": seed, "seconds": dt, "prompt_tokens": plen, "text": dec(gen),
               "tokens_per_forward": float(tpf.float().mean()) if tpf is not None else None}
        if proc is not None:
            rec["slots"] = {n: dec([gen[p] for p in pos if p < len(gen)]) for n, pos in sk.slots.items()}
            rec["slot_entropy"] = slot_entropy(proc, sk, gen, dec)
        return rec


class ARRunner(Runner):
    model_id, cls_name = AR_ID, "AutoModelForImageTextToText"

    def one(self, png: bytes, arm: str, seed: int) -> dict:
        from transformers import LogitsProcessorList

        from nfse_canvas.arms.ar import ARSkeletonProcessor, skeleton_segments

        inputs = self._inputs(png)
        plen = inputs["input_ids"].shape[1]
        segs = skeleton_segments(self._fields(), self._encode)
        budget = sum(len(a) if k == "pin" else a for k, a in segs) + 1
        proc = ARSkeletonProcessor(segs, prompt_len=plen, eos=self._eos())
        t0 = time.time()
        with self.torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=budget, do_sample=False,
                                      logits_processor=LogitsProcessorList([proc]))
        dt = time.time() - t0
        return {"arm": "ar", "seed": seed, "seconds": dt, "prompt_tokens": plen,
                "text": self.tok.decode(out[0, plen:], skip_special_tokens=True)}


def ordered_ids(units_path: str) -> list[str]:
    """Non-BC folds first (PREREG A11), then BC, stable within each group."""
    rows = [json.loads(l) for l in open(units_path)]
    rows.sort(key=lambda r: r["layout"].startswith("BALNEARIO"))
    return [r["id"] for r in rows]
