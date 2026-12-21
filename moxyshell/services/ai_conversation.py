"""Bounded, explicit, in-memory text conversations with an explicitly selected provider."""
from dataclasses import dataclass
import sys

from moxyshell.services import ai_gateway as gateway, ai_profiles, ai_providers

DEFAULT_HISTORY_TURNS = 8


@dataclass(frozen=True)
class ConversationReply:
    response: gateway.ChatResult
    omitted_turns: int
    retained: bool


class Conversation:
    def __init__(self, model, *, base_url=None, api_key_env=None,
                 timeout=30, max_tokens=gateway.DEFAULT_MAX_TOKENS,
                 history_turns=DEFAULT_HISTORY_TURNS, stream=False, profile_name=None, provider=ai_providers.COMPATIBLE):
        base_url = ai_providers.validate(provider, model, base_url=base_url, api_key_env=api_key_env,
                              timeout=timeout, max_tokens=max_tokens, stream=stream)
        if type(history_turns) is not int or not 0 <= history_turns <= gateway.MAX_HISTORY_TURNS:
            raise gateway.AIError("History turns must be between 0 and 16")
        self.model = model
        self.base_url = base_url
        self.api_key_env = api_key_env
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.history_turns = history_turns
        self.stream = stream
        self.profile_name = profile_name
        self.provider = provider
        self._turns = []

    @property
    def turn_count(self):
        return len(self._turns)

    @property
    def context_chars(self):
        return sum(len(user) + len(answer) for user, answer in self._turns)

    def switch_profile(self, name, profile_store):
        profile = profile_store.get(name)
        ai_providers.validate(profile.provider, profile.model, base_url=profile.base_url,
                              api_key_env=profile.api_key_env, timeout=self.timeout,
                              max_tokens=self.max_tokens, stream=self.stream)
        self.reset()
        self.model = profile.model
        self.base_url = profile.base_url
        self.api_key_env = profile.api_key_env
        self.profile_name = name
        self.provider = profile.provider

    def switch_model(self, model):
        ai_providers.validate(self.provider, model, base_url=self.base_url,
                              api_key_env=self.api_key_env, timeout=self.timeout,
                              max_tokens=self.max_tokens, stream=self.stream)
        self.reset()
        self.model = model
        self.profile_name = None

    def models(self):
        return ai_providers.list_models(self.provider, base_url=self.base_url, api_key_env=self.api_key_env,
                                   timeout=self.timeout)

    def info(self):
        return "\n".join([
            f"Profile: {gateway.terminal_text(self.profile_name) if self.profile_name else '(explicit model)'}",
            f"Provider: {self.provider}",
            f"Model: {self.model}",
            f"Endpoint: {gateway.display_text(self.base_url)}",
            f"Authorization: {'environment variable configured' if self.api_key_env else 'none configured'}",
            f"Streaming: {'on' if self.stream else 'off'}",
            f"Output token limit: {self.max_tokens}",
            f"Socket timeout: {self.timeout} s",
            f"History limit: {self.history_turns} turns / {gateway.MAX_CONTEXT_CHARS} characters",
        ])

    def status(self):
        return (f"Retained turns: {self.turn_count}/{self.history_turns}\n"
                f"Retained text: {self.context_chars}/{gateway.MAX_CONTEXT_CHARS} characters")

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
            result = ai_providers.stream_response(self.provider, self.model, messages, on_text=on_text, **options)
        else:
            result = ai_providers.conversation_response(self.provider, self.model, messages, **options)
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


HELP = (
    "/help             Show chat controls\n"
    "/models           Discover models at the current endpoint (network request)\n"
    "/profiles         List local saved profiles\n"
    "/switch NAME      Switch to a saved profile; clear retained context\n"
    "/model ID         Switch model on the current endpoint; clear retained context\n"
    "/info             Show active configuration (no secrets)\n"
    "/status           Show retained conversation size\n"
    "/reset            Clear retained context\n"
    "/exit             Leave chat\n"
    "//TEXT            Send a prompt beginning with /"
)


def _control(conversation, command):
    """Process local slash controls, never forwarding them as prompts."""
    parts = command.split(maxsplit=1)
    action = parts[0]
    argument = parts[1] if len(parts) == 2 else None
    if action in ("/switch", "/model"):
        if not argument:
            raise gateway.AIError(f"Usage: {action} {'NAME' if action == '/switch' else 'ID'}")
        if action == "/switch":
            conversation.switch_profile(argument, ai_profiles.ProfileStore())
        else:
            conversation.switch_model(argument)
        print("AI target switched. Previous context cleared.")
        print(conversation.info())
        print("Subsequent prompts go to the displayed endpoint.")
    elif action in ("/help", "/reset", "/exit", "/models", "/profiles", "/info", "/status"):
        if argument is not None:
            raise gateway.AIError(f"Usage: {action}")
        if action == "/exit":
            return False
        if action == "/help":
            print(HELP)
        elif action == "/reset":
            conversation.reset()
            print("Conversation context cleared.")
        elif action == "/models":
            names = conversation.models()
            print("\n".join(names) if names else "No models advertised.")
        elif action == "/profiles":
            names = ai_profiles.ProfileStore().names()
            print("\n".join(names) if names else "No saved profiles.")
        elif action == "/info":
            print(conversation.info())
        else:
            print(conversation.status())
    else:
        raise gateway.AIError("Unknown chat control. Use /help, or // to send a literal slash.")
    return True


def run(conversation):
    print("MOXYSHELL AI CHAT (text only)")
    print(f"Provider: {conversation.provider}")
    print(f"Model: {conversation.model}")
    print(f"Endpoint: {gateway.display_text(conversation.base_url)}")
    print(f"History: up to {conversation.history_turns} completed turns, in memory only")
    print("Each request sends the current prompt and retained history to this endpoint.")
    print("No commands are executed. /help for chat controls.")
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
            if command.startswith("//"):
                prompt = command[1:]
            elif command.startswith("/"):
                try:
                    if not _control(conversation, command):
                        break
                except gateway.AIError as error:
                    print(f"AI error: {error}", file=sys.stderr)
                except KeyboardInterrupt:
                    print("Chat control cancelled.", file=sys.stderr)
                continue
            try:
                if conversation.stream:
                    print("AI > ", end="", flush=True)
                    try:
                        reply = conversation.ask(prompt, on_text=lambda text: print(gateway.display_text(text), end="", flush=True))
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
                print("AI > " + gateway.display_text(reply.response.text))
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
