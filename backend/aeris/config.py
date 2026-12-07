"""Centralised configuration. All paths/defaults come from here (env-overridable)."""
from __future__ import annotations
import os
from functools import lru_cache
from pathlib import Path
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseModel):
    root: Path = ROOT
    data_dir: Path = Path(os.environ.get("AERIS_DATA_DIR", ROOT / "data" / "FLIR"))
    artifacts_dir: Path = Path(os.environ.get("AERIS_ARTIFACTS_DIR", ROOT / "artifacts"))
    db_path: Path = Path(os.environ.get("AERIS_DB", ROOT / "artifacts" / "aeris.sqlite"))
    docs_dir: Path = ROOT / "docs"
    frontend_dist: Path = ROOT / "frontend" / "dist"
    mlflow_uri: str = os.environ.get("AERIS_MLFLOW_URI", f"sqlite:///{ROOT / 'artifacts' / 'mlflow.db'}")
    default_seed: int = 42
    thumb_size: int = 128
    log_level: str = os.environ.get("AERIS_LOG_LEVEL", "INFO")

    @property
    def cache_dir(self) -> Path:
        return self.artifacts_dir / "cache"

    @property
    def runs_dir(self) -> Path:
        return self.artifacts_dir / "runs"


# split name -> (modality, directory name, role)
SPLITS: dict[str, dict] = {
    "rgb_train": {"modality": "rgb", "dir": "images_rgb_train", "role": "train", "kind": "image"},
    "rgb_val": {"modality": "rgb", "dir": "images_rgb_val", "role": "val", "kind": "image"},
    "rgb_test": {"modality": "rgb", "dir": "video_rgb_test", "role": "test", "kind": "video"},
    "thermal_train": {"modality": "thermal", "dir": "images_thermal_train", "role": "train", "kind": "image"},
    "thermal_val": {"modality": "thermal", "dir": "images_thermal_val", "role": "val", "kind": "image"},
    "thermal_test": {"modality": "thermal", "dir": "video_thermal_test", "role": "test", "kind": "video"},
}

# Task definition (documented in docs/DATASET.md): objects counted for the density task.
DENSITY_CLASSES = ("person", "bike", "car", "motor", "bus", "truck", "other vehicle")


def _db_overrides(db_path: Path) -> dict:
    """User settings persisted via the Settings page (kept in SQLite)."""
    import sqlite3
    if not db_path.exists():
        return {}
    try:
        c = sqlite3.connect(db_path, timeout=5)
        try:
            return dict(c.execute("SELECT key,value FROM settings").fetchall())
        finally:
            c.close()
    except sqlite3.Error:
        return {}


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    ov = _db_overrides(s.db_path)
    if "data_dir" in ov and "AERIS_DATA_DIR" not in os.environ:
        s.data_dir = Path(ov["data_dir"])
    if "default_seed" in ov:
        s.default_seed = int(ov["default_seed"])
    if "thumb_size" in ov:
        s.thumb_size = int(ov["thumb_size"])
    s.artifacts_dir.mkdir(parents=True, exist_ok=True)
    s.cache_dir.mkdir(parents=True, exist_ok=True)
    s.runs_dir.mkdir(parents=True, exist_ok=True)
    return s
