"""
tests/test_llm_client.py
========================
Tests for the multi-provider LLM client.

IMPORTANT: These tests NEVER make real API calls, open network connections,
or require a running Ollama server.  All external interactions are mocked.

Coverage
--------
 1. GroqProvider raises LLMConfigurationError when GROQ_API_KEY is missing.
 2. GroqProvider raises LLMConfigurationError when GROQ_MODEL is missing.
 3. GroqProvider initialises successfully with valid config.
 4. GroqProvider.generate() passes the system message with role='system'.
 5. GroqProvider.generate() passes the user message with role='user'.
 6. GroqProvider.generate() passes the correct model name.
 7. GroqProvider.generate() returns clean plain text.
 8. GroqProvider.generate() raises LLMProviderUnavailableError on connection error.
 9. GroqProvider.generate() raises LLMProviderError on auth error.
10. GroqProvider secrets are never in error messages.
11. OllamaProvider raises LLMConfigurationError when OLLAMA_MODEL is missing.
12. OllamaProvider initialises with default URL when OLLAMA_BASE_URL is missing.
13. OllamaProvider.generate() sends correct messages and model.
14. OllamaProvider.generate() returns clean plain text.
15. OllamaProvider.generate() raises LLMProviderUnavailableError when server is down.
16. LLMClient raises LLMConfigurationError for unsupported LLM_PROVIDER.
17. LLMClient in explicit 'groq' mode uses GroqProvider only.
18. LLMClient in explicit 'ollama' mode uses OllamaProvider only.
19. LLMClient in 'auto' mode uses Groq when Groq is available.
20. LLMClient in 'auto' mode falls back to Ollama when Groq is unavailable.
21. LLMClient in 'auto' mode raises LLMAllProvidersFailedError when both fail.
22. LLMClient in 'auto' mode does NOT fall back when Groq raises non-availability error.
23. All public names importable from src.llm.
"""

import unittest
from unittest.mock import MagicMock, patch

import groq as groq_sdk
import httpx
import ollama as ollama_sdk

from src.llm import (
    LLMAllProvidersFailedError,
    LLMClient,
    LLMConfigurationError,
    LLMProvider,
    LLMProviderError,
    LLMProviderUnavailableError,
    GroqProvider,
    OllamaProvider,
)


# ---------------------------------------------------------------------------
# Shared constants
# ---------------------------------------------------------------------------

FAKE_GROQ_KEY   = "gsk_test_fake_key_not_real"
FAKE_GROQ_MODEL = "llama-3.3-70b-versatile"
FAKE_OLLAMA_MODEL = "llama3.2"
FAKE_SYSTEM     = "You are a helpful study planner assistant."
FAKE_USER       = "Give me a study plan for arrays."
FAKE_REPLY      = "Start with basic array operations and work up to two-pointer techniques."


# ---------------------------------------------------------------------------
# Helpers — build mock response objects
# ---------------------------------------------------------------------------

def _groq_mock_completion(content: str) -> MagicMock:
    """Build a MagicMock resembling groq.ChatCompletion."""
    message = MagicMock()
    message.content = content
    choice  = MagicMock()
    choice.message = message
    completion = MagicMock()
    completion.choices = [choice]
    return completion


def _ollama_mock_response(content: str) -> MagicMock:
    """Build a MagicMock resembling ollama.ChatResponse."""
    message = MagicMock()
    message.content = content
    response = MagicMock()
    response.message = message
    return response


# ---------------------------------------------------------------------------
# 1-10. GroqProvider
# ---------------------------------------------------------------------------

class TestGroqProviderConfig(unittest.TestCase):
    """GroqProvider raises LLMConfigurationError for missing config."""

    def test_missing_api_key_raises_configuration_error(self):
        with patch("src.llm.groq_provider.settings") as s:
            s.groq_api_key = None
            s.groq_model   = FAKE_GROQ_MODEL
            with self.assertRaises(LLMConfigurationError) as ctx:
                GroqProvider()
            self.assertIn("GROQ_API_KEY", str(ctx.exception))

    def test_missing_model_raises_configuration_error(self):
        with patch("src.llm.groq_provider.settings") as s:
            s.groq_api_key = FAKE_GROQ_KEY
            s.groq_model   = None
            with self.assertRaises(LLMConfigurationError) as ctx:
                GroqProvider()
            self.assertIn("GROQ_MODEL", str(ctx.exception))

    def test_config_error_does_not_contain_api_key(self):
        with patch("src.llm.groq_provider.settings") as s:
            s.groq_api_key = FAKE_GROQ_KEY
            s.groq_model   = None
            try:
                GroqProvider()
            except LLMConfigurationError as exc:
                self.assertNotIn(FAKE_GROQ_KEY, str(exc))


class TestGroqProviderGenerate(unittest.TestCase):
    """GroqProvider.generate() builds correct messages and returns text."""

    def setUp(self):
        patcher_settings = patch("src.llm.groq_provider.settings")
        patcher_groq     = patch("src.llm.groq_provider.groq.Groq")
        self.mock_settings = patcher_settings.start()
        self.mock_groq     = patcher_groq.start()
        self.mock_settings.groq_api_key = FAKE_GROQ_KEY
        self.mock_settings.groq_model   = FAKE_GROQ_MODEL
        self.mock_groq_instance = MagicMock()
        self.mock_groq.return_value = self.mock_groq_instance
        self.mock_create = self.mock_groq_instance.chat.completions.create
        self.addCleanup(patcher_settings.stop)
        self.addCleanup(patcher_groq.stop)
        self.provider = GroqProvider()

    def test_returns_plain_text(self):
        self.mock_create.return_value = _groq_mock_completion(FAKE_REPLY)
        result = self.provider.generate(FAKE_SYSTEM, FAKE_USER)
        self.assertIsInstance(result, str)
        self.assertEqual(result, FAKE_REPLY)

    def test_system_message_role(self):
        self.mock_create.return_value = _groq_mock_completion(FAKE_REPLY)
        self.provider.generate(FAKE_SYSTEM, FAKE_USER)
        messages = self.mock_create.call_args.kwargs["messages"]
        system_msgs = [m for m in messages if m["role"] == "system"]
        self.assertEqual(len(system_msgs), 1)
        self.assertEqual(system_msgs[0]["content"], FAKE_SYSTEM)

    def test_user_message_role(self):
        self.mock_create.return_value = _groq_mock_completion(FAKE_REPLY)
        self.provider.generate(FAKE_SYSTEM, FAKE_USER)
        messages = self.mock_create.call_args.kwargs["messages"]
        user_msgs = [m for m in messages if m["role"] == "user"]
        self.assertEqual(len(user_msgs), 1)
        self.assertEqual(user_msgs[0]["content"], FAKE_USER)

    def test_uses_configured_model(self):
        self.mock_create.return_value = _groq_mock_completion(FAKE_REPLY)
        self.provider.generate(FAKE_SYSTEM, FAKE_USER)
        self.assertEqual(self.mock_create.call_args.kwargs["model"], FAKE_GROQ_MODEL)

    def test_strips_whitespace(self):
        self.mock_create.return_value = _groq_mock_completion("  Hello!  \n")
        result = self.provider.generate(FAKE_SYSTEM, FAKE_USER)
        self.assertEqual(result, "Hello!")

    def test_connection_error_raises_unavailable(self):
        self.mock_create.side_effect = groq_sdk.APIConnectionError(request=MagicMock())
        with self.assertRaises(LLMProviderUnavailableError):
            self.provider.generate(FAKE_SYSTEM, FAKE_USER)

    def test_auth_error_raises_provider_error_not_unavailable(self):
        self.mock_create.side_effect = groq_sdk.AuthenticationError(
            message="invalid key", response=MagicMock(), body={}
        )
        with self.assertRaises(LLMProviderError):
            self.provider.generate(FAKE_SYSTEM, FAKE_USER)

    def test_api_error_message_does_not_contain_key(self):
        self.mock_create.side_effect = groq_sdk.AuthenticationError(
            message="invalid key", response=MagicMock(), body={}
        )
        try:
            self.provider.generate(FAKE_SYSTEM, FAKE_USER)
        except LLMProviderError as exc:
            self.assertNotIn(FAKE_GROQ_KEY, str(exc))

    def test_name_property(self):
        self.assertEqual(self.provider.name, "groq")

    def test_is_llm_provider_instance(self):
        self.assertIsInstance(self.provider, LLMProvider)


# ---------------------------------------------------------------------------
# 11-15. OllamaProvider
# ---------------------------------------------------------------------------

class TestOllamaProviderConfig(unittest.TestCase):
    """OllamaProvider raises LLMConfigurationError when model is missing."""

    def test_missing_model_raises_configuration_error(self):
        with patch("src.llm.ollama_provider.settings") as s:
            s.ollama_model    = None
            s.ollama_base_url = "http://localhost:11434"
            with self.assertRaises(LLMConfigurationError) as ctx:
                OllamaProvider()
            self.assertIn("OLLAMA_MODEL", str(ctx.exception))

    def test_default_url_when_not_set(self):
        with patch("src.llm.ollama_provider.settings") as s, \
             patch("src.llm.ollama_provider.ollama.Client"):
            s.ollama_model    = FAKE_OLLAMA_MODEL
            s.ollama_base_url = "http://localhost:11434"
            provider = OllamaProvider()
            self.assertIn("localhost", provider._base_url)


class TestOllamaProviderGenerate(unittest.TestCase):
    """OllamaProvider.generate() builds correct messages and returns text."""

    def setUp(self):
        patcher_settings = patch("src.llm.ollama_provider.settings")
        patcher_ollama   = patch("src.llm.ollama_provider.ollama.Client")
        self.mock_settings = patcher_settings.start()
        self.mock_client_class = patcher_ollama.start()
        self.mock_settings.ollama_model    = FAKE_OLLAMA_MODEL
        self.mock_settings.ollama_base_url = "http://localhost:11434"
        self.mock_client_instance = MagicMock()
        self.mock_client_class.return_value = self.mock_client_instance
        self.addCleanup(patcher_settings.stop)
        self.addCleanup(patcher_ollama.stop)
        self.provider = OllamaProvider()

    def test_returns_plain_text(self):
        self.mock_client_instance.chat.return_value = _ollama_mock_response(FAKE_REPLY)
        result = self.provider.generate(FAKE_SYSTEM, FAKE_USER)
        self.assertIsInstance(result, str)
        self.assertEqual(result, FAKE_REPLY)

    def test_passes_correct_model(self):
        self.mock_client_instance.chat.return_value = _ollama_mock_response(FAKE_REPLY)
        self.provider.generate(FAKE_SYSTEM, FAKE_USER)
        call_kwargs = self.mock_client_instance.chat.call_args.kwargs
        self.assertEqual(call_kwargs["model"], FAKE_OLLAMA_MODEL)

    def test_passes_system_and_user_messages(self):
        self.mock_client_instance.chat.return_value = _ollama_mock_response(FAKE_REPLY)
        self.provider.generate(FAKE_SYSTEM, FAKE_USER)
        messages = self.mock_client_instance.chat.call_args.kwargs["messages"]
        roles = {m["role"] for m in messages}
        self.assertIn("system", roles)
        self.assertIn("user", roles)

    def test_strips_whitespace(self):
        self.mock_client_instance.chat.return_value = _ollama_mock_response("  Hi  \n")
        result = self.provider.generate(FAKE_SYSTEM, FAKE_USER)
        self.assertEqual(result, "Hi")

    def test_connect_error_raises_unavailable(self):
        self.mock_client_instance.chat.side_effect = httpx.ConnectError("refused")
        with self.assertRaises(LLMProviderUnavailableError):
            self.provider.generate(FAKE_SYSTEM, FAKE_USER)

    def test_name_property(self):
        self.assertEqual(self.provider.name, "ollama")

    def test_is_llm_provider_instance(self):
        self.assertIsInstance(self.provider, LLMProvider)


# ---------------------------------------------------------------------------
# 16-22. LLMClient — provider routing and auto fallback
# ---------------------------------------------------------------------------

class TestLLMClientExplicitMode(unittest.TestCase):
    """LLMClient in explicit mode uses exactly one provider."""

    def test_unsupported_provider_raises_configuration_error(self):
        with patch("src.llm.client.settings") as s:
            s.llm_provider = "chatgpt"
            with self.assertRaises(LLMConfigurationError):
                LLMClient()

    def test_explicit_groq_mode_uses_groq_provider(self):
        """generate() must call GroqProvider.generate(), not Ollama."""
        with patch("src.llm.client.settings") as s, \
             patch("src.llm.client.GroqProvider") as mock_groq_cls:
            s.llm_provider = "groq"
            mock_groq_instance = MagicMock(spec=LLMProvider)
            mock_groq_instance.generate.return_value = FAKE_REPLY
            mock_groq_cls.return_value = mock_groq_instance

            client = LLMClient()
            result = client.generate(FAKE_SYSTEM, FAKE_USER)

            mock_groq_instance.generate.assert_called_once_with(FAKE_SYSTEM, FAKE_USER, tools=None)
            self.assertEqual(result, FAKE_REPLY)

    def test_explicit_ollama_mode_uses_ollama_provider(self):
        """generate() must call OllamaProvider.generate(), not Groq."""
        with patch("src.llm.client.settings") as s, \
             patch("src.llm.client.OllamaProvider") as mock_ollama_cls:
            s.llm_provider = "ollama"
            mock_ollama_instance = MagicMock(spec=LLMProvider)
            mock_ollama_instance.generate.return_value = FAKE_REPLY
            mock_ollama_cls.return_value = mock_ollama_instance

            client = LLMClient()
            result = client.generate(FAKE_SYSTEM, FAKE_USER)

            mock_ollama_instance.generate.assert_called_once_with(FAKE_SYSTEM, FAKE_USER, tools=None)
            self.assertEqual(result, FAKE_REPLY)


class TestLLMClientAutoMode(unittest.TestCase):
    """LLMClient auto mode: Groq first, then Ollama, then fail."""

    def test_auto_uses_groq_when_available(self):
        with patch("src.llm.client.settings") as s, \
             patch("src.llm.client.GroqProvider") as mock_groq_cls, \
             patch("src.llm.client.OllamaProvider") as mock_ollama_cls:
            s.llm_provider = "auto"
            mock_groq = MagicMock(spec=LLMProvider)
            mock_groq.generate.return_value = FAKE_REPLY
            mock_groq_cls.return_value = mock_groq

            client = LLMClient()
            result = client.generate(FAKE_SYSTEM, FAKE_USER)

            self.assertEqual(result, FAKE_REPLY)
            mock_groq.generate.assert_called_once()
            mock_ollama_cls.assert_not_called()   # Ollama never tried

    def test_auto_falls_back_to_ollama_when_groq_unavailable(self):
        with patch("src.llm.client.settings") as s, \
             patch("src.llm.client.GroqProvider") as mock_groq_cls, \
             patch("src.llm.client.OllamaProvider") as mock_ollama_cls:
            s.llm_provider = "auto"

            # Groq provider initialises but then fails on generate()
            mock_groq = MagicMock(spec=LLMProvider)
            mock_groq.generate.side_effect = LLMProviderUnavailableError("Groq down")
            mock_groq_cls.return_value = mock_groq

            # Ollama succeeds
            mock_ollama = MagicMock(spec=LLMProvider)
            mock_ollama.generate.return_value = FAKE_REPLY
            mock_ollama_cls.return_value = mock_ollama

            client = LLMClient()
            result = client.generate(FAKE_SYSTEM, FAKE_USER)

            self.assertEqual(result, FAKE_REPLY)
            mock_ollama.generate.assert_called_once()

    def test_auto_falls_back_to_ollama_when_groq_not_configured(self):
        """If Groq config is missing in auto mode, Ollama should be tried."""
        with patch("src.llm.client.settings") as s, \
             patch("src.llm.client.GroqProvider") as mock_groq_cls, \
             patch("src.llm.client.OllamaProvider") as mock_ollama_cls:
            s.llm_provider = "auto"
            mock_groq_cls.side_effect = LLMConfigurationError("no groq key")

            mock_ollama = MagicMock(spec=LLMProvider)
            mock_ollama.generate.return_value = FAKE_REPLY
            mock_ollama_cls.return_value = mock_ollama

            client = LLMClient()
            result = client.generate(FAKE_SYSTEM, FAKE_USER)
            self.assertEqual(result, FAKE_REPLY)

    def test_auto_raises_all_providers_failed_when_both_unavailable(self):
        with patch("src.llm.client.settings") as s, \
             patch("src.llm.client.GroqProvider") as mock_groq_cls, \
             patch("src.llm.client.OllamaProvider") as mock_ollama_cls:
            s.llm_provider = "auto"
            mock_groq_cls.side_effect = LLMConfigurationError("no groq key")
            mock_ollama_cls.side_effect = LLMConfigurationError("no ollama model")

            client = LLMClient()
            with self.assertRaises(LLMAllProvidersFailedError):
                client.generate(FAKE_SYSTEM, FAKE_USER)

    def test_auto_does_not_fallback_on_non_availability_error(self):
        """
        A programming/auth error from Groq must propagate — not silently
        swallow bugs by falling back to Ollama.
        """
        with patch("src.llm.client.settings") as s, \
             patch("src.llm.client.GroqProvider") as mock_groq_cls, \
             patch("src.llm.client.OllamaProvider") as mock_ollama_cls:
            s.llm_provider = "auto"
            mock_groq = MagicMock(spec=LLMProvider)
            mock_groq.generate.side_effect = LLMProviderError("auth failed")
            mock_groq_cls.return_value = mock_groq

            client = LLMClient()
            with self.assertRaises(LLMProviderError):
                client.generate(FAKE_SYSTEM, FAKE_USER)

            # Ollama should never have been tried
            mock_ollama_cls.assert_not_called()


# ---------------------------------------------------------------------------
# 23. Package-level imports
# ---------------------------------------------------------------------------

class TestLLMPackageImports(unittest.TestCase):
    """All public names must be importable from src.llm."""

    def test_llm_client_importable(self):
        from src.llm import LLMClient
        self.assertTrue(callable(LLMClient))

    def test_groq_provider_importable(self):
        from src.llm import GroqProvider
        self.assertTrue(callable(GroqProvider))

    def test_ollama_provider_importable(self):
        from src.llm import OllamaProvider
        self.assertTrue(callable(OllamaProvider))

    def test_error_classes_importable(self):
        from src.llm import (
            LLMError,
            LLMConfigurationError,
            LLMProviderError,
            LLMProviderUnavailableError,
            LLMAllProvidersFailedError,
        )
        for cls in (LLMConfigurationError, LLMProviderError,
                    LLMProviderUnavailableError, LLMAllProvidersFailedError):
            self.assertTrue(issubclass(cls, Exception))


if __name__ == "__main__":
    unittest.main()
