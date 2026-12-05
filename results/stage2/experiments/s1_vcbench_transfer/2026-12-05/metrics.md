# S1 · Kev on 4,500 real founders (VCBench public split)

4,500 founders, 405 successful (9.0%). 95% intervals from 1,000 stratified bootstrap resamples. Columns are explained in [metrics_dictionary.md](../metrics_dictionary.md).

| | ROC-AUC | PR-AUC | ECE as shipped | ECE after prior shift | ECE after Platt | F0.5 | Highest probability |
|---|---|---|---|---|---|---|---|
| EXTRA (released Kev on the profile) | 0.594 (0.563 to 0.622) | 0.153 (0.131 to 0.184) | 0.623 (0.620 to 0.627) | n/a | 0.002 (0.001 to 0.011) | 0.172 (0.128 to 0.217) | 0.97 |
| C4 (Kev fine-tuned on generated founders, on the profile) | 0.635 (0.605 to 0.662) | 0.168 (0.144 to 0.202) | 0.138 (0.136 to 0.141) | 0.019 (0.016 to 0.023) | 0.004 (0.002 to 0.012) | 0.218 (0.169 to 0.265) | 0.67 |

**C4 minus EXTRA, on the same founders:**

| Metric | C4 | EXTRA | Difference | Interval excludes zero |
|---|---|---|---|---|
| roc_auc | 0.635 | 0.594 | +0.041 (+0.026 to +0.056) | yes, favours C4 |
| pr_auc | 0.168 | 0.153 | +0.016 (+0.006 to +0.027) | yes, favours C4 |
| brier | 0.100 | 0.479 | -0.380 (-0.383 to -0.376) | yes, favours C4 |
| ece | 0.138 | 0.623 | -0.485 (-0.488 to -0.482) | yes, favours C4 |
| brier_platt | 0.080 | 0.081 | -0.001 (-0.001 to -0.001) | yes, favours C4 |
| ece_platt | 0.004 | 0.002 | +0.002 (-0.007 to +0.008) | no |
| f05 | 0.218 | 0.172 | +0.046 (+0.016 to +0.078) | yes, favours C4 |
| precision | 0.261 | 0.197 | +0.064 (+0.027 to +0.105) | yes, favours C4 |
| recall | 0.131 | 0.114 | +0.017 (-0.002 to +0.037) | no |
