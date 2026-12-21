"""Bounded, explicit, in-memory text conversations with a single selected provider."""
from dataclasses import dataclass
import sys

from moxyshell.services import ai_gateway as gateway

DEFAULT_HISTORY_TURNS = 8


@dataclass(frozen=True)
class ConversationReply:
    response: gateway.ChatResult
    omitted_turns: int
    retained: bool


class Conversation:
    def __init__(self, model, *, base_url=gateway.DEFAULT_BASE_URL, api_key_env=None,
                 timeout=30, max_tokens=gateway.DEFAULT_MAX_TOKENS,
                 history_turns=DEFAULT_HISTORY_TURNS, stream=False):
        gateway.validate_chat_options(model, base_url, timeout, max_tokens)
        if type(history_turns) is not int or not 0 <= history_turns <= gateway.MAX_HISTORY_TURNS:
            raise gateway.AIError("History turns must be between 0 and 16")
        self.model = model
        self.base_url = base_url
        self.api_key_env = api_key_env
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.history_turns = history_turns
        self.stream = stream
        self._turns = []

    @property
    def turn_count(self):
        return len(self._turns)

    def reset(self):
        self._turns.clear()

    def ask(self, prompt, *, on_text=None):
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > gateway.MAX_PROMPT_CHARS:
            raise gateway.AIError(f"Provide a prompt of 1–{gateway.MAX_PROMPT_CHARS} characters")
        # Use complete pairs only. Do not mutate history before a successful response.
        turns = list(self._turns)
        size = len(prompt) + sum(len(user) + len(answer) for user, answer in turns)
        while turns and size > gateway.MAX_CONTEXT_CHARS:
            user, answer = turns.pop(0)
            size -= len(user) + len(answer)
        omitted = len(self._turns) - len(turns)
        messages = []
        for user, answer in turns:
            messages.extend([{"role": "user", "content": user},
                             {"role": "assistant", "content": answer}])
        messages.append({"role": "user", "content": prompt})
        options = dict(base_url=self.base_url, api_key_env=self.api_key_env,
                       timeout=self.timeout, max_tokens=self.max_tokens)
        if self.stream:
            if on_text is None:
                raise gateway.AIError("Streaming requires a text output callback")
            result = gateway.stream_response(self.model, messages, on_text=on_text, **options)
        else:
            result = gateway.conversation_response(self.model, messages, **options)
        # Incomplete or blank answers never become part of future prompts.
        retained = (self.history_turns > 0 and not result.truncated and bool(result.text.strip())
                    and len(prompt) + len(result.text) <= gateway.MAX_CONTEXT_CHARS)
        if retained:
            turns.append((prompt, result.text))
            size = sum(len(user) + len(answer) for user, answer in turns)
            while len(turns) > self.history_turns or size > gateway.MAX_CONTEXT_CHARS:
                user, answer = turns.pop(0)
                size -= len(user) + len(answer)
            self._turns = turns
        return ConversationReply(result, omitted, retained)


def run(conversation):
    print("MOXYSHELL AI CHAT (text only)")
    print(f"Model: {conversation.model}")
    print(f"Endpoint: {gateway.terminal_text(conversation.base_url)}")
    print(f"History: up to {conversation.history_turns} completed turns, in memory only")
    print("Each request sends the current prompt and retained history to this endpoint.")
    print("No commands are executed. /help, /reset, /exit")
    if conversation.stream:
        print("Streaming enabled. Ctrl+C during a response cancels that turn.")
    try:
        while True:
            try:
                prompt = input("You > ")
            except EOFError:
                break
            command = prompt.strip()
            if not command:
                continue
            if command == "/exit":
                break
            if command == "/reset":
                conversation.reset()
                print("Conversation context cleared.")
                continue
            if command == "/help":
                print("/reset clears context; /exit leaves chat; /help shows these commands.")
                continue
            try:
                if conversation.stream:
                    print("AI > ", end="", flush=True)
                    try:
                        reply = conversation.ask(prompt, on_text=lambda text: print(text, end="", flush=True))
                    finally:
                        print(flush=True)
                else:
                    reply = conversation.ask(prompt)
            except KeyboardInterrupt:
                if not conversation.stream:
                    raise
                print("AI response cancelled; incomplete turn not retained.", file=sys.stderr)
                continue
            except gateway.AIError as error:
                print(f"AI error: {error}", file=sys.stderr)
                continue
            if reply.omitted_turns:
                print(f"AI notice: {reply.omitted_turns} older turn(s) omitted from this request.",
                      file=sys.stderr)
            if not conversation.stream:
                print("AI > " + reply.response.text)
            if reply.response.truncated:
                print("AI warning: provider output limit reached; incomplete turn was not retained.",
                      file=sys.stderr)
            elif not reply.retained and conversation.history_turns:
                print("AI notice: this turn was not retained (empty or over context limit).",
                      file=sys.stderr)
        print("Conversation ended.")
        return 0
    except KeyboardInterrupt:
        print("\nConversation interrupted.")
        return 130
    finally:
        conversation.reset()
