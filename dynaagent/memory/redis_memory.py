import os
import json
import logging
from typing import Dict, Any, Optional, List
from dynaagent.utils.config import settings

logger = logging.getLogger("dynaagent.memory.redis")

SECRET_KEYWORDS = {"api_key", "secret", "password", "token", "auth", "private_key"}

def sanitize_secrets(data: Any) -> Any:
    """
    Recursively redacts sensitive keys matching secret keywords before storing in memory.
    """
    if isinstance(data, dict):
        cleaned = {}
        for k, v in data.items():
            k_str = str(k).lower()
            if any(kw in k_str for kw in SECRET_KEYWORDS):
                cleaned[k] = "[REDACTED_SECRET]"
            else:
                cleaned[k] = sanitize_secrets(v)
        return cleaned
    elif isinstance(data, list):
        return [sanitize_secrets(item) for item in data]
    elif isinstance(data, str):
        if "sk-" in data or "bearer " in data.lower():
            return "[REDACTED_SECRET]"
    return data

class RedisMemoryManager:
    """
    Redis Short/Mid-Term Execution Memory Manager.
    Supports task-level & worker-level namespaces, TTL expiration, secret sanitization,
    and automatic fallback to fakeredis/in-memory storage if Redis server is unavailable.
    """
    def __init__(self, redis_url: Optional[str] = None):
        self.url = redis_url or settings.REDIS_URL
        self.client = None
        self.is_fallback = False
        self._in_memory_store: Dict[str, Any] = {}

        self._init_client()

    def _init_client(self):
        try:
            import redis
            r = redis.Redis.from_url(self.url, decode_responses=True, socket_timeout=1)
            r.ping()
            self.client = r
            logger.info("Connected to active Redis server at %s", self.url)
        except Exception as e:
            logger.warning("Could not connect to Redis (%s). Initializing fallback storage.", e)
            try:
                import fakeredis
                self.client = fakeredis.FakeStrictRedis(decode_responses=True)
                self.is_fallback = False
                logger.info("Using FakeRedis in-memory store.")
            except Exception:
                self.client = None
                self.is_fallback = True
                logger.info("Using internal Python dict fallback memory.")

    def _set_raw(self, key: str, value: Any, ttl: Optional[int] = None):
        sanitized = sanitize_secrets(value)
        val_str = json.dumps(sanitized) if not isinstance(sanitized, str) else sanitized

        if self.client:
            try:
                if ttl:
                    self.client.set(key, val_str, ex=ttl)
                else:
                    self.client.set(key, val_str)
                return
            except Exception as e:
                logger.warning("Redis set error for key '%s': %s", key, e)

        self._in_memory_store[key] = val_str

    def set(self, key: str, value: Any, ttl: Optional[int] = 3600):
        self._set_raw(key, value, ttl=ttl)

    def get(self, key: str) -> Optional[Any]:
        return self._get_raw(key)

    def _delete_raw(self, key: str):
        if self.client:
            try:
                self.client.delete(key)
            except Exception:
                pass
        self._in_memory_store.pop(key, None)

    def delete(self, key: str):
        self._delete_raw(key)

    def _get_raw(self, key: str) -> Optional[Any]:
        val_str = None
        if self.client:
            try:
                val_str = self.client.get(key)
            except Exception:
                pass
        if val_str is None:
            val_str = self._in_memory_store.get(key)

        if val_str is None:
            return None
        try:
            return json.loads(val_str)
        except Exception:
            return val_str

    def _delete_raw(self, key: str):
        if self.client:
            try:
                self.client.delete(key)
            except Exception:
                pass
        self._in_memory_store.pop(key, None)

    # --- Short-Term Memory Methods ---
    def save_short_term(self, task_id: str, arg2: Any, data: Optional[Any] = None, ttl: int = 3600, worker_id: Optional[str] = None):
        """
        Saves short-term execution memory under namespace: task:{task_id}:short_term
        Supports:
        - save_short_term(task_id, data, ttl=...)
        - save_short_term(task_id, key, data, ttl=..., worker_id=...)
        """
        if data is not None:
            key_name = arg2
            payload = data
        else:
            key_name = None
            payload = arg2

        if worker_id:
            key = f"worker:{worker_id}:short_term:{key_name}" if key_name else f"worker:{worker_id}:short_term"
        else:
            key = f"task:{task_id}:short_term:{key_name}" if key_name else f"task:{task_id}:short_term"

        self._set_raw(key, payload, ttl=ttl)

    def get_short_term(self, task_id: str, key: Optional[str] = None, worker_id: Optional[str] = None) -> Optional[Any]:
        if worker_id:
            k = f"worker:{worker_id}:short_term:{key}" if key else f"worker:{worker_id}:short_term"
        else:
            k = f"task:{task_id}:short_term:{key}" if key else f"task:{task_id}:short_term"
        res = self._get_raw(k)
        if res is None and key is not None and not worker_id:
            res = self._get_raw(f"task:{task_id}:short_term")
        return res if res is not None else {}

    def delete_short_term(self, task_id: str, key: Optional[str] = None, worker_id: Optional[str] = None):
        if worker_id:
            k = f"worker:{worker_id}:short_term:{key}" if key else f"worker:{worker_id}:short_term"
        else:
            k = f"task:{task_id}:short_term:{key}" if key else f"task:{task_id}:short_term"
        self._delete_raw(k)

    # --- Worker-Level Namespace Methods ---
    def save_worker_context(self, worker_id: str, context: Dict[str, Any], ttl: int = 1800):
        """
        Saves worker-specific context under namespace: worker:{worker_id}:context
        """
        key = f"worker:{worker_id}:context"
        self._set_raw(key, context, ttl=ttl)

    def get_worker_context(self, worker_id: str) -> Optional[Dict[str, Any]]:
        key = f"worker:{worker_id}:context"
        res = self._get_raw(key)
        return res if isinstance(res, dict) else {}

    # --- Mid-Term Memory Methods ---
    def save_mid_term(self, task_id: str, arg2: Any, data: Optional[Any] = None, ttl: int = 86400):
        """
        Saves mid-term execution memory (DAG state, history, intermediate results)
        under namespace: task:{task_id}:mid_term
        """
        if data is not None:
            key_name = arg2
            payload = data
        else:
            key_name = None
            payload = arg2
        key = f"task:{task_id}:mid_term:{key_name}" if key_name else f"task:{task_id}:mid_term"
        self._set_raw(key, payload, ttl=ttl)

    def get_mid_term(self, task_id: str, key: Optional[str] = None) -> Optional[Any]:
        k = f"task:{task_id}:mid_term:{key}" if key else f"task:{task_id}:mid_term"
        res = self._get_raw(k)
        if res is None and key is not None:
            res = self._get_raw(f"task:{task_id}:mid_term")
        return res if res is not None else {}


    # --- Namespace Cleanup Methods ---
    def delete_task_memory(self, task_id: str):
        """
        Purges all short-term & mid-term memory keys belonging to a task namespace.
        """
        pattern = f"task:{task_id}:*"
        keys_to_delete = []

        if self.client:
            try:
                keys_to_delete = self.client.keys(pattern)
            except Exception:
                pass

        for k in list(self._in_memory_store.keys()):
            if k.startswith(f"task:{task_id}:"):
                keys_to_delete.append(k)

        for k in set(keys_to_delete):
            self._delete_raw(k)

        logger.info("Purged task memory namespace for task '%s'", task_id)

    # --- Log Stream Helper Methods ---
    def append_log(self, session_id: str, log_entry: Dict[str, Any]):
        key = f"task:{session_id}:logs"
        sanitized = sanitize_secrets(log_entry)
        entry_str = json.dumps(sanitized)
        if self.client:
            try:
                self.client.rpush(key, entry_str)
                return
            except Exception:
                pass
        if key not in self._in_memory_store:
            self._in_memory_store[key] = []
        if isinstance(self._in_memory_store[key], list):
            self._in_memory_store[key].append(entry_str)

    def get_logs(self, session_id: str) -> List[Dict[str, Any]]:
        key = f"task:{session_id}:logs"
        raw_items = []
        if self.client:
            try:
                raw_items = self.client.lrange(key, 0, -1)
            except Exception:
                pass
        if not raw_items and isinstance(self._in_memory_store.get(key), list):
            raw_items = self._in_memory_store[key]

        logs = []
        for item in raw_items:
            try:
                logs.append(json.loads(item))
            except Exception:
                logs.append({"raw": item})
        return logs

    def set_working_context(self, session_id: str, context: Dict[str, Any]):
        self.save_short_term(session_id, context, ttl=7200)

    def get_working_context(self, session_id: str) -> Dict[str, Any]:
        return self.get_short_term(session_id) or {}

    # --- User-Level Isolated Namespaces ---
    def save_user_memory(self, user_id: str, data: Dict[str, Any], ttl: int = 604800):
        """
        Saves user-specific AI memory under namespace: user:{user_id}:memory
        """
        key = f"user:{user_id}:memory"
        self._set_raw(key, data, ttl=ttl)

    def get_user_memory(self, user_id: str) -> Dict[str, Any]:
        key = f"user:{user_id}:memory"
        res = self._get_raw(key)
        return res if isinstance(res, dict) else {}

    def save_user_tasks(self, user_id: str, tasks: List[Dict[str, Any]], ttl: int = 3600):
        """
        Caches user-specific task list under namespace: user:{user_id}:tasks
        """
        key = f"user:{user_id}:tasks"
        self._set_raw(key, tasks, ttl=ttl)

    def get_user_tasks(self, user_id: str) -> List[Dict[str, Any]]:
        key = f"user:{user_id}:tasks"
        res = self._get_raw(key)
        return res if isinstance(res, list) else []

    def save_user_conversations(self, user_id: str, conversations: List[Dict[str, Any]], ttl: int = 3600):
        """
        Caches user-specific conversation summaries under namespace: user:{user_id}:conversations
        """
        key = f"user:{user_id}:conversations"
        self._set_raw(key, conversations, ttl=ttl)

    def get_user_conversations(self, user_id: str) -> List[Dict[str, Any]]:
        key = f"user:{user_id}:conversations"
        res = self._get_raw(key)
        return res if isinstance(res, list) else []

    def delete_user_namespace(self, user_id: str):
        """
        Purges all Redis keys belonging to a specific user namespace: user:{user_id}:*
        """
        prefix = f"user:{user_id}:"
        keys_to_delete = []

        if self.client:
            try:
                keys_to_delete = self.client.keys(f"{prefix}*")
            except Exception:
                pass

        for k in list(self._in_memory_store.keys()):
            if k.startswith(prefix):
                keys_to_delete.append(k)

        for k in set(keys_to_delete):
            self._delete_raw(k)

    # --- Auth Token Revocation Helpers ---
    def revoke_token_jti(self, jti: str, ttl: int = 86400):
        key = f"auth:revoked:{jti}"
        self._set_raw(key, {"revoked": True}, ttl=max(1, ttl))

    def is_token_jti_revoked(self, jti: str) -> bool:
        key = f"auth:revoked:{jti}"
        return self._get_raw(key) is not None
