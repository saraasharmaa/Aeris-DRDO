"""Precision-weighted Gaussian fusion (the mathematical core of AERIS).

For independent Gaussian measurements x_i ~ N(theta, v_i) of the same latent theta
with a flat prior:   tau_i = 1/v_i;  tau = sum tau_i;  mu = sum(tau_i x_i)/tau;  var = 1/tau.
With an optional Gaussian prior N(m0, v0) the prior is treated as one more precision term.
Unavailable sensors are *excluded* (never zero-filled). With no observations and no prior
the posterior is undefined (improper) -> returned explicitly as ``defined=False``.
"""
from __future__ import annotations
import math
from dataclasses import dataclass, asdict
from typing import Optional, Sequence
import numpy as np


@dataclass
class Observation:
    name: str
    mean: float
    variance: float
    available: bool = True


@dataclass
class FusionResult:
    defined: bool
    mean: Optional[float]
    variance: Optional[float]
    precision: float
    weights: dict
    used: list
    excluded: list
    note: str

    def to_dict(self) -> dict:
        return asdict(self)


def fuse(obs: Sequence[Observation], prior_mean: Optional[float] = None,
         prior_variance: Optional[float] = None) -> FusionResult:
    for o in obs:
        if o.available and not (o.variance > 0 and math.isfinite(o.variance)):
            raise ValueError(f"variance of '{o.name}' must be positive and finite, got {o.variance}")
        if o.available and not math.isfinite(o.mean):
            raise ValueError(f"mean of '{o.name}' must be finite")
    if (prior_mean is None) != (prior_variance is None):
        raise ValueError("prior_mean and prior_variance must be given together")
    if prior_variance is not None and not (prior_variance > 0 and math.isfinite(prior_variance)):
        raise ValueError("prior_variance must be positive and finite")
    used = [o for o in obs if o.available]
    excluded = [o.name for o in obs if not o.available]
    terms = [(o.name, o.mean, 1.0 / o.variance) for o in used]
    if prior_variance is not None:
        terms.append(("prior", prior_mean, 1.0 / prior_variance))
    if not terms:
        return FusionResult(False, None, None, 0.0, {}, [], excluded,
                            "No observations and no prior: the posterior is improper (zero precision). "
                            "No estimate is reported.")
    tau = sum(t for _, _, t in terms)
    mu = sum(m * t for _, m, t in terms) / tau
    weights = {n: t / tau for n, _, t in terms}
    note = "Precision-weighted fusion of independent Gaussian observations."
    if not used:
        note = "No sensor observations available: result equals the prior."
    return FusionResult(True, mu, 1.0 / tau, tau, weights, [o.name for o in used], excluded, note)


def gaussian_pdf(x: np.ndarray, mean: float, var: float) -> np.ndarray:
    return np.exp(-0.5 * (x - mean) ** 2 / var) / np.sqrt(2 * np.pi * var)


def simulate(true_value: float, variances: Sequence[float], available: Sequence[bool],
             n_trials: int, seed: int) -> dict:
    """Monte-Carlo check: draw x_i ~ N(theta, v_i), fuse, report empirical vs theoretical variance."""
    rng = np.random.default_rng(seed)
    v = np.asarray(variances, float)
    a = np.asarray(available, bool)
    x = rng.normal(true_value, np.sqrt(v), size=(n_trials, len(v)))
    out = {"n_trials": n_trials, "seed": seed}
    if not a.any():
        out.update(defined=False, note="No sensors available; no estimate.")
        return out
    tau = 1.0 / v[a]
    fused = (x[:, a] * tau).sum(1) / tau.sum()
    out.update(defined=True,
               empirical_mean=float(fused.mean()), empirical_variance=float(fused.var(ddof=1)),
               theoretical_variance=float(1.0 / tau.sum()),
               individual_empirical_variance=[float(x[:, i].var(ddof=1)) if a[i] else None for i in range(len(v))],
               individual_theoretical_variance=[float(v[i]) if a[i] else None for i in range(len(v))],
               sample_fused=fused[:200].tolist())
    return out


def fuse_arrays(means: np.ndarray, variances: np.ndarray, avail: np.ndarray,
                prior_mean: float | None = None, prior_var: float | None = None):
    """Vectorised fuse. means/variances/avail: [N, K]. Returns (mu[N], var[N], defined[N]).
    Unavailable entries are excluded, never zero-filled."""
    tau = np.where(avail, 1.0 / variances, 0.0)
    num = np.where(avail, means, 0.0) * tau
    tot, s = tau.sum(1), num.sum(1)
    if prior_var is not None:
        tot = tot + 1.0 / prior_var
        s = s + prior_mean / prior_var
    defined = tot > 0
    safe = np.where(defined, tot, 1.0)
    return np.where(defined, s / safe, np.nan), np.where(defined, 1.0 / safe, np.nan), defined
