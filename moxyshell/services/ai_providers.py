"""Provider dispatch: existing compatible gateway and explicit OpenAI Responses API."""
import re

from moxyshell.services import ai_gateway as gateway

COMPATIBLE = "compatible"
OPENAI = "openai"
PROVIDERS = (COMPATIBLE, OPENAI)
OPENAI_BASE_URL = "https://api.openai.com/v1"
_ENV = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}", re.ASCII)


def resolve_endpoint(provider, base_url, api_key_env):
    if provider not in PROVIDERS:
        raise gateway.AIError("Unknown AI provider")
    if base_url is None:
        base_url = OPENAI_BASE_URL if provider == OPENAI else gateway.DEFAULT_BASE_URL
    gateway.endpoint_url(base_url)
    if provider == OPENAI:
        if base_url.rstrip("/") != OPENAI_BASE_URL:
            raise gateway.AIError("OpenAI provider requires https://api.openai.com/v1; use compatible for custom endpoints")
        if not isinstance(api_key_env, str) or not _ENV.fullmatch(api_key_env):
            raise gateway.AIError("OpenAI provider requires an explicit --api-key-env variable name")
    return base_url


def validate(provider, model, *, base_url, api_key_env, timeout, max_tokens, stream=False):
    resolve_endpoint(provider, base_url, api_key_env)
    gateway.validate_chat_options(model, base_url, timeout, max_tokens)
    if provider == OPENAI and stream:
        raise gateway.AIError("OpenAI Responses streaming is not supported yet; start chat without --stream")


def list_models(provider, **options):
    resolve_endpoint(provider, options["base_url"], options.get("api_key_env"))
    return gateway.list_models(**options)


def parse_openai_response(result):
    """Accept text/refusal output only, ignoring non-authoritative reasoning metadata."""
    if not isinstance(result, dict) or result.get("error") is not None:
        raise gateway.AIError("OpenAI returned an unsuccessful response")
    status = result.get("status")
    truncated = False
    if status == "incomplete":
        details = result.get("incomplete_details")
        if not isinstance(details, dict) or details.get("reason") != "max_output_tokens":
            raise gateway.AIError("OpenAI response incomplete for a non-token-limit reason")
        truncated = True
    elif status != "completed":
        raise gateway.AIError("OpenAI response was not completed")

    output = result.get("output")
    if not isinstance(output, list):
        raise gateway.AIError("OpenAI returned an unsupported response")
    texts = []
    for item in output:
        if not isinstance(item, dict):
            raise gateway.AIError("OpenAI returned an unsupported response")
        if item.get("type") == "reasoning":
            continue
        if (item.get("type") != "message" or item.get("role") != "assistant"
                or not isinstance(item.get("content"), list)
                or item.get("status") not in (None, "completed", "incomplete")):
            raise gateway.AIError("OpenAI returned unsupported non-text output")
        if item.get("status") == "incomplete" and not truncated:
            raise gateway.AIError("OpenAI returned an incomplete message")
        for content in item["content"]:
            if not isinstance(content, dict):
                raise gateway.AIError("OpenAI returned unsupported content")
            kind = content.get("type")
            if kind == "output_text":
                value = content.get("text")
            elif kind == "refusal":
                value = content.get("refusal")
            else:
                raise gateway.AIError("OpenAI returned unsupported non-text content")
            if not isinstance(value, str):
                raise gateway.AIError("OpenAI returned unsupported content")
            texts.append(gateway.terminal_text(value))
    text = "\n".join(texts)
    if not text.strip() and not truncated:
        raise gateway.AIError("OpenAI returned no visible text")
    return gateway.ChatResult(text, truncated)


def conversation_response(provider, model, messages, *, base_url, api_key_env=None,
                          timeout=30, max_tokens=gateway.DEFAULT_MAX_TOKENS):
    validate(provider, model, base_url=base_url, api_key_env=api_key_env,
             timeout=timeout, max_tokens=max_tokens)
    gateway.validate_messages(messages)
    if provider == COMPATIBLE:
        return gateway.conversation_response(
            model, messages, base_url=base_url, api_key_env=api_key_env,
            timeout=timeout, max_tokens=max_tokens,
        )
    result = gateway._request_json(
        base_url, "responses", api_key_env=api_key_env, timeout=timeout,
        body={"model": model, "input": list(messages), "max_output_tokens": max_tokens,
              "store": False, "stream": False, "tools": []},
    )
    return parse_openai_response(result)


def chat_response(provider, model, prompt, **options):
    if provider == COMPATIBLE:
        return gateway.chat_response(model, prompt, **options)
    return conversation_response(provider, model, [{"role": "user", "content": prompt}], **options)


def stream_response(provider, model, messages, *, on_text, **options):
    if provider != COMPATIBLE:
        raise gateway.AIError("Selected provider does not support streaming yet")
    return gateway.stream_response(model, messages, on_text=on_text, **options)
