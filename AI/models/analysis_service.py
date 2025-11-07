"""
Analysis service for interview end (s3) endpoint.

Computes:
1. Intent scores (5 NCS competencies) averaged across all sentences
2. Emotion labels for each sentence (uncertain=0, positive=1, negative=2)
3. Overall report text combining scores, labels, and LLM analysis
"""
import logging
from typing import Dict, Any, List
from pathlib import Path
import os
import asyncio
from functools import lru_cache

logger = logging.getLogger(__name__)

# Global model cache with thread-safe lazy loading
_MODEL_CACHE = {"intent": None, "emotion": None, "tokenizer": None, "label_map": None}
_MODEL_LOCK = asyncio.Lock()

@lru_cache(maxsize=1)
def _get_model_paths():
    """Cache model paths computation."""
    repo_root = Path(__file__).resolve().parents[2]
    intent_model_path = os.getenv(
        "INTENT_MODEL_PATH",
        str(repo_root / "ai" / "v1_code" / "using_custom_models" / "model_intent_quantized.pt")
    )
    intent_label_map_path = os.getenv(
        "INTENT_LABEL_MAP_PATH",
        str(repo_root / "ai" / "v1_code" / "using_custom_models" / "label_map.txt")
    )
    return intent_model_path, intent_label_map_path

async def _ensure_models_loaded():
    """Async-safe model loading with global cache."""
    if _MODEL_CACHE["intent"] is not None:
        return
    
    async with _MODEL_LOCK:
        # Double-check after acquiring lock
        if _MODEL_CACHE["intent"] is not None:
            return
        
        # Load models in thread pool to avoid blocking event loop
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _load_models_sync)

def _load_models_sync():
    """Synchronous model loading (runs in thread pool)."""
    if _MODEL_CACHE["intent"] is not None:
        return
    
    try:
        from . import intent_model as im
        from . import emotion_model as emo
        from kobert_transformers import get_tokenizer
        
        intent_model_path, intent_label_map_path = _get_model_paths()
        
        logger.info("Loading intent and emotion models (thread pool)...")
        tokenizer = im.get_tokenizer()
        intent_model, label_map = im.load_quantized_model(intent_model_path, intent_label_map_path)
        
        _MODEL_CACHE.update({
            "intent": intent_model,
            "tokenizer": tokenizer,
            "label_map": label_map,
            "emotion": emo  # Store module reference for emotion analysis
        })
        logger.info("Models loaded successfully")
    except Exception as e:
        logger.exception(f"Failed to load models: {e}")
        raise

async def compute_intent_scores_and_emotion_labels(qna_history: List[Dict[str, str]]) -> tuple[Dict[str, int], List[Dict[str, int]]]:
    """
    Analyze all answers in qna_history (async-safe).
    
    Returns:
      scores: dict mapping each of 5 competencies to an averaged integer score (0-100 scale)
      labels: list of dicts, one per sentence, mapping sentence text to emotion int (0=uncertain, 1=positive, 2=negative)
    """
    try:
        # Ensure models are loaded
        await _ensure_models_loaded()
        
        intent_model = _MODEL_CACHE["intent"]
        tokenizer = _MODEL_CACHE["tokenizer"]
        label_map = _MODEL_CACHE["label_map"]
        emo = _MODEL_CACHE["emotion"]
        
        if not all([intent_model, tokenizer, label_map, emo]):
            raise RuntimeError("Models not loaded")
        
        # Run inference in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        scores, emotion_labels = await loop.run_in_executor(
            None,
            _compute_scores_sync,
            qna_history,
            intent_model,
            tokenizer,
            label_map,
            emo
        )
        
        return scores, emotion_labels
        
    except Exception as e:
        logger.exception(f"Failed to compute intent/emotion analysis: {e}")
        # Return default empty results
        default_scores = {
            "Communication": 0,
            "Teamwork_Leadership": 0,
            "Integrity": 0,
            "Adaptability": 0,
            "Job_Competency": 0,
        }
        return default_scores, []

def _compute_scores_sync(qna_history, intent_model, tokenizer, label_map, emo):
    """Synchronous scoring logic (runs in thread pool)."""
    from . import intent_model as im
    
    intent_probs_sum = {label_map[i]: 0.0 for i in range(len(label_map))}
    intent_count = 0
    emotion_labels = []
    
    for qa in qna_history:
        answer = qa.get("answer", "").strip()
        if not answer:
            continue
        
        # Split into sentences
        sentences = emo.split_sentences(answer)
        for sent in sentences:
            if not sent:
                continue
            
            # Intent analysis
            try:
                pred_label, conf, probs = im.predict_intent(intent_model, tokenizer, sent, label_map)
                for idx, prob_val in enumerate(probs):
                    intent_probs_sum[label_map[idx]] += float(prob_val)
                intent_count += 1
            except Exception as e:
                logger.warning(f"Intent prediction failed for sentence: {e}")
            
            # Emotion analysis
            try:
                sent_results, _ = emo.predict_sentences([sent])
                if sent_results:
                    emo_label_str = sent_results[0].get("pred_label", "uncertain")
                    # Map to int: uncertain=0, positive=1, negative=2
                    emo_int = {"uncertain": 0, "positive": 1, "negative": 2}.get(emo_label_str, 0)
                    emotion_labels.append({sent: emo_int})
            except Exception as e:
                logger.warning(f"Emotion prediction failed for sentence: {e}")
    
    # Average intent probabilities and scale to 0-100
    scores = {}
    if intent_count > 0:
        for comp, total_prob in intent_probs_sum.items():
            avg_prob = total_prob / intent_count
            scores[comp] = int(round(avg_prob * 100))
    else:
        # Default scores if no valid sentences
        for comp in intent_probs_sum.keys():
            scores[comp] = 0
    
    logger.info(f"Analysis: computed intent scores from {intent_count} sentences; {len(emotion_labels)} emotion labels")
    return scores, emotion_labels
        }
        return default_scores, []


def generate_final_report(
    scores: Dict[str, int],
    emotion_labels: List[Dict[str, int]],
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
            for item in emotion_labels:
                for sent, emo_int in item.items():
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
            for item in emotion_labels:
                for sent, emo_int in item.items():
                    emo_label = {0: "uncertain", 1: "positive", 2: "negative"}.get(emo_int, "uncertain")
                    emo_counts[emo_label] += 1
        
        total_sents = sum(emo_counts.values())
        positive_ratio = emo_counts["positive"] / total_sents if total_sents > 0 else 0
        negative_ratio = emo_counts["negative"] / total_sents if total_sents > 0 else 0
        
        # Build guidance for LLM based on thresholds
        performance_note = ""
        if avg_score >= 70:
            performance_note = "전반적으로 높은 역량 점수를 보임 (평균 70점 이상). 강점을 중심으로 긍정적 평가."
        elif avg_score >= 50:
            performance_note = "전반적으로 중간 수준의 역량 점수 (평균 50-70점). 균형잡힌 평가와 개선 방향 제시."
        else:
            performance_note = "전반적으로 낮은 역량 점수 (평균 50점 미만). 건설적인 피드백과 구체적 개선 방안 제시."
        
        emotion_note = ""
        if positive_ratio >= 0.6:
            emotion_note = "긍정적 감정 비율이 높음 (60% 이상). 자신감과 열정을 반영."
        elif negative_ratio >= 0.3:
            emotion_note = "부정적 감정 비율이 다소 높음 (30% 이상). 긴장도나 불안감 고려."
        else:
            emotion_note = "감정적으로 중립적이고 안정적인 답변."
        
        prompt = f"""
당신은 전문 면접 평가자입니다. 다음 데이터를 바탕으로 종합적인 면접 평가 보고서를 한국어로 작성하세요.

**NCS 역량 점수 (0-100):**
{scores_text}
평균 점수: {avg_score:.1f}
강점 역량: {', '.join(high_scores) if high_scores else '없음'}
개선 필요 역량: {', '.join(low_scores) if low_scores else '없음'}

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

다음 항목을 포함하여 작성하세요:
1. **종합 평가**: 역량 점수와 감정 분석을 종합하여 지원자의 전반적인 면접 수행 평가
2. **주요 강점**: 높은 점수를 받은 역량과 긍정적 측면
3. **개선 영역**: 낮은 점수를 받은 역량과 보완이 필요한 부분
4. **직무 적합성**: JD와 역량 점수를 고려한 적합도
5. **최종 추천**: 다음 단계 진행 여부 및 구체적 제안

전문적이고 건설적인 톤으로 작성하세요.
"""
        
        # Try using LLM (ChatOpenAI or fallback)
        from langchain.prompts import PromptTemplate
        from langchain.chains import LLMChain
        try:
            from . import question_model as qm
            llm = qm._get_openai_chat()
            if llm is None:
                raise RuntimeError("Chat model unavailable")
            template = PromptTemplate(input_variables=["prompt"], template="{prompt}")
            chain = LLMChain(llm=llm, prompt=template)
            report = chain.run(prompt=prompt)
            logger.info("Generated final report using LLM")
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
