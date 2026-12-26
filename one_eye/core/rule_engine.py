"""Safety rule storage and spatial violation evaluation."""

import json
import time
from pathlib import Path

from one_eye import config

DEFAULT_RULES = [
    {
        "name": "Restricted Zone Entry",
        "object": "person",
        "zone": "Zone A",
        "severity": "HIGH_RISK",
        "enabled": True,
    }
]


class RuleEngine:
    def __init__(self, file_path=None):
        self.file_path = Path(file_path) if file_path else config.RULES_FILE
        self.rules = []
        self.last_triggered = {}
        self.load_rules()

    def load_rules(self):
        if self.file_path.exists():
            try:
                with open(self.file_path, "r", encoding="utf-8") as f:
                    self.rules = json.load(f)
            except Exception:
                self.rules = []
        else:
            self.rules = [rule.copy() for rule in DEFAULT_RULES]
            self.save_rules()

    def save_rules(self):
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(self.rules, f, indent=4)

    def add_rule(self, name, obj, zone, severity):
        self.rules.append({
            "name": name,
            "object": obj,
            "zone": zone,
            "severity": severity,
            "enabled": True,
        })
        self.save_rules()

    def delete_rule(self, index):
        if 0 <= index < len(self.rules):
            self.rules.pop(index)
            self.save_rules()

    def check_violations(self, detections, zones_dict, cooldown):
        """
        Evaluate YOLO detections against enabled rules and active zones.

        detections: list of dicts {"label": str, "conf": float, "box": (x1, y1, x2, y2)}
        zones_dict: dict of zones {"Zone A": {"x1":..., "y1":..., "x2":..., "y2":...}}
        Returns a list of triggered rule dicts.
        """
        triggered = []
        current_time = time.time()

        for rule in self.rules:
            if not rule.get("enabled", False):
                continue

            target_obj = rule["object"]
            target_zone_name = rule["zone"]

            if target_zone_name not in zones_dict:
                continue

            z = zones_dict[target_zone_name]
            zx1, zy1, zx2, zy2 = z["x1"], z["y1"], z["x2"], z["y2"]

            for det in detections:
                if det["label"].lower() == target_obj.lower():
                    # Calculate center of bounding box
                    bx1, by1, bx2, by2 = det["box"]
                    cx = (bx1 + bx2) / 2
                    cy = (by1 + by2) / 2

                    # Check if center is inside the zone
                    if zx1 <= cx <= zx2 and zy1 <= cy <= zy2:
                        rule_key = f"{rule['name']}_{target_zone_name}"
                        last_time = self.last_triggered.get(rule_key, 0)

                        if current_time - last_time > cooldown:
                            self.last_triggered[rule_key] = current_time
                            triggered.append(rule)
                            break  # Only trigger once per frame per rule

        return triggered
