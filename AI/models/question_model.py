"""질문 생성 헬퍼 모듈.

이 모듈은 다음 요소를 포함하는 컨텍스트로부터 면접 질문을 생성한다:

- jd: str
- resume: list[dict]  -- 예시: [{"1_q": "질문"}, {"1_a": "답변"}, ...]
- qna: list[dict]     -- 예시: [{"question": "...", "answer": "..."}, ...]

LangChain + LLM이 설정되어 있으면 해당 경로를 사용하며,
사용 불가할 경우 규칙 기반의 결정적 생성기로 합리적인 질문을 만든다.
"""
from typing import Dict, Any, List, Optional
import json
import os
import re
from threading import Lock
import time
import logging
import requests
from pathlib import Path

from .s1_develop_v2 import build_s1_prompt_payload, PromptPayload
from .prompt_version import get_prompt_version

logger = logging.getLogger(__name__)

# HuggingFace HTTP 디버그 로그 과다 출력 억제
logging.getLogger("urllib3.connectionpool").setLevel(logging.WARNING)
logging.getLogger("transformers.tokenization_utils_base").setLevel(logging.WARNING)

# GMS API 게이트웨이용 자격 증명과 기본 URL 정규화
if os.getenv("GMS_KEY") and not os.getenv("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = os.environ["GMS_KEY"]
if not os.getenv("OPENAI_API_BASE"):
    os.environ["OPENAI_API_BASE"] = "https://gms.ssafy.io/gmsapi/api.openai.com/v1"

def _korean_ratio(text: str) -> float:
    """주어진 텍스트에서 한글 비율을 대략 계산한다."""
    if not text:
        return 0.0
    hangul = sum(1 for ch in text if '\uac00' <= ch <= '\ud7a3')
    return hangul / max(1, len(text))

# LangChain 임포트를 시도하되, 미설치 환경에서도 모듈을 사용할 수 있도록 처리
_HAS_LANGCHAIN = True
_HAS_CHAT = True
try:
    from langchain.prompts import PromptTemplate
    from langchain.chains import LLMChain
    # GMS 호환을 위해 LangChain 기반의 챗 모델을 우선 사용
    try:
        # 최신 통합 초기화 함수
        from langchain.chat_models import init_chat_model, ChatOpenAI  # type: ignore
    except Exception:
        # 최신 LangChain 구성에서의 provider 패키지 대체
        try:
            from langchain_openai import ChatOpenAI  # type: ignore
            init_chat_model = None  # type: ignore
        except Exception:
            # 구버전 호환: 해당 위치에 ChatOpenAI가 있었던 경우
            try:
                from langchain.chat_models import ChatOpenAI  # type: ignore
                init_chat_model = None  # type: ignore
            except Exception:
                _HAS_CHAT = False
    # GMS에 비권장되지만 최후 수단으로 레거시 LLM 임포트를 유지
    try:
        from langchain_community.llms import OpenAI  # type: ignore
    except Exception:
        try:
            from langchain.llms import OpenAI  # type: ignore
        except Exception:
            OpenAI = None  # type: ignore
except Exception:
    _HAS_LANGCHAIN = False
    _HAS_CHAT = False

# --- 싱글톤 캐시 정의 ---
_LLAMA_INSTANCE = None
_LLAMA_LOCK = Lock()
_OPENAI_LLM = None
_OPENAI_LOCK = Lock()
_OPENAI_CHAT = None
_OPENAI_CHAT_LOCK = Lock()

# --- 선택적 KoBERT 분석(감정 + 의도) ---
_KOBERT_ENABLE = os.getenv("KOBERT_ANALYSIS", "true").lower() == "true"
_INTENT_CACHE = {
    "loaded": False,
    "model": None,
    "tokenizer": None,
    "label_map": None,
}
_INTENT_LOCK = Lock()

def _safe_analyze_emotion(text: str) -> Dict[str, Any] | None:
    """KoBERT 감정 모델을 이용해 긍정/중립/부정을 분석한다.

    반환값은 {label: str, probs: {positive: float, neutral: float, negative: float}}
    형태이며 실패하거나 비활성화된 경우 None을 반환한다.
    """
    if not _KOBERT_ENABLE or not text:
        try:
            logger.info(
                f"KoBERT emotion skipped: enabled={_KOBERT_ENABLE}, has_text={bool(text)}"
            )
        except Exception:
            pass
        return None
    try:
        # 비활성 상태에서 불필요한 초기 비용을 줄이기 위해 지연 임포트
        from . import emotion_model as emo
        # 문장 분리기를 사용해 안정성을 높인다
        sents = emo.split_sentences(text) if hasattr(emo, "split_sentences") else [text]
        t_emo = time.perf_counter()
        sent_results, para = emo.predict_sentences(sents)  # type: ignore
        dur_emo = time.perf_counter() - t_emo
        if not para:
            # 대체 경로: 첫 결과를 이용해 집계
            res = sent_results[0] if sent_results else None
            if not res:
                return None
            # 라벨 보정(uncertain -> neutral)
            probs = res.get("probs", {})
            out = {
                "label": "neutral" if res.get("pred_label") in ("uncertain", "neutral") else res.get("pred_label"),
                "probs": {
                    "positive": float(probs.get("positive", 0.0)),
                    "neutral": float(probs.get("uncertain", probs.get("neutral", 0.0))),
                    "negative": float(probs.get("negative", 0.0)),
                },
            }
            try:
                lp = out["probs"]
                logger.info(
                    f"KoBERT emotion took {dur_emo:.3f}s: label={out['label']} (pos={lp.get('positive',0):.2f}, neu={lp.get('neutral',0):.2f}, neg={lp.get('negative',0):.2f})"
                )
            except Exception:
                pass
            return out
        # 문단 단위 요약 경로
        plabel = para.get("paragraph_pred_label")
        probs = para.get("paragraph_probs", {})
        out = {
            "label": "neutral" if plabel in ("uncertain", "neutral") else plabel,
            "probs": {
                "positive": float(probs.get("positive", 0.0)),
                "neutral": float(probs.get("uncertain", probs.get("neutral", 0.0))),
                "negative": float(probs.get("negative", 0.0)),
            },
        }
        try:
            lp = out["probs"]
            logger.info(
                f"KoBERT emotion took {dur_emo:.3f}s: label={out['label']} (pos={lp.get('positive',0):.2f}, neu={lp.get('neutral',0):.2f}, neg={lp.get('negative',0):.2f})"
            )
        except Exception:
            pass
        return out
    except Exception as e:
        logger.warning(f"KoBERT emotion analysis failed: {e}")
        return None

def _ensure_intent_loaded():
    if _INTENT_CACHE["loaded"]:
        return
    with _INTENT_LOCK:
        if _INTENT_CACHE["loaded"]:
            return
        try:
            from . import intent_model as im
            # 저장소 내 기본 경로 설정
            repo_root = Path(__file__).resolve().parents[2]
            model_path = os.getenv(
                "INTENT_MODEL_PATH",
                str(repo_root / "ai" / "v1_code" / "using_custom_models" / "model_intent_v2_quantized.pt"),
            )
            label_map_path = os.getenv(
                "INTENT_LABEL_MAP_PATH",
                str(repo_root / "ai" / "v1_code" / "using_custom_models" / "label_map.txt"),
            )
            t_load = time.perf_counter()
            tokenizer = im.get_tokenizer()  # type: ignore
            model, label_map = im.load_quantized_model(model_path, label_map_path)  # type: ignore
            load_dur = time.perf_counter() - t_load
            _INTENT_CACHE.update({
                "loaded": True,
                "model": model,
                "tokenizer": tokenizer,
                "label_map": label_map,
            })
            try:
                labels_preview = list(label_map.values()) if isinstance(label_map, dict) else label_map
            except Exception:
                labels_preview = "<unknown labels>"
            logger.info(f"KoBERT intent model loaded for question generation in {load_dur:.3f}s; labels={labels_preview}")
        except Exception as e:
            logger.warning(f"KoBERT intent model load failed: {e}")
            _INTENT_CACHE["loaded"] = False

def _safe_analyze_intent(text: str) -> Dict[str, Any] | None:
    """KoBERT 의도 모델로 의도 분포를 분석한다.

    {top_label: str, confidence: float, probs: {label: score, ...}} 형태의 딕셔너리를
    반환하며, 실패하거나 비활성화되면 None을 반환한다.
    
    참고: 단일 문장용 predict_intent() 대신 다문장 텍스트에 효율적인 analyze_paragraph()를 사용한다.
    """
    if not _KOBERT_ENABLE or not text:
        try:
            logger.info(
                f"KoBERT intent skipped: enabled={_KOBERT_ENABLE}, has_text={bool(text)}"
            )
        except Exception:
            pass
        return None
    try:
        _ensure_intent_loaded()
        if not _INTENT_CACHE["loaded"]:
            return None
        im = __import__(__name__.replace("question_model", "intent_model"), fromlist=['*'])
        model = _INTENT_CACHE["model"]
        tok = _INTENT_CACHE["tokenizer"]
        label_map = _INTENT_CACHE["label_map"]
        
        t_int = time.perf_counter()
        # 전체 텍스트를 analyze_paragraph에 전달(내부적으로 문장 분리 처리)
        results = im.analyze_paragraph(model, tok, text, label_map)  # type: ignore
        dur_int = time.perf_counter() - t_int
        
        # 모든 문장 결과를 합쳐 전체 의도를 계산
        if not results or len(results) == 0:
            return None
        
        # 문장이 하나면 해당 결과만 사용
        if len(results) == 1:
            res = results[0]
            probs_map = {label_map[i]: float(res['probabilities'][i]) for i in range(len(res['probabilities']))}
            out = {
                "top_label": res['intent'],
                "confidence": float(res['confidence']),
                "probs": probs_map,
                "top2": res['top2']
            }
        else:
            # 여러 문장일 때는 확률 평균으로 집계
            num_labels = len(label_map)
            avg_probs = [0.0] * num_labels
            for res in results:
                for i in range(num_labels):
                    avg_probs[i] += res['probabilities'][i]
            avg_probs = [p / len(results) for p in avg_probs]
            
            # 최고 라벨과 신뢰도를 계산
            max_idx = avg_probs.index(max(avg_probs))
            pred_label = label_map[max_idx]
            conf = avg_probs[max_idx]
            
            # 상위 2개 항목 구성
            sorted_indices = sorted(range(num_labels), key=lambda i: avg_probs[i], reverse=True)
            top2 = [(label_map[i], avg_probs[i]) for i in sorted_indices[:2]]
            
            probs_map = {label_map[i]: float(avg_probs[i]) for i in range(num_labels)}
            out = {"top_label": pred_label, "confidence": float(conf), "probs": probs_map, "top2": top2}
        
        try:
            top3 = sorted(out["probs"].items(), key=lambda x: x[1], reverse=True)[:3]
            logger.info(
                f"KoBERT intent took {dur_int:.3f}s ({len(results)} sentences): top={out['top_label']} conf={out['confidence']:.2f}; top3="
                + ", ".join(f"{k}={v:.2f}" for k, v in top3)
            )
        except Exception:
            pass
        return out
    except Exception as e:
        logger.warning(f"KoBERT intent analysis failed: {e}")
        return None

def _analyze_sentence_with_models(sentence: str) -> Dict[str, Any]:
    """한 문장을 감정·의도 모델로 분석한다.
    
    Returns:
        sentence, emotion, emotion_score, intent, intent_score, top2_intents 키를 가진 dict
    """
    result = {
        "sentence": sentence,
        "emotion": "neutral",
        "emotion_score": 0.0,
        "intent": "Unknown",
        "intent_score": 0.0,
        "top2_intents": []
    }
    
    # 감정 분석
    emo = _safe_analyze_emotion(sentence)
    if emo:
        result["emotion"] = emo.get("label", "neutral")
        probs = emo.get("probs", {})
        # 예측된 감정 라벨의 점수를 추출
        result["emotion_score"] = float(probs.get(result["emotion"], 0.0))
    
    # 의도 분석
    inten = _safe_analyze_intent(sentence)
    if inten:
        result["intent"] = inten.get("top_label", "Unknown")
        result["intent_score"] = float(inten.get("confidence", 0.0))
        result["top2_intents"] = inten.get("top2", [])
    
    return result


def _annotate_text_with_analysis(text: str) -> tuple[str, List[Dict[str, Any]]]:
    """문장을 감정·의도 분석 결과로 주석화한다.
    
    Args:
        text: 분석할 입력 텍스트(문단/답변 전체 가능)
        
    Returns:
        (annotated_text, analysis_list) 튜플
        - annotated_text: 인라인 주석이 포함된 텍스트
        - analysis_list: 통계용 분석 딕셔너리 리스트
        
    참고: KoBERT 문장 분리기를 활용하기 위해 전체 텍스트를 그대로 전달한다.
    사전 분할 방식은 BERT 호출을 불필요하게 증가시켰다.
    """
    if not text or not text.strip():
        return "", []
    
    # 전체 텍스트를 그대로 전달하여 KoBERT 내부 문장 분리를 활용
    # (정규식+emo.split_sentences로 이중 분할 시 과도한 BERT 호출 발생)
    analysis = _analyze_sentence_with_models(text)
    
    # 분석 결과는 전체 텍스트 기준이며, 하위 호환을 위해 리스트로 감싼다
    analysis_list = [analysis]
    
    # 전체 텍스트에 대한 주석 문자열 작성
    annotation = f"\\[emotion: {analysis['emotion']}, intent: {analysis['intent']}\\]"
    annotated_text = f"{text.strip()} {annotation}"
    
    return annotated_text, analysis_list


def _get_emotion_statistics(analysis_list: List[Dict[str, Any]]) -> Dict[str, Any]:
    """분석 리스트에서 감정 통계를 계산한다.
    
    Returns:
        most_positive, most_negative, average 및 문장 텍스트를 포함한 dict
    """
    if not analysis_list:
        return {
            "most_positive": 0.0,
            "most_positive_sentence": "",
            "most_negative": 0.0,
            "most_negative_sentence": "",
            "average": 0.0,
            "total_sentences": 0
        }
    
    # 감정 라벨을 점수(positive=1, neutral=0, negative=-1)에 매핑
    emotion_scores = []
    most_pos_idx = 0
    most_neg_idx = 0
    max_pos_score = -1.0
    max_neg_score = 2.0  # 최소값 탐색을 위해 큰 값으로 초기화
    
    for idx, analysis in enumerate(analysis_list):
        emotion = analysis["emotion"]
        score = analysis["emotion_score"]
        
        # 감정 점수 계산
        if emotion == "positive":
            sentiment = score
        elif emotion == "negative":
            sentiment = -score
        else:  # 중립인 경우
            sentiment = 0.0
        
        emotion_scores.append(sentiment)
        
        # 가장 긍정적인 문장을 추적
        if emotion == "positive" and score > max_pos_score:
            max_pos_score = score
            most_pos_idx = idx
        
        # 가장 부정적인 문장을 추적
        if emotion == "negative" and score > max_neg_score:
            max_neg_score = score
            most_neg_idx = idx
    
    # 평균 감정 점수 계산
    avg_sentiment = sum(emotion_scores) / len(emotion_scores) if emotion_scores else 0.0
    
    # 최종 점수와 대응 문장 도출
    most_pos_score = max_pos_score if max_pos_score >= 0 else 0.0
    most_neg_score = max_neg_score if max_neg_score < 2.0 else 0.0
    
    return {
        "most_positive": most_pos_score,
        "most_positive_sentence": analysis_list[most_pos_idx]["sentence"] if most_pos_score > 0 else "",
        "most_negative": most_neg_score,
        "most_negative_sentence": analysis_list[most_neg_idx]["sentence"] if most_neg_score > 0 else "",
        "average": avg_sentiment,
        "total_sentences": len(analysis_list)
    }


def _format_emotion_statistics(stats: Dict[str, Any]) -> str:
    """프롬프트에 포함할 수 있도록 감정 통계를 문자열로 포맷한다."""
    if not stats or stats["total_sentences"] == 0:
        return ""
    
    parts = ["Emotion Analysis Summary:"]
    
    if stats["most_positive"] > 0:
        parts.append(f"- Most Positive ({stats['most_positive']:.2f}): \"{stats['most_positive_sentence']}\"")
    
    if stats["most_negative"] > 0:
        parts.append(f"- Most Negative ({stats['most_negative']:.2f}): \"{stats['most_negative_sentence']}\"")
    
    parts.append(f"- Average Sentiment: {stats['average']:.2f}")
    parts.append(f"- Total Sentences: {stats['total_sentences']}")
    
    return "\n".join(parts)


def _get_llama_instance():
    """지연 초기화 방식으로 llama-cpp Llama 인스턴스를 생성·캐시한다."""
    global _LLAMA_INSTANCE
    if _LLAMA_INSTANCE is not None:
        return _LLAMA_INSTANCE
    with _LLAMA_LOCK:
        if _LLAMA_INSTANCE is not None:
            return _LLAMA_INSTANCE
        from pathlib import Path
        from llama_cpp import Llama

        # 모델 경로 결정: 환경 변수를 우선하고, 없으면 공통 폴더에서 Qwen/Yi/Llama/Mistral을 탐색
        model_path = os.getenv("LOCAL_LLM_MODEL", "mistral-7b-instruct-v0.1.Q4_K_M.gguf")
        mp = Path(model_path)
        repo_root = Path(__file__).resolve().parents[2]
        if not mp.exists():
            # 동일한 파일명을 가진 경로를 순회
            direct_candidates = [
                repo_root / "models" / mp.name,
                repo_root / "ai" / "model_test" / mp.name,
                repo_root / mp.name,
            ]
            for c in direct_candidates:
                if c.exists():
                    mp = c
                    break
        if not mp.exists():
            # 더 적합한 한국어 모델(Qwen) 또는 instruct gguf 자동 탐색
            search_dirs = [repo_root / "ai" / "model_test", repo_root / "models", repo_root]
            found = None
            for d in search_dirs:
                try:
                    for f in d.glob("*.gguf"):
                        name = f.name.lower()
                        if "qwen" in name and "instruct" in name:
                            found = f
                            break
                    if found:
                        break
                except Exception:
                    pass
            if found:
                mp = found
            else:
                # 처음 실행 시 Hugging Face에서 다운로드 시도
                try:
                    from huggingface_hub import hf_hub_download
                    repo_id = os.getenv("HF_GGUF_REPO", "Qwen/Qwen2.5-7B-Instruct-GGUF")
                    filename = os.getenv("HF_GGUF_FILE", "qwen2.5-7b-instruct.Q4_K_M.gguf")
                    local_dir = repo_root / "ai" / "model_test"
                    local_dir.mkdir(parents=True, exist_ok=True)
                    logger.info(f"Downloading {filename} from {repo_id} to {local_dir} (first run may take a while)...")
                    dl_path = hf_hub_download(
                        repo_id=repo_id,
                        filename=filename,
                        local_dir=str(local_dir),
                        local_dir_use_symlinks=False,
                        resume_download=True,
                    )
                    mp = Path(dl_path)
                    logger.info(f"Downloaded model to {mp}")
                except Exception as dl_e:
                    # 마지막 수단: 원래 경로로 예외 발생
                    raise FileNotFoundError(
                        f"Model path does not exist: {model_path}. "
                        "Tried common folders and auto-download failed. "
                        f"Error: {dl_e}. Set LOCAL_LLM_MODEL to an existing .gguf"
                    )

        # 환경 변수 기반 성능 설정
        n_ctx = int(os.getenv("LLM_N_CTX", "4096"))
        # 가능하면 GPU 오프로딩을 기본 사용. LLM_N_GPU_LAYERS가 없으면 큰 값을 시도하며
        # GPU 초기화에 실패하면 자동으로 CPU 전용으로 재시도한다.
        n_gpu_layers_env = os.getenv("LLM_N_GPU_LAYERS")
        if n_gpu_layers_env is not None and n_gpu_layers_env.strip() != "":
            n_gpu_layers = int(n_gpu_layers_env)
        else:
            prefer_gpu = os.getenv("LLM_PREFER_GPU", "true").lower() == "true"
            n_gpu_layers = 999 if prefer_gpu else 0
        n_batch = int(os.getenv("LLM_N_BATCH", "192"))
        n_threads = int(os.getenv("LLM_N_THREADS", "0")) or (os.cpu_count() or 4)

        # 채팅 포맷 자동 감지(필요 시 수동 지정)
        chat_format = os.getenv("LLM_CHAT_FORMAT")
        if not chat_format:
            name = mp.name.lower()
            if "qwen" in name:
                # llama.cpp 핸들러는 'qwen2' 대신 'qwen' 문자열을 기대
                chat_format = "qwen"
            elif "llama-3" in name or "llama3" in name:
                chat_format = "llama-3"
            elif "mistral" in name:
                chat_format = "mistral-instruct"
            elif "yi" in name:
                chat_format = "chatml"
            else:
                chat_format = "mistral-instruct"

        t0 = time.perf_counter()
        try:
            _LLAMA_INSTANCE = Llama(
                model_path=str(mp),
                n_ctx=n_ctx,
                n_gpu_layers=n_gpu_layers,
                n_batch=n_batch,
                n_threads=n_threads,
                chat_format=chat_format,
                verbose=False,
            )
            logger.info(
                f"Loaded GGUF model {mp.name} (ctx={n_ctx}, batch={n_batch}, gpu_layers={n_gpu_layers}, threads={n_threads}, chat_format={chat_format}) in {time.perf_counter() - t0:.3f}s"
            )
        except Exception as gpu_e:
            # GPU 오프로딩 실패 시(CPU 전용 빌드 등) CPU 모드로 재시도하며 경고
            if n_gpu_layers > 0:
                logger.warning(
                    "GPU offload requested (n_gpu_layers=%s) but initialization failed: %s. "
                    "Retrying with CPU-only (n_gpu_layers=0). Consider installing the CUDA-enabled wheel: \n"
                    "  pip install --upgrade --extra-index-url https://abetlen.github.io/llama-cpp-python/ llama-cpp-python-cu12x",
                    n_gpu_layers, gpu_e,
                )
                _LLAMA_INSTANCE = Llama(
                    model_path=str(mp),
                    n_ctx=n_ctx,
                    n_gpu_layers=0,
                    n_batch=n_batch,
                    n_threads=n_threads,
                    chat_format=chat_format,
                    verbose=False,
                )
                logger.info(
                    f"Loaded GGUF model {mp.name} (ctx={n_ctx}, batch={n_batch}, gpu_layers=0, threads={n_threads}, chat_format={chat_format}) in {time.perf_counter() - t0:.3f}s (CPU fallback)"
                )
            else:
                raise
        return _LLAMA_INSTANCE

def _get_openai_llm():
    """LangChain OpenAI LLM 인스턴스를 지연 초기화·캐시한다."""
    global _OPENAI_LLM
    if _OPENAI_LLM is not None:
        return _OPENAI_LLM
    with _OPENAI_LOCK:
        if _OPENAI_LLM is not None:
            return _OPENAI_LLM
        if not _HAS_LANGCHAIN:
            return None
        t0 = time.perf_counter()
        # GMS API 게이트웨이를 통한 OpenAI 호출(레거시 경로, 권장하지 않음)
        if OpenAI is None:
            logger.warning("Legacy OpenAI LLM class unavailable; prefer chat model path")
            return None
        openai_api_base = os.environ.get("OPENAI_API_BASE", "https://gms.ssafy.io/gmsapi/api.openai.com/v1")
        _OPENAI_LLM = OpenAI(openai_api_base=openai_api_base)
        logger.info(f"Initialized legacy OpenAI LLM with base URL {openai_api_base} in {time.perf_counter() - t0:.3f}s")
        return _OPENAI_LLM

def _get_openai_chat():
    """GMS 구성에 맞춘 LangChain Chat 모델을 지연 초기화·캐시한다.

    가능하면 init_chat_model('gpt-4o-mini', model_provider='openai')를 사용하고,
    그렇지 않으면 openai_api_base가 설정된 ChatOpenAI로 대체한다.
    """
    global _OPENAI_CHAT
    if _OPENAI_CHAT is not None:
        return _OPENAI_CHAT
    if not _HAS_LANGCHAIN or not _HAS_CHAT:
        return None
    with _OPENAI_CHAT_LOCK:
        if _OPENAI_CHAT is not None:
            return _OPENAI_CHAT
        model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        base_url = os.environ.get("OPENAI_API_BASE", "https://gms.ssafy.io/gmsapi/api.openai.com/v1")
        t0 = time.perf_counter()
        try:
            # 명시적으로 init_chat_model을 사용하지 않는 한 ChatOpenAI 경로를 우선 사용
            use_init = os.getenv("USE_INIT_CHAT_MODEL", "false").lower() == "true"
            if use_init and 'init_chat_model' in globals() and callable(init_chat_model):  # type: ignore
                try:
                    _OPENAI_CHAT = init_chat_model(model_name, model_provider="openai")  # type: ignore
                    logger.info(f"Initialized chat model via init_chat_model: {model_name}")
                    return _OPENAI_CHAT
                except Exception as e:
                    logger.warning(f"init_chat_model failed, falling back to ChatOpenAI: {e}")
            # provider 시그니처(base_url, api_key)를 사용하는 ChatOpenAI로 대체
            # 참고: GMS 경유 GPT-5+ 모델은 temperature=1만 허용
            api_key = os.getenv("OPENAI_API_KEY") or os.getenv("GMS_KEY")
            try:
                _OPENAI_CHAT = ChatOpenAI(
                    model=model_name, 
                    base_url=base_url, 
                    api_key=api_key,
                    temperature=1
                )  # type: ignore
                logger.info(f"Initialized ChatOpenAI (provider) model: {model_name} with base {base_url}, temperature=1")
            except Exception:
                _OPENAI_CHAT = ChatOpenAI(
                    model=model_name, 
                    openai_api_base=base_url,
                    temperature=1
                )  # type: ignore
                logger.info(f"Initialized ChatOpenAI (legacy) model: {model_name} with base {base_url}, temperature=1")
        except Exception as e:
            logger.warning(f"Failed to initialize chat model: {e}")
            _OPENAI_CHAT = None
        finally:
            logger.info(f"Chat model init took {time.perf_counter() - t0:.3f}s")
        return _OPENAI_CHAT

def _chat_completion_via_gms(messages: List[Dict[str, str]]) -> str:
    """LangChain 채팅 경로를 사용할 수 없을 때 GMS chat completions 엔드포인트를 직접 호출한다."""
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("GMS_KEY")
    if not api_key:
        raise RuntimeError("GMS/OpenAI API key not configured")
    base_url = os.environ.get("OPENAI_API_BASE", "https://gms.ssafy.io/gmsapi/api.openai.com/v1")
    model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    url = f"{base_url}/chat/completions"
    t0 = time.perf_counter()
    resp = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model_name,
            "messages": messages,
        },
        timeout=(5, 45),
    )
    resp.raise_for_status()
    data = resp.json()
    content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
    logger.info(f"GMS chat completion took {time.perf_counter() - t0:.3f}s")
    return content


def _flatten_resume(resume: List[Dict[str, Any]]) -> tuple[str, List[List[Dict[str, Any]]]]:
    """이력서 딕셔너리 리스트를 감정/의도 주석이 붙은 텍스트로 변환한다.

    예상 이력서 포맷(유연):
      [{"1_q": "..."}, {"1_a": "..."}, {"2_q": "..."}, {"2_a": "..."}]
    또는
      [{"num": 1, "question": "...", "answer": "..."}, ...]
      
    Returns:
        (annotated_text, per_answer_analysis_list) 튜플
        - per_answer_analysis_list: [[첫 답변 분석], [둘째 답변 분석], ...]
    """
    parts: List[str] = []
    per_answer_analysis: List[List[Dict[str, Any]]] = []
    
    # 자주 등장하는 형태를 처리
    for item in resume:
        if not isinstance(item, dict):
            continue
        
        # question/answer가 명시된 경우
        if "question" in item and "answer" in item:
            q = item['question']
            a = item['answer']
            # 답변에 주석 추가
            annotated_answer, analysis = _annotate_text_with_analysis(a)
            per_answer_analysis.append(analysis)  # 답변별 리스트 구조 유지
            parts.append(f"Q: {q}\nA: {annotated_answer}")
            continue
        
        # "1_q"와 같이 키에 q/a가 암호화된 경우
        for k, v in item.items():
            # 답변 필드면 주석을 붙인다
            if k.endswith('_a') or 'answer' in k.lower():
                annotated_v, analysis = _annotate_text_with_analysis(str(v))
                per_answer_analysis.append(analysis)  # 답변별 리스트 구조 유지
                parts.append(f"{k}: {annotated_v}")
            else:
                parts.append(f"{k}: {v}")
    
    return "\n".join(parts), per_answer_analysis


def _estimate_tokens(text: str) -> int:
    """토큰 수를 대략 추정한다. 제한 용도로 충분한 정확도."""
    # 공백·구두점 기준으로 분리해 토큰 수를 대략 계산한다
    # 실제 토크나이저와 다를 수 있으나 제한 용도로 충분하다
    words = text.split()
    return len(words) * 1.3  # 토크나이징 오버헤드를 고려해 30% 가산

def _select_relevant_qna(qna: List[Dict[str, Any]], max_items: int = 8, max_tokens: int = 1800) -> List[Dict[str, Any]]:
    """
    토큰 한도 내에서 가장 관련성 높은 QnA를 선택한다.
    전략:
    1. 가장 최근 QnA N개는 항상 유지
    2. 토큰 한도에 맞을 때까지 과거 질문 포함
    """
    if not qna:
        return []
    
    # 최신 컨텍스트 확보를 위해 마지막 2개 QnA는 항상 포함
    recent_context = qna[-2:] if len(qna) > 2 else qna
    remaining_slots = max_items - len(recent_context)
    
    if remaining_slots <= 0:
        return recent_context
    
    # 남은 슬롯은 과거 QnA에서 선택하되 토큰 수를 점검
    selected = list(recent_context)  # 복사본 생성
    current_tokens = sum(_estimate_tokens(f"{q['question']}\n{q['answer']}")
                        for q in selected)
    
    # 보다 최근 항목을 우선하기 위해 역순 순회(이미 포함된 최근 2개 제외)
    for item in reversed(qna[:-2]):  # 이미 선택한 마지막 2개는 건너뜀
        q_tokens = _estimate_tokens(f"{item['question']}\n{item['answer']}")
        
        # 추가 시 한도를 초과하는지 확인
        if (len(selected) >= max_items or 
            current_tokens + q_tokens > max_tokens):
            break
            
        selected.insert(0, item)  # 순서를 유지하기 위해 앞에 삽입
        current_tokens += q_tokens
    
    return selected

def _flatten_qna(qna: List[Dict[str, Any]], max_items: int = 8, max_tokens: int = 1800) -> tuple[str, List[Dict[str, Any]]]:
    """
    QnA 이력을 감정/의도 주석이 있는 텍스트로 변환하면서 크기를 제한한다.
    Args:
        qna: QnA 딕셔너리 리스트
        max_items: 포함할 최대 QnA 개수
        max_tokens: 포함할 대략적 최대 토큰 수
        
    Returns:
        (annotated_text, analysis_list) 튜플
    """
    # 먼저 관련도가 높은 QnA를 선택
    selected_qna = _select_relevant_qna(qna, max_items, max_tokens)
    
    # 이후 포맷을 맞추고 주석을 추가
    parts: List[str] = []
    all_analysis: List[Dict[str, Any]] = []
    
    for item in selected_qna:
        if not isinstance(item, dict):
            continue
        q = item.get("question") or item.get("q") or list(item.keys())[0]
        a = item.get("answer") or item.get("a") or item.get(q)
        
        # 답변에 주석 추가
        annotated_answer, analysis = _annotate_text_with_analysis(str(a))
        all_analysis.extend(analysis)
        
        parts.append(f"Q: {q}\nA: {annotated_answer}")
    
    result = "\n".join(parts)
    
    # 누락된 QnA가 있다면 안내 문구 추가
    if len(selected_qna) < len(qna):
        omitted = len(qna) - len(selected_qna)
        result = f"[{omitted} earlier questions omitted for brevity]\n\n" + result
    
    return result, all_analysis


def _parse_numbered_list(text: str) -> List[str]:
    """번호 목록 또는 줄 단위 출력을 질문 리스트로 변환한다."""
    # '1.' 또는 '1)' 형태로 시작하는 줄을 기준으로 분리
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    items: List[str] = []
    buf: List[str] = []
    for ln in lines:
        if re.match(r"^\d+\s*[\.|)]\s*", ln):
            if buf:
                items.append(" ".join(buf).strip())
                buf = []
            # 앞쪽 번호를 제거
            ln_clean = re.sub(r"^\d+\s*[\.|)]\s*", "", ln)
            buf.append(ln_clean)
        else:
            # 이어지는 줄로 간주
            buf.append(ln)
    if buf:
        items.append(" ".join(buf).strip())
    # 번호 패턴이 없으면 줄 단위로 반환
    if not items and lines:
        return lines
    return items



def _parse_interviewer_types_output(text: str, n: int) -> List[int]:
    """모델 출력에서 길이 n의 0/1 리스트를 파싱한다.
    "0 1 1 0", "0,1,1,0" 등의 형식을 허용하며 부족하면 1(친근형)으로 채운다.
    """
    # 0/1 숫자를 순서대로 추출
    digits = re.findall(r"[01]", text)
    types: List[int] = [int(d) for d in digits[:n]]
    while len(types) < n:
        types.append(1)
    return types


def _generate_resume_summary_via_llm(system_prompt: str, user_prompt: str) -> Optional[Dict[str, Any]]:
    """LLM을 호출해 JSON 형태의 이력서 요약을 생성한다."""
    try:
        raw = _chat_completion_via_gms([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ])
        if not raw:
            return None
        summary = json.loads(raw)
        return summary if isinstance(summary, dict) else None
    except Exception as exc:
        logger.warning("Resume summary generation failed: %s", exc)
        return None


def determine_interviewer_types(questions: List[str], jd: str, qna_history: List[Dict[str, Any]] | None = None) -> List[int]:
    """
    여러 질문에 대한 면접관 타입을 한 번에 산출한다.
    결과 리스트 길이는 질문 수와 동일하며 0=엄격, 1=친근을 의미한다.
    """
    if not questions:
        return []

    # LLM이 없을 경우 빠른 휴리스틱 경로 사용
    if not _HAS_LANGCHAIN or not os.getenv("OPENAI_API_KEY"):
        types: List[int] = []
        for q in questions:
            ql = (q or "").lower()
            if any(w in ql for w in ["technical", "explain", "how did you", "performance", "challenging"]):
                types.append(0)
            else:
                types.append(1)
        return types

    # 컨텍스트 준비
    history_text = ""
    if qna_history:
        last_qa = qna_history[-1]
        history_text = f"Last answer: {last_qa.get('answer', '')}"

    # LangChain 채팅 모델을 우선 시도
    llm = _get_openai_chat()
    if llm is not None:
        try:
            # 프롬프트 설명: sys_msg는 0/1만 출력하도록 요구하고 user_msg는 JD/최근 답변/질문 목록을 전달한다.
            sys_msg = (
                "You output only a sequence of 0/1 digits (no words). Each digit corresponds to the interviewer style for the numbered question in order. "
                "0=strict, 1=friendly. Output exactly N digits separated by spaces or commas."
            )
            q_block = "\n".join(f"{i+1}) {q}" for i, q in enumerate(questions))
            jd_block = jd if (jd and jd.strip()) else "[JD not provided]"
            user_msg = (
                f"Job Description:\n{jd_block}\n\n"
                f"Previous responses:\n{history_text}\n\n"
                f"Questions ({len(questions)}):\n{q_block}\n\n"
                f"Respond with exactly {len(questions)} digits (0 or 1) in order."
            )
            # 일관성을 위해 LLM이 있어도 _chat_completion_via_gms와 동일한 메시지 구조 사용
            out = _chat_completion_via_gms([
                {"role": "system", "content": sys_msg},
                {"role": "user", "content": user_msg},
            ])
            return _parse_interviewer_types_output(out, len(questions))
        except Exception as e:
            logger.debug(f"LangChain batch interviewer type failed: {e}")

    # 실패 시 GMS 직접 호출 경로
    try:
        # 프롬프트 설명: sys_msg는 0/1 시퀀스만 요구하고 user_msg는 JD/최근 답변/질문을 제공한다.
        sys_msg = (
            "You output only a sequence of 0/1 digits (no extra text). Each digit corresponds to the interviewer style for the numbered question in order. "
            "0=strict, 1=friendly. Output exactly N digits separated by spaces or commas."
        )
        q_block = "\n".join(f"{i+1}) {q}" for i, q in enumerate(questions))
        jd_block = jd if (jd and jd.strip()) else "[JD not provided]"
        user_msg = (
            f"Job Description:\n{jd_block}\n\n"
            f"Previous responses:\n{history_text}\n\n"
            f"Questions ({len(questions)}):\n{q_block}\n\n"
            f"Respond with exactly {len(questions)} digits (0 or 1) in order."
        )
        out = _chat_completion_via_gms([
            {"role": "system", "content": sys_msg},
            {"role": "user", "content": user_msg},
        ])
        return _parse_interviewer_types_output(out, len(questions))
    except Exception as e:
        logger.warning(f"Batch interviewer types via GMS failed: {e}")
        # 마지막 대안: 질문별 휴리스틱
        types: List[int] = []
        for q in questions:
            ql = (q or "").lower()
            types.append(0 if any(w in ql for w in ["technical", "explain", "how did you", "performance", "challenging"]) else 1)
        return types

def generate_questions_from_context(context: Dict[str, Any], n_questions: int = 3) -> List[str]:
    """
    제공된 컨텍스트로 면접 질문을 생성한다.

    Parameters
    - context: 'jd', 'resume', 'qna' 키를 가진 dict
    - n_questions: 생성할 질문 수

    Returns: 질문 문자열 리스트

    Notes: LangChain + LLM이 구성돼 있으면 이를 호출하고,
    아니면 JD/이력서 키워드 기반의 휴리스틱 질문을 반환한다.
    """
    jd_text = context.get("jd") or context.get("jd_text") or ""
    resume = context.get("resume") or context.get("resume_text") or []
    qna = context.get("qna") or context.get("qna_history") or []

    # 이번 요청에 사용된 BERT 분석 시간을 측정
    t_bert_start = time.perf_counter()

    # QnA 이력이 없을 때(시작 단계)만 이력서를 분석하고,
    # 진행 단계(s2)에서는 처리 시간을 줄이기 위해 건너뛴다.
    if not qna or len(qna) == 0:
        # s1: 아직 면접 답변이 없으므로 이력서를 분석
        resume_text, resume_analysis = (resume, []) if isinstance(resume, str) else _flatten_resume(resume)
    else:
        # s2: 이력서 분석을 건너뛰고 텍스트만 정렬(BERT 호출 없음)
        if isinstance(resume, str):
            resume_text, resume_analysis = resume, []
        else:
            # 분석 없이 단순 텍스트 포맷을 구성
            parts = []
            for item in resume:
                if isinstance(item, dict):
                    if "question" in item and "answer" in item:
                        parts.append(f"Q: {item['question']}\nA: {item['answer']}")
                    else:
                        for k, v in item.items():
                            parts.append(f"{k}: {v}")
            resume_text, resume_analysis = "\n".join(parts), []
    
    qna_text, qna_analysis = (qna, []) if isinstance(qna, str) else _flatten_qna(qna)

    role_name = (
        context.get("role")
        or context.get("role_name")
        or os.getenv("DEFAULT_INTERVIEW_ROLE", "developer")
    )
    tech_flag = (
        context.get("tech_potential")
        or context.get("techPotential")
        or context.get("tech_flag")
        or os.getenv("DEFAULT_TECH_POTENTIAL", "")
    )

    prompt_version = (
        (context.get("prompt_version") if isinstance(context, dict) else None)
        or get_prompt_version()
        or os.getenv("S1_PROMPT_VERSION", "")
    )
    prompt_payload: Optional[PromptPayload] = None
    if (
        isinstance(prompt_version, str)
        and prompt_version.strip().lower() == "v2"
        and jd_text
        and str(jd_text).strip()
    ):
        try:
            prompt_payload = build_s1_prompt_payload(
                jd_text=str(jd_text),
                resume_text=str(resume_text),
                qna_text=str(qna_text),
                resume_analysis=resume_analysis,
                qna_analysis=qna_analysis,
                n_required=max(1, n_questions),
                tech_flag=str(tech_flag) if tech_flag else None,
                role_name=str(role_name),
            )
            logger.info("S1 v2 프롬프트 적용 (source=%s).", "context" if context.get("prompt_version") else "global")
        except Exception as exc:
            logger.warning("S1 v2 프롬프트 구성 실패로 기본 템플릿을 사용합니다: %s", exc)

    # 총 BERT 분석 시간을 로깅
    bert_total_time = time.perf_counter() - t_bert_start
    logger.info(f"Total BERT analysis time: {bert_total_time:.3f}s")

    # 인코딩 속도를 위해 프롬프트 길이에 상한을 둔다
    max_input_chars = int(os.getenv("LLM_MAX_INPUT_CHARS", "5000"))
    if max_input_chars > 0:
        jd_text = jd_text[:max_input_chars]
        resume_text = str(resume_text)[:max_input_chars]
        qna_text = str(qna_text)[:max_input_chars]

    # 참고: 실행 시간과 프롬프트 크기를 줄이기 위해 kobert_hint 통계/마커를 제거했다

    # 프롬프트 설명: system_prompt는 NCS 기반 한국어 질문 생성 규칙을 영어로 지시한다.
    # user_prompt는 JD/이력서/QnA 정보를 채워 넣어 n개 질문을 요청한다.
    system_prompt = (
        "You are an experienced interviewer conducting NCS-based interviews. "
        "Generate concise, relevant Korean questions, as a numbered list (1., 2., 3., ...), one per line, each ending with '?'.\n\n"
        "Guidelines:\n"
        "- Tailor to the JD and the candidate's resume/Q&A (entry-level focus)\n"
        "- Cover diverse NCS areas: Job_Competency, Communication, Teamwork_Leadership, Integrity, Adaptability\n"
        "- Avoid repeating already-asked topics unless follow-up is clearly needed\n"
        "- Korean only; no brackets/labels from annotations in the output\n\n"
        "Understanding Annotations:\n"
        "- The text may include inline annotations like [emotion: positive|neutral|negative, intent: one of the NCS labels].\n"
        "- Use them to identify strong vs. under-represented competencies and steer question focus accordingly."
    )
    
    user_prompt = (
        "아래 정보를 참고해 {n}개의 면접 질문을 생성하세요.\n\n"
        "Job Description:\n{jd}\n\n"
        "Resume (with annotations):\n{resume}\n\n"
        "Previous Q&A (with annotations):\n{qna}\n\n"
        "요구사항:\n"
        "1) 이미 물어본 주제는 반복하지 말고, 필요 시 한 번의 심층 질문만 허용\n"
        "2) 부족한 NCS 역량(intent)을 우선 탐색\n"
        "3) 각 질문은 150자 이내, 반드시 '?'로 끝남\n"
        "4) 질문 본문에는 '(의도: ...)', '(감정: ...)' 등 메타 주석이나 괄호 설명을 절대 넣지 말 것\n"
        "5) 면접관이 힌트를 주는 듯한 상세 지시(예: 계량 수치 제시, 답변 구조 안내, 특정 키워드 나열)는 피하고 자연스럽게 묻기"
    )

    # 실제 데이터로 user_prompt를 채운다
    formatted_user = user_prompt.format(
        n=n_questions,
        jd=jd_text,
        resume=resume_text,
        qna=qna_text,
    )

    if prompt_payload:
        system_prompt = prompt_payload.system
        formatted_user = prompt_payload.user
        summary_payload = _generate_resume_summary_via_llm(
            prompt_payload.summary_system,
            prompt_payload.summary_user,
        )
        if summary_payload:
            context["t1_summary"] = summary_payload

    # --- LOG_ANNOTATED 설정에 따른 확장 로깅 ---
    try:
        qna_len = len(qna) if isinstance(qna, list) else 0
        logger.info(
            "QG: prompt prepared (n=%s, jd_chars=%s, resume_chars=%s, qna_pairs=%s, qna_chars=%s)",
            n_questions, len(jd_text), len(str(resume_text)), qna_len, len(str(qna_text))
        )
        
        # 주석 텍스트 로깅 제어용 단일 환경 변수
        if os.getenv("LOG_ANNOTATED", "false").lower() == "true":
            max_chars = 2000
            
            # 주석이 포함된 이력서를 로그로 출력
            if resume_text:
                resume_preview = str(resume_text)[:max_chars]
                if len(str(resume_text)) > max_chars:
                    resume_preview += "\n...[truncated]"
                logger.info("=== ANNOTATED RESUME ===\n%s", resume_preview)
            
            # 주석이 포함된 QnA 이력을 로그로 출력
            if qna_text:
                qna_preview = str(qna_text)[:max_chars]
                if len(str(qna_text)) > max_chars:
                    qna_preview += "\n...[truncated]"
                logger.info("=== ANNOTATED QNA HISTORY ===\n%s", qna_preview)
            
            # 감정 통계 로깅은 오버헤드 감소를 위해 제거됨
        
        # 환경 변수로 제어되는 전체 프롬프트 로깅
        if os.getenv("LOG_QUESTION_PROMPT", "false").lower() == "true":
            # 로그 폭증을 막기 위해 너무 긴 프롬프트는 잘라냄
            max_log = int(os.getenv("LOG_QUESTION_PROMPT_MAX_CHARS", "4000"))
            full_prompt = f"[System]\n{system_prompt}\n\n[User]\n{formatted_user}"
            to_log = full_prompt if len(full_prompt) <= max_log else (full_prompt[:max_log] + "\n...[truncated]...")
            logger.info("=== FULL QG PROMPT ===\n%s", to_log)
        elif not os.getenv("LOG_ANNOTATED", "false").lower() == "true":
            # 어떤 로깅도 활성화되지 않았다면 최소한의 미리보기 제공
            qna_preview = str(qna_text)[:500].replace("\n", " ")
            logger.info("QG: QnA preview (first 500 chars): %r%s",
                        qna_preview, " ..." if len(str(qna_text)) > 500 else "")
    except Exception as e:
        # 로깅 실패가 생성 로직에 영향을 주지 않도록 경고만 남기고 계속 진행
        logger.warning("Logging failed: %s", e)

    # 환경 변수에서 로컬 LLM을 요청하면 llama-cpp 기반 GGUF 모델을 사용
    use_local = os.getenv("USE_LOCAL_LLM", "false").lower() == "true"
    if use_local:
        try:
            llm = _get_llama_instance()

            # v2 프롬프트 또는 기본 프롬프트를 그대로 사용해 로컬 LLM을 호출
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": formatted_user},
            ]

            # 지시문 준수를 높이기 위해 llama-cpp chat completion 사용
            t_call = time.perf_counter()
            # 요청한 질문 수에 맞춰 출력 토큰 수를 스케일(상한 포함)
            max_out = int(os.getenv("LLM_MAX_TOKENS_PER_QUESTION", "48")) * max(1, n_questions)
            max_out = min(max(32, max_out), int(os.getenv("LLM_MAX_TOKENS_CAP", "256")))
            result = llm.create_chat_completion(
                messages=messages,
                temperature=0.7,
                max_tokens=max_out,
                top_p=0.95,
                stop=["</s>"]
            )
            logger.info(f"llama-cpp chat completion took {time.perf_counter() - t_call:.3f}s")
            text = result["choices"][0]["message"]["content"] if isinstance(result, dict) else ""
            # 한국어 비율이 낮으면 더 엄격한 지시로 한 번 재시도
            if _korean_ratio(text) < 0.3:
                strict_messages = [
                    {"role": "system", "content": system_prompt + "\n(주의: 반드시 한국어로만 작성)"},
                    {"role": "user", "content": formatted_user + "\n출력은 한국어만 사용하세요."},
                ]
                t_call2 = time.perf_counter()
                result2 = llm.create_chat_completion(
                    messages=strict_messages,
                    temperature=0.3,
                    max_tokens=max_out,
                    top_p=0.9,
                    stop=["</s>"]
                )
                logger.info(f"llama-cpp retry took {time.perf_counter() - t_call2:.3f}s")
                text2 = result2["choices"][0]["message"]["content"] if isinstance(result2, dict) else ""
                if _korean_ratio(text2) >= _korean_ratio(text):
                    text = text2
            questions = _parse_numbered_list(text)
            return questions[:n_questions]
        except Exception as e:
            # transformers 미사용 또는 실패 시 로그 후 폴백
            logger.warning(f"Local LLM generation failed: {e}")

    # 로컬 LLM 모드가 아닐 때만 OpenAI/LangChain 경로를 사용
    if not use_local and _HAS_LANGCHAIN and os.getenv("OPENAI_API_KEY"):
        try:
            # 챗 모델에는 system/user 메시지 구조 사용
            from langchain_core.messages import SystemMessage, HumanMessage
            llm = _get_openai_chat()
            if llm is not None:
                messages = [
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=formatted_user)
                ]
                t_openai = time.perf_counter()
                response = llm.invoke(messages)
                resp_text = response.content if hasattr(response, 'content') else str(response)
                logger.info(f"OpenAI chat generation took {time.perf_counter() - t_openai:.3f}s")
                questions = _parse_numbered_list(resp_text)
                return questions[:n_questions]
            # 동일한 구조의 프롬프트로 GMS 직접 호출을 수행
            resp_text = _chat_completion_via_gms([
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": formatted_user},
            ])
            questions = _parse_numbered_list(resp_text)
            return questions[:n_questions]
        except Exception as e:
            # 실패 시 휴리스틱 생성기로 폴백
            logger.warning(f"LangChain/LLM generation failed: {e}")

    # 휴리스틱 생성기: 키워드를 추출해 NCS 영역에 맞춘 템플릿을 만든다
    # JD와 이력서에서 간단한 키워드를 뽑아 사용
    combined = (jd_text + " " + resume_text).lower()
    keywords = []
    for tok in ["python", "sql", "team", "lead", "aws", "ml", "react", "docker", "k8s"]:
        if tok in combined and tok not in keywords:
            keywords.append(tok)

    # NCS 역량에 매핑된 질문 템플릿 구성
    templates = []
    
    # 1. Job_Competency (직무수행능력) - 기술/도메인 중심 질문
    if "python" in keywords:
        templates.append("파이썬을 사용한 프로젝트에서 가장 어려웠던 기술적 문제와 해결 방법을 설명해주세요.")
        
    if "sql" in keywords:
        templates.append("데이터베이스 설계나 쿼리 최적화와 관련하여 해결했던 복잡한 문제를 설명해주세요.")
        
    if "aws" in keywords:
        templates.append("AWS 서비스를 활용한 경험이 있다면, 어떤 서비스를 사용했고 왜 선택했는지 설명해주세요.")
        
    if "ml" in keywords:
        templates.append("머신러닝 프로젝트에서 모델 성능을 어떻게 검증하고 개선했는지 설명해주세요.")
        
    if "react" in keywords:
        templates.append("React 애플리케이션을 유지보수 가능하고 성능 좋게 구조화하는 방법을 설명해주세요.")
        
    if "docker" in keywords or "k8s" in keywords:
        templates.append("컨테이너화된 애플리케이션을 프로덕션에서 운영한 경험을 설명해주세요.")
        
    # 2. Communication (의사소통능력)
    templates.append("비기술 팀원에게 복잡한 기술적 개념을 설명해야 했던 경험을 공유해주세요.")
    
    # 3. Teamwork_Leadership (팀워크 및 리더십)
    if "team" in keywords or "lead" in keywords:
        templates.append("팀 내 갈등 상황을 어떻게 해결했고, 프로젝트를 성공적으로 완수했는지 사례를 공유해주세요.")
    else:
        templates.append("팀 프로젝트에서 의견 충돌이 있었을 때 어떻게 협력하여 해결했는지 말씀해주세요.")
    
    # 4. Integrity (도덕성/윤리성)
    templates.append("업무 중 윤리적 딜레마나 어려운 결정을 내려야 했던 경험이 있다면 공유해주세요.")
    
    # 5. Adaptability (적응력/유연성)
    templates.append("익숙하지 않은 새로운 기술을 빠르게 학습하고 적용해야 했던 경험을 설명해주세요.")
    
    # 템플릿이 부족하면 다양한 NCS 질문을 추가
    additional_ncs_questions = [
        "프로젝트 일정이 촉박한 상황에서 스트레스를 어떻게 관리하셨나요?",  # Adaptability
        "다른 부서와 협업하여 목표를 달성했던 경험을 말씀해주세요.",  # Teamwork_Leadership
        "고객이나 동료의 피드백을 받고 업무 방식을 개선한 사례가 있나요?",  # Communication
        "이 직무에 지원하게 된 동기와 본인의 강점이 어떻게 부합하는지 설명해주세요.",  # Job_Competency
    ]
    
    while len(templates) < n_questions:
        templates.extend(additional_ncs_questions)
        

    # 항상 질문 리스트만 반환해 일관성을 유지
    return templates[:n_questions]


if __name__ == "__main__":
    # 문서화된 컨텍스트 형태에 맞춘 사용 예시
    example_context = {
        "jd": "Software engineer role requiring Python, SQL, teamwork and AWS",
        "resume": [
            {"1_q": "Worked on backend services using Python"},
            {"1_a": "Built REST APIs and ETL pipelines"},
            {"2_q": "Experience with databases"},
            {"2_a": "Designed schemas and optimized queries"}
        ],
        "qna": [
            {"question": "Tell me about your last project.", "answer": "I built a data pipeline."}
        ]
    }
    questions = generate_questions_from_context(example_context, n_questions=4)
    print("Generated questions:")
    for q in questions:
        print(q)

