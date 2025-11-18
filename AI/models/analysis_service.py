"""s3 엔드포인트용 비동기 분석 서비스.

수행 내용:
1. 모든 문장에 대한 5대 NCS 역량 점수(평균)
2. 문장별 감정 라벨(uncertain=0, positive=1, negative=2)
3. 점수/라벨/LLM 분석을 결합한 종합 리포트 텍스트

비동기 안전성:
 - 모델은 한 번만 로드해 전역 캐시에 보관
 - 로딩·추론은 스레드 풀에서 실행해 이벤트 루프 블로킹 방지
 - 동시 요청도 동일 모델을 안전하게 공유
"""
import logging
from typing import Dict, Any, List, Tuple
from pathlib import Path
import os
import asyncio
from concurrent.futures import ThreadPoolExecutor

logger = logging.getLogger(__name__)

# 비동기 안전한 지연 로딩을 위한 전역 캐시와 락
_MODEL_CACHE: Dict[str, Any] = {}
_MODEL_LOCK = asyncio.Lock()
_EXECUTOR: ThreadPoolExecutor | None = None

def _get_executor() -> ThreadPoolExecutor:
    global _EXECUTOR
    if _EXECUTOR is None:
        # 양자화 모델은 CPU 부하가 적으므로 작은 풀을 사용
        _EXECUTOR = ThreadPoolExecutor(max_workers=int(os.getenv("ANALYSIS_WORKERS", "4")))
    return _EXECUTOR

def _load_models_sync() -> Dict[str, Any]:
    """동기 방식으로 모델과 토크나이저를 로드한다.
    intent_model, emotion_model, tokenizer, label_map을 담은 dict를 반환한다.
    """
    from . import intent_model as im
    from . import emotion_model as emo
    repo_root = Path(__file__).resolve().parents[2]
    intent_model_path = os.getenv(
        "INTENT_MODEL_PATH",
        str(repo_root / "ai" / "v1_code" / "using_custom_models" / "model_intent_v2_quantized.pt")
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
    """비동기 안전한 지연 로더. 모델을 단 한 번만 로드하도록 보장한다."""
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
    """CPU 바운드 추론 로직(동기). 스레드 풀에서 실행."""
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
        
        # 전체 답변을 analyze_paragraph로 처리(효율적)
        # 의도 분석
        try:
            # analyze_paragraph는 문장별 결과 리스트를 반환
            intent_results = im.analyze_paragraph(model, tokenizer, answer, label_map)
            for result in intent_results:
                # 역량 점수 계산을 위해 확률 누적
                probs = result['probabilities']
                for idx, prob_val in enumerate(probs):
                    intent_probs_sum[label_map[idx]] += float(prob_val)
                intent_count += 1
                try:
                    # 선택적 디버그: 상위 2개 의도를 로그로 출력
                    top2 = result.get('top2')
                    if top2:
                        logger.debug("Top-2 intents for sentence: %s", ", ".join(f"{lbl}={val:.2f}" for lbl, val in top2))
                except Exception:
                    pass
        except Exception as e:
            logger.warning(f"Intent prediction failed for answer: {e}")
        
        # 감정 분석 - 답변을 문장 리스트로 전달
        try:
            sentences = emo.split_sentences(answer)
            sent_results, _ = emo.predict_sentences(sentences)
            for sent_result in sent_results:
                emo_label_str = sent_result.get("pred_label", "uncertain")
                emo_int = {"uncertain": 0, "positive": 1, "negative": 2}.get(emo_label_str, 0)
                emotion_labels.append(emo_int)
        except Exception as e:
            logger.warning(f"Emotion prediction failed for answer: {e}")

    scores: Dict[str, int] = {}
    if intent_count > 0:
        for comp, total_prob in intent_probs_sum.items():
            avg_prob = total_prob / intent_count
            scores[comp] = int(round(avg_prob * 100)) // 20
    else:
        for comp in intent_probs_sum.keys():
            scores[comp] = 0
    logger.info(f"Analysis: computed intent scores from {intent_count} sentences; {len(emotion_labels)} emotion labels")
    return scores, emotion_labels

async def compute_intent_scores_and_emotion_labels(qna_history: List[Dict[str, str]]) -> tuple[Dict[str, int], List[int]]:
    """의도 점수와 감정 라벨을 계산하는 비동기 진입점.

    Returns:
      (scores, labels)
        scores: 역량명 -> 0-100 정수
        labels: 감정 라벨 리스트(0=uncertain, 1=positive, 2=negative)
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
    점수·감정 라벨·LLM 분석을 결합해 텍스트 리포트를 생성한다.
    
    report 필드에 넣기 적합한 문자열 요약을 반환한다.
    """
    try:
        # LLM 프롬프트 구성(점수는 0-5 스케일)
        scores_text = "\n".join(f"- {k}: {v}/5" for k, v in scores.items())
        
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
        
        # 0-5 스케일에 맞춰 LLM 컨텍스트용 지표 계산
        avg_score = sum(scores.values()) / len(scores) if scores else 0
        high_scores = [k for k, v in scores.items() if v >= 4]  # 4-5: 높은 역량
        low_scores = [k for k, v in scores.items() if v <= 2]   # 0-2: 개선 필요
        
        emo_counts = {"uncertain": 0, "positive": 0, "negative": 0}
        if emotion_labels:
            for emo_int in emotion_labels:
                emo_label = {0: "uncertain", 1: "positive", 2: "negative"}.get(emo_int, "uncertain")
                emo_counts[emo_label] += 1
        
        total_sents = sum(emo_counts.values())
        positive_ratio = emo_counts["positive"] / total_sents if total_sents > 0 else 0
        negative_ratio = emo_counts["negative"] / total_sents if total_sents > 0 else 0
        
        # 0-5 기준에 따라 LLM 안내 문구 작성
        performance_note = ""
        if avg_score >= 4.0:
            performance_note = "전반적으로 높은 역량 점수를 보임 (평균 4점 이상). 강점을 중심으로 긍정적 평가."
        elif avg_score >= 3.0:
            performance_note = "전반적으로 중간 수준의 역량 점수 (평균 3-4점). 균형잡힌 평가와 개선 방향 제시."
        else:
            performance_note = "전반적으로 낮은 역량 점수 (평균 3점 미만). 건설적인 피드백과 구체적 개선 방안 제시."
        
        emotion_note = ""
        if positive_ratio >= 0.6:
            emotion_note = "긍정적 감정 비율이 높음 (60% 이상). 자신감과 열정을 반영."
        elif negative_ratio >= 0.3:
            emotion_note = "부정적 감정 비율이 다소 높음 (30% 이상). 긴장도나 불안감 고려."
        else:
            emotion_note = "감정적으로 중립적이고 안정적인 답변."
        
        # 프롬프트 설명: system_prompt는 NCS 신입 평가 원칙을 안내하고,
        # user_prompt는 점수/감정/JD/QnA를 채워 450~500자 리포트를 요청한다.
        system_prompt = (
            "당신은 NCS(국가직무능력표준) 기반 면접 평가 전문가입니다. "
            "역량 점수, 감정 분석, 직무 설명을 종합하여 전문적이고 건설적인 면접 평가 보고서를 한국어로 작성합니다.\n\n"
            "평가 컨텍스트:\n"
            "- 지원자는 신입/newcomer로 지원한 후보자입니다\n"
            "- 평가 기준은 신입 수준에 맞춰져야 하며, 잠재력과 학습 능력을 중시합니다\n"
            "- 광범위한 실무 경험보다는 기본 역량, 태도, 성장 가능성을 평가합니다\n\n"
            "평가 원칙:\n"
            "- 객관적이고 구체적이어야 하며, 실행 가능한 피드백을 제공해야 합니다\n"
            "- 신입 수준에서의 강점과 개선점을 명확히 구분합니다\n"
            "- 즉시 투입 가능 여부보다는 교육 후 성장 가능성에 초점을 맞춥니다"
        )
        
        user_prompt = f"""다음 데이터를 바탕으로 종합적인 면접 평가 보고서를 작성하세요:

**점수 (0-5 scale):**
{scores_text}
평균 점수: {avg_score:.1f}/5
강점 역량 (4점 이상): {', '.join(high_scores) if high_scores else '없음'}
개선 필요 역량 (2점 이하): {', '.join(low_scores) if low_scores else '없음'}

**점수 해석 가이드:**
- 5점: 탁월한 수준 (Excellent)
- 4점: 우수한 수준 (Good)
- 3점: 보통 수준 (Average)
- 2점: 개선 필요 (Below Average)
- 1점: 크게 부족 (Poor)
- 0점: 평가 불가 또는 관련 답변 없음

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

다음 항목을 포함하여 작성하되, 450-500자로 적어줘.
**종합 평가**: 역량 점수와 감정 분석을 종합하여 지원자의 전반적인 면접 수행 평가
단, 다음 내용을 추가해서
1. **주요 강점**: 높은 점수(4점 이상)를 받은 역량과 긍정적 측면
2. **개선 영역**: 낮은 점수(2점 이하)를 받은 역량과 보완이 필요한 부분
"""
        
        # 올바른 메시지 구조로 LLM 호출을 시도
        try:
            from . import question_model as qm
            llm = qm._get_openai_chat()
            if llm is None:
                raise RuntimeError("Chat model unavailable")
            
            # 채팅 메시지 포맷 사용
            from langchain.schema import SystemMessage, HumanMessage
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt)
            ]
            
            response = llm(messages)
            report = response.content if hasattr(response, 'content') else str(response)
            logger.info("Generated final report using LLM")
            return report
        except Exception as e:
            logger.warning(f"LLM report generation failed, using fallback: {e}")
            # 실패 시 기본 텍스트 리포트로 대체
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
