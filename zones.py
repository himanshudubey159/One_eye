import json
import os
import threading

class ZoneManager:
    def __init__(self, file_path="zones.json"):
        self.file_path = file_path
        self.zones = {}
        self.lock = threading.Lock()
        self.load_zones()

    def load_zones(self):
        with self.lock:
            if os.path.exists(self.file_path):
                try:
                    with open(self.file_path, 'r') as f:
                        self.zones = json.load(f)
                except Exception:
                    self.zones = {}

    def save_zones(self):
        with self.lock:
            with open(self.file_path, 'w') as f:
                json.dump(self.zones, f, indent=4)

    def add_zone(self, name, x1, y1, x2, y2):
        self.zones[name] = {"x1": x1, "y1": y1, "x2": x2, "y2": y2}
        self.save_zones()

    def delete_zone(self, name):
        if name in self.zones:
            del self.zones[name]
            self.save_zones()
            
    def get_zones(self):
        return self.zones
    