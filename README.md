# One Eye

**One Eye** is a local, two-stage AI safety surveillance desktop application that combines real-time **YOLOv8** object detection with **Qwen3-VL** (served locally via **Ollama**) for contextual violation verification.

Instead of firing false alarms on every raw bounding-box overlap, One Eye uses YOLO for fast continuous monitoring against user-defined restricted zones, then passes candidate frames to a Vision-Language Model (VLM) to confirm whether a real violation occurred before logging the event to SQLite and issuing spoken + visual alerts.

---

## Architecture

```mermaid
flowchart LR
    Cam["Webcam Feed\n(OpenCV)"] --> YOLO["YOLOv8 Detector\n(yolov8n.pt)"]
    YOLO --> Rules["Rule Engine\n(Zones + Cooldown)"]
    Rules -->|Candidate violation| Queue["VLM Queue"]
    Queue --> Qwen["Qwen3-VL Verifier\n(Ollama JSON mode)"]
    Qwen -->|Confirmed violation| DB["SQLite Logger\n(data/one_eye.db)"]
    Qwen -->|Confirmed violation| TTS["Voice Alert System\n(pyttsx3)"]
    Qwen -->|Confirmed violation| UI["Tkinter HMI Banner\n& Event Logs"]
    YOLO --> UI
```

### How It Works

1. **Live Surveillance (`camera_yolo_loop`)** — Captures frames from your camera, resizes them to `640×480`, and runs YOLOv8 object detection against the configured confidence threshold.
2. **Zone & Rule Evaluation (`RuleEngine` + `ZoneManager`)** — Checks whether the center point of any detected object's bounding box falls inside a mapped restricted zone matching an active rule, applying a per-rule cooldown to prevent spam.
3. **VLM Verification (`QwenVerifier`)** — Encodes the candidate frame as base64 JPEG and queries `qwen3-vl:4b` via Ollama, requesting a structured JSON verdict (`violation`, `severity`, `reason`, `message`).
4. **Alerting & Persistence (`AlertSystem` + `Database`)** — Confirmed violations trigger an on-screen color-coded alert banner (`ADVISORY` / `HIGH_RISK` / `CRITICAL`), a spoken TTS alert via a background worker thread, and a record in `data/one_eye.db`.

---

## Features

- **Real-time Detection** — Live webcam feed with bounding boxes and restricted zone overlays using YOLOv8 (`yolov8n.pt`, auto-downloaded on first launch).
- **VLM False-Positive Filtering** — Second-stage contextual verification using `qwen3-vl:4b` via Ollama.
- **Interactive Zone Mapping** — Capture a live frame and click-and-drag directly on the canvas to define restricted zones, persisted to `data/zones.json`.
- **Dynamic Rule Configuration** — Add or remove rules targeting any YOLO class label (e.g., `person`, `cell phone`, `car`), mapped zone, and severity level (`ADVISORY`, `HIGH_RISK`, `CRITICAL`), persisted to `data/rules.json`.
- **Spoken & Visual Alerts** — Offline text-to-speech announcements (`pyttsx3`) paired with a severity-colored HMI alert banner.
- **SQLite Event Logging** — Stores timestamps, rule names, severities, detected objects, zones, VLM reasoning, and operator alert messages.
- **Industrial HMI Interface** — Dark-theme Tkinter desktop UI with four views: Live Surveillance, Rule Config, Zone Mapping, and Event Logs.

---

## Project Structure

```text
One_eye/
├── main.py                      # Application entry point
├── requirements.txt             # Python dependencies
├── README.md                    # Documentation
├── .gitignore                   # Ignored caches, weights, and local runtime data
├── data/
│   └── rules.json               # Default safety rule configuration
│   # Runtime-generated (gitignored):
│   #   zones.json               # User-mapped restricted zone coordinates
│   #   one_eye.db               # SQLite violation log database
└── one_eye/
    ├── __init__.py              # Package metadata
    ├── config.py                # Centralized paths and system settings
    ├── core/
    │   ├── __init__.py
    │   ├── rule_engine.py       # Rule persistence & spatial violation checking
    │   └── zones.py             # Thread-safe restricted zone manager
    ├── services/
    │   ├── __init__.py
    │   ├── alerts.py            # Background text-to-speech alert worker
    │   ├── database.py          # Thread-safe SQLite logger
    │   └── vlm_verifier.py      # Qwen3-VL verification client (Ollama)
    └── ui/
        ├── __init__.py
        ├── app.py               # Main Tkinter HMI app & worker threads
        └── theme.py             # Industrial color palette & typography
```

---

## Prerequisites

- **Python** 3.9+
- **Webcam** (accessible at `CAMERA_INDEX`, default `0`)
- **[Ollama](https://ollama.com/)** installed locally with the `qwen3-vl:4b` model pulled
- **System packages (Linux only):**
  - `python3-tk` (for Tkinter GUI)
  - `espeak-ng` or `espeak` (for `pyttsx3` text-to-speech)

---

## Setup & Installation

### 1. Clone the repository

```bash
git clone https://github.com/himanshudubey159/One_eye.git
cd One_eye
```

### 2. Create a virtual environment and install dependencies

```bash
python -m venv .venv
# Linux / macOS
source .venv/bin/activate
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

### 3. Set up Ollama & Qwen3-VL

Start the Ollama server and pull/run the vision-language model:

```bash
ollama serve
```

In a second terminal:

```bash
ollama run qwen3-vl:4b
```

*(Once downloaded, you only need `ollama serve` running in the background while using One Eye.)*

### 4. Run One Eye

```bash
python main.py
```

On the first run, Ultralytics will automatically download `yolov8n.pt`.

---

## Usage Guide

1. **Zone Mapping** — Open **ZONE MAPPING**, click **CAPTURE SENSOR FRAME**, drag a rectangle over the restricted area, enter a Zone ID (e.g., `Zone A`), and click **COMMIT ZONE**.
2. **Rule Config** — Open **RULE CONFIG**, enter a rule name, target YOLO object label (default `person`), select your zone and severity level, and click **DEPLOY RULE**.
3. **Live Surveillance** — Return to **LIVE SURVEILLANCE** to watch live detections, zone overlays, and real-time alert banners.
4. **Event Logs** — Open **EVENT LOGS** and click **POLL LATEST** to inspect verified violations stored in SQLite.

---

## Configuration

All runtime paths and parameters live in [`one_eye/config.py`](one_eye/config.py):

| Setting | Default | Description |
| :--- | :--- | :--- |
| `YOLO_MODEL` | `"yolov8n.pt"` | Ultralytics YOLO weights file |
| `OLLAMA_MODEL` | `"qwen3-vl:4b"` | Ollama vision-language model name |
| `CAMERA_INDEX` | `0` | OpenCV video capture device index |
| `FRAME_WIDTH` | `640` | Resized frame & canvas width (px) |
| `FRAME_HEIGHT` | `480` | Resized frame & canvas height (px) |
| `COOLDOWN_SECONDS` | `5.0` | Minimum interval between triggers per rule/zone |
| `CONFIDENCE_THRESHOLD` | `0.5` | Minimum YOLO detection confidence |

---

## Troubleshooting

- **Ollama / Qwen errors in console** — Ensure `ollama serve` is running and `qwen3-vl:4b` is pulled (`ollama list`).
- **No camera feed** — Verify your webcam isn't in use by another app and try changing `CAMERA_INDEX` in `one_eye/config.py` (e.g., `1`).
- **No voice output on Linux** — Install `espeak-ng` (`sudo apt-get install espeak-ng`).
- **`ModuleNotFoundError: No module named 'tkinter'`** — On Debian/Ubuntu, install `sudo apt-get install python3-tk`.
