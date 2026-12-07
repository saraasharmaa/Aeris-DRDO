"""Evaluation metrics for Gaussian predictive distributions (regression) and the derived binary task."""
from __future__ import annotations
import numpy as np
from scipy import stats

LOG2PI = np.log(2 * np.pi)


def gaussian_nll(y, mu, var) -> float:
    var = np.asarray(var, float)
    return float(np.mean(0.5 * (LOG2PI + np.log(var) + (y - mu) ** 2 / var)))


def interval_calibration(y, mu, var, levels=None):
    """Regression calibration (Kuleshov et al. 2018 style): observed coverage of central p-intervals."""
    levels = np.linspace(0.05, 0.95, 19) if levels is None else np.asarray(levels)
    sd = np.sqrt(var)
    obs = np.array([np.mean(np.abs(y - mu) <= stats.norm.ppf(0.5 + p / 2) * sd) for p in levels])
    return levels, obs, float(np.mean(np.abs(obs - levels)))


def binary_metrics(y_true: np.ndarray, p: np.ndarray, n_bins: int = 10) -> dict:
    y_true = y_true.astype(int)
    pred = (p >= 0.5).astype(int)
    tp = int(((pred == 1) & (y_true == 1)).sum()); fp = int(((pred == 1) & (y_true == 0)).sum())
    fn = int(((pred == 0) & (y_true == 1)).sum()); tn = int(((pred == 0) & (y_true == 0)).sum())
    prec = tp / (tp + fp) if tp + fp else float("nan")
    rec = tp / (tp + fn) if tp + fn else float("nan")
    f1 = 2 * prec * rec / (prec + rec) if tp and prec == prec and rec == rec else float("nan")
    # ECE (top-label confidence, equal-width bins)
    conf = np.maximum(p, 1 - p)
    correct = (pred == y_true).astype(float)
    edges = np.linspace(0.5, 1.0, n_bins + 1)
    ece, bins = 0.0, []
    for i in range(n_bins):
        m = (conf > edges[i]) & (conf <= edges[i + 1]) if i else (conf >= edges[i]) & (conf <= edges[i + 1])
        if m.any():
            ece += m.mean() * abs(correct[m].mean() - conf[m].mean())
            bins.append({"conf": float(conf[m].mean()), "acc": float(correct[m].mean()), "count": int(m.sum())})
    eps = 1e-7
    pc = np.clip(p, eps, 1 - eps)
    return {"accuracy": float((pred == y_true).mean()), "precision": prec, "recall": rec, "f1": f1,
            "ece": float(ece), "brier": float(np.mean((p - y_true) ** 2)),
            "bce_nll": float(-np.mean(y_true * np.log(pc) + (1 - y_true) * np.log(1 - pc))),
            "tp": tp, "fp": fp, "fn": fn, "tn": tn, "positive_rate": float(y_true.mean())}, bins


def regression_metrics(y, mu, var, thr: float | None = None) -> tuple[dict, dict]:
    y, mu, var = map(np.asarray, (y, mu, var))
    levels, obs, ece_reg = interval_calibration(y, mu, var)
    sd = np.sqrt(var)
    err = np.abs(y - mu)
    rho = float(stats.spearmanr(sd, err)[0]) if sd.std() > 1e-12 else float("nan")
    m = {"n": int(len(y)), "rmse": float(np.sqrt(np.mean((y - mu) ** 2))), "mae": float(err.mean()),
         "nll": gaussian_nll(y, mu, var), "ece_reg": ece_reg, "mean_sigma": float(sd.mean()),
         "spearman_sigma_abs_err": rho}
    hist, edges = np.histogram(sd, bins=30)
    rng = np.random.default_rng(0)
    idx = rng.choice(len(y), min(400, len(y)), replace=False)
    curves = {"interval_levels": levels.tolist(), "interval_observed": obs.tolist(),
              "sigma_hist": {"counts": hist.tolist(), "edges": edges.tolist()},
              "scatter": {"y": y[idx].tolist(), "mu": mu[idx].tolist(), "sigma": sd[idx].tolist()}}
    if thr is not None:
        p = 1 - stats.norm.cdf((thr - mu) / sd)
        b, bins = binary_metrics((y > thr).astype(int), p)
        m.update({f"cls_{k}": v for k, v in b.items()})
        curves["reliability"] = bins
    return m, curves
