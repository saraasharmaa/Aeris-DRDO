"""Experiment runner: trains probabilistic encoders offline, evaluates, registers artifacts.

Run:  python -m aeris.experiments.runner <experiment_id>   (config is read from SQLite)
"""
from __future__ import annotations
import json
import logging
import sys
import time
import traceback
import uuid

import numpy as np
import torch
from torch import nn

from .. import db
from ..bayes import fuse_arrays
from ..config import get_settings
from ..dataset import indexer
from ..dataset.thumbs import build as build_thumbs
from ..logging_setup import setup_logging
from ..schemas import ExperimentConfig
from . import metrics as M
from .models import ProbEncoder, degrade, n_params

log = logging.getLogger("aeris.runner")


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def pick_device() -> torch.device:
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def to_y(count: np.ndarray) -> np.ndarray:
    return np.log1p(count.astype(np.float32))


@torch.no_grad()
def predict(model, x_u8: np.ndarray, dev, bs=256, kind="none", sev=0.0, seed=0):
    model.eval()
    mus, lvs = [], []
    gen = torch.Generator(device="cpu").manual_seed(seed)
    for i in range(0, len(x_u8), bs):
        x = torch.from_numpy(x_u8[i:i + bs]).to(dev).float() / 255.0
        if kind != "none":
            x = degrade(x, kind, sev, None)
        mu, lv = model(x)
        mus.append(mu.float().cpu()); lvs.append(lv.float().cpu())
    return torch.cat(mus).numpy().astype(np.float64), np.exp(torch.cat(lvs).numpy().astype(np.float64))


def train_one(cfg: ExperimentConfig, modality: str, loss: str, tr, va, dev, logf) -> tuple[nn.Module, dict]:
    torch.manual_seed(cfg.seed); np.random.seed(cfg.seed)
    ytr, yva = to_y(tr["count"]), to_y(va["count"])
    model = ProbEncoder(tr["x"].shape[1], cfg.width, float(ytr.mean())).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg.lr, weight_decay=cfg.weight_decay)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=cfg.lr, total_steps=cfg.epochs * ((len(ytr) + cfg.batch_size - 1) // cfg.batch_size))
    X = torch.from_numpy(tr["x"]).to(dev); Y = torch.from_numpy(ytr).to(dev)
    best, best_state, hist = float("inf"), None, []
    rng = np.random.default_rng(cfg.seed)
    t0 = time.time()
    for ep in range(cfg.epochs):
        model.train()
        perm = torch.from_numpy(rng.permutation(len(ytr))).to(dev)
        tot = 0.0
        for i in range(0, len(perm), cfg.batch_size):
            idx = perm[i:i + cfg.batch_size]
            x = X[idx].float() / 255.0
            if cfg.degrade_prob > 0:  # random fog / contrast / noise on a subset of the batch
                m = torch.rand(len(idx), device=dev) < cfg.degrade_prob
                if m.any():
                    kind = ["fog", "contrast", "noise"][int(rng.integers(3))]
                    x[m] = degrade(x[m], kind, float(rng.uniform(0.2, 0.8)))
            mu, lv = model(x)
            y = Y[idx]
            if loss == "mse" or ep < cfg.nll_warmup_epochs:
                l = ((mu - y) ** 2).mean()
            else:
                l = (0.5 * (lv + (y - mu) ** 2 * torch.exp(-lv))).mean()
            opt.zero_grad(set_to_none=True); l.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step(); sched.step()
            tot += float(l.detach()) * len(idx)
        mu, var = predict(model, va["x"], dev)
        if loss == "mse":
            score = float(np.mean((mu - yva) ** 2))
        else:
            score = M.gaussian_nll(yva, mu, var) if ep >= cfg.nll_warmup_epochs else float("inf") if ep < cfg.nll_warmup_epochs - 0 else 0
            if ep < cfg.nll_warmup_epochs:
                score = float(np.mean((mu - yva) ** 2)) + 1e6  # never select warm-up epochs for NLL models
        hist.append({"epoch": ep + 1, "train_loss": tot / len(ytr), "val_score": score})
        logf(f"[{modality}/{loss}] epoch {ep+1}/{cfg.epochs} train_loss={tot/len(ytr):.4f} val_{'mse' if loss=='mse' else 'nll'}={score:.4f} ({time.time()-t0:.0f}s)")
        if score < best:
            best, best_state = score, {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(best_state)
    return model, {"history": hist, "best_val_score": best, "train_seconds": time.time() - t0}


def latency(model, in_ch, size, dev, n=100) -> dict:
    out = {}
    for name, d in (("cpu", torch.device("cpu")), (dev.type, dev)):
        m = model.to(d).eval()
        x = torch.rand(1, in_ch, size, size, device=d)
        ts = []
        with torch.no_grad():
            for i in range(n + 10):
                t = time.perf_counter(); m(x)
                if d.type == "mps":
                    torch.mps.synchronize()
                if i >= 10:
                    ts.append((time.perf_counter() - t) * 1000)
        out[name] = {"median_ms": float(np.median(ts)), "p95_ms": float(np.percentile(ts, 95))}
    model.to(dev)
    return out


def add_result(c, exp_id, model_id, title, split, task, source, verified, metrics, curves, config, mver):
    rid = uuid.uuid4().hex[:12]
    c.execute("INSERT INTO results VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
              (rid, exp_id, model_id, title, source, int(verified), split, task, now(),
               json.dumps(metrics, allow_nan=True), json.dumps(curves, allow_nan=True), json.dumps(config), mver,
               "Computed by AERIS runner on the FLIR ADAS v2 files in this repository." if verified else None))
    return rid


def run(exp_id: str) -> None:
    st = get_settings()
    with db.session() as c:
        row = db.rows(c, "SELECT * FROM experiments WHERE id=?", (exp_id,))[0]
    cfg = ExperimentConfig(**json.loads(row["config_json"]))
    run_dir = st.runs_dir / exp_id
    (run_dir / "models").mkdir(parents=True, exist_ok=True)
    logp = run_dir / "log.txt"
    lf = open(logp, "a", buffering=1)

    def logf(msg: str):
        lf.write(f"{now()} {msg}\n")
        log.info(msg, extra={"ctx": {"experiment": exp_id}})

    dev = pick_device()
    t_start = time.time()
    import mlflow
    mlflow.set_tracking_uri(st.mlflow_uri)
    mlflow.set_experiment("AERIS")
    with db.session() as c:
        c.execute("UPDATE experiments SET status='running', started_at=?, device=?, log_path=? WHERE id=?",
                  (now(), str(dev), str(logp), exp_id))
    try:
        (run_dir / "config.json").write_text(cfg.model_dump_json(indent=2))
        with mlflow.start_run(run_name=f"{cfg.name}-{exp_id}") as mrun:
            mlflow.log_params({k: str(v) for k, v in cfg.model_dump().items()})
            mlflow.log_param("device", str(dev)); mlflow.log_param("torch", torch.__version__)
            with db.session() as c:
                c.execute("UPDATE experiments SET mlflow_run_id=? WHERE id=?", (mrun.info.run_id, exp_id))
            logf(f"device={dev} torch={torch.__version__} config={cfg.model_dump_json()}")
            data = {}
            for mod in cfg.modalities:
                logf(f"loading thumbnails for {mod} (cached after first build)")
                data[mod] = {r: build_thumbs(f"{mod}_{r}", cfg.max_train if r == "train" else None, cfg.seed, cfg.img_size)
                             for r in ("train", "val", "test")}
                logf(f"{mod}: train={len(data[mod]['train']['count'])} val={len(data[mod]['val']['count'])} test={len(data[mod]['test']['count'])}")
            models: dict[tuple, nn.Module] = {}
            model_ids: dict[tuple, str] = {}
            thr_y = {}
            for mod in cfg.modalities:
                tr_counts = data[mod]["train"]["count"]
                K = cfg.cls_threshold_count
                thr_y[mod] = float((np.log1p(K - 1) + np.log1p(K)) / 2)  # y > thr  <=>  count >= K
                logf(f"{mod}: derived binary task = (count >= {K}); positive rate train={np.mean(tr_counts>=K):.3f}")
            prior = {m: (float(to_y(data[m]["train"]["count"]).mean()), float(to_y(data[m]["train"]["count"]).var())) for m in cfg.modalities}
            all_preds: dict = {}
            for mod in cfg.modalities:
                for loss in cfg.losses:
                    logf(f"=== training {mod}/{loss}")
                    model, info = train_one(cfg, mod, loss, data[mod]["train"], data[mod]["val"], dev, logf)
                    models[(mod, loss)] = model
                    variants = [loss] + (["gaussian_nll_tempscaled"] if loss == "gaussian_nll" else [])
                    lat = latency(model, data[mod]["train"]["x"].shape[1], cfg.img_size, dev)
                    ver = f"{exp_id}-{mod}-{loss}"
                    pth = run_dir / "models" / f"{mod}_{loss}.pt"
                    torch.save({"state_dict": model.state_dict(), "in_ch": data[mod]["train"]["x"].shape[1],
                                "width": cfg.width, "config": cfg.model_dump(), "split_train": f"{mod}_train"}, pth)
                    mlflow.log_artifact(str(pth))
                    # val predictions define the constant sigma (mse baseline) / temperature (scaled variant)
                    mu_v, var_v = predict(model, data[mod]["val"]["x"], dev)
                    yv = to_y(data[mod]["val"]["count"])
                    for variant in variants:
                        mid = uuid.uuid4().hex[:12]
                        model_ids[(mod, variant)] = mid
                        if variant == "mse":
                            s2 = float(np.mean((mu_v - yv) ** 2)); fit = lambda mu, var, s2=s2: np.full_like(mu, s2)  # noqa: E731
                            note = "Deterministic net; constant predictive variance = validation MSE (homoscedastic baseline)."
                        elif variant == "gaussian_nll_tempscaled":
                            s = float(np.mean((yv - mu_v) ** 2 / var_v)); fit = lambda mu, var, s=s: var * s  # noqa: E731
                            note = f"Gaussian-NLL net with post-hoc variance scaling x{s:.3f} fitted on validation."
                        else:
                            fit = lambda mu, var: var  # noqa: E731
                            note = "Heteroscedastic Gaussian-NLL net (mean, variance)."
                        with db.session() as c:
                            c.execute("INSERT INTO models VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                                      (mid, exp_id, f"aeris-{mod}-{variant}", ver, mod, variant, "ProbEncoder-CNN(4 blocks)",
                                       n_params(model), str(pth), "trained_in_aeris", now(), note))
                        for role in ("val", "test"):
                            d = data[mod][role]
                            mu, var = predict(model, d["x"], dev)
                            var = fit(mu, var)
                            y = to_y(d["count"])
                            m, cv = M.regression_metrics(y, mu, var, thr_y[mod])
                            m["latency_cpu_ms"] = lat["cpu"]["median_ms"]; m[f"latency_{dev.type}_ms"] = lat[dev.type]["median_ms"]
                            cv["latency"] = lat
                            if variant == "mse" and role == "val":
                                note_split = " (sigma fitted on this split -> in-sample)"
                            elif variant == "gaussian_nll_tempscaled" and role == "val":
                                note_split = " (temperature fitted on this split -> in-sample)"
                            else:
                                note_split = ""
                            if role == "test" and variant == "gaussian_nll":
                                all_preds[mod] = (mu, var, y)
                            if role == "test":
                                all_preds[(mod, variant)] = (mu, var, y)
                            with db.session() as c:
                                add_result(c, exp_id, mid, f"{mod} · {variant} · {role}", f"{mod}_{role}",
                                           "density_regression+derived_binary",
                                           "aeris_runner", True, m, cv,
                                           {**cfg.model_dump(), "variant": variant, "split_note": note_split.strip(), "binary_threshold_count": cfg.cls_threshold_count},
                                           ver)
                            for k, v in m.items():
                                if isinstance(v, (int, float)) and np.isfinite(v):
                                    mlflow.log_metric(f"{mod}_{variant}_{role}_{k}", v)
                            logf(f"RESULT {mod}/{variant}/{role}: n={m['n']} rmse={m['rmse']:.3f} nll={m['nll']:.3f} ece_reg={m['ece_reg']:.3f} cls_acc={m['cls_accuracy']:.3f} cls_ece={m['cls_ece']:.3f}{note_split}")
            if cfg.run_fusion:
                logf("=== exploratory fusion on frame-index-matched test videos")
                run_fusion(cfg, exp_id, data, models, model_ids, prior, dev, logf, mlflow)
            else:
                logf("fusion skipped (requires both modalities and gaussian_nll loss)")
            dur = time.time() - t_start
            with db.session() as c:
                c.execute("UPDATE experiments SET status='completed', finished_at=?, duration_s=? WHERE id=?", (now(), dur, exp_id))
            logf(f"COMPLETED in {dur:.0f}s")
    except Exception as e:  # noqa: BLE001
        logf("FAILED: " + traceback.format_exc())
        with db.session() as c:
            c.execute("UPDATE experiments SET status='failed', finished_at=?, error=? WHERE id=?", (now(), f"{type(e).__name__}: {e}", exp_id))
        raise
    finally:
        lf.close()


def run_fusion(cfg, exp_id, data, models, model_ids, prior, dev, logf, mlflow):
    """Exploratory: apply independently-trained RGB & thermal encoders to the *frame-index-matched* test videos.

    CAVEATS (recorded in every result): pairing is by frame index only; spatial alignment/FoV are not verified;
    labels are independent per modality; encoders were trained on unpaired train splits.
    """
    import re
    pr = indexer.pairing_probe()
    with db.session() as c:
        def frames(split):
            d = {}
            for r in c.execute("SELECT image_id,video_id,file_name FROM images WHERE split=? AND ok=1", (split,)):
                mm = re.search(r"frame-(\d+)", r["file_name"])
                d[r["image_id"]] = (r["video_id"], int(mm.group(1)))
            return d
        fr_r, fr_t = frames("rgb_test"), frames("thermal_test")
    vmap = {p["rgb_video"]: p["thermal_video"] for p in pr["test_video_signature_matches"]}
    key_r = {fr_r[i]: n for n, i in enumerate(data["rgb"]["test"]["image_id"]) if i in fr_r}
    key_t = {fr_t[i]: n for n, i in enumerate(data["thermal"]["test"]["image_id"]) if i in fr_t}
    ir, it = [], []
    for (rv, f), n in key_r.items():
        tv = vmap.get(rv)
        if tv and (tv, f) in key_t:
            ir.append(n); it.append(key_t[(tv, f)])
    ir, it = np.array(ir), np.array(it)
    logf(f"matched test frames: {len(ir)}")
    xr, xt = data["rgb"]["test"]["x"][ir], data["thermal"]["test"]["x"][it]
    yr, yt = to_y(data["rgb"]["test"]["count"][ir]), to_y(data["thermal"]["test"]["count"][it])
    mr, mt = models[("rgb", "gaussian_nll")], models[("thermal", "gaussian_nll")]
    # val-based temperature for each modality (same as tempscaled variant) so variances are comparable
    def temp(model, mod):
        mu, var = predict(model, data[mod]["val"]["x"], dev); y = to_y(data[mod]["val"]["count"])
        return float(np.mean((y - mu) ** 2 / var))
    sr, st_ = temp(mr, "rgb"), temp(mt, "thermal")
    val_mse = {}
    for mod, mm in (("rgb", mr), ("thermal", mt)):
        mu, _ = predict(mm, data[mod]["val"]["x"], dev); val_mse[mod] = float(np.mean((mu - to_y(data[mod]["val"]["count"])) ** 2))
    # global prior = average of both train priors
    pm = float(np.mean([prior["rgb"][0], prior["thermal"][0]])); pv = float(np.mean([prior["rgb"][1], prior["thermal"][1]]))
    conds = {"clean": ("none", 0.0), f"rgb_fog_{cfg.fog_severity}": ("fog", cfg.fog_severity)}
    targets = {"thermal_label": yt, "rgb_label": yr, "mean_label": (yt + yr) / 2}
    rows = []
    for cname, (kind, sev) in conds.items():
        mu_r, v_r = predict(mr, xr, dev, kind=kind, sev=sev); v_r = v_r * sr
        mu_t, v_t = predict(mt, xt, dev); v_t = v_t * st_
        mus, vs = np.stack([mu_r, mu_t], 1), np.stack([v_r, v_t], 1)
        subsets = {"both": np.array([True, True]), "rgb_only": np.array([True, False]), "thermal_only": np.array([False, True]), "none": np.array([False, False])}
        for sname, a in subsets.items():
            av = np.tile(a, (len(mus), 1))
            methods = {}
            mu, var, d = fuse_arrays(mus, vs, av, pm, pv if sname == "none" else None)
            if sname == "none":
                mu, var = np.full(len(mus), pm), np.full(len(mus), pv)
            methods["bayes_precision_weighted"] = (mu, var)
            if sname != "none":
                k = a.sum()
                methods["fixed_average"] = (mus[:, a].mean(1), vs[:, a].mean(1))
                tw = np.array([1 / val_mse["rgb"], 1 / val_mse["thermal"]])[a]; tw = tw / tw.sum()
                methods["trust_weighted_nonprob"] = ((mus[:, a] * tw).sum(1), (vs[:, a] * tw).sum(1))
            for meth, (mu_, var_) in methods.items():
                for tname, y in targets.items():
                    m, cv = M.regression_metrics(y, mu_, var_)
                    mid = None
                    cfgd = {"method": meth, "subset": sname, "condition": cname, "target": tname, "n_frames": int(len(y)),
                            "caveat": "frame-index matched only; spatial alignment unverified; independent labels per modality; encoders trained on unpaired splits",
                            "temp_rgb": sr, "temp_thermal": st_}
                    with db.session() as c:
                        add_result(c, exp_id, mid, f"fusion · {meth} · {sname} · {cname} · {tname}", "rgb_test+thermal_test(frame-matched)",
                                   "fusion_exploratory", "aeris_runner", True, m, cv, cfgd, f"{exp_id}-fusion")
                    rows.append((cname, sname, meth, tname, m["nll"], m["ece_reg"], m["rmse"]))
                    mlflow.log_metric(f"fusion_{cname}_{sname}_{meth}_{tname}_nll", m["nll"])
    for r in rows:
        if r[3] == "mean_label":
            logf(f"FUSION {r[0]} {r[1]} {r[2]}: nll={r[4]:.3f} ece_reg={r[5]:.3f} rmse={r[6]:.3f}")


if __name__ == "__main__":
    setup_logging()
    db.init_db()
    run(sys.argv[1])
