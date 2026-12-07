import numpy as np
import pytest
from scipy import stats

from aeris.experiments import metrics as M


def test_gaussian_nll_matches_scipy_logpdf():
    rng = np.random.default_rng(0)
    y, mu, var = rng.normal(size=100), rng.normal(size=100), rng.uniform(0.3, 2, 100)
    ref = -stats.norm.logpdf(y, mu, np.sqrt(var)).mean()
    assert M.gaussian_nll(y, mu, var) == pytest.approx(ref)


def test_interval_calibration_of_a_calibrated_model_is_small():
    rng = np.random.default_rng(1)
    var = rng.uniform(0.5, 2, 50000)
    y = rng.normal(0, np.sqrt(var))
    _, _, ece = M.interval_calibration(y, np.zeros_like(y), var)
    assert ece < 0.01


def test_interval_calibration_detects_overconfidence():
    rng = np.random.default_rng(2)
    y = rng.normal(0, 1, 50000)
    _, obs, ece = M.interval_calibration(y, np.zeros_like(y), np.full_like(y, 0.25))  # claims sigma .5, true 1
    assert ece > 0.15 and np.all(obs < np.linspace(0.05, 0.95, 19) + 1e-9)


def test_binary_metrics_hand_example():
    y = np.array([1, 1, 1, 0, 0, 0, 0, 1])
    p = np.array([0.9, 0.8, 0.4, 0.1, 0.2, 0.6, 0.3, 0.7])
    m, _ = M.binary_metrics(y, p)
    # pred = 1 1 0 0 0 1 0 1 -> tp=3 fp=1 fn=1 tn=3
    assert (m["tp"], m["fp"], m["fn"], m["tn"]) == (3, 1, 1, 3)
    assert m["accuracy"] == 0.75 and m["precision"] == 0.75 and m["recall"] == 0.75
    assert m["brier"] == pytest.approx(np.mean((p - y) ** 2))


def test_binary_ece_zero_for_perfect_calibration_single_bin():
    p = np.full(1000, 0.8)
    y = np.array([1] * 800 + [0] * 200)
    m, _ = M.binary_metrics(y, p)
    assert m["ece"] == pytest.approx(0.0, abs=1e-9)


def test_regression_metrics_keys_and_thresholded_task():
    rng = np.random.default_rng(3)
    y = rng.uniform(0, 3, 500); mu = y + rng.normal(0, 0.3, 500)
    m, cv = M.regression_metrics(y, mu, np.full(500, 0.09), thr=1.5)
    for k in ("rmse", "mae", "nll", "ece_reg", "cls_accuracy", "cls_ece", "spearman_sigma_abs_err"):
        assert k in m
    assert m["rmse"] == pytest.approx(0.3, abs=0.03) and "reliability" in cv
