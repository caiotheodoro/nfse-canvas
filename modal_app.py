"""Model arms on Modal. Only src/ (code) and pseudonymized or synthetic images leave the machine.

  uv run modal run modal_app.py::download            # CPU: fetch weights into the cache volume
  uv run modal run modal_app.py::smoke               # synthetic images only: timing for gate G3
  uv run modal run --detach modal_app.py::eval_run --arm dg-pin --seed 0 --manifest runs/manifest.jsonl
"""
from __future__ import annotations

import io
import json
import time
from pathlib import Path

import modal

DG_ID = "google/diffusiongemma-26B-A4B-it"
AR_ID = "google/gemma-4-26B-A4B-it"
GPU = "A100-80GB"
ROOT = Path(__file__).resolve().parent

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.8.0", "torchvision==0.23.0", "transformers==5.17.0", "accelerate", "pillow", "huggingface_hub")
    .env({"PYTHONPATH": "/workspace/src", "HF_HUB_ENABLE_HF_TRANSFER": "0"})
    .add_local_dir(ROOT / "src", remote_path="/workspace/src", ignore=["__pycache__"])
)
app = modal.App("nfse-canvas")
hf_cache = modal.Volume.from_name("nfse-hf-cache", create_if_missing=True)
runs = modal.Volume.from_name("nfse-runs", create_if_missing=True)
VOLS = {"/root/.cache/huggingface": hf_cache, "/runs": runs}


@app.function(image=image, volumes=VOLS, timeout=60 * 60 * 2, cpu=4, memory=8192)
def download():
    from huggingface_hub import snapshot_download

    for rid in (DG_ID, AR_ID):
        snapshot_download(rid)
        hf_cache.commit()
        print("cached", rid)


def _img(uid: str) -> bytes:
    return (Path("/runs/imgs") / f"{uid}.png").read_bytes()


def _pil(png: bytes):
    from PIL import Image

    return Image.open(io.BytesIO(png)).convert("RGB")


class _Base:
    model_id: str

    def _load(self, cls_name: str):
        import torch
        import transformers
        from transformers import AutoProcessor

        self.torch = torch
        self.proc = AutoProcessor.from_pretrained(self.model_id)
        self.tok = self.proc.tokenizer
        cls = getattr(transformers, cls_name)
        self.model = cls.from_pretrained(self.model_id, dtype=torch.bfloat16, device_map="cuda").eval()

    def _inputs(self, png: bytes):
        from nfse_canvas.arms.prompt import messages

        return self.proc.apply_chat_template(messages(_pil(png)), add_generation_prompt=True, tokenize=True,
                                             return_dict=True, return_tensors="pt").to("cuda")

    def _encode(self, s: str) -> list[int]:
        return self.tok.encode(s, add_special_tokens=False)

    def _fields(self):
        from nfse_canvas.canvas import FIELDS

        return [(n, w) for n, _, w in FIELDS]

    def _write(self, out: str, rec: dict):
        p = Path("/runs") / out
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def _done(self, out: str) -> set[str]:
        p = Path("/runs") / out
        return {json.loads(l)["id"] for l in open(p)} if p.exists() else set()


@app.cls(image=image, gpu=GPU, volumes=VOLS, timeout=60 * 60 * 6, scaledown_window=120)
class DG(_Base):
    model_id = DG_ID

    @modal.enter()
    def load(self):
        self._load("DiffusionGemmaForBlockDiffusion")

    def _one(self, png: bytes, arm: str, seed: int) -> dict:
        from transformers import LogitsProcessorList

        from nfse_canvas.canvas import PinProcessor, Skeleton, slot_entropy

        torch = self.torch
        inputs = self._inputs(png)
        plen = inputs["input_ids"].shape[1]
        eos = self.model.generation_config.eos_token_id
        eos = eos[0] if isinstance(eos, list) else eos
        sk = Skeleton.build(self._fields(), self._encode, eos=eos, pad=self.tok.pad_token_id,
                            canvas_length=self.model.config.canvas_length)
        torch.manual_seed(seed)
        g = torch.Generator().manual_seed(seed)
        kw = dict(max_new_tokens=len(sk.tokens), return_dict_in_generate=True)
        proc = None
        if arm == "dg-pin":
            proc = PinProcessor(sk, prompt_len=plen)
            kw.update(logits_processor=LogitsProcessorList([proc]),
                      decoder_input_ids=sk.initial_canvas(self.model.config.text_config.vocab_size, g).to("cuda"))
        t0 = time.time()
        with torch.inference_mode():
            out = self.model.generate(**inputs, **kw)
        dt = time.time() - t0
        gen = out.sequences[0, plen:].tolist()
        dec = lambda ids: self.tok.decode(ids, skip_special_tokens=True)
        rec = {"arm": arm, "seed": seed, "seconds": dt, "prompt_tokens": plen,
               "text": dec(gen), "tokens_per_forward": float(out.tokens_per_forward.float().mean())
               if getattr(out, "tokens_per_forward", None) is not None else None}
        if proc is not None:
            rec["slots"] = {n: dec([gen[p] for p in pos if p < len(gen)]) for n, pos in sk.slots.items()}
            rec["slot_entropy"] = slot_entropy(proc, sk, gen, dec)
        return rec

    @modal.method()
    def run(self, items: list, arm: str, seed: int, out: str, deadline_s: float | None = None) -> int:
        done = self._done(out)
        n = 0
        t_start = time.time()
        for item in items:
            if deadline_s is not None and time.time() - t_start > deadline_s:
                print(f"deadline reached after {n} notes; stopping cleanly (resumable)")
                break
            uid, png = item if isinstance(item, (tuple, list)) else (item, _img(item))
            if uid in done:
                continue
            self._write(out, {"id": uid, **self._one(png, arm, seed)})
            n += 1
            if n % 10 == 0:
                runs.commit()
        runs.commit()
        return n


@app.cls(image=image, gpu=GPU, volumes=VOLS, timeout=60 * 60 * 6, scaledown_window=120)
class AR(_Base):
    model_id = AR_ID

    @modal.enter()
    def load(self):
        self._load("AutoModelForImageTextToText")

    def _one(self, png: bytes, seed: int) -> dict:
        from transformers import LogitsProcessorList

        from nfse_canvas.arms.ar import ARSkeletonProcessor, skeleton_segments

        inputs = self._inputs(png)
        plen = inputs["input_ids"].shape[1]
        eos = self.model.generation_config.eos_token_id
        eos = eos[0] if isinstance(eos, list) else eos
        segs = skeleton_segments(self._fields(), self._encode)
        budget = sum(len(a) if k == "pin" else a for k, a in segs) + 1
        proc = ARSkeletonProcessor(segs, prompt_len=plen, eos=eos)
        t0 = time.time()
        with self.torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=budget, do_sample=False,
                                      logits_processor=LogitsProcessorList([proc]))
        dt = time.time() - t0
        return {"arm": "ar", "seed": seed, "seconds": dt, "prompt_tokens": plen,
                "text": self.tok.decode(out[0, plen:], skip_special_tokens=True)}

    @modal.method()
    def run(self, items: list, arm: str, seed: int, out: str, deadline_s: float | None = None) -> int:
        done = self._done(out)
        n = 0
        t_start = time.time()
        for item in items:
            if deadline_s is not None and time.time() - t_start > deadline_s:
                print(f"deadline reached after {n} notes; stopping cleanly (resumable)")
                break
            uid, png = item if isinstance(item, (tuple, list)) else (item, _img(item))
            if uid in done:
                continue
            self._write(out, {"id": uid, **self._one(png, seed)})
            n += 1
            if n % 10 == 0:
                runs.commit()
        runs.commit()
        return n


def _synth_items(seeds):
    import sys

    sys.path.insert(0, str(ROOT / "src"))
    from nfse_canvas.synth import generate, render

    items = []
    for s in seeds:
        buf = io.BytesIO()
        render(generate(seed=s)).save(buf, format="PNG")
        items.append((f"synth-{s}", buf.getvalue()))
    return items


@app.local_entrypoint()
def smoke(n: int = 3):
    """Synthetic-only timing run for gate G3. No real (even pseudonymized) data is sent."""
    items = _synth_items(range(10000, 10000 + n))
    tag = time.strftime("%Y%m%d-%H%M%S")
    for arm in ("dg-pin", "dg-free"):
        print(arm, DG().run.remote(items, arm, 0, f"smoke/{tag}-{arm}.jsonl"))
    print("ar", AR().run.remote(items, "ar", 0, f"smoke/{tag}-ar.jsonl"))
    print("tag", tag)


@app.local_entrypoint()
def eval_run(arm: str, seed: int = 0, units: str = "data/units.jsonl", deadline_s: float = 0.0):
    """Pseudonymized unit images must already be on the volume at /imgs (G1-passed exports only).

    Non-BC folds run first (A11) so a budget-capped run still covers every fold.
    """
    rows = [json.loads(l) for l in open(units)]
    rows.sort(key=lambda r: r["layout"].startswith("BALNEARIO"))  # stable: non-BC first
    ids = [r["id"] for r in rows]
    out = f"eval/{arm}-s{seed}.jsonl"
    worker = AR() if arm == "ar" else DG()
    call = worker.run.spawn(ids, arm, seed, out, deadline_s or None)
    print(f"spawned {arm} seed={seed} n={len(ids)} -> {out} ({call.object_id})")
