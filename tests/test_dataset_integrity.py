"""Dataset checks: synthetic fixtures for the indexer logic + the real FLIR copy (skipped if absent)."""
import json
import re
from pathlib import Path

import cv2
import numpy as np
import pytest

from aeris import db
from aeris.config import SPLITS, get_settings
from aeris.dataset import indexer

REAL = get_settings().data_dir


@pytest.fixture()
def tiny(tmp_path, monkeypatch):
    """A 5-image synthetic split: 1 fine, 1 missing, 1 corrupt, 1 wrong size, plus an orphan file and bad boxes."""
    st = get_settings()
    root = tmp_path / "images_thermal_train"
    (root / "data").mkdir(parents=True)
    for n in (0, 3):
        cv2.imwrite(str(root / "data" / f"f{n}.jpg"), np.random.default_rng(n).integers(0, 255, (32, 40), np.uint8))
    (root / "data" / "f2.jpg").write_bytes(b"not a jpeg")
    cv2.imwrite(str(root / "data" / "f4.jpg"), np.zeros((20, 20), np.uint8))
    cv2.imwrite(str(root / "data" / "orphan.jpg"), np.zeros((8, 8), np.uint8))
    coco = {"categories": [{"id": 1, "name": "person"}, {"id": 3, "name": "car"}],
            "images": [{"id": i, "file_name": f"data/f{i}.jpg", "width": 40, "height": 32, "extra_info": {"video_id": "v"}} for i in (0, 1, 2, 4)],
            "annotations": [{"id": 1, "image_id": 0, "category_id": 1, "bbox": [1, 1, 10, 10], "extra_info": {}},
                            {"id": 2, "image_id": 0, "category_id": 3, "bbox": [30, 20, 30, 30], "extra_info": {}},
                            {"id": 3, "image_id": 0, "category_id": 3, "bbox": [5, 5, 0, 4], "extra_info": {}},
                            {"id": 4, "image_id": 99, "category_id": 1, "bbox": [1, 1, 2, 2], "extra_info": {}}]}
    (root / "coco.json").write_text(json.dumps(coco))
    monkeypatch.setattr(st, "data_dir", tmp_path)
    db.init_db()
    return "thermal_train"


def test_indexer_detects_each_defect(tiny):
    s = indexer.index_split(tiny)
    c = s["integrity"]["counts"]
    assert c["missing_file"] == 1 and c["corrupt_file"] == 1 and c["size_mismatch"] == 1
    assert c["degenerate_bbox"] == 1 and c["bbox_out_of_bounds"] == 1 and c["orphan_annotation"] == 1
    assert c["files_on_disk_not_in_coco"] >= 1 and s["integrity"]["ok"] is False
    assert s["n_images"] == 4 and s["n_annotations"] == 4 and s["categories"] == {"car": 2, "person": 1}  # orphan annotation excluded


def test_raw_files_are_never_modified(tiny, tmp_path):
    before = {p: p.stat().st_mtime_ns for p in tmp_path.rglob("*.jpg")}
    indexer.index_split(tiny, deep=True)
    assert before == {p: p.stat().st_mtime_ns for p in tmp_path.rglob("*.jpg")}


def test_load_coco_missing_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "data_dir", tmp_path)
    with pytest.raises(FileNotFoundError):
        indexer.load_coco("rgb_train")


real = pytest.mark.skipif(not (REAL / "images_rgb_train" / "coco.json").exists(), reason="FLIR dataset not present")


@real
@pytest.mark.parametrize("split", list(SPLITS))
def test_real_split_matches_published_annotation_counts(split):
    d = REAL / SPLITS[split]["dir"]
    coco = json.loads((d / "coco.json").read_text())
    txt = next(p for p in d.glob("*annotation_counts.txt")).read_text()
    pub = {m[0].strip(): int(m[1].replace(",", "")) for m in re.findall(r"\|\s*([a-z ]+?)\s*\|\s*([\d,]+)\s*\|", txt)}
    names = {c["id"]: c["name"] for c in coco["categories"]}
    mine: dict = {}
    for a in coco["annotations"]:
        mine[names[a["category_id"]]] = mine.get(names[a["category_id"]], 0) + 1
    assert mine == pub


@real
@pytest.mark.parametrize("split", list(SPLITS))
def test_real_split_files_exist_and_sizes_match(split):
    d = REAL / SPLITS[split]["dir"]
    coco = json.loads((d / "coco.json").read_text())
    rng = np.random.default_rng(0)
    for im in rng.choice(coco["images"], 40, replace=False):
        a = cv2.imread(str(d / im["file_name"]))
        assert a is not None and a.shape[:2] == (im["height"], im["width"])
    assert all((d / im["file_name"]).exists() for im in coco["images"])


@real
def test_real_thermal_has_16bit_raw_tiff():
    d = REAL / "images_thermal_val"
    f = next((d / "analyticsData").glob("*.tiff"))
    assert cv2.imread(str(f), cv2.IMREAD_UNCHANGED).dtype == np.uint16


@real
def test_real_rgb_thermal_train_val_share_no_video_ids():
    ids = {s: {i["extra_info"]["video_id"] for i in json.loads((REAL / SPLITS[s]["dir"] / "coco.json").read_text())["images"]} for s in SPLITS}
    assert not ids["rgb_train"] & ids["thermal_train"] and not ids["rgb_val"] & ids["thermal_val"]
