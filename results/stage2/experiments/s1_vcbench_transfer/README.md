# S1 · Kev on real founders it has never seen

## Question

Does a small decision model rank real founders by success when it has never seen a real
founder? And does what Kev learned from stage 1's generated founders carry over to real ones?

## What we did

Two models from stage 1 were scored, unchanged, on the 4,500 real founders of VCBench's
public split, 405 of them successful (9%). EXTRA is Kev-0.6B as released. C4 is the same
model after fine-tuning on stage 1's 2,000 generated founders. Neither has seen a VCBench
founder or label, so every founder is a test founder.

Each model read the profile exactly as VCBench words it and was asked stage 1's question,
through TRL, with stage 1's code. Nothing was fitted on the real founders except two steps
that are cross-fitted on the benchmark's five folds: a threshold for F0.5, and a Platt
correction (a slope and an intercept on the log-odds) used as one of three calibration
readings.

The procedure, metrics and six predictions were written down in
[PREREGISTRATION.md](PREREGISTRATION.md) and committed in `617b1ab` before any score was
read. Terms are in the [glossary](../../../GLOSSARY.md) and every column is explained in
[metrics_dictionary.md](metrics_dictionary.md).

## Result

**Training on generated founders carried over to real ones.** Full tables are in
[2026-12-05/metrics.md](2026-12-05/metrics.md); 95% intervals are in brackets.

| | EXTRA (released Kev on the profile) | C4 (Kev fine-tuned on generated founders) | C4 minus EXTRA |
|---|---|---|---|
| ROC-AUC, the main metric | 0.594 (0.563 to 0.622) | 0.635 (0.605 to 0.662) | **+0.041 (+0.026 to +0.056)** |
| PR-AUC (guessing is 0.09) | 0.153 (0.131 to 0.184) | 0.168 (0.144 to 0.202) | +0.016 (+0.006 to +0.027) |
| ECE as shipped | 0.623 (0.620 to 0.627) | 0.138 (0.136 to 0.141) | −0.485 (−0.488 to −0.482) |
| ECE after the base-rate shift | n/a | 0.019 (0.016 to 0.023) | |
| ECE after Platt scaling | 0.002 (0.001 to 0.011) | 0.004 (0.002 to 0.012) | +0.002 (−0.007 to +0.008) |
| F0.5 | 0.172 (0.128 to 0.217) | 0.218 (0.169 to 0.265) | +0.046 (+0.016 to +0.078) |
| Highest probability given | 0.97 | 0.67 | |

In plain words:

Ranking. Take one founder who succeeded and one who didn't. Released Kev gives the first a
higher score 59 times in 100, and C4 does 64 times in 100, where 50 is guessing. The
difference is small but the interval excludes zero, which is the bar set for "better". Of the
203 founders C4 flags, 26% succeeded, against 9% of all founders.

Calibration. Released Kev is far too confident: it gives the average founder a 71% chance
when 9% succeed. C4 gives 23%, close to the 20% success rate of the generated founders it
learned from. Moving its odds from a 20% base rate to 9%, which uses one number from the
real labels, brings its calibration error from 14 points to 2.

Timidity. C4 is cautious here as in stage 1, but less than predicted. 99% of its
probabilities lie between 0.07 and 0.41. It gives 50 founders more than 0.4, and 20 of those
50 succeeded (40%, more than four times the base rate). Nine founders get more than 0.5. The
count of founders above 0.4 and 0.5 was not in the pre-registration; it is taken from
`reliability_table.csv` to show by how much prediction 5 missed.

**The six predictions:**

| | Predicted | Found | Held |
|---|---|---|---|
| 1 | EXTRA's ROC-AUC between 0.55 and 0.62; its ECE above 0.30 | 0.594; 0.623 | yes |
| 2 | C4's ROC-AUC between 0.58 and 0.66 | 0.635 | yes |
| 3 | C4 minus EXTRA between +0.02 and +0.06 on ROC-AUC, interval excluding zero (put at 60%) | +0.041 (+0.026 to +0.056) | yes |
| 4 | C4's ECE between 0.07 and 0.14 as shipped, under 0.03 after the base-rate shift | 0.138; 0.019 | yes, the first only just |
| 5 | C4 gives no founder more than 0.5 | 9 founders above 0.5, highest 0.67 | **no** |
| 6 | Both score below the toolkit's models trained on real labels | private | reported to the owner |

Plots, in `2026-12-05/plots/`:

- `reliability_extra_vs_c4_vcbench.png`: for each model, the share of founders who succeeded
  against the probability it gave. Released Kev's line lies far below the diagonal (too
  confident) and C4's is close to it. Hollow markers are bins with fewer than 5 founders.
- `reliability_c4_prior_shift_vcbench.png`: C4 before and after the base-rate shift. After
  it, the founders it rates highest succeed more often than it says, so it is under-confident
  at the top.
- `probabilities_extra_vs_c4_vcbench.png`: how many founders get each probability. Released
  Kev piles up near 0.8 and C4 near 0.2.

## What it means

For the research: stage 1's result survives the move to real data in a weak form. A model
that has only seen generated founders ranks real ones better than the released model, and its
probabilities are usable after correcting one number, the base rate. Both effects are small.
An ROC-AUC of 0.635 is a weak ranker. How it compares with models trained on real labels is
in the private comparison (prediction 6).

For S3: the pre-registered rule for this outcome applies. C4 beat EXTRA with the interval
above zero, so S3 fine-tunes Kev on real founders from two starting points, the released
checkpoint and C4, to see whether the head start from generated founders is still worth
anything once real labels are available.

For the timidity question: C4's narrow range is not just a product of generated data. On real
founders it is still narrow, yet the few founders it rates highest do succeed at several
times the base rate. Once the base rate is corrected, C4 is under-confident at the top: it
says less than it knows. S3 can check whether a model trained on real labels does the same.

## Caveats

- One dataset, one wording of the profile and one wording of the question. VCBench's profile
  is not stage 1's template, so this run cannot say how much of C4's gain is knowledge about
  founders and how much is practice at the task and its base rate.
- The generated founders were written by a language model that already knows which
  backgrounds tend to go with success. C4 may have learned that model's view of founders.
  The transfer shows that this view holds some truth on real founders, not where it came from.
- We did not check whether VCBench's public profiles are in the training data of Kev's base
  model. That would affect both models, so it bears on the levels more than on the
  difference.
- The base-rate shift and Platt scaling use the real labels (one number, and a cross-fitted
  two-number fit). "As shipped" is the only reading that uses none.
- The comparison with Vela's models is not in this repository (`MASTER_PLAN.md` section 12.2).

## Deviations and notes

- The scoring run was started before the pre-registration was committed, and a 40-founder
  timing run came before that. Neither involved reading a score. Both are stated in the
  pre-registration.
- While released Kev was scoring founders about 750 to 1,000, the TRL checkout this
  environment imports was switched to another branch for a few minutes by mistake, then
  switched back. Founders 700 to 1,099 were scored again afterwards in a new process with an
  empty cache (`research/stage2/rescore_check.py`): all 400 probabilities match the stored
  ones exactly.
- The report script was committed in `cea38b9` before the scores existed. Its plot layout was
  changed in `d8f4709`, also before any score was read. No number depends on that change.
- Cost: no GPU and no API calls. About 50 minutes a model on 4 CPU cores.

## Files

- [`PREREGISTRATION.md`](PREREGISTRATION.md): what was fixed before the scores were read.
- [`metrics_dictionary.md`](metrics_dictionary.md): every column of every file below.
- `2026-12-05/metrics.csv` and `metrics.md`: each model's scores with intervals.
- `2026-12-05/paired.csv`: C4 minus EXTRA on each metric.
- `2026-12-05/reliability_table.csv`: the numbers behind the reliability plots.
- `2026-12-05/predictions.csv`: each founder's id and probability from each model, with no
  label and no profile. The same probabilities are in `data/stage2/vcbench/predictions/`.
- `2026-12-05/config.json`: models, settings, seeds and code versions.
- `2026-12-05/plots/`: the three plots above.
- Code: `research/stage2/transfer_predict.py` (scoring), `transfer_report.py` (this report),
  `rescore_check.py` (the check above) and `transfer_private.py` (the private comparison).
