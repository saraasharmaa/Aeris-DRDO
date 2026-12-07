import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

from fastapi import APIRouter, Query

from .. import db
from ..config import get_settings
from ..schemas import ExperimentConfig

router = APIRouter(tags=["experiments"])


def _err(*a, **k):
    from .main import ApiError
    return ApiError(*a, **k)


def recover_stale() -> None:
    """Experiments left 'running'/'queued' by a dead process are marked interrupted (log idle > 10 min)."""
    with db.session() as c:
        for r in db.rows(c, "SELECT id,log_path,created_at FROM experiments WHERE status IN ('running','queued')"):
            lp = Path(r["log_path"]) if r["log_path"] else None
            idle = time.time() - lp.stat().st_mtime if lp and lp.exists() else 1e9
            if idle > 600:
                c.execute("UPDATE experiments SET status='interrupted', error=? WHERE id=?", ("Process not alive at server start (no log activity for 10 min)", r["id"]))


def _row(r: dict) -> dict:
    r = dict(r)
    r["config"] = json.loads(r.pop("config_json"))
    return r


@router.get("/experiments")
def list_experiments(status: str = "", q: str = ""):
    sql, args = "SELECT * FROM experiments WHERE 1=1", []
    if status:
        sql += " AND status=?"; args.append(status)
    if q:
        sql += " AND name LIKE ?"; args.append(f"%{q}%")
    with db.session() as c:
        out = [_row(r) for r in db.rows(c, sql + " ORDER BY created_at DESC", tuple(args))]
        for r in out:
            r["n_results"] = c.execute("SELECT COUNT(*) FROM results WHERE experiment_id=?", (r["id"],)).fetchone()[0]
    return {"items": out}


@router.post("/experiments", status_code=201)
def create_experiment(cfg: ExperimentConfig):
    st = get_settings()
    eid = "exp-" + uuid.uuid4().hex[:8]
    with db.session() as c:
        c.execute("INSERT INTO experiments(id,name,status,config_json,created_at) VALUES (?,?,?,?,?)",
                  (eid, cfg.name, "queued", cfg.model_dump_json(), time.strftime("%Y-%m-%dT%H:%M:%S")))
        n_idx = c.execute("SELECT COUNT(*) FROM dataset_index").fetchone()[0]
    if n_idx == 0:
        with db.session() as c:
            c.execute("UPDATE experiments SET status='failed', error=? WHERE id=?", ("Dataset is not indexed. Run indexing in Dataset Explorer first.", eid))
        raise _err(409, "dataset_not_indexed", "Dataset is not indexed. Run indexing in the Dataset Explorer first.", {"experiment_id": eid})
    run_dir = st.runs_dir / eid
    run_dir.mkdir(parents=True, exist_ok=True)
    logf = open(run_dir / "stdout.txt", "w")
    env = {**os.environ, "PYTHONPATH": str(st.root / "backend"), "MLFLOW_DISABLE_AGENT_HINT": "1"}
    subprocess.Popen([sys.executable, "-m", "aeris.experiments.runner", eid], cwd=str(st.root / "backend"),
                     stdout=logf, stderr=subprocess.STDOUT, env=env, start_new_session=True)
    return {"id": eid, "status": "queued"}


@router.get("/experiments/compare")
def compare(ids: str = Query(..., description="comma separated experiment ids")):
    want = [i for i in ids.split(",") if i]
    if len(want) < 2:
        raise _err(400, "need_two", "Provide at least two experiment ids")
    out = []
    with db.session() as c:
        for i in want:
            e = db.rows(c, "SELECT * FROM experiments WHERE id=?", (i,))
            if not e:
                raise _err(404, "experiment_not_found", f"Experiment {i} not found")
            res = db.rows(c, "SELECT title,dataset_split,task,metrics_json FROM results WHERE experiment_id=? AND task NOT LIKE 'fusion%'", (i,))
            out.append({"experiment": _row(e[0]),
                        "results": [{"title": r["title"], "split": r["dataset_split"], "metrics": json.loads(r["metrics_json"])} for r in res]})
    return {"items": out}


@router.get("/experiments/{eid}")
def get_experiment(eid: str):
    with db.session() as c:
        e = db.rows(c, "SELECT * FROM experiments WHERE id=?", (eid,))
        if not e:
            raise _err(404, "experiment_not_found", f"Experiment {eid} not found")
        models = db.rows(c, "SELECT * FROM models WHERE experiment_id=?", (eid,))
        n_res = c.execute("SELECT COUNT(*) FROM results WHERE experiment_id=?", (eid,)).fetchone()[0]
    return {**_row(e[0]), "models": models, "n_results": n_res}


@router.get("/experiments/{eid}/log")
def get_log(eid: str, tail: int = 300):
    lp = get_settings().runs_dir / eid / "log.txt"
    so = get_settings().runs_dir / eid / "stdout.txt"
    lines = lp.read_text(errors="replace").splitlines()[-tail:] if lp.exists() else []
    err = ""
    if so.exists():
        t = so.read_text(errors="replace")
        err = t[-3000:] if "Traceback" in t else ""
    return {"lines": lines, "stderr_tail": err}


@router.delete("/experiments/{eid}")
def delete_experiment(eid: str):
    with db.session() as c:
        e = db.rows(c, "SELECT status FROM experiments WHERE id=?", (eid,))
        if not e:
            raise _err(404, "experiment_not_found", f"Experiment {eid} not found")
        if e[0]["status"] in ("running", "queued"):
            raise _err(409, "experiment_active", "Cannot delete a running experiment")
        c.execute("DELETE FROM results WHERE experiment_id=?", (eid,))
        c.execute("DELETE FROM models WHERE experiment_id=?", (eid,))
        c.execute("DELETE FROM experiments WHERE id=?", (eid,))
    return {"deleted": eid}
