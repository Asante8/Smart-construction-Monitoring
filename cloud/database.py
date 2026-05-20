import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

_DB_PATH = "data/cloud.db"

_CREATE_CAPTURES = """
    CREATE TABLE IF NOT EXISTS captures (
        image_id          TEXT NOT NULL,
        site_id           TEXT NOT NULL,
        timestamp         TEXT NOT NULL,
        phase             TEXT NOT NULL,
        detections        TEXT NOT NULL,
        element_counts    TEXT NOT NULL,
        bim_expected      TEXT NOT NULL,
        progress_pct      REAL NOT NULL,
        thumbnail_base64  TEXT NOT NULL,
        PRIMARY KEY (image_id, site_id)
    )
"""


def init_db(db_path: str = _DB_PATH) -> None:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(_CREATE_CAPTURES)
        conn.commit()


@contextmanager
def get_conn(db_path: str = _DB_PATH) -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()
