# Mathematical foundations

## Precision-weighted Gaussian fusion
Latent scalar θ. Sensor *i* reports x_i with Gaussian noise: x_i | θ ~ N(θ, v_i), i = 1…n, **conditionally independent**. With a flat prior the posterior is Gaussian:

τ_i = 1 / v_i,  τ = Σ τ_i,  μ = (Σ τ_i x_i) / τ,  σ² = 1 / τ.

Derivation: log p(θ | x) = −½ Σ (x_i − θ)² / v_i + const = −½ τ θ² + θ Σ τ_i x_i + const, which is the log-density of N(μ, 1/τ).

**Properties implemented and tested:** σ² < min v_i; weights w_i = τ_i / τ sum to 1; equal variances give the arithmetic mean and variance v/n.

**Optional prior** N(m₀, v₀) is one more precision term (τ₀ = 1/v₀, "observation" m₀).

**Missing sensors.** An unavailable sensor contributes no likelihood factor: it is *excluded* from the sums (never replaced by 0, which would be an observation "x = 0 with variance v"). If no sensor is available and no prior is given, τ = 0, the posterior is improper and AERIS reports *undefined* instead of a number.

**Worked example.** x₁=1, v₁=1; x₂=3, v₂=0.25 → τ = 1 + 4 = 5, μ = (1·1 + 3·4)/5 = 2.6, σ² = 0.2 (asserted in `tests/test_bayes.py`).

## Gaussian negative log-likelihood (training objective)
For a network outputting (μ_θ(x), log σ²_θ(x)): L = ½ [ log σ² + (y − μ)² / σ² ] (+ ½ log 2π). Minimising it encourages the predicted variance to track the actual error; predicted σ² is *aleatoric* uncertainty under a Gaussian error model. A 2-epoch MSE warm-up avoids early variance collapse; the best epoch is chosen by validation NLL.

## Calibration metrics
- **Regression calibration / interval ECE:** for nominal levels p ∈ {0.05,…,0.95}, observed coverage of the central p-interval μ ± z_{(1+p)/2} σ; ECE_reg = mean |observed − p|.
- **Derived binary task:** P(count ≥ K) = 1 − Φ((t − μ)/σ) with t between log(1+K−1) and log(1+K). Accuracy, precision, recall at 0.5; **ECE** with 10 equal-width confidence bins; Brier score.
- **NLL** reported on the held-out split. **Spearman ρ(σ, |error|)** measures whether larger σ really flags larger errors.
- **Temperature (variance) scaling:** σ²' = s σ² with s = mean((y−μ)²/σ²) fitted on validation (closed-form minimiser of NLL for a scalar s).

## Assumptions and limitations
1. Independence of sensor errors given θ (violated when both modalities see the same scene and share failure modes → fused variance over-confident; demonstrated in `test_correlated_noise_breaks_independence_assumption`).
2. Each branch is calibrated; encoders trained on different (unpaired) data are only approximately so.
3. Both modalities estimate the **same** scalar. For FLIR the two cameras have different fields of view, so their image-level counts are not exactly the same quantity.
4. Gaussian (symmetric, unbounded) noise on a log-count target is a modelling convenience.
