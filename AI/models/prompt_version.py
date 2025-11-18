from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator, Optional

_PROMPT_VERSION_CTX: ContextVar[Optional[str]] = ContextVar(
    "S1_PROMPT_VERSION_CTX",
    default=None,
)


def get_prompt_version() -> Optional[str]:
    """현재 컨텍스트에 설정된 프롬프트 버전을 반환한다."""
    return _PROMPT_VERSION_CTX.get()


@contextmanager
def use_prompt_version(version: Optional[str]) -> Iterator[None]:
    """일시적으로 프롬프트 버전을 지정하는 컨텍스트 매니저."""
    token = None
    if version is not None:
        normalized = version.strip().lower()
        token = _PROMPT_VERSION_CTX.set(normalized)
    try:
        yield
    finally:
        if token is not None:
            _PROMPT_VERSION_CTX.reset(token)

