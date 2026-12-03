import io
import json
import unittest
import urllib.error

from agent.api_key_validator import validate_provider_key


class FakeResponse:
    def __init__(self, status, payload=b"{}"):
        self.status = status
        self._payload = payload

    def read(self, size=-1):
        return self._payload if size < 0 else self._payload[:size]

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False


def make_opener(status, payload=b"{}"):
    calls = []

    def opener(request, timeout=None):
        calls.append((request, timeout))
        return FakeResponse(status, payload)

    opener.calls = calls
    return opener


def make_error_opener(code, payload=b""):
    def opener(request, timeout=None):
        raise urllib.error.HTTPError(
            request.full_url, code, "error", {}, io.BytesIO(payload)
        )

    return opener


class APIKeyValidatorTests(unittest.TestCase):
    def test_openai_compatible_success_uses_provider_endpoint(self):
        opener = make_opener(200, b'{"choices": []}')
        outcome = validate_provider_key(
            "groq", "secret-key", "openai/gpt-oss-120b", opener=opener
        )

        self.assertEqual(outcome.kind, "ok")
        self.assertEqual(outcome.model, "openai/gpt-oss-120b")
        request, timeout = opener.calls[0]
        self.assertEqual(
            request.full_url,
            "https://api.groq.com/openai/v1/chat/completions",
        )
        self.assertEqual(request.get_header("Authorization"), "Bearer secret-key")
        self.assertEqual(json.loads(request.data)["model"], "openai/gpt-oss-120b")
        self.assertEqual(timeout, 10.0)

    def test_openai_uses_sdk_default_base_url(self):
        opener = make_opener(200)
        validate_provider_key("openai", "secret-key", "gpt-4o", opener=opener)

        self.assertEqual(
            opener.calls[0][0].full_url,
            "https://api.openai.com/v1/chat/completions",
        )

    def test_unauthorized_maps_to_invalid_key(self):
        outcome = validate_provider_key(
            "groq",
            "bad-key",
            "model",
            opener=make_error_opener(401, b'{}'),
        )

        self.assertEqual(outcome.kind, "invalid_key")

    def test_requests_send_app_user_agent_not_python_urllib(self):
        opener = make_opener(200)
        validate_provider_key("groq", "secret-key", "model", opener=opener)

        request, _ = opener.calls[0]
        user_agent = request.get_header("User-agent") or ""
        self.assertIn("Ari-VoiceCommand", user_agent)
        self.assertNotIn("Python-urllib", user_agent)
        self.assertEqual(request.get_header("Accept"), "application/json")

    def test_cloudflare_bot_block_is_not_reported_as_invalid_key(self):
        # Groq은 기본 urllib User-Agent를 403 "error code: 1010"으로 막는다.
        outcome = validate_provider_key(
            "groq",
            "valid-key",
            "openai/gpt-oss-120b",
            opener=make_error_opener(403, b"error code: 1010\n"),
        )

        self.assertEqual(outcome.kind, "http_error")
        self.assertIn("1010", outcome.detail)

    def test_forbidden_with_invalid_key_message_maps_to_invalid_key(self):
        payload = b'{"error": {"message": "Invalid API key"}}'
        outcome = validate_provider_key(
            "groq", "bad-key", "model", opener=make_error_opener(403, payload)
        )

        self.assertEqual(outcome.kind, "invalid_key")

    def test_forbidden_without_auth_hint_is_not_invalid_key(self):
        outcome = validate_provider_key(
            "groq", "key", "model", opener=make_error_opener(403, b"")
        )

        self.assertEqual(outcome.kind, "http_error")

    def test_missing_model_maps_to_model_not_found(self):
        payload = b'{"error": {"message": "The model does not exist"}}'
        outcome = validate_provider_key(
            "groq", "key", "retired-model", opener=make_error_opener(404, payload)
        )

        self.assertEqual(outcome.kind, "model_not_found")
        self.assertIn("does not exist", outcome.detail)

    def test_gemini_400_invalid_key_message_maps_to_invalid_key(self):
        payload = b'{"error": {"message": "API key not valid. Please pass a valid API key."}}'
        outcome = validate_provider_key(
            "gemini", "bad-key", "gemini-2.5-flash", opener=make_error_opener(400, payload)
        )

        self.assertEqual(outcome.kind, "invalid_key")

    def test_anthropic_uses_messages_api(self):
        opener = make_opener(200)
        validate_provider_key(
            "anthropic", "secret-key", "claude-sonnet-4-20250514", opener=opener
        )

        request, _ = opener.calls[0]
        self.assertEqual(request.full_url, "https://api.anthropic.com/v1/messages")
        self.assertEqual(request.get_header("X-api-key"), "secret-key")
        self.assertEqual(request.get_header("Anthropic-version"), "2023-06-01")
        self.assertEqual(json.loads(request.data)["max_tokens"], 1)

    def test_custom_provider_uses_given_base_url(self):
        opener = make_opener(200)
        validate_provider_key(
            "custom_0123456789abcdef0123456789abcdef",
            "secret-key",
            "test-model",
            base_url="https://llm.example.test/v1",
            custom=True,
            opener=opener,
        )

        self.assertEqual(
            opener.calls[0][0].full_url,
            "https://llm.example.test/v1/chat/completions",
        )

    def test_network_failure_is_reported_without_raising(self):
        def opener(request, timeout=None):
            raise urllib.error.URLError("connection refused")

        outcome = validate_provider_key(
            "ollama", "ollama", "llama3.2", opener=opener
        )

        self.assertEqual(outcome.kind, "network_error")

    def test_empty_model_is_rejected_before_any_request(self):
        outcome = validate_provider_key("groq", "key", "  ")

        self.assertEqual(outcome.kind, "missing_model")


if __name__ == "__main__":
    unittest.main()
