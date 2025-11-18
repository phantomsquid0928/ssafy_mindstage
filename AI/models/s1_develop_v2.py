from __future__ import annotations

"""
S1 단계 v2 프롬프트를 생성하는 헬퍼 모듈.

프롬프트만으로 정책을 반영하기 때문에 입력/출력 스키마는 기존 s1 로직과 동일하게 유지된다.
"""

from collections import Counter
from dataclasses import dataclass
import textwrap
from typing import Any, Dict, Iterable, List, Sequence, Tuple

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
    summary_system: str
    summary_user: str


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
    if normalized in {"HIGH", "HIGH_POTENTIAL", "HIGH POTENTIAL", "STRICT"}:
        return "HIGH"
    if normalized in {"LOW", "LOW_POTENTIAL", "LOW POTENTIAL", "LAX"}:
        return "LOW"
    return "LOW"


def _compose_slot_instructions(
    *,
    n_required: int,
    tech_flag: str,
    capability_summary: Dict[str, Any],
) -> Tuple[str, List[str]]:
    """Q1~Q5 지시문을 텍스트 블록으로 작성하고 계획 리스트를 반환한다."""
    instructions: List[str] = []

    if n_required >= 1:
        instructions.append("Q1: Ice Breaking. Ask for a crisp self-definition as a developer. No follow-up.")

    if n_required >= 2:
        instructions.append(
            f"Q2: Dynamic Behavioral. Attack the weakest competency ({capability_summary['weakest']}). "
            "Force 1 follow-up to verify objective reflection."
        )

    if n_required >= 3:
        if tech_flag == "HIGH":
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
        if tech_flag == "HIGH":
            q4_directive = "Trace implementation detail, trade-offs, and scalability layers across 3 follow-ups."
        else:
            q4_directive = "Check CS fundamentals broadly across 3 follow-ups without tunneling on one stack."
        instructions.append(
            f"Q4: Technical Deep Dive. Ask about the hardest technical challenge. {q4_directive}"
        )

    if n_required >= 5:
        if tech_flag == "HIGH":
            q5_directive = "Vision & culture-fit closing question (e.g., 5-year architecture impact)."
        else:
            q5_directive = "Retrospective final appeal (e.g., lessons learned, overlooked strengths)."
        instructions.append(f"Q5: Closing. {q5_directive}")

    if not instructions:
        return "Slot Directives:\n- (n_required not provided)", instructions
    return "\n- ".join(["Slot Directives:"] + instructions), instructions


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
    ordered_caps = " -> ".join(capability_summary["ordered"])

    system_prompt = textwrap.dedent(
        """
        You orchestrate S1 interviews for software developers.
        Output a numbered list of Korean interview questions (one per line, <=150 characters, end with '?').
        Do not include explanations, labels, English words, or follow-up counts in the output.
        Always mirror the provided slot directives and capability focus.
        """
    ).strip()

    slot_instructions_text, slot_plan = _compose_slot_instructions(
        n_required=max(1, n_required),
        tech_flag=normalized_flag,
        capability_summary=capability_summary,
    )

    capability_table = capability_summary["table"]

    cache_requirements = textwrap.dedent(
        f"""
        [T1 Cache Requirements]
        - JD Keywords: 추출된 필수/우대 기술과 자격 요건을 2~3개로 정리해 질문에 반영.
        - Resume Specs: 학력, 경력 연차, 핵심 프로젝트, 사용 기술을 요약하고 질문에서 활용.
        - Job Role: {role_name} 역할 기준으로 질문 톤과 기술 난이도를 정렬.
        - NCS Ranking: 약→강 순위({ordered_caps})를 기반으로 Q2/Q3 타겟을 선택.
        - Tech_Potential: {normalized_flag} 상태를 저장해 꼬리 질문 전략과 Q5 유형을 결정.
        - JD Match Score: JD와 이력서 키워드 일치도를 판단해 직무 적합도 관련 질문을 강화.
        """
    ).strip()

    user_prompt = textwrap.dedent(
        f"""
        Interview Role: {role_name}
        Tech Potential Flag: {normalized_flag}

        Capability Ranking (1 = weakest):
        {capability_table}

        {slot_instructions_text}

        Job Description:
        {jd_text}

        {cache_requirements}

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
        6) Keep the tone conversational; do not spoon-feed hints or prescribe answer structure (no metric/step-by-step cues).
        """
    ).strip()

    summary_payload = _build_summary_payload(
        jd_text=jd_text,
        resume_text=resume_text,
        role_name=role_name,
        capability_summary=capability_summary,
        tech_potential=normalized_flag,
        slot_plan=slot_plan,
    )

    summary_system, summary_user = _build_summary_prompts(
        role_name=role_name,
        tech_potential=normalized_flag,
        capability_summary=capability_summary,
        jd_text=jd_text,
        resume_text=resume_text,
        qna_text=qna_text,
        slot_plan=slot_plan,
    )

    return PromptPayload(
        system=system_prompt,
        user=user_prompt,
        summary_system=summary_system,
        summary_user=summary_user,
    )


def _build_summary_prompts(
    *,
    role_name: str,
    tech_potential: str,
    capability_summary: Dict[str, Any],
    jd_text: str,
    resume_text: str,
    qna_text: str,
    slot_plan: Sequence[str],
) -> Tuple[str, str]:
    summary_system = textwrap.dedent(
        """
        You are an assistant that summarizes interview context into structured JSON.
        Output valid JSON only, without explanations. Keys must be exactly:
        {
          "jobRole": string,
          "techPotential": "HIGH" | "LOW",
          "ncsRanking": [string, ...],
          "weakestCapability": string,
          "strongestCapability": string,
          "jdKeywords": [string],
          "resumeSpecs": {
            "highlights": [string],
            "skills": [string]
          },
          "jdMatchScore": number,
          "slotPlan": [string]
        }
        - Extract jdKeywords and skills as lowercase tokens (max 6 each).
        - jdMatchScore is a float between 0 and 1 estimating overlap between JD keywords and resume skills.
        - highlights should be concise bullet sentences about experience/projects.
        """
    ).strip()

    slot_plan_text = "\n".join(slot_plan)
    summary_user = textwrap.dedent(
        f"""
        Role: {role_name}
        Tech Potential: {tech_potential}
        Capability Ranking (weak -> strong): {', '.join(capability_summary['ordered'])}
        Weakest: {capability_summary['weakest']}
        Strongest: {capability_summary['strongest']}

        Slot Plan:
        {slot_plan_text}

        Job Description:
        {jd_text}

        Resume (annotated):
        {resume_text}

        Previous Q&A (annotated):
        {qna_text}
        """
    ).strip()

    return summary_system, summary_user

