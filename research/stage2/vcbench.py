"""VCBench's public split, read from a checkout of Vela's private TRL toolkit.

Nothing from the toolkit is copied into this repository (MASTER_PLAN section 12.2): the
profiles, labels and folds are read where they are, at run time. The toolkit is found next
to this repo, or wherever TRL_TOOLKIT_DIR points.

    ids, texts, labels, folds = load()

  ids     the founders' ids, in the kit's row order
  texts   each profile exactly as VCBench words it (the `anonymised_prose` column), which is
          the text the toolkit's own models read
  labels  "successful" or "failed", by VCBench's definition of success
  folds   the kit's fold number per founder (0-4)
"""

from __future__ import annotations

import csv
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import NEGATIVE, POSITIVE, ROOT  # noqa: E402

DATASET = "vcbench-public"


def toolkit_dir() -> Path:
    path = Path(os.environ.get("TRL_TOOLKIT_DIR", ROOT.parent / "think-reason-learn-toolkit"))
    if not (path / "data" / "vcbench_public.csv").exists():
        raise FileNotFoundError(
            f"Vela's TRL toolkit was not found at {path}. Check it out next to this repo, or "
            "set TRL_TOOLKIT_DIR. It is a private repository, so its data is never committed "
            "here.")
    return path


def load(toolkit: Path | None = None) -> tuple[list[str], list[str], list[str], list[int]]:
    """(ids, texts, labels, folds) for the 4,500 founders of the public split."""
    toolkit = toolkit or toolkit_dir()
    csv.field_size_limit(10**9)
    with (toolkit / "data" / "vcbench_public.csv").open(newline="", encoding="utf-8") as fh:
        prose = {r["founder_uuid"]: r["anonymised_prose"] for r in csv.DictReader(fh)}
    rows_path = toolkit / "datasets" / "vcbench" / "artifacts" / "rows.csv"
    with rows_path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    missing = [r["id"] for r in rows if r["id"] not in prose]
    if missing:
        raise ValueError(f"{len(missing)} kit rows have no profile, e.g. {missing[0]}")
    ids = [r["id"] for r in rows]
    texts = [prose[i].strip() for i in ids]
    labels = [POSITIVE if r["label"] == "1" else NEGATIVE for r in rows]
    folds = [int(r["fold"]) for r in rows]
    return ids, texts, labels, folds
