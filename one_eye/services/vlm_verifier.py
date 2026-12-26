"""Vision-Language Model (Qwen3-VL via Ollama) violation verifier."""

import base64
import json

import cv2
import ollama

from one_eye import config


class QwenVerifier:
    def __init__(self, model=None):
        self.model = model or config.OLLAMA_MODEL

    def verify_violation(self, frame, rule):
        try:
            # Encode frame to JPEG then base64
            _, buffer = cv2.imencode(".jpg", frame)
            img_b64 = base64.b64encode(buffer).decode("utf-8")

            prompt = f"""
            You are a safety verification system. Analyze this image and determine whether the configured safety violation actually exists.

            Rule: {rule['name']}
            Condition: {rule['object']} entered {rule['zone']}.

            Return ONLY valid JSON with no markdown formatting. The JSON must exactly match this structure:
            {{
                "violation": true/false,
                "severity": "{rule['severity']}",
                "reason": "Brief explanation of what you see.",
                "message": "Alert message to speak to the operator."
            }}
            Do not invent objects that are not visibly present.
            """

            response = ollama.chat(
                model=self.model,
                messages=[{
                    "role": "user",
                    "content": prompt,
                    "images": [img_b64],
                }],
                format="json",
            )

            result_text = response["message"]["content"]
            return json.loads(result_text)

        except Exception as e:
            print(f"[QWEN ERROR] {e}")
            return {"violation": False, "reason": f"VLM Error: {e}"}
