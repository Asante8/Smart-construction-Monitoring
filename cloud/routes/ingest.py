import json

from fastapi import APIRouter, Request

import cloud.database as database
from cloud.models import IngestBatchRequest, IngestBatchResponse

router = APIRouter()


@router.post("/ingest/batch", response_model=IngestBatchResponse)
def ingest_batch(
    request: Request,
    body: IngestBatchRequest,
) -> IngestBatchResponse:
    db_path: str = request.app.state.db_path
    with database.get_conn(db_path) as conn:
        for capture in body.captures:
            conn.execute(
                """
                INSERT OR REPLACE INTO captures
                    (image_id, site_id, timestamp, phase, detections,
                     element_counts, bim_expected, progress_pct, thumbnail_base64)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    capture.image_id,
                    body.site_id,
                    capture.timestamp.isoformat(),
                    capture.phase,
                    json.dumps([d.model_dump(by_alias=True) for d in capture.detections]),
                    json.dumps(capture.element_counts),
                    json.dumps(capture.bim_expected),
                    capture.progress_percentage,
                    capture.thumbnail_base64,
                ),
            )
    return IngestBatchResponse(accepted=len(body.captures), site_id=body.site_id)
