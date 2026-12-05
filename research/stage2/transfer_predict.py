"""S1: Kev's predictions for the real founders of VCBench's public split, all through TRL.

    python research/stage2/transfer_predict.py --condition extra --device cpu
    python research/stage2/transfer_predict.py --condition c4 --device cpu \
        --run Sidi3355/trl-for-angels-kev-c4@<commit>

  extra  Kev-0.6B as released, zero-shot (stage 1's EXTRA)
  c4     Kev fine-tuned on stage 1's 2,000 generated founders (stage 1's C4)

Neither model has seen a VCBench founder or label, so every founder is a test founder. Each
model reads the profile exactly as VCBench words it and is asked stage 1's research question,
through TRL's LLMSession, as in research/kev_predict.py. Nothing is fitted or tuned here.

Writes data/stage2/vcbench/predictions/kev_<condition>.csv with the founder id and P(success)
only: no label and no profile text, so the file can sit in a public repository. Founders are
scored in chunks and the file is appended to, so a stopped run carries on where it left off.
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import KEV_BASE, ROOT, kev_server  # noqa: E402
from kev_predict import direct_scores  # noqa: E402
from vcbench import DATASET, load  # noqa: E402

OUT = ROOT / "data" / "stage2" / "vcbench" / "predictions"
COLUMNS = ["id", "dataset", "condition", "p_success"]


def done_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    with path.open(newline="", encoding="utf-8") as fh:
        return {r["id"] for r in csv.DictReader(fh)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--condition", choices=("extra", "c4"), required=True)
    ap.add_argument("--run", default=None, help="c4: the fine-tuned checkpoint to score")
    ap.add_argument("--kev-dir", type=Path, default=ROOT.parent / "kev")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--cache-dir", type=Path, default=ROOT / ".cache" / "trl_stage2")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--port", type=int, default=8010)
    ap.add_argument("--chunk", type=int, default=250)
    ap.add_argument("--limit", type=int, default=0, help="score only the first N (timing)")
    args = ap.parse_args(argv)
    if args.condition == "c4" and not args.run:
        ap.error("--run is needed for c4")

    from think_reason_learn.llm import set_config

    set_config(cache_dir=args.cache_dir)
    ids, texts, _, _ = load()
    if args.limit:
        ids, texts = ids[: args.limit], texts[: args.limit]
    path = args.out / f"kev_{args.condition}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    have = done_ids(path)
    todo = [(i, t) for i, t in zip(ids, texts) if i not in have]
    print(f"{args.condition}: {len(ids)} founders, {len(have)} already scored", flush=True)
    if not todo:
        return 0
    name = f"kev-{args.condition}"  # its own name, so TRL's cache never mixes checkpoints
    with kev_server(args.kev_dir, run=args.run or KEV_BASE, port=args.port, device=args.device,
                    log=ROOT / ".cache" / "logs" / f"stage2_kev_{args.condition}.log") as url:
        t0 = time.time()
        for start in range(0, len(todo), args.chunk):
            part = todo[start:start + args.chunk]
            scores = direct_scores(url, name, [t for _, t in part])
            new = not path.exists()
            with path.open("a", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                if new:
                    w.writerow(COLUMNS)
                for (rid, _), p in zip(part, scores):
                    w.writerow([rid, DATASET, args.condition, f"{p:.6g}"])
            n = start + len(part)
            rate = n / (time.time() - t0)
            print(f"  {n}/{len(todo)} scored, {rate:.2f} founders/s, about "
                  f"{(len(todo) - n) / rate / 60:.0f} min left", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
