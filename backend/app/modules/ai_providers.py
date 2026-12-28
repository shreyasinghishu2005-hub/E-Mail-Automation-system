from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import get_settings


@dataclass
class LLMTextResult:
    text: str
    provider: str
    model: str
    used_fallback: bool = False


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract a JSON object from raw model output, tolerating markdown fences."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_start = cleaned.find("{")
        brace_end = cleaned.rfind("}")
        if brace_start != -1 and brace_end != -1 and brace_end > brace_start:
            cleaned = cleaned[brace_start : brace_end + 1]
    return json.loads(cleaned)


def call_gemini(
    *,
    prompt: str,
    system_prompt: str,
    api_key: str,
    model: str,
    json_mode: bool = False,
    timeout: float = 30.0,
) -> str:
    """Invoke Google Gemini generateContent REST API."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    generation_config: dict[str, Any] = {"temperature": 0.35 if not json_mode else 0.1}
    if json_mode:
        generation_config["responseMimeType"] = "application/json"

    payload: dict[str, Any] = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": generation_config,
    }

    with httpx.Client(timeout=timeout) as client:
        response = client.post(url, params={"key": api_key}, json=payload)
        response.raise_for_status()
        data = response.json()

    candidates = data.get("candidates") or []
    if not candidates:
        raise ValueError("Gemini returned no candidates.")
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(part.get("text", "") for part in parts).strip()
    if not text:
        raise ValueError("Gemini returned empty response text.")
    return text


def call_openai(
    *,
    prompt: str,
    system_prompt: str,
    api_key: str,
    model: str,
    json_mode: bool = False,
    timeout: float = 30.0,
) -> str:
    """Invoke OpenAI Chat Completions REST API."""
    url = "https://api.openai.com/v1/chat/completions"
    payload: dict[str, Any] = {
        "model": model,
        "temperature": 0.35 if not json_mode else 0.1,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    with httpx.Client(timeout=timeout) as client:
        response = client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()

    choices = data.get("choices") or []
    if not choices:
        raise ValueError("OpenAI returned no choices.")
    text = (choices[0].get("message", {}).get("content") or "").strip()
    if not text:
        raise ValueError("OpenAI returned empty content.")
    return text


def invoke_configured_llm(
    *,
    prompt: str,
    system_prompt: str,
    preferred_provider: str | None = None,
    gemini_model: str | None = None,
    openai_model: str | None = None,
    json_mode: bool = False,
) -> LLMTextResult | None:
    """
    Call the preferred configured AI provider (Gemini or OpenAI).
    Returns None if no usable API key is configured or provider calls fail,
    allowing deterministic fallbacks to keep the pipeline running safely.
    """
    settings = get_settings()
    provider = (preferred_provider or settings.default_ai_provider or "gemini").lower()
    g_model = gemini_model or settings.gemini_model
    o_model = openai_model or settings.openai_model

    attempts: list[str] = [provider]
    other = "openai" if provider == "gemini" else "gemini"
    attempts.append(other)

    for candidate in attempts:
        if candidate == "gemini" and settings.gemini_api_key:
            try:
                text = call_gemini(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    api_key=settings.gemini_api_key,
                    model=g_model,
                    json_mode=json_mode,
                )
                return LLMTextResult(text=text, provider="gemini", model=g_model, used_fallback=False)
            except Exception:
                continue
        if candidate == "openai" and settings.openai_api_key:
            try:
                text = call_openai(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    api_key=settings.openai_api_key,
                    model=o_model,
                    json_mode=json_mode,
                )
                return LLMTextResult(text=text, provider="openai", model=o_model, used_fallback=False)
            except Exception:
                continue

    return None
