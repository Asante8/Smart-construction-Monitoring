"""
TDD RED → GREEN → REFACTOR for cloud/routes/ingest.py

Run with: pytest cloud/tests/test_ingest.py -v
"""
import pytest
from fastapi.testclient import TestClient

from cloud.tests.conftest import SAMPLE_BATCH


class TestIngestBatch:
    def test_returns_200_on_valid_batch(self, client: TestClient) -> None:
        response = client.post("/api/ingest/batch", json=SAMPLE_BATCH)
        assert response.status_code == 200

    def test_returns_accepted_count_matching_captures_sent(self, client: TestClient) -> None:
        response = client.post("/api/ingest/batch", json=SAMPLE_BATCH)
        data = response.json()
        assert data["accepted"] == 2

    def test_returns_site_id_in_response(self, client: TestClient) -> None:
        response = client.post("/api/ingest/batch", json=SAMPLE_BATCH)
        data = response.json()
        assert data["site_id"] == "accra-site-01"

    def test_returns_422_when_site_id_missing(self, client: TestClient) -> None:
        bad_payload = {k: v for k, v in SAMPLE_BATCH.items() if k != "site_id"}
        response = client.post("/api/ingest/batch", json=bad_payload)
        assert response.status_code == 422

    def test_returns_422_when_captures_list_is_missing(self, client: TestClient) -> None:
        bad_payload = {"site_id": "accra-site-01"}
        response = client.post("/api/ingest/batch", json=bad_payload)
        assert response.status_code == 422

    def test_stores_captures_retrievable_via_dashboard(self, client: TestClient) -> None:
        client.post("/api/ingest/batch", json=SAMPLE_BATCH)
        response = client.get("/api/dashboard/latest?site_id=accra-site-01")
        assert response.status_code == 200
        data = response.json()
        assert data["record"] is not None
        assert data["record"]["site_id"] == "accra-site-01"

    def test_accepts_empty_captures_list(self, client: TestClient) -> None:
        payload = {"site_id": "accra-site-01", "captures": []}
        response = client.post("/api/ingest/batch", json=payload)
        assert response.status_code == 200
        assert response.json()["accepted"] == 0

    def test_duplicate_image_id_does_not_cause_500(self, client: TestClient) -> None:
        client.post("/api/ingest/batch", json=SAMPLE_BATCH)
        response = client.post("/api/ingest/batch", json=SAMPLE_BATCH)
        assert response.status_code == 200
