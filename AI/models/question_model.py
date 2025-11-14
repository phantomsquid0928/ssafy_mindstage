"""Question generation helpers.

This module provides a function to generate interview questions from a
context that contains:

- jd: str
- resume: list[dict]  -- example: [{"1_q": "Question text"}, {"1_a": "Answer text"}, ...]
- qna: list[dict]     -- example: [{"question": "...", "answer": "..."}, ...]

The implementation will attempt to use LangChain + an LLM if available and
configured (e.g. OpenAI via environment variable). If LangChain or an API
key are not available, it falls back to a deterministic, rule-based generator
that produces reasonable starter questions.
"""
from typing import Dict, Any, List
import os
import re
from threading import Lock
import time
import logging
import requests
from pathlib import Path

logger = logging.getLogger(__name__)

# Normalize credentials and base URL for GMS API gateway
if os.getenv("GMS_KEY") and not os.getenv("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = os.environ["GMS_KEY"]
if not os.getenv("OPENAI_API_BASE"):
    os.environ["OPENAI_API_BASE"] = "https://gms.ssafy.io/gmsapi/api.openai.com/v1"

def _korean_ratio(text: str) -> float:
    """Approximate ratio of Korean Hangul characters in text."""
    if not text:
        return 0.0
    hangul = sum(1 for ch in text if '\uac00' <= ch <= '\ud7a3')
    return hangul / max(1, len(text))

# Try importing LangChain; keep module usable even if it's not installed.
_HAS_LANGCHAIN = True
_HAS_CHAT = True
try:
    from langchain.prompts import PromptTemplate
    from langchain.chains import LLMChain
    # Prefer chat models via LangChain for GMS compatibility
    try:
        # Newer unified initializer
        from langchain.chat_models import init_chat_model, ChatOpenAI  # type: ignore
    except Exception:
        # Provider package fallback (for newer LangChain setups)
        try:
            from langchain_openai import ChatOpenAI  # type: ignore
            init_chat_model = None  # type: ignore
        except Exception:
            # Legacy fallback (some versions exposed ChatOpenAI here)
            try:
                from langchain.chat_models import ChatOpenAI  # type: ignore
                init_chat_model = None  # type: ignore
            except Exception:
                _HAS_CHAT = False
    # Keep legacy LLM import available as a last resort (not preferred for GMS)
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

# --- Singleton caches ---
_LLAMA_INSTANCE = None
_LLAMA_LOCK = Lock()
_OPENAI_LLM = None
_OPENAI_LOCK = Lock()
_OPENAI_CHAT = None
_OPENAI_CHAT_LOCK = Lock()

# --- Optional KoBERT analysis (emotion + intent) ---
_KOBERT_ENABLE = os.getenv("KOBERT_ANALYSIS", "true").lower() == "true"
_INTENT_CACHE = {
    "loaded": False,
    "model": None,
    "tokenizer": None,
    "label_map": None,
}
_INTENT_LOCK = Lock()

def _safe_analyze_emotion(text: str) -> Dict[str, Any] | None:
    """Analyze sentiment (positive/neutral/negative) using KoBERT emotion model.

    Returns a dict like {label: str, probs: {positive: float, neutral: float, negative: float}}
    or None on failure/disabled.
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
        # Lazy import to avoid startup cost when disabled
        from . import emotion_model as emo
        # Use sentence splitter for better stability
        sents = emo.split_sentences(text) if hasattr(emo, "split_sentences") else [text]
        t_emo = time.perf_counter()
        sent_results, para = emo.predict_sentences(sents)  # type: ignore
        dur_emo = time.perf_counter() - t_emo
        if not para:
            # Fallback: aggregate from first result
            res = sent_results[0] if sent_results else None
            if not res:
                return None
            # map labels (uncertain -> neutral)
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
        # Paragraph summary path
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
            # Default paths in repo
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
    """Analyze intent distribution using KoBERT intent model.

    Returns a dict like {top_label: str, confidence: float, probs: {label: score, ...}}
    or None on failure/disabled.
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
        # Use the whole answer as one unit
        t_int = time.perf_counter()
        # Assume four-return signature and include top-2 intents
        pred_label, conf, probs, top2 = im.predict_intent(model, tok, text, label_map)  # type: ignore
        dur_int = time.perf_counter() - t_int
        # Build normalized probability map
        probs_map = {label_map[i]: float(probs[i]) for i in range(len(probs))}
        out = {"top_label": pred_label, "confidence": float(conf), "probs": probs_map, "top2": top2}
        try:
            top3 = sorted(probs_map.items(), key=lambda x: x[1], reverse=True)[:3]
            logger.info(
                f"KoBERT intent took {dur_int:.3f}s: top={pred_label} conf={float(conf):.2f}; top3="
                + ", ".join(f"{k}={v:.2f}" for k, v in top3)
            )
        except Exception:
            pass
        return out
    except Exception as e:
        logger.warning(f"KoBERT intent analysis failed: {e}")
        return None

def _get_llama_instance():
    """Lazily initialize and cache a llama-cpp Llama instance."""
    global _LLAMA_INSTANCE
    if _LLAMA_INSTANCE is not None:
        return _LLAMA_INSTANCE
    with _LLAMA_LOCK:
        if _LLAMA_INSTANCE is not None:
            return _LLAMA_INSTANCE
        from pathlib import Path
        from llama_cpp import Llama

        # Resolve model path: prefer env; else try auto-detect Qwen/Yi/Llama/Mistral in common folders
        model_path = os.getenv("LOCAL_LLM_MODEL", "mistral-7b-instruct-v0.1.Q4_K_M.gguf")
        mp = Path(model_path)
        repo_root = Path(__file__).resolve().parents[2]
        if not mp.exists():
            # Try common locations with the exact name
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
            # Try to auto-discover a better Korean model (Qwen) or any instruct gguf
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
                # Try on-demand download from Hugging Face (first-run only)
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
                    # As a last resort, raise with the original path
                    raise FileNotFoundError(
                        f"Model path does not exist: {model_path}. "
                        "Tried common folders and auto-download failed. "
                        f"Error: {dl_e}. Set LOCAL_LLM_MODEL to an existing .gguf"
                    )

        # Performance tunables via env
        n_ctx = int(os.getenv("LLM_N_CTX", "4096"))
        # Prefer GPU offload by default if available. If LLM_N_GPU_LAYERS is unset,
        # try a large value ("as many as possible"). If GPU init fails, we will
        # automatically retry with CPU only.
        n_gpu_layers_env = os.getenv("LLM_N_GPU_LAYERS")
        if n_gpu_layers_env is not None and n_gpu_layers_env.strip() != "":
            n_gpu_layers = int(n_gpu_layers_env)
        else:
            prefer_gpu = os.getenv("LLM_PREFER_GPU", "true").lower() == "true"
            n_gpu_layers = 999 if prefer_gpu else 0
        n_batch = int(os.getenv("LLM_N_BATCH", "192"))
        n_threads = int(os.getenv("LLM_N_THREADS", "0")) or (os.cpu_count() or 4)

        # Chat format auto-detection with override
        chat_format = os.getenv("LLM_CHAT_FORMAT")
        if not chat_format:
            name = mp.name.lower()
            if "qwen" in name:
                # llama.cpp chat handler expects 'qwen' (not 'qwen2')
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
            # If GPU offload failed (e.g., CPU-only build), retry with CPU and warn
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
    """Lazily initialize and cache a LangChain OpenAI LLM instance."""
    global _OPENAI_LLM
    if _OPENAI_LLM is not None:
        return _OPENAI_LLM
    with _OPENAI_LOCK:
        if _OPENAI_LLM is not None:
            return _OPENAI_LLM
        if not _HAS_LANGCHAIN:
            return None
        t0 = time.perf_counter()
        # Use GMS API gateway for OpenAI calls (legacy LLM path - not preferred)
        if OpenAI is None:
            logger.warning("Legacy OpenAI LLM class unavailable; prefer chat model path")
            return None
        openai_api_base = os.environ.get("OPENAI_API_BASE", "https://gms.ssafy.io/gmsapi/api.openai.com/v1")
        _OPENAI_LLM = OpenAI(openai_api_base=openai_api_base)
        logger.info(f"Initialized legacy OpenAI LLM with base URL {openai_api_base} in {time.perf_counter() - t0:.3f}s")
        return _OPENAI_LLM

def _get_openai_chat():
    """Lazily initialize and cache a LangChain Chat model configured for GMS.

    Uses init_chat_model('gpt-4o-mini', model_provider='openai') when available,
    otherwise falls back to ChatOpenAI with openai_api_base configured.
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
            # Prefer ChatOpenAI path unless explicitly opting into init_chat_model
            use_init = os.getenv("USE_INIT_CHAT_MODEL", "false").lower() == "true"
            if use_init and 'init_chat_model' in globals() and callable(init_chat_model):  # type: ignore
                try:
                    _OPENAI_CHAT = init_chat_model(model_name, model_provider="openai")  # type: ignore
                    logger.info(f"Initialized chat model via init_chat_model: {model_name}")
                    return _OPENAI_CHAT
                except Exception as e:
                    logger.warning(f"init_chat_model failed, falling back to ChatOpenAI: {e}")
            # Fall back to ChatOpenAI; prefer provider signature (base_url, api_key)
            # Note: GPT-5+ models via GMS only accept default temperature (1)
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
    """Directly call GMS chat completions endpoint as a fallback when LangChain chat isn't available."""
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


def _flatten_resume(resume: List[Dict[str, Any]]) -> str:
    """Convert resume list-of-dicts into a readable text block.

    Expected resume format (flexible):
      [{"1_q": "..."}, {"1_a": "..."}, {"2_q": "..."}, {"2_a": "..."}]
    or
      [{"num": 1, "question": "...", "answer": "..."}, ...]
    """
    parts: List[str] = []
    # try common shapes
    for item in resume:
        if not isinstance(item, dict):
            continue
        # if item contains explicit fields
        if "question" in item and "answer" in item:
            parts.append(f"Q: {item['question']}\nA: {item['answer']}")
            continue
        # if keys encode q/a pair e.g. "1_q" or separate single-key dicts
        for k, v in item.items():
            parts.append(f"{k}: {v}")
    return "\n".join(parts)


def _estimate_tokens(text: str) -> int:
    """Rough estimation of token count. Not exact but good enough for limiting."""
    # Approximate token count: split on spaces and punctuation
    # This is a rough estimate - real tokenization depends on the model
    words = text.split()
    return len(words) * 1.3  # Add 30% for tokenization overhead

def _select_relevant_qna(qna: List[Dict[str, Any]], max_items: int = 15, max_tokens: int = 3000) -> List[Dict[str, Any]]:
    """
    Select most relevant QnA pairs while staying under token limit.
    Strategies:
    1. Always keep the most recent N questions
    2. Keep questions until we hit token limit
    """
    if not qna:
        return []
    
    # Always include the last 2 QnA pairs for immediate context
    recent_context = qna[-2:] if len(qna) > 2 else qna
    remaining_slots = max_items - len(recent_context)
    
    if remaining_slots <= 0:
        return recent_context
    
    # For remaining slots, select earlier QnA pairs
    # but check token count
    selected = list(recent_context)  # Make a copy
    current_tokens = sum(_estimate_tokens(f"{q['question']}\n{q['answer']}")
                        for q in selected)
    
    # Go through earlier QnA pairs (in reverse order to prefer recent ones)
    for item in reversed(qna[:-2]):  # Skip the last 2 we already included
        q_tokens = _estimate_tokens(f"{item['question']}\n{item['answer']}")
        
        # Check if adding this QnA would exceed our limits
        if (len(selected) >= max_items or 
            current_tokens + q_tokens > max_tokens):
            break
            
        selected.insert(0, item)  # Add at beginning to maintain order
        current_tokens += q_tokens
    
    return selected

def _flatten_qna(qna: List[Dict[str, Any]], max_items: int = 15, max_tokens: int = 3000) -> str:
    """
    Convert QnA history to text, limiting size to control costs.
    Args:
        qna: List of QnA dictionaries
        max_items: Maximum number of QnA pairs to include
        max_tokens: Approximate maximum tokens to include
    """
    # First select relevant QnA pairs
    selected_qna = _select_relevant_qna(qna, max_items, max_tokens)
    
    # Then format them
    parts: List[str] = []
    for item in selected_qna:
        if not isinstance(item, dict):
            continue
        q = item.get("question") or item.get("q") or list(item.keys())[0]
        a = item.get("answer") or item.get("a") or item.get(q)
        parts.append(f"Q: {q}\nA: {a}")
    
    result = "\n".join(parts)
    
    # If we have omitted some QnA pairs, add a note
    if len(selected_qna) < len(qna):
        omitted = len(qna) - len(selected_qna)
        result = f"[{omitted} earlier questions omitted for brevity]\n\n" + result
    
    return result


def _parse_numbered_list(text: str) -> List[str]:
    """Parse a numbered or line-separated output into a list of questions."""
    # split on lines that look like '1.' or '1)'
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    items: List[str] = []
    buf: List[str] = []
    for ln in lines:
        if re.match(r"^\d+\s*[\.|)]\s*", ln):
            if buf:
                items.append(" ".join(buf).strip())
                buf = []
            # remove leading numbering
            ln_clean = re.sub(r"^\d+\s*[\.|)]\s*", "", ln)
            buf.append(ln_clean)
        else:
            # treat as continuation
            buf.append(ln)
    if buf:
        items.append(" ".join(buf).strip())
    # if no numbered bullets detected, fallback to splitting by lines
    if not items and lines:
        return lines
    return items


def determine_interviewer_type(question: str, jd: str, qna_history: List[Dict[str, Any]] = None) -> int:
    """
    Determine the interviewer type for a given question.
    Returns: 0 for strict, 1 for friendly
    """
    if not _HAS_LANGCHAIN or not os.getenv("OPENAI_API_KEY"):
        # Fallback logic without LangChain
        question_lower = question.lower()
        # Default to strict (0) for technical/performance questions
        if any(word in question_lower for word in ['technical', 'explain', 'how did you', 'performance', 'challenging']):
            return 0
        # Default to friendly (1) for behavioral/motivation questions
        return 1

    prompt = (
        "Given this interview question and context, determine if a strict (formal, professional) "
        "or friendly (warm, encouraging) interviewer would be more appropriate.\n\n"
        "Question: {question}\n"
        "Job Description: {jd}\n"
        "Previous responses: {history}\n\n"
        "Consider:\n"
        "1. Technical questions often need formality (strict)\n"
        "2. Behavioral questions benefit from warmth (friendly)\n"
        "3. Past nervous responses suggest need for friendly approach\n"
        "4. Strong technical answers allow for more formal follow-up\n\n"
        "Respond with only a single number:\n"
        "0 - for strict/formal interviewer\n"
        "1 - for friendly/warm interviewer"
    )

    history_text = ""
    if qna_history:
        last_qa = qna_history[-1] if qna_history else None
        if last_qa:
            history_text = f"Last answer: {last_qa.get('answer', '')}"

    template = PromptTemplate(input_variables=["question", "jd", "history"], template=prompt)
    llm = _get_openai_chat()
    if llm is not None:
        chain = LLMChain(llm=llm, prompt=template)
        try:
            result = chain.run(question=question, jd=jd, history=history_text)
            return int(result.strip())
        except Exception:
            pass
    # Fallback: direct GMS chat
    try:
        system = "You are to output only a single digit (0 or 1) based on the instruction."
        user = template.template.format(question=question, jd=jd, history=history_text)  # type: ignore
        out = _chat_completion_via_gms([
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ])
        return int(out.strip())
    except Exception as e:
        logger.warning(f"Interviewer type via GMS fallback failed: {e}")
        return 1  # Default to friendly on error

def generate_questions_from_context(context: Dict[str, Any], n_questions: int = 3) -> List[str]:
    """
    Generate interview questions from the provided context.

    Parameters
    - context: dict with keys: 'jd' (str), 'resume' (list[dict]), 'qna' (list[dict])
    - n_questions: how many questions to generate

    Returns: list of question strings (always)

    Notes: If LangChain + an LLM is available and configured, this will call
    the LLM. Otherwise the function returns a set of heuristic questions based
    on keywords from the JD and resume.
    """
    jd_text = context.get("jd") or context.get("jd_text") or ""
    resume = context.get("resume") or context.get("resume_text") or []
    qna = context.get("qna") or context.get("qna_history") or []

    resume_text = resume if isinstance(resume, str) else _flatten_resume(resume)
    qna_text = qna if isinstance(qna, str) else _flatten_qna(qna)

    # Limit prompt size to accelerate encoding
    max_input_chars = int(os.getenv("LLM_MAX_INPUT_CHARS", "8000"))
    if max_input_chars > 0:
        jd_text = jd_text[:max_input_chars]
        resume_text = str(resume_text)[:max_input_chars]
        qna_text = str(qna_text)[:max_input_chars]

    # Augment prompt with latest answer KoBERT analysis (emotion/intent)
    kobert_hint = ""
    try:
        last_answer = ""
        if isinstance(qna, list) and qna:
            last_answer = (qna[-1].get("answer") or "").strip()
        emo = _safe_analyze_emotion(last_answer)
        inten = _safe_analyze_intent(last_answer)
        if emo or inten:
            parts = ["KoBERT analysis of last answer:"]
            if emo:
                ep = emo.get("probs", {})
                parts.append(
                    f"- Emotion: {emo.get('label','unknown')} (pos={ep.get('positive',0):.2f}, neu={ep.get('neutral',0):.2f}, neg={ep.get('negative',0):.2f})"
                )
            if inten:
                tops = inten.get("top_label", "?")
                parts.append(f"- Intent top: {tops}, confidence={inten.get('confidence',0):.2f}")
                # Include top-2 intents if present
                top2 = inten.get("top2") or []
                if top2:
                    parts.append("- Top-2 intents: " + ", ".join(f"{lbl}={val:.2f}" for lbl, val in top2))
                # Include compact intent distribution
                dist = ", ".join(f"{k}={v:.2f}" for k, v in list(inten.get("probs", {}).items())[:5])
                parts.append(f"- Intent distribution: {dist}")
            kobert_hint = "\n" + "\n".join(parts) + "\n"
    except Exception as e:
        logger.debug(f"Failed to prepare KoBERT hint: {e}")

    # Separate system and user prompts for clarity
    system_prompt = (
        "You are an experienced technical interviewer conducting NCS (National Competency Standards) based interviews. "
        "Your role is to generate concise, relevant interview questions in Korean tailored to each candidate. "
        "Always produce questions as a numbered list (1., 2., 3., etc.) with one question per line. "
        "Each question must end with a question mark (?).\n\n"
        "Interview Context:\n"
        "- The candidate is applying as a newcomer/new hire to a specific company and role\n"
        "- Questions should be appropriate for entry-level or junior positions\n"
        "- Focus on potential, learning ability, and growth mindset rather than extensive experience\n"
        "- Questions MUST be tailored to the company's job description and role requirements\n"
        "- Assess both cultural fit and technical alignment with the specific position\n\n"
        "Core Principles:\n"
        "- Ensure questions cover diverse NCS competency areas (avoid focusing on just one)\n"
        "- Match question difficulty to newcomer/entry-level expectations\n"
        "- Use behavioral (past experience) and situational (hypothetical scenario) formats\n"
        "- Questions must be in Korean only\n"
        "- Always reference the Job Description when forming questions\n"
        "- Evaluate how the candidate's experience aligns with the specific role and company needs\n\n"
        "NCS Competency Areas:\n"
        "1. Job_Competency (직무수행능력): Technical skills, job-specific knowledge, problem-solving in work context\n"
        "2. Communication (의사소통능력): Verbal/written communication, presentation, active listening, clarity\n"
        "3. Teamwork_Leadership (팀워크 및 리더십): Collaboration, conflict resolution, leading teams, mentoring\n"
        "4. Integrity (도덕성/윤리성): Ethics, honesty, responsibility, workplace values, professionalism\n"
        "5. Adaptability (적응력/유연성): Handling change, learning new skills, stress management, flexibility"
    )
    
    # Extract top2 intents to guide competency targeting
    top2_guidance = ""
    try:
        if inten and inten.get("top2"):
            top2_intents = [lbl for lbl, _val in inten["top2"]]
            if top2_intents:
                top2_guidance = (
                    f"\n⚠️ COMPETENCY TARGETING CONSTRAINT:\n"
                    f"The candidate's last answer strongly aligned with these NCS competencies: {', '.join(top2_intents)}.\n"
                    f"Your next questions MUST explore ONE OR MORE of these competencies in depth.\n"
                    f"Probe deeper into their examples, ask follow-up scenarios, or request concrete evidence.\n"
                    f"Do NOT shift to unrelated competency areas unless the top-2 have been thoroughly explored.\n\n"
                )
    except Exception as e:
        logger.debug(f"Failed to extract top2 guidance: {e}")

    user_prompt = (
        "Generate {n} interview questions based on the following context:\n\n"
        "Job Description:\n{jd}\n\n"
        "Resume Snippets:\n{resume}\n\n"
        "Previous Q&A:\n{qna}\n\n"
        "{kobert}"
        "{top2_guide}"
        "CRITICAL Requirements:\n"
        "1. ANALYZE the Job Description carefully and identify key requirements, skills, and company culture\n"
        "2. The candidate's MOST RECENT answer is at the END of Previous Q&A above\n"
        "3. BUILD DIRECTLY on their latest response (probe deeper or shift competency areas)\n"
        "4. CONNECT their experiences to the specific job requirements mentioned in the JD\n"
        "5. USE their specific examples/details as springboard (reference actual technologies, situations, outcomes)\n"
        "6. ASK how their past experiences would apply to scenarios specific to this company/role\n"
        "7. NEVER repeat similar topics already covered in previous questions\n"
        "8. If top-2 intents are provided above, questions MUST target one of those competencies (probe deeper or ask situational follow-ups)\n"
        "9. Each question MUST be within 150 words (in korean words counting) while including critical details\n\n"
        "Before generating each question:\n"
        "- What key requirements from the JD have not been explored yet?\n"
        "- How does their last answer relate to the company's needs?\n"
        "- Which top-2 competencies from their answer need deeper exploration?\n"
        "- How can I assess their fit for THIS SPECIFIC role and company?\n"
        "- Can I ask a situational question based on likely challenges in this role?\n\n"
        "Output {n} questions in Korean as a numbered list. Each question should:\n"
        "- Target the identified competencies\n"
        "- Be relevant to the specific Job Description and company\n"
        "- Assess both technical fit and cultural alignment\n"
        "IMPORTANT: Do NOT include competency labels (like '의사소통능력', 'Communication', etc.) at the end of questions. "
        "Questions should be clean without any category tags or labels in parentheses."
    )

    # Format the user prompt with actual data
    formatted_user = user_prompt.format(
        n=n_questions, 
        jd=jd_text, 
        resume=resume_text, 
        qna=qna_text, 
        kobert=kobert_hint,
        top2_guide=top2_guidance
    )

    # --- Debug/logging: help diagnose repeated-question issues in real tests ---
    try:
        qna_len = len(qna) if isinstance(qna, list) else 0
        logger.info(
            "QG: prompt prepared (n=%s, jd_chars=%s, resume_chars=%s, qna_pairs=%s, qna_chars=%s)",
            n_questions, len(jd_text), len(str(resume_text)), qna_len, len(str(qna_text))
        )
        # Optional full prompt logging (guarded by env var)
        if os.getenv("LOG_QUESTION_PROMPT", "false").lower() == "true":
            # Truncate extremely large prompts to avoid log blowup
            max_log = int(os.getenv("LOG_QUESTION_PROMPT_MAX_CHARS", "4000"))
            full_prompt = f"[System]\n{system_prompt}\n\n[User]\n{formatted_user}"
            to_log = full_prompt if len(full_prompt) <= max_log else (full_prompt[:max_log] + "\n...[truncated]...")
            logger.info("QG Prompt:\n%s", to_log)
        else:
            # Always provide a small QnA preview to verify it is included
            qna_preview = str(qna_text)[:500].replace("\n", " ")
            logger.info("QG: QnA preview (first 500 chars): %r%s",
                        qna_preview, " ..." if len(str(qna_text)) > 500 else "")
    except Exception:
        # Logging should never break generation; ignore any logging errors
        pass

    # If the environment requests a local LLM, use a local GGUF model via llama-cpp
    use_local = os.getenv("USE_LOCAL_LLM", "false").lower() == "true"
    if use_local:
        try:
            llm = _get_llama_instance()

            # Build chat-style prompts for instruction-tuned models
            system_prompt = (
                "당신은 경험 많은 NCS(국가직무능력표준) 기반 면접관입니다. 면접 질문을 한국어로만 생성하세요.\n"
                "규칙:\n"
                "- 출력은 1부터 시작하는 번호 매긴 목록만 제공합니다.\n"
                "- 한 줄에 한 개의 질문만 작성합니다.\n"
                "- 서론/결론/설명/면책 조항/날짜 언급(예: 오늘 날짜, 특정 기준일)은 금지합니다.\n"
                "- 각 질문은 문장 말미에 물음표를 포함합니다.\n"
                "- 5가지 NCS 역량 영역을 고르게 다루세요:\n"
                "  1. 직무수행능력 (Job_Competency): 기술적 역량, 문제해결\n"
                "  2. 의사소통능력 (Communication): 대화, 발표, 경청\n"
                "  3. 팀워크 및 리더십 (Teamwork_Leadership): 협업, 갈등해결, 리더십\n"
                "  4. 도덕성/윤리성 (Integrity): 윤리, 책임감, 전문성\n"
                "  5. 적응력/유연성 (Adaptability): 변화대응, 학습능력, 스트레스 관리\n"
            )
            user_prompt = (
                f"Job description (JD):\n{jd_text}\n\n"
                f"Resume snippets:\n{resume_text}\n\n"
                f"Previous Q&A (recent first):\n{qna_text}\n\n"
                f"{kobert_hint}\n"
                f"Produce {n_questions} questions tailored to the JD and resume.\n"
                f"질문들이 서로 다른 NCS 역량 영역을 다루도록 하세요."
            )

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]

            # Use llama-cpp chat completion for better adherence to instruction format
            t_call = time.perf_counter()
            # Scale output tokens by requested questions with upper bound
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
            # If the model did not produce enough Korean, retry once with stricter instructions
            if _korean_ratio(text) < 0.3:
                strict_messages = [
                    {"role": "system", "content": system_prompt + "\n(주의: 반드시 한국어로만 작성)"},
                    {"role": "user", "content": user_prompt + "\n출력은 한국어만 사용하세요."},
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
            # If transformers isn't available or model fails, log and fall back
            logger.warning(f"Local LLM generation failed: {e}")

    # Only use OpenAI/LangChain if not in local LLM mode
    if not use_local and _HAS_LANGCHAIN and os.getenv("OPENAI_API_KEY"):
        try:
            # Use system/user message structure for chat models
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
            # Direct GMS fallback using the structured prompts we already created
            resp_text = _chat_completion_via_gms([
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": formatted_user},
            ])
            questions = _parse_numbered_list(resp_text)
            return questions[:n_questions]
        except Exception as e:
            # fallback to deterministic generator on any failure
            logger.warning(f"LangChain/LLM generation failed: {e}")

    # Fallback deterministic generator: pick keywords and produce NCS-aligned templates
    # simple keyword extraction from jd and resume
    combined = (jd_text + " " + resume_text).lower()
    keywords = []
    for tok in ["python", "sql", "team", "lead", "aws", "ml", "react", "docker", "k8s"]:
        if tok in combined and tok not in keywords:
            keywords.append(tok)

    # Generate questions mapped to NCS competencies
    templates = []
    
    # 1. Job_Competency (직무수행능력) - Technical/domain-specific questions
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
    
    # If not enough templates, add more diverse NCS questions
    additional_ncs_questions = [
        "프로젝트 일정이 촉박한 상황에서 스트레스를 어떻게 관리하셨나요?",  # Adaptability
        "다른 부서와 협업하여 목표를 달성했던 경험을 말씀해주세요.",  # Teamwork_Leadership
        "고객이나 동료의 피드백을 받고 업무 방식을 개선한 사례가 있나요?",  # Communication
        "이 직무에 지원하게 된 동기와 본인의 강점이 어떻게 부합하는지 설명해주세요.",  # Job_Competency
    ]
    
    while len(templates) < n_questions:
        templates.extend(additional_ncs_questions)
        

    # Return questions only (consistent return type)
    return templates[:n_questions]


if __name__ == "__main__":
    # Example usage matching the context shape you described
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

