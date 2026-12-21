"""Bounded text-only Google Gemini generateContent adapter."""
from moxyshell.services import ai_gateway as gateway


def list_models(*, base_url, api_key_env=None, timeout=30):
    """Return generation-capable IDs on the first page; no automatic pagination."""
    result = gateway._request_json(
        base_url, "models", api_key_env=api_key_env, timeout=timeout, gemini=True,
    )
    if (not isinstance(result, dict) or result.get("error") is not None
            or not isinstance(result.get("models"), list)):
        raise gateway.AIError("Gemini returned an unsupported model list")
    entries = result["models"]
    if len(entries) > gateway.MAX_MODELS:
        raise gateway.AIError("AI model list exceeded the entry limit")
    names = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise gateway.AIError("Gemini returned an invalid model entry")
        methods = entry.get("supportedGenerationMethods")
        name = entry.get("name")
        if (not isinstance(methods, list) or not all(isinstance(x, str) for x in methods)
                or not isinstance(name, str) or not name.startswith("models/")):
            raise gateway.AIError("Gemini returned an invalid model entry")
        if "generateContent" in methods:
            model = name[len("models/"):]
            gateway.validate_gemini_model(model)
            names.add(model)
    return tuple(sorted(names))


def parse_response(result):
    if not isinstance(result, dict) or result.get("error") is not None:
        raise gateway.AIError("Gemini returned an unsuccessful response")
    feedback = result.get("promptFeedback", {})
    if not isinstance(feedback, dict):
        raise gateway.AIError("Gemini returned invalid prompt feedback")
    if feedback.get("blockReason") not in (None, "BLOCK_REASON_UNSPECIFIED"):
        raise gateway.AIError("Gemini blocked the prompt")
    candidates = result.get("candidates")
    if not isinstance(candidates, list) or len(candidates) != 1 or not isinstance(candidates[0], dict):
        raise gateway.AIError("Gemini returned no usable single candidate")
    candidate = candidates[0]
    reason = candidate.get("finishReason")
    if reason not in ("STOP", "MAX_TOKENS"):
        raise gateway.AIError("Gemini response stopped for an unsupported reason")
    truncated = reason == "MAX_TOKENS"
    content = candidate.get("content", {})
    if not isinstance(content, dict) or content.get("role", "model") != "model":
        raise gateway.AIError("Gemini returned unsupported content")
    parts = content.get("parts", [])
    if not isinstance(parts, list):
        raise gateway.AIError("Gemini returned unsupported content")
    texts = []
    for part in parts:
        if (not isinstance(part, dict) or not set(part) <= {"text", "thought", "thoughtSignature"}
                or not isinstance(part.get("text"), str)
                or type(part.get("thought", False)) is not bool):
            raise gateway.AIError("Gemini returned unsupported non-text content")
        if not part.get("thought", False):
            texts.append(gateway.terminal_text(part["text"]))
    text = "".join(texts)
    if not text.strip() and not truncated:
        raise gateway.AIError("Gemini returned no visible text")
    return gateway.ChatResult(text, truncated)


def conversation_response(model, messages, *, base_url, api_key_env=None, timeout=30,
                          max_tokens=gateway.DEFAULT_MAX_TOKENS):
    gateway.validate_gemini_model(model)
    gateway.validate_chat_options(model, base_url, timeout, max_tokens)
    gateway.validate_messages(messages)
    contents = [
        {"role": "model" if message["role"] == "assistant" else "user",
         "parts": [{"text": message["content"]}]}
        for message in messages
    ]
    result = gateway._request_json(
        base_url, f"models/{model}:generateContent", api_key_env=api_key_env,
        timeout=timeout, gemini=True,
        body={"contents": contents, "generationConfig": {"maxOutputTokens": max_tokens,
                                                         "candidateCount": 1}},
    )
    return parse_response(result)
