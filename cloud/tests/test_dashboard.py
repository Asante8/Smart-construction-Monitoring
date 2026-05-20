"""
TDD RED → GREEN → REFACTOR for cloud/routes/dashboard.py

Run with: pytest cloud/tests/test_dashboard.py -v
"""
import pytest
from fastapi.testclient import TestClient

from cloud.tests.conftest import SAMPLE_BATCH


def seed(client: TestClient) -> None:
    client.post("/api/ingest/batch", json=SAMPLE_BATCH)


class TestDashboardLatest:
    def test_returns_200_when_data_exists(self, client: TestClient) -> None:
        seed(client)
        response = client.get("/api/dashboard/latest?site_id=accra-site-01")
        assert response.status_code == 200

    def test_returns_most_recent_capture(self, client: TestClient) -> None:
        seed(client)
        response = client.get("/api/dashboard/latest?site_id=accra-site-01")
        data = response.json()
        assert data["record"]["image_id"] == "img-002"

    def test_record_contains_phase_and_progress(self, client: TestClient) -> None:
        seed(client)
        response = client.get("/api/dashboard/latest?site_id=accra-site-01")
        record = response.json()["record"]
        assert "phase" in record
        assert "progress_percentage" in record

    def test_returns_null_record_when_no_data(self, client: TestClient) -> None:
        response = client.get("/api/dashboard/latest?site_id=unknown-site")
        assert response.status_code == 200
        assert response.json()["record"] is None

    def test_returns_422_when_site_id_missing(self, client: TestClient) -> None:
        response = client.get("/api/dashboard/latest")
        assert response.status_code == 422


class TestDashboardHistory:
    def test_returns_all_captures_for_site(self, client: TestClient) -> None:
        seed(client)
        response = client.get("/api/dashboard/history?site_id=accra-site-01")
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 2

    def test_returns_captures_ordered_by_timestamp_descending(self, client: TestClient) -> None:
        seed(client)
        response = client.get("/api/dashboard/history?site_id=accra-site-01")
        records = response.json()["records"]
        assert records[0]["image_id"] == "img-002"
        assert records[1]["image_id"] == "img-001"

    def test_returns_empty_list_when_no_data(self, client: TestClient) -> None:
        response = client.get("/api/dashboard/history?site_id=unknown-site")
        assert response.status_code == 200
        assert response.json()["count"] == 0
        assert response.json()["records"] == []

    def test_days_filter_limits_results(self, client: TestClient) -> None:
        seed(client)
        # img-001 is 2026-04-22, img-002 is 2026-04-23
        # with days=1 from the latest record (2026-04-23), only img-002 should appear
        response = client.get("/api/dashboard/history?site_id=accra-site-01&days=1")
        data = response.json()
        assert data["count"] == 1
        assert data["records"][0]["image_id"] == "img-002"


class TestDashboardProgress:
    def test_returns_current_phase(self, client: TestClient) -> None:
        seed(client)
        response = client.get("/api/dashboard/progress?site_id=accra-site-01")
        assert response.status_code == 200
        data = response.json()
        assert data["current_phase"] == "framing"

    def test_returns_progress_percentage(self, client: TestClient) -> None:
        seed(client)
        response = client.get("/api/dashboard/progress?site_id=accra-site-01")
        data = response.json()
        assert "progress_percentage" in data
        assert isinstance(data["progress_percentage"], float)

    def test_returns_element_counts_and_bim_expected(self, client: TestClient) -> None:
        seed(client)
        response = client.get("/api/dashboard/progress?site_id=accra-site-01")
        data = response.json()
        assert "element_counts" in data
        assert "bim_expected" in data

    def test_returns_null_last_updated_when_no_data(self, client: TestClient) -> None:
        response = client.get("/api/dashboard/progress?site_id=unknown-site")
        assert response.status_code == 200
        assert response.json()["last_updated"] is None
