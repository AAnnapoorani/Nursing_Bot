"""
Unit and Integration Tests for Dual-Provider LLM Layer (llm.py).

Tests:
1. Pre-RAG greeting & casual response routing.
2. StructuredQueryEngine context injection.
3. Live Ollama generation (qwen2.5:1.5b).
4. Mocked OpenAI Responses API success (tokens, latency, output_text).
5. Mocked OpenAI RateLimitError (insufficient credits) with LLM_FALLBACK_ENABLED=false.
6. Mocked OpenAI RateLimitError (insufficient credits) with LLM_FALLBACK_ENABLED=true.
7. Mocked OpenAI AuthenticationError (HTTP 401).
8. Mocked OpenAI NotFoundError (invalid model ID HTTP 404).
"""

import os
import sys
import unittest
from unittest.mock import MagicMock, patch
from pathlib import Path

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))

# Use local cached models immediately
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

# pyrefly: ignore[missing-import]
import openai
from retriever import KnowledgeBaseRetriever
import llm


class MockUsage:
    def __init__(self, in_tok=185, out_tok=42, tot_tok=227):
        self.input_tokens = in_tok
        self.output_tokens = out_tok
        self.total_tokens = tot_tok


class MockResponsesOutput:
    def __init__(self, text, model="gpt-6-luna"):
        self.output_text = text
        self.model = model
        self.usage = MockUsage()


class TestDualProviderLLM(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        print("\nInitializing KnowledgeBaseRetriever for tests...")
        preferred_backend = os.getenv("VECTOR_BACKEND", "postgres")
        try:
            cls.retriever = KnowledgeBaseRetriever(backend=preferred_backend)
        except Exception:
            cls.retriever = KnowledgeBaseRetriever(backend="chroma")
        print("Retriever ready.")

    def test_01_greetings_bypass_rag(self):
        """Greetings should return friendly greetings without invoking RAG or LLM."""
        ans_hi = llm.generate_answer("hi", self.retriever)
        self.assertIn("Welcome to the Nursing Career Assistant", ans_hi)

        ans_vanakkam = llm.generate_answer("vanakkam", self.retriever)
        self.assertIn("Welcome to the Nursing Career Assistant", ans_vanakkam)

    def test_02_casual_messages_bypass_rag(self):
        """Casual messages should return predetermined text without invoking RAG."""
        ans_how = llm.generate_answer("how are you", self.retriever)
        self.assertIn("I'm doing well", ans_how)

        ans_who = llm.generate_answer("who are you", self.retriever)
        self.assertIn("Nursing Career Assistant", ans_who)

    def test_03_live_ollama_generation(self):
        """Test local Ollama generation with real PostgreSQL retrieval and qwen2.5:1.5b."""
        with patch.dict(os.environ, {"LLM_PROVIDER": "ollama"}):
            q = "What is the minimum age requirement for admission into B.Sc Nursing in Tamil Nadu?"
            ans = llm.generate_answer(q, self.retriever)
            self.assertIsInstance(ans, str)
            self.assertTrue(len(ans) > 10)
            self.assertNotIn("[OpenAI Error", ans)
            print(f"\n[Test 03 - Live Ollama Output]:\n{ans[:200]}...")

    def test_04_mocked_openai_successful_generation(self):
        """Test OpenAI Responses API provider when generation succeeds."""
        mock_text = (
            "Based on the nursing guidelines [Source 1], B.Sc Nursing graduates can pursue roles as "
            "Clinical Nurses in multispecialty hospitals, Nursing Educators in recognized nursing colleges, "
            "and Clinical Researchers [Source 2]."
        )
        mock_response = MockResponsesOutput(text=mock_text, model="gpt-6-luna")
        mock_client = MagicMock()
        mock_client.responses.create.return_value = mock_response

        with patch.dict(os.environ, {"LLM_PROVIDER": "openai", "OPENAI_MODEL": "gpt-6-luna", "LLM_FALLBACK_ENABLED": "false"}):
            with patch("llm._call_openai") as mocked_call:
                mocked_call.return_value = (mock_text, {
                    "provider": "openai",
                    "model": "gpt-6-luna",
                    "latency_ms": 350.5,
                    "input_tokens": 185,
                    "output_tokens": 42
                })

                q = "What are the career opportunities after B.Sc Nursing?"
                ans = llm.generate_answer(q, self.retriever)

                self.assertEqual(ans, mock_text)
                self.assertIn("[Source 1]", ans)
                mocked_call.assert_called_once()
                # Verify that context and question were passed
                _, kwargs = mocked_call.call_args
                self.assertEqual(kwargs["question"], q)
                self.assertIn("india_career_pathways.json", kwargs["context"])

    def test_05_mocked_openai_insufficient_credits_fallback_disabled(self):
        """When credits are 0 and fallback is false, return controlled error without falling back."""
        rate_limit_err = openai.RateLimitError(
            message="You have no credits remaining. Add credits to continue using the API at https://platform.openai.com/settings/organization/billing/",
            response=MagicMock(status_code=429, headers={}),
            body={"error": {"message": "You have no credits remaining", "type": "insufficient_quota"}}
        )

        with patch.dict(os.environ, {"LLM_PROVIDER": "openai", "LLM_FALLBACK_ENABLED": "false"}):
            with patch("llm._call_openai", side_effect=rate_limit_err):
                with patch("llm._call_ollama") as mock_ollama:
                    q = "What higher study options are available for nurses?"
                    ans = llm.generate_answer(q, self.retriever)

                    self.assertIn("[OpenAI Error: Insufficient Credits / Quota Exceeded (HTTP 429)", ans)
                    # Verify Ollama was NOT called
                    mock_ollama.assert_not_called()

    def test_06_mocked_openai_insufficient_credits_fallback_enabled(self):
        """When credits are 0 and fallback is true, log and cleanly fallback to local Ollama."""
        rate_limit_err = openai.RateLimitError(
            message="You have no credits remaining.",
            response=MagicMock(status_code=429, headers={}),
            body={"error": {"message": "insufficient_quota"}}
        )
        fallback_text = "Doctoral PhD in Nursing and M.Sc Nursing are available higher study options [Source 1]."

        with patch.dict(os.environ, {"LLM_PROVIDER": "openai", "LLM_FALLBACK_ENABLED": "true"}):
            with patch("llm._call_openai", side_effect=rate_limit_err):
                with patch("llm._call_ollama", return_value=(fallback_text, {"provider": "ollama", "latency_ms": 400})) as mock_ollama:
                    q = "What higher study options are available for nurses?"
                    ans = llm.generate_answer(q, self.retriever)

                    self.assertEqual(ans, fallback_text)
                    mock_ollama.assert_called_once()

    def test_07_mocked_openai_authentication_error(self):
        """Authentication error returns controlled 401 error string when fallback is false."""
        auth_err = openai.AuthenticationError(
            message="Incorrect API key provided.",
            response=MagicMock(status_code=401, headers={}),
            body={"error": {"message": "Incorrect API key"}}
        )

        with patch.dict(os.environ, {"LLM_PROVIDER": "openai", "LLM_FALLBACK_ENABLED": "false"}):
            with patch("llm._call_openai", side_effect=auth_err):
                ans = llm.generate_answer("What are the career opportunities after GNM?", self.retriever)
                self.assertIn("[OpenAI Error: Authentication failed (HTTP 401)", ans)

    def test_08_mocked_openai_invalid_model_error(self):
        """Invalid model returns controlled 404 error string when fallback is false."""
        model_err = openai.NotFoundError(
            message="The model 'gpt-unknown' does not exist.",
            response=MagicMock(status_code=404, headers={}),
            body={"error": {"message": "Model not found"}}
        )

        with patch.dict(os.environ, {"LLM_PROVIDER": "openai", "OPENAI_MODEL": "gpt-unknown", "LLM_FALLBACK_ENABLED": "false"}):
            with patch("llm._call_openai", side_effect=model_err):
                ans = llm.generate_answer("What are the career opportunities after GNM?", self.retriever)
                self.assertIn("[OpenAI Error: Model 'gpt-unknown' not found or inaccessible (HTTP 404)", ans)

    def test_09_structured_query_record_injection(self):
        """Verify that StructuredQueryEngine numerical record reaches the LLM context as [Source 1]."""
        mock_response = MockResponsesOutput(text="Madras Medical College had 100 seats [Source 1].")

        with patch.dict(os.environ, {"LLM_PROVIDER": "openai", "LLM_FALLBACK_ENABLED": "false"}):
            with patch("llm._call_openai") as mocked_call:
                mocked_call.return_value = (mock_response.output_text, {"provider": "openai", "latency_ms": 200})

                q = "How many vacant seats were available in Madras Medical College for B.Sc Nursing in Round 1?"
                ans = llm.generate_answer(q, self.retriever)

                self.assertIn("Madras Medical College", ans)
                mocked_call.assert_called_once()
                _, kwargs = mocked_call.call_args
                # Verify that BSC_NURSING_R1_VACANCY.json was in context
                self.assertIn("BSC_NURSING_R1_VACANCY.json", kwargs["context"])
                self.assertIn("OFFICIAL VERIFIED STRUCTURED RECORD", kwargs["context"])


if __name__ == "__main__":
    unittest.main()
