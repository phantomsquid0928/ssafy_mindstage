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

# Try importing LangChain; keep module usable even if it's not installed.
_HAS_LANGCHAIN = True
try:
    from langchain.prompts import PromptTemplate
    from langchain.chains import LLMChain
    # LLM implementations have moved to langchain-community. Try that first,
    # fall back to the older langchain.llms for backwards compatibility.
    try:
        from langchain_community.llms import OpenAI
    except Exception:
        from langchain.llms import OpenAI
except Exception:
    _HAS_LANGCHAIN = False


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
    llm = OpenAI(temperature=0.1)
    chain = LLMChain(llm=llm, prompt=template)
    try:
        result = chain.run(question=question, jd=jd, history=history_text)
        return int(result.strip())
    except:
        return 1  # Default to friendly on error

def generate_questions_from_context(context: Dict[str, Any], n_questions: int = 3) -> tuple[List[str], List[int]]:
    """
    Generate interview questions from the provided context.

    Parameters
    - context: dict with keys: 'jd' (str), 'resume' (list[dict]), 'qna' (list[dict])
    - n_questions: how many questions to generate

    Returns: tuple of (list of question strings, list of interviewer types)

    Notes: If LangChain + an LLM is available and configured, this will call
    the LLM. Otherwise the function returns a set of heuristic questions based
    on keywords from the JD and resume.
    """
    jd_text = context.get("jd") or context.get("jd_text") or ""
    resume = context.get("resume") or context.get("resume_text") or []
    qna = context.get("qna") or context.get("qna_history") or []

    resume_text = resume if isinstance(resume, str) else _flatten_resume(resume)
    qna_text = qna if isinstance(qna, str) else _flatten_qna(qna)

    prompt = (
        "You are an experienced technical interviewer.\n"
        "Given the job description, candidate resume snippets, and prior Q&A,\n"
        "generate {n} concise, relevant interview questions tailored to the role and candidate.\n"
        "Return them as a numbered list.\n\n"
        "Job description:\n{jd}\n\n"
        "Resume snippets:\n{resume}\n\n"
        "Previous Q&A:\n{qna}\n\n"
        "Produce {n} questions."
        "use korean."
    )

    rendered = prompt.format(n=n_questions, jd=jd_text, resume=resume_text, qna=qna_text)

    # If the environment requests a local LLM, try to use Hugging Face transformers
    use_local = os.getenv("USE_LOCAL_LLM", "false").lower() == "true"
    if use_local:
        try:
            # transformers is optional; if not installed we'll fall back later
            from transformers import pipeline
            import torch

            model_name = os.getenv("LOCAL_LLM_MODEL", "gpt2")
            # device_map: use GPU if available else CPU
            device = 0 if torch.cuda.is_available() else -1
            gen = pipeline("text-generation", model=model_name, device=device)
            # Keep generation reasonably short; this is for question generation only
            out = gen(rendered, max_length=256, do_sample=True, temperature=0.7, num_return_sequences=1)
            resp = out[0]["generated_text"]
            questions = _parse_numbered_list(resp)
            return questions[:n_questions]
        except Exception as e:
            # If transformers isn't available or model fails, log and fall back
            print(f"Local LLM generation failed or transformers not available: {e}")

    # Only use OpenAI/LangChain if not in local LLM mode
    if not use_local and _HAS_LANGCHAIN and os.getenv("OPENAI_API_KEY"):
        try:
            template = PromptTemplate(input_variables=["input"], template="{input}")
            llm = OpenAI(temperature=0.3)
            chain = LLMChain(llm=llm, prompt=template)
            resp = chain.run(rendered)
            questions = _parse_numbered_list(resp)
            # Ensure we have at most n_questions and determine interviewer types
            questions = questions[:n_questions]
            interviewer_types = [
                determine_interviewer_type(q, jd_text, qna) 
                for q in questions
            ]
            return questions, interviewer_types
        except Exception as e:
            # fallback to deterministic generator on any failure
            print(f"LangChain/LLM generation failed: {e}")

    # Fallback deterministic generator: pick keywords and produce templates
    # simple keyword extraction from jd and resume
    combined = (jd_text + " " + resume_text).lower()
    keywords = []
    for tok in ["python", "sql", "team", "lead", "aws", "ml", "react", "docker", "k8s"]:
        if tok in combined and tok not in keywords:
            keywords.append(tok)

    # Generate questions and their corresponding types
    templates = []
    types = []
    
    # Technical questions (strict interviewer - 0)
    if "python" in keywords:
        templates.append("Tell me about a challenging Python project you worked on and what you learned.")
        types.append(0)
    if "sql" in keywords:
        templates.append("Describe a difficult query or database design problem you solved.")
        types.append(0)
    if "aws" in keywords:
        templates.append("What's your experience deploying services on AWS? Which services did you use and why?")
        types.append(0)
    if "ml" in keywords:
        templates.append("Explain a machine learning project you completed and how you validated its performance.")
        types.append(0)
    if "react" in keywords:
        templates.append("How do you structure a React application for maintainability and performance?")
        types.append(0)
    if "docker" in keywords or "k8s" in keywords:
        templates.append("Describe your experience containerizing applications and running them in production.")
        types.append(0)

    # Behavioral questions (friendly interviewer - 1)
    if "team" in keywords or "lead" in keywords:
        templates.append("Can you share an example of how you handled team challenges and helped deliver successfully?")
        types.append(1)

    # If not enough templates, add generic behavioral/role-fit questions (friendly - 1)
    while len(templates) < n_questions:
        templates.append(
            "Why are you interested in this role and how does your background make you a good fit?"
        )
        types.append(1)

    # Return both questions and interviewer types
    return templates[:n_questions], types[:n_questions]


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
    questions, interviewer_types = generate_questions_from_context(example_context, n_questions=4)
    print("Generated questions:")
    for q, t in zip(questions, interviewer_types):
        print(f"[{'Strict' if t == 0 else 'Friendly'}] {q}")

