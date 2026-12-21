"""Text-only chat for explicitly selected OpenAI-compatible endpoints."""

import ipaddress
import json
import os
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


class AIError(ValueError):
    """Safe, user-facing gateway failure."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward prompt or credentials to a redirected destination.
        return None


def endpoint_url(base_url):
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
    return base_url.rstrip("/") + "/chat/completions"


def terminal_text(value):
    # Model output is not a trusted terminal control stream.
    return "".join(
        char for char in value
        if char in "\n\t" or (ord(char) >= 32 and not 127 <= ord(char) <= 159
                              and not 0xD800 <= ord(char) <= 0xDFFF)
    )


def chat(model, prompt, *, base_url=DEFAULT_BASE_URL, api_key_env=None, timeout=30):
    if not isinstance(model, str) or not model.strip() or len(model) > MAX_MODEL_CHARS:
        raise AIError("Provide a valid model name")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > MAX_PROMPT_CHARS:
        raise AIError(f"Provide a prompt of 1–{MAX_PROMPT_CHARS} characters")
    if not isinstance(timeout, (int, float)) or not 1 <= timeout <= 120:
        raise AIError("AI timeout must be between 1 and 120 seconds")
    url = endpoint_url(base_url)
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if api_key_env:
        try:
            key = os.environ.get(api_key_env)
        except (ValueError, TypeError):
            raise AIError("Invalid API key environment variable name") from None
        if not key or not key.isascii() or any(ord(c) < 33 or ord(c) > 126 for c in key):
            raise AIError("Requested API key is missing or invalid")
        headers["Authorization"] = "Bearer " + key
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "max_tokens": 2048,
    }, ensure_ascii=True).encode("utf-8")
    request = Request(url, data=body, headers=headers, method="POST")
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
        result = json.loads(data)
        message = result["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError, RecursionError):
        raise AIError("AI endpoint returned an unsupported response") from None
    if not isinstance(message, str):
        raise AIError("AI endpoint did not return text")
    return terminal_text(message)
