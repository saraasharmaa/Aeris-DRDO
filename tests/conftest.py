import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
# Isolated state for every test session: never touches the user's real experiment DB.
_tmp = tempfile.mkdtemp(prefix="aeris_test_")
os.environ["AERIS_ARTIFACTS_DIR"] = _tmp
os.environ["AERIS_DB"] = str(Path(_tmp) / "test.sqlite")
os.environ["AERIS_MLFLOW_URI"] = f"sqlite:///{_tmp}/mlflow.db"
