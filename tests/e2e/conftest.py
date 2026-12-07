import os
import socket
import subprocess
import sys
import time
import tempfile
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[2]
PORT = 8765


@pytest.fixture(scope="session")
def server():
    if not (ROOT / "frontend" / "dist" / "index.html").exists():
        pytest.skip("frontend not built (cd frontend && npm run build)")
    tmp = tempfile.mkdtemp(prefix="aeris_e2e_")
    env = {**os.environ, "AERIS_ARTIFACTS_DIR": tmp, "AERIS_DB": f"{tmp}/e2e.sqlite", "PYTHONPATH": str(ROOT / "backend"), "AERIS_MLFLOW_URI": f"sqlite:///{tmp}/m.db"}
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "aeris.api.main:app", "--port", str(PORT), "--log-level", "warning"], cwd=ROOT, env=env)
    base = f"http://127.0.0.1:{PORT}"
    for _ in range(60):
        try:
            if httpx.get(base + "/api/health").status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.5)
    httpx.post(base + "/api/dataset/reindex")
    for _ in range(120):
        if httpx.get(base + "/api/dataset/job").json()["state"] == "done":
            break
        time.sleep(1)
    yield base
    p.terminate()
    p.wait(10)
