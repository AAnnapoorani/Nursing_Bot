"""
ChromaDB to PostgreSQL (pgvector) Safe Migration Pipeline

Migrates the 2,937 candidate chunks from ChromaDB collection
'tnnmc_knowledge_base_production_v2' into PostgreSQL table 'nursing_documents'.

Key Requirements:
1. Safe inspection of ChromaDB collection before migration.
2. Direct transfer of existing 384-dimensional embeddings (NO re-embedding).
3. 100% ID and text preservation, mapping metadata into PostgreSQL JSONB.
4. Idempotent batch insertion using ON CONFLICT (id) DO UPDATE.
5. Strict isolation: does NOT delete or modify ChromaDB collections.
6. Comprehensive post-migration verification suite.
"""

import sys
import os
import argparse
import logging
import time
from pathlib import Path
from typing import List, Dict, Any, Tuple
# pyrefly: ignore[missing-import]
import numpy as np

# Ensure UTF-8 output on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

# pyrefly: ignore[missing-import]
import chromadb
# pyrefly: ignore[missing-import]
from psycopg.types.json import Jsonb
from db_connection import get_connection

# Configuration
CHROMA_DB_PATH = PROJECT_DIR / "chroma_db"
COLLECTION_NAME = "tnnmc_knowledge_base_production_v2"
TABLE_NAME = "nursing_documents"
EXPECTED_DIMENSION = 384

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(PROJECT_DIR / "migration.log", mode="a", encoding="utf-8")
    ]
)
logger = logging.getLogger("ChromaToPostgresMigrator")


class ChromaToPostgresMigrator:
    def __init__(self, chroma_path: Path = CHROMA_DB_PATH, collection_name: str = COLLECTION_NAME):
        self.chroma_path = chroma_path
        self.collection_name = collection_name
        self.client = None
        self.collection = None

    def initialize_chroma(self):
        """Connect to ChromaDB without modifying any collections."""
        if not self.chroma_path.exists():
            raise FileNotFoundError(f"ChromaDB path not found: {self.chroma_path}")

        logger.info(f"Connecting to ChromaDB at: {self.chroma_path}")
        self.client = chromadb.PersistentClient(path=str(self.chroma_path))
        
        collections = [c.name for c in self.client.list_collections()]
        logger.info(f"Discovered {len(collections)} collections in ChromaDB: {collections}")
        
        if self.collection_name not in collections:
            raise ValueError(f"Collection '{self.collection_name}' not found in ChromaDB!")

        self.collection = self.client.get_collection(self.collection_name)
        total_chunks = self.collection.count()
        logger.info(f"Loaded collection '{self.collection_name}' with {total_chunks:,} chunks.")
        return total_chunks

    def fetch_chroma_batch(self, offset: int, limit: int) -> Dict[str, Any]:
        """Fetch a batch of chunks from ChromaDB including documents, metadatas, and embeddings."""
        return self.collection.get(
            offset=offset,
            limit=limit,
            include=["documents", "metadatas", "embeddings"]
        )

    def prepare_records(self, batch_data: Dict[str, Any]) -> List[Tuple]:
        """Format ChromaDB records into tuples matching nursing_documents schema."""
        ids = batch_data.get("ids", [])
        docs = batch_data.get("documents", [])
        metas = batch_data.get("metadatas", [])
        embs = batch_data.get("embeddings", [])

        records = []
        for i in range(len(ids)):
            chunk_id = ids[i]
            content = docs[i] if i < len(docs) else ""
            meta = metas[i] if i < len(metas) and metas[i] is not None else {}
            emb = embs[i] if i < len(embs) else None

            if not content:
                logger.warning(f"Record {chunk_id} has empty content; skipping.")
                continue

            if emb is None or len(emb) != EXPECTED_DIMENSION:
                actual_dim = len(emb) if emb is not None else "None"
                raise ValueError(
                    f"Record {chunk_id} has invalid embedding dimension: {actual_dim} (expected {EXPECTED_DIMENSION})"
                )

            # Map fields safely into table columns
            source_file = meta.get("source_file", "")
            category = meta.get("category") or meta.get("record_type") or "Uncategorized"
            jurisdiction = meta.get("jurisdiction", "India")
            
            # Serialize complete metadata dictionary to JSONB so zero fields are discarded
            metadata_jsonb = Jsonb(meta)

            # Convert embedding to numpy float32 array for native pgvector binding
            vector_array = np.array(emb, dtype=np.float32)

            records.append((
                chunk_id,
                content,
                source_file,
                category,
                jurisdiction,
                metadata_jsonb,
                vector_array
            ))

        return records

    def insert_batch(self, conn, records: List[Tuple]) -> int:
        """Insert records into PostgreSQL with full idempotency (ON CONFLICT DO UPDATE)."""
        if not records:
            return 0

        insert_sql = f"""
            INSERT INTO {TABLE_NAME} (
                id, content, source_file, category, jurisdiction, metadata, embedding
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (id) DO UPDATE SET
                content = EXCLUDED.content,
                source_file = EXCLUDED.source_file,
                category = EXCLUDED.category,
                jurisdiction = EXCLUDED.jurisdiction,
                metadata = EXCLUDED.metadata,
                embedding = EXCLUDED.embedding;
        """

        with conn.cursor() as cur:
            cur.executemany(insert_sql, records)
        conn.commit()
        return len(records)

    def run_migration(self, limit: int = None, batch_size: int = 250) -> Dict[str, Any]:
        """Execute the migration from ChromaDB to PostgreSQL."""
        total_in_chroma = self.initialize_chroma()
        total_to_migrate = min(limit, total_in_chroma) if limit else total_in_chroma
        
        logger.info(f"Starting migration: {total_to_migrate:,} records (Batch size: {batch_size})")
        start_time = time.time()

        conn = get_connection()
        migrated_count = 0
        failed_count = 0
        failed_ids = []

        try:
            offset = 0
            while offset < total_to_migrate:
                current_limit = min(batch_size, total_to_migrate - offset)
                logger.info(f"Fetching batch offset={offset:,}, limit={current_limit:,} from ChromaDB...")
                
                try:
                    batch_data = self.fetch_chroma_batch(offset=offset, limit=current_limit)
                    records = self.prepare_records(batch_data)
                    inserted = self.insert_batch(conn, records)
                    migrated_count += inserted
                    logger.info(f"Progress: {migrated_count:,} / {total_to_migrate:,} records written to PostgreSQL.")
                except Exception as ex:
                    logger.error(f"Error migrating batch at offset {offset}: {ex}")
                    failed_count += current_limit
                    failed_ids.append(f"offset_{offset}")

                offset += current_limit

        finally:
            conn.close()

        duration = round(time.time() - start_time, 2)
        logger.info(f"Migration completed in {duration}s. Successful: {migrated_count:,}, Failed: {failed_count:,}")

        return {
            "total_requested": total_to_migrate,
            "total_migrated": migrated_count,
            "failed_count": failed_count,
            "failed_ids": failed_ids,
            "duration_seconds": duration
        }

    def verify_database(self) -> Dict[str, Any]:
        """Comprehensive verification suite between ChromaDB and PostgreSQL."""
        chroma_count = self.collection.count() if self.collection else self.initialize_chroma()
        
        logger.info("Executing comprehensive PostgreSQL verification suite...")
        conn = get_connection()
        results = {}

        try:
            with conn.cursor() as cur:
                # 1. Total PostgreSQL Record Count
                cur.execute(f"SELECT COUNT(*) FROM {TABLE_NAME};")
                pg_count = cur.fetchone()[0]
                results["pg_total_count"] = pg_count
                results["chroma_total_count"] = chroma_count
                results["count_match"] = (pg_count == chroma_count)

                # 2. Duplicate IDs Check
                cur.execute(f"""
                    SELECT id, COUNT(*) 
                    FROM {TABLE_NAME} 
                    GROUP BY id 
                    HAVING COUNT(*) > 1;
                """)
                duplicates = cur.fetchall()
                results["duplicate_ids_count"] = len(duplicates)
                results["has_zero_duplicates"] = (len(duplicates) == 0)

                # 3. Missing / Empty Content or Embeddings Check
                cur.execute(f"""
                    SELECT COUNT(*) 
                    FROM {TABLE_NAME} 
                    WHERE content IS NULL OR content = '' OR embedding IS NULL;
                """)
                missing_content_or_emb = cur.fetchone()[0]
                results["missing_content_or_embedding_count"] = missing_content_or_emb
                results["is_content_and_embedding_valid"] = (missing_content_or_emb == 0)

                # 4. Vector Dimension Validation (MUST be exactly 384)
                cur.execute(f"""
                    SELECT COUNT(*) 
                    FROM {TABLE_NAME} 
                    WHERE vector_dims(embedding) != {EXPECTED_DIMENSION};
                """)
                invalid_dims = cur.fetchone()[0]
                results["invalid_dimension_count"] = invalid_dims
                results["all_dimensions_valid"] = (invalid_dims == 0)

                # 5. Metadata Integrity Check
                cur.execute(f"""
                    SELECT COUNT(*) 
                    FROM {TABLE_NAME} 
                    WHERE metadata IS NULL OR metadata = '{{}}'::jsonb;
                """)
                empty_metadata = cur.fetchone()[0]
                results["empty_metadata_count"] = empty_metadata

                # 6. Jurisdiction Distribution Check
                cur.execute(f"""
                    SELECT jurisdiction, COUNT(*) 
                    FROM {TABLE_NAME} 
                    GROUP BY jurisdiction 
                    ORDER BY COUNT(*) DESC;
                """)
                jurisdiction_dist = dict(cur.fetchall())
                results["jurisdiction_distribution"] = jurisdiction_dist

                # 7. Semantic Vector Distance Spot Check
                # Sample 1 chunk from ChromaDB, query PostgreSQL using exact cosine distance (<=>)
                sample = self.collection.get(limit=1, include=["embeddings", "documents"])
                sample_id = sample["ids"][0]
                sample_vec = np.array(sample["embeddings"][0], dtype=np.float32)

                cur.execute(f"""
                    SELECT id, source_file, category, jurisdiction, (embedding <=> %s) AS cosine_distance
                    FROM {TABLE_NAME}
                    ORDER BY embedding <=> %s
                    LIMIT 1;
                """, (sample_vec, sample_vec))
                top_match = cur.fetchone()
                
                spot_check_passed = False
                if top_match:
                    top_id, s_file, cat, jur, dist = top_match
                    # Cosine distance to identical vector should be ~0.0
                    spot_check_passed = (top_id == sample_id and abs(dist) < 1e-4)
                    results["vector_spot_check"] = {
                        "queried_id": sample_id,
                        "retrieved_top_id": top_id,
                        "cosine_distance": float(dist),
                        "passed": spot_check_passed
                    }

                results["all_checks_passed"] = (
                    results["count_match"] and
                    results["has_zero_duplicates"] and
                    results["is_content_and_embedding_valid"] and
                    results["all_dimensions_valid"] and
                    spot_check_passed
                )

        finally:
            conn.close()

        logger.info(f"Verification Results: {results}")
        return results


def main():
    parser = argparse.ArgumentParser(description="Migrate ChromaDB collection to PostgreSQL pgvector")
    parser.add_argument("--mode", choices=["test", "full", "verify"], default="full", help="Migration execution mode")
    parser.add_argument("--limit", type=int, default=None, help="Maximum records to migrate (for test runs)")
    parser.add_argument("--batch-size", type=int, default=250, help="Batch size for database insertions")
    args = parser.parse_args()

    migrator = ChromaToPostgresMigrator()

    if args.mode == "test":
        test_limit = args.limit or 10
        logger.info(f"=== RUNNING TEST MIGRATION (Limit: {test_limit}) ===")
        res = migrator.run_migration(limit=test_limit, batch_size=test_limit)
        print("\n--- TEST MIGRATION SUMMARY ---")
        for k, v in res.items():
            print(f"  {k}: {v}")

    elif args.mode == "full":
        logger.info("=== RUNNING FULL MIGRATION ===")
        res = migrator.run_migration(limit=args.limit, batch_size=args.batch_size)
        print("\n--- FULL MIGRATION SUMMARY ---")
        for k, v in res.items():
            print(f"  {k}: {v}")

        logger.info("=== RUNNING POST-MIGRATION VERIFICATION ===")
        v_res = migrator.verify_database()
        print("\n--- DATABASE VERIFICATION SUMMARY ---")
        for k, v in v_res.items():
            print(f"  {k}: {v}")

    elif args.mode == "verify":
        logger.info("=== RUNNING DATABASE VERIFICATION ONLY ===")
        v_res = migrator.verify_database()
        print("\n--- DATABASE VERIFICATION SUMMARY ---")
        for k, v in v_res.items():
            print(f"  {k}: {v}")


if __name__ == "__main__":
    main()

