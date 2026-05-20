"""
TDD RED → GREEN → REFACTOR for edge/storage.py

Tests are written BEFORE implementation. Run with:
    pytest edge/tests/test_storage.py -v
"""
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from edge.storage import CaptureResult, LocalStorage


def make_capture(image_id: str = "img-001", synced: bool = False) -> CaptureResult:
    return CaptureResult(
        image_id=image_id,
        timestamp=datetime(2026, 4, 22, 7, 0, 0, tzinfo=timezone.utc),
        phase="framing",
        detections=[
            {"class": "beam", "confidence": 0.87, "bbox": [10.0, 20.0, 100.0, 200.0]},
            {"class": "column", "confidence": 0.91, "bbox": [50.0, 10.0, 90.0, 180.0]},
        ],
        element_counts={"beam": 12, "column": 8},
        bim_expected={"beam": 15, "column": 10},
        progress_percentage=73.3,
        thumbnail_base64="abc123thumbnaildata==",
        synced=synced,
    )


@pytest.fixture
def storage(tmp_path: Path) -> LocalStorage:
    db_path = str(tmp_path / "test.db")
    return LocalStorage(db_path)


class TestLocalStorageInit:
    def test_creates_db_file_on_init(self, tmp_path: Path) -> None:
        db_path = str(tmp_path / "subdir" / "edge.db")
        LocalStorage(db_path)
        assert Path(db_path).exists()

    def test_creates_parent_directories_if_missing(self, tmp_path: Path) -> None:
        db_path = str(tmp_path / "deep" / "nested" / "edge.db")
        LocalStorage(db_path)
        assert Path(db_path).exists()


class TestSaveCapture:
    def test_save_stores_capture_retrievable_by_id(self, storage: LocalStorage) -> None:
        capture = make_capture("img-001")
        storage.save_capture(capture)
        unsynced = storage.get_unsynced()
        assert len(unsynced) == 1
        assert unsynced[0].image_id == "img-001"

    def test_save_preserves_all_fields(self, storage: LocalStorage) -> None:
        capture = make_capture("img-001")
        storage.save_capture(capture)
        result = storage.get_unsynced()[0]
        assert result.phase == "framing"
        assert result.element_counts == {"beam": 12, "column": 8}
        assert result.bim_expected == {"beam": 15, "column": 10}
        assert result.progress_percentage == pytest.approx(73.3)
        assert result.thumbnail_base64 == "abc123thumbnaildata=="
        assert result.detections[0]["class"] == "beam"

    def test_save_preserves_timestamp_with_timezone(self, storage: LocalStorage) -> None:
        capture = make_capture("img-tz")
        storage.save_capture(capture)
        result = storage.get_unsynced()[0]
        assert result.timestamp == datetime(2026, 4, 22, 7, 0, 0, tzinfo=timezone.utc)

    def test_save_duplicate_image_id_replaces_existing(self, storage: LocalStorage) -> None:
        capture = make_capture("img-001")
        storage.save_capture(capture)
        updated = CaptureResult(
            image_id="img-001",
            timestamp=capture.timestamp,
            phase="roofing",
            detections=[],
            element_counts={"truss": 4},
            bim_expected={"truss": 6},
            progress_percentage=66.6,
            thumbnail_base64="new_thumb==",
            synced=False,
        )
        storage.save_capture(updated)
        results = storage.get_unsynced()
        assert len(results) == 1
        assert results[0].phase == "roofing"

    def test_multiple_saves_all_retrievable(self, storage: LocalStorage) -> None:
        for i in range(5):
            storage.save_capture(make_capture(f"img-{i:03d}"))
        assert len(storage.get_unsynced()) == 5


class TestGetUnsynced:
    def test_returns_only_unsynced_records(self, storage: LocalStorage) -> None:
        storage.save_capture(make_capture("img-001", synced=False))
        storage.save_capture(make_capture("img-002", synced=True))
        unsynced = storage.get_unsynced()
        assert len(unsynced) == 1
        assert unsynced[0].image_id == "img-001"

    def test_returns_empty_list_when_all_synced(self, storage: LocalStorage) -> None:
        storage.save_capture(make_capture("img-001", synced=True))
        assert storage.get_unsynced() == []

    def test_returns_empty_list_when_no_records(self, storage: LocalStorage) -> None:
        assert storage.get_unsynced() == []

    def test_returns_results_ordered_by_timestamp_ascending(self, storage: LocalStorage) -> None:
        for day in [22, 20, 21]:
            capture = make_capture(f"img-{day}")
            capture.timestamp = datetime(2026, 4, day, 7, 0, 0, tzinfo=timezone.utc)
            storage.save_capture(capture)
        ids = [r.image_id for r in storage.get_unsynced()]
        assert ids == ["img-20", "img-21", "img-22"]

    def test_synced_flag_is_false_on_unsynced_records(self, storage: LocalStorage) -> None:
        storage.save_capture(make_capture("img-001"))
        result = storage.get_unsynced()[0]
        assert result.synced is False


class TestMarkSynced:
    def test_marking_synced_removes_from_unsynced_list(self, storage: LocalStorage) -> None:
        storage.save_capture(make_capture("img-001"))
        storage.save_capture(make_capture("img-002"))
        storage.mark_synced(["img-001"])
        unsynced = storage.get_unsynced()
        assert len(unsynced) == 1
        assert unsynced[0].image_id == "img-002"

    def test_marking_all_synced_returns_empty_unsynced(self, storage: LocalStorage) -> None:
        storage.save_capture(make_capture("img-001"))
        storage.save_capture(make_capture("img-002"))
        storage.mark_synced(["img-001", "img-002"])
        assert storage.get_unsynced() == []

    def test_marking_nonexistent_id_does_not_raise(self, storage: LocalStorage) -> None:
        storage.mark_synced(["nonexistent-id"])

    def test_marking_empty_list_does_not_raise(self, storage: LocalStorage) -> None:
        storage.mark_synced([])
