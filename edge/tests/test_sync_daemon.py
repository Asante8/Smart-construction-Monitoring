"""
TDD RED → GREEN → REFACTOR for edge/sync_daemon.py

Tests cover: ping-based connectivity detection, batch upload, mark-synced on success.
Run with: pytest edge/tests/test_sync_daemon.py -v
"""
import json
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from edge.storage import CaptureResult
from edge.sync_daemon import SyncDaemon


def make_capture(image_id: str = "img-001") -> CaptureResult:
    return CaptureResult(
        image_id=image_id,
        timestamp=datetime(2026, 4, 22, 7, 0, 0, tzinfo=timezone.utc),
        phase="framing",
        detections=[{"class": "beam", "confidence": 0.87, "bbox": [10.0, 20.0, 100.0, 200.0]}],
        element_counts={"beam": 5},
        bim_expected={"beam": 10},
        progress_percentage=50.0,
        thumbnail_base64="abc123==",
        synced=False,
    )


@pytest.fixture
def mock_storage() -> MagicMock:
    storage = MagicMock()
    storage.get_unsynced.return_value = []
    return storage


@pytest.fixture
def daemon(mock_storage: MagicMock) -> SyncDaemon:
    return SyncDaemon(
        storage=mock_storage,
        cloud_url="http://cloud.example.com",
        site_id="site-01",
        ping_host="8.8.8.8",
        batch_size=50,
    )


class TestConnectivityCheck:
    def test_returns_true_when_ping_succeeds(self, daemon: SyncDaemon) -> None:
        with patch("edge.sync_daemon.subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)
            assert daemon.check_connectivity() is True

    def test_returns_false_when_ping_fails(self, daemon: SyncDaemon) -> None:
        with patch("edge.sync_daemon.subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=1)
            assert daemon.check_connectivity() is False

    def test_returns_false_when_subprocess_raises_exception(self, daemon: SyncDaemon) -> None:
        with patch("edge.sync_daemon.subprocess.run") as mock_run:
            mock_run.side_effect = OSError("no network interface")
            assert daemon.check_connectivity() is False

    def test_ping_uses_configured_host(self, daemon: SyncDaemon) -> None:
        with patch("edge.sync_daemon.subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0)
            daemon.check_connectivity()
            call_args = mock_run.call_args[0][0]
            assert "8.8.8.8" in call_args


class TestBuildPayload:
    def test_payload_contains_site_id(self, daemon: SyncDaemon) -> None:
        captures = [make_capture("img-001")]
        payload = daemon._build_payload(captures)
        assert payload["site_id"] == "site-01"

    def test_payload_contains_all_captures(self, daemon: SyncDaemon) -> None:
        captures = [make_capture(f"img-{i:03d}") for i in range(3)]
        payload = daemon._build_payload(captures)
        assert len(payload["captures"]) == 3

    def test_payload_capture_has_required_fields(self, daemon: SyncDaemon) -> None:
        captures = [make_capture("img-001")]
        payload = daemon._build_payload(captures)
        capture = payload["captures"][0]
        assert "image_id" in capture
        assert "timestamp" in capture
        assert "phase" in capture
        assert "detections" in capture
        assert "element_counts" in capture
        assert "bim_expected" in capture
        assert "progress_percentage" in capture
        assert "thumbnail_base64" in capture

    def test_payload_image_id_matches(self, daemon: SyncDaemon) -> None:
        captures = [make_capture("img-xyz")]
        payload = daemon._build_payload(captures)
        assert payload["captures"][0]["image_id"] == "img-xyz"

    def test_payload_timestamp_is_iso_string(self, daemon: SyncDaemon) -> None:
        captures = [make_capture("img-001")]
        payload = daemon._build_payload(captures)
        ts = payload["captures"][0]["timestamp"]
        assert isinstance(ts, str)
        datetime.fromisoformat(ts)  # must not raise


class TestSyncBatch:
    def test_calls_cloud_ingest_endpoint_with_correct_url(
        self, daemon: SyncDaemon, mock_storage: MagicMock
    ) -> None:
        captures = [make_capture("img-001")]
        mock_storage.get_unsynced.return_value = captures
        with patch("edge.sync_daemon.httpx.post") as mock_post:
            mock_post.return_value = MagicMock(status_code=200)
            daemon.sync_once()
            called_url = mock_post.call_args[0][0]
            assert "ingest" in called_url

    def test_marks_synced_after_successful_upload(
        self, daemon: SyncDaemon, mock_storage: MagicMock
    ) -> None:
        captures = [make_capture("img-001"), make_capture("img-002")]
        mock_storage.get_unsynced.return_value = captures
        with patch("edge.sync_daemon.httpx.post") as mock_post:
            mock_post.return_value = MagicMock(status_code=200)
            daemon.sync_once()
            mock_storage.mark_synced.assert_called_once_with(["img-001", "img-002"])

    def test_does_not_mark_synced_on_server_error(
        self, daemon: SyncDaemon, mock_storage: MagicMock
    ) -> None:
        captures = [make_capture("img-001")]
        mock_storage.get_unsynced.return_value = captures
        with patch("edge.sync_daemon.httpx.post") as mock_post:
            mock_post.return_value = MagicMock(status_code=500)
            daemon.sync_once()
            mock_storage.mark_synced.assert_not_called()

    def test_does_not_mark_synced_on_network_exception(
        self, daemon: SyncDaemon, mock_storage: MagicMock
    ) -> None:
        captures = [make_capture("img-001")]
        mock_storage.get_unsynced.return_value = captures
        with patch("edge.sync_daemon.httpx.post") as mock_post:
            mock_post.side_effect = Exception("connection refused")
            daemon.sync_once()
            mock_storage.mark_synced.assert_not_called()

    def test_does_nothing_when_no_unsynced_records(
        self, daemon: SyncDaemon, mock_storage: MagicMock
    ) -> None:
        mock_storage.get_unsynced.return_value = []
        with patch("edge.sync_daemon.httpx.post") as mock_post:
            daemon.sync_once()
            mock_post.assert_not_called()

    def test_batches_records_up_to_batch_size(
        self, mock_storage: MagicMock
    ) -> None:
        small_daemon = SyncDaemon(
            storage=mock_storage,
            cloud_url="http://cloud.example.com",
            site_id="site-01",
            ping_host="8.8.8.8",
            batch_size=2,
        )
        captures = [make_capture(f"img-{i:03d}") for i in range(5)]
        mock_storage.get_unsynced.return_value = captures
        with patch("edge.sync_daemon.httpx.post") as mock_post:
            mock_post.return_value = MagicMock(status_code=200)
            small_daemon.sync_once()
            # With batch_size=2 and 5 records: 3 calls (2 + 2 + 1)
            assert mock_post.call_count == 3


class TestRunOnceConditional:
    def test_skips_sync_when_offline(
        self, daemon: SyncDaemon, mock_storage: MagicMock
    ) -> None:
        with patch.object(daemon, "check_connectivity", return_value=False):
            with patch("edge.sync_daemon.httpx.post") as mock_post:
                daemon.run_once()
                mock_post.assert_not_called()

    def test_runs_sync_when_online(
        self, daemon: SyncDaemon, mock_storage: MagicMock
    ) -> None:
        mock_storage.get_unsynced.return_value = [make_capture("img-001")]
        with patch.object(daemon, "check_connectivity", return_value=True):
            with patch("edge.sync_daemon.httpx.post") as mock_post:
                mock_post.return_value = MagicMock(status_code=200)
                daemon.run_once()
                mock_post.assert_called_once()
