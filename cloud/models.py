from datetime import datetime

from pydantic import BaseModel, Field


class DetectionItem(BaseModel):
    class_name: str = Field(alias="class")
    confidence: float
    bbox: list[float]

    model_config = {"populate_by_name": True}


class CapturePayload(BaseModel):
    image_id: str
    timestamp: datetime
    phase: str
    detections: list[DetectionItem]
    element_counts: dict[str, int]
    bim_expected: dict[str, int]
    progress_percentage: float
    thumbnail_base64: str


class IngestBatchRequest(BaseModel):
    site_id: str
    captures: list[CapturePayload]


class IngestBatchResponse(BaseModel):
    accepted: int
    site_id: str


class CaptureRecord(BaseModel):
    image_id: str
    site_id: str
    timestamp: datetime
    phase: str
    element_counts: dict[str, int]
    bim_expected: dict[str, int]
    progress_percentage: float
    thumbnail_base64: str


class DashboardLatestResponse(BaseModel):
    record: CaptureRecord | None
    message: str = ""


class DashboardHistoryResponse(BaseModel):
    site_id: str
    records: list[CaptureRecord]
    count: int


class DashboardProgressResponse(BaseModel):
    site_id: str
    current_phase: str
    element_counts: dict[str, int]
    bim_expected: dict[str, int]
    progress_percentage: float
    last_updated: datetime | None
