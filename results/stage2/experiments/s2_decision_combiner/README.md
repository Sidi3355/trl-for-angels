# S2 · The decision combiner on TRL 0.4.0, reading probabilities

## Question

Can the decision combiner (a decision model as TRL's final step, stage 1's C2 and C3) run on
the current TRL, and how much did stage 1 lose by letting it read each answer as "yes" or
"no" instead of the probability?

## What we did

Stage 1 added the decision combiner to a fork of TRL 0.3.0. Upstream TRL is now at 0.4.0,
which Vela's benchmark toolkit needs. The combiner was moved onto 0.4.0 in the fork, on the
branch `claude/sharp-galileo-1aumnj` of `Sidi3355/think-reason-learn`. Upstream already
carries stage 1's other two changes (descriptions on choice questions and the fix for servers
without a key), so only the combiner needed moving.

One option was added, `combiner_answers`. TRL's answerer gives each question a probability of
yes. The combiner used to write that as "yes" or "no", cut at 0.5, so a 0.51 and a 0.99 read
the same. It can now write the probability as a whole percent ("83% yes") or as one of five
words from "no" to "yes". The old behaviour stays the default.

To see what the cut costs, a plain logistic regression read stage 1's 40 answers for the
generated founders, each answer given only as far as the text style lets a reader recover
it (`research/stage2/answer_style_check.py`). ROC-AUC is the chance that a founder who
succeeded is ranked above one who didn't; 0.5 is guessing.

## Result

**The port:** all 426 of TRL's tests pass, 6 of them new, and `ruff` is clean. `pyright`
finds no error in the files the port touches. Run on the whole library in this environment it
reports the same 397 errors with and without the port, all in files the port doesn't touch
(PyTorch is not installed here, and scikit-learn is newer than TRL's lock file).

**What the yes/no cut costs** (`2026-12-05/answer_styles.md`; 95% intervals):

| How each answer is written | ROC-AUC, train (2,000 founders, 5-fold) | Against the full probability |
|---|---|---|
| The full probability (what the elastic net reads) | 0.677 (0.649 to 0.706) | |
| A whole percent, "83% yes" | 0.677 (0.648 to 0.706) | −0.001 (−0.001 to −0.000) |
| Five words, "probably yes" | 0.670 (0.641 to 0.700) | −0.008 (−0.015 to −0.000) |
| "yes" or "no" (stage 1's C2 and C3) | 0.647 (0.618 to 0.677) | **−0.030 (−0.046 to −0.017)** |

In plain words: on the training founders, cutting the answers to yes or no makes a simple
reader rank a successful founder above an unsuccessful one about 65 times in 100 instead of
68. Writing a percentage loses nothing, and five words lose a little.

On the 400 val founders the same loss is too small to see: yes/no against the probability is
−0.007 (−0.040 to +0.023), and the interval includes zero.

## What it means

Stage 1's C2 and C3 were given less than the elastic net they were compared with. The loss
is real on 2,000 founders but small, so it can explain part of C3's gap to the elastic net at
most, and it cannot explain why C3 is timid. The fair rerun is S4: C3 fine-tuned on answers
written as percentages, chosen on val and scored on test once.

The port also unblocks every later step that uses the toolkit, and it is the code that would
go to Vela as a pull request (stage 1's step G4).

## Caveats

- The check measures how much information the text keeps, with a linear reader. It does not
  show what Kev does with that information.
- It is exploratory. The yes/no number was first seen in a scratch run before this script was
  written, so there is no pre-registration. Generated founders only; the test split was not
  read.
- A whole percent is two or three more tokens per line, about 100 more for 40 questions.
- The port is on a branch of the fork. No pull request has been opened.

## Files

- `2026-12-05/answer_styles.md` and `.csv`: the table above, with PR-AUC and the val split.
- `2026-12-05/config.json`: the settings and seeds.
- `metrics_dictionary.md`: what each column means.
- There is no `predictions.csv`: the check reads only files in this repo and reruns in 20
  seconds with `python research/stage2/answer_style_check.py --run <new name>`.
- The port: `Sidi3355/think-reason-learn`, branch `claude/sharp-galileo-1aumnj`, commits
  `f24fcc3` (the combiner on 0.4.0) and `a74d6b1` (`combiner_answers`), on upstream `ac55ccb`.
