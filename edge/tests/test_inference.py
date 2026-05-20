"""
TDD RED → GREEN → REFACTOR for edge/inference.py

YOLOv8 model is mocked — tests focus on logic, not hardware.
Run with: pytest edge/tests/test_inference.py -v
"""
import base64
import io
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from PIL import Image

from edge.inference import (
    CONSTRUCTION_PHASES,
    ConstructionInferenceEngine,
    InferenceResult,
)


def _make_mock_model(detections: list[dict]) -> MagicMock:
    """Build a mock ultralytics YOLO model returning the given detections."""
    mock_model = MagicMock()
    mock_model.names = {i: d["class"] for i, d in enumerate(detections)}

    mock_result = MagicMock()

    if detections:
        n = len(detections)
        xyxy = np.array([[d["bbox"][0], d["bbox"][1], d["bbox"][2], d["bbox"][3]] for d in detections], dtype=float)
        conf = np.array([d["confidence"] for d in detections], dtype=float)
        cls = np.array(list(range(n)), dtype=float)

        mock_boxes = MagicMock()
        mock_boxes.xyxy.cpu().numpy.return_value = xyxy
        mock_boxes.conf.cpu().numpy.return_value = conf
        mock_boxes.cls.cpu().numpy.return_value = cls
        mock_result.boxes = mock_boxes
    else:
        mock_result.boxes = None

    # plot() returns a dummy RGB numpy array (annotated thumbnail)
    mock_result.plot.return_value = np.zeros((240, 320, 3), dtype=np.uint8)
    mock_model.predict.return_value = [mock_result]
    return mock_model


@pytest.fixture
def engine_framing() -> ConstructionInferenceEngine:
    bim = {"beam": 15, "column": 10}
    with patch("edge.inference.YOLO") as mock_yolo_cls:
        detections = [
            {"class": "beam", "confidence": 0.87, "bbox": [10.0, 20.0, 100.0, 200.0]},
            {"class": "beam", "confidence": 0.82, "bbox": [110.0, 20.0, 200.0, 200.0]},
            {"class": "column", "confidence": 0.91, "bbox": [50.0, 10.0, 90.0, 180.0]},
        ]
        mock_yolo_cls.return_value = _make_mock_model(detections)
        engine = ConstructionInferenceEngine(
            model_path="models/yolov8n.pt",
            confidence_threshold=0.5,
            bim_expected=bim,
        )
        engine._mock_detections = detections
        return engine


@pytest.fixture
def engine_no_detections() -> ConstructionInferenceEngine:
    with patch("edge.inference.YOLO") as mock_yolo_cls:
        mock_yolo_cls.return_value = _make_mock_model([])
        engine = ConstructionInferenceEngine(
            model_path="models/yolov8n.pt",
            confidence_threshold=0.5,
            bim_expected={},
        )
        return engine


class TestPhaseClassification:
    def test_framing_phase_when_beams_and_columns_detected(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine("models/yolov8n.pt")
        result = engine._classify_phase({"beam": 5, "column": 3})
        assert result == "framing"

    def test_foundation_phase_when_footing_detected(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine("models/yolov8n.pt")
        result = engine._classify_phase({"footing": 2})
        assert result == "foundation"

    def test_roofing_phase_when_truss_detected(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine("models/yolov8n.pt")
        result = engine._classify_phase({"truss": 4})
        assert result == "roofing"

    def test_enclosure_phase_when_wall_detected(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine("models/yolov8n.pt")
        result = engine._classify_phase({"wall": 6, "window": 2})
        assert result == "enclosure"

    def test_finishing_phase_when_tile_detected(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine("models/yolov8n.pt")
        result = engine._classify_phase({"tile": 10})
        assert result == "finishing"

    def test_unknown_phase_when_no_known_elements(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine("models/yolov8n.pt")
        result = engine._classify_phase({"vehicle": 2, "worker": 5})
        assert result == "unknown"

    def test_unknown_phase_when_element_counts_empty(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine("models/yolov8n.pt")
        result = engine._classify_phase({})
        assert result == "unknown"

    def test_later_phase_wins_when_multiple_phases_detected(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine("models/yolov8n.pt")
        # Both framing and enclosure elements visible → enclosure wins (later phase)
        result = engine._classify_phase({"beam": 5, "wall": 3})
        assert result == "enclosure"


class TestElementCounting:
    def test_counts_single_class(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine("models/yolov8n.pt")
        detections = [
            {"class": "beam", "confidence": 0.9, "bbox": [0, 0, 1, 1]},
            {"class": "beam", "confidence": 0.85, "bbox": [2, 2, 3, 3]},
        ]
        counts = engine._count_elements(detections)
        assert counts == {"beam": 2}

    def test_counts_multiple_classes(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine("models/yolov8n.pt")
        detections = [
            {"class": "beam", "confidence": 0.9, "bbox": [0, 0, 1, 1]},
            {"class": "column", "confidence": 0.91, "bbox": [2, 2, 3, 3]},
            {"class": "beam", "confidence": 0.88, "bbox": [4, 4, 5, 5]},
        ]
        counts = engine._count_elements(detections)
        assert counts == {"beam": 2, "column": 1}

    def test_returns_empty_dict_for_no_detections(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine("models/yolov8n.pt")
        assert engine._count_elements([]) == {}


class TestProgressCalculation:
    def test_returns_zero_when_no_bim_expected(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine("models/yolov8n.pt", bim_expected={})
        result = engine._calculate_progress({"beam": 10})
        assert result == 0.0

    def test_returns_correct_percentage(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine(
                "models/yolov8n.pt", bim_expected={"beam": 10, "column": 10}
            )
        result = engine._calculate_progress({"beam": 5, "column": 5})
        assert result == pytest.approx(50.0)

    def test_caps_at_100_when_detected_exceeds_expected(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine(
                "models/yolov8n.pt", bim_expected={"beam": 5}
            )
        result = engine._calculate_progress({"beam": 100})
        assert result == pytest.approx(100.0)

    def test_partial_element_classes_counted(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine(
                "models/yolov8n.pt", bim_expected={"beam": 10, "column": 10}
            )
        # Only beams detected, no columns
        result = engine._calculate_progress({"beam": 10})
        assert result == pytest.approx(50.0)

    def test_returns_zero_when_nothing_detected(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine(
                "models/yolov8n.pt", bim_expected={"beam": 10}
            )
        result = engine._calculate_progress({})
        assert result == 0.0


class TestThumbnailGeneration:
    def test_returns_non_empty_base64_string(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine("models/yolov8n.pt")
        rgb_array = np.zeros((480, 640, 3), dtype=np.uint8)
        mock_result = MagicMock()
        mock_result.plot.return_value = rgb_array
        thumb = engine._generate_annotated_thumbnail(mock_result)
        assert isinstance(thumb, str)
        assert len(thumb) > 0

    def test_returns_valid_base64_decodable_to_jpeg(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine("models/yolov8n.pt")
        rgb_array = np.zeros((480, 640, 3), dtype=np.uint8)
        mock_result = MagicMock()
        mock_result.plot.return_value = rgb_array
        thumb = engine._generate_annotated_thumbnail(mock_result)
        raw = base64.b64decode(thumb)
        img = Image.open(io.BytesIO(raw))
        assert img.format == "JPEG"

    def test_thumbnail_resized_to_configured_dimensions(self) -> None:
        with patch("edge.inference.YOLO"):
            engine = ConstructionInferenceEngine("models/yolov8n.pt")
        rgb_array = np.zeros((480, 640, 3), dtype=np.uint8)
        mock_result = MagicMock()
        mock_result.plot.return_value = rgb_array
        thumb = engine._generate_annotated_thumbnail(mock_result, size=(320, 240))
        raw = base64.b64decode(thumb)
        img = Image.open(io.BytesIO(raw))
        assert img.size == (320, 240)


class TestAnalyzeEndToEnd:
    def test_analyze_returns_inference_result_with_correct_phase(
        self, tmp_path, engine_framing: ConstructionInferenceEngine
    ) -> None:
        img_path = tmp_path / "test.jpg"
        Image.new("RGB", (640, 480)).save(str(img_path))
        result = engine_framing.analyze(str(img_path))
        assert isinstance(result, InferenceResult)
        assert result.phase == "framing"

    def test_analyze_returns_element_counts(
        self, tmp_path, engine_framing: ConstructionInferenceEngine
    ) -> None:
        img_path = tmp_path / "test.jpg"
        Image.new("RGB", (640, 480)).save(str(img_path))
        result = engine_framing.analyze(str(img_path))
        assert result.element_counts.get("beam", 0) >= 1

    def test_analyze_returns_base64_thumbnail(
        self, tmp_path, engine_framing: ConstructionInferenceEngine
    ) -> None:
        img_path = tmp_path / "test.jpg"
        Image.new("RGB", (640, 480)).save(str(img_path))
        result = engine_framing.analyze(str(img_path))
        assert isinstance(result.thumbnail_base64, str)
        assert len(result.thumbnail_base64) > 0

    def test_analyze_with_no_detections_returns_unknown_phase(
        self, tmp_path, engine_no_detections: ConstructionInferenceEngine
    ) -> None:
        img_path = tmp_path / "test.jpg"
        Image.new("RGB", (640, 480)).save(str(img_path))
        result = engine_no_detections.analyze(str(img_path))
        assert result.phase == "unknown"
        assert result.element_counts == {}
        assert result.progress_percentage == 0.0
