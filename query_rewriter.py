"""
Contextual Query Rewriter for Nursing Career Awareness RAG Chatbot.

Transforms dependent follow-up questions into standalone, context-aware retrieval queries
using recent conversation history while preserving original questions for answer generation.
"""

import os
import sys
import time
import re
import logging
from typing import List, Dict, Any, Tuple, Optional

# Setup logger
logger = logging.getLogger("QueryRewriter")

REWRITER_TIMEOUT = int(os.getenv("QUERY_REWRITER_TIMEOUT", "45"))

REWRITE_PROMPT_TEMPLATE = """You are a search query reformulator for a nursing career and education assistant.
Given the chat history and a follow-up question, rewrite the follow-up question into a single, standalone search query.

Rules:
1. Replace pronouns ("it", "this", "its", "that", "the course", "the program") with the exact qualification or topic from chat history.
2. If no foreign country is mentioned, default to India / Tamil Nadu. If an overseas country (like UK, Canada, Australia) is mentioned, preserve that country.
3. Keep the specific intent of the follow-up question (e.g. duration, syllabus, eligibility, career, higher education, registration).
4. If the student recently shifted to a new qualification (e.g. "What about GNM?"), keep the exact intent and relevant constraints (such as gender or jurisdiction) of the previous student question, and substitute the new qualification as the subject. Do NOT invent a different intent and do NOT combine previous qualifications.
5. Output ONLY the standalone search query. Do NOT answer the question. No quotes, explanations, or prefixes.

Examples:
Chat History:
Student: What is B.Sc Nursing?
Assistant: B.Sc Nursing is a 4-year undergraduate degree program.
Follow-up: What about GNM?
Rewritten Query: What is GNM in India?

Chat History:
Student: Can boys study B.Sc Nursing?
Assistant: Yes, boys can study B.Sc Nursing in India.
Follow-up: What about GNM?
Rewritten Query: Can boys study GNM in India?
Chat History:
Student: What is B.Sc Nursing?
Assistant: B.Sc Nursing is a 4-year undergraduate degree program.
Follow-up: How many years does it take?
Rewritten Query: What is the duration of the B.Sc Nursing programme in India?

Chat History:
Student: What is GNM?
Assistant: General Nursing and Midwifery is a 3-year diploma.
Follow-up: What can I study after completing it?
Rewritten Query: What higher education programmes can I study after completing GNM in India?

Chat History:
Student: How can an Indian nurse work in the UK?
Assistant: You need registration with the UK Nursing and Midwifery Council (NMC).
Follow-up: What is the exam?
Rewritten Query: What exam is required for nursing registration with the UK NMC?

Chat History:
{history}
Follow-up: {question}
Rewritten Query:"""


# Pattern for pronouns and anaphoric references
DEPENDENT_PATTERNS = [
    r"\b(it|its|this|that|these|those|they|them|their)\b",
    r"\bthe (course|program|programme|degree|diploma|exam|test|examination|college|syllabus|job|career|specialization|council)\b",
    r"\b(after that|after it|after this|after completing it|after completing this|after completing|after graduating)\b",
    r"\b(which one|which of these|which of them)\b"
]

# Patterns for elliptical / incomplete questions that imply antecedent context
ELLIPTICAL_PATTERNS = [
    r"^(how many years|how long|what is the duration|what is its duration)",
    r"^(what subjects|what are the subjects|what is taught)",
    r"^(what jobs|what are the jobs|what career|what are the career opportunities)",
    r"^(what can i study|what to study|can i pursue)",
    r"^(what (is|are) (the )?(eligibility|requirements|eligibility requirements|criteria)|is it compulsory|is neet compulsory)",
    r"^(what is the fee|how much does it cost|what if i cannot afford)",
    r"^(what documents|what certificates|how to apply)",
    r"^(what is nmc registration|what is the exam|which exam)",
    r"^(what|how)\s+about\b",
    r"^and\s+(for|about|what\s+about)\b"
]

# Named nursing qualifications
NAMED_QUALIFICATIONS = [
    r"\bb\.?sc\b",
    r"\bgnm\b",
    r"\banm\b",
    r"\bm\.?sc\b",
    r"\bpost basic\b",
    r"\bpb b\.?sc\b",
    r"\bnpcc\b",
    r"\bdiploma in nursing\b"
]


def is_rewrite_needed(question: str, history: Optional[List[Dict[str, str]]]) -> bool:
    """
    Lightweight heuristic to determine if a question requires contextual rewriting.
    Returns False for standalone questions or when no history exists.
    """
    if not history or len(history) == 0:
        return False

    q_clean = question.strip().lower()

    # Conversational shortcuts and greetings should never be rewritten
    greetings = {"hi", "hello", "hey", "good morning", "good afternoon", "good evening", "vanakkam"}
    if q_clean in greetings:
        return False

    casual = {"who are you", "what can you do", "how can you help", "thank you", "thanks"}
    if any(q_clean.startswith(c) for c in casual):
        return False

    # 1. Check for dependent words / pronouns
    has_dependent_term = any(re.search(pat, q_clean) for pat in DEPENDENT_PATTERNS)

    # 2. Check for elliptical phrasing
    is_elliptical = any(re.search(pat, q_clean) for pat in ELLIPTICAL_PATTERNS)

    # 3. Check if qualification is explicitly named
    has_named_qualification = any(re.search(qpat, q_clean) for qpat in NAMED_QUALIFICATIONS)

    # If it has dependent terms (like "it", "this course"), rewriting is needed even if a qualification is named
    if has_dependent_term:
        return True

    # If it is elliptical (e.g. "What about GNM?", "How many years does it take?"),
    # rewriting is needed to carry over the prior turn's topic/intent even if a new qualification is named
    if is_elliptical:
        return True

    # Special check: Acronym "NMC" in history context with UK
    if "nmc" in q_clean and not ("uk" in q_clean or "united kingdom" in q_clean):
        # Check if recent history mentioned UK
        history_text = " ".join(m.get("content", "").lower() for m in history)
        if "uk" in history_text or "united kingdom" in history_text:
            return True

    return False


def format_history_for_rewriter(history: List[Dict[str, str]], max_turns: int = 4) -> str:
    """Format recent conversation turns into Student/Assistant lines."""
    recent_history = history[-max_turns:] if len(history) > max_turns else history
    lines = []
    for msg in recent_history:
        role = "Student" if msg.get("role") == "user" else "Assistant"
        content = (msg.get("content") or "").strip()
        # Truncate assistant messages to 120 chars to keep rewriter prompt compact
        if role == "Assistant" and len(content) > 120:
            content = content[:120] + "..."
        if content:
            lines.append(f"{role}: {content}")
    return "\n".join(lines)


def rewrite_query(
    question: str,
    history: List[Dict[str, str]],
    timeout: int = REWRITER_TIMEOUT
) -> Tuple[str, bool, Dict[str, Any]]:
    """
    Rewrite a follow-up question into a standalone retrieval query using Ollama qwen2.5:1.5b.

    Returns:
        (rewritten_query: str, was_rewritten: bool, telemetry: dict)
    """
    t0 = time.time()

    # Step 1: Check if rewriting is needed
    if not is_rewrite_needed(question, history):
        return question, False, {
            "was_rewritten": False,
            "latency_ms": round((time.time() - t0) * 1000, 2),
            "reason": "Standalone query or no relevant history"
        }

    # Step 2: Format prompt
    formatted_hist = format_history_for_rewriter(history)
    prompt = REWRITE_PROMPT_TEMPLATE.format(history=formatted_hist, question=question)

    # Step 3: Call configured rewrite provider (independently configurable via QUERY_REWRITE_PROVIDER / QUERY_REWRITE_MODEL)
    import os
    from llm_providers import get_llm_provider
    rewrite_provider = os.getenv("QUERY_REWRITE_PROVIDER") or os.getenv("LLM_PROVIDER", "ollama")
    rewrite_model = os.getenv("QUERY_REWRITE_MODEL") or os.getenv("LLM_MODEL") or None
    try:
        provider_inst = get_llm_provider(
            provider_name=rewrite_provider,
            model_name=rewrite_model,
            timeout=timeout,
        )
        raw_output, telem = provider_inst.generate(
            prompt=prompt,
            temperature=0.0,
            max_tokens=50,
        )

        latency_ms = round((time.time() - t0) * 1000, 2)

        # Step 4: Sanitize and validate LLM output
        clean = raw_output.split("\n")[0].strip()
        clean = clean.strip('"').strip("'")
        if clean.lower().startswith("rewritten query:"):
            clean = clean[len("rewritten query:"):].strip()

        # Reject if output is too short or looks like an answer
        if len(clean) < 6:
            logger.warning(f"Rewritten query too short ('{clean}'). Falling back to original.")
            return question, False, {
                "was_rewritten": False,
                "latency_ms": latency_ms,
                "reason": "Rewritten output too short",
                "raw_output": clean
            }

        answer_prefixes = ["yes", "no", "based on", "the answer", "i can", "sure", "hello", "in india"]
        if any(clean.lower().startswith(p) for p in answer_prefixes) and not clean.endswith("?"):
            logger.warning(f"Rewritten query looks like an answer ('{clean}'). Falling back to original.")
            return question, False, {
                "was_rewritten": False,
                "latency_ms": latency_ms,
                "reason": "Rewritten output looks like answer",
                "raw_output": clean
            }

        logger.info(f"Query rewritten: '{question}' -> '{clean}' ({latency_ms}ms)")
        return clean, True, {
            "was_rewritten": True,
            "original_query": question,
            "rewritten_query": clean,
            "latency_ms": latency_ms
        }

    except Exception as e:
        latency_ms = round((time.time() - t0) * 1000, 2)
        logger.warning(f"Query rewriting failed ({e}). Falling back to original query '{question}'.")
        return question, False, {
            "was_rewritten": False,
            "latency_ms": latency_ms,
            "error": str(e),
            "reason": "Exception during rewriting"
        }
