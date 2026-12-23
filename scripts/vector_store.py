import sys
from pathlib import Path

# pyrefly: ignore[missing-import]
import chromadb
# pyrefly: ignore[missing-import]
from sentence_transformers import SentenceTransformer

from text_processor import split_records
from data_loader import load_all_records


# Configuration
PROJECT_DIR = Path(__file__).resolve().parent.parent
CHROMA_DIR = PROJECT_DIR / "chroma_db"

COLLECTION_NAME = "tnnmc_knowledge_base"
TEST_COLLECTION_NAME = "tnnmc_knowledge_base_test"

EMBEDDING_MODEL_NAME = (
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)


def build_vector_store(collection_name: str = COLLECTION_NAME):
    """Create embeddings and save them in ChromaDB collection."""

    print(f"Target ChromaDB Collection: {collection_name}")
    print("Loading source records...")
    records = load_all_records()

    print("\nSplitting records into chunks...")
    chunks = split_records(records)

    print(f"Total chunks: {len(chunks)}")

    print("\nLoading multilingual embedding model...")
    model = SentenceTransformer(EMBEDDING_MODEL_NAME)

    print("\nConnecting to ChromaDB...")
    client = chromadb.PersistentClient(
        path=str(CHROMA_DIR)
    )

    # Rebuild only the specified collection when this script is run.
    try:
        client.delete_collection(collection_name)
        print(f"Deleted previous version of '{collection_name}'")
    except Exception:
        pass

    collection = client.create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"}
    )

    print(f"\nCreating embeddings and storing chunks in '{collection_name}'...")

    batch_size = 64

    for start in range(0, len(chunks), batch_size):
        batch = chunks[start:start + batch_size]

        texts = [chunk["text"] for chunk in batch]
        ids = [chunk["id"] for chunk in batch]

        metadatas = [
            {
                key: value
                for key, value in chunk["metadata"].items()
                if isinstance(value, (str, int, float, bool))
            }
            for chunk in batch
        ]

        embeddings = model.encode(
            texts,
            normalize_embeddings=True,
            show_progress_bar=False
        )

        collection.add(
            ids=ids,
            documents=texts,
            metadatas=metadatas,
            embeddings=embeddings.tolist()
        )

        completed = min(start + batch_size, len(chunks))
        print(f"Stored {completed}/{len(chunks)} chunks", flush=True)

    print("\n" + "=" * 50)
    print("VECTOR DATABASE CREATED SUCCESSFULLY")
    print("=" * 50)

    print(f"Collection: {collection_name}")
    print(f"Stored chunks: {collection.count()}")
    print(f"Database directory: {CHROMA_DIR}")

    return collection


if __name__ == "__main__":
    target = TEST_COLLECTION_NAME if "--test" in sys.argv else COLLECTION_NAME
    build_vector_store(collection_name=target)
