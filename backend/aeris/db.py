"""SQLite persistence (stdlib sqlite3). Schema documented in ARCHITECTURE.md."""
from __future__ import annotations
import json
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .config import get_settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS experiments(
  id TEXT PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL,
  config_json TEXT NOT NULL, created_at TEXT NOT NULL, started_at TEXT, finished_at TEXT,
  error TEXT, mlflow_run_id TEXT, log_path TEXT, device TEXT, duration_s REAL);
CREATE TABLE IF NOT EXISTS models(
  id TEXT PRIMARY KEY, experiment_id TEXT, name TEXT NOT NULL, version TEXT NOT NULL,
  modality TEXT, loss TEXT, architecture TEXT, params INTEGER, artifact_path TEXT,
  source TEXT NOT NULL, created_at TEXT NOT NULL, notes TEXT,
  FOREIGN KEY(experiment_id) REFERENCES experiments(id));
CREATE TABLE IF NOT EXISTS results(
  id TEXT PRIMARY KEY, experiment_id TEXT, model_id TEXT, title TEXT NOT NULL,
  source TEXT NOT NULL, verified INTEGER NOT NULL, dataset_split TEXT NOT NULL,
  task TEXT, created_at TEXT NOT NULL, metrics_json TEXT NOT NULL, curves_json TEXT,
  config_json TEXT, model_version TEXT, provenance TEXT,
  FOREIGN KEY(experiment_id) REFERENCES experiments(id));
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS dataset_index(split TEXT PRIMARY KEY, stats_json TEXT NOT NULL, indexed_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS images(
  split TEXT NOT NULL, image_id INTEGER NOT NULL, file_name TEXT NOT NULL,
  width INTEGER, height INTEGER, video_id TEXT, hours TEXT, scene TEXT, weather TEXT,
  n_annotations INTEGER, n_density INTEGER, ok INTEGER, PRIMARY KEY(split, image_id));
CREATE INDEX IF NOT EXISTS ix_images_split ON images(split, scene, hours);
CREATE TABLE IF NOT EXISTS annotations(
  split TEXT NOT NULL, image_id INTEGER NOT NULL, category TEXT NOT NULL,
  x REAL, y REAL, w REAL, h REAL, occluded TEXT);
CREATE INDEX IF NOT EXISTS ix_ann ON annotations(split, image_id);
CREATE INDEX IF NOT EXISTS ix_ann_cat ON annotations(split, category);
"""

_lock = threading.RLock()


def connect(path: Path | None = None) -> sqlite3.Connection:
    p = path or get_settings().db_path
    p.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(p, timeout=30, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys=ON")
    return c


def init_db(path: Path | None = None) -> None:
    with connect(path) as c:
        c.executescript(SCHEMA)


@contextmanager
def session(path: Path | None = None) -> Iterator[sqlite3.Connection]:
    with _lock:
        c = connect(path)
        try:
            yield c
            c.commit()
        finally:
            c.close()


def rows(c: sqlite3.Connection, sql: str, args: tuple = ()) -> list[dict[str, Any]]:
    return [dict(r) for r in c.execute(sql, args).fetchall()]


def jloads(s: str | None) -> Any:
    return json.loads(s) if s else None
