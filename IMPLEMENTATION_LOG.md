# Implementation log

Chronological; failures and fixes are recorded, not hidden. Times are local (IST), 2026-12-07.

| # | Step | Outcome |
|---|---|---|
| 1 | Inspected environment: macOS arm64, 8 cores, 8 GB RAM, Python 3.13.9, Node 20.20, no GPU (Apple MPS available), no torch preinstalled | `.venv` created, deps installed (torch 2.15, FastAPI 0.165, MLflow 3.18, …) |
| 2 | Inspected FLIR copy (12 GB): 6 split dirs, COCO `coco.json`, JPEG + 16-bit thermal TIFF | RGB 1224–2048 px, thermal 640×512; **no shared video ids between RGB and thermal train/val** |
| 3 | Read methodology docx | Mapped to `docs/PROPOSAL_VS_IMPLEMENTATION.md` |
| 4 | Pairing probe on test videos | 8 RGB↔8 thermal videos match exactly by (first frame, last frame, length); per-frame count correlation weak/variable → pairing is *index-level, unverified alignment* |
| 5 | Implemented `bayes.py`, `db.py`, `config.py`, indexer | Indexing all six splits takes ≈10 s. **Finding:** one JPEG in `images_rgb_train/data` is not referenced by coco.json (`files_on_disk_not_in_coco`); all other checks clean |
| 6 | Experiment runner smoke test (600 images, 2 epochs) | **Bug:** command hung >10 min — a stray `cat > file` in my shell snippet waited on stdin. Fixed by removing it |
| 7 | Smoke test rerun | **Bug:** `BrokenProcessPool` — `scripts/new_experiment.py` had top-level code and macOS `spawn` re-imported it in worker processes. Fixed with `main()` guard |
| 8 | Smoke test pass; early observation that fusing two *correlated* encoders with Bayes rule is over-confident (NLL worse than averaging) | Kept as a real finding; documented as limitation of the independence assumption; smoke results deleted from DB |
| 9 | Launched real runs: seeds 42/43/44, 12 epochs, full train splits | Observed val-metric instability around the LR peak (OneCycle + BatchNorm + mixed degraded batches); best-epoch selection on validation guards against it |
| 10 | FastAPI backend (6 routers), React UI (9 pages) | `npm run build` passes `tsc` strict |
| 11 | Backend tests: 49 tests (math vs SciPy quadrature, metrics vs SciPy, indexer defect detection on synthetic split, real-data integrity, API integration) | **Test bug:** expected orphan annotation counted in category stats; indexer deliberately excludes it → test corrected |
| 12 | Playwright e2e (12 tests) | **Bug found by e2e:** the SPA route `/docs` was shadowed by FastAPI’s built-in Swagger UI at `/docs`. Fixed by moving OpenAPI UI to `/api/swagger` (first attempt `/api/docs` collided with the docs-list endpoint; caught by the same tests). Two test-locator ambiguities fixed in the tests (not the app) |
