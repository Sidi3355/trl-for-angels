# S2 · What each column of answer_styles.csv means

One row per split, metric and text style. Terms are also in [the glossary](../../../GLOSSARY.md).

| Column | Meaning | Better if |
|---|---|---|
| `where` | Which founders are scored: train by 5-fold cross-validation (each founder scored by a model fitted on the other four folds), or val scored by a model fitted on train | |
| `metric` | `roc_auc`: how often a successful founder is ranked above an unsuccessful one (0.5 is guessing). `pr_auc`: average precision (guessing scores the base rate, 0.20) | |
| `style` | How each answer reaches the reader: `probability` (in full), `percent` (rounded to a whole percent), `bands` (the middle of one of five bands), `yes_no` (1 at 0.5 or above, else 0) | |
| `founders` | Founders scored | |
| `value` | The metric for this style | higher |
| `lo`, `hi` | Its 95% confidence interval (1,000 stratified bootstrap resamples, seed 42) | |
| `minus_probability` | This style's value minus the `probability` style's, on the same founders | nearer zero means less is lost |
| `diff_lo`, `diff_hi` | The 95% interval of that difference. Each resample draws the same founders for both | |
| `excludes_zero` | True if the whole interval is on one side of zero | |
