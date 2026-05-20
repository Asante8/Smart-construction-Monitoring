# Smart IoT-Based Construction Progress Monitoring System

**Final Year Project — Department of Computer Engineering, University of Ghana**  
**Authors:** Kwesi Agyepong Annan & Chioma Praise  
**Supervisor:** Dr. Nii Longdon Sowah  

---

## Overview

A two-part system that monitors construction site progress using a Raspberry Pi camera, on-device AI inference (YOLOv8n), and a FastAPI cloud backend:

```
Raspberry Pi                          Cloud Server
─────────────────────────────         ─────────────────────────
Pi Camera → YOLOv8n inference         FastAPI REST API
          → SQLite (offline buffer)   → SQLite database
          → 4G modem (when online) →  → Dashboard endpoints
          → Ping-based auto-sync
```

---

## Project Structure

```
smart-construction-monitor/
├── edge/                    # Runs on Raspberry Pi
│   ├── config.py            # All settings (env-driven)
│   ├── capture.py           # Pi Camera daily snapshot
│   ├── inference.py         # YOLOv8n inference engine
│   ├── storage.py           # SQLite local buffer
│   ├── sync_daemon.py       # Ping-based auto-sync to cloud
│   ├── main.py              # CLI entrypoint
│   └── tests/               # 38 unit tests
├── cloud/                   # Runs on cloud server / VPS
│   ├── main.py              # FastAPI app
│   ├── database.py          # SQLite setup
│   ├── models.py            # Pydantic v2 request/response models
│   └── routes/
│       ├── ingest.py        # POST /api/ingest/batch
│       └── dashboard.py     # GET /api/dashboard/*
│   └── tests/               # 21 unit tests
├── models/                  # Place YOLOv8 .pt model files here
├── data/                    # Auto-created: SQLite databases, captures
├── pyproject.toml
└── README.md
```

---

## Prerequisites

- **Python 3.11+**
- **[uv](https://docs.astral.sh/uv/)** — fast Python package manager

### Install uv

```bash
# Linux / macOS / Raspberry Pi OS
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# Verify installation
uv --version
```

---

## Installation

### 1. Clone or copy the project

```bash
cd ~/projects
# If using git:
git clone <your-repo-url> smart-construction-monitor
cd smart-construction-monitor

# Or just navigate to the folder if already there:
cd "smart-construction-monitor"
```

### 2. Create a virtual environment with uv

```bash
uv venv .venv
```

This creates a `.venv/` folder in the project directory.

### 3. Activate the virtual environment

```bash
# Linux / macOS / Raspberry Pi OS
source .venv/bin/activate

# Windows (Command Prompt)
.venv\Scripts\activate.bat

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
```

You should see `(.venv)` at the start of your terminal prompt.

### 4. Install dependencies

```bash
# Install all core dependencies (edge + cloud)
uv pip install -e .

# Install development/testing tools
uv pip install -e ".[dev]"

# On Raspberry Pi ONLY — also install Pi Camera support
uv pip install -e ".[edge]"
```

---

## Configuration (Environment Variables)

All settings are driven by environment variables with sensible defaults. Create a `.env` file or export them in your shell:

```bash
# Edge (Raspberry Pi) settings
export CLOUD_URL="http://your-cloud-server-ip:8000"
export SITE_ID="accra-site-01"
export MODEL_PATH="models/yolov8n.pt"
export DB_PATH="data/edge.db"
export PING_HOST="8.8.8.8"
export PING_INTERVAL="300"          # seconds between connectivity checks
export CAPTURE_HOUR="7"             # daily capture at 07:00
export CAPTURE_MINUTE="0"
export CONFIDENCE_THRESHOLD="0.5"   # YOLOv8 detection confidence minimum
```

---

## Running Tests

```bash
# Run all 59 tests
pytest

# Run with coverage report
pytest --cov=edge --cov=cloud --cov-report=term-missing

# Run only edge tests
pytest edge/tests/ -v

# Run only cloud tests
pytest cloud/tests/ -v
```

Expected output: **59 passed**

---

## Running the Cloud API

```bash
# Start the FastAPI cloud server
uvicorn cloud.main:app --host 0.0.0.0 --port 8000 --reload
```

The API will be available at:
- `http://localhost:8000` — API root
- `http://localhost:8000/docs` — Interactive Swagger UI (auto-generated)
- `http://localhost:8000/redoc` — ReDoc documentation

### API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/ingest/batch` | Receive batched inference results from Pi |
| `GET` | `/api/dashboard/latest?site_id=X` | Most recent capture for a site |
| `GET` | `/api/dashboard/history?site_id=X&days=30` | Capture history (last N days) |
| `GET` | `/api/dashboard/progress?site_id=X` | Current phase + progress percentage |

---

## Running the Edge Software (Raspberry Pi)

First, download the YOLOv8n model:

```bash
# The model auto-downloads on first use, or download manually:
python -c "from ultralytics import YOLO; YOLO('yolov8n.pt')"
# Then move it to the models/ folder:
mv yolov8n.pt models/yolov8n.pt
```

### Available commands

```bash
# Take one photo + run inference + save locally
python -m edge.main capture

# Check connectivity and sync any unsynced captures to cloud
python -m edge.main sync

# Run the sync daemon loop (blocks; checks every PING_INTERVAL seconds)
python -m edge.main daemon

# Capture + sync in one go (recommended for cron job)
python -m edge.main all
```

### Setting up the daily cron job on Raspberry Pi

```bash
# Open crontab editor
crontab -e

# Add this line to capture + sync every day at 07:00
0 7 * * * cd /home/pi/smart-construction-monitor && .venv/bin/python -m edge.main all >> logs/cron.log 2>&1

# Run the sync daemon in the background on boot (checks every 5 min)
@reboot cd /home/pi/smart-construction-monitor && .venv/bin/python -m edge.main daemon >> logs/daemon.log 2>&1
```

Create the logs directory first:

```bash
mkdir -p logs
```

---

## Development Workflow

```bash
# Format and lint code
ruff format .
ruff check .

# Run tests in watch mode (re-runs on file change)
pytest --tb=short -v

# Check all imports resolve correctly
python -c "import edge.storage; import edge.inference; import edge.sync_daemon; import cloud.main; print('All imports OK')"
```

---

## Deploying the Cloud API to a VPS

```bash
# On your VPS (Ubuntu / Debian):
sudo apt update && sudo apt install python3.11 python3-pip -y
curl -LsSf https://astral.sh/uv/install.sh | sh

# Upload project files (example with scp):
scp -r smart-construction-monitor/ user@your-vps-ip:~/

# SSH into VPS and install:
ssh user@your-vps-ip
cd ~/smart-construction-monitor
uv venv .venv
source .venv/bin/activate
uv pip install -e .

# Run with uvicorn (production):
uvicorn cloud.main:app --host 0.0.0.0 --port 8000

# Or as a background service using screen:
screen -S cloud-api
uvicorn cloud.main:app --host 0.0.0.0 --port 8000
# Press Ctrl+A then D to detach
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `ModuleNotFoundError: picamera2` | Only install on Raspberry Pi OS: `uv pip install -e "[edge]"` |
| `ModuleNotFoundError: ultralytics` | Run `uv pip install -e .` from the project root |
| `RuntimeError: Camera frame acquisition failed` | Check Pi Camera is enabled: `sudo raspi-config` → Interface Options → Camera |
| Sync never triggers | Confirm the Pi can reach `8.8.8.8`: `ping -c 1 8.8.8.8` |
| Cloud API returns 422 | Check your JSON payload matches the schema at `/docs` |
| YOLOv8 model not found | Download it: `python -c "from ultralytics import YOLO; YOLO('yolov8n.pt')"` then move to `models/` |

---

## License

University of Ghana — Final Year Project, 2026. All rights reserved.
