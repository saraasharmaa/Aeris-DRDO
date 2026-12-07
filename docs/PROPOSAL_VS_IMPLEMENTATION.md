# Proposal versus implementation

| Proposal element | Status in AERIS | Notes |
|---|---|---|
| Per-sensor encoders outputting mean + variance, NLL objective | **Implemented** | `ProbEncoder` (4-block CNN, from scratch; no ResNet/pretrained weights) trained with Gaussian NLL |
| Precision-weighted Bayesian fusion for any subset of sensors | **Implemented** | `bayes.fuse`, `bayes.fuse_arrays`; missing sensors excluded; empty set → undefined |
| Baselines: fixed-weight average, non-probabilistic trust-weighted | **Implemented** (exploratory) | `runner.run_fusion` |
| Task = detection / localisation of persons and vehicles | **Substituted** | Image-level density regression `log(1+count)` + derived binary task; no detector trained |
| Training on **paired** RGB+thermal data (FLIR / KAIST) | **Not possible with this copy** | FLIR ADAS v2 train/val splits share no recordings; KAIST not used (brief: FLIR only) |
| Random modality-dropout training (RQ2) | **Not executed** | needs paired training data and a joint model |
| Synthetic fog / noise / low contrast | **Implemented** | random augmentation during training; fixed fog on RGB at evaluation |
| Evaluation under all missing-modality combinations | **Exploratory only** | both / RGB-only / thermal-only / none on frame-index-matched test videos |
| Calibration (ECE) and NLL | **Implemented** | regression interval ECE, binary ECE, NLL, Brier |
| Latency on embedded hardware (RQ4) | **Not executed** | batch-1 forward latency on the development laptop (CPU and MPS) only |
| Fixed model, no online learning | **Implemented** | weights frozen after training; inference only |
| Operator display / aircraft interfacing | **Out of scope** | not implemented by design |
