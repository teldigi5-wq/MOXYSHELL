"""Text-only chat for explicitly selected OpenAI-compatible endpoints."""

import ipaddress
import json
import os
from dataclasses import dataclass
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import (
    HTTPRedirectHandler, ProxyHandler, Request, build_opener,
)

DEFAULT_BASE_URL = "http://127.0.0.1:11434/v1"
MAX_RESPONSE_BYTES = 1_048_576
MAX_PROMPT_CHARS = 32_768
MAX_MODEL_CHARS = 256
MAX_CONTEXT_CHARS = 32_768
MAX_HISTORY_TURNS = 16
MAX_MODELS = 1000
DEFAULT_MAX_TOKENS = 2048
MAX_OUTPUT_TOKENS = 8192


@dataclass(frozen=True)
class ChatResult:
    text: str
    truncated: bool = False


class AIError(ValueError):
    """Safe, user-facing gateway failure."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward prompt or credentials to a redirected destination.
        return None


def endpoint_url(base_url, *, resource="chat/completions"):
    if not isinstance(base_url, str) or any(
        ord(char) <= 32 or ord(char) == 127 for char in base_url
    ):
        raise AIError("Invalid AI endpoint URL")
    try:
        parts = urlsplit(base_url)
        host = parts.hostname
        _ = parts.port
    except ValueError as error:
        raise AIError("Invalid AI endpoint URL") from error
    if (
        parts.scheme not in ("http", "https") or not host
        or parts.username is not None or parts.password is not None
        or parts.query or parts.fragment or "\\" in base_url
    ):
        raise AIError("Use an HTTP(S) base URL without credentials, query, or fragment")
    if parts.scheme == "http":
        try:
            loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = host.lower() == "localhost"
        if not loopback:
            raise AIError("Remote AI endpoints require HTTPS")
    if resource not in ("chat/completions", "models"):
        raise AIError("Unsupported AI endpoint resource")
    return base_url.rstrip("/") + "/" + resource


def terminal_text(value):
    # Model output is not a trusted terminal control stream.
    return "".join(
        char for char in value
        if char in "\n\t" or (ord(char) >= 32 and not 127 <= ord(char) <= 159
                              and not 0xD800 <= ord(char) <= 0xDFFF)
    )


def _valid_model(model):
    return (
        isinstance(model, str) and 0 < len(model) <= MAX_MODEL_CHARS
        and model == model.strip() and model.isprintable()
    )


def _request_json(base_url, resource, *, api_key_env=None, timeout=30, body=None):
    if not isinstance(timeout, (int, float)) or not 1 <= timeout <= 120:
        raise AIError("AI timeout must be between 1 and 120 seconds")
    url = endpoint_url(base_url, resource=resource)
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if api_key_env:
        try:
            key = os.environ.get(api_key_env)
        except (ValueError, TypeError):
            raise AIError("Invalid API key environment variable name") from None
        if not key or not key.isascii() or any(ord(c) < 33 or ord(c) > 126 for c in key):
            raise AIError("Requested API key is missing or invalid")
        headers["Authorization"] = "Bearer " + key
    data = None if body is None else json.dumps(
        body, ensure_ascii=True
    ).encode("utf-8")
    request = Request(url, data=data, headers=headers,
                      method="GET" if body is None else "POST")
    opener = build_opener(ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            data = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as error:
        error.close()
        raise AIError(f"AI endpoint returned HTTP {error.code}") from None
    except (URLError, OSError, ValueError, HTTPException):
        raise AIError("Could not connect to the AI endpoint or read its response") from None
    if len(data) > MAX_RESPONSE_BYTES:
        raise AIError("AI response exceeded the size limit")
    try:
        return json.loads(data)
    except (ValueError, RecursionError):
        raise AIError("AI endpoint returned an unsupported response") from None


def list_models(*, base_url=DEFAULT_BASE_URL, api_key_env=None, timeout=30):
    """List IDs advertised by the selected compatible endpoint; no prompt is sent."""
    result = _request_json(base_url, "models", api_key_env=api_key_env, timeout=timeout)
    if not isinstance(result, dict) or not isinstance(result.get("data"), list):
        raise AIError("AI endpoint returned an unsupported model list")
    entries = result["data"]
    if len(entries) > MAX_MODELS:
        raise AIError("AI model list exceeded the entry limit")
    names = set()
    for entry in entries:
        if not isinstance(entry, dict) or not _valid_model(entry.get("id")):
            raise AIError("AI endpoint returned an invalid model ID")
        names.add(entry["id"])
    return tuple(sorted(names))


def validate_chat_options(model, base_url, timeout, max_tokens):
    if not _valid_model(model):
        raise AIError("Provide a valid model name")
    if type(max_tokens) is not int or not 1 <= max_tokens <= MAX_OUTPUT_TOKENS:
        raise AIError(f"AI output token limit must be between 1 and {MAX_OUTPUT_TOKENS}")
    if not isinstance(timeout, (int, float)) or not 1 <= timeout <= 120:
        raise AIError("AI timeout must be between 1 and 120 seconds")
    endpoint_url(base_url)


def validate_messages(messages):
    if (not isinstance(messages, (list, tuple)) or not messages
            or len(messages) > 2 * MAX_HISTORY_TURNS + 1 or len(messages) % 2 != 1):
        raise AIError("Invalid AI conversation message count")
    total = 0
    for index, message in enumerate(messages):
        role = "user" if index % 2 == 0 else "assistant"
        if (not isinstance(message, dict) or set(message) != {"role", "content"}
                or message["role"] != role or not isinstance(message["content"], str)
                or not message["content"].strip()):
            raise AIError("Invalid AI conversation message")
        total += len(message["content"])
        if total > MAX_CONTEXT_CHARS:
            raise AIError("AI conversation exceeded the character limit")


def conversation_response(model, messages, *, base_url=DEFAULT_BASE_URL, api_key_env=None,
                          timeout=30, max_tokens=DEFAULT_MAX_TOKENS):
    validate_chat_options(model, base_url, timeout, max_tokens)
    validate_messages(messages)
    result = _request_json(
        base_url, "chat/completions", api_key_env=api_key_env, timeout=timeout,
        body={
            "model": model,
            "messages": list(messages),
            "stream": False,
            "max_tokens": max_tokens,
        },
    )
    try:
        choice = result["choices"][0]
        message = choice["message"]["content"]
        truncated = choice.get("finish_reason") == "length"
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise AIError("AI endpoint returned an unsupported response") from None
    if not isinstance(message, str):
        if message is None and truncated:
            return ChatResult("", True)
        raise AIError("AI endpoint did not return text")
    return ChatResult(terminal_text(message), truncated)


def chat_response(model, prompt, *, base_url=DEFAULT_BASE_URL, api_key_env=None,
                  timeout=30, max_tokens=DEFAULT_MAX_TOKENS):
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > MAX_PROMPT_CHARS:
        raise AIError(f"Provide a prompt of 1–{MAX_PROMPT_CHARS} characters")
    return conversation_response(
        model, [{"role": "user", "content": prompt}],
        base_url=base_url, api_key_env=api_key_env, timeout=timeout, max_tokens=max_tokens,
    )


def chat(model, prompt, *, base_url=DEFAULT_BASE_URL, api_key_env=None,
         timeout=30, max_tokens=DEFAULT_MAX_TOKENS):
    """Compatibility wrapper for callers that only need the response text."""
    return chat_response(
        model, prompt, base_url=base_url, api_key_env=api_key_env,
        timeout=timeout, max_tokens=max_tokens,
    ).text
