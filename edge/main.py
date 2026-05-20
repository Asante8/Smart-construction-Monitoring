"""
Edge entrypoint — runs on Raspberry Pi.

Two modes:
  python -m edge.main capture   → take photo, run inference, save to SQLite
  python -m edge.main sync      → ping check + upload unsynced records
  python -m edge.main daemon    → blocking loop: sync every PING_INTERVAL seconds
  python -m edge.main all       → capture + sync (used by daily cron)
"""
import logging
import sys
import uuid
from datetime import datetime, timezone

from edge.capture import CameraCapture
from edge.config import EdgeConfig
from edge.inference import ConstructionInferenceEngine
from edge.storage import CaptureResult, LocalStorage
from edge.sync_daemon import SyncDaemon

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def do_capture(config: EdgeConfig, storage: LocalStorage) -> None:
    logger.info("Starting daily capture.")
    camera = CameraCapture(output_dir="data/captures")
    engine = ConstructionInferenceEngine(
        model_path=config.model_path,
        confidence_threshold=config.confidence_threshold,
    )

    image_path = camera.take_photo()
    logger.info("Image captured: %s", image_path)

    result = engine.analyze(image_path)
    logger.info("Inference complete. Phase: %s | Progress: %.1f%%",
                result.phase, result.progress_percentage)

    capture = CaptureResult(
        image_id=str(uuid.uuid4()),
        timestamp=datetime.now(tz=timezone.utc),
        phase=result.phase,
        detections=result.detections,
        element_counts=result.element_counts,
        bim_expected=engine.bim_expected,
        progress_percentage=result.progress_percentage,
        thumbnail_base64=result.thumbnail_base64,
    )
    storage.save_capture(capture)
    logger.info("Capture saved locally. image_id=%s", capture.image_id)


def do_sync(config: EdgeConfig, storage: LocalStorage) -> None:
    daemon = SyncDaemon(
        storage=storage,
        cloud_url=config.cloud_url,
        site_id=config.site_id,
        ping_host=config.ping_host,
        batch_size=config.sync_batch_size,
    )
    daemon.run_once()


def do_daemon(config: EdgeConfig, storage: LocalStorage) -> None:
    logger.info("Starting sync daemon loop. Interval: %ds", config.ping_interval_seconds)
    daemon = SyncDaemon(
        storage=storage,
        cloud_url=config.cloud_url,
        site_id=config.site_id,
        ping_host=config.ping_host,
        batch_size=config.sync_batch_size,
    )
    daemon.start_loop(interval_seconds=config.ping_interval_seconds)


def main() -> None:
    config = EdgeConfig()
    storage = LocalStorage(config.db_path)

    command = sys.argv[1] if len(sys.argv) > 1 else "all"

    if command == "capture":
        do_capture(config, storage)
    elif command == "sync":
        do_sync(config, storage)
    elif command == "daemon":
        do_daemon(config, storage)
    elif command == "all":
        do_capture(config, storage)
        do_sync(config, storage)
    else:
        print(f"Unknown command: {command}")
        print("Usage: python -m edge.main [capture|sync|daemon|all]")
        sys.exit(1)


if __name__ == "__main__":
    main()
