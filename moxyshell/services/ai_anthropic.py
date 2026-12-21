"""Bounded text-only Claude Messages API adapter."""
from moxyshell.services import ai_gateway as gateway


def list_models(*, base_url, api_key_env=None, timeout=30):
    """List advertised model IDs on the first page; no automatic pagination."""
    result = gateway._request_json(
        base_url, "models", api_key_env=api_key_env, timeout=timeout, anthropic=True,
    )
    if (not isinstance(result, dict) or result.get("error") is not None
            or not isinstance(result.get("data"), list)):
        raise gateway.AIError("Anthropic returned an unsupported model list")
    if len(result["data"]) > gateway.MAX_MODELS:
        raise gateway.AIError("AI model list exceeded the entry limit")
    names = set()
    for entry in result["data"]:
        if not isinstance(entry, dict) or not gateway._valid_model(entry.get("id")):
            raise gateway.AIError("Anthropic returned an invalid model ID")
        names.add(entry["id"])
    return tuple(sorted(names))


def parse_response(result):
    if (not isinstance(result, dict) or result.get("error") is not None
            or result.get("type") != "message" or result.get("role") != "assistant"):
        raise gateway.AIError("Anthropic returned an unsuccessful response")
    reason = result.get("stop_reason")
    if reason not in ("end_turn", "max_tokens"):
        raise gateway.AIError("Anthropic response stopped for an unsupported reason")
    truncated = reason == "max_tokens"
    content = result.get("content")
    if not isinstance(content, list):
        raise gateway.AIError("Anthropic returned unsupported content")
    texts = []
    for block in content:
        if not isinstance(block, dict):
            raise gateway.AIError("Anthropic returned unsupported content")
        kind = block.get("type")
        if kind in ("thinking", "redacted_thinking"):
            continue
        if kind != "text" or not isinstance(block.get("text"), str):
            raise gateway.AIError("Anthropic returned unsupported non-text content")
        texts.append(gateway.terminal_text(block["text"]))
    text = "".join(texts)
    if not text.strip() and not truncated:
        raise gateway.AIError("Anthropic returned no visible text")
    return gateway.ChatResult(text, truncated)


def conversation_response(model, messages, *, base_url, api_key_env=None, timeout=30,
                          max_tokens=gateway.DEFAULT_MAX_TOKENS):
    gateway.validate_chat_options(model, base_url, timeout, max_tokens)
    gateway.validate_messages(messages)
    result = gateway._request_json(
        base_url, "messages", api_key_env=api_key_env, timeout=timeout, anthropic=True,
        body={"model": model, "messages": list(messages), "max_tokens": max_tokens, "stream": False},
    )
    return parse_response(result)
