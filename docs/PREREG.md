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

(none yet)
