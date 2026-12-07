import platform
import sys
from pathlib import Path

import numpy as np
from fastapi import APIRouter

from .. import db
from ..config import SPLITS, get_settings
from ..dataset import indexer
from ..schemas import SettingsUpdate

router = APIRouter(tags=["system"])


def _err(*a, **k):
    from .main import ApiError
    return ApiError(*a, **k)


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/overview")
def overview():
    """Live aggregate for the Research Overview page; every number is computed from the DB."""
    with db.session() as c:
        n_exp = db.rows(c, "SELECT status, COUNT(*) n FROM experiments GROUP BY status")
        n_models = db.rows(c, "SELECT source, COUNT(*) n FROM models GROUP BY source")
        n_res = db.rows(c, "SELECT verified, COUNT(*) n FROM results GROUP BY verified")
        recent = db.rows(c, "SELECT id,name,status,created_at,duration_s FROM experiments ORDER BY created_at DESC LIMIT 5")
    ds = indexer.summary()
    return {"dataset": {"indexed": ds["indexed"], "indexed_at": ds["indexed_at"],
                        "splits": {k: {"n_images": v["n_images"], "n_annotations": v["n_annotations"], "modality": v["modality"], "role": v["role"]} for k, v in ds["splits"].items()},
                        "integrity_ok": all(v["integrity"]["ok"] for v in ds["splits"].values()) if ds["splits"] else None},
            "experiments": n_exp, "models": n_models, "results": n_res, "recent_experiments": recent}


def _settings_view():
    st = get_settings()
    return {"data_dir": str(st.data_dir), "default_seed": st.default_seed, "thumb_size": st.thumb_size,
            "artifacts_dir": str(st.artifacts_dir), "db_path": str(st.db_path), "mlflow_uri": st.mlflow_uri,
            "log_level": st.log_level}


@router.get("/settings")
def get_settings_ep():
    try:  # torch is optional for the API process (demo deployments)
        import torch
        dev = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
        tv = torch.__version__
    except ImportError:
        dev, tv = "cpu", "not installed"
    return {"settings": _settings_view(),
            "system": {"python": sys.version.split()[0], "platform": platform.platform(), "torch": tv,
                       "numpy": np.__version__, "compute_device": dev, "cpu_count": __import__("os").cpu_count()},
            "data_discovery": indexer.discover()}


@router.put("/settings")
def put_settings(body: SettingsUpdate):
    st = get_settings()
    upd = body.model_dump(exclude_none=True)
    if "data_dir" in upd:
        p = Path(upd["data_dir"]).expanduser()
        if not p.is_dir():
            raise _err(400, "invalid_data_dir", f"Directory does not exist: {p}")
        found = [n for n, m in SPLITS.items() if (p / m["dir"] / "coco.json").is_file()]
        if not found:
            raise _err(400, "invalid_data_dir", f"No FLIR split directories with coco.json found in {p}",
                       {"expected": [m["dir"] for m in SPLITS.values()]})
        upd["data_dir"] = str(p)
        st.data_dir = p
    if "default_seed" in upd:
        st.default_seed = upd["default_seed"]
    if "thumb_size" in upd:
        st.thumb_size = upd["thumb_size"]
    with db.session() as c:
        for k, v in upd.items():
            c.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (k, str(v)))
    return {"settings": _settings_view(), "applied": list(upd)}


@router.get("/system/logs")
def logs(n: int = 200):
    p = get_settings().artifacts_dir / "aeris.log"
    if not p.exists():
        return {"lines": []}
    return {"lines": p.read_text(errors="replace").splitlines()[-max(1, min(n, 2000)):]}


@router.get("/research-status")
def research_status():
    """Honest status of each research question from the proposal, derived from what is in the database."""
    with db.session() as c:
        n_done = c.execute("SELECT COUNT(*) FROM experiments WHERE status='completed'").fetchone()[0]
        n_fus = c.execute("SELECT COUNT(*) FROM results WHERE task='fusion_exploratory' AND verified=1").fetchone()[0]
        n_nll = c.execute("SELECT COUNT(*) FROM results WHERE task LIKE 'density%' AND verified=1").fetchone()[0]
    return {"items": [
        {"id": "RQ1", "question": "Are Bayesian-fused probabilistic predictions better calibrated than fixed-weight averaging?",
         "status": "exploratory" if n_fus else "not_executed",
         "detail": "Run on frame-index-matched test videos with independently trained encoders (not jointly trained, spatial alignment unverified)."
                   if n_fus else "No fusion experiment completed yet."},
        {"id": "RQ2", "question": "Does training with random modality dropout improve robustness to missing sensors?",
         "status": "not_executed",
         "detail": "Requires jointly trained multimodal model on paired RGB/thermal training data. FLIR ADAS v2 train/val splits share no video ids, so no paired training set exists; this experiment was not run."},
        {"id": "RQ3", "question": "How do performance and confidence degrade as modalities are removed?",
         "status": "exploratory" if n_fus else "not_executed",
         "detail": "Subset analysis (both / RGB only / thermal only / none) on matched test frames, with and without synthetic fog on RGB." if n_fus else "Needs a completed fusion experiment."},
        {"id": "RQ4", "question": "Does the fixed model meet embedded real-time latency constraints?",
         "status": "not_executed",
         "detail": "Only desktop (Apple-silicon CPU/MPS) forward-pass latency is measured; no embedded hardware was available."},
    ], "completed_experiments": n_done, "density_results": n_nll, "fusion_results": n_fus}
