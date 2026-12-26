"""Asynchronous text-to-speech alert notification service."""

import queue
import threading

import pyttsx3


class AlertSystem:
    def __init__(self):
        self.tts_queue = queue.Queue()
        self.thread = threading.Thread(target=self._tts_worker, daemon=True)
        self.thread.start()

    def _tts_worker(self):
        # pyttsx3 needs to be initialized inside the thread that uses it
        try:
            engine = pyttsx3.init()
            engine.setProperty("rate", 150)
        except Exception as e:
            print(f"[TTS Init Error] {e}")
            return

        while True:
            try:
                message = self.tts_queue.get()
                if message is None:
                    break
                engine.say(message)
                engine.runAndWait()
            except Exception as e:
                print(f"[TTS Error] {e}")

    def trigger_alert(self, severity, message):
        prefix = ""
        if severity == "CRITICAL":
            prefix = "Critical alert! "
        elif severity == "HIGH_RISK":
            prefix = "Warning! "

        self.tts_queue.put(prefix + message)
