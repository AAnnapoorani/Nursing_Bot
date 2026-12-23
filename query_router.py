"""
Intelligent Query Router for Nursing Career Awareness RAG Chatbot.

Classifies incoming student queries into:
- RAG_ONLY: Established statutory knowledge (curriculum, eligibility, career roles, licensing).
- WEB_ONLY: Dynamic, time-sensitive events (counselling schedules, application deadlines, recent circulars).
- BOTH: Hybrid queries requiring statutory foundation plus live notifications.

Safeguard: Avoids incorrect WEB_ONLY routing whenever core academic / regulatory knowledge is required.
"""

import re
import logging
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger("QueryRouter")

# Core RAG Intent Patterns (Foundational statutory curriculum, admission requirements, career pathways)
CORE_RAG_PATTERNS = [
    r"\beligib(ility|le)\b",
    r"\bqualif(ication|ying|ied)\b",
    r"\b(how\s+many|number\s+of)\s+(years?|semesters?|months?)\b",
    r"\bduration\b",
    r"\bcurriculum\b",
    r"\bsyllabus\b",
    r"\bsubjects?\b",
    r"\bmarks?\b",
    r"\bpercentage\b",
    r"\b(minimum|maximum)\s+age\b",
    r"\bage\s+limit\b",
    r"\b(boy|boys|male|female|men|women|gender)\b",
    r"\barts\s+student\b",
    r"\bcommerce\b",
    r"\bvocational\b",
    r"\bscience\b",
    r"\bcareer\s+(opportunities|options|pathways|roles)\b",
    r"\bwhat\s+(is|are)\s+(anm|gnm|b\.?sc|post\s+basic|m\.?sc)\b",
    r"\bcan\s+(a\s+)?(boy|male|arts\s+student|gnm\s+graduate)\b",
    r"\bpathway\b",
    r"\bupgrad(e|ing)\b",
    r"\btransfer\b",
    r"\bregist(er|ration|ered)\b",
    r"\blicens(e|ing)\b",
    r"\brenewal\b",
    r"\bforeign\b|\binternational\b|\buk\s+nmc\b|\boet\b|\bielts\b",
    r"\bquota\b|\b10%\s+seat\b|\b65%\s+seat\b|\b25%\s+seat\b",
    r"\bassistant\s+professor\b|\blecturer\b|\bprincipal\b|\btutor\b",
]

# Web Search Intent Patterns (Dynamic, time-sensitive dates, deadlines, counselling rounds, recent GOs)
WEB_INTENT_PATTERNS = [
    r"\b(counselling|counseling)\s*(schedules?|dates?|rounds?|datesheets?)?\b.*\b(start|begin|open|close|schedules?|dates?)\b",
    r"\b(counselling|counseling)\s+(schedules?|dates?|rounds?|datesheets?)\b",
    r"\b(start\s+date|closing\s+date|last\s+date|end\s+date|deadline)\b.*\b(counselling|counseling|admission|application|registration)\b",
    r"\b(application|admission|registration)\s+(deadline|last\s+date|closing\s+date|start\s+date|end\s+date)\b",
    r"\blast\s+date\s+to\s+apply\b",
    r"\bwhen\s+(?:the\s+|will\s+|is\s+|does\s+|are\s+).*\b(start(?:ing)?|begin(?:ning)?|open(?:ing)?|clos(?:e|ing)|announced?|releas(?:e|ed|ing))\b",
    r"\b(latest|current|recent|new)\s+(notifications?|notices?|circulars?|updates?|announcements?|schedules?|orders?|gr)\b",
    r"\bmerit\s+list\s+(date|release|published|status)\b",
    r"\brank\s+list\s+(date|release|published)\b",
    r"\brecruitment\s+(notifications?|202[4-9]|vacanc(y|ies)|postings?)\b",
    r"\b(vacanc(y|ies)|openings?)\b.*\b(staff\s*nurse|nursing|mrb|nhm)\b",
    r"\b(stray\s*round|round\s*[1-4]|mop[\s-]?up\s*round)\b",
    r"\bnorcet\s+(202[4-9]|dates?|notification|result)\b",
    r"\bexam\s+dates?\b",
    r"\bhall\s+ticket\s+(release|download|date)\b",
    r"\bcut[\s-]?off\s+marks?\s+202[4-9]\b",
    r"\bseat\s+allotment\s+result\s+202[4-9]\b",
    r"\btoday('?s)?\s+(update|notification|news)\b",
    r"\bhas\s+the\s+.*\b(been\s+released|started|published)\b",
]

# Ambiguous temporal words that alone do NOT imply web search without notification context
MILD_TEMPORAL_PATTERNS = [
    r"\blatest\b",
    r"\bcurrent\b",
    r"\brecent\b",
    r"\bnew\b",
    r"\bnow\b",
    r"\b202[4-9]\b",
]


class QueryRouter:
    """Intelligent intent classifier for RAG vs. Web Search routing."""

    def __init__(self):
        self.rag_regexes = [re.compile(p, re.IGNORECASE) for p in CORE_RAG_PATTERNS]
        self.web_regexes = [re.compile(p, re.IGNORECASE) for p in WEB_INTENT_PATTERNS]
        self.mild_temporal_regexes = [re.compile(p, re.IGNORECASE) for p in MILD_TEMPORAL_PATTERNS]

    def route_query(
        self,
        query: str,
        history: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Determine whether the query should be routed to RAG_ONLY, WEB_ONLY, or BOTH.

        Returns:
        {
            "mode": "RAG_ONLY" | "WEB_ONLY" | "BOTH",
            "rag_matched": List[str],
            "web_matched": List[str],
            "reason": str
        }
        """
        clean = (query or "").strip()
        if not clean:
            return {
                "mode": "RAG_ONLY",
                "rag_matched": [],
                "web_matched": [],
                "reason": "Empty query defaults to RAG"
            }

        rag_matches = []
        for reg in self.rag_regexes:
            match = reg.search(clean)
            if match:
                rag_matches.append(match.group(0))

        web_matches = []
        for reg in self.web_regexes:
            match = reg.search(clean)
            if match:
                web_matches.append(match.group(0))

        # Check for mild temporal terms (e.g. "latest", "2026")
        has_mild_temporal = any(reg.search(clean) for reg in self.mild_temporal_regexes)

        # Decision Logic:
        # Case 1: Has explicit web intent AND explicit core statutory RAG intent -> BOTH
        if web_matches and rag_matches:
            return {
                "mode": "BOTH",
                "rag_matched": rag_matches,
                "web_matched": web_matches,
                "reason": f"Hybrid query requiring statutory knowledge ({rag_matches[:2]}) and live updates ({web_matches[:2]})."
            }

        # Case 2: Has explicit web intent and NO core statutory RAG intent -> WEB_ONLY
        if web_matches and not rag_matches:
            return {
                "mode": "WEB_ONLY",
                "rag_matched": [],
                "web_matched": web_matches,
                "reason": f"Time-sensitive live inquiry ({web_matches[:2]})."
            }

        # Case 3: Has core RAG intent and mild temporal phrasing (e.g. "What is the latest eligibility for B.Sc?")
        # CRITICAL SAFEGUARD: Never send to WEB_ONLY. Route to BOTH or RAG_ONLY.
        if rag_matches and has_mild_temporal:
            # If it asks about "latest eligibility", "latest admission", or "current application", route to BOTH
            if re.search(r"\b(eligib\w*|admission\w*|apply\w*|applicat\w*|seat\w*|criteri\w*)\b", clean, re.IGNORECASE):
                return {
                    "mode": "BOTH",
                    "rag_matched": rag_matches,
                    "web_matched": ["mild_temporal_update"],
                    "reason": "Statutory query with temporal qualification; querying knowledge base plus live web verification."
                }
            # Otherwise, foundational curriculum (e.g. "latest duration", "current subjects", "new qualification") is answered from RAG
            return {
                "mode": "RAG_ONLY",
                "rag_matched": rag_matches,
                "web_matched": [],
                "reason": "Foundational curriculum/statutory query; answered from verified internal knowledge base."
            }

        # Case 4: Has core RAG intent without temporal markers -> RAG_ONLY
        if rag_matches:
            return {
                "mode": "RAG_ONLY",
                "rag_matched": rag_matches,
                "web_matched": [],
                "reason": f"Core nursing knowledge query ({rag_matches[:2]})."
            }

        # Case 5: Has mild temporal markers only (e.g. "any updates for 2026?") -> WEB_ONLY
        if has_mild_temporal:
            return {
                "mode": "WEB_ONLY",
                "rag_matched": [],
                "web_matched": ["temporal_marker"],
                "reason": "Unspecified temporal inquiry; checking live announcements."
            }

        # Default fallback: RAG_ONLY to prevent gratuitous web API consumption
        return {
            "mode": "RAG_ONLY",
            "rag_matched": [],
            "web_matched": [],
            "reason": "General nursing inquiry defaults to verified knowledge base."
        }


# Global router singleton
router = QueryRouter()


def route_nursing_query(query: str, history: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Helper functional wrapper for routing queries."""
    return router.route_query(query, history)
