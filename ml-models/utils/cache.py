"""
JSON-file cache for geocoding results.
Thread-safe writes.
"""
import json
import os
import threading
from typing import Optional, Any
from utils.logger import get_logger

log = get_logger("Cache")

class JSONCache:
    """Persistent key-value cache backed by a JSON file."""
    def __init__(self, filepath: str):
        self.filepath = filepath
        self._lock = threading.Lock()
        self._data: dict = {}
        self._load()

    # internal
    def _load(self):
        if os.path.exists(self.filepath):
            with open(self.filepath, "r", encoding="utf-8") as f:
                self._data = json.load(f)

            log.info(f"V - Cache loaded: {len(self._data)} entries from {self.filepath}!")
        else:
            self._data = {}
            log.info(f"V - Cache file not found — creating {self.filepath}!")

    def _save(self):
        os.makedirs(os.path.dirname(self.filepath) or ".", exist_ok=True)

        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)

    # public API
    def get(self, key: str) -> Optional[Any]:
        return self._data.get(key)

    def set(self, key: str, value: Any):
        with self._lock:
            self._data[key] = value
            self._save()

    def has(self, key: str) -> bool:
        return key in self._data

    def size(self) -> int:
        return len(self._data)