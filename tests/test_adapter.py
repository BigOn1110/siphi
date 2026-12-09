"""Tests for siphi-core/model_adapter.py.

What each test must prove:
    - The adapter works with the fallback provider when the primary fails.
    - The adapter raises a clear error when no provider answers.
    - The adapter never needs a real API key to be constructed, and it
      refuses to call a provider that has no key configured.

No test in this file touches the network. Provider calls are simulated
by patching the adapter's single _request method.

Run: python3 -m unittest discover -s tests -v
"""

import os
import sys
import unittest

CORE_DIR = os.path.join(os.path.dirname(__file__), "..", "siphi-core")
sys.path.insert(0, os.path.abspath(CORE_DIR))

from model_adapter import ModelAdapter, ModelAdapterError  # noqa: E402


class FlakyAdapter(ModelAdapter):
    """Simulates the primary provider failing and the fallback answering."""

    def _request(self, provider, prompt, *, purpose="draft"):
        if provider == "gemini":
            raise ModelAdapterError("Gemini down (simulated)")
        return "fallback answer"


class DeadAdapter(ModelAdapter):
    """Simulates every provider failing."""

    def _request(self, provider, prompt, *, purpose="draft"):
        raise ModelAdapterError(f"{provider} down (simulated)")


class TestAdapter(unittest.TestCase):
    def _empty_config(self):
        return {
            "primary": "gemini",
            "fallback": "openrouter",
            "gemini_key": "",
            "openrouter_key": "",
        }

    def test_works_with_fallback_when_primary_fails(self):
        """The whole point of the adapter: one provider fails, the other
        answers, and the caller can see which one answered."""
        adapter = FlakyAdapter(self._empty_config())
        text = adapter.generate("Hello")
        self.assertEqual(text, "fallback answer")
        self.assertEqual(adapter.last_provider, "openrouter")

    def test_raises_when_no_provider_answers(self):
        adapter = DeadAdapter(self._empty_config())
        with self.assertRaises(ModelAdapterError):
            adapter.generate("Hello")

    def test_refuses_provider_with_no_key(self):
        """Calling the real Gemini path with no key must fail with a clear
        message — never with a crash or a silent empty answer."""
        adapter = ModelAdapter(self._empty_config())
        with self.assertRaises(ModelAdapterError) as ctx:
            adapter.generate("Hello")
        self.assertIn("No AI provider answered", str(ctx.exception))

    def test_unknown_provider_is_an_error(self):
        adapter = ModelAdapter({**self._empty_config(), "primary": "mystery", "fallback": ""})
        with self.assertRaises(ModelAdapterError):
            adapter.generate("Hello")


if __name__ == "__main__":
    unittest.main()
