<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/mark-dark.svg">
    <img src="docs/assets/mark-light.svg" alt="" width="72" height="72" align="absmiddle">
  </picture>
  &nbsp;nfse-canvas
</h1>

<p align="center"><strong>Pinning an answer template into a text-diffusion model did not make invoice extraction more consistent.<br>
H1: −0.018, 95% CI [−0.053, +0.014], n=428. Pre-registered, not supported.</strong></p>

<p align="center">
  <a href="https://huggingface.co/datasets/caiotheodoro/nfse-synth"><img src="https://img.shields.io/badge/dataset-nfse--synth-666660?style=flat-square&amp;labelColor=111111" alt="dataset: nfse-synth on Hugging Face"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-666660?style=flat-square&amp;labelColor=111111" alt="python 3.11 or newer"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-666660?style=flat-square&amp;labelColor=111111" alt="license: Apache-2.0"></a>
</p>

<p align="center"><a href="#results"><strong>Results</strong></a> · <a href="#run">Run</a> · <a href="#limits">Limits</a> · <a href="#privacy">Privacy</a> · <a href="#what-is-here">What is here</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.svg">
    <img src="docs/assets/hero-light.svg" alt="Two rows of sixteen cells, the two arms of the test. Top row: six solid cells labelled field names, pinned, then ten hollow cells labelled values, left to the model. Bottom row, labelled nothing pinned: all sixteen cells are hollow. Both rows end at the same vertical rule, labelled −0.018, not supported." width="880">
  </picture>
</p>

A pre-registered test of whether pinning a fixed answer template into
[DiffusionGemma](https://huggingface.co/google/diffusiongemma-26B-A4B-it) makes invoice extraction more
consistent. It does not. The real data is private; the method, the checker and a synthetic dataset are public.

Pinning writes the field names into the canvas and holds them fixed at every denoising step, so the model
fills only the values. The picture shows the two arms of H1: the template pinned (top) and the same canvas
left free (bottom).

## Results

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

## Run

```bash
uv sync --extra dev
uv run pytest -q                                   # 132 tests; no private data needed
PYTHONPATH=src uv run python -m nfse_canvas.synth.dataset --out release/nfse-synth --per-family 2500
```

The dataset build is byte-identical for the same arguments. The model arms run on any single GPU with
≥ 80 GB (`run_plan.py`) or on Modal (`modal_app.py`); they expect the private pseudonymized images, which
are not distributed.

## Limits

- One slot-width configuration was tested. A negative H1 does not rule out pinning with adaptive widths.
- The result says nothing about layouts beyond these four municipalities, or about unpseudonymized images.
- Barueri and Osasco have one service provider each, so their intervals are within-provider only.
- The model arms cannot be rerun from this repository alone: the images they read stay private.

Each attack and what stays open is in [`docs/RED-TEAM.md`](docs/RED-TEAM.md).

## Privacy

The 1,006 real invoices are accounting-client data under LGPD art. 11 and are never published, pseudonymized
or not. Nothing in this repository is derived from them except aggregate numbers and HMAC signatures
(`docs/SIGNATURES.txt`, keyed with a secret that is not in the repository).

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

## License

Code: Apache-2.0. Dataset: CC BY 4.0. Bundled font: DejaVu license (`src/nfse_canvas/synth/fonts/LICENSE_DEJAVU`).
