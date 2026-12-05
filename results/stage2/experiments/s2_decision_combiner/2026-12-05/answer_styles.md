# S2 · What each way of writing the answers keeps

A plain logistic regression reads the 40 answers as far as each text style lets it. Differences are the style minus the full probability, on the same founders, with a 95% paired interval (1,000 stratified resamples).

**Train, 5-fold cross-validation** (2,000 founders)

| Style | ROC-AUC | Minus probability | PR-AUC | Minus probability |
|---|---|---|---|---|
| probability | 0.677 (0.649 to 0.706) |  | 0.344 (0.312 to 0.388) |  |
| percent | 0.677 (0.648 to 0.706) | -0.001 (-0.001 to -0.000) | 0.343 (0.311 to 0.387) | -0.001 (-0.002 to +0.000) |
| bands | 0.670 (0.641 to 0.700) | -0.008 (-0.015 to -0.000) | 0.335 (0.304 to 0.379) | -0.009 (-0.020 to +0.002) |
| yes_no | 0.647 (0.618 to 0.677) | -0.030 (-0.046 to -0.017) | 0.314 (0.283 to 0.355) | -0.031 (-0.051 to -0.009) |

**Val, fitted on train** (400 founders)

| Style | ROC-AUC | Minus probability | PR-AUC | Minus probability |
|---|---|---|---|---|
| probability | 0.711 (0.651 to 0.771) |  | 0.394 (0.316 to 0.498) |  |
| percent | 0.710 (0.651 to 0.770) | -0.001 (-0.003 to +0.001) | 0.395 (0.317 to 0.496) | +0.001 (-0.005 to +0.008) |
| bands | 0.717 (0.658 to 0.777) | +0.006 (-0.007 to +0.020) | 0.393 (0.317 to 0.505) | -0.001 (-0.027 to +0.031) |
| yes_no | 0.704 (0.647 to 0.761) | -0.007 (-0.040 to +0.023) | 0.385 (0.313 to 0.484) | -0.010 (-0.067 to +0.037) |
