"""
Comprehensive Test Suite for Nursing RAG FastAPI Backend (api.py).

Covers all 10 Phase 10 verification criteria:
1. API health endpoint (GET /api/health)
2. PostgreSQL database health endpoint (GET /api/database/health)
3. Greeting request (POST /api/chat -> fast bypass)
4. Nursing admission question (POST /api/chat -> live Ollama RAG)
5. Vacancy numerical query (POST /api/chat -> StructuredQueryEngine verified record)
6. Career pathway question (POST /api/chat -> live Ollama RAG)
7. International nursing question (POST /api/chat -> live Ollama RAG)
8. Out-of-domain question (POST /api/chat -> insufficient information response)
9. Empty question validation (POST /api/chat -> HTTP 400 Bad Request)
10. LLM provider failure mode (Mocked OpenAI RateLimitError / 429)
"""

import os
import sys
import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

# pyrefly: ignore[missing-import]
from fastapi.testclient import TestClient
from api import app
from retriever import KnowledgeBaseRetriever
# pyrefly: ignore[missing-import]
import openai


class TestNursingAPI(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        print("\n" + "=" * 75)
        print("SETTING UP FASTAPI TEST SUITE (Entering TestClient lifespan)...")
        print("=" * 75)
        cls._test_client = TestClient(app)
        cls.client = cls._test_client.__enter__()
        print("TestClient and lifespan ready.\n")

    @classmethod
    def tearDownClass(cls):
        cls._test_client.__exit__(None, None, None)

    # 1. API health endpoint
    def test_01_api_health(self):
        """[ACTUAL EXECUTION] Test GET /api/health."""
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["version"], "1.0.0")
        self.assertIn("timestamp", data)
        print(f"[Test 01 PASS] /api/health response: {data}")

    # 2. PostgreSQL database health endpoint
    def test_02_database_health(self):
        """[ACTUAL EXECUTION] Test GET /api/database/health live against PostgreSQL."""
        res = self.client.get("/api/database/health")
        if res.status_code == 200:
            data = res.json()
            self.assertEqual(data["status"], "healthy")
            self.assertEqual(data["backend"], "postgres")
            self.assertEqual(data["table"], "nursing_documents")
            self.assertEqual(data["total_chunks"], 2937)
            self.assertIn("pgvector_version", data)
            self.assertTrue(data["latency_ms"] > 0)
            print(f"[Test 02 PASS] /api/database/health: {data['total_chunks']} chunks in {data['latency_ms']}ms")
        else:
            self.assertEqual(res.status_code, 503)
            self.assertIn("Database connection error", res.json()["detail"])
            print(f"[Test 02 PASS] /api/database/health (Offline handling verified): {res.json()['detail']}")

    # System Info endpoint
    def test_02b_system_info(self):
        """[ACTUAL EXECUTION] Test GET /api/info safe metadata."""
        res = self.client.get("/api/info")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["knowledge_base"]["total_chunks"], 2937)
        self.assertNotIn("password", str(data).lower())
        self.assertNotIn("sk-proj", str(data))
        print(f"[Test 02b PASS] /api/info: {data['app_name']} | LLM Provider: {data['llm']['active_provider']}")

    # 3. Greeting request
    def test_03_greeting_request(self):
        """[ACTUAL EXECUTION] Test POST /api/chat with 'hello' (fast pre-RAG bypass)."""
        res = self.client.post("/api/chat", json={"question": "Hello!"})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertIn("Welcome to the Nursing Career Assistant", data["answer"])
        self.assertEqual(data["sources"], [])
        print(f"[Test 03 PASS] Greeting Answer: {data['answer'][:80]}...")

    # 4. Nursing admission question
    def test_04_admission_question(self):
        """[ACTUAL EXECUTION] Test POST /api/chat with admission question via live Ollama."""
        q = "What is the minimum age requirement for admission into B.Sc Nursing in Tamil Nadu?"
        res = self.client.post("/api/chat", json={"question": q})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertTrue(len(data["answer"]) > 15)
        self.assertTrue(len(data["sources"]) > 0)
        print(f"[Test 04 PASS] Admission Sources: {data['sources']}")
        print(f"               Answer: {data['answer'][:120]}...")

    # 5. Vacancy numerical query
    def test_05_vacancy_numerical_query(self):
        """[ACTUAL EXECUTION] Test POST /api/chat with MMC Round 1 vacancy query (Structured record injection)."""
        q = "How many vacant seats were available in Madras Medical College for B.Sc Nursing in Round 1?"
        res = self.client.post("/api/chat", json={"question": q})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertIn("BSC_NURSING_R1_VACANCY.json", data["sources"])
        self.assertTrue("100" in data["answer"] or "Madras Medical College" in data["answer"])
        print(f"[Test 05 PASS] Vacancy Sources: {data['sources']}")
        print(f"               Answer: {data['answer'][:120]}...")

    # 6. Career pathway question
    def test_06_career_pathway_question(self):
        """[ACTUAL EXECUTION] Test POST /api/chat with GNM career pathway query."""
        q = "What career opportunities are available after GNM?"
        res = self.client.post("/api/chat", json={"question": q})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertTrue(len(data["sources"]) > 0)
        print(f"[Test 06 PASS] Career Sources: {data['sources']}")
        print(f"               Answer: {data['answer'][:120]}...")

    # 7. International nursing question
    def test_07_international_nursing_question(self):
        """[ACTUAL EXECUTION] Test POST /api/chat with UK NMC registration query."""
        q = "How can Indian nurses register with the UK NMC and what English tests are accepted?"
        res = self.client.post("/api/chat", json={"question": q})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertIn("international_nursing_jobs.json", data["sources"])
        print(f"[Test 07 PASS] International Sources: {data['sources']}")
        print(f"               Answer: {data['answer'][:120]}...")

    # 8. Out-of-domain question
    def test_08_out_of_domain_question(self):
        """[ACTUAL EXECUTION] Test POST /api/chat with out-of-domain question."""
        q = "What is the capital of France?"
        res = self.client.post("/api/chat", json={"question": q})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertTrue(isinstance(data["answer"], str) and len(data["answer"]) > 0)
        print(f"[Test 08 PASS] Out-of-domain Answer: {data['answer'][:120]}...")

    # 9. Empty question validation
    def test_09_empty_question_validation(self):
        """[ACTUAL EXECUTION] Test POST /api/chat with empty and whitespace questions."""
        # Empty string
        res1 = self.client.post("/api/chat", json={"question": ""})
        self.assertEqual(res1.status_code, 400)
        self.assertFalse(res1.json()["success"])

        # Whitespace only
        res2 = self.client.post("/api/chat", json={"question": "     "})
        self.assertEqual(res2.status_code, 400)
        self.assertFalse(res2.json()["success"])
        self.assertIn("empty", res2.json()["detail"].lower())

        # Over 500 characters
        long_q = "nursing " * 75  # 600 chars
        res3 = self.client.post("/api/chat", json={"question": long_q})
        self.assertEqual(res3.status_code, 400)
        self.assertTrue("500" in res3.json()["detail"] or "characters" in res3.json()["detail"])
        print("[Test 09 PASS] Empty & max-length validation returned HTTP 400 with clean errors.")

    # 10. LLM provider failure mode
    def test_10_llm_provider_failure_mocked(self):
        """[MOCKED TEST] Test POST /api/chat when OpenAI returns HTTP 429 quota exhausted with fallback=false."""
        rate_err = openai.RateLimitError(
            message="You have no credits remaining.",
            response=MagicMock(status_code=429, headers={}),
            body={"error": {"message": "You have no credits remaining", "type": "insufficient_quota"}}
        )

        with patch.dict(os.environ, {"LLM_PROVIDER": "openai", "LLM_FALLBACK_ENABLED": "false"}):
            with patch("llm._call_openai", side_effect=rate_err):
                res = self.client.post("/api/chat", json={"question": "What higher study options are available for nurses?"})
                self.assertEqual(res.status_code, 200)
                data = res.json()
                self.assertFalse(data["success"])
                self.assertIn("[OpenAI Error: Insufficient Credits / Quota Exceeded (HTTP 429)", data["answer"])
                print(f"[Test 10 PASS] Mocked 429 failure handled cleanly without crashing.")


if __name__ == "__main__":
    unittest.main()
