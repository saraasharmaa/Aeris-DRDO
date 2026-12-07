"""Cached thumbnails + density labels for the experiment pipeline (derived data only)."""
from __future__ import annotations
import logging
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from ..config import SPLITS, get_settings
from .. import db
from .indexer import split_dir

log = logging.getLogger("aeris.thumbs")


def _load(args):
    path, size, gray = args
    flag = cv2.IMREAD_REDUCED_GRAYSCALE_4 if gray else cv2.IMREAD_REDUCED_COLOR_4
    im = cv2.imread(path, flag)
    if im is None:
        return None
    im = cv2.resize(im, (size, size), interpolation=cv2.INTER_AREA)
    return im[None] if gray else im.transpose(2, 0, 1)


def build(split: str, max_n: int | None, seed: int, size: int | None = None) -> dict:
    """Return {'x': uint8 [N,C,S,S], 'count': int [N], 'image_id': [N]} (cached .npz)."""
    st = get_settings()
    size = size or st.thumb_size
    cp = st.cache_dir / f"{split}_{size}_{max_n or 'all'}_{seed}.npz"
    if cp.exists():
        z = np.load(cp)
        return {k: z[k] for k in z.files}
    with db.session() as c:
        rows = db.rows(c, "SELECT image_id,file_name,n_density,hours,scene FROM images WHERE split=? AND ok=1 ORDER BY image_id", (split,))
    if not rows:
        raise RuntimeError(f"split '{split}' not indexed; run dataset indexing first")
    rng = np.random.default_rng(seed)
    if max_n and len(rows) > max_n:
        rows = [rows[i] for i in sorted(rng.choice(len(rows), max_n, replace=False))]
    gray = SPLITS[split]["modality"] == "thermal"
    root = split_dir(split)
    args = [(str(root / r["file_name"]), size, gray) for r in rows]
    with ProcessPoolExecutor(max_workers=6) as ex:
        res = list(ex.map(_load, args, chunksize=64))
    keep = [i for i, r in enumerate(res) if r is not None]
    if len(keep) != len(res):
        log.warning("dropped unreadable images", extra={"ctx": {"split": split, "dropped": len(res) - len(keep)}})
    out = {"x": np.stack([res[i] for i in keep]).astype(np.uint8),
           "count": np.array([rows[i]["n_density"] for i in keep], np.int32),
           "image_id": np.array([rows[i]["image_id"] for i in keep], np.int64)}
    np.savez(cp, **out)
    return out
