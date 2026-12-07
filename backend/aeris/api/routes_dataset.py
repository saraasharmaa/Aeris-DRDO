import json
import threading
import time
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from fastapi import APIRouter, Query
from fastapi.responses import Response

from .. import db
from ..config import SPLITS, get_settings
from ..dataset import indexer

router = APIRouter(tags=["dataset"])
_job = {"state": "idle", "started": None, "finished": None, "current": None, "error": None, "deep": False}


def _err(*a, **k):
    from .main import ApiError
    return ApiError(*a, **k)


def _check_split(split: str):
    if split not in SPLITS:
        raise _err(404, "unknown_split", f"Unknown split '{split}'", {"valid": list(SPLITS)})


@router.get("/dataset/summary")
def summary():
    s = indexer.summary()
    s["discovery"] = indexer.discover()
    s["job"] = _job
    s["provenance"] = PROVENANCE
    return s


PROVENANCE = {
    "name": "FLIR ADAS v2 (Free FLIR Thermal Dataset for Algorithm Training, version 2)",
    "publisher": "Teledyne FLIR",
    "local_path_note": "Read from the directory configured in Settings (default data/FLIR). Raw files are never modified.",
    "structure": "Six sub-directories: images_{rgb,thermal}_{train,val}, video_{rgb,thermal}_test. Each has data/ (JPEG), coco.json (COCO bounding boxes), index.json, annotation count tables; thermal splits also have analyticsData/ (16-bit radiometric TIFF).",
    "license": "Distributed by Teledyne FLIR under its own terms of use, which are not bundled with the local copy. "
               "No license file was found in the downloaded directory; AERIS therefore redistributes none of the data and "
               "users must consult the FLIR dataset page for the governing terms before any redistribution.",
    "version_evidence": "coco.json 'info.version' = 1 with contributor field; directory layout matches the FLIR ADAS v2 release "
                        "(separate RGB/thermal image sets + video test sets). The exact release number is not stored in the files.",
}


@router.post("/dataset/reindex", status_code=202)
def reindex(deep: bool = False):
    if _job["state"] == "running":
        raise _err(409, "job_running", "An indexing job is already running")

    def work():
        _job.update(state="running", started=time.strftime("%Y-%m-%dT%H:%M:%S"), error=None, deep=deep)
        try:
            indexer.index_all(deep=deep, progress=lambda s: _job.update(current=s))
            _job.update(state="done")
        except Exception as e:  # noqa: BLE001
            _job.update(state="failed", error=f"{type(e).__name__}: {e}")
        _job.update(finished=time.strftime("%Y-%m-%dT%H:%M:%S"), current=None)
    threading.Thread(target=work, daemon=True).start()
    return {"accepted": True, "deep": deep}


@router.get("/dataset/job")
def job():
    return _job


@router.get("/dataset/facets")
def facets(split: str):
    _check_split(split)
    s = indexer.summary()["splits"].get(split)
    if not s:
        raise _err(409, "not_indexed", f"Split '{split}' is not indexed yet; run indexing first")
    return {"scene": list(s["scene"]), "hours": list(s["hours"]), "categories": list(s["categories"]), "weather": list(s["weather"])}


@router.get("/dataset/images")
def images(split: str, q: str = "", scene: str = "", hours: str = "", category: str = "", min_annotations: int = 0,
           page: int = Query(1, ge=1), page_size: int = Query(24, ge=1, le=200)):
    _check_split(split)
    where, args = ["i.split=?"], [split]
    if q:
        where.append("(i.file_name LIKE ? OR i.video_id LIKE ?)"); args += [f"%{q}%", f"%{q}%"]
    if scene:
        where.append("i.scene=?"); args.append(scene)
    if hours:
        where.append("i.hours=?"); args.append(hours)
    if min_annotations:
        where.append("i.n_annotations>=?"); args.append(min_annotations)
    if category:
        where.append("EXISTS (SELECT 1 FROM annotations a WHERE a.split=i.split AND a.image_id=i.image_id AND a.category=?)"); args.append(category)
    w = " AND ".join(where)
    with db.session() as c:
        total = c.execute(f"SELECT COUNT(*) FROM images i WHERE {w}", args).fetchone()[0]
        items = db.rows(c, f"SELECT i.* FROM images i WHERE {w} ORDER BY i.video_id, i.file_name LIMIT ? OFFSET ?", args + [page_size, (page - 1) * page_size])
    return {"total": total, "page": page, "page_size": page_size, "items": items}


@router.get("/dataset/images/{split}/{image_id}")
def image_detail(split: str, image_id: int):
    _check_split(split)
    with db.session() as c:
        im = db.rows(c, "SELECT * FROM images WHERE split=? AND image_id=?", (split, image_id))
        if not im:
            raise _err(404, "image_not_found", f"No image {image_id} in split {split}")
        anns = db.rows(c, "SELECT category,x,y,w,h,occluded FROM annotations WHERE split=? AND image_id=?", (split, image_id))
    root = indexer.split_dir(split)
    stem = Path(im[0]["file_name"]).stem
    tiff = root / "analyticsData" / f"{stem}.tiff"
    return {**im[0], "annotations": anns, "modality": SPLITS[split]["modality"], "has_raw_tiff": tiff.is_file(),
            "bytes": (root / im[0]["file_name"]).stat().st_size}


PALETTE = {}


def _color(name: str):
    if name not in PALETTE:
        h = abs(hash(name)) % 180
        PALETTE[name] = tuple(int(v) for v in cv2.cvtColor(np.uint8([[[h, 200, 255]]]), cv2.COLOR_HSV2BGR)[0, 0])
    return PALETTE[name]


CMAPS = {"inferno": cv2.COLORMAP_INFERNO, "jet": cv2.COLORMAP_JET, "turbo": cv2.COLORMAP_TURBO, "bone": cv2.COLORMAP_BONE}


def _read(split: str, image_id: int, raw: bool):
    with db.session() as c:
        im = db.rows(c, "SELECT * FROM images WHERE split=? AND image_id=?", (split, image_id))
    if not im:
        raise _err(404, "image_not_found", f"No image {image_id} in split {split}")
    root = indexer.split_dir(split)
    if raw:
        p = root / "analyticsData" / (Path(im[0]["file_name"]).stem + ".tiff")
        if not p.is_file():
            raise _err(404, "raw_not_available", "No raw 16-bit TIFF for this image (RGB splits and test videos have none)")
    else:
        p = root / im[0]["file_name"]
    img = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise _err(422, "unreadable_image", f"OpenCV could not decode {p.name}")
    return img, im[0]


@router.get("/dataset/image-file/{split}/{image_id}")
def image_file(split: str, image_id: int, width: int = Query(960, ge=64, le=2400), boxes: bool = False,
               categories: str = "", cmap: str = "none", raw: bool = False, lo: float = Query(1, ge=0, le=100),
               hi: float = Query(99, ge=0, le=100), degrade_kind: str = "none", severity: float = Query(0, ge=0, le=1),
               seed: int = 0):
    _check_split(split)
    img, meta = _read(split, image_id, raw)
    if img.ndim == 2 and img.dtype != np.uint8:  # 16-bit radiometric -> percentile stretch (display only)
        a, b = np.percentile(img, [lo, hi])
        img = np.clip((img.astype(np.float32) - a) / max(b - a, 1.0) * 255, 0, 255).astype(np.uint8)
    if img.ndim == 3 and img.shape[2] == 4:
        img = img[:, :, :3]
    if img.ndim == 3 and np.array_equal(img[..., 0], img[..., 1]) and np.array_equal(img[..., 1], img[..., 2]):
        img = img[..., 0]
    h0, w0 = img.shape[:2]
    scale = min(1.0, width / w0)
    img = cv2.resize(img, (int(w0 * scale), int(h0 * scale)), interpolation=cv2.INTER_AREA)
    if degrade_kind != "none" and severity > 0:
        import torch
        from ..experiments.models import degrade
        torch.manual_seed(seed)
        t = torch.from_numpy(img.astype(np.float32) / 255.0)
        img = (degrade(t, degrade_kind, severity).clamp(0, 1).numpy() * 255).astype(np.uint8)
    if cmap in CMAPS:
        g = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        img = cv2.applyColorMap(g, CMAPS[cmap])
    elif img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    if boxes:
        wanted = set(filter(None, categories.split(",")))
        with db.session() as c:
            anns = db.rows(c, "SELECT category,x,y,w,h FROM annotations WHERE split=? AND image_id=?", (split, image_id))
        for a in anns:
            if wanted and a["category"] not in wanted:
                continue
            p1 = (int(a["x"] * scale), int(a["y"] * scale)); p2 = (int((a["x"] + a["w"]) * scale), int((a["y"] + a["h"]) * scale))
            col = _color(a["category"])
            cv2.rectangle(img, p1, p2, col, 2)
            cv2.putText(img, a["category"], (p1[0], max(p1[1] - 3, 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, col, 1, cv2.LINE_AA)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return Response(buf.tobytes(), media_type="image/jpeg", headers={"Cache-Control": "max-age=300"})


@router.get("/sensors/stats/{split}/{image_id}")
def sensor_stats(split: str, image_id: int, raw: bool = False):
    """Real per-image signal statistics: histogram, RMS contrast, Laplacian-variance sharpness, entropy."""
    _check_split(split)
    img, meta = _read(split, image_id, raw)
    g = img if img.ndim == 2 else cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2GRAY)
    gf = g.astype(np.float64)
    is16 = g.dtype != np.uint8
    top = 65535 if is16 else 255
    hist, edges = np.histogram(g, bins=64, range=(0, top))
    p = hist / hist.sum()
    ent = float(-(p[p > 0] * np.log2(p[p > 0])).sum())
    lap = cv2.Laplacian((g / (256.0 if is16 else 1.0)).astype(np.float32), cv2.CV_32F).var()
    return {"image_id": image_id, "split": split, "raw": raw, "dtype": str(g.dtype), "shape": list(g.shape),
            "min": float(g.min()), "max": float(g.max()), "mean": float(gf.mean()), "std": float(gf.std()),
            "percentiles": {str(q): float(np.percentile(g, q)) for q in (1, 5, 25, 50, 75, 95, 99)},
            "rms_contrast": float(gf.std() / max(gf.mean(), 1e-9)), "entropy_bits": ent,
            "laplacian_variance": float(lap), "hist": {"counts": hist.tolist(), "edges": edges.tolist()}}


@router.get("/sensors/test-pairs")
def test_pairs():
    """Frame-index-matched RGB/thermal test videos (evidence only; alignment not verified)."""
    s = indexer.summary()
    if not s["pairing"]:
        raise _err(409, "not_indexed", "Dataset is not indexed yet")
    return {"pairs": s["pairing"]["test_video_signature_matches"], "caveat": s["pairing"]["conclusion"]}


@router.get("/sensors/pair-frame")
def pair_frame(rgb_video: str, thermal_video: str, frame: int):
    out = {}
    with db.session() as c:
        for split, vid in (("rgb_test", rgb_video), ("thermal_test", thermal_video)):
            r = db.rows(c, "SELECT image_id FROM images WHERE split=? AND video_id=? AND file_name LIKE ?", (split, vid, f"%frame-{frame:06d}-%"))
            if not r:
                raise _err(404, "frame_not_found", f"Frame {frame} not found in {split}/{vid}")
            out[split] = r[0]["image_id"]
    return {"rgb_image_id": out["rgb_test"], "thermal_image_id": out["thermal_test"]}
