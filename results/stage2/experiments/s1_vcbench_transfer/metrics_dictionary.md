# S1 · What each column means

Every score is on VCBench's 4,500 real founders, 405 of them successful (9%). A column
ending in `_lo` or `_hi` is the lower or upper end of that metric's 95% confidence interval
(1,000 stratified bootstrap resamples, seed 42). Terms are also in
[the glossary](../../../GLOSSARY.md).

## metrics.csv (one row per model)

| Column | Meaning | Range | Better if |
|---|---|---|---|
| `condition`, `name` | The model: `extra` is Kev as released, `c4` is Kev fine-tuned on stage 1's generated founders | | |
| `n`, `positives` | Founders scored, and how many of them succeeded | counts | |
| `roc_auc` | The main metric. Take one founder who succeeded and one who didn't: how often the model gives the first a higher probability. 0.5 is guessing | 0 to 1 | higher |
| `pr_auc` | Average precision: how well the founders the model ranks highest are the ones who succeeded. Guessing scores the base rate, 0.09 | 0 to 1 | higher |
| `brier` | The average squared gap between the probability and what happened (1 or 0), using the probability as shipped | 0 to 1 | lower |
| `ece` | Calibration error as shipped: founders are grouped into 10 bins by probability, and this is the average gap between the probability and the share who succeeded. 0.10 means the probabilities are off by 10 points on average | 0 to 1 | lower |
| `brier_shift`, `ece_shift` | The same two, after moving C4's odds from the 20% base rate it was trained at to VCBench's 9%. C4 only. Uses one number from the labels, the base rate | 0 to 1 | lower |
| `brier_platt`, `ece_platt` | The same two, after refitting a slope and an intercept on the log-odds. Each founder's correction is fitted on the four folds that don't contain them | 0 to 1 | lower |
| `f05` | F0.5: precision and recall in one number, with precision counting twice as much. Each founder's threshold is chosen on the four folds that don't contain them | 0 to 1 | higher |
| `precision` | Of the founders the model flags, the share who succeeded | 0 to 1 | higher |
| `recall` | Of the founders who succeeded, the share the model flags | 0 to 1 | higher |
| `predicted_positive` | How many founders the model flags | count | |
| `p_mean`, `p_p50`, `p_p90`, `p_p99`, `p_max` | The average probability the model gives, its median, its 90th and 99th percentiles and its highest. A low highest value means a timid model | 0 to 1 | |

## paired.csv (C4 minus EXTRA, on the same founders)

| Column | Meaning |
|---|---|
| `metric` | Which metric the row compares |
| `c4`, `extra` | Each model's value |
| `difference` | C4's value minus EXTRA's |
| `lo`, `hi` | The 95% interval of the difference. Each resample draws the same founders for both models |
| `excludes_zero` | True if the whole interval is on one side of zero, which is the bar for calling one model better |
| `favours` | The better model on this metric if the interval excludes zero, otherwise `neither` |

## reliability_table.csv (the numbers behind the reliability plots)

One row per model, calibration reading and bin: the bin's edges (`low`, `high`), how many
founders fall in it (`count`), the average probability given (`mean_predicted`) and the share
who succeeded (`share_successful`). A calibrated model has the last two equal.

## predictions.csv (one row per founder and model)

`id` is VCBench's founder id, `p_success` the probability as shipped and `p_prior_shift`
C4's probability after the base-rate shift. The file holds no label and no profile: join
VCBench's labels on `id` to check any number above.
