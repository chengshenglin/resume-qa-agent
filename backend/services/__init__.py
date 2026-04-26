from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict

import redis

from core.config import settings

RESUME_COUNTER_KEY = "hermes:promotion:resume_count"
LAST_PROMOTION_AT_KEY = "hermes:promotion:last_run_at"
_LOCAL_FALLBACK_STATE: Dict[str, Any] = {
    RESUME_COUNTER_KEY: 0,
    LAST_PROMOTION_AT_KEY: None,
}


def _utc_now_iso() -> str:
    return datetime.utcnow().isoformat()


def _get_redis_client():
    try:
        return redis.from_url(settings.redis_url, decode_responses=True)
    except Exception:
        return None


def record_resume_upload(trigger_threshold: int) -> Dict[str, Any]:
    """Increment resume ingestion counter and decide whether promotion should run."""
    client = _get_redis_client()
    if client is not None:
        try:
            count = int(client.incr(RESUME_COUNTER_KEY))
            should_trigger = count >= trigger_threshold
            return {
                "storage": "redis",
                "count": count,
                "threshold": trigger_threshold,
                "should_trigger": should_trigger,
            }
        except Exception:
            pass

    _LOCAL_FALLBACK_STATE[RESUME_COUNTER_KEY] = int(_LOCAL_FALLBACK_STATE[RESUME_COUNTER_KEY]) + 1
    count = int(_LOCAL_FALLBACK_STATE[RESUME_COUNTER_KEY])
    return {
        "storage": "local",
        "count": count,
        "threshold": trigger_threshold,
        "should_trigger": count >= trigger_threshold,
    }


def should_run_fallback(fallback_hours: int) -> bool:
    """Return True if no promotion has run within fallback_hours."""
    client = _get_redis_client()
    now = datetime.utcnow()
    if client is not None:
        try:
            value = client.get(LAST_PROMOTION_AT_KEY)
            if not value:
                return True
            last = datetime.fromisoformat(value)
            return now - last >= timedelta(hours=fallback_hours)
        except Exception:
            pass

    local_value = _LOCAL_FALLBACK_STATE.get(LAST_PROMOTION_AT_KEY)
    if not local_value:
        return True
    try:
        last = datetime.fromisoformat(str(local_value))
    except Exception:
        return True
    return now - last >= timedelta(hours=fallback_hours)


def mark_promotion_executed(consumed_count: int = 0) -> None:
    """Mark promotion run time and reduce consumed resume counter."""
    now_iso = _utc_now_iso()
    client = _get_redis_client()
    if client is not None:
        try:
            pipe = client.pipeline()
            if consumed_count > 0:
                current = int(client.get(RESUME_COUNTER_KEY) or 0)
                next_value = max(0, current - consumed_count)
                pipe.set(RESUME_COUNTER_KEY, next_value)
            pipe.set(LAST_PROMOTION_AT_KEY, now_iso)
            pipe.execute()
            return
        except Exception:
            pass

    if consumed_count > 0:
        current = int(_LOCAL_FALLBACK_STATE.get(RESUME_COUNTER_KEY) or 0)
        _LOCAL_FALLBACK_STATE[RESUME_COUNTER_KEY] = max(0, current - consumed_count)
    _LOCAL_FALLBACK_STATE[LAST_PROMOTION_AT_KEY] = now_iso
