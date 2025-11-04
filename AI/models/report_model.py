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
from fpdf import FPDF

# Try importing LangChain (same pattern as question_model.py)
_HAS_LANGCHAIN = True
try:
    from langchain.prompts import PromptTemplate
    from langchain.llms import OpenAI
    from langchain.chains import LLMChain
except Exception:
    _HAS_LANGCHAIN = False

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
    output_path: str
) -> str:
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
        audio_analysis = _mock_audio_analysis(audio_file)
        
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
        )

        # Get response analysis (either from LangChain or mock)
        if _HAS_LANGCHAIN and os.getenv("OPENAI_API_KEY"):
            try:
                template = PromptTemplate(
                    input_variables=["question", "answer", "audio_insights", "jd"],
                    template=analysis_prompt
                )
                llm = OpenAI(temperature=0.3)
                chain = LLMChain(llm=llm, prompt=template)
                analysis = chain.run({
                    "question": qa["question"],
                    "answer": qa["answer"],
                    "audio_insights": _format_audio_insights(audio_analysis),
                    "jd": jd_text
                })
            except Exception as e:
                print(f"LLM analysis failed: {e}")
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
    if _HAS_LANGCHAIN and os.getenv("OPENAI_API_KEY"):
        try:
            template = PromptTemplate(
                input_variables=["jd", "detailed_results"],
                template=overall_prompt
            )
            llm = OpenAI(temperature=0.3)
            chain = LLMChain(llm=llm, prompt=template)
            overall_evaluation = chain.run({
                "jd": jd_text,
                "detailed_results": "\n\n".join(
                    f"Q{i+1}: {a['assessment']}" 
                    for i, a in enumerate(detailed_analysis)
                )
            })
        except Exception as e:
            print(f"LLM evaluation failed: {e}")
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

    # Generate PDF report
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
    pdf.output(output_path)
    
    return output_path