from __future__ import annotations

import json
import os
import re
import time
from typing import Any

import httpx


class LLMError(RuntimeError):
    pass


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start : end + 1])
        raise


class OpenAICompatibleClient:
    def __init__(self) -> None:
        base_url = os.environ.get("LLM_BASE_URL", "").rstrip("/")
        api_key = os.environ.get("LLM_API_KEY", "")
        model = os.environ.get("LLM_MODEL", "")
        if not base_url or not api_key or not model:
            raise LLMError("Set LLM_BASE_URL, LLM_API_KEY and LLM_MODEL in .env")
        self.url = f"{base_url}/chat/completions"
        self.api_key = api_key
        self.model = model
        self.timeout = float(os.environ.get("LLM_TIMEOUT_SECONDS", "180"))
        self.max_retries = int(os.environ.get("LLM_MAX_RETRIES", "3"))

    def complete_json(self, system: str, user: str) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "response_format": {"type": "json_object"},
        }
        last_error: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                with httpx.Client(timeout=self.timeout) as client:
                    response = client.post(self.url, headers=headers, json=payload)
                    # Some compatible providers do not accept response_format.
                    if response.status_code == 400 and "response_format" in response.text:
                        payload.pop("response_format", None)
                        response = client.post(self.url, headers=headers, json=payload)
                    response.raise_for_status()
                    body = response.json()
                    content = body["choices"][0]["message"]["content"]
                    return _extract_json(content)
            except Exception as exc:  # noqa: BLE001 - preserve provider detail
                last_error = exc
                if attempt + 1 < self.max_retries:
                    time.sleep(2**attempt)
        raise LLMError(f"LLM request failed after {self.max_retries} attempts: {last_error}")
