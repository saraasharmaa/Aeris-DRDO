import numpy as np
from fastapi import APIRouter

from .. import bayes
from ..schemas import FuseRequest, SimulateRequest

router = APIRouter(tags=["bayes"])

ASSUMPTIONS = [
    "Each observation x_i is a noisy measurement of the same scalar latent theta: x_i ~ N(theta, v_i).",
    "Observations are conditionally independent given theta (no shared noise). Violations make the fused variance overconfident.",
    "Each stated variance v_i is correct (the sensor is calibrated). Wrong variances give a wrong weighting.",
    "The prior over theta is flat unless one is supplied; with no prior and no observations the posterior is improper.",
    "Unavailable sensors are excluded from the product of likelihoods - they are not replaced by zero.",
]


@router.post("/bayes/fuse")
def fuse(req: FuseRequest):
    obs = [bayes.Observation(o.name, o.mean, o.variance, o.available) for o in req.observations]
    try:
        res = bayes.fuse(obs, req.prior_mean, req.prior_variance)
    except ValueError as e:
        from .main import ApiError
        raise ApiError(422, "invalid_observation", str(e))
    lo = hi = None
    cands = [(o.mean, o.variance) for o in obs if o.available]
    if req.prior_mean is not None:
        cands.append((req.prior_mean, req.prior_variance))
    if cands:
        lo = min(m - 4 * np.sqrt(v) for m, v in cands); hi = max(m + 4 * np.sqrt(v) for m, v in cands)
        x = np.linspace(lo, hi, 400)
        curves = {o.name: bayes.gaussian_pdf(x, o.mean, o.variance).tolist() for o in obs if o.available}
        if req.prior_mean is not None:
            curves["prior"] = bayes.gaussian_pdf(x, req.prior_mean, req.prior_variance).tolist()
        if res.defined:
            curves["fused"] = bayes.gaussian_pdf(x, res.mean, res.variance).tolist()
        grid = {"x": x.tolist(), "pdfs": curves}
    else:
        grid = {"x": [], "pdfs": {}}
    return {"result": res.to_dict(), "grid": grid, "assumptions": ASSUMPTIONS, "synthetic": True}


@router.post("/bayes/simulate")
def simulate(req: SimulateRequest):
    out = bayes.simulate(req.true_value, req.variances, req.available, req.n_trials, req.seed)
    out["synthetic"] = True
    return out
