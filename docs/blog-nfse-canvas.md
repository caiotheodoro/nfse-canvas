# DiffusionGemma, pinned: a pre-registered null on 604 real invoices

I pinned a fixed answer template into [DiffusionGemma](https://huggingface.co/google/diffusiongemma-26B-A4B-it) and asked it to read Brazilian service invoices. The field names stay fixed in the canvas; the model only denoises the value slots. Across four municipal layouts and 428 paired units, pinning moved rule consistency by −0.018, 95% CI [−0.053, +0.014]. Pre-registered bar: +0.05 with the CI above zero. Not supported. It also cost latency: 8.0 seconds per note pinned against 0.9 unpinned on an RTX Pro 6000, and 9.6 against 3.8 on an A100. The autoregressive sibling, [Gemma 4 26B-A4B](https://huggingface.co/google/gemma-4-26B-A4B-it), decoding under the same template, beat the pinned diffusion model by 11.1 points of field exact match, CI [−0.139, −0.088], n=393. A cheap hosted model, qwen3.8-flash, scored between 0.883 and 1.000 on every layout.

One layout earlier, the same test said the opposite. On Balneário Camboriú alone, with the same arms and the same scorer, pinning scored +0.130, CI [+0.093, +0.167], n=161. Supported, by the script's own label. That pilot existed only because my GPU runs processed units in layout order and ran out of budget one layout in. The pre-registered test across all four layouts is the null above.

## The problem

The dataset is 1,006 NFS-e PDFs from an accounting practice. NFS-e is the *Nota Fiscal de Serviço eletrônica*, the municipal invoice every Brazilian service provider issues. The notes are client data, and most of them are clinic invoices that name a patient, a CPF and a procedure. That puts them under LGPD article 11, the health-data clause. Nothing leaves the laptop until it is pseudonymized, and the real set will never be published.

Two properties of these files decided the design. The first: 790 have a text layer and 216 are image-only prints or scans, and the text layer is useless as it stands. Labels and values come out of the PDF in scrambled reading order: `Alíquota` on one line, `2,0000%` three lines later, the patient's name floating free of its label. The second property is the useful one. Every note checks itself. Federal withholdings are the base times a printed rate. ISS is the base times the municipal rate. The net amount is the gross minus the withholdings. CPF and CNPJ carry check digits. On the first file I opened, 230.00 at those rates gives 1.50, 6.90, 3.45, 2.30 and 4.60, and 230.00 minus the withholdings is the printed 215.85.

That is roughly ten deterministic constraints per note. A program can compute them. No judge model has to argue about them.

## The benchmark

**Oracle-accepted gold.** I wrote a geometric parser per layout, binding values to labels by position instead of reading order, and accepted a note into gold only when the parser output passed every core rule for its layout. 847 of the 1,006 PDFs made it. Twelve were incomplete sub-layouts, 18 broke a rule and went to a review bucket, 124 sat in layouts I wrote no parser for, and 5 were byte-identical duplicates. The oracle itself was checked before it checked anything: on 300 synthetic notes with one or two injected violations, it recovered exactly the injected set on all 300.

The oracle also found something I did not put in. São Paulo truncates ISS instead of rounding it. On the 24 São Paulo notes where half-up and truncation give different cents, 22 match truncation and none match half-up. That is now a per-layout rounding mode, logged as an amendment before any model ran.

**Units, not PDFs.** One prestador — the service provider — issued 598 of the 1,006 notes, and in gold two prestadores in one city account for 595 of 847. Many of those are recurring monthly invoices with identical verified fields. Counting every PDF would inflate n and shrink every interval. The evaluation unit is a unique gold content per layout, which collapses 847 PDFs to 604 units: 491 in Balneário Camboriú, 47 in São Paulo, 20 in Barueri, 46 in Osasco. The headline estimate is an equal-weight mean over the four layouts, not a note-weighted one, and the bootstrap resamples prestadores inside each layout before it resamples units. Three of the four layouts have one or two prestadores, so their intervals are within-prestador only, and the write-up says so wherever it matters.

**Pre-registered.** [`PREREG.md`](PREREG.md) was committed before any code under `src/` existed. It carries four hypotheses and thirteen dated amendments. H1: pinning raises oracle-rule satisfaction by at least five points. H2: pinned diffusion against the autoregressive sibling, two-sided, no direction claimed. H3: per-slot entropy predicts field errors well enough that escalating the least confident 10% of fields cuts the notes with any violation in half. H4, the service-code classifier, was downgraded to exploratory once the profile showed 598 of 629 labelled notes in one class.

## The gates that lied

The privacy gate passed while the images still leaked. The first leak test re-OCR'd every exported image and searched it for the strings the pipeline had flagged: names, CPFs, CNPJs, codes. It reported 0 leaks on 847 images. A reviewer in a fresh context, given only the rules, then looked at 24 random exports and found identifying data on 19 of them. There were company names in free-text boxes, 0800 numbers, an untouched QR code on every Osasco note, and verification codes that let anyone pull the original invoice from the city hall site. The test had searched for what the detector flagged. It had no way to see what the detector missed.

I was proud of that 0/847. The redesign threw away span-level replacement and wiped whole blocks per layout, anchored on section headers so they follow the page when the layout drifts, and it fails closed when an anchor is missing. Round two found 16 of 32 still dirty. Round three, on a new random seed, found 0 of 32. The final gate is four checks: the flagged-string search, a positional check that no original token survives inside a wiped band, a scan confirming that all 876 valid CPF/CNPJ numbers in the exports are synthetic, and the fresh-context audit.

The one-layout pilot lied by being the only data I had. When Modal's spend limit stopped the runs, the diffusion and autoregressive arms had covered Balneário Camboriú and nothing else. The report printed "supported" next to +0.130. That label was mechanical. The hypothesis was about a mean over four held-out layouts, and I had one layout with two prestadores. The continuation on a second provider covered all 113 units in the other three layouts, and in every one of them pinning lost on rule consistency:

| layout | units | prestadores | pinned EM | free EM | pinned rules | free rules |
|---|---|---|---|---|---|---|
| Balneário Camboriú | 320 / 315 | 2 | 0.856 | 0.769 | 0.766 | 0.641 |
| São Paulo | 47 | 16 | 0.930 | 0.974 | 0.876 | 0.954 |
| Barueri | 20 | 1 | 0.589 | 0.350 | 0.787 | 0.863 |
| Osasco | 46 | 1 | 0.926 | 0.938 | 0.924 | 0.967 |

Balneário Camboriú is the one layout where pinning helps on both measures. Barueri shows the split cleanly: pinning more than doubles field exact match there and still breaks more rules. Balneário Camboriú is also where the pilot came from.

A perfect field score sat next to a failing rule score. The first full report had qwen3.8-flash at 1.000 field exact match in São Paulo and 0.667 rule satisfaction. A model cannot get every field right and break a rule — unless the rule needs a field the page never prints. It did. The base-of-calculation rule subtracts the unconditional discount, which São Paulo and Osasco do not print; gold carried the parser's zero, the model correctly wrote `null`, and my own "unscorable counts as failed" amendment turned a correct answer into a failure. The fix fills unprinted inputs with the same zero gold uses. It came after the analysis freeze, so it is disclosed in [`RED-TEAM.md`](RED-TEAM.md) with its reason; the Balneário Camboriú numbers do not change.

## Why pinning costs

DiffusionGemma's `generate()` returns the argmax canvas, not the accepted canvas, so seeding the first canvas with the template does not keep it there. The pinning in this study is a logits processor that makes every template position a one-hot at every denoising step. Sampling, argmax and the entropy-bound acceptance rule then all agree on the template token, and the pinned positions add zero entropy to the acceptance budget. On a random-weight copy of the model, run through the real generation loop across two canvases, every pinned token survives.

The cost is the slots. A fixed-width slot is wider than most values, so the model has to decide what goes after `230,00` for the rest of the slot, and it invents filler — `\u00a` fragments, stray newlines. Those positions never become confident, so the adaptive stopping rule keeps denoising. Across roughly 830 generations per arm on the real notes, the median tokens per forward pass was 20.0 unpinned and 7.2 pinned. Pinning makes the model more repeatable without making it more right: seed-to-seed agreement was 0.899 pinned against 0.870 free.

H3 failed on both criteria. Final-step slot entropy separated wrong fields from right ones at AUROC 0.661 over 15,462 field instances, against a bar of 0.80. Sending the least confident 10% of fields to a human cut the units with any core violation by 13.7%, against a bar of 50%.

## What worked

The oracle worked. It labelled 847 notes without anyone typing a field. It caught a municipal rounding convention. It exposed a scoring bug by producing a number that could not be true. Paired with a cheap hosted model it is most of a product. qwen3.8-flash reads three of the four layouts at 0.993 field exact match or better, using a median of 5,438 input and 860 output tokens per note, about $0.0012 at Zen list price, and the oracle can check every one of its outputs without a label. I have not measured how many of its errors the oracle catches.

## Decisions that cost me

The design took thirteen amendments after the first commit, each dated in `PREREG.md` with its reason. Three cost the most. Three of four layouts turned out to have one or two prestadores, which made a prestador-clustered bootstrap degenerate; the estimator became a macro over layouts, fixed before any model ran. The first budget estimate came in over the $25 gate, so the design dropped from 847 PDFs and three seeds to 604 units and two seeds. Then Modal's spend limit stopped the runs partway, because the month's credit had mostly gone to other projects. The last two are why the pilot existed at all.

I looked at partial results once, mid-run, after the analysis code was committed. Nothing in scoring changed after that commit except the disclosed bug fix. On Balneário Camboriú, some pinned seeds ran on an A100 and some on an RTX Pro 6000 while the unpinned arm ran on the A100 only. I did not measure what that does.

## Honest limits

This is one practice's clients. Barueri and Osasco have one prestador each, Balneário Camboriú has two, and those two are 70% of gold. Cross-prestador generalization rests on São Paulo alone, with 16 prestadores in the evaluated units.

The labels come from my parser, accepted by my oracle. A parse error that stays consistent across every dependent field survives into gold. That is hard to do in Balneário Camboriú, which has ten core rules. In São Paulo and Osasco there are three, so gold there is weaker.

The models saw pseudonymized images. Redrawn CPF and CNPJ text is cleaner than the scan around it, which likely flatters document fields on the image-only layouts. The results describe pseudonymized invoices.

Balneário Camboriú is a hash-ordered subset, not the full 491. There are two seeds, one slot-width design, and one synthetic exemplar in the prompt. A better slot design might rescue pinning — padding-aware widths, or a model trained to fill slots. I did not run it.

## What it is for

The real invoices stay private. Everything else is built to be published. NFS-e Synth is 10,000 synthetic invoices in four layout families modelled on the structure of these four municipal forms, with no logos and every page watermarked `SINTÉTICA — SEM VALOR FISCAL`. The São Paulo family truncates ISS. 1,998 notes carry injected violations. The published gold reproduces the published violation labels on all 10,000 rows. Same arguments, same bytes. With it ship the oracle, the synthetic generator, the pinning processor and the leak gate.

Next is the run the null points at. Train a small vision model on the synthetic set only, then score it on the 604 private units with the same oracle and the same layouts. That measures transfer from synthetic data to real invoices without publishing a single real one.

Protocol: [`PREREG.md`](PREREG.md)
Results: [`RESULTS.md`](RESULTS.md)
Threats: [`RED-TEAM.md`](RED-TEAM.md)
