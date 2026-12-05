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

## S1 · Training on generated founders carries over to real ones, a little

Kev fine-tuned only on stage 1's generated founders (C4) was scored on 4,500 real founders
from VCBench that it had never seen. It ranks a founder who succeeded above one who didn't 64
times in 100 (ROC-AUC 0.635, 95% interval 0.605 to 0.662), against 59 in 100 for Kev as
released (0.594, interval 0.563 to 0.622). The difference is 0.041 and its interval, 0.026 to
0.056, excludes zero.

Released Kev is far too confident on real founders (calibration error 0.623, interval 0.620
to 0.627). C4's error is 0.138 (0.136 to 0.141), and nearly all of it is the base rate: it
learned that 20% of founders succeed, and here 9% do. Correcting that one number brings the
error to 0.019 (0.016 to 0.023). C4 stays cautious, with 99% of its probabilities under 0.41,
but of the 50 founders it puts above 0.4, 40% succeeded, against 9% of all founders.

Four of the five public predictions written down beforehand held. The one that failed said C4
would give no founder more than 0.5; it gave nine. Both effects are small, and this is one
dataset. Details:
[experiments/s1_vcbench_transfer/](experiments/s1_vcbench_transfer/README.md).
