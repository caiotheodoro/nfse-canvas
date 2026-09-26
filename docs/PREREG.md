# nfse-canvas — Pre-registration

Committed before any code under `src/` exists. Hypotheses, metrics, thresholds
and the analysis plan below are frozen at this commit. Anything decided later
goes in the **Amendments** section with a date and a reason, never by editing
the frozen text.

## Data

- ~1000 real NFS-e PDFs from accounting clients. At least 5 municipal layouts,
  many prestadores. Private. They contain sensitive personal data (patient name,
  CPF and medical procedure), which falls under LGPD art. 11.
- No external labels exist. Gold comes from a per-layout bbox parser, accepted
  only where the deterministic oracle (below) reports zero violations.
  Parser/oracle disagreements go to a manual-review bucket that is **excluded**
  from gold. The size of that bucket is reported.
- Nothing leaves the local machine until it is pseudonymized **and** the leak
  test passes (see Gate G1).

## Oracle (deterministic, no model)

Per note, where the fields are present:

1. `ret_X == round_half_up(base × rate_X, 2)` for X ∈ {PIS, COFINS, INSS, IR, CSLL}
2. `iss == round_half_up(base_calculo × aliquota, 2)`
3. `base_calculo == valor_bruto − deducoes − desconto_incondicionado`
4. `valor_liquido == valor_bruto − Σ retencoes_federais − outras_retencoes − iss_retido − desconto_condicionado − desconto_incondicionado`
5. `valor_bruto == Σ item.total` and `item.total == qtde × vl_unitario`
6. CPF/CNPJ check digits (prestador, tomador)
7. CNAE ↔ LC116 subitem compatibility (table-driven; unknown pair = not scored)
8. Date sanity: `emissao ≥ competencia month start`, `emissao ≤ impresso`

A rounding tolerance of 0.01 is allowed on rules 1–5 **only if** the profiling
step shows that a layout systematically truncates instead of rounding. Any such
exception is logged as an amendment.

## Splits

- Leave-one-layout-out: one fold per layout with ≥30 gold notes. Layouts with
  fewer notes are pooled into an "other" fold.
- Bootstrap resampling is clustered by prestador (CNPJ), with 10 000 resamples
  and 95% percentile CIs.
- Test-set signature = SHA-256 over the sorted gold fields. The signature file
  is committed (hashes only) before any model sees a test note.

## Arms (Track A: image → canonical JSON)

| id | arm |
|---|---|
| P | bbox parser (label source; its held-out-layout score is reported separately) |
| DG-pin | DiffusionGemma-26B-A4B, JSON skeleton pinned in the canvas every denoise step |
| DG-free | DiffusionGemma, same prompt, no pinning |
| AR | Gemma 4 autoregressive, same size class, grammar-constrained JSON |
| API | cheapest vision model on OpenRouter/opencode that passes a 20-note synthetic smoke test |

All model arms are inference-only and few-shot (k fixed before the test run, with
exemplars drawn from the training layouts only). There are ≥3 sampler seeds per
stochastic arm. Every per-note result is averaged over seeds before bootstrapping.

## Hypotheses

- **H1 (pinning helps).** DG-pin minus DG-free on the oracle-constraint
  satisfaction rate, pooled over held-out folds, is ≥ +5pp, and the paired
  clustered-bootstrap 95% CI excludes 0.
- **H2 (diffusion vs AR).** DG-pin vs AR on field exact-match. Two-sided. We
  report the difference and its CI. No direction is claimed in advance.
- **H3 (entropy calibrates).** Mean canvas entropy over a field's value tokens
  predicts field error (vs gold) with AUROC ≥ 0.80. Escalating the
  least-confident fields at 90% coverage cuts the number of notes with any
  oracle violation by ≥ 50%.
- **H4 (SemIf classifier).** SemIf-scored Qwen-4B-class model, input = service
  description (+ CNAE), output = LC116 subitem (gold printed on the note).
  Balanced accuracy is within 5pp of the API arm at < 1/20 of the API arm's cost
  per note, and ECE ≤ 0.05.

A hypothesis counts as supported only if every stated condition holds.
Partial results are reported as not supported, together with the numbers.

## Metrics

- Field exact match after normalization (money → Decimal, dates → ISO, IDs → digits only).
- Oracle-constraint satisfaction = the share of applicable rules that pass on the model output.
- AUROC, ECE (15 bins) and a risk-coverage curve for H3/H4.
- Cost per note (Modal GPU-seconds × list price; API tokens × list price).

## Gates

- **G1** The pseudonymization leak test passes: no original CPF, CNPJ, name,
  address or phone string appears in any exported text, JSON or OCR of any
  exported image.
- **G2** The oracle scores precision = recall = 1.0 on synthetic notes with
  injected violations.
- **G3** The Modal cost estimate is ≤ $25 before the eval run is launched.

## Amendments

### A1 — 2026-09-22 — corpus profile facts (before any model sees data)

Profile of `data/manifest.csv` (1006 PDFs, no model involved):

- 790 have a text layer; 216 are image-only (browser/scan prints). Image-only
  notes are labelled via local Apple Vision OCR + the layout parser, and enter
  gold only if oracle-clean. The same acceptance rule applies to every note, so
  OCR noise can lower the gold yield but cannot add unverified gold. Gold yield
  is reported per layout.
- Municipality × layer counts: Balneário Camboriú/text 611, São Paulo/image 146,
  Barueri 92 (74 text, 18 image), Osasco/image 50, Campinas 29, Camboriú 24,
  Joinville 11, 34 others.
- Folds (the ≥30-gold rule, applied after gold filtering): BC, SP, Barueri and
  Osasco are candidate folds; everything else goes to the pooled "other" fold.
  The final fold list is fixed when gold is frozen and is recorded here before
  any model run.
- 5 byte-identical duplicate files are collapsed before splitting.
- One prestador has 598 notes (59%). The clustered bootstrap by prestador is
  therefore mandatory, and every fold-level number reports n prestadores next
  to n notes.
- Service-code label: 629 notes print an LC116 subitem, 598 of them 4.03.
  Another ~270 print a municipal service code instead (SP 5-digit, Osasco,
  Camboriú). H4 as written is dominated by one class; see A2.

### A2 — 2026-09-22 — H4 downgraded to exploratory (decided by the author)

Reason: A1. Of the 629 LC116-labelled notes, 598 carry 4.03. After mapping the
municipal codes (SP, Osasco, Camboriú) to LC116, only ~180 unique
(prestador, description) pairs remain across 57 prestadores and ~15 classes.
At that n, the "within 5pp of API" comparison has a CI of roughly ±7pp and
cannot pass honestly.

H4 is now **exploratory**, with no confirmatory claim. The evaluation unit is a
unique (prestador, normalized description) pair. Splits are leave-prestador-out.
We report macro-F1, balanced accuracy and ECE with clustered-bootstrap CIs,
alongside the majority-class and API baselines. The mapping from municipal code
to LC116 comes from each municipality's official table, is committed as data
under `src/`, and is not tuned. H1–H3 are unchanged.

### A3 — 2026-09-22 — gold frozen, folds, rounding, clustering (before any model run)

Gold build (`python -m nfse_canvas.gold`, parser + oracle, no model):

| fold (layout) | gold | review | incomplete | prestadores in gold | core rules |
|---|---|---|---|---|---|
| Balneário Camboriú / text | 595 | 4 | 12 | 2 | all PREREG rules 1–6 |
| São Paulo / image (OCR) | 136 | 10 | 0 | 44 | iss, base_calculo, prestador_doc |
| Barueri / text | 68 | 2 | 0 | 1 | valor_liquido, items_sum, prestador_doc |
| Osasco / image (OCR) | 48 | 2 | 0 | 1 | iss, base_calculo, prestador_doc |

- **Folds are final: these 4.** Another 124 notes in 10 small layouts (Campinas 29,
  Camboriú 24, …, each under 30) get no parser and are excluded. There is no
  "other" fold. Barueri image-only (18) and SP text (9) are also excluded.
- **Rounding.** São Paulo truncates ISS. Of the 24 notes where half-up and
  truncation disagree, 22 match truncation and 0 match half-up (2 match
  neither). The SP oracle therefore uses ROUND_DOWN; every other layout keeps
  half-up. This is a per-layout mode, not the ±0.01 tolerance the frozen text
  allowed, which is stricter.
- **Oracle strength varies by layout.** The core-rule sets differ (table above).
  H1's "oracle-constraint satisfaction" is computed per layout over that
  layout's core rules, and the rule coverage per fold is reported.
- **Clustering.** 3 of 4 folds have ≤2 prestadores, so a prestador-clustered
  bootstrap is degenerate there. The pooled estimate for H1–H3 is the
  **equal-weight macro over the 4 folds**, not a note-weighted mean (one
  clinic is 70% of gold). CI: a stratified two-stage bootstrap (resample
  prestadores within each fold, then notes within each prestador), 10 000
  draws. CIs for single-prestador folds are labelled "within-prestador only".
  Cross-prestador generalization is supported only by the SP fold (44
  prestadores), and the report says so.
- **Signatures.** The frozen test signatures use HMAC-SHA256 with the local key,
  not bare SHA-256. A bare hash of fields that include a CPF would let anyone
  holding a note confirm it is in the set.

### A4 — 2026-09-22 — evaluation unit = unique gold content (before any model run)

`docs/SIGNATURES.txt` shows that many distinct PDFs share identical
oracle-verified fields. These are recurring invoices: same prestador, same
amounts, and the gold schema holds no date or number. Unique contents per fold:
BC 491/595, SP 47/136, Barueri 20/68, Osasco 46/48, for 604 units in total.

The evaluation unit is a unique (fold, signature). A model's score on a unit is
the mean over the PDFs that share that signature (and over seeds). The bootstrap
resamples units. This keeps repeated invoices from inflating n. Barueri (20
units, 1 prestador) is reported with its n and is not interpreted on its own.

### A5 — 2026-09-22 — G1 strengthened after it passed while PII still leaked

The original G1 (re-OCR each export and search it for the strings the pipeline
itself flagged) reported 0/847 leaks. An independent visual audit in a fresh
context, on 24 random exports, still found identifying data in 19 of them:
free-text company names, 0800 numbers, an unredacted QR code, verification
codes, and unlabelled fields. A self-check cannot see PII its own detector never
flagged. G1 is therefore redefined as **all** of:

1. **Flagged-string leak test** (as before): 0 of N exports contain any
   flagged original (CPF/CNPJ digits, names, codes, e-mails, phones).
2. **Positional survival test**: 0 original tokens (≥4 alphanumerics, not form
   vocabulary) from inside a wiped band reappear inside that band.
3. **Unknown-document scan**: every valid CPF/CNPJ OCR'd from any export is a
   synthetic one. None may be original, and none may be of unknown origin.
4. **Independent visual audit**: a fresh-context reviewer, given only the rules
   and not the pipeline's reasoning, inspects a new stratified random sample of
   ≥32 exports and reports 0 identifying findings. Every failed round draws a
   new sample with a new seed, so the pipeline is never tuned to one sample.

The redaction design changed from span-level replacement to **anchor-bounded
wipe bands** per layout, which fail closed: a note missing an anchor is not
exported. Inside a band, everything is wiped except form labels, bare dates and
bare amounts, and synthetic values are redrawn. Gold fields are never inside a
band, except CPF/CNPJ, which are remapped consistently in the gold.

**A5 result (2026-09-22).** The final exports pass all four parts of G1:
(1) 0/847 flagged-string leaks; (2) 0/847 band survivors; (3) 876 valid CPF/CNPJ
OCR'd from the exports, 0 original, 0 of unknown origin; (4) a fresh audit on
seed 4242 found 32/32 clean. Audit history: round 1 (seed 20260922) 19/24 had
findings; round 2 (seed 777) 16/32 had findings; round 3 found 0/32. Stated
limit: 32 clean images bound the residual per-image finding rate at ≤ ~9%
(95%, rule of three). Parts (1)–(3) cover all 847 exports, but only for the PII
classes they model. Known cosmetic over-redaction, which touches no gold
field: dates in SP header RPS lines, boilerplate words, and "Valor por Extenso".

### A6 — 2026-09-22 — G2 result; API-arm candidates and smoke-test criterion (before any model run)

- **G2 passed**: over 300 seeded notes with 1–2 injected violations, the oracle's
  flagged rule set equals the injected set exactly (precision = recall = 1.0),
  and every injectable rule is exercised. On 200 clean notes it flags 0.
  Verified by `tests/test_synth.py`.
- **API arm.** No OpenRouter key exists, so the arm runs through the author's
  opencode Zen account. Eligible models are paid, zero-retention, and accept
  images. Free tiers (their data may train models) and OpenAI/Anthropic
  endpoints (30-day retention) are excluded. Candidates in ascending price:
  deepseek-v4-flash-vision-exp ($0.14/$0.28 per M), qwen3.8-flash
  ($0.15/$0.47), gemini-3.5-flash-lite ($0.30/$2.50).
- **Smoke test (defined now, before running).** 20 synthetic notes (seeds
  10 000–10 019, generic synthetic layout). A candidate passes when ≥ 18/20
  responses parse and field exact-match is ≥ 0.80 over the Track A fields. The
  API arm is the cheapest candidate that passes. The smoke test sees no real notes.

### A7 — 2026-09-22 — arm implementation details (before any model sees a real note)

- **Output schema**: 26 `campo: valor` lines, in `src/nfse_canvas/canvas.FIELDS`
  order. The skeleton is `campo: ` (pinned), a fixed-width value slot, then `\n`
  (pinned), with EOS and padding pinned after the last field.
- **DG-pin**: a LogitsProcessor makes skeleton positions one-hot at every
  denoising step, and the first canvas is seeded with the skeleton.
  `generate()` returns the argmax canvas, so pinning has to act on the logits.
  Pinned positions carry zero entropy.
- **DG-free**: the same prompt and token budget with no processor. Output is
  parsed line by line.
- **AR**: `google/gemma-4-26B-A4B-it`, the autoregressive sibling that
  DiffusionGemma is built on. Greedy decoding under the same skeleton: keys
  forced, values free until newline or slot width. This is the "grammar-
  constrained JSON" arm, with the same constraint as DG-pin, so H2 isolates
  diffusion vs AR.
- **Few-shot, k = 1**: one synthetic exemplar (seed 999, generic synthetic
  layout, not a real municipality) with its answer, identical for all arms and
  folds. No real note appears in any prompt, which replaces the frozen text's
  "exemplars from training layouts".
- **H3 confidence** = mean final-step entropy of the denoiser distribution over
  a slot's non-blank tokens, taken before the temperature schedule.
- **Seeds**: DG arms use seeds {0, 1, 2}. AR is greedy, so one run.
- **Hardware**: Modal A100-80GB, BF16. Only `src/` and images leave the machine
  (synthetic for the smoke test, pseudonymized for eval). Gold never leaves:
  all scoring is local.

### A8 — 2026-09-22 — scored fields and H1 core rules per layout (before any model run)

Pseudonymization (A5) wipes some regions, and some gold fields are parser
defaults that the page never prints (e.g. SP desconto_incondicionado = 0).
Scoring therefore uses, per layout, only fields that are **visible on the
pseudonymized page and present in gold** (`src/nfse_canvas/eval.SCORED`), and
H1 uses only core rules computable from those fields (`eval.CORE`):

- BC: every field; core = PREREG rules 1–6 (10 rules).
- SP / Osasco: docs, valor_bruto, (deducoes), base, alíquota, ISS; core = iss,
  base_calculo, prestador_doc.
- Barueri: docs, bruto, itens_total, IR/PIS/COFINS/CSLL, líquido. **Core =
  items_sum and prestador_doc only.** The INSS amount appears only in a
  free-text line that pseudonymization wipes, so the valor_liquido rule cannot
  be checked on model output. This weakens H1 on Barueri, which is noted here
  rather than hidden.
- A core rule the model output leaves unscorable (a missing field) counts as
  **failed**. Satisfaction = passing core rules / |core|, so an empty answer
  scores 0.

### A9 — 2026-09-22 — API arm resolved (before any real note is sent to it)

The opencode Zen pay-as-you-go account had no funds. At the author's direction,
the API arm runs on the author's **OpenCode Go** plan
(`https://opencode.ai/zen/go/v1`), with an honest client user agent and a
per-run session id. The author was told that this plan's terms describe it as
meant for coding-agent traffic and chose to proceed. Zero retention was
verified for Zen paid models (A6) but **not for the Go plan**; only
pseudonymized images (G1-passed) are sent.

Smoke test, per A6 (20 synthetic notes, seeds 10 000–10 019):
deepseek-v4-flash-vision-exp parsed 4/20, EM 0.217 (fail); **qwen3.8-flash
parsed 20/20, EM 0.926 (pass)**. The API arm is qwen3.8-flash, with
temperature 0 and one run.

### A10 — 2026-09-22 — G3 budget: evaluate unique units, 2 DG seeds (decided by the author)

Synthetic smoke timings on A100-80GB: DG-free 1.5 s/note, DG-pin 10–14 s/note,
AR 22–26 s/note. The frozen design (847 PDFs, 3 DG seeds) was estimated at
about $38, which fails G3. Changes:

- **The evaluation input is one representative PDF per unique unit** (A4). The
  representative is the smallest file id among the unit's PDFs (deterministic,
  chosen without looking at any model output). That gives 604 units: BC 491,
  SP 47, Barueri 20, Osasco 46. The unit score is that single PDF's score, so
  the within-unit average from A4 no longer applies.
- **DG-pin and DG-free use seeds {0, 1}** (down from 3). AR and API run once each.
  The seed-variance check (the reconforge lesson) is weaker as a result and is
  reported as within-arm seed agreement with n = 2.
- **G3 estimate**: DG-pin 604×2×12 s ≈ 4.0 h, DG-free ≈ 0.5 h, AR 604×24 s
  ≈ 4.0 h. About 8.5 A100-h ≈ $21 plus load overhead, under $25 → **G3 passes
  on estimate**. Actual spend is tracked and any run is stopped if cumulative
  cost reaches $25.
- **Synthetic finding recorded before real runs**: pinning cost 8× the latency
  of free diffusion (tokens per forward 6.7 vs 42). Fixed-width slots force the
  model to generate filler after each value, and the filler never reaches the
  adaptive-stopping confidence threshold.

### A11 — 2026-09-23 — budget-capped continuation (decided by the author)

Modal's monthly credit was found to be already used up by other projects, so
runs were billing the author's card. All jobs were stopped at DG-free 315/287,
DG-pin 161/80, and AR 60 of 604 units, almost all BC, because units ran in
layout order. The author set a hard remaining budget of **$10.30**. Changes:

- **Ordering**: SP, Barueri, and Osasco units (113) run first for every arm,
  then the remaining BC units. The saved records are kept (resumable).
- **Per-job GPU-time caps**, checked between notes: AR 4000 s, DG-pin s0/s1
  2400 s each, DG-free s0/s1 1800 s each. That is 12 400 s ≈ $8.6 at
  $2.50/h, plus about $0.6 of model loading ≈ $9.2.
- **Consequence**: arms will cover different BC subsets. Every paired test
  (H1, H2) uses only units scored by both arms, and its n is reported. Anything
  not run under this budget is left for a later continuation on another
  provider from the same resumable files. That continuation will use the same
  code, prompts and seeds.

### A12 — 2026-09-25 — continuation on Lightning AI (author's free tier)

The Modal spend limit blocks new runs (A11). At the author's direction, the
continuation runs in the author's Lightning AI Studio on a single **RTX Pro
6000 (96 GB, Blackwell)**, interruptible where possible, BF16. The code path is
identical (`nfse_canvas.arms.runner`, shared with the Modal app) and so are the
prompts, seeds, and resume files. Only pseudonymized unit images (G1-passed),
the unit manifest, code, and prior run outputs are copied there.

- **Priority**: the 113 non-BC units for DG-pin s0/s1, DG-free s0/s1 and AR, then
  BC if credit remains.
- **Hardware differs from the BC runs (A100)**. Every paired comparison is
  within-unit, and every non-BC unit runs entirely on the new hardware for all
  DG/AR arms, so no pair mixes hardware. Per-fold tables note the hardware.
  Latency is reported per hardware and never pooled.

### A13 — 2026-09-26 — final coverage

The Lightning continuation completed DG-pin, DG-free (seeds 0 and 1) and AR on **all
113 non-BC units**. BC is covered for the first units in `units.jsonl` order. That
order is by HMAC signature, so the BC subset is effectively a hash-random sample:
DG-pin 320, DG-free 315, AR 280 of 491. No units were chosen by outcome. H1–H3 are
evaluated on all paired units available (n reported).
