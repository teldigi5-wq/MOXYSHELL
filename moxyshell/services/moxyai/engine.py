from moxyshell.services.moxyai.models import (
    Intent,
    IntentMatch,
    Personality,
    MoxyRequest,
    MoxyResponse
)

from moxyshell.services.moxyai.intents import IntentRecognizer
from moxyshell.services.moxyai.personalities import PersonalityEngine
from moxyshell.services.moxyai.knowledge import KnowledgeBase
from moxyshell.services.moxyai.memory import ConversationMemory
from moxyshell.services.moxyai.context import ContextProvider


class MoxyAIEngine:

    VERSION = "1.0.0"

    def __init__(
        self,
        shell,
        personality=Personality.MOXY,
        memory_capacity=50,
        seed=None
    ):

        self.shell = shell

        self.personalities = PersonalityEngine(
            personality=personality,
            seed=seed
        )

        self.knowledge = KnowledgeBase(seed=seed)

        self.memory = ConversationMemory(
            capacity=memory_capacity
        )

        self.context = ContextProvider(
            shell,
            self.memory
        )

    @property
    def personality(self):
        return self.personalities.current

    def set_personality(self, personality):
        self.personalities.set_personality(personality)
        return self.personality

    def list_personalities(self):
        return self.personalities.list_personalities()

    def get_history(self):
        return self.memory.get_history()

    def clear_memory(self):
        return self.memory.clear()

    def reset(self):

        removed = self.memory.clear()
        self.personalities.reset()

        return removed

    def recognize(self, request):

        recognizer = IntentRecognizer(
            commands=self.shell.registry.list_commands()
        )

        return recognizer.recognize(request)

    @staticmethod
    def _safe_text(text):

        return "".join(
            f"\\u{ord(char):04x}"
            if (
                (ord(char) < 32 and char not in "\n\t")
                or 127 <= ord(char) <= 159
            )
            else char
            for char in text
        )

    def _context_intent(self, answer, match):

        if answer.startswith((
            "Your last question",
            "There are no previous conversations",
            "I currently retain"
        )):
            return Intent.MEMORY

        if answer.startswith((
            "Current virtual download files",
            "No virtual download files",
            "Completed transfers"
        )):
            return Intent.DOWNLOAD

        if answer.startswith((
            "Entries in",
            "Your current virtual directory"
        )):
            return Intent.FILESYSTEM

        return Intent.SYSTEM_STATUS

    def _suggestions(self, match):

        defaults = {
            Intent.GREETING: ("help", "ls", "pwd"),
            Intent.HELP: ("help", "ls", "history"),
            Intent.FILESYSTEM: ("ls", "pwd", "tree"),
            Intent.DOWNLOAD: (
                "downloads",
                "download-history",
                "download-info"
            ),
            Intent.SYSTEM_STATUS: (
                "version", "uptime", "whoami"
            ),
            Intent.SECURITY: ("help", "whoami"),
            Intent.PROGRAMMING: ("help", "touch", "write"),
            Intent.MOZILLA: ("help", "version"),
            Intent.MOZKIT: ("help", "version"),
            Intent.UNKNOWN: ("help", "ls", "pwd")
        }

        candidates = defaults.get(match.intent, ())

        if match.intent == Intent.COMMAND_HELP:

            entry = self.knowledge.get_command(
                match.target
            ) if match.target else None

            if entry is not None:
                candidates = entry.suggestions

            if not candidates and match.target:
                candidates = (match.target, "help")

        available = set(
            self.shell.registry.list_commands()
        )

        return tuple(dict.fromkeys(
            command
            for command in candidates
            if command in available
        ))

    def respond(self, question):

        if isinstance(question, MoxyRequest):
            request = question
        else:
            request = MoxyRequest(question)

        if any(
            127 <= ord(char) <= 159
            for char in request.text
        ):
            raise ValueError("Invalid control character")

        match = self.recognize(request)

        contextual_answer = self.context.answer(
            request.text
        )

        if contextual_answer is not None:

            match = IntentMatch(
                intent=self._context_intent(
                    contextual_answer, match
                ),
                confidence=1.0
            )

            answer = self.personalities.format_response(
                contextual_answer
            )

        elif match.intent == Intent.GREETING:

            answer = self.personalities.greeting()

        elif match.intent == Intent.FAREWELL:

            answer = self.personalities.farewell()

        elif match.intent == Intent.IDENTITY:

            answer = (
                self.personalities.introduction()
                + "\nI am an offline, rule-based simulation."
            )

        elif match.intent == Intent.PERSONALITY:

            modes = ", ".join(
                mode.value for mode in Personality
            )

            answer = (
                f"Current personality: "
                f"{self.personality.value.upper()}\n"
                f"Available personalities: {modes}"
            )

        elif match.intent == Intent.MEMORY:

            last = self.memory.last()

            if last is None:
                answer = "There are no previous conversations."
            else:
                answer = (
                    f"Your previous question was: "
                    f"{last.question}\n"
                    f"Previous answer: {last.answer}"
                )

        else:

            knowledge_answer = self.knowledge.answer(match)

            if (
                knowledge_answer is None
                and match.intent == Intent.COMMAND_HELP
                and match.target
            ):

                command = self.shell.registry.get(
                    match.target
                )

                if command is not None:
                    knowledge_answer = (
                        f"{match.target}: "
                        f"{command['description']}"
                    )

            if knowledge_answer is None:

                answer = self.personalities.fallback()

            else:

                answer = self.personalities.format_response(
                    knowledge_answer
                )

        answer = self._safe_text(answer)

        limit = self.memory.MAX_ANSWER_LENGTH

        if len(answer) > limit:
            suffix = "\n[Response truncated]"
            answer = answer[:limit - len(suffix)] + suffix

        response = MoxyResponse(
            text=answer,
            intent=match.intent,
            personality=self.personality,
            confidence=match.confidence,
            suggestions=self._suggestions(match)
        )

        self.memory.remember(
            question=request.text,
            answer=response.text,
            intent=response.intent.value,
            personality=response.personality.value
        )

        return response

    def info(self):

        return {
            "name": "MoxyAI",
            "version": self.VERSION,
            "mode": "offline rule-based simulation",
            "personality": self.personality.value,
            "personalities": len(Personality),
            "supported_intents": len(Intent),
            "registered_commands": len(
                self.shell.registry.list_commands()
            ),
            "documented_commands": self.knowledge.command_count,
            "memory_turns": self.memory.count,
            "memory_capacity": self.memory.capacity,
            "network_required": False,
            "external_dependencies": False,
            "autonomous_execution": False
        }
