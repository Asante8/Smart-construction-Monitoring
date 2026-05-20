import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class CaptureResult:
    image_id: str
    timestamp: datetime
    phase: str
    detections: list[dict]
    element_counts: dict[str, int]
    bim_expected: dict[str, int]
    progress_percentage: float
    thumbnail_base64: str
    synced: bool = False


_CREATE_TABLE = """
    CREATE TABLE IF NOT EXISTS captures (
        image_id          TEXT PRIMARY KEY,
        timestamp         TEXT NOT NULL,
        phase             TEXT NOT NULL,
        detections        TEXT NOT NULL,
        element_counts    TEXT NOT NULL,
        bim_expected      TEXT NOT NULL,
        progress_pct      REAL NOT NULL,
        thumbnail_base64  TEXT NOT NULL,
        synced            INTEGER NOT NULL DEFAULT 0
    )
"""


class LocalStorage:
    def __init__(self, db_path: str) -> None:
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db_path = db_path
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(_CREATE_TABLE)
            conn.commit()

    def save_capture(self, result: CaptureResult) -> None:
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO captures
                    (image_id, timestamp, phase, detections, element_counts,
                     bim_expected, progress_pct, thumbnail_base64, synced)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result.image_id,
                    result.timestamp.isoformat(),
                    result.phase,
                    json.dumps(result.detections),
                    json.dumps(result.element_counts),
                    json.dumps(result.bim_expected),
                    result.progress_percentage,
                    result.thumbnail_base64,
                    int(result.synced),
                ),
            )
            conn.commit()

    def get_unsynced(self) -> list[CaptureResult]:
        with sqlite3.connect(self._db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM captures WHERE synced = 0 ORDER BY timestamp ASC"
            ).fetchall()
        return [self._row_to_result(r) for r in rows]

    def mark_synced(self, image_ids: list[str]) -> None:
        if not image_ids:
            return
        with sqlite3.connect(self._db_path) as conn:
            conn.executemany(
                "UPDATE captures SET synced = 1 WHERE image_id = ?",
                [(img_id,) for img_id in image_ids],
            )
            conn.commit()

    @staticmethod
    def _row_to_result(row: sqlite3.Row) -> CaptureResult:
        ts_raw: str = row["timestamp"]
        ts = datetime.fromisoformat(ts_raw)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        return CaptureResult(
            image_id=row["image_id"],
            timestamp=ts,
            phase=row["phase"],
            detections=json.loads(row["detections"]),
            element_counts=json.loads(row["element_counts"]),
            bim_expected=json.loads(row["bim_expected"]),
            progress_percentage=row["progress_pct"],
            thumbnail_base64=row["thumbnail_base64"],
            synced=bool(row["synced"]),
        )
