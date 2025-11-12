"""Async analysis service for interview end (s3) endpoint.

Computes:
1. Intent scores (5 NCS competencies) averaged across all sentences
2. Emotion labels for each sentence (uncertain=0, positive=1, negative=2)
3. Overall report text combining scores, labels, and LLM analysis

This version is async-safe:
 - Models are loaded once and cached globally
 - Loading and inference run in thread pool executors to avoid blocking the event loop
 - Multiple concurrent requests share the same loaded models safely
"""
import logging
from typing import Dict, Any, List, Tuple
from pathlib import Path
import os
import asyncio
from concurrent.futures import ThreadPoolExecutor

logger = logging.getLogger(__name__)

# Global cache & lock for async-safe lazy loading
_MODEL_CACHE: Dict[str, Any] = {}
_MODEL_LOCK = asyncio.Lock()
_EXECUTOR: ThreadPoolExecutor | None = None

def _get_executor() -> ThreadPoolExecutor:
    global _EXECUTOR
    if _EXECUTOR is None:
        # Create a small pool; quantized models are light CPU tasks
        _EXECUTOR = ThreadPoolExecutor(max_workers=int(os.getenv("ANALYSIS_WORKERS", "4")))
    return _EXECUTOR

def _load_models_sync() -> Dict[str, Any]:
    """Synchronous part: import and load models + tokenizer.
    Returns a dict containing intent_model, emotion_model module refs, tokenizer, label_map.
    """
    from . import intent_model as im
    from . import emotion_model as emo
    repo_root = Path(__file__).resolve().parents[2]
    intent_model_path = os.getenv(
        "INTENT_MODEL_PATH",
        str(repo_root / "ai" / "v1_code" / "using_custom_models" / "model_intent_quantized.pt")
    )
    intent_label_map_path = os.getenv(
        "INTENT_LABEL_MAP_PATH",
        str(repo_root / "ai" / "v1_code" / "using_custom_models" / "label_map.txt")
    )
    tokenizer = im.get_tokenizer()
    model, label_map = im.load_quantized_model(intent_model_path, intent_label_map_path)
    return {
        "intent_model": model,
        "intent_label_map": label_map,
        "tokenizer": tokenizer,
        "intent_mod": im,
        "emotion_mod": emo,
    }

async def _ensure_models_loaded() -> Dict[str, Any]:
    """Async-safe lazy loader. Ensures models are loaded exactly once."""
    if _MODEL_CACHE:
        return _MODEL_CACHE
    async with _MODEL_LOCK:
        if _MODEL_CACHE:
            return _MODEL_CACHE
        loop = asyncio.get_event_loop()
        start = loop.time()
        cache = await loop.run_in_executor(_get_executor(), _load_models_sync)
        _MODEL_CACHE.update(cache)
        dur = loop.time() - start
        try:
            labels_preview = list(cache["intent_label_map"].values()) if isinstance(cache["intent_label_map"], dict) else cache["intent_label_map"]
        except Exception:
            labels_preview = "<unknown labels>"
        logger.info(f"Analysis models loaded in {dur:.3f}s; intent labels={labels_preview}")
    return _MODEL_CACHE

def _compute_scores_sync(cache: Dict[str, Any], qna_history: List[Dict[str, str]]) -> Tuple[Dict[str, int], List[int]]:
    """Synchronous CPU-bound inference logic. Run in thread pool."""
    im = cache["intent_mod"]
    emo = cache["emotion_mod"]
    model = cache["intent_model"]
    tokenizer = cache["tokenizer"]
    label_map = cache["intent_label_map"]

    intent_probs_sum = {label_map[i]: 0.0 for i in range(len(label_map))}
    intent_count = 0
    emotion_labels: List[int] = []

    for qa in qna_history:
        answer = (qa.get("answer") or "").strip()
        if not answer:
            continue
        sentences = emo.split_sentences(answer)
        for sent in sentences:
            if not sent:
                continue
            # Intent
            try:
                pred_label, conf, probs = im.predict_intent(model, tokenizer, sent, label_map)
                for idx, prob_val in enumerate(probs):
                    intent_probs_sum[label_map[idx]] += float(prob_val)
                intent_count += 1
            except Exception as e:
                logger.warning(f"Intent prediction failed for sentence: {e}")
            # Emotion
            try:
                sent_results, _ = emo.predict_sentences([sent])
                if sent_results:
                    emo_label_str = sent_results[0].get("pred_label", "uncertain")
                    emo_int = {"uncertain": 0, "positive": 1, "negative": 2}.get(emo_label_str, 0)
                    emotion_labels.append(emo_int)
            except Exception as e:
                logger.warning(f"Emotion prediction failed for sentence: {e}")

    scores: Dict[str, int] = {}
    if intent_count > 0:
        for comp, total_prob in intent_probs_sum.items():
            avg_prob = total_prob / intent_count
            scores[comp] = int(round(avg_prob * 100))
    else:
        for comp in intent_probs_sum.keys():
            scores[comp] = 0
    logger.info(f"Analysis: computed intent scores from {intent_count} sentences; {len(emotion_labels)} emotion labels")
    return scores, emotion_labels

async def compute_intent_scores_and_emotion_labels(qna_history: List[Dict[str, str]]) -> tuple[Dict[str, int], List[int]]:
    """Async entrypoint for computing intent scores and emotion labels.

    Returns:
      (scores, labels)
        scores: dict competency -> 0-100 int
        labels: list of emotion ints (0=uncertain, 1=positive, 2=negative)
    """
    try:
        cache = await _ensure_models_loaded()
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(_get_executor(), _compute_scores_sync, cache, qna_history)
    except Exception as e:
        logger.exception(f"Failed to compute intent/emotion analysis: {e}")
        default_scores = {
            "Communication": 0,
            "Teamwork_Leadership": 0,
            "Integrity": 0,
            "Adaptability": 0,
            "Job_Competency": 0,
        }
        return default_scores, []


def generate_final_report(
    scores: Dict[str, int],
    emotion_labels: List[int],
    qna_history: List[Dict[str, str]],
    jd_text: str
) -> str:
    """
    Generate a textual report combining scores, emotion labels, and LLM analysis.
    
    Returns a string summary suitable for the 'report' field.
    """
    try:
        # Build prompt for LLM
        scores_text = "\n".join(f"- {k}: {v}/100" for k, v in scores.items())
        
        emotion_summary = f"{len(emotion_labels)} sentences analyzed"
        if emotion_labels:
            emo_counts = {"uncertain": 0, "positive": 0, "negative": 0}
            for emo_int in emotion_labels:
                emo_label = {0: "uncertain", 1: "positive", 2: "negative"}.get(emo_int, "uncertain")
                emo_counts[emo_label] += 1
            emotion_summary += f" (positive={emo_counts['positive']}, neutral={emo_counts['uncertain']}, negative={emo_counts['negative']})"
        
        qna_text = "\n".join(
            f"Q: {qa.get('question', '')}\nA: {qa.get('answer', '')}"
            for qa in qna_history
        )
        
        # Compute thresholds and indicators for LLM context
        avg_score = sum(scores.values()) / len(scores) if scores else 0
        high_scores = [k for k, v in scores.items() if v >= 70]
        low_scores = [k for k, v in scores.items() if v < 40]
        
        emo_counts = {"uncertain": 0, "positive": 0, "negative": 0}
        if emotion_labels:
            for emo_int in emotion_labels:
                emo_label = {0: "uncertain", 1: "positive", 2: "negative"}.get(emo_int, "uncertain")
                emo_counts[emo_label] += 1
        
        total_sents = sum(emo_counts.values())
        positive_ratio = emo_counts["positive"] / total_sents if total_sents > 0 else 0
        negative_ratio = emo_counts["negative"] / total_sents if total_sents > 0 else 0
        
        # Build guidance for LLM based on thresholds (1-5 scale mapping from 0-100)
        # 1점: 0-20, 2점: 21-40, 3점: 41-60, 4점: 61-80, 5점: 81-100
        performance_note = ""
        if avg_score >= 81:
            performance_note = "전반적으로 매우 높은 역량 (평균 81점 이상, 5점 수준). 전문적·신뢰도 최고 수준."
        elif avg_score >= 61:
            performance_note = "전반적으로 높은 역량 (평균 61-80점, 4점 수준). 설득력·자기 인식 뚜렷."
        elif avg_score >= 41:
            performance_note = "전반적으로 보통 수준 역량 (평균 41-60점, 3점 수준). 무난하나 깊이 부족."
        elif avg_score >= 21:
            performance_note = "전반적으로 낮은 역량 (평균 21-40점, 2점 수준). 성의는 있으나 흐릿한 인상."
        else:
            performance_note = "전반적으로 매우 낮은 역량 (평균 0-20점, 1점 수준). 준비 부족, 설득력 전무."
        
        emotion_note = ""
        if positive_ratio >= 0.6:
            emotion_note = "긍정적 감정 비율이 높음 (60% 이상). 자신감과 열정을 반영."
        elif negative_ratio >= 0.3:
            emotion_note = "부정적 감정 비율이 다소 높음 (30% 이상). 긴장도나 불안감 고려."
        else:
            emotion_note = "감정적으로 중립적이고 안정적인 답변."
        
        # Separate system and user prompts for clarity
        system_prompt = """당신은 NCS(국가직무능력표준) 기반 면접 평가 전문가입니다.

**평가 원칙:**
- 객관적이고 공정한 평가를 수행합니다
- 표준화된 1-5점 척도 기준을 일관되게 적용합니다
- 데이터(점수, 감정 분석, 답변 내용)를 종합하여 판단합니다

**표준화된 평가 기준 (1-5점 척도):**

각 역량 점수는 0-100점 스케일을 1-5점으로 변환하여 해석합니다:
- 1점 (0-20): 매우 낮음 - 핵심 전달 실패, 준비 부족
- 2점 (21-40): 낮음 - 성의는 있으나 구체성·깊이 부족
- 3점 (41-60): 보통 - 무난하나 깊이·주도성 부족
- 4점 (61-80): 높음 - 논리적·구체적, 설득력 있음
- 5점 (81-100): 매우 높음 - 전문적·구조적, 즉시 투입 가능 수준

**Communication (의사소통능력):**
- 5점: 질문 의도 완벽 파악, 구조적·설득적 서술, 행동·결과·의미를 논리로 연결
- 4점: 논리적 전개, 핵심 명확, 예시 적절, 자신의 경험으로 이유 설명
- 3점: 문장 구조 명확하나 단조로움, 논리 흐름 있으나 깊이 부족
- 2점: 말은 이어지지만 핵심 약함, 피상적 이해, 예시 부재
- 1점: 논리·맥락 단절, 핵심 전달 실패, 질문 이해 부족

**Teamwork_Leadership (팀워크·리더십):**
- 5점: 갈등 해결, 리더십, 조율, 격려 모두 포함, 협업의 본질을 스스로 해석
- 4점: 팀 내 역할과 기여 구체 설명, 협업 가치 이해, 조율 시도 명확
- 3점: 역할 설명 있으나 조율 언급 약함, 협업 과정 이해는 있으나 수동적
- 2점: 협업 언급은 있으나 구체 사례 없음, 참여보다 관찰 중심
- 1점: '나만 했다' 식 독단적 언급, 협업 가치를 이해 못함

**Integrity (성실·윤리·책임감):**
- 5점: 원칙과 책임을 지키며 성과 창출, 윤리·사명감이 행동 동기
- 4점: 어려움 속 책임감 강조, 원칙 지키며 결과 추구, 진정성 있는 태도
- 3점: 책임감 표현은 있으나 추상적, 상황 인식만, 자기 성찰 부족
- 2점: 책임감 언급은 하나 구체성 부족, 결과 중심, 진정성 약함
- 1점: 책임 회피, 불성실 표현, 결과보다 변명 중심 사고

**Adaptability (적응력·유연성):**
- 5점: 불확실한 변화 속에서 주도적으로 해결, 도전 기반의 자기 성장 논리
- 4점: 새로운 기술·환경에 적극 대응, 성장 중심 사고, 적극적 학습 태도
- 3점: 변화 언급은 있으나 구체 사례 부족, 적응은 하나 주도성 미약
- 2점: 변화 수용하나 수동적 태도, 주어진 환경에 순응형
- 1점: 변화에 부정적, 회피적 발언, 불확실성에 대한 두려움

**Job_Competency (직무역량):**
- 5점: 직무 기술과 기업 비전을 자연스럽게 연결, 고객 가치 중심의 사고 반영
- 4점: 실무 중심 기술 활용 명확, 지식→적용→성과의 논리 흐름
- 3점: 관련 경험 있음, 깊이 부족, 실무보단 이론 중심
- 2점: 기술·지식 나열, 응용력 부족, 표면적 이해
- 1점: 직무 관련성 없음, 단순 흥미 수준, 업무 이해도 결여"""
        
        user_prompt = f"""다음 면접 데이터를 바탕으로 종합적인 평가 보고서를 한국어로 작성하세요.

**지원자의 NCS 역량 점수 (0-100 스케일):**
{scores_text}
평균 점수: {avg_score:.1f}점
강점 역량 (61점 이상): {', '.join(high_scores) if high_scores else '없음'}
개선 필요 역량 (40점 이하): {', '.join(low_scores) if low_scores else '없음'}

**감정 분석:**
{emotion_summary}
긍정 비율: {positive_ratio:.1%}, 부정 비율: {negative_ratio:.1%}

**평가 가이드:**
- {performance_note}
- {emotion_note}

**직무 설명 (JD):**
{jd_text[:500]}

**면접 Q&A:**
{qna_text[:2000]}

위의 표준화된 평가 기준(1-5점 척도)을 참고하여 종합 평가 항목만 적되, 다른 모든 항목을 고려해 450-500자로 적어주세요.
1. **종합 평가**: 
   - 각 역량 점수를 1-5점 척도로 변환하여 해석 (예: 75점 = 4점 수준)
   - 역량 점수와 감정 분석을 종합한 전반적인 면접 수행 평가
   - 표준 기준에 따른 How(행동양상), Why(사고방식), Positive(긍정효과) 관점 반영

2. **주요 강점**: 
   - 61점 이상(4점 수준) 역량의 구체적 긍정 요소
   - 해당 기준표의 특징(논리성, 구체성, 진정성 등) 언급

3. **개선 영역**: 
   - 40점 이하(2점 이하) 역량의 보완 필요 사항
   - 표준 기준에서 부족한 요소(예시 부족, 깊이 부족 등) 명시

4. **직무 적합성**: 
   - JD와 Job_Competency 점수를 중심으로 적합도 평가
   - 즉시 투입 가능 여부 판단

5. **최종 추천**: 
   - 다음 단계 진행 여부 (합격/보류/불합격 수준 제안)
   - 구체적 개선 방향 또는 추가 면접 필요 여부

전문적이고 건설적인 톤으로 작성하되, 표준 평가 기준의 구체적 표현을 활용하세요."""
        
        # Use modern SystemMessage/HumanMessage pattern
        try:
            from langchain_core.messages import SystemMessage, HumanMessage
            from . import question_model as qm
            
            llm = qm._get_openai_chat()
            if llm is None:
                raise RuntimeError("Chat model unavailable")
            
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt)
            ]
            
            response = llm.invoke(messages)
            report = response.content
            logger.info("Generated final report using LLM with separated prompts")
            return report
        except Exception as e:
            logger.warning(f"LLM report generation failed, using fallback: {e}")
            # Fallback: basic text report
            fallback_report = f"""
면접 평가 보고서

**역량 점수:**
{scores_text}

**감정 분석:**
{emotion_summary}

**종합 평가:**
지원자는 전반적으로 안정적인 답변을 제공했습니다. 
각 역량 점수를 참고하여 추가 검토가 필요합니다.

**추천사항:**
다음 단계로 진행 가능합니다.
"""
            return fallback_report
            
    except Exception as e:
        logger.exception(f"Failed to generate final report: {e}")
        return "Report generation failed. Please review raw data."
