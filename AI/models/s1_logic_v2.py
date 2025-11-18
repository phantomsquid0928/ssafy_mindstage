from __future__ import annotations

"""
S1 단계 v2 프롬프트를 생성하는 헬퍼 모듈.

프롬프트만으로 정책을 반영하기 때문에 입력/출력 스키마는 기존 s1 로직과 동일하게 유지된다.
"""

from collections import Counter
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Sequence
import textwrap

CANONICAL_CAPABILITIES: Sequence[str] = (
    "Job_Competency",
    "Problem_Solving",
    "System_Design",
    "Communication",
    "Teamwork_Leadership",
    "Integrity",
    "Adaptability",
)


@dataclass(slots=True)
class PromptPayload:
    """LLM 호출에 사용할 system/user 프롬프트 페어."""

    system: str
    user: str


def _flatten_analysis_blobs(sources: Iterable[Any]) -> List[Dict[str, Any]]:
    """중첩 리스트 형태의 분석 결과를 평탄화한다."""
    flattened: List[Dict[str, Any]] = []
    for item in sources or []:
        if isinstance(item, list):
            flattened.extend(_flatten_analysis_blobs(item))
            continue
        if isinstance(item, dict):
            flattened.append(item)
    return flattened


def _rank_capabilities(resume_analysis: Iterable[Any], qna_analysis: Iterable[Any]) -> Dict[str, Any]:
    """의도(intent) 빈도를 기반으로 역량 순위를 계산한다."""
    counts: Counter[str] = Counter()
    for blob in _flatten_analysis_blobs([resume_analysis, qna_analysis]):
        intent = (blob.get("intent") or "").strip()
        if not intent:
            continue
        counts[intent] += 1

    ordered = sorted(
        CANONICAL_CAPABILITIES,
        key=lambda capability: (counts.get(capability, 0), capability),
    )

    # 모델이 추론한 기타 intent도 표에 포함되도록 추가
    for extra_intent in counts:
        if extra_intent not in ordered:
            ordered.append(extra_intent)

    weakest = ordered[0] if ordered else "Job_Competency"
    second_weakest = ordered[1] if len(ordered) > 1 else weakest
    strongest = ordered[-1] if ordered else "Communication"

    table_lines = [
        f"{idx+1}. {name} (signals={counts.get(name, 0)})"
        for idx, name in enumerate(ordered[:7])
    ]

    return {
        "ordered": ordered,
        "weakest": weakest,
        "second_weakest": second_weakest,
        "strongest": strongest,
        "table": "\n".join(table_lines) if table_lines else "No annotated capability signals detected.",
    }


def _normalize_flag(flag: str | None) -> str:
    """Tech_Potential 문자열을 정규화한다."""
    normalized = (flag or "").strip().upper()
    if normalized not in {"STRICT", "LAX"}:
        return "LAX"
    return normalized


def _compose_slot_instructions(
    *,
    n_required: int,
    tech_flag: str,
    capability_summary: Dict[str, Any],
) -> str:
    """Q1~Q5 지시문을 텍스트 블록으로 작성한다."""
    instructions: List[str] = []

    if n_required >= 1:
        instructions.append("Q1: Ice Breaking. Ask for a crisp self-definition as a developer. No follow-up.")

    if n_required >= 2:
        instructions.append(
            f"Q2: Dynamic Behavioral. Attack the weakest competency ({capability_summary['weakest']}). "
            "Force 1 follow-up to verify objective reflection."
        )

    if n_required >= 3:
        if tech_flag == "STRICT":
            instructions.append(
                f"Q3: Dynamic Behavioral. Probe the second weakest competency ({capability_summary['second_weakest']}). "
                "Require 1 follow-up to validate recovery plans."
            )
        else:
            instructions.append(
                f"Q3: Dynamic Behavioral. Spotlight the strongest competency ({capability_summary['strongest']}). "
                "Do not schedule a follow-up; let the candidate highlight the win."
            )

    if n_required >= 4:
        if tech_flag == "STRICT":
            q4_directive = "Trace implementation detail, trade-offs, and scalability layers across 3 follow-ups."
        else:
            q4_directive = "Check CS fundamentals broadly across 3 follow-ups without tunneling on one stack."
        instructions.append(
            f"Q4: Technical Deep Dive. Ask about the hardest technical challenge. {q4_directive}"
        )

    if n_required >= 5:
        if tech_flag == "STRICT":
            q5_directive = "Vision & culture-fit closing question (e.g., 5-year architecture impact)."
        else:
            q5_directive = "Retrospective final appeal (e.g., lessons learned, overlooked strengths)."
        instructions.append(f"Q5: Closing. {q5_directive}")

    return "\n- ".join(["Slot Directives:"] + instructions) if instructions else "Slot Directives:\n- (n_required not provided)"


def build_s1_prompt_payload(
    *,
    jd_text: str,
    resume_text: str,
    qna_text: str,
    resume_analysis: Iterable[Any] | None,
    qna_analysis: Iterable[Any] | None,
    n_required: int,
    tech_flag: str | None = None,
    role_name: str = "developer",
) -> PromptPayload:
    """주어진 컨텍스트를 기반으로 S1 v2 프롬프트를 구성한다."""
    capability_summary = _rank_capabilities(resume_analysis or [], qna_analysis or [])
    normalized_flag = _normalize_flag(tech_flag)

    system_prompt = textwrap.dedent(
        """
        You orchestrate S1 interviews for software developers.
        Output a numbered list of Korean interview questions (one per line, <=150 characters, end with '?').
        Do not include explanations, labels, English words, or follow-up counts in the output.
        Always mirror the provided slot directives and capability focus.
        """
    ).strip()

    slot_instructions = _compose_slot_instructions(
        n_required=max(1, n_required),
        tech_flag=normalized_flag,
        capability_summary=capability_summary,
    )

    capability_table = capability_summary["table"]

    user_prompt = textwrap.dedent(
        f"""
        Interview Role: {role_name}
        Tech Potential Flag: {normalized_flag}

        Capability Ranking (1 = weakest):
        {capability_table}

        {slot_instructions}

        Job Description:
        {jd_text}

        Resume with annotations:
        {resume_text}

        Prior Q&A with annotations:
        {qna_text}

        Requirements:
        1) Ground every question in the JD, resume, or Q&A evidence.
        2) Use annotations (intent/emotion) to justify why the competency is weak or strong.
        3) Avoid repeating topics that have already been fully covered unless the directive explicitly demands follow-up.
        4) The written question itself must not contain parentheses, intent/emotion labels, or follow-up counts.
        5) If data is missing, infer the best approximation and keep the question actionable.
        """
    ).strip()

    return PromptPayload(system=system_prompt, user=user_prompt)

