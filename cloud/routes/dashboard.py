import json
from datetime import datetime, timedelta

from fastapi import APIRouter, Query, Request

import cloud.database as database
from cloud.models import (
    CaptureRecord,
    DashboardHistoryResponse,
    DashboardLatestResponse,
    DashboardProgressResponse,
)

router = APIRouter()


def _row_to_record(row) -> CaptureRecord:
    return CaptureRecord(
        image_id=row["image_id"],
        site_id=row["site_id"],
        timestamp=datetime.fromisoformat(row["timestamp"]),
        phase=row["phase"],
        element_counts=json.loads(row["element_counts"]),
        bim_expected=json.loads(row["bim_expected"]),
        progress_percentage=row["progress_pct"],
        thumbnail_base64=row["thumbnail_base64"],
    )


@router.get("/latest", response_model=DashboardLatestResponse)
def get_latest(
    request: Request,
    site_id: str = Query(...),
) -> DashboardLatestResponse:
    db_path: str = request.app.state.db_path
    with database.get_conn(db_path) as conn:
        row = conn.execute(
            """
            SELECT * FROM captures
            WHERE site_id = ?
            ORDER BY timestamp DESC
            LIMIT 1
            """,
            (site_id,),
        ).fetchone()
    if row is None:
        return DashboardLatestResponse(record=None, message="No data for this site.")
    return DashboardLatestResponse(record=_row_to_record(row))


@router.get("/history", response_model=DashboardHistoryResponse)
def get_history(
    request: Request,
    site_id: str = Query(...),
    days: int = Query(default=30, ge=1),
) -> DashboardHistoryResponse:
    db_path: str = request.app.state.db_path
    with database.get_conn(db_path) as conn:
        latest_row = conn.execute(
            "SELECT timestamp FROM captures WHERE site_id = ? ORDER BY timestamp DESC LIMIT 1",
            (site_id,),
        ).fetchone()
        if latest_row is None:
            return DashboardHistoryResponse(site_id=site_id, records=[], count=0)
        latest_ts = datetime.fromisoformat(latest_row["timestamp"])
        cutoff = (latest_ts - timedelta(days=days)).isoformat()
        rows = conn.execute(
            """
            SELECT * FROM captures
            WHERE site_id = ? AND timestamp > ?
            ORDER BY timestamp DESC
            """,
            (site_id, cutoff),
        ).fetchall()
    records = [_row_to_record(r) for r in rows]
    return DashboardHistoryResponse(site_id=site_id, records=records, count=len(records))


@router.get("/progress", response_model=DashboardProgressResponse)
def get_progress(
    request: Request,
    site_id: str = Query(...),
) -> DashboardProgressResponse:
    db_path: str = request.app.state.db_path
    with database.get_conn(db_path) as conn:
        row = conn.execute(
            """
            SELECT * FROM captures
            WHERE site_id = ?
            ORDER BY timestamp DESC
            LIMIT 1
            """,
            (site_id,),
        ).fetchone()
    if row is None:
        return DashboardProgressResponse(
            site_id=site_id,
            current_phase="unknown",
            element_counts={},
            bim_expected={},
            progress_percentage=0.0,
            last_updated=None,
        )
    return DashboardProgressResponse(
        site_id=site_id,
        current_phase=row["phase"],
        element_counts=json.loads(row["element_counts"]),
        bim_expected=json.loads(row["bim_expected"]),
        progress_percentage=row["progress_pct"],
        last_updated=datetime.fromisoformat(row["timestamp"]),
    )
