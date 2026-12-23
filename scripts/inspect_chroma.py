import sys
from pathlib import Path
# pyrefly: ignore[missing-import]
import chromadb

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_DIR = Path(__file__).resolve().parent.parent
CHROMA_DIR = PROJECT_DIR / "chroma_db"

client = chromadb.PersistentClient(
    path=str(CHROMA_DIR)
)

collection = client.get_collection(
    name="tnnmc_knowledge_base"
)

print("Collection:", collection.name)
print("Total stored chunks:", collection.count())

results = collection.peek(limit=5)

for i, document in enumerate(results["documents"], start=1):
    print(f"\n--- Chunk {i} ---")
    print("ID:", results["ids"][i - 1])
    print("Metadata:", results["metadatas"][i - 1])
    print("Text:", document[:400])

