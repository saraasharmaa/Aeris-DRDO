# AERIS architecture

```
┌────────────── Browser (React + TS + Tailwind + Plotly) ───────────────┐
│ Overview · Dataset · Sensors · Bayes Lab · Experiments · Registry ·   │
│ Evaluation · Docs · Settings          src/api.ts (typed fetch client) │
└───────────────▲───────────────────────────────────────────────────────┘
                │ JSON over HTTP  /api/*   (static UI served by same process)
┌───────────────┴───────────── FastAPI (backend/aeris/api) ─────────────┐
│ routes_system  routes_dataset  routes_bayes  routes_experiments       │
│ routes_results routes_docs     ApiError envelope · request logging    │
└──┬───────────────┬─────────────────┬──────────────────┬───────────────┘
   │               │                 │ spawn            │ read
┌──▼──────┐  ┌──────▼───────┐  ┌──────▼───────────┐  ┌───▼────────────┐
│ bayes.py│  │ dataset/     │  │ experiments/     │  │ docs/*.md, PDF │
│ (math)  │  │ indexer,     │  │ runner (subproc) │  └────────────────┘
└─────────┘  │ thumbs       │  │ models, metrics  │
             └──────┬───────┘  └───────┬──────────┘
                    │ read-only        │ writes
             ┌──────▼───────┐   ┌──────▼──────────────┐   ┌──────────┐
             │ FLIR files   │   │ SQLite aeris.sqlite │   │ MLflow   │
             │ data/FLIR    │   │ + artifacts/runs/*  │   │ sqlite   │
             └──────────────┘   └─────────────────────┘   └──────────┘
```

## Data flow
1. **Index**: `indexer.index_all` reads each `coco.json` and image header → tables `images`, `annotations`, `dataset_index` (stats JSON incl. integrity + pairing probe).
2. **Browse / sensors**: the API reads rows from SQLite and decodes raw JPEG/TIFF on demand (OpenCV), overlaying boxes / colormaps / synthetic degradation on a copy.
3. **Experiment**: `POST /experiments` validates `ExperimentConfig`, inserts a row, spawns the runner. The runner builds cached thumbnails (`artifacts/cache/*.npz`), trains, evaluates, then writes `models` and `results` rows, `.pt` weights, `log.txt` and an MLflow run.
4. **Evaluation**: pages query `results` (flat metrics + curves JSON); aggregation across seeds is computed server-side.

## Database (SQLite)
`experiments(id, name, status, config_json, created_at, started_at, finished_at, error, mlflow_run_id, log_path, device, duration_s)` ·
`models(id, experiment_id→experiments, name, version, modality, loss, architecture, params, artifact_path, source, created_at, notes)` ·
`results(id, experiment_id, model_id, title, source, verified, dataset_split, task, created_at, metrics_json, curves_json, config_json, model_version, provenance)` ·
`images(split, image_id, file_name, width, height, video_id, hours, scene, weather, n_annotations, n_density, ok)` · `annotations(split, image_id, category, x, y, w, h, occluded)` · `dataset_index(split, stats_json, indexed_at)` · `settings(key, value)`.

## Experiment lifecycle
`queued → running → completed | failed | interrupted`. On server start, rows stuck in *running/queued* with no log activity for 10 min become *interrupted* (`recover_stale`). Deleting is refused while active.

## Why these decisions
- **One process, one port**: simplest reproducible start for an academic demo.
- **SQLite over Postgres**: zero-ops, file-based, adequate for ~10⁵ rows; `images`/`annotations` tables make search/filter real queries.
- **Subprocess runner**: training would block the event loop and a crash must not take the API down.
- **Math in Python only**: single source of truth, testable against SciPy; UI sends parameters and renders curves.
- **Verified vs imported results**: a `verified` flag + `source` column enforce the "never present unverified numbers as AERIS results" rule at the schema level.
