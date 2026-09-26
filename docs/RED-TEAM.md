# RED-TEAM: attacks on this study's own claims

Written while the eval runs were in flight, before the final numbers were known.
Each item states the attack, what the design does about it, and what remains open.

## 1. The gold labels are not independent of the method family

**Attack.** Gold is "parser output that passes the oracle". A note whose
parser output is wrong but still self-consistent enters gold. Model outputs are
then scored against a wrong label.
**Mitigation.** The oracle's internal constraints mean one misread value
usually breaks at least one rule. A parse error has to be *consistent across
dependent fields* to survive: for example, a misread base that also has matching
misreads of ISS, retentions, and the net amount.
**Open.** For SP and Osasco (3 core rules) the oracle is much weaker than for BC
(10 rules). A misread field outside every core rule (e.g. SP tomador_doc) is
unverified gold. Its only check is the CPF/CNPJ check digit.

## 2. Near-duplicate notes and one dominant clinic

**Attack.** 595 of 847 gold PDFs come from 2 prestadores of one clinic
group, and many are recurring invoices.
**Mitigation.** Evaluation units are unique contents (A4/A10), the pooled
estimate is a macro over folds (A3), and a two-stage bootstrap resamples
prestadores. Cross-prestador generalization rests only on SP (44 prestadores).
**Open.** Barueri and Osasco have one prestador each. Their CIs are
within-prestador only. BC has 2 prestadores, so its between-prestador resampling
has almost no support.

## 3. Pseudonymization changes the task

**Attack.** Models see redrawn blocks (plain Arial on white), wiped free
text, and synthetic names. Those regions are easier or harder to read than the
originals. Results describe pseudonymized NFS-e, not raw ones.
**Mitigation.** Gold fields sit outside wiped bands, except CPF/CNPJ, which are
redrawn (A5/A8). All arms see identical images.
**Open.** Redrawn CPF/CNPJ text is cleaner than the scan around it, which
likely inflates doc-field accuracy on image layouts. Barueri's INSS amount is
unreadable, which removes the net-amount rule there (A8).

## 4. The skeleton design is not neutral between arms

**Attack.** Fixed-width slots (A7) are what pinning *means*, but slot width
choices were made by the author. Too-wide slots force filler, and on synthetic
data pinning was 8× slower (A10). H1 may be measuring "this particular slot
design", not "pinning".
**Open.** Only one slot-width configuration was tested. A negative H1 does not
rule out pinning with adaptive widths or padding-aware training.

## 5. The AR arm is also constrained, so H2 is not "AR vs diffusion in the wild"

**Attack.** AR decodes under the same skeleton, greedily. Free AR JSON might
behave differently.
**Stance.** This is deliberate: H2 isolates the decoding paradigm under equal
constraints. It does not claim anything about unconstrained AR.

## 6. The API arm is not comparable in size or data policy

**Attack.** qwen3.8-flash is a different, larger, proprietary-serving model,
reached through a subscription plan whose retention was not verified (A9). Its
advantage cannot be attributed to any design choice here.
**Stance.** It is an anchor for "what a cheap hosted model does", not a
controlled comparison.

## 7. Few-shot exemplar is synthetic and in a different layout

**Attack.** The exemplar (A7) teaches format, not layout. A real-layout
exemplar might help every arm, and more so the weaker ones.
**Open.** Not tested.

## 8. Analyst saw partial results mid-run

**Fact.** After the report code was written and committed (11d868a), a dry run
over partial BC-only results (DG-pin 40 units, DG-free 112, AR 15, API 19) was
viewed. It showed H1 and H3 trending "not supported". **No scoring, metric,
threshold, or run parameter was changed after that commit.** Anything that
differs from 11d868a in `src/nfse_canvas/eval/` is a bug fix and is listed here
with its reason.

**Bug fix after the freeze (disclosed).** The SP and Osasco `base_calculo` rule
needs `desconto_incondicionado` (and Osasco also `deducoes`). The page never
prints these, and the gold carries the parser's 0 default. A correct `null` from
the model was being scored as a failed rule. This violated A8's own
"computable from visible fields" principle and showed up as API field EM
1.000 next to constraint satisfaction 0.667 on SP. The fix fills those unprinted
inputs with the same 0 the gold uses (`eval.UNPRINTED_ZERO`, tested). BC numbers
are unaffected. Only non-BC folds changed, and at the time only the API arm had
non-BC data.

## 8b. Hardware mixing on BC (correction to A12)

A12 said no pair mixes hardware. That holds for SP, Barueri and Osasco, where every DG/AR
record ran on the RTX Pro 6000. It is **false for BC**. Some BC units average a DG-pin seed
from the A100 with one from the RTX, while DG-free there ran on the A100 only. BF16 kernel
differences between the two GPUs are expected to be small next to seed variation (seed
agreement is 0.87–0.90), but this was not measured.

## 9. Two seeds

**Attack.** Down from 3 (A10). Seed variance, the reconforge failure mode, is
estimated from one pair.
**Mitigation.** Seed agreement is reported. All DG numbers are averaged over the
2 seeds before bootstrapping.

## 10. What this study cannot say

- Nothing about layouts beyond these four municipalities.
- Nothing about unpseudonymized images.
- H4 (service-code classification) is exploratory (A2) and makes no claim.
