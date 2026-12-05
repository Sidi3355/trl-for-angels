"""S3: Kev fine-tuned on real founders, scored out of fold on VCBench's public split.

    python research/stage2/vcbench_oof.py --arm released --folds 0,1,2 --gpu 0 \
        --kev-dir <kev> --work <private folder> --out-root <folder that is published>

VCBench's public split comes with five folds. For each fold k this fine-tunes Kev-0.6B on
three folds, chooses the checkpoint and fits its temperature on a fourth (fold k+1), and then
scores fold k, which that model has never seen, through TRL's LLMSession exactly as S1 did.
Put together, the five folds give every founder a probability from a model that was neither
trained nor tuned on them.

  --arm released   start from Kev-0.6B as released
  --arm c4init     start from stage 1's C4 (Kev fine-tuned on generated founders)

Fine-tuning is stage 1's recipe unchanged (research/train_kev.py: one epoch, then a second,
the lowest val log-loss kept, learning rate 2e-5), run in Kev's own environment.

Two folders, kept apart because VCBench's profiles and labels are private (MASTER_PLAN
section 12.2). --work holds the training files, checkpoints and Kev's per-founder val scores,
and is never published. --out-root gets only what may be public: each founder's id and
probability (data/stage2/vcbench/predictions/kev_ft_<arm>_fold<k>.csv, one file per fold so
two GPUs can work on one arm), each fold's report (val log-loss, the checkpoint chosen, its
temperature, timings) and the training logs, which hold losses and progress but no profile
and no label.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import KEV_BASE, POSITIVE, QUESTION, ROOT, kev_server  # noqa: E402
from kev_predict import direct_scores  # noqa: E402
from vcbench import DATASET, load  # noqa: E402

ARMS = {
    "released": KEV_BASE,
    "c4init": "Sidi3355/trl-for-angels-kev-c4@931ccd8caddb4abc90db09bdca01dceeda77f248",
}
COLUMNS = ["id", "dataset", "condition", "p_success"]
# What a fold's public report keeps of train_kev.py's report: no path, no per-founder row.
REPORT_KEYS = ("condition", "base", "init", "lr", "max_state", "batch", "accum",
               "checkpointing", "dtype", "runs", "val_raw", "chosen", "note", "temperature",
               "temperature_note", "val_calibrated")


def record(text: str, label: str, row_id: str) -> dict:
    """One Kev training record, as research/serialise.py writes stage 1's."""
    return {"state": text,
            "questions": {"success": {"type": "noul", "instructions": QUESTION,
                                      "label": label == POSITIVE}},
            "_meta": {"row_id": row_id}}


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
                    encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--arm", choices=tuple(ARMS), required=True)
    ap.add_argument("--folds", default="0,1,2,3,4")
    ap.add_argument("--kev-dir", type=Path, default=ROOT.parent / "kev")
    ap.add_argument("--work", type=Path, required=True, help="private: never published")
    ap.add_argument("--out-root", type=Path, default=ROOT)
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--gpu", default=None, help="the GPU this arm trains and serves on")
    ap.add_argument("--port", type=int, default=8020)
    ap.add_argument("--limit", type=int, default=0, help="tests only: founders per fold")
    ap.add_argument("--max-steps", type=int, default=None, help="tests only")
    args = ap.parse_args(argv)

    from think_reason_learn.core._data import to_texts
    from think_reason_learn.llm import set_config

    # A cache per process: two of these can run at once, one per GPU.
    set_config(cache_dir=args.work / "trl_cache" / f"{args.arm}_{args.folds.replace(',', '')}")
    ids, texts, labels, folds = load()
    texts, _ = to_texts(texts)  # what TRL sends a model, as stage 1's C4 was trained on
    n_folds = len(set(folds))
    public = args.out_root / "s3"
    pred_dir = args.out_root / "data" / "stage2" / "vcbench" / "predictions"
    pred_dir.mkdir(parents=True, exist_ok=True)
    (public / "logs").mkdir(parents=True, exist_ok=True)
    kev_python = str(args.kev_dir / ".venv" / "bin" / "python")
    env = {**os.environ, "TOKENIZERS_PARALLELISM": "false"}
    env.pop("PYTHONPATH", None)
    if args.gpu is not None:
        env["CUDA_VISIBLE_DEVICES"] = args.gpu

    failed = []
    for k in [int(x) for x in args.folds.split(",")]:
        tag = f"{args.arm}_fold{k}"
        val_fold = (k + 1) % n_folds
        rows = {"train": [], "val": [], "test": []}
        for i, fold in enumerate(folds):
            part = "test" if fold == k else "val" if fold == val_fold else "train"
            if not args.limit or len(rows[part]) < args.limit:
                rows[part].append(i)
        pred_path = pred_dir / f"kev_ft_{tag}.csv"
        print(f"{tag}: train {len(rows['train'])}, val {len(rows['val'])} (fold {val_fold}), "
              f"test {len(rows['test'])}", flush=True)
        if pred_path.exists():
            print(f"{tag}: already scored", flush=True)
            continue
        todo = rows["test"]
        data, run = args.work / "data" / tag, args.work / "runs" / tag
        for part in ("train", "val"):
            write_jsonl(data / f"{part}.jsonl",
                        [record(texts[i], labels[i], ids[i]) for i in rows[part]])
        cmd = [kev_python, str(ROOT / "research" / "train_kev.py"), "--condition", "c4",
               "--data-dir", str(data), "--init", ARMS[args.arm], "--kev-dir",
               str(args.kev_dir), "--out", str(run), "--device", args.device,
               # The longest profiles are 538 tokens. Stage 1's C4 (316 at most) peaked at
               # 13 GB of a T4's 15 without gradient checkpointing, so it is on here: the
               # same gradients, less memory, somewhat slower.
               "--checkpointing", "1"]
        if args.max_steps:
            cmd += ["--max-steps", str(args.max_steps)]
        t0 = time.time()
        with (public / "logs" / f"{tag}_train.log").open("w") as fh:
            proc = subprocess.run(cmd, cwd=args.kev_dir, env=env, stdout=fh,
                                  stderr=subprocess.STDOUT)
        for epoch in ("ep1", "ep2"):
            if (run / f"{epoch}.log").exists():
                shutil.copy(run / f"{epoch}.log", public / "logs" / f"{tag}_{epoch}.log")
        if proc.returncode != 0 or not (run / "chosen").is_dir():
            print(f"{tag}: training failed ({proc.returncode}); see s3/logs/{tag}_train.log",
                  flush=True)
            failed.append(tag)
            continue
        report = json.loads((run / "report.json").read_text())
        kept = {key: report[key] for key in REPORT_KEYS if key in report}
        kept |= {"arm": args.arm, "fold": k, "val_fold": val_fold,
                 "founders": {part: len(v) for part, v in rows.items()},
                 "train_seconds": round(time.time() - t0)}
        (public / f"{tag}_report.json").write_text(json.dumps(kept, indent=2, default=str))
        print(f"{tag}: chose {report['chosen']}, temperature {report['temperature']:.3f}, "
              f"{time.time() - t0:.0f} s", flush=True)
        try:
            with kev_server(args.kev_dir, run=str(run / "chosen"), port=args.port,
                            device=args.device, gpu=args.gpu,
                            log=public / "logs" / f"{tag}_serve.log") as url:
                # Its own name per fold, so TRL's cache never mixes checkpoints.
                scores = direct_scores(url, f"kev-ft-{tag}", [texts[i] for i in todo])
        except Exception as err:  # one fold failing must not lose the others
            print(f"{tag}: scoring failed: {type(err).__name__}: {err}", flush=True)
            failed.append(tag)
            continue
        with pred_path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(COLUMNS)
            for i, p in zip(todo, scores):
                w.writerow([ids[i], DATASET, f"ft_{args.arm}", f"{p:.6g}"])
        print(f"{tag}: scored {len(todo)} founders", flush=True)
        shutil.rmtree(run, ignore_errors=True)  # weights are not kept: free the disk
        shutil.rmtree(data, ignore_errors=True)
    if failed:
        print(f"failed: {' '.join(failed)}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
