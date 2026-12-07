# AERIS — Bayesian Multimodal Perception Research Workstation

Offline, civilian research application accompanying the proposal *Bayesian Sensor Fusion for Robust UAV Perception Under Missing Modalities*. It combines

- a **dataset manager** for FLIR ADAS v2 (indexing, integrity checks, class statistics, RGB↔thermal pairing analysis, provenance),
- a **Bayesian laboratory** (precision-weighted Gaussian fusion with missing observations — synthetic, clearly labelled),
- an **experiment runner** that trains per-modality probabilistic CNN encoders (Gaussian-NLL vs MSE baseline) on real FLIR data and evaluates NLL, calibration, accuracy/precision/recall and latency,
- an **evaluation centre**, **model registry** (with validated import of external artifacts), documentation viewer and settings.

It is **not** an operational system: no targeting, surveillance operations or aircraft control. See `docs/PROPOSAL_VS_IMPLEMENTATION.md` for exactly what was and was not implemented.

## Requirements
macOS/Linux, Python ≥ 3.11 (developed on 3.13), Node ≥ 20, ~8 GB RAM. Training uses Apple-silicon MPS / CUDA / CPU automatically. Dataset: FLIR ADAS v2 (obtain under FLIR's own terms) at `data/FLIR/` (symlink or copy) containing `images_rgb_train/ images_rgb_val/ images_thermal_train/ images_thermal_val/ video_rgb_test/ video_thermal_test/`, or set `AERIS_DATA_DIR`.

## Start (one command)
```bash
./start.sh            # creates .venv, installs deps, builds the UI if needed, serves http://127.0.0.1:8000
```
First use: open **Dataset Explorer → Index dataset** (~10 s). Then try **Bayesian Laboratory**, or launch a run in **Experiment Manager**.

## Manual setup
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
(cd frontend && npm install && npm run build)
PYTHONPATH=backend .venv/bin/python -m uvicorn aeris.api.main:app --port 8000
# dev UI with hot reload: (cd frontend && npm run dev)  -> http://localhost:5173 (proxies /api)
```

## Tests
```bash
.venv/bin/python -m pytest tests --ignore=tests/e2e     # unit + API + dataset-integrity tests
.venv/bin/python -m playwright install chromium         # once
.venv/bin/python -m pytest tests/e2e                    # browser tests (needs built frontend)
```

## Reproduce the reported experiments
```bash
.venv/bin/python scripts/new_experiment.py --name flir-gaussian-vs-mse-seed42 --epochs 12 --seed 42 --id exp-s42
```
(~35 min on an 8-core Apple-silicon laptop; seeds 42/43/44 were run.) Results appear in **Evaluation Centre**; MLflow store: `artifacts/mlflow.db` (`mlflow ui --backend-store-uri sqlite:///artifacts/mlflow.db`).

## Documentation
`ARCHITECTURE.md`, `docs/DATASET.md`, `docs/MATHEMATICS.md`, `docs/PROPOSAL_VS_IMPLEMENTATION.md`, `IMPLEMENTATION_LOG.md`, `CLAUDE.md`; full PDF: `AERIS_Complete_Technical_Documentation.pdf` (`.venv/bin/python scripts/build_pdf.py`).

## Layout
```
backend/aeris/   bayes.py  config.py  db.py  schemas.py  dataset/{indexer,thumbs}.py  experiments/{models,metrics,runner}.py  api/routes_*.py
frontend/src/    pages/ (9 pages)  components/  api.ts
scripts/         new_experiment.py  gen_dataset_doc.py  capture_screenshots.py  build_pdf.py
tests/           test_bayes.py test_metrics.py test_dataset_integrity.py test_api.py e2e/
```
