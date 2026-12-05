# Stage 2: start here

**Stage 1** was the hackathon research: on 3,000 generated founders, which final step of TRL
gives the most accurate and best calibrated prediction? Its results are in
[../README.md](../README.md) and the preprint.

**Stage 2** takes that research to real data. Stage 1's key result was that fine-tuning made a
small open decision model, Kev, well calibrated (its calibration error, ECE, fell from 0.262
to 0.012) but timid and no more accurate than TRL's default. Stage 2 asks whether that holds
on real founders and other real benchmarks, why Kev is timid, and whether a calibrated
probability is worth anything where a decision depends on it. The plan and its rules are in
[`MASTER_PLAN.md`](../../MASTER_PLAN.md), section 12. Terms are in
[../GLOSSARY.md](../GLOSSARY.md).

## Status

| Step | What it does | Status | Where |
|---|---|---|---|
| S1 | Kev, as released and as fine-tuned on generated founders, scored on 4,500 real founders it has never seen (VCBench's public split) | done: the model trained on generated founders ranks real ones better than released Kev (ROC-AUC 0.635 against 0.594, interval of the difference 0.026 to 0.056) | [experiments/s1_vcbench_transfer/](experiments/s1_vcbench_transfer/README.md) |
| S2 | Port the decision combiner to TRL 0.4.0, with probabilities instead of yes/no in the text the decision model reads | done: ported and tested; yes/no costs a simple reader 0.03 ROC-AUC on train | [experiments/s2_decision_combiner/](experiments/s2_decision_combiner/README.md) |
| S3 | Fine-tune Kev on real founders and score it out of fold, starting from released Kev and from C4 | registered; waiting for the Kaggle run | [experiments/s3_vcbench_finetune/](experiments/s3_vcbench_finetune/PREREGISTRATION.md) |
| S4 | Redo stage 1's C3 with probabilities as its input | proposed (Kaggle) | |
| S5 | Kev against Jev as TRL's answerer | proposed (Kaggle) | |
| S6 | A calibrated reader in GP-Bench's fund harness | proposed | |
| S7 | Interp: answer flips and layer probes | proposed (Kaggle) | |

Steps marked "proposed" are agreed one at a time.

## How stage 2 is run

Each experiment's predictions and analysis are written down in a `PREREGISTRATION.md` and
committed before any score is read. A method counts as better only when a paired bootstrap
interval excludes zero on rows nothing was tuned on. Each experiment changes one thing, and
its write-up says what was tried and dropped, and what it cost.

## What is not in this repository

Stage 2 uses two private repositories from Vela: a toolkit holding four benchmarks (among
them VCBench's public split of real founders) and GP-Bench. This repository is public, so
their data, labels, cached answers and Vela's own models' scores are never committed. The code
here reads them at run time from a checkout beside this repo. What is committed is our code,
our models' predictions (row id and probability, with no label and no text) and our models'
aggregate scores. Anyone with access to the benchmark can join the labels and check every
number. The full rule is `MASTER_PLAN.md` section 12.2.

## Files

- `README.md`: this page.
- [`FINDINGS.md`](FINDINGS.md): the findings in plain English, one short section each.
- `experiments/`: one folder per step, laid out as in stage 1, plus `PREREGISTRATION.md`.
- Decisions are logged in [../DECISIONS.md](../DECISIONS.md) and GPU runs in
  [../RUNS.md](../RUNS.md), marked with the step.
