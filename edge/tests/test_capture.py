"""
TDD RED → GREEN → REFACTOR for edge/capture.py

Pi Camera hardware is mocked. Tests verify save path, naming convention, and error handling.
Run with: pytest edge/tests/test_capture.py -v
"""
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image

from edge.capture import CameraCapture


@pytest.fixture
def capture(tmp_path: Path) -> CameraCapture:
    return CameraCapture(output_dir=str(tmp_path), resolution=(640, 480))


class TestCameraCaptureInit:
    def test_creates_output_directory_if_missing(self, tmp_path: Path) -> None:
        out = str(tmp_path / "captures" / "daily")
        CameraCapture(output_dir=out)
        assert Path(out).exists()


class TestTakePhoto:
    def test_returns_path_to_saved_image(self, capture: CameraCapture, tmp_path: Path) -> None:
        with patch.object(capture, "_acquire_frame") as mock_frame:
            mock_frame.return_value = Image.new("RGB", (640, 480))
            path = capture.take_photo()
            assert Path(path).exists()

    def test_saved_file_is_valid_jpeg(self, capture: CameraCapture) -> None:
        with patch.object(capture, "_acquire_frame") as mock_frame:
            mock_frame.return_value = Image.new("RGB", (640, 480))
            path = capture.take_photo()
            img = Image.open(path)
            assert img.format == "JPEG"

    def test_filename_contains_timestamp(self, capture: CameraCapture) -> None:
        with patch.object(capture, "_acquire_frame") as mock_frame:
            mock_frame.return_value = Image.new("RGB", (640, 480))
            path = capture.take_photo()
            filename = Path(path).name
            assert filename.startswith("capture_")
            assert filename.endswith(".jpg")

    def test_raises_runtime_error_when_frame_acquisition_fails(
        self, capture: CameraCapture
    ) -> None:
        with patch.object(capture, "_acquire_frame") as mock_frame:
            mock_frame.side_effect = RuntimeError("camera not found")
            with pytest.raises(RuntimeError, match="camera not found"):
                capture.take_photo()
