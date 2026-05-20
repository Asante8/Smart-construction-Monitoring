import base64
import io
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image
from ultralytics import YOLO

CONSTRUCTION_PHASES: dict[str, set[str]] = {
    "foundation": {"footing", "foundation_wall", "excavation", "pile"},
    "framing": {"beam", "column", "steel_frame", "rebar", "girder"},
    "roofing": {"roof_deck", "truss", "rafter", "purlin"},
    "enclosure": {"wall", "window", "door", "cladding"},
    "finishing": {"plaster", "tile", "fixture", "ceiling"},
}


@dataclass
class InferenceResult:
    phase: str
    detections: list[dict]
    element_counts: dict[str, int]
    progress_percentage: float
    thumbnail_base64: str


class ConstructionInferenceEngine:
    def __init__(
        self,
        model_path: str,
        confidence_threshold: float = 0.5,
        bim_expected: dict[str, int] | None = None,
    ) -> None:
        self.model = YOLO(model_path)
        self.confidence_threshold = confidence_threshold
        self.bim_expected = bim_expected or {}

    def analyze(self, image_path: str | Path) -> InferenceResult:
        results = self.model.predict(
            source=str(image_path),
            conf=self.confidence_threshold,
            save=False,
            verbose=False,
        )
        result = results[0]
        detections = self._extract_detections(result)
        element_counts = self._count_elements(detections)
        phase = self._classify_phase(element_counts)
        progress = self._calculate_progress(element_counts)
        thumbnail = self._generate_annotated_thumbnail(result)
        return InferenceResult(
            phase=phase,
            detections=detections,
            element_counts=element_counts,
            progress_percentage=progress,
            thumbnail_base64=thumbnail,
        )

    def _extract_detections(self, result) -> list[dict]:
        if result.boxes is None:
            return []
        boxes = result.boxes
        xyxy = boxes.xyxy.cpu().numpy()
        conf = boxes.conf.cpu().numpy()
        cls = boxes.cls.cpu().numpy().astype(int)
        return [
            {
                "class": self.model.names.get(int(cls[i]), f"class_{cls[i]}"),
                "confidence": float(conf[i]),
                "bbox": [float(x) for x in xyxy[i]],
            }
            for i in range(len(xyxy))
        ]

    def _count_elements(self, detections: list[dict]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for d in detections:
            counts[d["class"]] = counts.get(d["class"], 0) + 1
        return counts

    def _classify_phase(self, element_counts: dict[str, int]) -> str:
        detected = set(element_counts.keys())
        matched_phase = "unknown"
        for phase, markers in CONSTRUCTION_PHASES.items():
            if detected & markers:
                matched_phase = phase
        return matched_phase

    def _calculate_progress(self, element_counts: dict[str, int]) -> float:
        if not self.bim_expected:
            return 0.0
        total_expected = sum(self.bim_expected.values())
        if total_expected == 0:
            return 0.0
        total_detected = sum(
            min(element_counts.get(k, 0), v) for k, v in self.bim_expected.items()
        )
        return round((total_detected / total_expected) * 100, 2)

    def _generate_annotated_thumbnail(
        self, result, size: tuple[int, int] = (320, 240)
    ) -> str:
        annotated: np.ndarray = result.plot()
        img = Image.fromarray(annotated).resize(size)
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=60)
        return base64.b64encode(buffer.getvalue()).decode("utf-8")
