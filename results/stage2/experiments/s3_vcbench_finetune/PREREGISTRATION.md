# S3 · Pre-registration: Kev fine-tuned on real founders

Written on 2026-12-05, after S1's result was read and before the S3 job was run. The
experiment's README will name the commit that added this version and list every deviation.
An earlier draft of the procedure, without predictions, was committed in `29afc5b`.

What was known when this was written. S1's result: on these 4,500 founders, released Kev
(EXTRA) has ROC-AUC 0.594 and C4, trained only on generated founders, 0.635; C4's highest
probability is 0.67. The private comparison of both with Vela's models, which are trained on
real labels. And three end-to-end test runs of the S3 code on a CPU, with 8 or 12 founders
per fold and 1 or 2 training steps. Those printed the val log-loss of models trained for a
step or two on a dozen founders, which says nothing about the experiment, and no out-of-fold
score was computed from them. The report script was checked on made-up scores only.

## Question

Stage 1's key result was that fine-tuning made Kev well calibrated but timid, and no more
accurate than TRL's default, on generated founders. Does the same recipe, trained on real
founders, give a model that ranks real founders it has not seen, that is calibrated on them,
and that is timid there too?

## Data

VCBench's public split: 4,500 real, anonymised founders, 405 successful (9%), with the five
folds the benchmark kit ships (900 founders and 81 successful each). It is read at run time
from Vela's private toolkit and never copied here (`MASTER_PLAN.md` section 12.2).

## Models

| Name | Starts from | Then trained on |
|---|---|---|
| FT (Kev fine-tuned on real founders) | `jaredpalmer/kev-0.6b`, snapshot `dece6dba`, as released | Three folds of real founders, 2,700 |
| FT-C4 (the same, starting from C4) | `Sidi3355/trl-for-angels-kev-c4` at `931ccd8c`: Kev already fine-tuned on stage 1's 2,000 generated founders | Three folds of real founders, 2,700 |

FT-C4 is run because S1's pre-registered rule says so: C4 beat EXTRA on ROC-AUC with the
interval above zero. Each name stands for five models, one per fold.

Kev's code is at `2074cc4` and TRL is the fork at `d9d1380` (0.3.0), as in stage 1 and S1.

## Procedure

For each fold k (0 to 4), one model is trained: folds k+2, k+3 and k+4 (counting round the
five) are its training set, 2,700 founders; fold k+1 is its val set; fold k is its test set.
The model never sees fold k's founders or labels in any way.

Training is stage 1's recipe for C4, unchanged (`research/train_kev.py`): one epoch from the
starting checkpoint, then a second, learning rate 2e-5, batch 8, fp32. Of the three
candidates (the starting checkpoint, after one epoch, after two), the one with the lowest
log-loss on the val fold is kept, and its temperature is fitted on the val fold. The one
change is that gradient checkpointing is on, because VCBench's longest profile is 538 tokens
against 316 in stage 1 and a T4 has 15 GB. It computes the same gradients with less memory.

The kept model then scores its test fold through TRL's `LLMSession`, with the code that
scored EXTRA and C4 in S1. Each founder reads exactly as VCBench words them and the question
is stage 1's. Put together, the five folds give every founder one probability from a model
that was neither trained nor tuned on them. The scripts are `research/stage2/vcbench_oof.py`
(the `s3` task in `kaggle/run.sh`) and `research/stage2/oof_report.py`.

The weights are not kept: each fold's checkpoint is deleted once its fold is scored.

## Metrics

S1's, computed the same way on all 4,500 founders, with 1,000 stratified bootstrap resamples
(seed 42) shared by every model so that differences are paired.

- **ROC-AUC, the main metric.** PR-AUC, Brier score and ECE (10 equal-width bins) beside it.
- "As shipped" for a fine-tuned model means with the temperature fitted on its val fold. That
  makes its ECE an honest out-of-fold number: nothing in it was fitted on the founders scored.
  ECE after cross-fitted Platt scaling is reported beside it, as in S1.
- F0.5, precision and recall with a cross-fitted threshold, as secondary.
- Timidity: the highest probability, the 50th, 90th and 99th percentiles, and how many
  founders get more than 0.5.
- Paired differences, each with its interval: FT minus EXTRA, FT minus C4, FT-C4 minus FT and
  FT-C4 minus C4. EXTRA's and C4's probabilities are S1's, already in this repo.
- The same metrics per fold, to show how much the five models differ.

The bar for "better" is a paired interval that excludes zero.

## Predictions

1. FT's ROC-AUC is between 0.68 and 0.75.
2. FT minus EXTRA on ROC-AUC is between +0.09 and +0.16, and FT minus C4 between +0.05 and
   +0.12. Both intervals exclude zero.
3. FT's ECE as shipped is under 0.03. Stage 1's C4 had 0.012 on generated founders.
4. FT is still cautious but not silent: its highest probability is above 0.5, its 99th
   percentile is below 0.5, and fewer than 45 founders (1%) get more than 0.5.
5. FT-C4 minus FT on ROC-AUC is between −0.01 and +0.02, and its interval includes zero.
   2,700 real founders are expected to teach more than the head start is worth.
6. The second epoch is kept in at least four of FT's five folds.
7. FT's five folds lie within 0.08 of each other on ROC-AUC.

Confidence is highest in 2 and 3, and lowest in 1 and 4. Prediction 5 of S1, about the
highest probability, was wrong.

## What each outcome would mean

- **FT above EXTRA and C4 with both intervals above zero, and ECE under 0.03.** Stage 1's
  recipe works on real founders: fine-tuning gives a direct reader that ranks and is
  calibrated on founders it has not seen. This is the reader S6 would put in a fund harness.
  Where it stands against the toolkit's models is the private comparison.
- **FT not above C4.** 2,700 real founders add nothing to what 2,000 generated ones gave.
  That would be a surprise. The training logs are checked for a fault first; a longer or
  different training run would be a new, separately registered experiment.
- **FT's ECE as shipped above 0.05.** A temperature fitted on one fold of 900 founders does
  not hold on the next, and stage 1's calibration result is weaker on real data than it
  looked.
- **FT cautious and calibrated (prediction 4 holds).** A narrow range is what a calibrated
  model gives when the signal is weak and successes are rare. Stage 1's "timid" Kev was then
  being honest, and the interp step (S7) should ask what limits the signal, not what makes
  the model shy.
- **FT spread widely and still calibrated.** Stage 1's narrow range came from the generated
  data and its noise.
- **FT-C4 above FT with the interval above zero.** Training on generated founders first
  helps even when real labels are available, so generated data is a cheap way to get more
  from a small real set. If the interval includes zero, the head start only matters when
  there are no real labels, which is what S1 measured.

## If something fails

A fold that runs out of memory is rerun with batch 4 and two accumulation steps, which keeps
the effective batch at 8, and is listed as a deviation. A fold that fails for another reason
is rerun unchanged. Nothing else about the recipe changes after a score has been read.

## Not done, on purpose

No search over learning rate, epochs or prompts. No second rendering of the profiles. The
comparison with the toolkit's own models is written to `private/` and not committed, because
those scores are Vela's.
