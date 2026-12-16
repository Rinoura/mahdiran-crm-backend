import json
from typing import Any

import redis

from app.core.config import get_settings


class CacheClient:
    """Thin Redis wrapper that degrades silently when Redis is unavailable locally."""

    def __init__(self) -> None:
        settings = get_settings()
        try:
            self._client = redis.Redis.from_url(
                settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=1,
            )
            self._client.ping()
        except Exception:
            self._client = None

    def get_json(self, key: str) -> Any | None:
        if not self._client:
            return None
        try:
            raw = self._client.get(key)
            return json.loads(raw) if raw else None
        except Exception:
            return None

    def set_json(self, key: str, value: Any, ttl_seconds: int = 300) -> None:
        if not self._client:
            return
        try:
            self._client.setex(key, ttl_seconds, json.dumps(value, default=str))
        except Exception:
            return

    def delete_prefix(self, prefix: str) -> None:
        if not self._client:
            return
        try:
            for key in self._client.scan_iter(f"{prefix}*"):
                self._client.delete(key)
        except Exception:
            return


cache = CacheClient()
