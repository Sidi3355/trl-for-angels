"""S2 check: how much of the answers survives each way of writing them as text?

    python research/stage2/answer_style_check.py --run 2026-12-05

The decision combiner writes each of the 40 answers as a line of text. Stage 1's C2 and C3
read "yes" or "no", cut at 0.5, while the elastic net read the probability. This asks what
that cut costs, with a reader that can't be the bottleneck: a plain logistic regression on
the 40 answers, given each answer only as far as the text lets a reader recover it.

  probability  the answerer's probability of yes (what the elastic net reads)
  percent      rounded to a whole percent     (combiner_answers="percent")
  bands        the middle of its band of five (combiner_answers="bands": 0.1, 0.3, ... 0.9)
  yes_no       1 at 0.5 or above, else 0      (combiner_answers="yes_no", stage 1's C2 and C3)

Generated founders only (stage 1's data): 5-fold cross-validation on train, and fit on train
then score val. The test split is not read. Differences are each style minus probability,
with a paired stratified bootstrap interval. Writes
results/stage2/experiments/s2_decision_combiner/<run>/.

This measures the information in the text, not what Kev does with it: that is S4.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import metrics as M  # noqa: E402
from common import POSITIVE, ROOT, load_split  # noqa: E402

EXPERIMENT = ROOT / "results" / "stage2" / "experiments" / "s2_decision_combiner"
BAND_EDGES = np.array([0.2, 0.4, 0.6, 0.8])  # as in think_reason_learn.rrf.answers_text
BAND_MIDDLES = np.array([0.1, 0.3, 0.5, 0.7, 0.9])
STYLES = {
    "probability": lambda p: p,
    "percent": lambda p: np.floor(100 * p + 0.5) / 100,
    "bands": lambda p: BAND_MIDDLES[np.searchsorted(BAND_EDGES, p, side="right")],
    "yes_no": lambda p: (p >= 0.5).astype(float),
}
SCORES = {"roc_auc": roc_auc_score, "pr_auc": average_precision_score}


def load(split: str) -> tuple[np.ndarray, np.ndarray]:
    ids, _, labels = load_split(ROOT / "data" / "splits", split)
    y = {i: lab == POSITIVE for i, lab in zip(ids, labels)}
    with (ROOT / "data" / "answers" / f"{split}.csv").open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    cols = [c for c in rows[0] if c != "id"]
    return (np.array([[float(r[c]) for c in cols] for r in rows]),
            np.array([y[r["id"]] for r in rows]))


def head() -> LogisticRegression:
    return LogisticRegression(max_iter=5000)


def compare(y: np.ndarray, scores: dict[str, np.ndarray], where: str, n: int) -> list[dict]:
    rng = np.random.default_rng(M.SEED)
    pos, neg = np.flatnonzero(y), np.flatnonzero(~y)
    draws = [np.concatenate([rng.choice(pos, len(pos)), rng.choice(neg, len(neg))])
             for _ in range(n)]
    rows = []
    for metric, fn in SCORES.items():
        base = np.array([fn(y[i], scores["probability"][i]) for i in draws])
        for style, s in scores.items():
            mine = np.array([fn(y[i], s[i]) for i in draws])
            row = {"where": where, "metric": metric, "style": style, "founders": len(y),
                   "value": float(fn(y, s)), "lo": float(np.percentile(mine, 2.5)),
                   "hi": float(np.percentile(mine, 97.5))}
            if style != "probability":
                d = mine - base
                lo, hi = float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))
                row |= {"minus_probability": float(fn(y, s) - fn(y, scores["probability"])),
                        "diff_lo": lo, "diff_hi": hi, "excludes_zero": bool(lo > 0 or hi < 0)}
            rows.append(row)
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--bootstrap", type=int, default=M.BOOTSTRAP)
    args = ap.parse_args(argv)
    out = EXPERIMENT / args.run
    if out.exists():
        raise SystemExit(f"{out} exists: results are never overwritten")

    x_train, y_train = load("train")
    x_val, y_val = load("val")
    cv = StratifiedKFold(5, shuffle=True, random_state=M.SEED)
    train_scores, val_scores = {}, {}
    for style, as_read in STYLES.items():
        a, b = as_read(x_train), as_read(x_val)
        train_scores[style] = cross_val_predict(head(), a, y_train, cv=cv,
                                                method="predict_proba")[:, 1]
        val_scores[style] = head().fit(a, y_train).predict_proba(b)[:, 1]
    rows = (compare(y_train, train_scores, "train, 5-fold cross-validation", args.bootstrap)
            + compare(y_val, val_scores, "val, fitted on train", args.bootstrap))

    out.mkdir(parents=True)
    with (out / "answer_styles.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)
    near = float(((x_train < 0.1) | (x_train > 0.9)).mean())
    (out / "config.json").write_text(json.dumps({
        "step": "S2", "data": "stage 1's generated founders; train and val; test not read",
        "answers": "data/answers/{train,val}.csv: Kev-0.6B's probability of yes, 40 questions",
        "reader": "LogisticRegression(max_iter=5000), scikit-learn defaults otherwise",
        "cross_validation": {"folds": 5, "stratified": True, "seed": M.SEED},
        "bootstrap": {"resamples": args.bootstrap, "seed": M.SEED, "stratified": True,
                      "paired": True},
        "band_edges": BAND_EDGES.tolist(), "band_middles": BAND_MIDDLES.tolist(),
        "share_of_train_answers_within_0.1_of_0_or_1": near,
    }, indent=2) + "\n", encoding="utf-8")

    lines = ["# S2 · What each way of writing the answers keeps", "",
             "A plain logistic regression reads the 40 answers as far as each text style lets "
             "it. Differences are the style minus the full probability, on the same founders, "
             f"with a 95% paired interval ({args.bootstrap:,} stratified resamples).", ""]
    for where in dict.fromkeys(r["where"] for r in rows):
        lines += [f"**{where.capitalize()}** ({next(r['founders'] for r in rows if r['where'] == where):,} founders)", "",
                  "| Style | ROC-AUC | Minus probability | PR-AUC | Minus probability |",
                  "|---|---|---|---|---|"]
        for style in STYLES:
            cells = []
            for metric in SCORES:
                r = next(x for x in rows if (x["where"], x["metric"], x["style"]) ==
                         (where, metric, style))
                cells.append(f"{r['value']:.3f} ({r['lo']:.3f} to {r['hi']:.3f})")
                cells.append("" if style == "probability" else
                             f"{r['minus_probability']:+.3f} ({r['diff_lo']:+.3f} to "
                             f"{r['diff_hi']:+.3f})")
            lines.append(f"| {style} | " + " | ".join(cells) + " |")
        lines.append("")
    (out / "answer_styles.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"share of train answers within 0.1 of 0 or 1: {near:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
