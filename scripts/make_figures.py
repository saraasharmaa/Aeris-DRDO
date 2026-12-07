"""Generate every figure used in the technical PDF from the *actual* database / logs."""
import json
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from aeris import bayes, db  # noqa: E402
from aeris.dataset import indexer  # noqa: E402

OUT = ROOT / "artifacts" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
NAVY, STEEL, GREEN, AMBER, RED, GREY = "#16213a", "#4b6aa6", "#3f8f78", "#b8872f", "#a84f4f", "#6b7894"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": .25})


def box(ax, x, y, w, h, text, fc="#e8eef9", ec=STEEL, fs=8.5, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.06", fc=fc, ec=ec, lw=1.2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, weight="bold" if bold else "normal", wrap=True)


def arrow(ax, a, b, text=None, color=GREY, style="-|>"):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style, mutation_scale=11, lw=1.2, color=color))
    if text:
        ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + .06, text, ha="center", fontsize=7, color=color)


def canvas(w, h, wd=10, ht=5):
    fig, ax = plt.subplots(figsize=(wd, ht)); ax.set_xlim(0, w); ax.set_ylim(0, h); ax.axis("off"); ax.grid(False)
    return fig, ax


def save(fig, name):
    fig.savefig(OUT / name, dpi=170, bbox_inches="tight"); plt.close(fig)


def architecture():
    fig, ax = canvas(10, 6.6, 10, 6.6)
    box(ax, .2, 5.4, 9.6, 1.0, "BROWSER  ·  React + TypeScript + Tailwind + Plotly\nOverview · Dataset · Sensors · Bayes Lab · Experiments · Registry · Evaluation · Docs · Settings", "#dfe8f7", bold=True)
    arrow(ax, (5, 5.4), (5, 4.85), "JSON / HTTP  (/api/*)")
    box(ax, .2, 3.55, 9.6, 1.3, "FASTAPI  (one process, also serves the built UI)\nroutes_system · routes_dataset · routes_bayes · routes_experiments · routes_results · routes_docs\npydantic validation · ApiError envelope · request logging", "#e8eef9", bold=True)
    for x, t in ((.2, "bayes.py\nprecision-weighted\nfusion (pure math)"), (2.75, "dataset/indexer.py\ndataset/thumbs.py\n(read-only FLIR)"), (5.3, "experiments/runner.py\nmodels · metrics\n(subprocess, PyTorch)"), (7.85, "docs/*.md\nPDF report")):
        box(ax, x, 1.95, 1.95, 1.0, t, "#eef3fb", fs=7.8); arrow(ax, (x + .97, 3.55), (x + .97, 2.95))
    box(ax, .2, .25, 2.4, .9, "FLIR ADAS v2 files\n(JPEG, 16-bit TIFF, COCO)", "#f1ece0", AMBER); arrow(ax, (3.7, 1.95), (1.4, 1.15), "read")
    box(ax, 3.7, .25, 3.0, .9, "SQLite  aeris.sqlite\nexperiments · models · results · images · …", "#e6f2ee", GREEN); arrow(ax, (4.6, 1.95), (5.0, 1.15), "read/write")
    box(ax, 7.1, .25, 2.7, .9, "artifacts/\nruns/*.pt · log.txt · cache/*.npz\nMLflow (sqlite)", "#e6f2ee", GREEN); arrow(ax, (6.4, 1.95), (7.9, 1.15), "write")
    save(fig, "architecture.png")


def dataflow():
    fig, ax = canvas(10, 4.2, 10, 4.2)
    steps = [("FLIR\ncoco.json +\nimages", .1), ("Indexer\n(integrity,\npairing probe)", 2.2), ("SQLite\nindex", 4.3), ("Thumbnails\n128² uint8\n(.npz cache)", 6.4), ("Runner\ntrain · eval", 8.3)]
    for t, x in steps:
        box(ax, x, 2.4, 1.6, 1.3, t, "#e8eef9")
    for i in range(4):
        arrow(ax, (steps[i][1] + 1.6, 3.05), (steps[i + 1][1], 3.05))
    box(ax, 4.3, .3, 1.6, 1.1, "results,\nmodels\n(SQLite)", "#e6f2ee", GREEN); arrow(ax, (9.1, 2.4), (5.9, 1.0), "write"); 
    box(ax, 6.4, .3, 1.6, 1.1, "API\n/results", "#e8eef9"); arrow(ax, (5.9, .85), (6.4, .85))
    box(ax, 8.3, .3, 1.6, 1.1, "Evaluation\nCentre UI", "#dfe8f7"); arrow(ax, (8.0, .85), (8.3, .85))
    save(fig, "dataflow.png")


def er():
    fig, ax = canvas(10, 5.4, 10, 5.4)
    def table(x, y, name, cols, w=2.9):
        h = .32 * (len(cols) + 1)
        ax.add_patch(FancyBboxPatch((x, y - h), w, h, boxstyle="round,pad=0.01,rounding_size=0.04", fc="#f5f8fd", ec=STEEL))
        ax.text(x + w / 2, y - .17, name, ha="center", va="center", weight="bold", fontsize=8.5, color=NAVY)
        for i, c in enumerate(cols):
            ax.text(x + .08, y - .17 - .32 * (i + 1), c, va="center", fontsize=7)
        return (x, y, w, h)
    table(.1, 5.3, "experiments", ["id PK", "name, status", "config_json", "created/started/finished", "error, mlflow_run_id", "log_path, device, duration_s"])
    table(3.4, 5.3, "models", ["id PK", "experiment_id FK (nullable)", "name, version, modality, loss", "architecture, params", "artifact_path", "source (trained | imported:…)"])
    table(6.8, 5.3, "results", ["id PK", "experiment_id FK, model_id", "title, task, dataset_split", "source, verified (0/1)", "metrics_json, curves_json", "config_json, model_version"], 3.1)
    table(.1, 2.6, "images", ["(split, image_id) PK", "file_name, width, height", "video_id, hours, scene, weather", "n_annotations, n_density, ok"])
    table(3.4, 2.6, "annotations", ["split, image_id (FK-like)", "category", "x, y, w, h", "occluded"])
    table(6.8, 2.6, "dataset_index / settings", ["dataset_index: split PK, stats_json,", "   indexed_at (incl. '_pairing')", "settings: key PK, value"], 3.1)
    arrow(ax, (3.0, 4.3), (3.4, 4.3), "1..*"); arrow(ax, (6.3, 4.3), (6.8, 4.3), "1..*")
    arrow(ax, (3.0, 1.8), (3.4, 1.8), "1..*")
    save(fig, "er_diagram.png")


def lifecycle():
    fig, ax = canvas(10, 2.6, 10, 2.6)
    xs = [.2, 2.4, 4.9, 7.4]
    for x, t, c in zip(xs, ["queued\n(row inserted,\nsubprocess spawned)", "running\n(thumbnails → train →\nevaluate → register)", "completed\n(models + results\nrows, .pt, MLflow)", "failed / interrupted\n(error recorded,\nlog kept)"], ["#e8eef9", "#e8eef9", "#e6f2ee", "#f3e3e3"]):
        box(ax, x, .8, 2.1 if x != 7.4 else 2.4, 1.2, t, c, GREEN if "completed" in t else RED if "failed" in t else STEEL, fs=7.8)
    arrow(ax, (2.3, 1.4), (2.4, 1.4)); arrow(ax, (4.5, 1.4), (4.9, 1.4), "ok"); arrow(ax, (7.0, 1.6), (7.4, 1.6)); arrow(ax, (4.5, 1.0), (7.4, 1.0), "exception / stale >10 min", RED)
    save(fig, "lifecycle.png")


def research_arch():
    fig, ax = canvas(10, 4.2, 10, 4.2)
    box(ax, .1, 2.9, 1.6, .9, "Thermal frame\n(640×512 → 128²)", "#f1ece0", AMBER); box(ax, .1, .6, 1.6, .9, "RGB frame\n(→ 128²×3)", "#f1ece0", AMBER)
    box(ax, 2.3, 2.9, 2.0, .9, "ProbEncoder (thermal)\n4 conv blocks → (μ, log σ²)"); box(ax, 2.3, .6, 2.0, .9, "ProbEncoder (RGB)\n4 conv blocks → (μ, log σ²)")
    arrow(ax, (1.7, 3.35), (2.3, 3.35)); arrow(ax, (1.7, 1.05), (2.3, 1.05))
    box(ax, 5.2, 1.5, 2.2, 1.6, "Bayesian fusion\nτᵢ = 1/σᵢ²\nμ = Στᵢμᵢ / Στᵢ\nσ² = 1 / Στᵢ\n(skip unavailable)", "#e6f2ee", GREEN, bold=True)
    arrow(ax, (4.3, 3.35), (5.2, 2.7), "(μ_t, σ²_t)"); arrow(ax, (4.3, 1.05), (5.2, 1.9), "(μ_r, σ²_r)")
    box(ax, 8.2, 1.9, 1.6, .9, "fused estimate\n+ uncertainty\n(→ P(count ≥ K))", "#dfe8f7"); arrow(ax, (7.4, 2.3), (8.2, 2.3))
    box(ax, 2.3, 3.95 - .05, 5.1, .35, "", "#ffffff", "#ffffff")
    ax.text(5, 4.1, "Per-sensor probabilistic encoding → precision-weighted fusion (proposal §2–3, as implemented in aeris/experiments)", ha="center", fontsize=8, color=GREY)
    save(fig, "research_arch.png")


def gaussians():
    fig, axs = plt.subplots(1, 3, figsize=(10.5, 3.0), sharey=True)
    x = np.linspace(-4, 18, 600)
    cases = [("Clear: both informative", [(10.4, 1.5, "thermal"), (9.6, 1.0, "optical")]), ("Fog: optical degraded", [(10.2, .8, "thermal"), (7.5, 9.0, "optical")]), ("Optical failed", [(10.2, .8, "thermal")])]
    for ax, (t, obs) in zip(axs, cases):
        for (m, v, n), c in zip(obs, (AMBER, STEEL)):
            ax.plot(x, bayes.gaussian_pdf(x, m, v), color=c, label=f"{n}  μ={m}, σ²={v}")
        r = bayes.fuse([bayes.Observation(n, m, v) for m, v, n in obs])
        ax.plot(x, bayes.gaussian_pdf(x, r.mean, r.variance), color=NAVY, lw=2.6, label=f"fused  μ={r.mean:.2f}, σ²={r.variance:.2f}")
        ax.set_title(t, fontsize=9); ax.legend(fontsize=6.5, loc="upper left"); ax.set_xlabel("θ")
    axs[0].set_ylabel("density")
    save(fig, "gaussians.png")


def monte_carlo():
    out = bayes.simulate(10.0, [1.0, 4.0], [True, True], 50000, seed=0)
    rng = np.random.default_rng(0); x = rng.normal(10, [1, 2], size=(50000, 2))
    fig, ax = plt.subplots(figsize=(6.5, 3))
    for i, (c, n) in enumerate(((AMBER, "sensor 1 (σ²=1)"), (STEEL, "sensor 2 (σ²=4)"))):
        ax.hist(x[:, i], 80, density=True, alpha=.45, color=c, label=n)
    ax.hist(out["sample_fused"] if False else (x * np.array([1, .25]) / 1.25).sum(1), 80, density=True, alpha=.7, color=NAVY, label=f"fused (empirical var {out['empirical_variance']:.3f}; theory {out['theoretical_variance']:.3f})")
    ax.legend(fontsize=7); ax.set_xlabel("estimate"); ax.set_ylabel("density")
    save(fig, "monte_carlo.png")


def correlated():
    rng = np.random.default_rng(0); n = 100000
    fig, ax = plt.subplots(figsize=(6.5, 3))
    for rho, c in ((0, STEEL), (.9, RED)):
        z = rng.normal(size=(n, 2)); e = np.stack([z[:, 0], rho * z[:, 0] + np.sqrt(1 - rho ** 2) * z[:, 1]], 1)
        ax.hist(e.mean(1), 80, density=True, alpha=.55, color=c, label=f"error correlation {rho}: true var {e.mean(1).var():.2f}")
    ax.axvline(0, color="k", lw=.5); ax.set_title("Fusion of two unit-variance sensors: claimed variance 0.50", fontsize=9)
    ax.legend(fontsize=7); ax.set_xlabel("fused error")
    save(fig, "correlated_errors.png")


def dataset_figs():
    s = indexer.summary()["splits"]
    cats = sorted({c for v in s.values() for c in v["categories"]}, key=lambda c: -sum(v["categories"].get(c, 0) for v in s.values()))[:12]
    fig, ax = plt.subplots(figsize=(9, 3.6)); w = .13
    for i, (k, v) in enumerate(s.items()):
        ax.bar(np.arange(len(cats)) + i * w, [v["categories"].get(c, 0) for c in cats], w, label=k, color=plt.cm.Blues(.25 + .12 * i) if v["modality"] == "rgb" else plt.cm.Oranges(.3 + .1 * (i - 3)))
    ax.set_yscale("log"); ax.set_xticks(np.arange(len(cats)) + 2.5 * w); ax.set_xticklabels(cats, rotation=30); ax.legend(fontsize=7, ncol=3); ax.set_ylabel("boxes (log)")
    save(fig, "class_distribution.png")
    fig, ax = plt.subplots(figsize=(6.5, 3))
    names = list(s); ax.bar(names, [s[n]["n_images"] for n in names], color=[STEEL if s[n]["modality"] == "rgb" else AMBER for n in names])
    ax.set_ylabel("images"); plt.xticks(rotation=25)
    for i, n in enumerate(names):
        ax.text(i, s[n]["n_images"], f"{s[n]['n_images']:,}", ha="center", va="bottom", fontsize=7)
    save(fig, "split_sizes.png")


def load_results():
    with db.session() as c:
        return db.rows(c, "SELECT r.*, e.status AS estatus FROM results r LEFT JOIN experiments e ON e.id=r.experiment_id WHERE r.verified=1")


def result_figs():
    rs = [r for r in load_results() if r["estatus"] == "completed"]
    if not rs:
        print("no completed results: skipping result figures"); return
    eid = sorted({r["experiment_id"] for r in rs})[0]
    sel = {r["title"]: r for r in rs if r["experiment_id"] == eid and r["task"].startswith("density")}
    def cv(t): return json.loads(sel[t]["curves_json"])
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.6))
    for ax, mod in zip(axs, ("thermal", "rgb")):
        ax.plot([0, 1], [0, 1], "k:", lw=1, label="ideal")
        for var, c in (("mse", AMBER), ("gaussian_nll", STEEL), ("gaussian_nll_tempscaled", GREEN)):
            t = f"{mod} · {var} · test"
            if t in sel:
                d = cv(t); ax.plot(d["interval_levels"], d["interval_observed"], "o-", ms=3, color=c, label=f"{var}  (ECE {json.loads(sel[t]['metrics_json'])['ece_reg']:.3f})")
        ax.set_title(f"{mod} — test, interval calibration", fontsize=9); ax.set_xlabel("nominal coverage"); ax.set_ylabel("observed coverage"); ax.legend(fontsize=7)
    save(fig, "interval_calibration.png")
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.6))
    for ax, mod in zip(axs, ("thermal", "rgb")):
        ax.plot([.5, 1], [.5, 1], "k:", lw=1)
        for var, c in (("mse", AMBER), ("gaussian_nll", STEEL)):
            t = f"{mod} · {var} · test"
            if t in sel:
                b = cv(t).get("reliability") or []
                if b: ax.plot([x["conf"] for x in b], [x["acc"] for x in b], "o-", ms=4, color=c, label=var)
        ax.set_title(f"{mod} — test, reliability (binary: count ≥ K)", fontsize=9); ax.set_xlabel("confidence"); ax.set_ylabel("accuracy"); ax.legend(fontsize=7)
    save(fig, "reliability.png")
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.2))
    for ax, mod in zip(axs, ("thermal", "rgb")):
        for var, c in (("mse", AMBER), ("gaussian_nll", STEEL)):
            t = f"{mod} · {var} · test"
            if t in sel:
                h = cv(t)["sigma_hist"]; ax.bar(np.array(h["edges"][:-1]), h["counts"], width=np.diff(h["edges"]), align="edge", alpha=.55, color=c, label=var)
        ax.set_title(f"{mod} — predictive σ on test frames", fontsize=9); ax.set_xlabel("σ"); ax.legend(fontsize=7)
    save(fig, "sigma_hist.png")
    fig, ax = plt.subplots(figsize=(6.5, 3))
    labs, med, p95 = [], [], []
    for t, r in sel.items():
        if t.endswith("test") and "tempscaled" not in t:
            lat = cv(t)["latency"]; labs.append(t.replace(" · test", "").replace(" · ", "\n")); med.append([lat["cpu"]["median_ms"], lat.get("mps", lat["cpu"])["median_ms"]])
    if labs:
        x = np.arange(len(labs)); ax.bar(x - .2, [m[0] for m in med], .4, label="CPU", color=STEEL); ax.bar(x + .2, [m[1] for m in med], .4, label="MPS (Apple GPU)", color=AMBER)
        ax.set_xticks(x); ax.set_xticklabels(labs, fontsize=7); ax.set_ylabel("median ms / image (batch 1)"); ax.legend(fontsize=7)
        save(fig, "latency.png")
    # fusion bars
    fr = [r for r in rs if r["experiment_id"] == eid and r["task"] == "fusion_exploratory"]
    if fr:
        rows = [(json.loads(r["config_json"]), json.loads(r["metrics_json"])) for r in fr]
        conds = sorted({c["condition"] for c, _ in rows}); methods = ["bayes_precision_weighted", "fixed_average", "trust_weighted_nonprob"]; subs = ["both", "rgb_only", "thermal_only", "none"]
        fig, axs = plt.subplots(1, len(conds), figsize=(10, 3.3), sharey=True)
        for ax, cd in zip(np.atleast_1d(axs), conds):
            for i, (m, c) in enumerate(zip(methods, (NAVY, AMBER, GREEN))):
                ys = [next((mm["nll"] for cc, mm in rows if cc["method"] == m and cc["subset"] == s and cc["condition"] == cd and cc["target"] == "mean_label"), np.nan) for s in subs]
                ax.bar(np.arange(4) + i * .27, ys, .27, label=m, color=c)
            ax.set_xticks(np.arange(4) + .27); ax.set_xticklabels(subs); ax.set_title(f"condition: {cd}  (target: mean label)", fontsize=8.5)
        np.atleast_1d(axs)[0].set_ylabel("NLL (lower = better)"); np.atleast_1d(axs)[0].legend(fontsize=6.5)
        save(fig, "fusion_nll.png")
    # training curves from log
    lp = ROOT / "artifacts" / "runs" / eid / "log.txt"
    if lp.exists():
        cur = {}
        for l in lp.read_text().splitlines():
            m = re.search(r"\[(\w+)/(\w+)\] epoch (\d+)/\d+ train_loss=(\S+) val_\w+=(\S+)", l)
            if m: cur.setdefault((m[1], m[2]), []).append((int(m[3]), float(m[4]), float(m[5])))
        fig, axs = plt.subplots(1, 2, figsize=(10, 3.2))
        for (mod, loss), v in cur.items():
            e, tl, vl = zip(*v); axs[0].plot(e, tl, label=f"{mod}/{loss}"); axs[1].plot(e, np.minimum(vl, 5), label=f"{mod}/{loss}")
        axs[0].set_title("training loss (MSE for baseline / warm-up, NLL after)", fontsize=8.5); axs[1].set_title("validation score (MSE or NLL; clipped at 5)", fontsize=8.5)
        for a in axs: a.set_xlabel("epoch")
        axs[0].legend(fontsize=6.5)
        save(fig, "training_curves.png")


if __name__ == "__main__":
    for f in (architecture, dataflow, er, lifecycle, research_arch, gaussians, monte_carlo, correlated, dataset_figs, result_figs):
        f(); print("ok", f.__name__)
