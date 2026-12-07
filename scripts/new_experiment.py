"""Create an experiment row from CLI args and (optionally) run it synchronously."""
import argparse, sys, time, uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from aeris import db
from aeris.schemas import ExperimentConfig

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True); ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--seed", type=int, default=42); ap.add_argument("--max-train", type=int, default=None)
    ap.add_argument("--id", default=None); ap.add_argument("--no-run", action="store_true")
    a = ap.parse_args()
    db.init_db()
    cfg = ExperimentConfig(name=a.name, epochs=a.epochs, seed=a.seed, max_train=a.max_train)
    eid = a.id or uuid.uuid4().hex[:10]
    with db.session() as c:
        c.execute("INSERT INTO experiments(id,name,status,config_json,created_at) VALUES (?,?,?,?,?)",
                  (eid, a.name, "queued", cfg.model_dump_json(), time.strftime("%Y-%m-%dT%H:%M:%S")))
    print(eid)
    if not a.no_run:
        from aeris.experiments.runner import run
        from aeris.logging_setup import setup_logging
        setup_logging("WARNING"); run(eid)



if __name__ == "__main__":
    main()
