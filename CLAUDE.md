# CLAUDE.md — AERIS project rules

## What this project is
AERIS is an **offline, civilian** multimodal-perception *research workstation*: a Bayesian (precision-weighted Gaussian) fusion laboratory, a FLIR ADAS dataset manager, an experiment runner (probabilistic RGB/thermal encoders) and an evaluation centre. It implements the ideas of `docs/Problem_Statement_and_Methodology-2.docx` and states precisely where the implementation departs from the proposal (`docs/PROPOSAL_VS_IMPLEMENTATION.md`).

**Out of scope, never implement:** operational military surveillance, targeting, aircraft control, live deployment.

## Requirements (from the brief)
- Stack: Python, PyTorch, NumPy, Pandas, OpenCV, SciPy, scikit-learn, FastAPI, React + TypeScript + Tailwind, Plotly, SQLite, MLflow, Pytest, Playwright, ReportLab.
- FLIR ADAS is the only external dataset. Raw dataset files are **read-only**.
- Nine UI pages; every control must call a real backend function; no fabricated API responses.
- **Scientific honesty:** report metrics only if computed by an AERIS run (`verified=1`) or imported with an explicit `source` (`verified=0`, labelled). Never invent a target accuracy. Synthetic Bayesian-lab output is never shown as model performance. Unexecuted experiments are labelled *not executed*.
- Deliverables: README, CLAUDE.md, ARCHITECTURE.md, IMPLEMENTATION_LOG.md, dataset docs, tests, `AERIS_Complete_Technical_Documentation.pdf`.

## Architecture decisions (short; rationale in ARCHITECTURE.md)
1. Single FastAPI process serves `/api/*` and the built React app → one start command (`./start.sh`).
2. SQLite (stdlib `sqlite3`) is the system of record (index, experiments, models, results, settings); MLflow (sqlite backend) is a secondary tracking log.
3. Training runs as a **subprocess** (`python -m aeris.experiments.runner <id>`) so the API stays responsive; the runner reads its config from SQLite.
4. Math lives in `backend/aeris/bayes.py` only; the frontend never re-implements it.
5. Task for the empirical experiments: heteroscedastic regression of `y = log(1+count)` of annotated road users per image (person, bike, car, motor, bus, truck, other vehicle) + derived binary task `count ≥ K`. Chosen because FLIR has boxes, not a per-image label, and a full detector is beyond the hardware/time budget; the choice is documented, not hidden.
6. Selection on validation only; test (video) split is evaluated once per model.

## Coding standards
- Python 3.13, type hints on public functions, pydantic schemas for every API input; `ApiError` envelope `{error:{code,message,details}}` for all failures.
- Structured JSON logging via `logging_setup.py` (never `print` in library code).
- Config only through `config.py` (env-overridable); no hard-coded paths.
- Frontend: strict TypeScript, no `any` except the single Plotly factory cast; shared types in `src/api.ts`; every async view has loading, empty and error states.
- Tests: math is verified against independent references (hand calculations, SciPy quadrature); API tests use an isolated temp DB; e2e tests use Playwright against a real server.
- Failures are never swallowed: a failed command/test is recorded in IMPLEMENTATION_LOG.md with its fix.

## Commands
`./start.sh` · `.venv/bin/python -m pytest tests --ignore=tests/e2e` · `.venv/bin/python -m pytest tests/e2e` · `.venv/bin/python scripts/new_experiment.py --name X` · `.venv/bin/python scripts/build_pdf.py`
