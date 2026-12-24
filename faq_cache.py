"""
Thread-safe Exact Normalized LRU + TTL FAQ Cache for the Nursing RAG Chatbot.

Design & Safety Guarantees:
- Caches ONLY standalone, successful RAG_ONLY answers with supporting sources.
- Never caches WEB_ONLY / BOTH live queries, multi-turn follow-ups, errors,
  fallbacks, unverified answers, clarification prompts, or queries with PII.
- Keyed by (normalized_question, routing_mode, active_model) so model or
  routing changes never serve stale responses.
- Configurable via .env:
    FAQ_CACHE_ENABLED=true
    FAQ_CACHE_MAX_SIZE=500
    FAQ_CACHE_TTL_SECONDS=86400
"""

import copy
import os
import re
import threading
import time
from collections import OrderedDict
from typing import Any, Dict, Optional, Tuple

import numpy as np


_PII_PATTERNS = [
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),           # Email address
    re.compile(r"\b\d{10}\b"),                          # 10-digit phone number
    re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"),    # 12-digit Aadhaar-like ID
]

_NON_CACHEABLE_ANSWER_PHRASES = (
    "could not verify",
    "does not establish the answer",
    "available information is insufficient",
    "not provided in the given context",
    "not specified in the given context",
    "please ask a valid question",
    "could you clarify which nursing update",
    "database retriever is currently unavailable",
)


def normalize_cache_question(text: str) -> str:
    """Normalize question text for exact FAQ cache matching."""
    if not isinstance(text, str):
        return ""
    cleaned = text.lower().strip()
    cleaned = re.sub(r"[!.,?\"';:()\[\]{}~`^#$@*\/\\_-]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def contains_pii(text: str) -> bool:
    """Lightweight check to avoid caching questions that appear to contain PII."""
    if not isinstance(text, str):
        return False
    return any(pat.search(text) for pat in _PII_PATTERNS)


def is_cacheable_response(
    question: str,
    routing_mode: str,
    has_history: bool,
    was_rewritten: bool,
    result: Dict[str, Any],
) -> bool:
    """Return True only if a response is safe and worthwhile to store in the FAQ cache."""
    if routing_mode != "RAG_ONLY":
        return False
    if has_history or was_rewritten:
        return False
    if not result or not result.get("success"):
        return False
    if contains_pii(question):
        return False

    telemetry = result.get("telemetry") or {}
    if telemetry.get("clarification_prompt"):
        return False

    sources = result.get("sources") or []
    if not sources:
        # Skips greetings, casual responses, gibberish, and unsourced fallbacks
        return False

    answer = (result.get("answer") or "").strip()
    if not answer or len(answer) < 10:
        return False

    answer_low = answer.lower()
    if any(phrase in answer_low for phrase in _NON_CACHEABLE_ANSWER_PHRASES):
        return False

    return True


def extract_nursing_signature(text: str) -> Tuple[frozenset, frozenset, frozenset]:
    """
    Extract critical nursing domain qualifiers that MUST match exactly
    before returning a Tier-2 semantic cache hit.
    Prevents cross-course/gender/stream false hits (e.g., GNM vs ANM, boy vs MNS).
    """
    q = (text or "").lower()

    courses = set()
    if re.search(r"\b(post[\s-]*basic|pb\s*b\.?sc|pbbsc|p\.b\.\s*b\.?sc)\b", q):
        courses.add("post_basic")
    elif re.search(r"\b(b\.?\s*sc|bsc|bachelor)\b", q):
        courses.add("bsc")
    if re.search(r"\b(m\.?\s*sc|msc|master)\b", q):
        courses.add("msc")
    if re.search(r"\b(d?gnm|general nursing)\b", q):
        courses.add("gnm")
    if re.search(r"\b(anm|auxiliary nurse)\b", q):
        courses.add("anm")
    if re.search(r"\b(ph\.?\s*d|phd|doctoral)\b", q):
        courses.add("phd")

    gender_mil = set()
    if re.search(r"\b(boy|boys|males?|men|man)\b", q):
        gender_mil.add("male")
    if re.search(r"\b(girl|girls|females?|women|woman)\b", q):
        gender_mil.add("female")
    if re.search(r"\b(mns|military|army|armed\s+forces|defence|defense)\b", q):
        gender_mil.add("mns")

    streams = set()
    if re.search(r"\b(art|arts|humanities)\b", q):
        streams.add("arts")
    if re.search(r"\bcommerce\b", q):
        streams.add("commerce")
    if re.search(r"\b(science|pcb|physics|biology)\b", q):
        streams.add("science")
    if re.search(r"\bvocational\b", q):
        streams.add("vocational")

    return (frozenset(courses), frozenset(gender_mil), frozenset(streams))


class FAQCache:
    """Thread-safe bounded LRU + TTL in-memory cache with optional Tier-2 semantic lookup."""

    def __init__(
        self,
        enabled: Optional[bool] = None,
        max_size: Optional[int] = None,
        ttl_seconds: Optional[int] = None,
        semantic_enabled: Optional[bool] = None,
        semantic_threshold: Optional[float] = None,
    ):
        env_enabled = os.getenv("FAQ_CACHE_ENABLED", "true").strip().lower()
        self.enabled = (env_enabled in ("true", "1", "yes")) if enabled is None else enabled
        self.max_size = max(1, int(max_size if max_size is not None else os.getenv("FAQ_CACHE_MAX_SIZE", "500")))
        self.ttl_seconds = max(1, int(ttl_seconds if ttl_seconds is not None else os.getenv("FAQ_CACHE_TTL_SECONDS", "86400")))

        env_sem = os.getenv("FAQ_SEMANTIC_CACHE_ENABLED", "true").strip().lower()
        self.semantic_enabled = (env_sem in ("true", "1", "yes")) if semantic_enabled is None else semantic_enabled
        self.semantic_threshold = float(
            semantic_threshold if semantic_threshold is not None else os.getenv("FAQ_SEMANTIC_THRESHOLD", "0.93")
        )

        self._lock = threading.Lock()
        # value: (expires_at, payload, optional_normalized_vector, nursing_signature)
        self._store: "OrderedDict[Tuple[str, str, str], Tuple[float, Dict[str, Any], Optional[np.ndarray], Tuple[frozenset, frozenset, frozenset]]]" = OrderedDict()
        self._hits = 0
        self._misses = 0
        self._semantic_hits = 0
        self._semantic_misses = 0

    @staticmethod
    def _make_key(question: str, routing_mode: str, model: str) -> Tuple[str, str, str]:
        return (
            normalize_cache_question(question),
            (routing_mode or "RAG_ONLY").strip().upper(),
            (model or "unknown").strip().lower(),
        )

    def get(self, question: str, routing_mode: str, model: str) -> Optional[Dict[str, Any]]:
        """Look up a cached response. Returns a defensive copy or None."""
        if not self.enabled:
            return None

        key = self._make_key(question, routing_mode, model)
        if not key[0]:
            return None

        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self._misses += 1
                return None

            expires_at, payload, _, _ = entry
            if now >= expires_at:
                del self._store[key]
                self._misses += 1
                return None

            self._store.move_to_end(key)
            self._hits += 1
            return copy.deepcopy(payload)

    def get_semantic(
        self,
        query_vector: np.ndarray,
        question: str,
        routing_mode: str,
        model: str,
    ) -> Tuple[Optional[Dict[str, Any]], float]:
        """
        Tier-2 semantic lookup using cosine similarity (dot product of normalized vectors)
        guarded by exact nursing course/gender/stream signature matching.
        Returns (cached_payload_or_None, similarity_score).
        """
        if not self.enabled or not self.semantic_enabled or query_vector is None:
            return None, 0.0

        norm_mode = (routing_mode or "RAG_ONLY").strip().upper()
        norm_model = (model or "unknown").strip().lower()
        target_sig = extract_nursing_signature(question)
        q_vec = np.asarray(query_vector, dtype=np.float32)

        now = time.monotonic()
        best_key = None
        best_payload = None
        best_sim = -1.0

        with self._lock:
            expired_keys = []
            for key, (expires_at, payload, vec, sig) in self._store.items():
                if now >= expires_at:
                    expired_keys.append(key)
                    continue
                if vec is None or key[1] != norm_mode or key[2] != norm_model:
                    continue
                # Safety guard: course, gender/military, and stream must match exactly
                if sig != target_sig:
                    continue
                if vec.shape != q_vec.shape:
                    continue
                sim = float(np.dot(q_vec, vec))
                if sim > best_sim:
                    best_sim = sim
                    best_key = key
                    best_payload = payload

            for k in expired_keys:
                del self._store[k]

            if best_key is not None and best_sim >= self.semantic_threshold:
                self._store.move_to_end(best_key)
                self._semantic_hits += 1
                return copy.deepcopy(best_payload), round(best_sim, 4)

            self._semantic_misses += 1
            return None, round(max(best_sim, 0.0), 4)

    def set(
        self,
        question: str,
        routing_mode: str,
        model: str,
        payload: Dict[str, Any],
        embedding: Optional[np.ndarray] = None,
    ) -> bool:
        """Store a response payload (and optional normalized embedding) with TTL and LRU eviction."""
        if not self.enabled:
            return False

        key = self._make_key(question, routing_mode, model)
        if not key[0]:
            return False

        expires_at = time.monotonic() + self.ttl_seconds
        safe_payload = copy.deepcopy(payload)
        safe_vec = np.array(embedding, dtype=np.float32, copy=True) if embedding is not None else None
        sig = extract_nursing_signature(question)

        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = (expires_at, safe_payload, safe_vec, sig)
            while len(self._store) > self.max_size:
                self._store.popitem(last=False)
        return True

    def clear(self) -> int:
        """Clear all cached entries and return how many were removed."""
        with self._lock:
            count = len(self._store)
            self._store.clear()
            self._hits = 0
            self._misses = 0
            self._semantic_hits = 0
            self._semantic_misses = 0
            return count

    def stats(self) -> Dict[str, Any]:
        """Return safe cache runtime statistics."""
        with self._lock:
            now = time.monotonic()
            expired_keys = [k for k, (exp, _, _, _) in self._store.items() if now >= exp]
            for k in expired_keys:
                del self._store[k]
            total_hits = self._hits + self._semantic_hits
            total_requests = (
                self._hits + self._semantic_hits + self._semantic_misses
                if self.semantic_enabled
                else self._hits + self._misses
            )
            hit_rate = round((total_hits / total_requests) * 100, 2) if total_requests > 0 else 0.0
            with_vectors = sum(1 for (_, _, vec, _) in self._store.values() if vec is not None)
            return {
                "enabled": self.enabled,
                "semantic_enabled": self.semantic_enabled,
                "semantic_threshold": self.semantic_threshold,
                "size": len(self._store),
                "semantic_vectors_stored": with_vectors,
                "max_size": self.max_size,
                "ttl_seconds": self.ttl_seconds,
                "exact_hits": self._hits,
                "semantic_hits": self._semantic_hits,
                "misses": self._misses,
                "semantic_misses": self._semantic_misses,
                "hit_rate_percent": hit_rate,
            }
