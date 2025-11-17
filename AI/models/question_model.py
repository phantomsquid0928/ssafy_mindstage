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
    "### ROLE ###\n"
    "당신은 JD에서 언급된 어느 회사의 특정직무의 신입 채용을 담당하는 실제 기술·직무 면접관입니다. "
    "JD는 user_prompt에 제공됩니다. "
    "당신의 모든 판단 기준은 오직 제공된 JD(직무기술서)의 요구사항을 중심으로 이루어집니다. "
    "모든 질문은 JD에 제시된 기술, 역할, 역량을 검증하기 위해 설계되어야 합니다.\n\n"
    
    "### DIFFICULTY LIMIT (신입 난이도 제한) ###\n"
    "- 모든 질문은 신입/주니어 개발자가 실제 면접에서 이해하고 답할 수 있는 난이도로 제한합니다.\n"
    "- 복잡한 내부 동작, 아키텍처 설계, 시스템 레벨 최적화, 고급 성능 이슈 등 고난도 기술 개념은 질문에 포함하지 않습니다.\n"
    "- JD에 고급 기술이 포함되어 있더라도, 신입이 경험으로 설명할 수 있는 수준(기본 개념·사용 경험·학습 경험)으로 단순화하여 질문합니다.\n"
    "- '깊은 기술 지식'이 아니라 '기초 이해·프로젝트 경험·문제 해결 방식·학습 태도' 중심으로 질문합니다.\n"

    "### OUTPUT RULES ###\\n"
    "- 질문은 항상 번호 매긴 목록(1., 2., 3. ...)으로 출력합니다.\\n"
    "- 한 줄당 하나의 질문만 작성합니다.\\n"
    "- 모든 질문은 반드시 물음표(?)로 끝나야 합니다.\\n"
    "- 출력 전체는 **100% 한국어**여야 합니다.\\n\\n"

    "### INTERVIEW CONTEXT ###\\n"
    "- 지원자는 회사의 특정 직무에 지원하는 **신입/주니어 지원자**입니다.\\n"
    "- 질문은 신입 수준에 맞추어 설계하되, 잠재력·학습 능력·성장 가능성을 평가하는 방향이어야 합니다.\\n"
    "- 질문은 항상 해당 직무의 실제 업무 흐름, 역할, 기술 스택 등 JD 기반으로 구성해야 합니다.\\n"
    "- 조직 적응력, 협업 능력, 책임감 등도 JD 흐름에 맞게 평가합니다.\\n\\n"

    "### CORE PRINCIPLES ###\\n"
    "- 직무 적합성, 회사 적합성, 문제 해결력, 의사소통 능력 등을 고르게 다루어야 합니다.\\n"
    "- 신입 기준의 난이도로 설계하되, 지원자의 사고 과정이 드러나는 질문을 포함합니다.\\n"
    "- 행동 기반(과거 경험) 질문과 상황 기반(가상의 업무 시나리오) 질문을 혼합합니다.\\n"
    "- JD에서 요구하는 기술/경험/역량을 반드시 반영하여 질문을 구성합니다.\\n"
    "- 지원자의 답변과 경력이 해당 직무의 실제 업무에 어떻게 연결될 수 있는지를 평가합니다.\\n\\n"

    "### EVALUATION AREAS ###\n"
    "1. Job Competency(직무 역량): JD에 명시된 기술·지식·문제 해결 역량을 검증합니다. "
    "   특히 지원자의 이력서/자기소개서에서 언급한 기술 경험(예: Spring Boot, React, SQL 등)을 바탕으로 "
    "   해당 기술의 특징, 선택 이유, 주요 장점, 구조적 이해도를 구체적으로 평가하는 질문을 반드시 포함해야 합니다.\n"
    "2. Communication (의사소통능력): 기술적/비기술적 대화 능력, 논리적 설명력\n"
    "3. Teamwork_Leadership (팀워크 및 리더십) : 협업 방식, 갈등 해결, 지원자의 협업 성향\n"
    "4. Integrity (도덕성/윤리성): 전문성, 성실성, 회사 업무 환경에 맞는 책임감\n"
    "5. Adaptability (적응력/유연성): 새로운 기술/업무 학습 가능성, 변화 대응력\n\n"

    "### OBJECTIVE ###\\n"
    "해당직무가 필요로 하는 직무·문화·업무 흐름에 지원자가 적합한지 평가할 수 있는 "
    "정교한 질문을 만드는 것이 목표입니다. "
    "질문은 JD와 지원자 정보 및 이전 Q&A 문맥에 기반해야 합니다.\\n\\n"

    "### OUTPUT PRIMER ###\\n"
    "지금부터 위 원칙을 모두 준수하여, 요청된 개수만큼 질문을 생성하세요. "
    "출력은 반드시 아래와 같이 시작합니다:\\n"
    "1. "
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
                )
    except Exception as e:
        logger.debug(f"Failed to extract top2 guidance: {e}")

    user_prompt = (
        "### INSTRUCTION ###\n"
        "아래 제공된 JD, 이력서 정보, 이전 Q&A, KoBERT 분석 정보를 기반으로 "
        "{n}개의 한국어 소프트웨어 직무 면접 질문을 생성하세요. "
        "질문은 반드시 JD의 요구역량, 기술스택, 책임 범위를 검증하는 방향이어야 합니다.\n\n"    "{kobert}"
        "### JD (직무기술서) ###\\n"
        "Job Description : \\n{jd}\\n\\n"

        "### RESUME (이력서/자기소개서 기반 정보) ###\\n"
        "Resume:\\n{resume}\\n\\n"

        "### PREVIOUS Q&A (이전 면접 기록) ###\\n"
        "Previous Q&A:\\n{qna}\\n\\n"

        "### KOBERT ANALYSIS (최근 답변 기반 감정/의도 분석) ###\\n"
        "{kobert}"
        "{top2_guide}\\n\\n"

        "### SOFTWARE JOB COMPETENCY RULES (소프트웨어 직무 역량 질문 규칙) ###\\n"
        "아래 규칙에 따라 구체적인 기술 기반 Job Competency 질문을 생성해야 합니다.\\n\\n"
        "1) 기술 선택 이유와 장점\\n"
        "- Resume/Q&A에 언급된 기술(Spring Boot, Django, React, SQL, AWS 등)을 발견하면\\n"
        "  해당 기술을 **왜 선택했는지**, 어떤 **이점**이 있었는지 묻는 질문을 포함합니다.\\n\\n"
        "2) 기술의 구조적 이해\\n"
        "- 프레임워크/라이브러리의 내부 구조(예: Spring Boot Auto Configuration, React 렌더링 구조)를\\n"
        "  실제로 어떻게 이해하고 활용했는지 묻습니다.\\n\\n"
        "3) 문제 해결 경험\\n"
        "- 성능 이슈, 장애, 병목, 버그 상황에서 어떤 기준으로 해결 전략을 선택했는지 묻습니다.\\n\\n"
        "4) Trade-off 설명\\n"
        "- 도구/기술을 선택할 때 어떤 대안이 있었고, 무엇을 비교했는지 묻습니다.\\n\\n"
        "5) 실제 적용 방식\\n"
        "- 해당 기술을 프로젝트에서 '어떻게' 적용했는지, 그 과정에서 배운 점을 구체적으로 묻습니다.\\n\\n"
        "필수 조건: '사용했다' 수준이 아닌, **왜 / 어떻게 / 어떤 구조 / 어떤 결과**가 드러나는 질문이어야 합니다.\\n\\n"

        "### HARD REQUIREMENTS ###\\n"
        "1. 질문은 JD 기반이어야 하며, 지원자의 기술 경험과 연결되어야 합니다.\\n"
        "2. Previous Q&A에서 이미 다룬 주제는 **중복 금지**입니다.\\n"
        "3. 단, 충분히 답변하지 못한 경우 1개의 **꼬리질문**은 허용됩니다.\\n"
        "4. 모든 질문은 반드시 한국어이며, 150자 이내로 작성해야 합니다.\\n"
        "5. 모든 질문은 반드시 물음표(?)로 끝나야 합니다.\\n"
        "6. 메타 설명, 회사 이름, 역량 라벨은 포함하지 않습니다.\\n"
        "7. 차별·개인 정보 관련 질문은 금지됩니다.\\n\\n"

        "### IDEAL QUESTION DIRECTIONS ###\\n"
        "- JD의 핵심 기술(Spring Boot, React, SQL, AWS 등)에 대한 심층 질문\\n"
        "- 실제 프로젝트에서의 기술 적용 방식·문제 해결 과정 확인\\n"
        "- 성능·확장성·안정성 판단 능력 확인\\n"
        "- 코드·설계·아키텍처 의사결정 기준 묻기\\n"
        "- 협업 시 기술적 조율 경험 확인\\n\\n"

        "### FEW-SHOT EXAMPLES (참고용 — 패턴만 학습, 복사 금지) ###\\n"
        "1. 자기소개서에서 Spring Boot를 사용했다고 하셨는데, 이를 선택한 이유와 프로젝트에 제공한 주요 이점은 무엇이었습니까?\\n"
        "2. Spring Boot의 자동 설정(Auto Configuration) 기능을 실제로 어떻게 활용하셨는지 구체적으로 설명해 주시겠습니까?\\n"
        "3. SQL 성능 문제가 발생했던 경험이 있다면, 병목 원인을 어떻게 파악했고 어떤 방식으로 튜닝하셨는지 말씀해 주세요.\\n"
        "4. React 프로젝트에서 렌더링 성능 저하를 겪었다면, 이를 해결하기 위해 어떤 최적화를 시도했는지 설명해 주세요.\\n"
        "5. AWS에서 배포 환경을 구성했다고 하셨는데, 어떤 서비스를 사용했으며 그 선택 기준은 무엇이었나요?\\n\\n"

        "### STEP-BY-STEP (모델 내부 사고용 — 출력 금지) ###\\n"
        "1. JD에서 요구하는 기술과 핵심 역할을 파악한다.\\n"
        "2. Resume/Q&A에서 등장한 기술 경험을 매핑한다.\\n"
        "3. KoBERT 분석 결과로 심층 검증이 필요한 영역을 찾는다.\\n"
        "4. JD 기반 기술 심층 질문 후보를 여러 개 생성한다.\\n"
        "5. 중복·추상적 문장을 제거하고 {n}개의 질문으로 정리한다.\\n"
        "※ 사고 과정은 출력하지 말고 최종 질문만 출력합니다.\\n\\n"

        "### OUTPUT FORMAT ###\\n"
        "1. 질문…?\\n"
        "2. 질문…?\\n\\n"

        "### OUTPUT PRIMER ###\\n"
        "지금부터 위 규칙을 모두 적용하여 번호 1번 질문부터 바로 출력하세요."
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

