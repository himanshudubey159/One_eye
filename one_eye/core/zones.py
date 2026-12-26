"""Thread-safe restricted zone storage backed by JSON."""

import json
import threading
from pathlib import Path

from one_eye import config


class ZoneManager:
    def __init__(self, file_path=None):
        self.file_path = Path(file_path) if file_path else config.ZONES_FILE
        self.zones = {}
        self.lock = threading.Lock()
        self.load_zones()

    def load_zones(self):
        with self.lock:
            if self.file_path.exists():
                try:
                    with open(self.file_path, "r", encoding="utf-8") as f:
                        self.zones = json.load(f)
                except Exception:
                    self.zones = {}

    def save_zones(self):
        with self.lock:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.file_path, "w", encoding="utf-8") as f:
                json.dump(self.zones, f, indent=4)

    def add_zone(self, name, x1, y1, x2, y2):
        with self.lock:
            self.zones[name] = {"x1": x1, "y1": y1, "x2": x2, "y2": y2}
        self.save_zones()

    def delete_zone(self, name):
        with self.lock:
            if name in self.zones:
                del self.zones[name]
                removed = True
            else:
                removed = False
        if removed:
            self.save_zones()

    def get_zones(self):
        with self.lock:
            return dict(self.zones)
