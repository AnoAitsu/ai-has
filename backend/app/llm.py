"""LLM abstraction layer for AI-HAS.

Supports both:
1. Ollama (default local, 100% free & offline, e.g. llama3.2)
2. Google Gemini (cloud free tier fallback)

Selected via environment variable `LLM_PROVIDER`:
  LLM_PROVIDER=ollama   (default)
  LLM_PROVIDER=gemini

Public API
----------
generate_text(system_prompt, user_prompt, temperature=0.2) -> str
generate_json(system_prompt, user_prompt) -> dict
generate_with_tools(system_prompt, messages, tools) -> dict
    Returns {"text": str, "tool_calls": [{"name": str, "args": dict}]}
"""
import hashlib
import json
import logging
import os
import time
import urllib.request
import urllib.error

log = logging.getLogger("aihas.llm")

# ------------------------------------------------------------------ cache
_cache: dict[str, str] = {}
_CACHE_MAX = 256


def _cache_key(*parts: str) -> str:
    return hashlib.sha256("\x00".join(parts).encode()).hexdigest()


def _cache_get(key: str):
    return _cache.get(key)


def _cache_put(key: str, value: str):
    if len(_cache) >= _CACHE_MAX:
        _cache.pop(next(iter(_cache)))
    _cache[key] = value


# ------------------------------------------------------------------ provider config
def _provider() -> str:
    return os.getenv("LLM_PROVIDER", "ollama").lower().strip()


def _timeout() -> float:
    return float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))


class LLMUnavailable(Exception):
    """The LLM call failed after retries."""


def _is_transient(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(tok in msg for tok in ("429", "500", "502", "503", "504", "rate", "resource_exhausted", "timed out", "timeout"))


def _with_retry(fn, retries: int = 2):
    delay = 0.5
    last_exc = None
    for attempt in range(retries + 1):
        try:
            return fn()
        except LLMUnavailable:
            raise
        except Exception as exc:
            last_exc = exc
            if attempt < retries and _is_transient(exc):
                log.warning("Transient LLM error (attempt %d/%d): %s", attempt + 1, retries + 1, exc)
                time.sleep(delay)
                delay *= 2
                continue
            raise LLMUnavailable(f"LLM call failed: {exc}") from exc
    raise LLMUnavailable(f"LLM call failed: {last_exc}")


# ------------------------------------------------------------------ Ollama driver
def _ollama_url() -> str:
    base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    return f"{base}/api/chat"


def _ollama_model() -> str:
    return os.getenv("OLLAMA_MODEL", "llama3.2")


def _call_ollama(payload: dict) -> dict:
    url = _ollama_url()
    data_bytes = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data_bytes,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=_timeout()) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body)
    except urllib.error.URLError as exc:
        raise LLMUnavailable(f"Cannot connect to Ollama at {url}. Is Ollama running? ({exc})") from exc
    except Exception as exc:
        raise LLMUnavailable(f"Ollama call failed: {exc}") from exc


# ------------------------------------------------------------------ Gemini driver
_gemini_client = None


def _get_gemini_client():
    global _gemini_client
    if _gemini_client is None:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise LLMUnavailable(
                "GEMINI_API_KEY is not set. "
                "Get a free key at https://aistudio.google.com and add it to .env"
            )
        from google import genai
        _gemini_client = genai.Client(api_key=api_key)
    return _gemini_client


def _gemini_model_name() -> str:
    return os.getenv("GEMINI_MODEL", "gemini-2.0-flash-lite")


# ------------------------------------------------------------------ role conversion
def _convert_role(role: str) -> str:
    return "model" if role == "assistant" else role


def _to_gemini_contents(messages: list) -> list:
    from google.genai import types
    return [
        types.Content(
            role=_convert_role(m["role"]),
            parts=[types.Part(text=m["content"])],
        )
        for m in messages
    ]


# ------------------------------------------------------------------ public API
def generate_text(system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
    """Generate plain text with in-memory caching."""
    provider = _provider()
    model = _ollama_model() if provider == "ollama" else _gemini_model_name()
    key = _cache_key("text", provider, model, str(temperature), system_prompt, user_prompt)
    cached = _cache_get(key)
    if cached is not None:
        return cached

    if provider == "ollama":
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "stream": False,
            "options": {"temperature": temperature}
        }
        res = _with_retry(lambda: _call_ollama(payload))
        out = (res.get("message") or {}).get("content", "").strip()
        _cache_put(key, out)
        return out

    # Gemini fallback
    from google.genai import types
    client = _get_gemini_client()
    resp = _with_retry(lambda: client.models.generate_content(
        model=model,
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=temperature,
            http_options=types.HttpOptions(timeout=int(_timeout() * 1000)),
        ),
    ))
    result = resp.text or ""
    _cache_put(key, result)
    return result


def generate_json(system_prompt: str, user_prompt: str) -> dict:
    """Generate structured JSON output."""
    if _provider() == "ollama":
        payload = {
            "model": _ollama_model(),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "format": "json",
            "stream": False,
            "options": {"temperature": 0.0}
        }
        res = _with_retry(lambda: _call_ollama(payload))
        content = (res.get("message") or {}).get("content", "{}").strip()
        try:
            return json.loads(content)
        except Exception:
            return {}

    # Gemini fallback
    from google.genai import types
    client = _get_gemini_client()
    resp = _with_retry(lambda: client.models.generate_content(
        model=_gemini_model_name(),
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0,
            response_mime_type="application/json",
            http_options=types.HttpOptions(timeout=int(_timeout() * 1000)),
        ),
    ))
    raw = resp.text or "{}"
    try:
        return json.loads(raw)
    except Exception:
        return {}


def _gemini_schema_type(types_mod, json_type: str):
    return {
        "string": types_mod.Type.STRING,
        "integer": types_mod.Type.INTEGER,
        "number": types_mod.Type.NUMBER,
        "boolean": types_mod.Type.BOOLEAN,
    }.get((json_type or "string").lower(), types_mod.Type.STRING)


def generate_with_tools(system_prompt: str, messages: list, tools: list) -> dict:
    """Generate with function calling.

    Returns: {"text": str, "tool_calls": [{"name": str, "args": dict}]}
    """
    if _provider() == "ollama":
        formatted_messages = [{"role": "system", "content": system_prompt}]
        for m in messages:
            role = "user" if m.get("role") == "user" else "assistant"
            formatted_messages.append({"role": role, "content": m.get("content", "")})

        payload = {
            "model": _ollama_model(),
            "messages": formatted_messages,
            "tools": tools,
            "stream": False,
            "options": {"temperature": 0.0}
        }
        res = _with_retry(lambda: _call_ollama(payload))
        msg = res.get("message") or {}
        text = msg.get("content", "")
        raw_tool_calls = msg.get("tool_calls") or []

        tool_calls = []
        for tc in raw_tool_calls:
            fn = tc.get("function") or {}
            name = fn.get("name")
            args = fn.get("arguments", {})
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except Exception:
                    args = {}
            if name:
                tool_calls.append({"name": name, "args": args})

        return {"text": text.strip(), "tool_calls": tool_calls}

    # Gemini fallback
    from google.genai import types
    gemini_tools = []
    for t in tools:
        fn = t["function"]
        params = fn.get("parameters", {})
        gemini_tools.append(
            types.Tool(function_declarations=[
                types.FunctionDeclaration(
                    name=fn["name"],
                    description=fn.get("description", ""),
                    parameters=types.Schema(
                        type=types.Type.OBJECT,
                        properties={
                            k: types.Schema(
                                type=_gemini_schema_type(types, v.get("type", "string")),
                                description=v.get("description", ""),
                                enum=v.get("enum"),
                            )
                            for k, v in params.get("properties", {}).items()
                        },
                        required=params.get("required", []),
                    ),
                )
            ])
        )

    contents = _to_gemini_contents(messages)
    client = _get_gemini_client()
    resp = _with_retry(lambda: client.models.generate_content(
        model=_gemini_model_name(),
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0,
            tools=gemini_tools,
            http_options=types.HttpOptions(timeout=int(_timeout() * 1000)),
        ),
    ))

    tool_calls = []
    text_parts = []
    for candidate in (resp.candidates or []):
        for part in (candidate.content.parts if candidate.content else []):
            if part.function_call:
                tool_calls.append({
                    "name": part.function_call.name,
                    "args": dict(part.function_call.args or {}),
                })
            elif part.text:
                text_parts.append(part.text)

    return {"text": " ".join(text_parts).strip(), "tool_calls": tool_calls}
