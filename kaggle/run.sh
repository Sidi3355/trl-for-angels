#!/usr/bin/env bash
# What the Kaggle runner notebook (kaggle/runner.ipynb) runs next.
# Claude edits TASK and pushes; the user just reruns the same notebook (Save & Run All).
# Results land on the kaggle-results branch under runs/<UTC time>-<task>/.
#
# Set by the runner: REPO (this repo, checked out), WORK (/tmp/work: kev/, trl-venv/),
# OUT (folder pushed to GitHub). Secrets arrive as env vars: ANTHROPIC_API_KEY (if attached).
set -uo pipefail

# s3 (stage 2, S3): Kev fine-tuned on VCBench's real founders, five folds, from released Kev
# (GPU 0) and from stage 1's C4 (GPU 1), each fold scored by the model that never saw it.
# Needs the GITHUB_TOKEN to read Sidi3355/think-reason-learn-toolkit. About 3 hours on T4 x2.
TASK="s3"

echo "$TASK" > "$OUT/task.txt"
git -C "$REPO" rev-parse --short HEAD > "$OUT/repo_commit.txt"
PY="$WORK/trl-venv/bin/python"

case "$TASK" in
  a3)
    "$PY" "$REPO/kaggle/a3_check.py" --kev-dir "$WORK/kev" \
      --out "$OUT/a3_report.json" --work "$OUT/a3_work"
    ;;
  a4)
    "$PY" "$REPO/kaggle/a4_check.py" --kev-dir "$WORK/kev" \
      --sample "$REPO/data/raw/sample50.jsonl" --out "$OUT/a4"
    ;;
  b1b2)
    # B1 fit (C1a, C1b, C2 from one set of Claude questions), then B2 answers and TRL
    # predictions, sharing TRL's cache (kept out of OUT: too big to push).
    "$PY" "$REPO/research/fit_rrf.py" --splits "$REPO/data/splits" --out-root "$OUT" \
      --cache-dir "$WORK/trl_cache" --kev-dir "$WORK/kev" \
    && "$PY" "$REPO/research/answers.py" --splits "$REPO/data/splits" --out-root "$OUT" \
      --cache-dir "$WORK/trl_cache" --kev-dir "$WORK/kev"
    ;;
  c_kev)
    # B5 files, then C3 (GPU 0) and C4 (GPU 1) fine-tuned at the same time, each choosing
    # its checkpoint and temperature on val. Then, per condition that trained: keep it on
    # Hugging Face first (so the weights outlive the run), then score it through TRL. EXTRA
    # needs no training and is scored regardless. One condition failing doesn't stop the
    # other; the run fails at the end if anything did.
    # Needs data/splits, data/answers and data/models from the b1b2 run in the repo.
    KPY="$WORK/kev/.venv/bin/python"
    "$PY" "$REPO/research/serialise.py" --splits "$REPO/data/splits" \
      --answers "$REPO/data/answers" --out "$WORK/kev_data" || exit 1
    mkdir -p "$OUT/kev"
    for spec in c3:0 c4:1; do
      cond=${spec%%:*}; gpu=${spec##*:}
      (cd "$WORK/kev" && CUDA_VISIBLE_DEVICES=$gpu "$KPY" "$REPO/research/train_kev.py" \
        --condition "$cond" --kev-dir "$WORK/kev" --data "$WORK/kev_data" \
        --out "$WORK/runs/$cond" > "$OUT/kev/train_$cond.log" 2>&1) &
    done
    wait
    failed=""
    "$PY" "$REPO/research/kev_predict.py" --condition extra --kev-dir "$WORK/kev" \
      --splits "$REPO/data/splits" --models "$REPO/data/models" --out-root "$OUT" \
      || failed="$failed extra"
    for cond in c4 c3; do
      cp "$WORK/runs/$cond/report.json" "$OUT/kev/${cond}_report.json" 2>/dev/null
      cp "$WORK/runs/$cond/"ep*.log "$OUT/kev/" 2>/dev/null
      if [ ! -d "$WORK/runs/$cond/chosen" ]; then
        echo "no chosen $cond checkpoint: see kev/train_$cond.log" >&2
        failed="$failed $cond"; continue
      fi
      # Keep C3 and C4 for the interp steps (F2, F3): too big for GitHub, so Hugging Face.
      if [ -n "${HF_TOKEN:-}" ]; then
        "$WORK/kev/.venv/bin/python" "$REPO/research/hf_hub.py" --report "$OUT/hf.json" \
          upload-model "$WORK/runs/$cond/chosen" --name "trl-for-angels-kev-$cond" \
          --extra "$WORK/runs/$cond/report.json" \
          || echo "upload of $cond failed (it is still scored below)" >&2
      else
        echo "HF_TOKEN not attached: $cond was not kept" >&2
      fi
      "$PY" "$REPO/research/kev_predict.py" --condition "$cond" \
        --run "$WORK/runs/$cond/chosen" --kev-dir "$WORK/kev" --splits "$REPO/data/splits" \
        --models "$REPO/data/models" --out-root "$OUT" || failed="$failed $cond"
    done
    if [ -n "$failed" ]; then echo "failed:$failed" >&2; exit 1; fi
    ;;
  d_prod)
    # D3: the production model on the input chosen on val at D2 (PROD_INPUT: c3 or c4),
    # with the outcome and years choice questions and a temperature per question; then its
    # calibrated distributions on val for the D4 threshold table.
    PROD_INPUT="c3"  # D2 (2026-11-14): C3 and C4 tied on val; C3 chosen (results/DECISIONS.md)
    KPY="$WORK/kev/.venv/bin/python"
    "$PY" "$REPO/research/serialise.py" --splits "$REPO/data/splits" \
      --answers "$REPO/data/answers" --out "$WORK/kev_data" --production "$PROD_INPUT" || exit 1
    long=""; [ "$PROD_INPUT" = c3 ] && long="--long-states"
    mkdir -p "$OUT/kev"
    (cd "$WORK/kev" && CUDA_VISIBLE_DEVICES=0 "$KPY" "$REPO/research/train_kev.py" \
      --condition prod $long --kev-dir "$WORK/kev" --data "$WORK/kev_data" \
      --out "$WORK/runs/prod" > "$OUT/kev/train_prod.log" 2>&1) || exit 1
    cp "$WORK/runs/prod/report.json" "$OUT/kev/prod_report.json"
    cp "$WORK/runs/prod/chosen/temperatures.json" "$OUT/kev/prod_temperatures.json"
    # Where export_artifacts.py reads them (data/models/prod/), via kaggle/import_run.py.
    mkdir -p "$OUT/data/models/prod"
    cp "$WORK/runs/prod/report.json" "$WORK/runs/prod/chosen/temperatures.json" \
      "$OUT/data/models/prod/"
    # Publish the production model to a free Hugging Face model repo, for kev_server/.
    if [ -n "${HF_TOKEN:-}" ]; then
      "$WORK/kev/.venv/bin/python" "$REPO/research/hf_hub.py" --report "$OUT/hf.json" \
        upload-model "$WORK/runs/prod/chosen" --extra "$WORK/runs/prod/report.json"
    else
      echo "HF_TOKEN not attached: the production model was not published" >&2
    fi
    "$PY" "$REPO/research/kev_predict.py" --condition prod --run "$WORK/runs/prod/chosen" \
      --kev-dir "$WORK/kev" --prod-data "$WORK/kev_data/prod" --out-root "$OUT" \
      --gpus 0,0 --predict-splits val || exit 1
    ;;
  s3)
    # S3 (stage 2): Kev fine-tuned on VCBench's real founders, scored out of fold.
    # VCBench's profiles and labels are private. They are cloned into WORK, which is never
    # pushed. Only what MASTER_PLAN 12.2 allows goes to OUT: founder ids with probabilities,
    # each fold's report, and logs of losses and progress.
    # Two arms, as S1's result set (results/stage2/experiments/s3_vcbench_finetune/
    # PREREGISTRATION.md). One arm: its folds are split over the GPUs. Two arms: a GPU each.
    S3_ARMS="released c4init"
    TOOLKIT_URL="https://github.com/Sidi3355/think-reason-learn-toolkit.git"
    if ! git -c http.extraHeader="$AUTH" clone -q --depth 1 "$TOOLKIT_URL" "$WORK/toolkit"; then
      echo "Cannot read the private toolkit repo. Edit the GITHUB_TOKEN so its repository" \
        "access also includes Sidi3355/think-reason-learn-toolkit (Contents: Read-only)." >&2
      exit 1
    fi
    export TRL_TOOLKIT_DIR="$WORK/toolkit"
    n_gpu=$(nvidia-smi --query-gpu=name --format=csv,noheader | wc -l)
    part() {  # arm, folds, gpu
      "$PY" "$REPO/research/stage2/vcbench_oof.py" --arm "$1" --folds "$2" --gpu "$3" \
        --port "$((8020 + $3))" --kev-dir "$WORK/kev" --work "$WORK/s3" --out-root "$OUT" \
        > "$OUT/s3_$1_gpu$3.log" 2>&1
    }
    pids=""
    set -- $S3_ARMS
    if [ "$n_gpu" -lt 2 ]; then
      ( rc=0; for arm in "$@"; do part "$arm" 0,1,2,3,4 0 || rc=1; done; exit $rc ) & pids="$!"
    elif [ "$#" -eq 1 ]; then
      part "$1" 0,1,2 0 & pids="$!"
      part "$1" 3,4 1 & pids="$pids $!"
    else
      part "$1" 0,1,2,3,4 0 & pids="$!"
      part "$2" 0,1,2,3,4 1 & pids="$pids $!"
    fi
    failed=0
    for pid in $pids; do wait "$pid" || failed=1; done
    tail -n 30 "$OUT"/s3_*_gpu*.log
    [ "$failed" -eq 0 ] || { echo "an S3 part failed: see the s3_*.log files" >&2; exit 1; }
    ;;
  *)
    echo "unknown TASK $TASK" >&2
    exit 2
    ;;
esac
