import json
import uuid
import time
from collections import defaultdict

import numpy as np
from fastapi import APIRouter

from .. import db
from ..schemas import ImportedResult

router = APIRouter(tags=["results"])


def _err(*a, **k):
    from .main import ApiError
    return ApiError(*a, **k)


def _res(r: dict, curves: bool = False) -> dict:
    r = dict(r)
    r["metrics"] = json.loads(r.pop("metrics_json"))
    r["config"] = json.loads(r.pop("config_json") or "{}")
    cj = r.pop("curves_json", None)
    if curves:
        r["curves"] = json.loads(cj) if cj else None
    r["verified"] = bool(r["verified"])
    return r


@router.get("/models")
def models(q: str = "", source: str = "", modality: str = ""):
    sql, args = "SELECT m.*, e.name AS experiment_name, e.status AS experiment_status FROM models m LEFT JOIN experiments e ON e.id=m.experiment_id WHERE 1=1", []
    if q:
        sql += " AND (m.name LIKE ? OR m.version LIKE ?)"; args += [f"%{q}%"] * 2
    if source:
        sql += " AND m.source=?"; args.append(source)
    if modality:
        sql += " AND m.modality=?"; args.append(modality)
    with db.session() as c:
        items = db.rows(c, sql + " ORDER BY m.created_at DESC", tuple(args))
        for m in items:
            m["n_results"] = c.execute("SELECT COUNT(*) FROM results WHERE model_id=?", (m["id"],)).fetchone()[0]
    return {"items": items}


@router.get("/results")
def results(experiment_id: str = "", split: str = "", task: str = "", source: str = "", q: str = "", model_id: str = ""):
    sql, args = "SELECT * FROM results WHERE 1=1", []
    for col, v in (("experiment_id", experiment_id), ("dataset_split", split), ("task", task), ("model_id", model_id)):
        if v:
            sql += f" AND {col}=?"; args.append(v)
    if source == "imported":
        sql += " AND source LIKE 'imported:%'"
    elif source:
        sql += " AND source=?"; args.append(source)
    if q:
        sql += " AND title LIKE ?"; args.append(f"%{q}%")
    with db.session() as c:
        items = [_res(r) for r in db.rows(c, sql + " ORDER BY created_at DESC LIMIT 2000", tuple(args))]
    return {"items": items, "n": len(items)}


@router.get("/results/aggregate")
def aggregate():
    """Mean ± sample-std over completed experiment runs (different seeds) for each non-fusion result title."""
    g = defaultdict(list)
    with db.session() as c:
        for r in db.rows(c, "SELECT r.title, r.dataset_split, r.metrics_json, r.experiment_id FROM results r JOIN experiments e ON e.id=r.experiment_id "
                            "WHERE r.verified=1 AND e.status='completed' AND r.task NOT LIKE 'fusion%'"):
            g[(r["title"], r["dataset_split"])].append((r["experiment_id"], json.loads(r["metrics_json"])))
    out = []
    for (title, split), runs in g.items():
        keys = [k for k, v in runs[0][1].items() if isinstance(v, (int, float)) and k != "n"]
        m = {}
        for k in keys:
            vals = np.array([r[1].get(k, np.nan) for r in runs], float)
            vals = vals[np.isfinite(vals)]
            if len(vals):
                m[k] = {"mean": float(vals.mean()), "std": float(vals.std(ddof=1)) if len(vals) > 1 else None}
        out.append({"title": title, "split": split, "n_runs": len(runs), "experiments": [r[0] for r in runs], "metrics": m})
    return {"items": sorted(out, key=lambda x: x["title"])}


@router.get("/results/fusion")
def fusion_table(experiment_id: str):
    with db.session() as c:
        rows = db.rows(c, "SELECT config_json, metrics_json FROM results WHERE experiment_id=? AND task='fusion_exploratory'", (experiment_id,))
    items = []
    for r in rows:
        cfg, m = json.loads(r["config_json"]), json.loads(r["metrics_json"])
        items.append({"method": cfg["method"], "subset": cfg["subset"], "condition": cfg["condition"], "target": cfg["target"],
                      "n": m["n"], "nll": m["nll"], "ece_reg": m["ece_reg"], "rmse": m["rmse"], "mean_sigma": m["mean_sigma"]})
    return {"items": items, "caveat": rows and json.loads(rows[0]["config_json"])["caveat"]}


@router.get("/results/{rid}")
def result(rid: str):
    with db.session() as c:
        r = db.rows(c, "SELECT * FROM results WHERE id=?", (rid,))
    if not r:
        raise _err(404, "result_not_found", f"Result {rid} not found")
    return _res(r[0], curves=True)


@router.post("/results/import", status_code=201)
def import_result(body: ImportedResult):
    """Import an external, legitimate civilian benchmark artifact. Stored as UNVERIFIED and labelled with its source."""
    rid, mid = uuid.uuid4().hex[:12], uuid.uuid4().hex[:12]
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    curves = {"reliability": body.calibration_bins, "latency": body.latency_ms,
              "sigma_hist": None, "uncertainty_samples": body.uncertainty_samples}
    if body.uncertainty_samples:
        h, e = np.histogram(body.uncertainty_samples, bins=30)
        curves["sigma_hist"] = {"counts": h.tolist(), "edges": e.tolist()}
    with db.session() as c:
        c.execute("INSERT INTO models VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                  (mid, None, body.model_name, body.model_version, None, None, None, None, None, f"imported:{body.source}", now,
                   "Imported artifact; not trained or verified by AERIS."))
        c.execute("INSERT INTO results VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (rid, None, mid, body.title, f"imported:{body.source}", 0, f"{body.dataset}/{body.dataset_split}", body.task, now,
                   json.dumps(body.metrics), json.dumps(curves), json.dumps(body.config), body.model_version,
                   f"Imported by user from: {body.source}. Not reproduced by AERIS."))
    return {"id": rid, "model_id": mid, "verified": False}


@router.delete("/results/{rid}")
def delete_result(rid: str):
    with db.session() as c:
        r = db.rows(c, "SELECT source, model_id FROM results WHERE id=?", (rid,))
        if not r:
            raise _err(404, "result_not_found", f"Result {rid} not found")
        if not r[0]["source"].startswith("imported:"):
            raise _err(403, "not_deletable", "Only imported results can be deleted individually; delete the owning experiment instead")
        c.execute("DELETE FROM results WHERE id=?", (rid,))
        if r[0]["model_id"]:
            c.execute("DELETE FROM models WHERE id=? AND source LIKE 'imported:%'", (r[0]["model_id"],))
    return {"deleted": rid}
