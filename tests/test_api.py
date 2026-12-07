"""API integration tests (FastAPI TestClient, isolated SQLite DB, real FLIR files)."""
import time

import pytest
from fastapi.testclient import TestClient

from aeris.api.main import app
from aeris.config import get_settings

client = TestClient(app)
real = pytest.mark.skipif(not (get_settings().data_dir / "images_rgb_train" / "coco.json").exists(), reason="FLIR dataset not present")


def test_health_and_error_envelope():
    assert client.get("/api/health").json() == {"status": "ok"}
    r = client.get("/api/dataset/images?split=nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "unknown_split"
    r = client.get("/api/nothing-here")
    assert r.status_code == 404 and "error" in r.json()


def test_experiment_validation_errors():
    r = client.post("/api/experiments", json={"name": "x", "epochs": 0})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    assert client.post("/api/experiments", json={"name": "", "epochs": 3}).status_code == 422
    assert client.post("/api/experiments", json={"name": "x", "modalities": ["rgb", "rgb"]}).status_code == 422


def test_experiment_refused_before_indexing():
    r = client.post("/api/experiments", json={"name": "early", "epochs": 1})
    assert r.status_code == 409 and r.json()["error"]["code"] == "dataset_not_indexed"
    items = client.get("/api/experiments").json()["items"]
    assert items and items[0]["status"] == "failed"
    assert client.delete(f"/api/experiments/{items[0]['id']}").status_code == 200


def test_bayes_fuse_endpoint_reference_values():
    body = {"observations": [{"name": "a", "mean": 1, "variance": 1}, {"name": "b", "mean": 3, "variance": 0.25}]}
    j = client.post("/api/bayes/fuse", json=body).json()
    assert j["result"]["mean"] == pytest.approx(2.6) and j["result"]["variance"] == pytest.approx(0.2)
    assert j["synthetic"] is True and "fused" in j["grid"]["pdfs"] and len(j["assumptions"]) >= 4


def test_bayes_fuse_no_observations_and_invalid():
    j = client.post("/api/bayes/fuse", json={"observations": [{"name": "a", "mean": 1, "variance": 1, "available": False}]}).json()
    assert j["result"]["defined"] is False and j["result"]["mean"] is None and j["grid"]["pdfs"] == {}
    assert client.post("/api/bayes/fuse", json={"observations": [{"name": "a", "mean": 1, "variance": -1}]}).status_code == 422


def test_bayes_simulate():
    j = client.post("/api/bayes/simulate", json={"true_value": 5, "variances": [1, 4], "available": [True, True], "n_trials": 50000}).json()
    assert j["theoretical_variance"] == pytest.approx(0.8) and j["empirical_variance"] == pytest.approx(0.8, rel=0.05)
    assert client.post("/api/bayes/simulate", json={"variances": [1], "available": [True, False]}).status_code == 422


@real
def test_dataset_index_and_browse():
    assert client.get("/api/dataset/summary").json()["indexed"] is False
    assert client.post("/api/dataset/reindex").status_code == 202
    for _ in range(120):
        if client.get("/api/dataset/job").json()["state"] in ("done", "failed"):
            break
        time.sleep(1)
    assert client.get("/api/dataset/job").json()["state"] == "done"
    s = client.get("/api/dataset/summary").json()
    assert s["indexed"] and set(s["splits"]) == {"rgb_train", "rgb_val", "rgb_test", "thermal_train", "thermal_val", "thermal_test"}
    assert s["splits"]["thermal_train"]["n_images"] == 10742 and s["splits"]["rgb_train"]["n_annotations"] == 169174
    assert s["pairing"]["video_id_overlap"]["train"]["shared_video_ids"] == 0
    r = client.get("/api/dataset/images?split=thermal_val&category=person&page_size=5").json()
    assert r["total"] > 0 and len(r["items"]) == 5
    r2 = client.get("/api/dataset/images?split=thermal_val&q=zzzzzz").json()
    assert r2["total"] == 0 and r2["items"] == []
    iid = r["items"][0]["image_id"]
    d = client.get(f"/api/dataset/images/thermal_val/{iid}").json()
    assert d["has_raw_tiff"] and len(d["annotations"]) == d["n_annotations"]
    img = client.get(f"/api/dataset/image-file/thermal_val/{iid}?boxes=true&cmap=inferno&width=400")
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg" and img.content[:2] == b"\xff\xd8"
    assert client.get(f"/api/dataset/image-file/thermal_val/{iid}?raw=true").status_code == 200
    assert client.get(f"/api/dataset/image-file/thermal_val/999999").status_code == 404
    rid = client.get("/api/dataset/images?split=rgb_val&page_size=1").json()["items"][0]["image_id"]
    assert client.get(f"/api/dataset/image-file/rgb_val/{rid}?raw=true").json()["error"]["code"] == "raw_not_available"
    st = client.get(f"/api/sensors/stats/thermal_val/{iid}?raw=true").json()
    assert st["dtype"] == "uint16" and sum(st["hist"]["counts"]) == st["shape"][0] * st["shape"][1]
    assert client.get("/api/sensors/test-pairs").json()["pairs"]
    ov = client.get("/api/overview").json()
    assert ov["dataset"]["indexed"] and ov["dataset"]["integrity_ok"] is False  # 1 stray file in rgb_train is a real finding


def test_import_artifact_flow_and_provenance():
    bad = {"title": "t", "model_name": "m", "model_version": "1", "dataset": "d", "dataset_split": "s", "task": "t", "metrics": {"acc": 0.5}}
    assert client.post("/api/results/import", json=bad).status_code == 422  # source mandatory
    good = {**bad, "source": "unit-test fixture, not real", "metrics": {"nll": 1.5, "ece": 0.04}, "calibration_bins": [{"conf": 0.6, "acc": 0.5, "count": 10}]}
    j = client.post("/api/results/import", json=good).json()
    assert j["verified"] is False
    res = client.get(f"/api/results/{j['id']}").json()
    assert res["verified"] is False and res["source"].startswith("imported:") and res["curves"]["reliability"]
    assert any(m["source"].startswith("imported:") for m in client.get("/api/models").json()["items"])
    assert not client.get("/api/results/aggregate").json()["items"]  # imported never enters verified aggregates
    assert client.delete(f"/api/results/{j['id']}").status_code == 200
    assert client.get(f"/api/results/{j['id']}").status_code == 404


def test_settings_validation():
    r = client.put("/api/settings", json={"data_dir": "/definitely/not/here"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_data_dir"
    assert client.put("/api/settings", json={"thumb_size": 77}).status_code == 422
    assert client.get("/api/settings").json()["system"]["torch"]


def test_docs_endpoints():
    items = client.get("/api/docs").json()["items"]
    assert {"readme", "architecture"} <= {i["id"] for i in items}
    assert client.get("/api/docs/unknown").status_code == 404
    assert "Problem Statement" in client.get("/api/docs/methodology").json()["markdown"]


def test_research_status_marks_unexecuted_experiments():
    items = {i["id"]: i for i in client.get("/api/research-status").json()["items"]}
    assert items["RQ2"]["status"] == "not_executed" and items["RQ4"]["status"] == "not_executed"
