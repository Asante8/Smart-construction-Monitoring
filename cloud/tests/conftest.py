import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import cloud.database as database
from cloud.main import create_app


@pytest.fixture
def db_path(tmp_path: Path) -> str:
    return str(tmp_path / "test_cloud.db")


@pytest.fixture
def client(db_path: str) -> TestClient:
    database.init_db(db_path)
    app = create_app(db_path=db_path)
    return TestClient(app)


SAMPLE_BATCH = {
    "site_id": "accra-site-01",
    "captures": [
        {
            "image_id": "img-001",
            "timestamp": "2026-04-22T07:00:00+00:00",
            "phase": "framing",
            "detections": [
                {"class": "beam", "confidence": 0.87, "bbox": [10.0, 20.0, 100.0, 200.0]}
            ],
            "element_counts": {"beam": 5},
            "bim_expected": {"beam": 10},
            "progress_percentage": 50.0,
            "thumbnail_base64": "abc123thumbnaildata==",
        },
        {
            "image_id": "img-002",
            "timestamp": "2026-04-23T07:00:00+00:00",
            "phase": "framing",
            "detections": [],
            "element_counts": {"beam": 7},
            "bim_expected": {"beam": 10},
            "progress_percentage": 70.0,
            "thumbnail_base64": "def456thumbnaildata==",
        },
    ],
}
