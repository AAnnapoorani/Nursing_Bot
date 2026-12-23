"""
Knowledge Base Retriever for Nursing RAG Chatbot.

Supports dual vector retrieval backends:
1. PostgreSQL + pgvector (Default production backend)
2. ChromaDB (Rollback / comparison backend)

Key Capabilities:
- Fast cosine distance similarity search using pgvector's <=> operator.
- 384-dimensional multilingual embeddings (SentenceTransformer).
- Automatic / configurable jurisdiction filtering (India, Tamil Nadu, International).
- Full preservation of chunk IDs, source files, categories, and JSONB metadata.
- Cross-encoder reranking (PassageReranker) without altering underlying model weights.
- Integrated StructuredQueryEngine for deterministic multi-record and numerical aggregations.
- Latency timing and performance telemetry.
"""

import os
import sys
import time
import logging
from pathlib import Path
from typing import List, Dict, Optional, Any, Tuple
import numpy as np
import torch

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Use local cached models immediately without network roundtrips
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

PROJECT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_DIR))

from dotenv import load_dotenv
load_dotenv(dotenv_path=PROJECT_DIR / ".env")
load_dotenv()

from sentence_transformers import SentenceTransformer
from reranker import PassageReranker
from structured_query_engine import StructuredQueryEngine
from db_connection import get_connection

# Configuration
VECTOR_BACKEND = os.getenv("VECTOR_BACKEND", "postgres").lower()
POSTGRES_TABLE = os.getenv("POSTGRES_TABLE", "nursing_documents")
CHROMA_DIR = PROJECT_DIR / "chroma_db"
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION_NAME", "tnnmc_knowledge_base_production_v2")

EMBEDDING_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
RETRIEVAL_TOP_K = int(os.getenv("RETRIEVAL_TOP_K", "50"))
FINAL_TOP_K = int(os.getenv("FINAL_TOP_K", "3"))

# Logging setup
logger = logging.getLogger("KnowledgeBaseRetriever")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)


class KnowledgeBaseRetriever:
    """Hybrid Vector Retriever supporting both PostgreSQL (pgvector) and ChromaDB."""

    def __init__(
        self,
        backend: Optional[str] = None,
        table_name: str = POSTGRES_TABLE,
        collection_name: str = CHROMA_COLLECTION
    ):
        self.backend = (backend or VECTOR_BACKEND).lower()
        self.table_name = table_name
        self.collection_name = collection_name
        
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info(f"Initializing KnowledgeBaseRetriever on device='{self.device}', backend='{self.backend}'")

        # 1. Embedding Model
        t_model0 = time.time()
        self.embedding_model = SentenceTransformer(
            EMBEDDING_MODEL_NAME,
            device=self.device
        )
        logger.info(f"Loaded embedding model '{EMBEDDING_MODEL_NAME}' in {time.time() - t_model0:.2f}s")

        # 2. Cross-Encoder Reranker
        self.reranker = PassageReranker()

        # 3. Structured Query Engine
        self.structured_engine = StructuredQueryEngine()

        # 4. Backend-specific initialization
        self.chroma_client = None
        self.chroma_collection = None

        if self.backend == "postgres":
            self._verify_postgres_connection()
        elif self.backend == "chroma":
            self._init_chroma()
        else:
            raise ValueError(f"Unsupported VECTOR_BACKEND: '{self.backend}'. Must be 'postgres' or 'chroma'.")

        logger.info("KnowledgeBaseRetriever is ready.")

    def _verify_postgres_connection(self):
        """Verify PostgreSQL connectivity and check table count."""
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute(f"SELECT COUNT(*) FROM {self.table_name};")
                count = cur.fetchone()[0]
                logger.info(f"Connected to PostgreSQL. Table '{self.table_name}' contains {count:,} vector chunks.")
                if count == 0:
                    logger.warning(f"Table '{self.table_name}' is empty! Run migrate_chroma_to_postgres.py first.")
            conn.close()
        except Exception as exc:
            raise RuntimeError(f"Failed to connect to PostgreSQL table '{self.table_name}': {exc}") from exc

    def _init_chroma(self):
        """Initialize ChromaDB client for rollback or comparison."""
        import chromadb
        if not CHROMA_DIR.exists():
            raise FileNotFoundError(f"ChromaDB directory not found: {CHROMA_DIR}")

        self.chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        try:
            self.chroma_collection = self.chroma_client.get_collection(self.collection_name)
            count = self.chroma_collection.count()
            logger.info(f"Connected to ChromaDB collection '{self.collection_name}' ({count:,} chunks).")
        except Exception as exc:
            raise RuntimeError(f"ChromaDB collection '{self.collection_name}' not found: {exc}") from exc

    def encode_query(self, query: str) -> np.ndarray:
        """Generate normalized 384-dimensional query embedding."""
        emb = self.embedding_model.encode(
            query,
            normalize_embeddings=True,
            convert_to_numpy=True
        )
        return np.array(emb, dtype=np.float32)

    def _query_postgres(
        self,
        query_vector: np.ndarray,
        top_k: int,
        jurisdiction: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Query PostgreSQL using pgvector <=> operator."""
        where_clauses = []
        where_params = []

        if jurisdiction:
            j_clean = jurisdiction.strip().lower()
            if j_clean in ("india", "tamil nadu", "tn"):
                where_clauses.append("(jurisdiction ILIKE %s OR jurisdiction ILIKE %s)")
                where_params.extend(["%India%", "%Tamil Nadu%"])
            elif j_clean in ("international", "abroad", "foreign", "uk", "usa", "australia"):
                where_clauses.append("(jurisdiction ILIKE %s OR jurisdiction IN (%s, %s))")
                where_params.extend(["%International%", "United Kingdom", "Australia"])
            else:
                where_clauses.append("jurisdiction ILIKE %s")
                where_params.append(f"%{jurisdiction}%")

        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        # Query uses query_vector twice: once for distance projection, once for ORDER BY
        query_sql = f"""
            SELECT 
                id, 
                content, 
                source_file, 
                category, 
                jurisdiction, 
                metadata, 
                (embedding <=> %s) AS distance
            FROM {self.table_name}
            {where_sql}
            ORDER BY embedding <=> %s
            LIMIT %s;
        """

        params = [query_vector] + where_params + [query_vector, top_k]

        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(query_sql, params)
                rows = cur.fetchall()

            candidates = []
            for row in rows:
                chunk_id, content, source_file, category, jur, meta, dist = row
                # Merge column-level fields into metadata dict for uniform access
                full_meta = dict(meta) if isinstance(meta, dict) else {}
                full_meta["source_file"] = source_file or full_meta.get("source_file", "")
                full_meta["category"] = category or full_meta.get("category", "")
                full_meta["jurisdiction"] = jur or full_meta.get("jurisdiction", "")

                candidates.append({
                    "id": chunk_id,
                    "text": content,
                    "metadata": full_meta,
                    "distance": float(dist) if dist is not None else 1.0
                })
            return candidates
        finally:
            conn.close()

    def _query_chroma(
        self,
        query_vector: np.ndarray,
        top_k: int,
        jurisdiction: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Query ChromaDB collection."""
        if not self.chroma_collection:
            self._init_chroma()

        where_clause = None
        if jurisdiction:
            j_clean = jurisdiction.strip().lower()
            if j_clean in ("india", "tamil nadu", "tn"):
                where_clause = {"jurisdiction": "India"}
            elif j_clean in ("international", "abroad", "foreign"):
                where_clause = {"jurisdiction": "International"}

        results = self.chroma_collection.query(
            query_embeddings=[query_vector.tolist()],
            n_results=top_k,
            where=where_clause,
            include=["documents", "metadatas", "distances"]
        )

        documents = (results.get("documents") or [[]])[0]
        metadatas = (results.get("metadatas") or [[]])[0]
        distances = (results.get("distances") or [[]])[0]
        ids = (results.get("ids") or [[]])[0]

        candidates = []
        for index, document in enumerate(documents):
            if not document or not document.strip():
                continue
            candidates.append({
                "id": ids[index],
                "text": document,
                "metadata": metadatas[index] if index < len(metadatas) and metadatas[index] else {},
                "distance": distances[index] if index < len(distances) else None
            })
        return candidates

    def query_structured(self, question: str) -> Optional[Dict[str, Any]]:
        """Direct access to deterministic numerical query engine."""
        return self.structured_engine.query(question)

    def search(
        self,
        question: str,
        retrieval_top_k: int = RETRIEVAL_TOP_K,
        final_top_k: int = FINAL_TOP_K,
        jurisdiction: Optional[str] = None,
        include_structured: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Unified search workflow:
        1. Checks StructuredQueryEngine for exact numerical aggregations.
        2. Encodes question into 384-dimensional vector.
        3. Retrieves top candidates from PostgreSQL (or ChromaDB) using cosine distance (<=>).
        4. Applies Cross-Encoder Reranker.
        5. Returns top passages with scores, source metadata, and timing telemetry.
        """
        if not isinstance(question, str) or not question.strip():
            raise ValueError("The question must be a non-empty string.")

        t_start = time.time()
        question = question.strip()

        # Step 1: Check Structured Query Engine
        structured_match = None
        if include_structured:
            structured_match = self.structured_engine.query(question)

        # Step 2: Query synonym expansion & encoding
        t_emb0 = time.time()
        # Expand user query with nursing domain synonyms to prevent vocabulary mismatch
        q_lower = question.lower()
        expansions = []
        if any(w in q_lower for w in ["syllabus", "subject", "subjects", "curriculum", "course structure"]):
            expansions.append("subjects components curriculum programme structure")

        # Duration queries (Phase 12.3.2)
        if any(w in q_lower for w in ["years", "how long", "duration", "period", "semesters", "semester", "year"]):
            expansions.append("programme duration academic years semesters curriculum structure")

        # ANM targeted query expansion
        if any(w in q_lower for w in ["anm", "auxiliary nurse"]):
            expansions.append("Auxiliary Nurse Midwife ANM 2 years two academic years diploma female maternal child health")

        # Admission eligibility queries (Phase 12.3.2 & Targeted Stabilization)
        if any(w in q_lower for w in [
            "eligibility", "eligible", "admission criteria", "qualifying examination",
            "qualifying exam", "requirements to join", "requirements to study",
            "apply for", "can an", "can a"
        ]):
            if any(w in q_lower for w in ["anm", "auxiliary nurse"]):
                expansions.append("admission eligibility criteria ANM 10+2 English minimum 40% aggregate marks age 17 35 female only")
            elif any(w in q_lower for w in ["post basic", "pb b.sc", "pbbsc", "p.b. b.sc"]):
                expansions.append("admission eligibility criteria Post Basic B.Sc Nursing Diploma in General Nursing and Midwifery GNM Registered Nurse Registered Midwife RN RM State Nursing Council direct admission")
            elif any(w in q_lower for w in ["m.sc", "msc", "master", "postgraduate"]):
                expansions.append("admission eligibility criteria B.Sc. Nursing Degree Post Basic B.Sc RN RM registration clinical experience minimum 55% marks")
            else:
                expansions.append("admission eligibility criteria higher secondary 10+2 qualifying subjects minimum marks age")

        # M.Sc seat queries targeted expansion
        if any(w in q_lower for w in ["m.sc", "msc", "master"]) and any(w in q_lower for w in ["seat", "seats", "seat matrix", "vacancies", "vacancy"]):
            expansions.append("M.Sc Nursing seat matrix speciality-wise counselling Selection Committee DMER affiliated nursing institutions")

        # Arts / Commerce / Non-science stream queries (Phase 12.3.2 Stabilization)
        if any(w in q_lower for w in ["art", "arts", "commerce", "humanities", "stream", "vocational", "other subject"]):
            expansions.append("10% of seats 10% seat subject group Subject not specified in items i and ii qualifying examination subjects vocational arts")

        # GNM to M.Sc pathway queries (Phase 12.3.2 Closure)
        if any(w in q_lower for w in ["gnm", "general nursing"]) and any(w in q_lower for w in ["m.sc", "msc", "master"]):
            expansions.append("Post Basic B.Sc Nursing degree prerequisite eligibility upgrade M.Sc Nursing")

        if any(w in q_lower for w in ["fee", "fees", "cost", "tuition"]):
            expansions.append("fee structure tuition payment")
        if any(w in q_lower for w in ["stipend", "salary"]):
            expansions.append("stipend allowance remuneration")
        if any(w in q_lower for w in ["boy", "boys", "male", "men", "gender", "female", "girl", "girls", "women", "sex"]):
            expansions.append("gender eligibility male female candidates admission rules")

        expanded_query = f"{question} {' '.join(expansions)}" if expansions else question
        query_vector = self.encode_query(expanded_query)
        emb_duration = time.time() - t_emb0

        # Step 3: Vector Search (PostgreSQL or ChromaDB)
        t_search0 = time.time()
        if self.backend == "postgres":
            candidates = self._query_postgres(query_vector, top_k=retrieval_top_k, jurisdiction=jurisdiction)
        else:
            candidates = self._query_chroma(query_vector, top_k=retrieval_top_k, jurisdiction=jurisdiction)
        search_duration = time.time() - t_search0

        if not candidates and not structured_match:
            logger.info("No matching passages found.")
            return []

        # Step 4: Inject verified structured record if available
        if structured_match and structured_match.get("verified_answer"):
            structured_passage = {
                "id": f"structured_{Path(structured_match.get('source_file', 'record')).stem}",
                "text": f"OFFICIAL VERIFIED STRUCTURED RECORD:\n{structured_match['verified_answer']}",
                "metadata": {
                    "source_file": structured_match.get("source_file", "BSC_NURSING_R1_VACANCY.json"),
                    "record_type": "structured_aggregation",
                    "academic_session": structured_match.get("academic_session", "2026-2027"),
                    "jurisdiction": "Tamil Nadu, India",
                    "is_structured_verified": True
                },
                "distance": 0.0
            }
            candidates.insert(0, structured_passage)

        # Step 5: Cross-Encoder Reranking
        t_rerank0 = time.time()
        final_count = min(final_top_k, len(candidates))
        rerank_question = expanded_query if expansions else question
        reranked = self.reranker.rerank(
            question=rerank_question,
            passages=candidates,
            top_k=final_count
        )
        rerank_duration = time.time() - t_rerank0
        total_duration = time.time() - t_start

        # Step 6: Attach performance telemetry to returned passages
        telemetry = {
            "backend": self.backend,
            "embedding_time_ms": round(emb_duration * 1000, 2),
            "vector_search_time_ms": round(search_duration * 1000, 2),
            "rerank_time_ms": round(rerank_duration * 1000, 2),
            "total_time_ms": round(total_duration * 1000, 2)
        }

        for item in reranked:
            item["telemetry"] = telemetry

        return reranked


# ---------------------------------------------------------------------------
# CLI TESTING & BENCHMARK VALIDATION
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Test Knowledge Base Retriever")
    parser.add_argument("--backend", choices=["postgres", "chroma"], default=VECTOR_BACKEND, help="Retrieval backend")
    parser.add_argument("--query", type=str, default=None, help="Custom query string")
    parser.add_argument("--jurisdiction", type=str, default=None, help="Filter by jurisdiction")
    args = parser.parse_args()

    retriever = KnowledgeBaseRetriever(backend=args.backend)

    test_queries = [
        # 1. Admissions
        "What is the minimum age requirement for admission into B.Sc Nursing in Tamil Nadu?",
        # 2. Vacancies
        "How many vacant seats were available in Madras Medical College for B.Sc Nursing in Round 1?",
        # 3. Registration
        "What is the renewal procedure for nursing registration with TNNMC?",
        # 4. Career Pathways
        "What career opportunities are available after GNM?",
        # 5. Higher Education
        "What higher study options are available for nurses?",
        # 6. International Nursing
        "How can Indian nurses register with the UK NMC and what English tests are accepted?"
    ]

    queries = [args.query] if args.query else test_queries

    for q in queries:
        print("\n" + "=" * 75)
        print(f"QUERY: {q}")
        print("=" * 75)

        results = retriever.search(q, jurisdiction=args.jurisdiction)
        if not results:
            print("No results returned.")
            continue

        tel = results[0].get("telemetry", {})
        print(f"Backend: {tel.get('backend')} | Total Latency: {tel.get('total_time_ms')}ms (Embedding: {tel.get('embedding_time_ms')}ms, Search: {tel.get('vector_search_time_ms')}ms, Rerank: {tel.get('rerank_time_ms')}ms)")

        for idx, res in enumerate(results, start=1):
            m = res.get("metadata", {})
            print(f"\n[Rank {idx}] ID: {res.get('id')}")
            print(f"  Source: {m.get('source_file')} | Category: {m.get('category')} | Jurisdiction: {m.get('jurisdiction')}")
            print(f"  Cosine Dist: {round(res.get('distance', 1.0), 4) if res.get('distance') is not None else 'N/A'} | Rerank Score: {round(res.get('adjusted_score', 0.0), 4)}")
            print(f"  Snippet: {res.get('text', '')[:250]}...")
