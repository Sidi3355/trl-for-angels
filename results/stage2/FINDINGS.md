# Stage 2 findings

Plain-English findings from stage 2, one short section each, newest last. Every number comes
with a confidence interval and a plain reading. Terms are in [../GLOSSARY.md](../GLOSSARY.md).

## S2 · Stage 1's decision model read less than the elastic net did

In stage 1 the decision model (C2 and C3) read each of TRL's 40 answers as "yes" or "no",
while the elastic net it was compared with read the answerer's probability. On the 2,000
generated training founders, that cut costs a simple reader 0.030 ROC-AUC (95% interval
0.017 to 0.046): it ranks a successful founder above an unsuccessful one about 65 times in
100 instead of 68. Writing each answer as a whole percent loses nothing. On the 400 val
founders the loss is too small to see (0.007, interval −0.023 to +0.040).

The decision combiner now runs on TRL 0.4.0 and can write percentages. The loss is small, so
it can explain only part of C3's gap, and the fair rerun of C3 is step S4.
Details: [experiments/s2_decision_combiner/](experiments/s2_decision_combiner/README.md).
