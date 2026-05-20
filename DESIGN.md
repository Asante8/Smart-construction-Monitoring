# Smart IoT Construction Progress Monitoring System — Architecture Design

**Project:** Final Year Project, Department of Computer Engineering, University of Ghana  
**Authors:** Kwesi Agyepong Annan & Chioma Praise  
**Supervisor:** Dr. Nii Longdon Sowah  
**Design Date:** 2026-04-22  

---

## Understanding Summary

| Aspect | Decision |
|--------|----------|
| **What** | Single-site IoT system: daily image capture → edge AI inference → offline-first local storage → opportunistic cloud sync → dashboard |
| **Why** | Monitor construction progress against BIM plans; give project managers visibility into phase progression and element counts |
| **Who** | Project managers & engineers at Ghana construction sites |
| **Scale** | Single site pilot, daily captures (morning snapshot) |
| **Connectivity** | Intermittent/none at site. Cellular modem (4G USB dongle). Ping-based auto-detect + sync |
| **AI approach** | Edge inference (Pi runs YOLOv8 locally). Transmit metadata + annotated thumbnails only |
| **Progress metric** | Phase classification (foundation → framing → roofing → enclosure → finishing) + element count vs. BIM |
| **Phase** | Prototype — prove concept works end-to-end |

**Explicit non-goals (Phase 1):**
- Multi-site scaling
- Production uptime SLAs
- Real-time streaming
- Mask R-CNN (deferred; YOLOv8 sufficient for prototype)

---

## Assumptions

1. Raspberry Pi 4 (4 GB RAM) can run YOLOv8n inference in acceptable time (~1–3 s/image)
2. YOLOv8 model will be fine-tuned on a construction dataset (or a suitable pre-trained checkpoint used)
3. 4G USB modem connects to Pi via USB; NetworkManager handles routing
4. Daily capture = one image per day at a configured time (e.g., 07:00)
5. Thumbnails compressed to JPEG quality 60 at 320×240 px ≈ 15–30 KB each
6. Cloud server is a VPS or cloud VM (e.g., AWS EC2 t3.micro, ~free tier)
7. Cloud database is SQLite for prototype (upgrade to PostgreSQL for production)
8. Pi runs Raspberry Pi OS (64-bit), Python 3.11+

---

## Decision Log

### D1 — Architecture Style: Monolithic Pi + Simple Cloud REST API

**Decided:** Use a single Python process on Pi (cron + sync daemon) + FastAPI cloud backend with SQLite  
**Alternatives considered:**
- Distributed queue (RabbitMQ): overkill for single-site prototype
- Hybrid Pi web server (Flask local + cloud): dual sync state complexity

**Why chosen:** Fastest path to working end-to-end prototype within 4-month timeline. Fewest moving parts.

---

### D2 — Connectivity Strategy: Ping-Based Opportunistic Sync

**Decided:** Background daemon pings `8.8.8.8` every 5 minutes. On success → batch-upload all unsynced records  
**Alternatives considered:**
- Manual USB export: requires human intervention
- Fixed-schedule sync: misses connectivity windows

**Why chosen:** Fully autonomous. Pi detects connectivity restoration and syncs without manual intervention.

---

### D3 — AI Model: YOLOv8n for Edge Inference (Mask R-CNN deferred)

**Decided:** Use YOLOv8n (nano) for edge inference on Pi 4  
**Alternatives considered:**
- Mask R-CNN: too heavy for Pi 4 without GPU
- YOLOv8s/m: larger variants if accuracy insufficient

**Why chosen:** YOLOv8n runs on CPU, documented Raspberry Pi support. mAP@50 = 0.953 target achievable with fine-tuning.

---

### D4 — Transmission Payload: Metadata + Annotated Thumbnail

**Decided:** Transmit JSON (timestamp, phase, element counts, progress %) + base64 JPEG thumbnail (320×240, Q60)  
**Alternatives considered:**
- Raw images: bandwidth-intensive, defeats purpose
- Metadata only: no visual verification

**Why chosen:** Lightweight + human-verifiable. Estimated ~20–30 KB per sync vs. ~5 MB raw image.

---

### D5 — Progress Metric: Phase Classification + Element Count

**Decided:** Phase inferred from dominant detected construction element classes. Progress % from element count vs. BIM expected count  
**Alternatives considered:**
- Spatial BIM overlay: requires GPS registration, complex for prototype
- Manual annotation: requires human dashboard input

**Why chosen:** Achievable from YOLOv8 output alone. Meaningful for project manager view.

---

## System Architecture

```
┌─────────────────────────────────────────────────┐
│              EDGE (Raspberry Pi 4)              │
│                                                 │
│  ┌──────────┐   ┌───────────┐   ┌───────────┐  │
│  │  capture │──▶│ inference │──▶│  storage  │  │
│  │ (camera) │   │ (YOLOv8n) │   │ (SQLite)  │  │
│  └──────────┘   └───────────┘   └───────────┘  │
│                                       │         │
│                               ┌───────▼───────┐ │
│                               │  sync_daemon  │ │
│                               │ (ping + HTTP) │ │
│                               └───────┬───────┘ │
└───────────────────────────────────────┼─────────┘
                         4G/LTE (when available)
                                        │
┌───────────────────────────────────────▼─────────┐
│                  CLOUD (FastAPI)                │
│                                                 │
│  POST /api/ingest  ──▶  SQLite  ──▶  GET /api/  │
│                                     dashboard/  │
└─────────────────────────────────────────────────┘
                                        │
                              ┌─────────▼─────────┐
                              │  Web Dashboard    │
                              │ (project managers)│
                              └───────────────────┘
```

---

## Data Flow

```
07:00 daily cron
  → capture.py takes photo → saves to /tmp/capture.jpg
  → inference.py loads YOLOv8n → predict(capture.jpg)
  → extract detections, count elements, classify phase
  → generate 320×240 annotated JPEG thumbnail (base64)
  → storage.py saves CaptureResult to SQLite (synced=False)

Every 5 minutes (background daemon):
  → ping 8.8.8.8
  → if success:
      → fetch all unsynced records from SQLite
      → POST /api/ingest/batch to cloud (JSON + thumbnails)
      → on 200 response: mark records synced=True in SQLite
  → if fail: wait 5 min, retry

Cloud API:
  → POST /api/ingest/batch → validate, store in cloud SQLite
  → GET /api/dashboard/latest → return most recent capture
  → GET /api/dashboard/history?days=30 → return time series
  → GET /api/dashboard/progress → current phase + element counts
```

---

## Sync Payload Schema

```json
{
  "site_id": "accra-site-01",
  "captures": [
    {
      "image_id": "uuid-v4",
      "timestamp": "2026-04-22T07:00:00Z",
      "phase": "framing",
      "detections": [
        {"class": "beam", "confidence": 0.87, "bbox": [x1, y1, x2, y2]},
        {"class": "column", "confidence": 0.91, "bbox": [x1, y1, x2, y2]}
      ],
      "element_counts": {"beam": 12, "column": 8},
      "bim_expected": {"beam": 15, "column": 10},
      "progress_percentage": 73.3,
      "thumbnail_base64": "base64-encoded-jpeg"
    }
  ]
}
```

---

## Component Responsibilities

| Component | File | Responsibility |
|-----------|------|----------------|
| Image capture | `edge/capture.py` | Pi Camera daily snapshot |
| AI inference | `edge/inference.py` | YOLOv8n predict, phase classify, thumbnail |
| Local storage | `edge/storage.py` | SQLite CRUD for CaptureResult |
| Sync daemon | `edge/sync_daemon.py` | Ping loop, batch upload, mark synced |
| Configuration | `edge/config.py` | All environment-driven settings |
| Cloud API | `cloud/main.py` | FastAPI app entrypoint |
| Ingest route | `cloud/routes/ingest.py` | POST /api/ingest/batch |
| Dashboard route | `cloud/routes/dashboard.py` | GET /api/dashboard/* |
| Cloud DB | `cloud/database.py` | SQLite setup + session |
| Pydantic models | `cloud/models.py` | Request/response validation |
