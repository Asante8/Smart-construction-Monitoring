import logging
import subprocess
import time

import httpx

from edge.storage import CaptureResult, LocalStorage

logger = logging.getLogger(__name__)


class SyncDaemon:
    def __init__(
        self,
        storage: LocalStorage,
        cloud_url: str,
        site_id: str,
        ping_host: str = "8.8.8.8",
        batch_size: int = 50,
    ) -> None:
        self._storage = storage
        self._cloud_url = cloud_url.rstrip("/")
        self._site_id = site_id
        self._ping_host = ping_host
        self._batch_size = batch_size

    def check_connectivity(self) -> bool:
        try:
            result = subprocess.run(
                ["ping", "-c", "1", "-W", "3", self._ping_host],
                capture_output=True,
                timeout=5,
            )
            return result.returncode == 0
        except Exception:
            return False

    def run_once(self) -> None:
        if not self.check_connectivity():
            logger.debug("Offline — skipping sync.")
            return
        self.sync_once()

    def sync_once(self) -> None:
        unsynced = self._storage.get_unsynced()
        if not unsynced:
            return
        for i in range(0, len(unsynced), self._batch_size):
            batch = unsynced[i : i + self._batch_size]
            self._upload_batch(batch)

    def _upload_batch(self, captures: list[CaptureResult]) -> None:
        payload = self._build_payload(captures)
        try:
            response = httpx.post(
                f"{self._cloud_url}/api/ingest/batch",
                json=payload,
                timeout=30.0,
            )
            if response.status_code == 200:
                self._storage.mark_synced([c.image_id for c in captures])
                logger.info("Synced %d captures.", len(captures))
            else:
                logger.warning("Sync failed: HTTP %d", response.status_code)
        except Exception as exc:
            logger.error("Sync error: %s", exc)

    def _build_payload(self, captures: list[CaptureResult]) -> dict:
        return {
            "site_id": self._site_id,
            "captures": [
                {
                    "image_id": c.image_id,
                    "timestamp": c.timestamp.isoformat(),
                    "phase": c.phase,
                    "detections": c.detections,
                    "element_counts": c.element_counts,
                    "bim_expected": c.bim_expected,
                    "progress_percentage": c.progress_percentage,
                    "thumbnail_base64": c.thumbnail_base64,
                }
                for c in captures
            ],
        }

    def start_loop(self, interval_seconds: int = 300) -> None:
        logger.info("Sync daemon started. Interval: %ds", interval_seconds)
        while True:
            self.run_once()
            time.sleep(interval_seconds)
