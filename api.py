"""
FastAPI Backend for Tamil Nadu & India Nursing RAG Chatbot.

Exposes REST APIs for:
- POST /api/chat             (RAG question answering)
- GET  /api/health           (API readiness and uptime)
- GET  /api/database/health  (Live PostgreSQL + pgvector verification)
- GET  /api/info             (Safe application & model metadata)

Architecture:
- Single-instance KnowledgeBaseRetriever managed via FastAPI lifespan (no reloading per request).
- Reuses existing retriever.py, structured_query_engine.py, reranker.py, and llm.py.
- Configurable CORS for React / Vite / CRA frontends.
- Zero secret leakage in endpoints or error payloads.
"""
                                                     
import os
import sys
import time
import uuid
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Dict, Any
from contextlib import asynccontextmanager

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_DIR))

# pyrefly: ignore[missing-import]
from dotenv import load_dotenv
load_dotenv(dotenv_path=PROJECT_DIR / ".env")
load_dotenv()

# pyrefly: ignore[missing-import]
from fastapi import FastAPI, HTTPException, Request, Depends, status
# pyrefly: ignore[missing-import]
from fastapi.middleware.cors import CORSMiddleware
# pyrefly: ignore[missing-import]
from fastapi.responses import JSONResponse
# pyrefly: ignore[missing-import]
from fastapi.exceptions import RequestValidationError
# pyrefly: ignore[missing-import]
from pydantic import BaseModel, Field, field_validator

from retriever import KnowledgeBaseRetriever
from db_connection import get_connection
import llm
from conversation_store import init_conversation_table, get_recent_history, store_message, clear_session_history
from query_rewriter import rewrite_query
from web_search import TavilySearchEngine
from query_router import route_nursing_query
from faq_cache import FAQCache, is_cacheable_response

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("NursingAPI")

# Initialize Tavily Web Search Engine singleton
tavily_engine = TavilySearchEngine()

# Initialize Tier-1 Exact Normalized FAQ Cache (RAG_ONLY, standalone, TTL+LRU)
faq_cache = FAQCache()

# CORS Origin Configuration
DEFAULT_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8000",
    "http://127.0.0.1:8000"
]
env_origins = os.getenv("ALLOWED_ORIGINS")
if env_origins:
    origins = [o.strip() for o in env_origins.split(",") if o.strip()]
else:
    origins = DEFAULT_ORIGINS


_global_retriever = None

# Lifespan resource manager (Loads retriever once on application startup)
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize shared RAG resources once during application startup."""
    global _global_retriever
    if not hasattr(app.state, "retriever") or app.state.retriever is None:
        logger.info("Initializing Nursing RAG resources on startup...")
        t0 = time.time()
        preferred_backend = os.getenv("VECTOR_BACKEND", "postgres").strip().lower()
        # Ensure conversation storage table and index exist
        try:
            init_conversation_table()
        except Exception as e:
            logger.warning(f"Could not initialize conversation storage: {e}")

        try:
            app.state.retriever = KnowledgeBaseRetriever(backend=preferred_backend)
            _global_retriever = app.state.retriever
            logger.info(f"KnowledgeBaseRetriever ({preferred_backend}) initialized successfully in {time.time() - t0:.2f}s")
        except Exception as e:
            logger.warning(f"Could not connect to preferred backend '{preferred_backend}': {e}")
            if preferred_backend == "postgres":
                logger.info("PostgreSQL is offline; engaging verified ChromaDB fallback...")
                try:
                    app.state.retriever = KnowledgeBaseRetriever(backend="chroma")
                    _global_retriever = app.state.retriever
                    logger.info("KnowledgeBaseRetriever initialized with ChromaDB fallback.")
                except Exception as ce:
                    logger.critical(f"ChromaDB fallback failed: {ce}")
                    app.state.retriever = None
            else:
                app.state.retriever = None
    else:
        logger.info("KnowledgeBaseRetriever already attached to app.state. Reusing existing instance.")
        _global_retriever = app.state.retriever

    yield

    logger.info("Shutting down Nursing RAG FastAPI application...")


app = FastAPI(
    title="Nursing Career & Education RAG Chatbot API",
    description=(
        "Official REST API for the Tamil Nadu & India Nursing RAG System. "
        "Provides grounded career pathways, college admissions, and licensing query capabilities."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

# Attach CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


# Dependency: Retrieve the initialized KnowledgeBaseRetriever singleton
def get_retriever(request: Request) -> Optional[KnowledgeBaseRetriever]:
    global _global_retriever
    retriever = getattr(request.app.state, "retriever", None) or getattr(app.state, "retriever", None) or _global_retriever
    if retriever is None:
        try:
            preferred_backend = os.getenv("VECTOR_BACKEND", "postgres").strip().lower()
            retriever = KnowledgeBaseRetriever(backend=preferred_backend)
            app.state.retriever = retriever
            _global_retriever = retriever
        except Exception as e:
            logger.warning(f"Fallback retriever initialization deferred: {e}")
    return retriever


# ---------------------------------------------------------------------------
# PYDANTIC SCHEMAS
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="The nursing question to answer",
        examples=["What are the career opportunities after B.Sc Nursing?"]
    )
    session_id: Optional[str] = Field(
        default=None,
        max_length=64,
        description="Unique UUID or identifier for the conversation session",
        examples=["d8b67f10-1c4b-4b2a-89a3-5c743e49e29a"]
    )

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("Question cannot be empty or contain only whitespace.")
        if len(clean) > 500:
            raise ValueError("Question exceeds maximum allowed length of 500 characters.")
        return clean

    @field_validator("session_id")
    @classmethod
    def validate_session_id(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        clean = value.strip()
        return clean if clean else None


class SourceDetail(BaseModel):
    title: str = Field(..., description="Document or web page title")
    url: Optional[str] = Field(default=None, description="Safe external URL for web citations")
    publication_date: Optional[str] = Field(default=None, description="Official publication or academic session date")
    source_type: str = Field(default="internal", description="'internal' knowledge base or 'web' live source")
    domain: Optional[str] = Field(default=None, description="Source domain identifier")
    is_official: bool = Field(default=False, description="Whether the domain belongs to the official regulatory allowlist")
    file_name: Optional[str] = Field(default=None, description="Internal JSON or DOCX filename")


class ChatResponse(BaseModel):
    success: bool = Field(..., description="Whether generation succeeded")
    session_id: str = Field(..., description="Active session ID for conversation continuity")
    question: str = Field(..., description="The user's original query")
    answer: str = Field(..., description="Evidence-grounded nursing answer")
    sources: List[str] = Field(default_factory=list, description="Verified source files cited")
    source_details: List[SourceDetail] = Field(default_factory=list, description="Enriched source citations with links and dates")
    provider: str = Field(..., description="Active LLM provider used (ollama or openai)")
    model: str = Field(..., description="Exact LLM model ID used")
    telemetry: Optional[Dict[str, Any]] = Field(default=None, description="Generation and retrieval telemetry")


class HealthResponse(BaseModel):
    status: str
    timestamp: str
    version: str
    app: str


class DatabaseHealthResponse(BaseModel):
    status: str
    backend: str
    table: str
    total_chunks: int
    pgvector_version: str
    latency_ms: float


class KnowledgeBaseInfo(BaseModel):
    backend: str
    table: str
    total_chunks: int
    embedding_model: str
    embedding_dimensions: int
    reranker_model: str


class LLMInfo(BaseModel):
    active_provider: str
    active_model: str
    fallback_enabled: bool


class AppInfoResponse(BaseModel):
    app_name: str
    version: str
    description: str
    knowledge_base: KnowledgeBaseInfo
    llm: LLMInfo


# ---------------------------------------------------------------------------
# CUSTOM EXCEPTION HANDLERS
# ---------------------------------------------------------------------------

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Format validation errors cleanly without internal trace exposure."""
    errors = exc.errors()
    msg = errors[0].get("msg", "Invalid request body.") if errors else "Invalid request body."
    # Clean up pydantic default prefix if present
    if msg.startswith("Value error, "):
        msg = msg[len("Value error, "):]
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"success": False, "detail": msg}
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    """Protect internal errors and credentials from leaking to clients."""
    logger.error(f"Unhandled server error: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"success": False, "detail": "An internal server error occurred while processing the request."}
    )


# ---------------------------------------------------------------------------
# ENDPOINTS
# ---------------------------------------------------------------------------

@app.get(
    "/api/health",
    response_model=HealthResponse,
    summary="API Health Check",
    tags=["System"]
)
def get_health():
    """Verify that the FastAPI server is running and healthy."""
    return HealthResponse(
        status="healthy",
        timestamp=datetime.now(timezone.utc).isoformat(),
        version="1.0.0",
        app="Nursing RAG Chatbot API"
    )


@app.get(
    "/api/database/health",
    response_model=DatabaseHealthResponse,
    summary="PostgreSQL & pgvector Health Check",
    tags=["System"]
)
def get_database_health():
    """
    Verify live PostgreSQL database connectivity, record counts,
    and pgvector extension status.
    """
    t0 = time.time()
    try:
        conn = get_connection(connect_timeout=3)
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM nursing_documents;")
            chunk_count = cur.fetchone()[0]

            cur.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector';")
            ext_row = cur.fetchone()
            pgvector_version = ext_row[0] if ext_row else "unknown"

        conn.close()
        latency_ms = round((time.time() - t0) * 1000, 2)

        return DatabaseHealthResponse(
            status="healthy",
            backend="postgres",
            table="nursing_documents",
            total_chunks=chunk_count,
            pgvector_version=pgvector_version,
            latency_ms=latency_ms
        )
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database connection error: Could not reach PostgreSQL on port 5433."
        )


@app.get(
    "/api/info",
    response_model=AppInfoResponse,
    summary="System and Knowledge Base Information",
    tags=["System"]
)
def get_system_info():
    """Return safe application, knowledge base, and LLM provider configuration."""
    active_provider = os.getenv("LLM_PROVIDER", llm.LLM_PROVIDER).strip().lower()
    if active_provider == "openai":
        active_model = os.getenv("OPENAI_MODEL", llm.OPENAI_MODEL)
    elif active_provider == "gemini":
        active_model = os.getenv("GEMINI_MODEL", "")
    else:
        active_model = os.getenv("OLLAMA_MODEL", llm.OLLAMA_MODEL)
    fallback_enabled = os.getenv("LLM_FALLBACK_ENABLED", str(llm.LLM_FALLBACK_ENABLED)).strip().lower() in ("true", "1", "yes")

    return AppInfoResponse(
        app_name="Tamil Nadu & India Nursing RAG Chatbot API",
        version="1.0.0",
        description="Evidence-grounded nursing education, career guidance, and licensing assistant",
        knowledge_base=KnowledgeBaseInfo(
            backend=os.getenv("VECTOR_BACKEND", "postgres"),
            table=os.getenv("POSTGRES_TABLE", "nursing_documents"),
            total_chunks=2945,
            embedding_model="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
            embedding_dimensions=384,
            reranker_model="cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
        ),
        llm=LLMInfo(
            active_provider=active_provider,
            active_model=active_model,
            fallback_enabled=fallback_enabled
        )
    )


@app.post(
    "/api/chat",
    response_model=ChatResponse,
    summary="Nursing Question Answering",
    tags=["Chat"]
)
def chat_endpoint(
    req: ChatRequest,
    retriever: Optional[KnowledgeBaseRetriever] = Depends(get_retriever)
):
    """
    Submit a nursing question and receive a grounded answer with citations.

    Workflow:
    1. Session ID resolution / generation.
    2. Short-term conversation history retrieval for session context.
    3. Greeting / Casual query detection (fast bypass).
    4. Dense PostgreSQL retrieval + StructuredQueryEngine numerical seat matrix check.
    5. Cross-Encoder reranking (cross-encoder/mmarco-mMiniLMv2-L12-H384-v1).
    6. Grounded answer generation with conversational context (Ollama or OpenAI).
    7. Storage of student question and assistant response in conversation database.
    8. Clean source file citations, session ID, and telemetry.
    """
    try:
        # Step 1: Resolve or generate session_id
        session_id = req.session_id if req.session_id else str(uuid.uuid4())

        # Step 2: Retrieve bounded short-term conversation history
        history = get_recent_history(session_id)

        # Step 3: Contextual query rewriting (generates standalone search query if dependent)
        search_query, was_rewritten, rewriter_telem = rewrite_query(req.question, history)

        # Step 3.5: Intelligent Query Routing (RAG_ONLY, WEB_ONLY, or BOTH)
        routing = route_nursing_query(search_query, history)
        routing_mode = routing["mode"]
        logger.info(f"Query '{search_query}' routed to [{routing_mode}]. Reason: {routing['reason']}")

        web_results = None
        web_search_telem = {}
        if routing_mode in ("WEB_ONLY", "BOTH") and not llm.is_underspecified_update_query(search_query):
            web_res = tavily_engine.search(search_query)
            if web_res.get("success"):
                web_results = web_res.get("results", [])
                web_search_telem = {
                    "web_search_latency_ms": web_res.get("latency_ms", 0.0),
                    "web_results_count": len(web_results),
                    "official_web_count": web_res.get("official_count", 0)
                }
            else:
                logger.warning(f"Web search returned error or was unavailable: {web_res.get('error')}. Falling back safely.")
                web_search_telem = {
                    "web_search_error": web_res.get("error"),
                    "web_results_count": 0
                }

        # Step 3.6: Check Tier-1 Exact + Tier-2 Semantic FAQ Cache (ONLY standalone RAG_ONLY queries)
        active_provider = os.getenv("LLM_PROVIDER", llm.LLM_PROVIDER).strip().lower()
        active_model = os.getenv("OPENAI_MODEL", llm.OPENAI_MODEL) if active_provider == "openai" else (
            os.getenv("GEMINI_MODEL", "") if active_provider == "gemini" else os.getenv("OLLAMA_MODEL", llm.OLLAMA_MODEL)
        )
        can_use_cache = (routing_mode == "RAG_ONLY") and (not history) and (not was_rewritten)
        query_embedding = None
        if can_use_cache:
            t_cache = time.time()
            cached = faq_cache.get(req.question, routing_mode, active_model)
            cache_layer = "exact"
            cache_similarity = 1.0

            # Tier-2 Semantic Cache (if Tier-1 missed and retriever can encode)
            if cached is None and faq_cache.semantic_enabled and retriever is not None and hasattr(retriever, "encode_query"):
                try:
                    query_embedding = retriever.encode_query(req.question)
                    cached, cache_similarity = faq_cache.get_semantic(
                        query_embedding, req.question, routing_mode, active_model
                    )
                    cache_layer = "semantic"
                except Exception as sem_err:
                    logger.warning(f"Semantic cache lookup skipped: {sem_err}")

            if cached is not None:
                cache_ms = round((time.time() - t_cache) * 1000, 2)
                logger.info(f"FAQ cache HIT [{cache_layer}, sim={cache_similarity}] for '{req.question}' ({cache_ms}ms)")
                store_message(session_id, "user", req.question)
                store_message(session_id, "assistant", cached["answer"])
                cache_telem = {
                    "cache_hit": True,
                    "cache_layer": cache_layer,
                    "cache_similarity": cache_similarity,
                    "latency_ms": cache_ms,
                    "routing_mode": routing_mode,
                    "routing_reason": routing["reason"],
                    "was_rewritten": False,
                    "provider": cached.get("provider", active_provider),
                    "model": cached.get("model", active_model),
                }
                return ChatResponse(
                    success=True,
                    session_id=session_id,
                    question=req.question,
                    answer=cached["answer"],
                    sources=cached.get("sources", []),
                    source_details=cached.get("source_details", []),
                    provider=cached.get("provider", active_provider),
                    model=cached.get("model", active_model),
                    telemetry=cache_telem,
                )

        # Step 4: Generate answer passing original question, history, search_query, and web_results
        detailed_result = llm.generate_answer_detailed(
            req.question,
            retriever,
            history=history,
            search_query=search_query,
            web_results=web_results,
            routing_mode=routing_mode
        )

        if not detailed_result.get("success") and detailed_result.get("error") == "Retriever unavailable":
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="The Knowledge Base Retriever is not initialized or database is unavailable."
            )

        # Step 4.5: Store safe standalone RAG_ONLY answers (and vector) in FAQ cache
        if is_cacheable_response(req.question, routing_mode, bool(history), was_rewritten, detailed_result):
            faq_cache.set(
                req.question,
                routing_mode,
                detailed_result.get("model", active_model),
                {
                    "answer": detailed_result["answer"],
                    "sources": detailed_result.get("sources", []),
                    "source_details": detailed_result.get("source_details", []),
                    "provider": detailed_result.get("provider", active_provider),
                    "model": detailed_result.get("model", active_model),
                },
                embedding=query_embedding,
            )

        # Step 5: Persist conversation turn in PostgreSQL (ONLY original student question and assistant response)
        if detailed_result.get("success") and detailed_result.get("answer"):
            store_message(session_id, "user", req.question)
            store_message(session_id, "assistant", detailed_result["answer"])

        # Attach telemetry
        telemetry = detailed_result.get("telemetry") or {}
        telemetry["cache_hit"] = False
        telemetry["routing_mode"] = routing_mode
        telemetry["routing_reason"] = routing["reason"]
        telemetry.update(web_search_telem)
        telemetry["was_rewritten"] = was_rewritten
        if was_rewritten:
            telemetry["rewritten_query"] = search_query
            telemetry["rewrite_latency_ms"] = rewriter_telem.get("latency_ms")

        return ChatResponse(
            success=detailed_result["success"],
            session_id=session_id,
            question=detailed_result["question"],
            answer=detailed_result["answer"],
            sources=detailed_result.get("sources", []),
            source_details=detailed_result.get("source_details", []),
            provider=detailed_result.get("provider", "unknown"),
            model=detailed_result.get("model", "unknown"),
            telemetry=telemetry
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing chat request for '{req.question}': {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while generating the answer."
        )


@app.get(
    "/api/chat/history/{session_id}",
    summary="Get Session Conversation History",
    tags=["Chat"]
)
def get_session_history_endpoint(session_id: str):
    """Retrieve recent message history for a specific session."""
    history = get_recent_history(session_id, limit=20)
    return {"session_id": session_id, "messages": history}


@app.delete(
    "/api/chat/history/{session_id}",
    summary="Clear Session Conversation History",
    tags=["Chat"]
)
def clear_session_history_endpoint(session_id: str):
    """Clear message history for a specific session."""
    success = clear_session_history(session_id)
    return {"session_id": session_id, "cleared": success}


@app.get(
    "/api/cache/stats",
    summary="Get FAQ Cache Statistics",
    tags=["System"]
)
def get_cache_stats_endpoint():
    """Return runtime statistics for the exact FAQ cache."""
    return faq_cache.stats()


@app.delete(
    "/api/cache",
    summary="Clear FAQ Cache",
    tags=["System"]
)
def clear_cache_endpoint():
    """Clear all cached FAQ entries."""
    removed = faq_cache.clear()
    return {"cleared": True, "removed_entries": removed}


if __name__ == "__main__":
    # pyrefly: ignore[missing-import]
    import uvicorn
    print("\nStarting Nursing RAG FastAPI Server on http://127.0.0.1:8000 ...")
    uvicorn.run("api:app", host="127.0.0.1", port=8000, reload=False)
