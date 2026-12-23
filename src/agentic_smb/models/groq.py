"""Groq adapter (free-tier, OpenAI-compatible).

Present and type-correct, but NOT exercised in Milestone 1 — the whole slice
runs on FakeModel. Wiring this live (setting SMB_OPS_MODEL=groq) is a later
milestone. It implements the same ModelAdapter protocol, so no node code
changes when we switch.

Endpoint: https://api.groq.com/openai/v1/chat/completions
Model:    llama-3.3-70b-versatile (default)
"""
from __future__ import annotations

import json
import os

import httpx
from pydantic import ValidationError

from .base import IntentResult

_GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
_DEFAULT_MODEL = "llama-3.3-70b-versatile"
_TIMEOUT_S = 30.0


class GroqModel:
    """ModelAdapter backed by Groq's OpenAI-compatible API."""

    name = "groq"

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = api_key or os.environ.get("GROQ_API_KEY", "")
        self.model = model or os.environ.get("GROQ_MODEL", _DEFAULT_MODEL)
        if not self.api_key:
            raise RuntimeError(
                "GROQ_API_KEY is not set. Milestone 1 runs on FakeModel; set the key "
                "and SMB_OPS_MODEL=groq only when wiring the live demo."
            )

    def _chat(self, messages: list[dict], *, json_mode: bool = False) -> str:
        payload: dict = {"model": self.model, "messages": messages, "temperature": 0}
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        resp = httpx.post(
            _GROQ_URL,
            headers={"Authorization": f"Bearer {self.api_key}"},
            json=payload,
            timeout=_TIMEOUT_S,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def classify_intent(self, request: str, supported_intents: list[str]) -> IntentResult:
        system = (
            "You classify a customer message into exactly one intent. "
            f"Allowed intents: {supported_intents}. If none fit or the message is "
            "ambiguous, use intent='ambiguous' and set needs_clarification=true with a "
            "short clarification question. Respond ONLY as JSON with keys "
            "intent, needs_clarification, clarification."
        )
        raw = self._chat(
            [{"role": "system", "content": system}, {"role": "user", "content": request}],
            json_mode=True,
        )
        try:
            return IntentResult.model_validate_json(raw)
        except (ValidationError, json.JSONDecodeError):
            # Bounded, safe fallback: never crash on malformed model output.
            return IntentResult(
                intent="ambiguous",
                needs_clarification=True,
                clarification="Could you rephrase your request?",
            )

    def compose_response(self, request: str, evidence: list[str]) -> str:
        if not evidence:
            return (
                "I couldn't find information to answer that confidently. "
                "A team member will follow up."
            )
        system = (
            "Answer the customer using ONLY the evidence provided. Do not invent facts. "
            "If the evidence is insufficient, say so. Keep it concise and professional."
        )
        context = "Evidence:\n" + "\n".join(f"- {e}" for e in evidence)
        return self._chat(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": f"{context}\n\nCustomer: {request}"},
            ]
        )
