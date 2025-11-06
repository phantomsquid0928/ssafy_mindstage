"""Report generation model.

This module provides functions to generate interview reports by analyzing:
1. Question-Answer content
2. Audio responses (tone, confidence, speech patterns)
3. Overall interview performance

The implementation uses LangChain + LLM for analysis and report generation.
Audio analysis is currently mocked but designed to be replaced with actual model.
"""

from typing import Dict, Any, List
import os
from pathlib import Path
from datetime import datetime
import time
import logging

logger = logging.getLogger(__name__)
try:
    from fpdf import FPDF
    _HAS_FPDF = True
except Exception:
    FPDF = None
    _HAS_FPDF = False

# Try importing LangChain (prefer chat models for GMS)
_HAS_LANGCHAIN = True
_HAS_CHAT = True
try:
    from langchain.prompts import PromptTemplate
    from langchain.chains import LLMChain
    try:
        from langchain.chat_models import init_chat_model, ChatOpenAI
    except Exception:
        try:
            from langchain.chat_models import ChatOpenAI  # type: ignore
            init_chat_model = None  # type: ignore
        except Exception:
            _HAS_CHAT = False
    # Keep legacy LLM import for fallback if needed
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

_OPENAI_CHAT = None
from threading import Lock as _Lock
_OPENAI_CHAT_LOCK = _Lock()

def _get_openai_chat():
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
        try:
            use_init = os.getenv("USE_INIT_CHAT_MODEL", "false").lower() == "true"
            if use_init and 'init_chat_model' in globals() and callable(init_chat_model):  # type: ignore
                try:
                    _OPENAI_CHAT = init_chat_model(model_name, model_provider="openai")  # type: ignore
                    logger.info(f"Initialized chat model via init_chat_model: {model_name}")
                    return _OPENAI_CHAT
                except Exception as e:
                    logger.warning(f"init_chat_model failed, falling back to ChatOpenAI: {e}")
            # Prefer provider signature when available
            api_key = os.getenv("OPENAI_API_KEY") or os.getenv("GMS_KEY")
            try:
                _OPENAI_CHAT = ChatOpenAI(model=model_name, temperature=0.3, base_url=base_url, api_key=api_key)  # type: ignore
                logger.info(f"Initialized ChatOpenAI (provider) model: {model_name} with base {base_url}")
            except Exception:
                _OPENAI_CHAT = ChatOpenAI(model=model_name, temperature=0.3, openai_api_base=base_url)  # type: ignore
                logger.info(f"Initialized ChatOpenAI (legacy) model: {model_name} with base {base_url}")
        except Exception as e:
            logger.warning(f"Failed to initialize chat model: {e}")
            _OPENAI_CHAT = None
        return _OPENAI_CHAT

def _mock_audio_analysis(wav_path: str) -> Dict[str, Any]:
    """
    Mock function to simulate audio analysis.
    To be replaced with actual audio model analysis.
    """
    return {
        "confidence_level": 0.85,
        "speaking_pace": "moderate",
        "tone": "professional",
        "hesitations": 2,
        "filler_words": ["um", "like"],
        "emotion_scores": {
            "confident": 0.8,
            "nervous": 0.2,
            "enthusiastic": 0.7
        }
    }

def _format_audio_insights(audio_analysis: Dict[str, Any]) -> str:
    """Format audio analysis into readable text."""
    return (
        f"Speech Analysis:\n"
        f"- Confidence Level: {audio_analysis['confidence_level']*100:.1f}%\n"
        f"- Speaking Pace: {audio_analysis['speaking_pace']}\n"
        f"- Tone: {audio_analysis['tone']}\n"
        f"- Number of Hesitations: {audio_analysis['hesitations']}\n"
        f"- Emotional Indicators:\n"
        f"  * Confidence: {audio_analysis['emotion_scores']['confident']*100:.1f}%\n"
        f"  * Enthusiasm: {audio_analysis['emotion_scores']['enthusiastic']*100:.1f}%\n"
    )

def generate_interview_report(
    context: Dict[str, Any],
    audio_files: List[str],
    output_path: str | None
) -> str | Dict[str, Any]:
    """
    Generate comprehensive interview report combining text and audio analysis.
    
    Parameters:
    - context: Dict with 'jd', 'resume', and 'qna' (same as question_model)
    - audio_files: List of paths to WAV files containing interview responses
    - output_path: Where to save the PDF report
    
    Returns: Path to generated PDF report
    """
    # Extract context
    jd_text = context.get("jd", "")
    resume = context.get("resume", [])
    qna_history = context.get("qna", [])

    # Analyze each QnA pair with corresponding audio
    detailed_analysis = []
    for i, (qa, audio_file) in enumerate(zip(qna_history, audio_files)):
        # Get mock audio analysis (replace with real model later)
        t_audio = time.perf_counter()
        audio_analysis = _mock_audio_analysis(audio_file)
        logger.info(f"Audio analysis (mock) for item {i+1} took {time.perf_counter() - t_audio:.3f}s")
        
        # Prepare analysis prompt
        analysis_prompt = (
            "You are an expert interview assessor. Analyze this interview response:\n"
            "Question: {question}\n"
            "Answer: {answer}\n\n"
            "Audio Analysis:\n{audio_insights}\n\n"
            "Job Description Context:\n{jd}\n\n"
            "Provide a detailed assessment of:\n"
            "1. Answer relevance and completeness\n"
            "2. Communication clarity\n"
            "3. Technical accuracy\n"
            "4. Areas for improvement\n"
            "Keep the analysis professional and constructive."
            "use korean."
        )

        # Get response analysis (either from local HF model, LangChain or mock)
        use_local = os.getenv("USE_LOCAL_LLM", "false").lower() == "true"
        if use_local:
            try:
                from transformers import pipeline
                import torch

                model_name = os.getenv("LOCAL_LLM_MODEL", "gpt2")
                gen = pipeline(
                    "text-generation",
                    model=model_name,
                    device="cpu",
                    torch_dtype=torch.float32,  # Avoid dynamic features
                    config={'use_cache': True}
                )
                prompt_text = analysis_prompt.format(
                    question=qa["question"],
                    answer=qa["answer"],
                    audio_insights=_format_audio_insights(audio_analysis),
                    jd=jd_text
                )
                t_llm = time.perf_counter()
                out = gen(prompt_text, max_length=512, do_sample=True, temperature=0.7, num_return_sequences=1)
                analysis = out[0]["generated_text"]
                logger.info(f"Local transformers analysis took {time.perf_counter() - t_llm:.3f}s")
            except Exception as e:
                logger.warning(f"Local LLM analysis failed or transformers not available: {e}")
                analysis = "Analysis currently unavailable"
        elif _HAS_LANGCHAIN and os.getenv("OPENAI_API_KEY"):
            try:
                template = PromptTemplate(
                    input_variables=["question", "answer", "audio_insights", "jd"],
                    template=analysis_prompt
                )
                llm = _get_openai_chat()
                if llm is None:
                    raise RuntimeError("Chat model unavailable")
                chain = LLMChain(llm=llm, prompt=template)
                t_openai = time.perf_counter()
                analysis = chain.run({
                    "question": qa["question"],
                    "answer": qa["answer"],
                    "audio_insights": _format_audio_insights(audio_analysis),
                    "jd": jd_text
                })
                logger.info(f"OpenAI analysis took {time.perf_counter() - t_openai:.3f}s")
            except Exception as e:
                logger.warning(f"LLM analysis failed: {e}")
                analysis = "Analysis currently unavailable"
        else:
            # Mock analysis for testing
            analysis = (
                f"Analysis of Response {i+1}:\n"
                f"1. Answer Relevance: The response directly addresses the question\n"
                f"2. Communication: Clear and structured delivery\n"
                f"3. Technical Accuracy: Demonstrates good understanding\n"
                f"4. Improvement Areas: Could provide more specific examples\n"
            )
        
        detailed_analysis.append({
            "qa": qa,
            "audio_analysis": audio_analysis,
            "assessment": analysis
        })

    # Generate overall evaluation prompt
    overall_prompt = (
        "You are an expert interview assessor. Based on the following interview data:\n"
        "Job Description:\n{jd}\n\n"
        "Interview Performance:\n{detailed_results}\n\n"
        "Provide a comprehensive evaluation including:\n"
        "1. Overall interview performance\n"
        "2. Key strengths demonstrated\n"
        "3. Areas for improvement\n"
        "4. Fit for the role\n"
        "5. Specific recommendations\n"
        "Be professional, balanced, and constructive in your assessment."
    )

    # Get overall evaluation
    use_local = os.getenv("USE_LOCAL_LLM", "false").lower() == "true"
    if use_local:
        try:
            from transformers import pipeline
            import torch

            model_name = os.getenv("LOCAL_LLM_MODEL", "gpt2")
            device = 0 if torch.cuda.is_available() else -1
            gen = pipeline("text-generation", model=model_name, device=device)
            prompt_text = overall_prompt.format(
                jd=jd_text,
                detailed_results="\n\n".join(
                    f"Q{i+1}: {a['assessment']}" for i, a in enumerate(detailed_analysis)
                )
            )
            t_llm2 = time.perf_counter()
            out = gen(prompt_text, max_length=512, do_sample=True, temperature=0.7, num_return_sequences=1)
            overall_evaluation = out[0]["generated_text"]
            logger.info(f"Local transformers overall evaluation took {time.perf_counter() - t_llm2:.3f}s")
        except Exception as e:
            logger.warning(f"Local LLM overall evaluation failed or transformers not available: {e}")
            overall_evaluation = "Overall evaluation currently unavailable"
    elif _HAS_LANGCHAIN and os.getenv("OPENAI_API_KEY"):
        try:
            template = PromptTemplate(
                input_variables=["jd", "detailed_results"],
                template=overall_prompt
            )
            llm = _get_openai_chat()
            if llm is None:
                raise RuntimeError("Chat model unavailable")
            chain = LLMChain(llm=llm, prompt=template)
            t_openai2 = time.perf_counter()
            overall_evaluation = chain.run({
                "jd": jd_text,
                "detailed_results": "\n\n".join(
                    f"Q{i+1}: {a['assessment']}" 
                    for i, a in enumerate(detailed_analysis)
                )
            })
            logger.info(f"OpenAI overall evaluation took {time.perf_counter() - t_openai2:.3f}s")
        except Exception as e:
            logger.warning(f"LLM evaluation failed: {e}")
            overall_evaluation = "Overall evaluation currently unavailable"
    else:
        # Mock overall evaluation
        overall_evaluation = (
            "Overall Interview Assessment:\n"
            "1. Performance: Strong technical background with good communication\n"
            "2. Key Strengths: Clear explanations, relevant experience\n"
            "3. Areas for Improvement: Could provide more specific examples\n"
            "4. Role Fit: Good match for technical requirements\n"
            "5. Recommendations: Ready for next stage with minor preparation\n"
        )

    # If no output_path is provided, return a structured JSON result instead of writing files
    if output_path is None:
        return {
            "generated_at": datetime.now().strftime('%Y-%m-%dT%H:%M:%S'),
            "overall_evaluation": overall_evaluation,
            "details": detailed_analysis,
        }

    # Generate PDF report (or fallback to plain text if fpdf is unavailable)
    if _HAS_FPDF:
        pdf = FPDF()
        pdf.add_page()
        
        # Add title
        pdf.set_font("Arial", "B", 16)
        pdf.cell(0, 10, "Interview Assessment Report", ln=True, align="C")
        pdf.ln(10)
        
        # Add date
        pdf.set_font("Arial", "", 12)
        pdf.cell(0, 10, f"Date: {datetime.now().strftime('%Y-%m-%d')}", ln=True)
        pdf.ln(10)
        
        # Add overall evaluation
        pdf.set_font("Arial", "B", 14)
        pdf.cell(0, 10, "Overall Evaluation", ln=True)
        pdf.set_font("Arial", "", 12)
        pdf.multi_cell(0, 10, overall_evaluation)
        pdf.ln(10)
        
        # Add detailed analysis for each response
        pdf.set_font("Arial", "B", 14)
        pdf.cell(0, 10, "Detailed Response Analysis", ln=True)
        
        for i, analysis in enumerate(detailed_analysis):
            pdf.set_font("Arial", "B", 12)
            pdf.cell(0, 10, f"Question {i+1}", ln=True)
            pdf.set_font("Arial", "", 12)
            pdf.multi_cell(0, 10, f"Q: {analysis['qa']['question']}")
            pdf.multi_cell(0, 10, f"A: {analysis['qa']['answer']}")
            pdf.multi_cell(0, 10, analysis['assessment'])
            pdf.ln(5)
        
        # Save the PDF
        t_pdf = time.perf_counter()
        pdf.output(output_path)
        logger.info(f"PDF report written to {output_path} in {time.perf_counter() - t_pdf:.3f}s")
        return output_path
    else:
        # Fallback: write a plain-text report so callers still receive an artifact
        txt_path = os.path.splitext(output_path)[0] + ".txt"
        t_txt = time.perf_counter()
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("Interview Assessment Report\n")
            f.write(f"Date: {datetime.now().strftime('%Y-%m-%d')}\n\n")
            f.write("Overall Evaluation\n")
            f.write(overall_evaluation + "\n\n")
            f.write("Detailed Response Analysis\n")
            for i, analysis in enumerate(detailed_analysis):
                f.write(f"Question {i+1}\n")
                f.write(f"Q: {analysis['qa']['question']}\n")
                f.write(f"A: {analysis['qa']['answer']}\n")
                f.write(analysis['assessment'] + "\n\n")
        logger.info(f"Text report written to {txt_path} in {time.perf_counter() - t_txt:.3f}s")
        return txt_path