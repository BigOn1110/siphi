"""SIPHI model adapter — the ONE place that talks to an AI provider.

This is the single most important technical decision in the project.
Every call to an AI model goes through this module. Swapping providers
means changing three settings (provider name, model name, API key), not
rewriting workflows.

Providers, in order:
    1. Gemini API free tier (primary) — no card; main Flash models
       ~20 requests/day, Flash-Lite ~500/day (Dec 2026).
    2. OpenRouter :free models (fallback) — one key, many free models;
       50 requests/day until $10 of credits bought, then 1,000/day.
    3. Groq free tier (backup only) — drops to 100 requests/day on
       14 Dec 2026. Do not plan around it.
    4. Ollama local models (later) — no API limits, needs a machine
       with enough RAM. Not wired yet.

Rules:
    - No API key is ever written in this file. Keys come from the
      environment (.env on the server, never committed).
    - Never send a client's confidential information through a free-tier
      model. Google may use free-tier prompts and responses to improve
      its models.
    - If the primary provider fails, the adapter tries the fallback
      automatically and records which provider answered.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request


class ModelAdapterError(Exception):
    """Raised when no configured provider could answer."""


class OllamaNotReadyError(NotImplementedError):
    """Ollama is a later option. It is not wired yet."""


class ModelAdapter:
    """One interface, many providers. Configuration comes from the
    environment so the same code runs on any machine."""

    def __init__(self, config: dict | None = None):
        cfg = config or {}
        self.primary = cfg.get("primary", os.environ.get("SIPHI_PRIMARY_PROVIDER", "gemini"))
        self.fallback = cfg.get("fallback", os.environ.get("SIPHI_FALLBACK_PROVIDER", "openrouter"))
        self.gemini_key = cfg.get("gemini_key", os.environ.get("GEMINI_API_KEY", ""))
        self.gemini_model = cfg.get(
            "gemini_model", os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-lite")
        )
        self.openrouter_key = cfg.get("openrouter_key", os.environ.get("OPENROUTER_API_KEY", ""))
        self.openrouter_model = cfg.get(
            "openrouter_model", os.environ.get("OPENROUTER_MODEL", "openrouter/free")
        )
        self.ollama_host = cfg.get("ollama_host", os.environ.get("OLLAMA_HOST", "http://localhost:11434"))
        self.ollama_model = cfg.get("ollama_model", os.environ.get("OLLAMA_MODEL", ""))
        self.last_provider: str | None = None

    # -- public interface -------------------------------------------------

    def generate(self, prompt: str, *, purpose: str = "draft") -> str:
        """Generate text. Tries the primary provider, then the fallback.

        Returns the generated text. Sets self.last_provider to the name
        of the provider that answered, so the recorder can log the cost.
        Raises ModelAdapterError if no provider answers.
        """
        providers = [self.primary, self.fallback]
        errors = []
        for provider in providers:
            if not provider:
                continue
            try:
                text = self._request(provider, prompt, purpose=purpose)
            except Exception as exc:  # noqa: BLE001 — one provider's failure
                errors.append(f"{provider}: {exc}")  # must not kill the task
                continue
            self.last_provider = provider
            return text
        raise ModelAdapterError(
            "No AI provider answered. Tried: " + "; ".join(errors)
        )

    # -- one request method per provider ----------------------------------

    def _request(self, provider: str, prompt: str, *, purpose: str) -> str:
        """Dispatch to the provider. Tests patch this method to simulate
        a provider failing, so the fallback path is testable without
        spending real requests."""
        if provider == "gemini":
            return self._request_gemini(prompt)
        if provider == "openrouter":
            return self._request_openrouter(prompt)
        if provider == "groq":
            raise ModelAdapterError("Groq is backup only and is not wired in this skeleton.")
        if provider == "ollama":
            return self._request_ollama(prompt)
        raise ModelAdapterError(f"Unknown provider: {provider!r}")

    def _request_gemini(self, prompt: str) -> str:
        if not self.gemini_key:
            raise ModelAdapterError("Gemini: no API key configured (GEMINI_API_KEY).")
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.gemini_model}:generateContent?key={self.gemini_key}"
        )
        body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode()
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.load(resp)
        except urllib.error.HTTPError as exc:
            raise ModelAdapterError(f"Gemini HTTP {exc.code}: {exc.read()[:200]!r}") from exc
        try:
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError) as exc:
            raise ModelAdapterError(f"Gemini: unexpected response shape: {str(data)[:200]}") from exc

    def _request_openrouter(self, prompt: str) -> str:
        if not self.openrouter_key:
            raise ModelAdapterError("OpenRouter: no API key configured (OPENROUTER_API_KEY).")
        url = "https://openrouter.ai/api/v1/chat/completions"
        body = json.dumps(
            {"model": self.openrouter_model, "messages": [{"role": "user", "content": prompt}]}
        ).encode()
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.openrouter_key}",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.load(resp)
        except urllib.error.HTTPError as exc:
            raise ModelAdapterError(f"OpenRouter HTTP {exc.code}: {exc.read()[:200]!r}") from exc
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            raise ModelAdapterError(f"OpenRouter: unexpected response shape: {str(data)[:200]}") from exc

    def _request_ollama(self, prompt: str) -> str:
        # TODO: wire Ollama when a local model is needed (privacy request
        # from a customer). Needs a machine with enough RAM for the model.
        raise OllamaNotReadyError(
            "Ollama is not wired yet. Set SIPHI_PRIMARY_PROVIDER to gemini "
            "or openrouter until local models are added."
        )
