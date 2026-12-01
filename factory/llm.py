"""Tiny provider-agnostic LLM client (standard library only).

Environment variables:
  LLM_API_KEY    your key (keep it out of git)
  LLM_PROVIDER   "gemini" (default), "anthropic", or an OpenAI-style provider:
                 "openrouter", "xai", "groq", "openai"
  LLM_MODEL      model id (required for OpenAI-style providers)
  LLM_BASE_URL   optional override for an OpenAI-style endpoint
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

DEFAULT_MODELS = {"gemini": "gemini-3.8-flash", "anthropic": "claude-sonnet-5-5"}
OPENAI_STYLE = {
    "openrouter": "https://openrouter.ai/api/v1",
    "xai": "https://api.x.ai/v1",
    "groq": "https://api.groq.com/openai/v1",
    "openai": "https://api.openai.com/v1",
}


class LLMError(RuntimeError):
    """Problem talking to the model (bad key, quota, network)."""


def _post(url, headers, body, timeout=300):
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", **headers})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            text = e.read().decode(errors="replace")[:400]
            if e.code in (429, 500, 502, 503, 529) and attempt < 5:
                wait = min(60, 5 * 2 ** attempt)
                print(f"  model busy (HTTP {e.code}), retrying in {wait}s", file=sys.stderr)
                time.sleep(wait)
                continue
            raise LLMError(f"HTTP {e.code} from model API: {text}") from None
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < 5:
                time.sleep(5)
                continue
            raise LLMError(f"network error: {e}") from None


def complete(system, user, as_json=False):
    key = os.environ.get("LLM_API_KEY")
    if not key:
        raise LLMError("LLM_API_KEY is not set")
    provider = os.environ.get("LLM_PROVIDER", "gemini").lower()
    model = os.environ.get("LLM_MODEL", DEFAULT_MODELS.get(provider, ""))
    if provider == "gemini":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        out = _post(url, {"x-goog-api-key": key}, {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": ({"responseMimeType": "application/json"} if as_json else {}),
        })
        try:
            return "".join(p.get("text", "") for p in out["candidates"][0]["content"]["parts"])
        except (KeyError, IndexError):
            raise LLMError(f"unexpected Gemini response: {str(out)[:300]}") from None
    if provider == "anthropic":
        out = _post("https://api.anthropic.com/v1/messages",
                    {"x-api-key": key, "anthropic-version": "2023-06-01"},
                    {"model": model, "max_tokens": 16000, "system": system,
                     "messages": [{"role": "user", "content": user}]})
        try:
            return "".join(b.get("text", "") for b in out["content"])
        except (KeyError, TypeError):
            raise LLMError(f"unexpected Anthropic response: {str(out)[:300]}") from None
    base = os.environ.get("LLM_BASE_URL") or OPENAI_STYLE.get(provider)
    if base:
        if not model:
            raise LLMError("set LLM_MODEL for this provider (for OpenRouter, pick an id ending in ':free')")
        out = _post(base.rstrip("/") + "/chat/completions",
                    {"Authorization": f"Bearer {key}"},
                    {"model": model,
                     "messages": [{"role": "system", "content": system},
                                  {"role": "user", "content": user}]})
        if isinstance(out, dict) and out.get("error"):
            raise LLMError(f"model API error: {str(out['error'])[:300]}")
        try:
            text = out["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise LLMError(f"unexpected response: {str(out)[:300]}") from None
        if not text:
            raise LLMError("the model returned an empty reply")
        return text
    raise LLMError(f"unknown LLM_PROVIDER {provider!r}")


def extract_json(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("model reply contains no JSON object")
    return json.loads(text[start:end + 1])


def json_call(system, user):
    return extract_json(complete(system, user, as_json=True))
