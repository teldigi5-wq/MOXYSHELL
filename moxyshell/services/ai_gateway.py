"""Text-only chat for explicitly selected OpenAI-compatible endpoints."""

import ipaddress
import json
import os
import re
from dataclasses import dataclass
from contextlib import contextmanager
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import (
    HTTPRedirectHandler, ProxyHandler, Request, build_opener,
)

from moxyshell import __version__

DEFAULT_BASE_URL = "http://127.0.0.1:11434/v1"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
ANTHROPIC_BASE_URL = "https://api.anthropic.com/v1"
ANTHROPIC_API_VERSION = "2026-10-21"
_GEMINI_MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", re.ASCII)
USER_AGENT = f"MOXYSHELL/{__version__}"
MAX_RESPONSE_BYTES = 1_048_576
MAX_SSE_LINE_BYTES = 65_536
MAX_SSE_EVENT_BYTES = 131_072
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
    if resource not in ("chat/completions", "models", "responses"):
        raise AIError("Unsupported AI endpoint resource")
    return base_url.rstrip("/") + "/" + resource


def terminal_text(value):
    # Model output is not a trusted terminal control stream.
    return "".join(
        char for char in value
        if char in "\n\t" or (ord(char) >= 32 and not 127 <= ord(char) <= 159
                              and not 0xD800 <= ord(char) <= 0xDFFF)
    )


# Explicit Unicode bidirectional formatting controls, not ordinary RTL letters.
_BIDI_CONTROLS = frozenset(
    (0x061C, 0x200E, 0x200F, *range(0x202A, 0x202F), *range(0x2066, 0x206A))
)


def display_text(value):
    """Render untrusted text visibly without changing its retained/data value."""
    return "".join(
        f"\\u{ord(char):04x}" if ord(char) in _BIDI_CONTROLS else char
        for char in terminal_text(value)
    )


def _valid_model(model):
    return (
        isinstance(model, str) and 0 < len(model) <= MAX_MODEL_CHARS
        and model == model.strip() and model.isprintable()
    )


def validate_gemini_model(model):
    if not isinstance(model, str) or not _GEMINI_MODEL.fullmatch(model):
        raise AIError("Provide a Gemini model ID without the models/ prefix")


def _gemini_url(base_url, resource):
    # Google's key header is only permitted on these exact resources.
    if base_url != GEMINI_BASE_URL:
        raise AIError("Gemini requires its fixed official HTTPS endpoint")
    if resource == "models":
        return base_url + "/models"
    if isinstance(resource, str) and resource.startswith("models/") and resource.endswith(":generateContent"):
        validate_gemini_model(resource[len("models/"):-len(":generateContent")])
        return base_url + "/" + resource
    raise AIError("Unsupported Gemini API resource")


def _anthropic_url(base_url, resource):
    if base_url != ANTHROPIC_BASE_URL:
        raise AIError("Anthropic requires its fixed official HTTPS endpoint")
    if resource not in ("models", "messages"):
        raise AIError("Unsupported Anthropic API resource")
    return base_url + "/" + resource


@contextmanager
def _open_response(base_url, resource, *, api_key_env=None, timeout=30, body=None,
                   accept="application/json", gemini=False, anthropic=False):
    if not isinstance(timeout, (int, float)) or not 1 <= timeout <= 120:
        raise AIError("AI timeout must be between 1 and 120 seconds")
    if gemini and anthropic:
        raise AIError("Conflicting AI transport authentication")
    if gemini:
        url = _gemini_url(base_url, resource)
    elif anthropic:
        url = _anthropic_url(base_url, resource)
    else:
        url = endpoint_url(base_url, resource=resource)
    if (gemini or anthropic) and not api_key_env:
        raise AIError("Named cloud provider requires an explicit API key environment variable")
    headers = {"Content-Type": "application/json", "Accept": accept,
               "User-Agent": USER_AGENT}
    if anthropic:
        headers["anthropic-version"] = ANTHROPIC_API_VERSION
    if api_key_env:
        try:
            key = os.environ.get(api_key_env)
        except (ValueError, TypeError):
            raise AIError("Invalid API key environment variable name") from None
        if not key or not key.isascii() or any(ord(c) < 33 or ord(c) > 126 for c in key):
            raise AIError("Requested API key is missing or invalid")
        if gemini:
            headers["x-goog-api-key"] = key
        else:
            headers["Authorization"] = "Bearer " + key
    data = None if body is None else json.dumps(
        body, ensure_ascii=True
    ).encode("utf-8")
    request = Request(url, data=data, headers=headers,
                      method="GET" if body is None else "POST")
    opener = build_opener(ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            yield response
    except HTTPError as error:
        error.close()
        raise AIError(f"AI endpoint returned HTTP {error.code}") from None
    except AIError:
        raise
    except (URLError, OSError, ValueError, HTTPException):
        raise AIError("Could not connect to the AI endpoint or read its response") from None


def _request_json(base_url, resource, *, api_key_env=None, timeout=30, body=None, gemini=False, anthropic=False):
    with _open_response(base_url, resource, api_key_env=api_key_env, timeout=timeout, body=body,
                        gemini=gemini, anthropic=anthropic) as response:
        data = response.read(MAX_RESPONSE_BYTES + 1)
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
                          timeout=30, max_tokens=DEFAULT_MAX_TOKENS, response_schema=None):
    validate_chat_options(model, base_url, timeout, max_tokens)
    validate_messages(messages)
    body = {
        "model": model,
        "messages": list(messages),
        "stream": False,
        "max_tokens": max_tokens,
    }
    if response_schema is not None:
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "moxyshell_review", "schema": response_schema, "strict": True},
        }
        body["temperature"] = 0
    result = _request_json(
        base_url, "chat/completions", api_key_env=api_key_env, timeout=timeout,
        body=body,
    )
    try:
        if not isinstance(result, dict):
            raise ValueError
        if result.get("error") is not None:
            raise AIError("AI provider reported a response error")
        choices = result["choices"]
        if not isinstance(choices, list) or len(choices) != 1:
            raise ValueError
        choice = choices[0]
        if not isinstance(choice, dict):
            raise ValueError
        if choice.get("error") is not None:
            raise AIError("AI provider reported a response error")
        payload = choice["message"]
        if not isinstance(payload, dict):
            raise ValueError
        if payload.get("tool_calls") or payload.get("function_call"):
            raise AIError("AI tool calls are not supported")
        message = payload["content"]
        reason = choice.get("finish_reason")
        if reason not in (None, "stop", "length"):
            raise AIError("AI response stopped for an unsupported reason")
        truncated = reason == "length"
    except AIError:
        raise
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise AIError("AI endpoint returned an unsupported response") from None
    if not isinstance(message, str):
        if message is None and truncated:
            return ChatResult("", True)
        raise AIError("AI endpoint did not return text")
    return ChatResult(terminal_text(message), truncated)


def _sse_events(response):
    """Read bounded SSE data events, without buffering the entire HTTP body."""
    total = event_size = 0
    data = []
    while True:
        line_limit = min(MAX_SSE_LINE_BYTES, MAX_RESPONSE_BYTES - total)
        line = response.readline(line_limit + 1)
        if not line:
            return
        total += len(line)
        if total > MAX_RESPONSE_BYTES:
            raise AIError("AI stream exceeded the size limit")
        if len(line) > MAX_SSE_LINE_BYTES:
            raise AIError("AI stream line exceeded the size limit")
        line = line.rstrip(b"\r\n")
        if not line:
            if data:
                yield b"\n".join(data)
            data = []
            event_size = 0
        elif line.startswith(b"data:"):
            value = line[5:]
            if value.startswith(b" "):
                value = value[1:]
            event_size += len(value) + 1
            if event_size > MAX_SSE_EVENT_BYTES:
                raise AIError("AI stream event exceeded the size limit")
            data.append(value)
        # SSE comments and unrelated event fields are ignored.


def stream_response(model, messages, *, on_text, base_url=DEFAULT_BASE_URL,
                    api_key_env=None, timeout=30, max_tokens=DEFAULT_MAX_TOKENS):
    """Stream a single OpenAI-compatible text choice; require explicit completion."""
    validate_chat_options(model, base_url, timeout, max_tokens)
    validate_messages(messages)
    chunks = []
    finish = None
    usage_trailer_seen = False
    body = {"model": model, "messages": list(messages), "stream": True, "max_tokens": max_tokens}
    with _open_response(base_url, "chat/completions", api_key_env=api_key_env,
                        timeout=timeout, body=body, accept="text/event-stream") as response:
        if response.headers.get_content_type() != "text/event-stream":
            raise AIError("AI endpoint did not return an SSE stream")
        for event in _sse_events(response):
            if event == b"[DONE]":
                if finish is None:
                    raise AIError("AI stream ended without a finish reason")
                return ChatResult("".join(chunks), finish == "length")
            try:
                item = json.loads(event.decode("utf-8"))
                if not isinstance(item, dict):
                    raise ValueError
                if item.get("error") is not None:
                    raise AIError("AI provider reported a stream error")
                choices = item["choices"]
                if not isinstance(choices, list) or len(choices) > 1:
                    raise ValueError
                if not choices:  # optional provider usage metadata
                    continue
                choice = choices[0]
                if not isinstance(choice, dict) or choice.get("index", 0) != 0:
                    raise ValueError
                if choice.get("error") is not None:
                    raise AIError("AI provider reported a stream error")
                delta = choice["delta"]
                if not isinstance(delta, dict) or delta.get("role", "assistant") != "assistant":
                    raise ValueError
                if delta.get("tool_calls") or delta.get("function_call"):
                    raise AIError("AI tool calls are not supported")
                content = delta.get("content")
                if content is not None and not isinstance(content, str):
                    raise ValueError
                reason = choice.get("finish_reason")
                if reason is not None and reason not in ("stop", "length"):
                    raise AIError("AI stream stopped for an unsupported reason")
                if finish is not None and (content or reason is not None):
                    # Some compatible routers repeat the terminal choice with
                    # empty content when attaching final usage accounting.
                    if (not usage_trailer_seen and not content and reason == finish
                            and isinstance(item.get("usage"), dict)):
                        usage_trailer_seen = True
                        continue
                    raise ValueError
            except AIError:
                raise
            except (ValueError, KeyError, TypeError, RecursionError):
                raise AIError("AI endpoint returned an invalid stream event") from None
            if content:
                text = terminal_text(content)
                if text:
                    chunks.append(text)
                    on_text(text)
            if reason is not None:
                finish = reason
    raise AIError("AI stream disconnected before completion")


def chat_response(model, prompt, *, base_url=DEFAULT_BASE_URL, api_key_env=None,
                  timeout=30, max_tokens=DEFAULT_MAX_TOKENS, response_schema=None):
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > MAX_PROMPT_CHARS:
        raise AIError(f"Provide a prompt of 1–{MAX_PROMPT_CHARS} characters")
    structured_options = {} if response_schema is None else {"response_schema": response_schema}
    return conversation_response(
        model, [{"role": "user", "content": prompt}],
        base_url=base_url, api_key_env=api_key_env, timeout=timeout, max_tokens=max_tokens,
        **structured_options,
    )


def chat(model, prompt, *, base_url=DEFAULT_BASE_URL, api_key_env=None,
         timeout=30, max_tokens=DEFAULT_MAX_TOKENS):
    """Compatibility wrapper for callers that only need the response text."""
    return chat_response(
        model, prompt, base_url=base_url, api_key_env=api_key_env,
        timeout=timeout, max_tokens=max_tokens,
    ).text
