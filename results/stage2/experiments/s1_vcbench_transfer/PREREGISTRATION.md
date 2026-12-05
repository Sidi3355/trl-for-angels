# S1 · Pre-registration: Kev on real founders it has never seen

Written on 2026-12-05, before any score from this experiment was read. The experiment's
[README](README.md) names the commit that added this file and lists every deviation from it.

Two things happened before this file was committed, and neither involved reading a score. A
40-founder timing run wrote its scores to a scratch folder that was not opened. The full
scoring run was started so it could work while this was written; its output file was only
checked for its row count.

## Question

Does a small decision model rank real founders by success when it has never seen a real
founder? And does what Kev learned from stage 1's generated founders carry over to real ones?

## Data

VCBench's public split: 4,500 real, anonymised founders, 405 of them successful (9%) by
VCBench's own definition of success. It is read at run time from Vela's private toolkit
(`MASTER_PLAN.md` section 12.2). Neither model has seen any of these founders or labels, so all
4,500 are test founders. No model is fitted and nothing is chosen on them, apart from the two
cross-fitted steps named under Metrics.

## Models

| Name | Model | Trained on |
|---|---|---|
| EXTRA (released Kev on the profile) | `jaredpalmer/kev-0.6b`, snapshot `dece6dba`, as released | Nothing of ours |
| C4 (fine-tuned Kev on the profile) | `Sidi3355/trl-for-angels-kev-c4` at `931ccd8c`, served with the temperature fitted on stage 1's val split | Stage 1's 2,000 generated founders, 20% successful |

These are stage 1's EXTRA and C4, unchanged. Kev's code is at `2074cc4` and TRL is the fork at
`d9d1380` (0.3.0), as in stage 1.

## Procedure

Each model reads the profile exactly as VCBench words it (the `anonymised_prose` column) and
is asked stage 1's question, "Will this founder's company succeed (exit, IPO or funding over
$500M)?", through TRL's `LLMSession`, with the same code that scored EXTRA and C4 in stage 1
(`research/kev_predict.py`). The script is `research/stage2/transfer_predict.py`.

VCBench's wording is not stage 1's template. It lists jobs as bullets, gives a university's
QS rank as a number, and has no co-founder count and no lines for prior startups or exits.
Only this one rendering is scored.

## Metrics

All on the 4,500 founders, each with a 95% confidence interval from 1,000 stratified bootstrap
resamples (seed 42), using stage 1's `research/metrics.py` where it has the metric.

- **ROC-AUC, the main metric.** The chance that a successful founder gets a higher score than
  an unsuccessful one; 0.5 is guessing. It doesn't depend on a threshold or on the base rate,
  which differs between stage 1 (20%) and VCBench (9%).
- PR-AUC (0.09 is guessing here), Brier score and ECE with 10 equal-width bins.
- Calibration is read three ways: as shipped; for C4, after a prior shift that moves its odds
  from stage 1's 20% base rate to VCBench's 9% (this uses one number from the labels, the base
  rate); and for both, after Platt scaling (a slope and an intercept on the log-odds) fitted on
  four of the kit's five folds and applied to the fifth.
- F0.5, precision and recall, as secondary: the threshold is chosen with TRL's
  `best_threshold` on four folds and applied to the fifth.
- The highest probability each model gives, and its 50th, 90th and 99th percentiles, to see
  whether C4 is as timid here as in stage 1.
- C4 minus EXTRA on each metric, with a paired stratified bootstrap interval.

## Predictions

1. EXTRA's ROC-AUC is between 0.55 and 0.62, and its ECE as shipped is above 0.30 (it was
   0.465 on stage 1's test founders).
2. C4's ROC-AUC is between 0.58 and 0.66.
3. C4 minus EXTRA on ROC-AUC is between +0.02 and +0.06. The chance that the
   interval excludes zero is put at about 60%.
4. C4's ECE as shipped is between 0.07 and 0.14, because it learned a 20% base rate. After
   the prior shift it is under 0.03.
5. C4 stays timid: it gives no founder more than 0.5.
6. Both score below the models in the toolkit that were trained on real VCBench labels.

Confidence in 2 and 3 is low. The change of wording could erase whatever C4 learned.

## What each outcome would mean

- **C4 above EXTRA, with the interval above zero.** Generated founders teach something that
  holds for real ones. S3 then tests the C4 checkpoint against the released one as the
  starting point for training on real labels.
- **C4 level with EXTRA, or below.** What C4 learned is the generator's rules or the
  template's wording, and it doesn't travel. This run can't tell those two apart; the
  follow-up would be to rewrite VCBench's fields into stage 1's template. S3 then starts from
  the released checkpoint only.
- **Both intervals include 0.5.** A 0.6B decision model has no usable signal on real founders
  without training on real ones, and only S3 can show whether Kev is a usable direct reader.

## Not done, on purpose

No second rendering of the profiles, no other wording of the question, and no threshold or
temperature tuned on all 4,500 founders. The comparison with the toolkit's models is written
to `private/` and not committed, because those scores are Vela's.
