"""Centralized paths and runtime configuration for One Eye."""

from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

RULES_FILE = DATA_DIR / "rules.json"
ZONES_FILE = DATA_DIR / "zones.json"
DB_PATH = DATA_DIR / "one_eye.db"

# Model settings
YOLO_MODEL = "yolov8n.pt"       # Auto-downloads YOLOv8 nano weights on first run
OLLAMA_MODEL = "qwen3-vl:4b"    # Vision-Language Model served via Ollama

# Camera & detection settings
CAMERA_INDEX = 0
FRAME_WIDTH = 640
FRAME_HEIGHT = 480
COOLDOWN_SECONDS = 5.0
CONFIDENCE_THRESHOLD = 0.5
