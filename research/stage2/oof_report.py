"""S3 report: Kev fine-tuned on real founders, scored out of fold on VCBench's public split.

    python research/stage2/oof_report.py --run <dated folder>

Reads the per-fold predictions research/stage2/vcbench_oof.py wrote
(data/stage2/vcbench/predictions/kev_ft_<arm>_fold<k>.csv), S1's predictions for the two
models that never saw a real founder (kev_extra.csv, kev_c4.csv), and VCBench's labels and
folds from the private toolkit at run time. Writes
results/stage2/experiments/s3_vcbench_finetune/<run>/ with the same files as S1's report.
Nothing written holds a label or a profile. An existing run folder is never overwritten.

Each fine-tuned arm's probability for a founder comes from the fold model that was neither
trained nor tuned on that founder, with its temperature fitted on that model's own val fold.
Metrics and intervals are S1's (research/stage2/transfer_report.py): ROC-AUC (main), PR-AUC,
Brier and ECE as shipped and after cross-fitted Platt scaling, F0.5 with a cross-fitted
threshold, 1,000 stratified bootstrap resamples shared by every model so differences are
paired.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import metrics as M  # noqa: E402
import transfer_report as R  # noqa: E402
from common import POSITIVE, QUESTION, ROOT  # noqa: E402
from vcbench import DATASET, load, toolkit_dir  # noqa: E402
from vcbench_oof import ARMS  # noqa: E402

EXPERIMENT = ROOT / "results" / "stage2" / "experiments" / "s3_vcbench_finetune"
FT = {"ft_released": ("FT", "Kev fine-tuned on real founders, from the released checkpoint"),
      "ft_c4init": ("FT-C4", "Kev fine-tuned on real founders, from stage 1's C4")}
# With EXTRA's purple and C4's green, amber and pink pass the dataviz validator on every pair
# (blue fails against the purple, orange against the green). Both are light on white, so each
# series also has its own marker shape, a direct label and a row in reliability_table.csv.
FT_STYLE = {"ft_released": ("#eda100", "o"), "ft_c4init": ("#e87ba4", "s")}
# (A, B, what A minus B answers); only the pairs whose models were run are reported.
COMPARISONS = [
    ("ft_released", "extra", "what training on real founders adds to the released Kev"),
    ("ft_released", "c4", "training on real founders against training on generated ones"),
    ("ft_c4init", "ft_released", "starting from C4 against starting from the released Kev"),
    ("ft_c4init", "c4", "what training on real founders adds to C4"),
]
PAIRED = ("roc_auc", "pr_auc", "brier", "ece", "f05", "precision", "recall")


def read_folds(arm: str, ids: list[str]) -> np.ndarray | None:
    """An arm's out-of-fold probabilities in row order; None if the arm was not run."""
    files = sorted(R.PREDICTIONS.glob(f"kev_ft_{arm}_fold*.csv"))
    if not files:
        return None
    got: dict[str, float] = {}
    for path in files:
        with path.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["id"] in got:
                    raise SystemExit(f"{path}: founder {r['id']} is in two fold files")
                got[r["id"]] = float(r["p_success"])
    missing = [i for i in ids if i not in got]
    if missing:
        raise SystemExit(f"{arm}: {len(missing)} of {len(ids)} founders have no score yet "
                         f"({len(files)} fold files found)")
    return np.array([got[i] for i in ids])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", required=True, help="the dated subfolder to write")
    ap.add_argument("--bootstrap", type=int, default=M.BOOTSTRAP)
    args = ap.parse_args(argv)
    out = EXPERIMENT / args.run
    if out.exists():
        raise SystemExit(f"{out} exists: results are never overwritten")

    ids, _, labels, folds_list = load()
    y = np.array([lab == POSITIVE for lab in labels])
    folds = np.array(folds_list)
    names = {**R.NAMES, **FT}
    style = {**R.STYLE, **FT_STYLE}
    R.NAMES.update(FT)
    R.STYLE.update(FT_STYLE)

    variants: dict[str, dict] = {}
    for arm in ARMS:
        p = read_folds(arm, ids)
        if p is not None:
            variants[f"ft_{arm}"] = {"p": p}
    if not variants:
        raise SystemExit("no fine-tuned arm has predictions yet")
    for c in ("extra", "c4"):  # S1's models, as the reference
        variants[c] = {"p": R.read_predictions(c, ids)}
    for v in variants.values():
        v["platt"] = R.platt_crossfit(v["p"], y, folds)
        v["decisions"] = R.decisions_crossfit(v["p"], y, folds)

    point = {c: R.score(v, y) for c, v in variants.items()}
    draws = R.bootstrap(variants, y, args.bootstrap, M.SEED)
    shown = [m for m in R.METRICS if not m.endswith("_shift")]

    rows = []
    for c, v in variants.items():
        row = {"condition": c, "name": f"{names[c][0]} ({names[c][1]})", "dataset": DATASET,
               "n": len(y), "positives": int(y.sum()),
               "predicted_positive": int(v["decisions"].sum())}
        for m in shown:
            lo, hi = R.interval(draws[c][m])
            row |= {m: point[c][m], f"{m}_lo": lo, f"{m}_hi": hi}
        q = np.percentile(v["p"], [50, 90, 99])
        row |= {"p_mean": float(v["p"].mean()), "p_p50": float(q[0]), "p_p90": float(q[1]),
                "p_p99": float(q[2]), "p_max": float(v["p"].max()),
                "above_half": int((v["p"] > 0.5).sum())}
        rows.append(row)

    paired = []
    for a, b, what in COMPARISONS:
        if a not in variants or b not in variants:
            continue
        for m in PAIRED:
            lo, hi = R.interval(draws[a][m] - draws[b][m])
            d = point[a][m] - point[b][m]
            excludes = bool(lo > 0 or hi < 0)
            better = a if (d > 0) == R.HIGHER_BETTER[m] else b
            paired.append({"a": a, "b": b, "question": what, "metric": m, "a_value": point[a][m],
                           "b_value": point[b][m], "difference": d, "lo": lo, "hi": hi,
                           "excludes_zero": excludes, "favours": better if excludes else "neither"})

    by_fold = []
    for c in variants:
        if not c.startswith("ft_"):
            continue
        for k in np.unique(folds):
            mask = folds == k
            by_fold.append({"condition": c, "fold": int(k), "founders": int(mask.sum()),
                            "positives": int(y[mask].sum()),
                            "roc_auc": float(roc_auc_score(y[mask], variants[c]["p"][mask])),
                            "ece": M.ece(variants[c]["p"][mask], y[mask]),
                            "p_max": float(variants[c]["p"][mask].max())})

    out.mkdir(parents=True)
    R.write_csv(out / "metrics.csv", rows)
    R.write_csv(out / "paired.csv", paired)
    R.write_csv(out / "by_fold.csv", by_fold)
    table = []
    for c, v in variants.items():
        for label, key in (("as shipped", "p"), ("Platt, cross-fitted", "platt")):
            table += [{"condition": c, "calibration": label, **b}
                      for b in M.reliability(v[key], y) if b["count"]]
    R.write_csv(out / "reliability_table.csv", table)
    R.write_csv(out / "predictions.csv", [
        {"id": i, "condition": c, "p_success": f"{v['p'][n]:.6g}"}
        for c, v in variants.items() if c.startswith("ft_") for n, i in enumerate(ids)])
    (out / "config.json").write_text(json.dumps({
        "step": "S3", "dataset": DATASET, "founders": len(y), "successful": int(y.sum()),
        "question": QUESTION, "arms": {f"ft_{a}": ARMS[a] for a in ARMS if f"ft_{a}" in variants},
        "folds": "the kit's five: three to train, the next one to choose the checkpoint and "
                 "fit the temperature, one to score",
        "recipe": "research/train_kev.py (stage 1's), gradient checkpointing on",
        "bootstrap": {"resamples": args.bootstrap, "seed": M.SEED, "stratified": True,
                      "paired": True},
        "ece_bins": M.ECE_BINS, "beta": M.BETA,
        "threshold": "TRL best_threshold on four folds' scores, applied to the fifth",
        "code": {"this_repo": R.git_head(ROOT), "toolkit": R.git_head(toolkit_dir())},
    }, indent=2) + "\n", encoding="utf-8")

    def cell(r: dict, m: str) -> str:
        return f"{r[m]:.3f} ({r[m + '_lo']:.3f} to {r[m + '_hi']:.3f})"

    lines = ["# S3 · Kev fine-tuned on real founders (VCBench public split, out of fold)", "",
             f"{len(y):,} founders, {int(y.sum())} successful ({y.mean():.1%}). 95% intervals "
             f"from {args.bootstrap:,} stratified bootstrap resamples. Columns are explained "
             "in [metrics_dictionary.md](../metrics_dictionary.md).", "",
             "| | ROC-AUC | PR-AUC | ECE as shipped | ECE after Platt | F0.5 | Precision | "
             "Recall | Highest probability | Founders above 0.5 |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['name']} | {cell(r, 'roc_auc')} | {cell(r, 'pr_auc')} | "
                     f"{cell(r, 'ece')} | {cell(r, 'ece_platt')} | {cell(r, 'f05')} | "
                     f"{r['precision']:.3f} | {r['recall']:.3f} | {r['p_max']:.2f} | "
                     f"{r['above_half']} |")
    for a, b, what in COMPARISONS:
        part = [r for r in paired if (r["a"], r["b"]) == (a, b)]
        if not part:
            continue
        lines += ["", f"**{names[a][0]} minus {names[b][0]}: {what}.**", "",
                  "| Metric | Difference | Interval excludes zero |", "|---|---|---|"]
        for r in part:
            verdict = f"yes, favours {names[r['favours']][0]}" if r["excludes_zero"] else "no"
            lines.append(f"| {r['metric']} | {r['difference']:+.3f} ({r['lo']:+.3f} to "
                         f"{r['hi']:+.3f}) | {verdict} |")
    lines += ["", "**By fold** (each fold scored by its own model):", "",
              "| Model | Fold | Founders | Successful | ROC-AUC | ECE | Highest probability |",
              "|---|---|---|---|---|---|---|"]
    for r in by_fold:
        lines.append(f"| {names[r['condition']][0]} | {r['fold']} | {r['founders']} | "
                     f"{r['positives']} | {r['roc_auc']:.3f} | {r['ece']:.3f} | "
                     f"{r['p_max']:.2f} |")
    (out / "metrics.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    footer = f"{len(y):,} real founders, VCBench public split, out of fold. 10 equal-width " \
             "bins. Hollow markers: bins with fewer than 5 founders."
    order = [c for c in ("ft_released", "ft_c4init", "c4", "extra") if c in variants]
    R.plot_reliability(
        [(f"{names[c][0]}: {names[c][1]}", names[c][0], *style[c], True, variants[c]["p"], y)
         for c in order],
        out / "plots" / "reliability_finetuned_vs_untrained_vcbench.png",
        "As shipped, on real founders", footer)
    R.plot_distributions({c: variants[c]["p"] for c in order}, float(y.mean()),
                         out / "plots" / "probabilities_finetuned_vs_untrained_vcbench.png")
    print((out / "metrics.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
