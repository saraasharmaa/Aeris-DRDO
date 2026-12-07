"""Mathematical functions checked against independently calculated reference values."""
import math

import numpy as np
import pytest
from scipy import integrate, stats

from aeris import bayes
from aeris.bayes import Observation as O


def test_two_sensor_hand_calculation():
    # tau = 1/1 + 1/0.25 = 5 ; mu = (1*1 + 3*4)/5 = 2.6 ; var = 0.2   (worked by hand)
    r = bayes.fuse([O("a", 1.0, 1.0), O("b", 3.0, 0.25)])
    assert r.defined and r.mean == pytest.approx(2.6) and r.variance == pytest.approx(0.2)
    assert r.weights["a"] == pytest.approx(0.2) and r.weights["b"] == pytest.approx(0.8)


def test_matches_numerical_posterior_by_quadrature():
    """Independent check: integrate prod_i N(x_i; theta, v_i) over theta and compare moments."""
    xs, vs = [4.0, 7.5, 5.2], [2.0, 6.0, 0.7]
    f = lambda t: np.prod([stats.norm.pdf(x, t, math.sqrt(v)) for x, v in zip(xs, vs)])  # noqa: E731
    Z = integrate.quad(f, -50, 50)[0]
    mean = integrate.quad(lambda t: t * f(t), -50, 50)[0] / Z
    var = integrate.quad(lambda t: (t - mean) ** 2 * f(t), -50, 50)[0] / Z
    r = bayes.fuse([O(f"s{i}", x, v) for i, (x, v) in enumerate(zip(xs, vs))])
    assert r.mean == pytest.approx(mean, rel=1e-6) and r.variance == pytest.approx(var, rel=1e-6)


def test_fused_variance_below_every_individual_variance():
    vs = [0.5, 2.0, 9.0]
    r = bayes.fuse([O(f"s{i}", 0.0, v) for i, v in enumerate(vs)])
    assert r.variance < min(vs) and r.variance == pytest.approx(1 / sum(1 / v for v in vs))


def test_missing_sensor_is_excluded_not_zero_filled():
    full = bayes.fuse([O("a", 10.0, 1.0), O("b", 99.0, 1.0, available=False)])
    only = bayes.fuse([O("a", 10.0, 1.0)])
    assert full.mean == only.mean == 10.0 and full.variance == only.variance == 1.0
    assert full.excluded == ["b"] and "b" not in full.weights


def test_no_observations_is_undefined_not_zero():
    r = bayes.fuse([O("a", 1.0, 1.0, available=False)])
    assert r.defined is False and r.mean is None and r.variance is None and r.precision == 0.0
    assert bayes.fuse([]).defined is False


def test_prior_only_returns_prior_and_prior_acts_as_extra_sensor():
    r = bayes.fuse([O("a", 1.0, 1.0, available=False)], prior_mean=5.0, prior_variance=4.0)
    assert r.defined and r.mean == 5.0 and r.variance == 4.0
    r2 = bayes.fuse([O("a", 1.0, 1.0)], prior_mean=5.0, prior_variance=4.0)
    assert r2.mean == pytest.approx((1 * 1 + 5 * 0.25) / 1.25) and r2.variance == pytest.approx(1 / 1.25)


@pytest.mark.parametrize("v", [0.0, -1.0, float("inf"), float("nan")])
def test_invalid_variance_rejected(v):
    with pytest.raises(ValueError):
        bayes.fuse([O("a", 1.0, v)])


def test_prior_requires_both_parameters():
    with pytest.raises(ValueError):
        bayes.fuse([O("a", 1.0, 1.0)], prior_mean=1.0)


def test_equal_variances_give_arithmetic_mean_and_halved_variance():
    r = bayes.fuse([O("a", 2.0, 3.0), O("b", 6.0, 3.0)])
    assert r.mean == pytest.approx(4.0) and r.variance == pytest.approx(1.5)


def test_vectorised_matches_scalar():
    rng = np.random.default_rng(1)
    mu, var = rng.normal(size=(50, 3)), rng.uniform(0.2, 5, size=(50, 3))
    av = rng.uniform(size=(50, 3)) > 0.3
    m, v, d = bayes.fuse_arrays(mu, var, av)
    for i in range(50):
        r = bayes.fuse([O(str(j), mu[i, j], var[i, j], bool(av[i, j])) for j in range(3)])
        assert d[i] == r.defined
        if r.defined:
            assert m[i] == pytest.approx(r.mean) and v[i] == pytest.approx(r.variance)


def test_monte_carlo_variance_matches_theory():
    out = bayes.simulate(10.0, [1.0, 4.0], [True, True], 200000, seed=3)
    assert out["empirical_variance"] == pytest.approx(0.8, rel=0.02)
    assert out["theoretical_variance"] == pytest.approx(0.8)
    assert out["empirical_mean"] == pytest.approx(10.0, abs=0.01)


def test_correlated_noise_breaks_independence_assumption():
    """Documents the main limitation: with shared noise the fused estimate is over-confident."""
    rng = np.random.default_rng(0)
    shared = rng.normal(size=200000)
    x1, x2 = shared, shared  # perfectly correlated errors
    fused = (x1 + x2) / 2
    assert fused.var() == pytest.approx(1.0, rel=0.02)  # true variance
    assert bayes.fuse([O("a", 0, 1.0), O("b", 0, 1.0)]).variance == pytest.approx(0.5)  # claimed variance
