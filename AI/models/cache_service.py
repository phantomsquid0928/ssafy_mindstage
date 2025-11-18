from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, Optional

from redis.asyncio import Redis

logger = logging.getLogger(__name__)

_REDIS_CLIENT: Optional[Redis] = None


def _build_redis_client() -> Redis:
    url = os.getenv("REDIS_URL")
    if url:
        return Redis.from_url(url, decode_responses=True)

    host = os.getenv("REDIS_HOST", "127.0.0.1")
    port = int(os.getenv("REDIS_PORT", "6379"))
    db = int(os.getenv("REDIS_DB", "0"))
    password = os.getenv("REDIS_PASSWORD") or None

    return Redis(
        host=host,
        port=port,
        db=db,
        password=password,
        decode_responses=True,
    )


def get_redis_client() -> Redis:
    global _REDIS_CLIENT
    if _REDIS_CLIENT is None:
        _REDIS_CLIENT = _build_redis_client()
        logger.info(
            "Redis client initialized (host=%s, port=%s, db=%s).",
            _REDIS_CLIENT.connection_pool.connection_kwargs.get("host"),
            _REDIS_CLIENT.connection_pool.connection_kwargs.get("port"),
            _REDIS_CLIENT.connection_pool.connection_kwargs.get("db"),
        )
    return _REDIS_CLIENT


async def store_resume_summary(
    interview_id: str,
    summary_payload: Dict[str, Any],
    *,
    ttl_seconds: Optional[int] = None,
) -> str:
    """
    인터뷰 요약 정보를 Redis에 저장한다.

    Key 형식: interview:{interview_id}:p1_summary
    """
    if not interview_id:
        raise ValueError("interview_id is required to store resume summary.")

    client = get_redis_client()
    key = f"interview:{interview_id}:p1_summary"
    value = json.dumps(summary_payload, ensure_ascii=False)
    await client.set(key, value, ex=ttl_seconds)
    logger.info("Stored resumeSummaryInfo into Redis (key=%s, ttl=%s).", key, ttl_seconds)
    return key


async def fetch_resume_summary(interview_id: str) -> Optional[Dict[str, Any]]:
    """Redis에 저장된 인터뷰 요약 정보를 가져온다."""
    if not interview_id:
        return None

    client = get_redis_client()
    key = f"interview:{interview_id}:p1_summary"
    data = await client.get(key)
    if not data:
        return None
    try:
        return json.loads(data)
    except json.JSONDecodeError:
        logger.warning("Malformed resume summary payload for key=%s", key)
        return None

