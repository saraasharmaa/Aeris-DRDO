"""Dataset discovery, indexing, integrity checks and the pairing probe.

Raw files are only ever *read*. Derived data go to SQLite / artifacts/.
"""
from __future__ import annotations
import json
import logging
import re
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Callable, Optional

import numpy as np
from PIL import Image

from ..config import DENSITY_CLASSES, SPLITS, get_settings
from .. import db

log = logging.getLogger("aeris.dataset")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def split_dir(split: str) -> Path:
    return get_settings().data_dir / SPLITS[split]["dir"]


def discover() -> dict:
    """Which of the six expected split directories exist and contain a coco.json."""
    out = {}
    for name, meta in SPLITS.items():
        d = split_dir(name)
        out[name] = {**meta, "path": str(d), "exists": d.is_dir(), "has_coco": (d / "coco.json").is_file(),
                     "has_raw_tiff": (d / "analyticsData").is_dir()}
    return out


def load_coco(split: str) -> dict:
    p = split_dir(split) / "coco.json"
    if not p.is_file():
        raise FileNotFoundError(f"coco.json not found for split '{split}' at {p}")
    return json.loads(p.read_text())


def index_split(split: str, deep: bool = False) -> dict:
    """Index one split into SQLite and compute statistics + integrity report."""
    coco = load_coco(split)
    root = split_dir(split)
    cats = {c["id"]: c["name"] for c in coco["categories"]}
    images = coco["images"]
    anns = coco["annotations"]
    ann_by_img: dict[int, list] = defaultdict(list)
    for a in anns:
        ann_by_img[a["image_id"]].append(a)

    integrity = Counter()
    problems: list[dict] = []
    img_rows, ann_rows = [], []
    ids_seen = set()
    listed = set()
    for im in images:
        if im["id"] in ids_seen:
            integrity["duplicate_image_id"] += 1
            problems.append({"type": "duplicate_image_id", "image_id": im["id"]})
        ids_seen.add(im["id"])
        fp = root / im["file_name"]
        listed.add(fp.name)
        ok = 1
        if not fp.is_file():
            integrity["missing_file"] += 1
            problems.append({"type": "missing_file", "file": im["file_name"]})
            ok = 0
        else:
            try:
                with Image.open(fp) as pil:
                    if deep:
                        pil.load()  # full decode: catches truncated JPEG payloads
                    if pil.size != (im["width"], im["height"]):
                        integrity["size_mismatch"] += 1
                        problems.append({"type": "size_mismatch", "file": im["file_name"],
                                         "coco": [im["width"], im["height"]], "actual": list(pil.size)})
            except Exception as e:  # corrupted / unreadable
                integrity["corrupt_file"] += 1
                problems.append({"type": "corrupt_file", "file": im["file_name"], "error": str(e)[:120]})
                ok = 0
        ei = im.get("extra_info", {})
        n_dens = 0
        for a in ann_by_img.get(im["id"], []):
            cname = cats.get(a["category_id"], f"cat{a['category_id']}")
            x, y, w, h = a["bbox"]
            if w <= 0 or h <= 0:
                integrity["degenerate_bbox"] += 1
            elif x < 0 or y < 0 or x + w > im["width"] + 1 or y + h > im["height"] + 1:
                integrity["bbox_out_of_bounds"] += 1
            if cname in DENSITY_CLASSES:
                n_dens += 1
            ann_rows.append((split, im["id"], cname, x, y, w, h, a.get("extra_info", {}).get("occluded")))
        img_rows.append((split, im["id"], im["file_name"], im["width"], im["height"], ei.get("video_id"),
                         ei.get("hours"), ei.get("scene"), ei.get("weather"),
                         len(ann_by_img.get(im["id"], [])), n_dens, ok))
    orphan_ann = sum(1 for a in anns if a["image_id"] not in ids_seen)
    if orphan_ann:
        integrity["orphan_annotation"] = orphan_ann
    on_disk = {p.name for p in (root / "data").iterdir()} if (root / "data").is_dir() else set()
    extra_files = sorted(on_disk - listed)
    if extra_files:
        integrity["files_on_disk_not_in_coco"] = len(extra_files)
        for f in extra_files[:20]:
            problems.append({"type": "file_not_in_coco", "file": f})
    tiff_dir = root / "analyticsData"
    n_tiff = len(list(tiff_dir.glob("*.tif*"))) if tiff_dir.is_dir() else 0

    cat_counts = Counter(r[2] for r in ann_rows)
    res = Counter((r[3], r[4]) for r in img_rows)
    boxes = np.array([[r[5], r[6]] for r in ann_rows], float) if ann_rows else np.zeros((0, 2))
    per_img = np.array([r[9] for r in img_rows])
    stats = {
        "split": split, **{k: SPLITS[split][k] for k in ("modality", "role", "kind")},
        "n_images": len(images), "n_annotations": len(anns),
        "n_videos": len({r[5] for r in img_rows}),
        "categories": dict(cat_counts.most_common()),
        "resolutions": {f"{w}x{h}": n for (w, h), n in res.most_common()},
        "hours": dict(Counter(r[6] for r in img_rows if r[6])),
        "scene": dict(Counter(r[7] for r in img_rows if r[7])),
        "weather": dict(Counter(r[8] for r in img_rows if r[8])),
        "occluded": dict(Counter(r[7] for r in ann_rows if r[7])),
        "annotations_per_image": {"mean": float(per_img.mean()), "median": float(np.median(per_img)),
                                  "max": int(per_img.max()), "zero_annotation_images": int((per_img == 0).sum()),
                                  "hist": np.bincount(np.minimum(per_img, 40)).tolist()},
        "bbox_wh": {"w_median": float(np.median(boxes[:, 0])) if len(boxes) else 0,
                    "h_median": float(np.median(boxes[:, 1])) if len(boxes) else 0},
        "raw_tiff_files": n_tiff,
        "integrity": {"checked_images": len(images), "deep_decode": deep, "ok": not any(integrity.values()) ,
                      "counts": dict(integrity), "problems_sample": problems[:50]},
    }
    with db.session() as c:
        c.execute("DELETE FROM images WHERE split=?", (split,))
        c.execute("DELETE FROM annotations WHERE split=?", (split,))
        c.executemany("INSERT INTO images VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", img_rows)
        c.executemany("INSERT INTO annotations VALUES (?,?,?,?,?,?,?,?)", ann_rows)
        c.execute("INSERT OR REPLACE INTO dataset_index VALUES (?,?,?)", (split, json.dumps(stats), _now()))
    log.info("indexed split", extra={"ctx": {"split": split, "images": len(images), "integrity": dict(integrity)}})
    return stats


def index_all(deep: bool = False, progress: Optional[Callable[[str], None]] = None) -> dict:
    out = {}
    for s, info in discover().items():
        if not info["has_coco"]:
            out[s] = {"split": s, "error": f"missing {info['path']}/coco.json"}
            continue
        if progress:
            progress(s)
        out[s] = index_split(s, deep=deep)
    out["_pairing"] = pairing_probe()
    with db.session() as c:
        c.execute("INSERT OR REPLACE INTO dataset_index VALUES (?,?,?)", ("_pairing", json.dumps(out["_pairing"]), _now()))
    return out


def pairing_probe() -> dict:
    """Do RGB and thermal splits share recordings?  Reports evidence, never assumes pairing.

    1. video_id overlap between RGB and thermal splits (train/val/test).
    2. For the two test-video splits: match RGB↔thermal videos by identical (frame_start, frame_end, n_frames)
       signature and report per-frame annotation-count correlation of each matched pair.
    """
    ids: dict[str, set] = {}
    with db.session() as c:
        for s in SPLITS:
            ids[s] = {r["video_id"] for r in db.rows(c, "SELECT DISTINCT video_id FROM images WHERE split=?", (s,))}
    overlaps = {}
    for role in ("train", "val", "test"):
        a, b = f"rgb_{role}", f"thermal_{role}"
        overlaps[role] = {"rgb_videos": len(ids[a]), "thermal_videos": len(ids[b]), "shared_video_ids": len(ids[a] & ids[b])}
    cross = len(ids["rgb_train"] & ids["thermal_train"]) + len(ids["rgb_val"] & ids["thermal_val"])

    def seqs(split: str) -> dict:
        d: dict[str, dict[int, int]] = defaultdict(dict)
        with db.session() as c:
            for r in c.execute("SELECT video_id,file_name,n_annotations FROM images WHERE split=?", (split,)):
                m = re.search(r"frame-(\d+)", r["file_name"])
                if m:
                    d[r["video_id"]][int(m.group(1))] = r["n_annotations"]
        return d
    r, t = seqs("rgb_test"), seqs("thermal_test")
    sig = lambda v: (min(v), max(v), len(v))  # noqa: E731
    tsig = {sig(v): k for k, v in t.items()}
    pairs = []
    for rk, rv in r.items():
        tk = tsig.get(sig(rv))
        if tk is None:
            continue
        fr = sorted(rv)
        a = np.array([rv[f] for f in fr], float)
        b = np.array([t[tk][f] for f in fr], float)
        corr = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else None
        pairs.append({"rgb_video": rk, "thermal_video": tk, "frames": len(fr), "frame_start": fr[0],
                      "frame_end": fr[-1], "count_correlation": corr})
    return {
        "video_id_overlap": overlaps,
        "cross_modality_shared_ids_train_val": cross,
        "test_video_signature_matches": pairs,
        "n_test_videos_rgb": len(r), "n_test_videos_thermal": len(t),
        "conclusion": (
            "Train/val RGB and thermal splits share NO video ids: they are NOT paired and must be treated as "
            "independent unpaired samples. Test videos match one-to-one by (first frame, last frame, length), "
            "which strongly suggests synchronized recordings, but frame-level spatial alignment is not verified "
            "(different sensors, resolutions and fields of view; annotations are independent per modality)."
            if cross == 0 and len(pairs) == len(r) > 0 else
            "Pairing evidence is incomplete; treat modalities as unpaired."),
    }


def summary() -> dict:
    with db.session() as c:
        rows = db.rows(c, "SELECT split, stats_json, indexed_at FROM dataset_index")
    out = {"indexed": bool(rows), "splits": {}, "pairing": None, "indexed_at": None}
    for r in rows:
        v = json.loads(r["stats_json"])
        if r["split"] == "_pairing":
            out["pairing"] = v
        else:
            out["splits"][r["split"]] = v
            out["indexed_at"] = r["indexed_at"]
    return out


if __name__ == "__main__":
    from ..logging_setup import setup_logging
    setup_logging()
    db.init_db()
    t0 = time.time()
    index_all()
    print(f"indexed in {time.time()-t0:.1f}s")
