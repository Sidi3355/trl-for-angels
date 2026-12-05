"""S1 report: Kev's predictions for VCBench's real founders, scored as pre-registered.

    python research/stage2/transfer_report.py --run 2026-12-05

Reads data/stage2/vcbench/predictions/kev_{extra,c4}.csv, and VCBench's labels and folds from
the private toolkit at run time. Writes results/stage2/experiments/s1_vcbench_transfer/<run>/:
metrics.{csv,md}, paired.csv, reliability_table.csv, predictions.csv, config.json and plots/.
Nothing written holds a label, a fold or a profile (MASTER_PLAN section 12.2). An existing
run folder is never overwritten.

The analysis is the one in PREREGISTRATION.md:

  ranking       ROC-AUC (main) and PR-AUC, on the probabilities as shipped
  calibration   Brier and ECE three ways: as shipped; after a prior shift from stage 1's
                base rate to VCBench's (C4 only); after Platt scaling fitted on four of the
                kit's folds and applied to the fifth
  decisions     F0.5, precision and recall, the threshold chosen on four folds with TRL's
                best_threshold and applied to the fifth
  intervals     95%, from 1,000 stratified bootstrap resamples (seed 42); the same resamples
                serve both models, so C4 minus EXTRA is a paired difference
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import metrics as M  # noqa: E402
from common import KEV_BASE, POSITIVE, QUESTION, ROOT, load_split  # noqa: E402
from vcbench import DATASET, load, toolkit_dir  # noqa: E402

PREDICTIONS = ROOT / "data" / "stage2" / "vcbench" / "predictions"
EXPERIMENT = ROOT / "results" / "stage2" / "experiments" / "s1_vcbench_transfer"
NAMES = {"extra": ("EXTRA", "released Kev on the profile"),
         "c4": ("C4", "Kev fine-tuned on generated founders, on the profile")}
# Stage 1's colours and markers for these two conditions (research/evaluate.py), so each looks
# the same in every plot of the project. Checked as a pair with the dataviz validator.
STYLE = {"extra": ("#6250d6", "X"), "c4": ("#008300", "P")}
SURFACE, TEXT, TEXT_2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
EPS = 1e-6


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-z))


def prior_shift(p: np.ndarray, old_rate: float, new_rate: float) -> np.ndarray:
    """Move a model's odds from the base rate it was trained at to the one it now faces."""
    shift = np.log(new_rate / (1 - new_rate)) - np.log(old_rate / (1 - old_rate))
    return sigmoid(logit(p) + shift)


def platt_crossfit(p: np.ndarray, y: np.ndarray, folds: np.ndarray) -> np.ndarray:
    """Slope and intercept on the log-odds, fitted on four folds and applied to the fifth."""
    z, out = logit(p).reshape(-1, 1), np.full(len(p), np.nan)
    for k in np.unique(folds):
        fit, score = folds != k, folds == k
        model = LogisticRegression(C=np.inf, max_iter=1000).fit(z[fit], y[fit])
        out[score] = model.predict_proba(z[score])[:, 1]
    return out


def decisions_crossfit(p: np.ndarray, y: np.ndarray, folds: np.ndarray) -> np.ndarray:
    """Each founder's decision at the F0.5-best threshold of the other four folds."""
    out = np.zeros(len(p), bool)
    for k in np.unique(folds):
        fit, score = folds != k, folds == k
        out[score] = p[score] >= M.tune_threshold(p[fit], y[fit]) - 1e-9
    return out


def score(v: dict, y: np.ndarray) -> dict:
    """Every pre-registered metric for one model's variants, on these founders."""
    d = v["decisions"]
    tp, fp, fn = int((d & y).sum()), int((d & ~y).sum()), int((~d & y).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    out = {"roc_auc": float(roc_auc_score(y, v["p"])),
           "pr_auc": float(average_precision_score(y, v["p"])),
           "brier": M.brier(v["p"], y), "ece": M.ece(v["p"], y),
           "brier_platt": M.brier(v["platt"], y), "ece_platt": M.ece(v["platt"], y),
           "f05": M.fbeta(precision, recall), "precision": precision, "recall": recall}
    if "shift" in v:
        out |= {"brier_shift": M.brier(v["shift"], y), "ece_shift": M.ece(v["shift"], y)}
    return out


METRICS = ("roc_auc", "pr_auc", "brier", "ece", "brier_shift", "ece_shift", "brier_platt",
           "ece_platt", "f05", "precision", "recall")
PAIRED = ("roc_auc", "pr_auc", "brier", "ece", "brier_platt", "ece_platt", "f05", "precision",
          "recall")
HIGHER_BETTER = {"roc_auc": True, "pr_auc": True, "f05": True, "precision": True,
                 "recall": True, "brier": False, "ece": False, "brier_platt": False,
                 "ece_platt": False}


def bootstrap(variants: dict[str, dict], y: np.ndarray, n: int, seed: int):
    """Stratified resamples, the same founders for every model in each draw."""
    rng = np.random.default_rng(seed)
    pos, neg = np.flatnonzero(y), np.flatnonzero(~y)
    draws = {c: {m: [] for m in METRICS} for c in variants}
    for _ in range(n):
        idx = np.concatenate([rng.choice(pos, len(pos)), rng.choice(neg, len(neg))])
        for c, v in variants.items():
            s = score({k: a[idx] for k, a in v.items()}, y[idx])
            for m, value in s.items():
                draws[c][m].append(value)
    return {c: {m: np.asarray(x) for m, x in d.items() if x} for c, d in draws.items()}


def interval(x: np.ndarray) -> tuple[float, float]:
    return float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))


def read_predictions(condition: str, ids: list[str]) -> np.ndarray:
    path = PREDICTIONS / f"kev_{condition}.csv"
    with path.open(newline="", encoding="utf-8") as fh:
        got = {r["id"]: float(r["p_success"]) for r in csv.DictReader(fh)}
    missing = [i for i in ids if i not in got]
    if missing:
        raise SystemExit(f"{path}: {len(missing)} of {len(ids)} founders are not scored yet")
    return np.array([got[i] for i in ids])


def write_csv(path: Path, rows: list[dict]) -> None:
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def git_head(path: Path) -> str:
    try:
        return subprocess.run(["git", "-C", str(path), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def plot_reliability(series: list[tuple], path: Path, title: str, footer: str) -> None:
    """series: (legend label, short label, colour, marker, solid?, p, y)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6.4, 5.3 + 0.2 * len(series)), dpi=200)
    ends: list[list] = []
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    ax.plot([0, 1], [0, 1], color=TEXT_2, lw=1, zorder=1)
    ax.text(0.97, 0.91, "perfectly calibrated", color=TEXT_2, fontsize=8, ha="right",
            rotation=40, rotation_mode="anchor")
    for label, short, color, marker, solid, p, y in series:
        bins = [b for b in M.reliability(p, y) if b["count"]]
        xs = [b["mean_predicted"] for b in bins]
        ys = [b["share_successful"] for b in bins]
        ax.plot(xs, ys, color=color, lw=2, zorder=3, label=label,
                ls="-" if solid else (0, (1, 1.6)))
        for x, yv, b in zip(xs, ys, bins):
            ax.plot([x], [yv], marker=marker, ms=8, zorder=4, mew=1.5,
                    color=color if b["count"] >= 5 else SURFACE,
                    markeredgecolor=SURFACE if b["count"] >= 5 else color)
        if xs:
            ends.append([xs[-1], ys[-1], min(max(ys[-1], 0.02), 0.98), short])
    # Direct labels at each line's last point; labels that would overlap are moved apart.
    for _ in range(20):
        for a in ends:
            for b in ends:
                if a is not b and abs(a[0] - b[0]) < 0.2 and 0 <= b[2] - a[2] < 0.05:
                    up = min((0.05 - (b[2] - a[2])) / 2, 0.98 - b[2])  # stay inside the axes
                    b[2] += up
                    a[2] = b[2] - 0.05
    for x, yv, at, short in ends:
        ax.annotate(short, (x, yv), xytext=(x + 0.018, at), textcoords="data",
                    color=TEXT, fontsize=9, va="center")
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.set_xlabel("Predicted probability of success (bin average)", color=TEXT, fontsize=10)
    ax.set_ylabel("Share of founders who succeeded", color=TEXT, fontsize=10)
    ax.set_title(title, color=TEXT, fontsize=11, loc="left")
    ax.grid(color=GRID, lw=0.8)
    ax.tick_params(colors=TEXT_2, labelsize=8)
    for spine in ax.spines.values():
        spine.set_visible(False)
    # Below the axes: inside them a legend sits on top of whichever line runs there.
    ax.legend(loc="upper left", bbox_to_anchor=(0, -0.13), fontsize=8, frameon=False,
              labelcolor=TEXT, borderaxespad=0)
    fig.text(0.01, 0.01, footer, color=TEXT_2, fontsize=7)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)


def plot_distributions(ps: dict[str, np.ndarray], base_rate: float, path: Path) -> None:
    """How many founders get each probability: one panel per model, the same scales."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    edges = np.linspace(0, 1, 41)
    fig, axes = plt.subplots(len(ps), 1, figsize=(6.4, 1.6 + 1.5 * len(ps)), dpi=200,
                             sharex=True, sharey=True)
    fig.patch.set_facecolor(SURFACE)
    for ax, (c, p) in zip(np.atleast_1d(axes), ps.items()):
        ax.set_facecolor(SURFACE)
        share = np.histogram(p, bins=edges)[0] / len(p)
        ax.bar(edges[:-1], share, width=np.diff(edges) * 0.82, align="edge", color=STYLE[c][0],
               zorder=3)
        ax.axvline(base_rate, color=TEXT_2, lw=1, zorder=2)
        ax.set_title(f"{NAMES[c][0]}: {NAMES[c][1]}. Highest probability {p.max():.2f}",
                     color=TEXT, fontsize=9, loc="left")
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.tick_params(colors=TEXT_2, labelsize=8)
        ax.set_ylabel("Share of founders", color=TEXT, fontsize=9)
        for spine in ax.spines.values():
            spine.set_visible(False)
    top = np.atleast_1d(axes)[0]
    top.annotate(f"VCBench base rate {base_rate:.2f}", (base_rate, top.get_ylim()[1] * 0.9),
                 xytext=(5, 0), textcoords="offset points", color=TEXT_2, fontsize=8, va="top")
    np.atleast_1d(axes)[-1].set_xlabel("Predicted probability of success, as shipped",
                                       color=TEXT, fontsize=10)
    np.atleast_1d(axes)[-1].set_xlim(0, 1)
    n = len(next(iter(ps.values())))
    fig.suptitle(f"What each model says about {n:,} real founders", color=TEXT, fontsize=11,
                 x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", required=True, help="the dated subfolder to write, e.g. 2026-12-05")
    ap.add_argument("--c4-run", default="Sidi3355/trl-for-angels-kev-c4@"
                    "931ccd8caddb4abc90db09bdca01dceeda77f248")
    ap.add_argument("--bootstrap", type=int, default=M.BOOTSTRAP)
    args = ap.parse_args(argv)

    out = EXPERIMENT / args.run
    if out.exists():
        raise SystemExit(f"{out} exists: results are never overwritten")

    ids, _, labels, folds_list = load()
    y = np.array([lab == POSITIVE for lab in labels])
    folds = np.array(folds_list)
    base_rate = float(y.mean())
    _, _, train_labels = load_split(ROOT / "data" / "splits", "train")
    train_rate = float(np.mean([lab == POSITIVE for lab in train_labels]))

    variants: dict[str, dict] = {}
    for c in NAMES:
        p = read_predictions(c, ids)
        variants[c] = {"p": p, "platt": platt_crossfit(p, y, folds),
                       "decisions": decisions_crossfit(p, y, folds)}
    variants["c4"]["shift"] = prior_shift(variants["c4"]["p"], train_rate, base_rate)

    point = {c: score(v, y) for c, v in variants.items()}
    draws = bootstrap(variants, y, args.bootstrap, M.SEED)

    rows = []
    for c, v in variants.items():
        row = {"condition": c, "name": f"{NAMES[c][0]} ({NAMES[c][1]})", "dataset": DATASET,
               "n": len(y), "positives": int(y.sum()),
               "predicted_positive": int(v["decisions"].sum())}
        for m in METRICS:
            if m in point[c]:
                lo, hi = interval(draws[c][m])
                row |= {m: point[c][m], f"{m}_lo": lo, f"{m}_hi": hi}
            else:
                row |= {m: "", f"{m}_lo": "", f"{m}_hi": ""}
        q = np.percentile(v["p"], [50, 90, 99])
        row |= {"p_mean": float(v["p"].mean()), "p_p50": float(q[0]), "p_p90": float(q[1]),
                "p_p99": float(q[2]), "p_max": float(v["p"].max())}
        rows.append(row)

    paired = []
    for m in PAIRED:
        diff = draws["c4"][m] - draws["extra"][m]
        lo, hi = interval(diff)
        d = point["c4"][m] - point["extra"][m]
        better = "c4" if (d > 0) == HIGHER_BETTER[m] else "extra"
        paired.append({"metric": m, "c4": point["c4"][m], "extra": point["extra"][m],
                       "difference": d, "lo": lo, "hi": hi,
                       "excludes_zero": bool(lo > 0 or hi < 0),
                       "favours": better if (lo > 0 or hi < 0) else "neither"})

    out.mkdir(parents=True)
    write_csv(out / "metrics.csv", rows)
    write_csv(out / "paired.csv", paired)
    table = []
    for c, v in variants.items():
        for name, key in (("as shipped", "p"), ("prior shift", "shift"), ("Platt, cross-fitted",
                                                                          "platt")):
            if key in v:
                table += [{"condition": c, "calibration": name, **b}
                          for b in M.reliability(v[key], y) if b["count"]]
    write_csv(out / "reliability_table.csv", table)
    write_csv(out / "predictions.csv", [
        {"id": i, "condition": c, "p_success": f"{v['p'][n]:.6g}",
         "p_prior_shift": f"{v['shift'][n]:.6g}" if "shift" in v else ""}
        for c, v in variants.items() for n, i in enumerate(ids)])
    (out / "config.json").write_text(json.dumps({
        "step": "S1", "dataset": DATASET, "founders": len(y), "successful": int(y.sum()),
        "question": QUESTION,
        "models": {"extra": KEV_BASE, "c4": args.c4_run},
        "stage1_train_base_rate": train_rate, "vcbench_base_rate": base_rate,
        "bootstrap": {"resamples": args.bootstrap, "seed": M.SEED, "stratified": True,
                      "paired": True},
        "ece_bins": M.ECE_BINS, "beta": M.BETA,
        "threshold": "TRL best_threshold on four folds, applied to the fifth",
        "platt": "logistic regression on the log-odds, no penalty, four folds to the fifth",
        "code": {"this_repo": git_head(ROOT), "trl_fork": git_head(ROOT.parent /
                                                                   "think-reason-learn"),
                 "kev": git_head(ROOT.parent / "kev"), "toolkit": git_head(toolkit_dir())},
    }, indent=2) + "\n", encoding="utf-8")

    def cell(r: dict, m: str) -> str:
        return f"{r[m]:.3f} ({r[m + '_lo']:.3f} to {r[m + '_hi']:.3f})" if r[m] != "" else "n/a"

    lines = ["# S1 · Kev on 4,500 real founders (VCBench public split)", "",
             f"{len(y):,} founders, {int(y.sum())} successful ({base_rate:.1%}). 95% intervals "
             f"from {args.bootstrap:,} stratified bootstrap resamples. Columns are explained in "
             "[metrics_dictionary.md](../metrics_dictionary.md).", "",
             "| | ROC-AUC | PR-AUC | ECE as shipped | ECE after prior shift | "
             "ECE after Platt | F0.5 | Highest probability |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['name']} | {cell(r, 'roc_auc')} | {cell(r, 'pr_auc')} | "
                     f"{cell(r, 'ece')} | {cell(r, 'ece_shift')} | {cell(r, 'ece_platt')} | "
                     f"{cell(r, 'f05')} | {r['p_max']:.2f} |")
    lines += ["", "**C4 minus EXTRA, on the same founders:**", "",
              "| Metric | C4 | EXTRA | Difference | Interval excludes zero |", "|---|---|---|---|---|"]
    for r in paired:
        lines.append(f"| {r['metric']} | {r['c4']:.3f} | {r['extra']:.3f} | "
                     f"{r['difference']:+.3f} ({r['lo']:+.3f} to {r['hi']:+.3f}) | "
                     f"{'yes, favours ' + NAMES[r['favours']][0] if r['excludes_zero'] else 'no'} |")
    (out / "metrics.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    footer = f"{len(y):,} real founders, VCBench public split. 10 equal-width bins. " \
             "Hollow markers: bins with fewer than 5 founders."
    plot_reliability(
        [(f"{NAMES[c][0]}: {NAMES[c][1]}", NAMES[c][0], *STYLE[c], True, variants[c]["p"], y)
         for c in NAMES],
        out / "plots" / "reliability_extra_vs_c4_vcbench.png",
        "As shipped, on real founders neither model has seen", footer)
    plot_reliability(
        [("C4 as shipped (learned a 20% base rate)", "as shipped", *STYLE["c4"], True,
          variants["c4"]["p"], y),
         (f"C4 after the shift to VCBench's {base_rate:.0%} base rate", "shifted",
          *STYLE["c4"], False, variants["c4"]["shift"], y)],
        out / "plots" / "reliability_c4_prior_shift_vcbench.png",
        "C4 before and after correcting for the base rate", footer)
    plot_distributions({c: variants[c]["p"] for c in NAMES}, base_rate,
                       out / "plots" / "probabilities_extra_vs_c4_vcbench.png")
    print((out / "metrics.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
