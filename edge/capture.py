import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

logger = logging.getLogger(__name__)


class CameraCapture:
    def __init__(self, output_dir: str = "data/captures", resolution: tuple[int, int] = (1920, 1080)) -> None:
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._resolution = resolution

    def take_photo(self) -> str:
        frame: Image.Image = self._acquire_frame()
        timestamp = datetime.now(tz=timezone.utc).strftime("%Y%m%d_%H%M%S")
        filename = f"capture_{timestamp}.jpg"
        output_path = self._output_dir / filename
        frame.save(str(output_path), format="JPEG", quality=85)
        logger.info("Photo saved: %s", output_path)
        return str(output_path)

    def _acquire_frame(self) -> Image.Image:
        """Acquire a frame from the Pi Camera. Swapped out in tests."""
        try:
            from picamera2 import Picamera2  # type: ignore[import]

            cam = Picamera2()
            config = cam.create_still_configuration(
                main={"size": self._resolution, "format": "RGB888"}
            )
            cam.configure(config)
            cam.start()
            time.sleep(2)  # allow auto-exposure and white-balance to settle
            frame = cam.capture_array("main")
            cam.stop()
            cam.close()
            return Image.fromarray(frame)
        except Exception as exc:
            raise RuntimeError(f"Camera frame acquisition failed: {exc}") from exc
