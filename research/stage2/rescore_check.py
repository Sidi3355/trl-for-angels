"""Check stored S1 predictions by scoring a run of founders again, from scratch.

    python research/stage2/rescore_check.py --condition extra --start 700 --stop 1100 --device cpu

Scores founders start..stop-1 (in VCBench's row order) again in a new process, with an empty
TRL cache and a newly started Kev server, and compares them with the probabilities stored in
data/stage2/vcbench/predictions/kev_<condition>.csv. Prints how many were compared and the
largest absolute difference. No label is read and no metric is computed.

Why it exists: on 2026-12-05, while the EXTRA run was scoring founders about 750 to 1,000,
the TRL checkout that this environment imports was briefly switched to another branch (a
mistake, undone within minutes). The running process had already imported TRL, so it should
not have been affected. This check is the evidence.
"""

from __future__ import annotations

import argparse
import csv
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import KEV_BASE, ROOT, kev_server  # noqa: E402
from kev_predict import direct_scores  # noqa: E402
from transfer_predict import OUT  # noqa: E402
from vcbench import load  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--condition", choices=("extra", "c4"), required=True)
    ap.add_argument("--run", default=None, help="c4: the fine-tuned checkpoint")
    ap.add_argument("--start", type=int, required=True)
    ap.add_argument("--stop", type=int, required=True)
    ap.add_argument("--kev-dir", type=Path, default=ROOT.parent / "kev")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--port", type=int, default=8011)
    args = ap.parse_args(argv)
    if args.condition == "c4" and not args.run:
        ap.error("--run is needed for c4")

    import think_reason_learn
    from think_reason_learn.llm import set_config

    ids, texts, _, _ = load()
    with (OUT / f"kev_{args.condition}.csv").open(newline="", encoding="utf-8") as fh:
        stored = {r["id"]: float(r["p_success"]) for r in csv.DictReader(fh)}
    rows = range(args.start, args.stop)
    with tempfile.TemporaryDirectory() as cache:
        set_config(cache_dir=Path(cache))  # empty: every founder is scored again
        with kev_server(args.kev_dir, run=args.run or KEV_BASE, port=args.port,
                        device=args.device,
                        log=ROOT / ".cache" / "logs" / "stage2_rescore.log") as url:
            again = direct_scores(url, f"kev-{args.condition}-rescore", [texts[i] for i in rows])
    # The file keeps six significant figures, so compare at that precision.
    diffs = [abs(float(f"{p:.6g}") - stored[ids[i]]) for i, p in zip(rows, again)]
    print(f"TRL {think_reason_learn.__version__}; {args.condition}: founders {args.start} to "
          f"{args.stop - 1} scored again ({len(diffs)}). Largest absolute difference from the "
          f"stored probability: {max(diffs):.2e}. Founders differing by more than 1e-4: "
          f"{sum(d > 1e-4 for d in diffs)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
