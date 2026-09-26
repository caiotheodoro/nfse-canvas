# nfse-canvas

A pre-registered test of whether pinning a fixed answer template into
[DiffusionGemma](https://huggingface.co/google/diffusiongemma-26B-A4B-it) makes invoice extraction more
consistent. It does not. The real data is private; the method, the checker and a synthetic dataset are public.

| | |
|---|---|
| **H1, pinning helps** | −0.018, 95% CI [−0.053, +0.014], n=428 units across 4 municipal layouts. Not supported |
| **One-layout pilot** | +0.130, CI [+0.093, +0.167], n=161. The same test, pointing the other way |
| **H2, diffusion vs autoregressive** | Gemma 4 26B-A4B under the same template beats pinned DiffusionGemma by 11.1 points of field exact match |
| **H3, entropy flags errors** | AUROC 0.661 against a bar of 0.80. Not supported |
| **Cost of pinning** | 8.0 s vs 0.9 s per note (RTX Pro 6000); 9.6 s vs 3.8 s (A100) |
| **Dataset** | [`caiotheodoro/nfse-synth`](https://huggingface.co/datasets/caiotheodoro/nfse-synth): 10,000 synthetic NFS-e, 4 layout families, exact violation labels |

Write-up: [`docs/blog-nfse-canvas.md`](docs/blog-nfse-canvas.md). Protocol and every amendment:
[`docs/PREREG.md`](docs/PREREG.md). Aggregate results: [`docs/RESULTS.md`](docs/RESULTS.md). Attacks on
the claims, including disclosed mistakes: [`docs/RED-TEAM.md`](docs/RED-TEAM.md).

## What is here

| module | job |
|---|---|
| `oracle` | Deterministic NFS-e rules: withholdings, ISS (per-layout rounding), base, net, items, CPF/CNPJ check digits |
| `synth` | Seeded generator with exact violation injection; four layout families; the dataset builder |
| `canvas` | Pinned-skeleton logits processor for DiffusionGemma, slot parsing, per-slot entropy |
| `arms` | Autoregressive skeleton processor, shared prompt, API arm, provider-neutral runner |
| `eval` | Per-layout scoring, macro-over-layouts two-stage bootstrap, H1–H3 report |
| `parse`, `profile`, `gold` | Geometric label→value parsers and gold building (need the private corpus) |
| `pseudo` | Anchored wipe-band pseudonymization and the four-part leak gate (needs the private corpus) |

## Run

```bash
uv sync --extra dev
uv run pytest -q                                   # 132 tests; no private data needed
PYTHONPATH=src uv run python -m nfse_canvas.synth.dataset --out release/nfse-synth --per-family 2500
```

The dataset build is byte-identical for the same arguments. The model arms run on any single GPU with
≥ 80 GB (`run_plan.py`) or on Modal (`modal_app.py`); they expect the private pseudonymized images, which
are not distributed.

## Privacy

The 1,006 real invoices are accounting-client data under LGPD art. 11 and are never published, pseudonymized
or not. Nothing in this repository is derived from them except aggregate numbers and HMAC signatures
(`docs/SIGNATURES.txt`, keyed with a secret that is not in the repository).

## License

Code: Apache-2.0. Dataset: CC BY 4.0. Bundled font: DejaVu license (`src/nfse_canvas/synth/fonts/LICENSE_DEJAVU`).
