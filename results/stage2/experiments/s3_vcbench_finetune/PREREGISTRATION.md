# S3 · Pre-registration: Kev fine-tuned on real founders

**Draft, not yet registered.** This holds the procedure only. The models, the predictions
and the outcome rules (the words in capitals below) are filled in once S1's result is in, and
this note is removed, before the S3 job is run. No S3 score exists yet.

Written on 2026-12-05. The experiment's README will name the commit that registered this file
and list every deviation.

What was known when this was written: S1's result (ARMS_NOTE). The S3 code had been run end
to end once on a CPU with 12 founders per fold and 2 training steps, to check that it works.
That run printed the val log-loss of a model trained for 2 steps on 12 founders. It says
nothing about the experiment, and no out-of-fold score was computed from it. The report
script was checked on made-up scores only.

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

ARMS_TABLE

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
- Paired differences, each with its interval: the fine-tuned model minus EXTRA, and minus C4.
  EXTRA's and C4's probabilities are S1's, already in this repo.
- The same metrics per fold, to show how much the five models differ.

The bar for "better" is a paired interval that excludes zero.

## Predictions

PREDICTIONS

## What each outcome would mean

OUTCOMES

## If something fails

A fold that runs out of memory is rerun with batch 4 and two accumulation steps, which keeps
the effective batch at 8, and is listed as a deviation. A fold that fails for another reason
is rerun unchanged. Nothing else about the recipe changes after a score has been read.

## Not done, on purpose

No search over learning rate, epochs or prompts. No second rendering of the profiles. The
comparison with the toolkit's own models is written to `private/` and not committed, because
those scores are Vela's.
