import os
from dataclasses import dataclass, field


@dataclass
class EdgeConfig:
    cloud_url: str = field(default_factory=lambda: os.getenv("CLOUD_URL", "http://localhost:8000"))
    model_path: str = field(default_factory=lambda: os.getenv("MODEL_PATH", "models/yolov8n.pt"))
    db_path: str = field(default_factory=lambda: os.getenv("DB_PATH", "data/edge.db"))
    site_id: str = field(default_factory=lambda: os.getenv("SITE_ID", "accra-site-01"))
    ping_host: str = field(default_factory=lambda: os.getenv("PING_HOST", "8.8.8.8"))
    ping_interval_seconds: int = field(
        default_factory=lambda: int(os.getenv("PING_INTERVAL", "300"))
    )
    capture_hour: int = field(default_factory=lambda: int(os.getenv("CAPTURE_HOUR", "7")))
    capture_minute: int = field(default_factory=lambda: int(os.getenv("CAPTURE_MINUTE", "0")))
    confidence_threshold: float = field(
        default_factory=lambda: float(os.getenv("CONFIDENCE_THRESHOLD", "0.5"))
    )
    thumbnail_width: int = 320
    thumbnail_height: int = 240
    thumbnail_jpeg_quality: int = 60
    sync_batch_size: int = 50
