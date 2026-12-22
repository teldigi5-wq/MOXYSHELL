from moxyshell.services.moxyai.engine import MoxyAIEngine
from moxyshell.services.moxyai.models import MoxyRequest
from moxyshell.ui.thinking import ThinkingRenderer
from moxyshell.ui.safe_text import safe_terminal_text


class MoxyAICommands:

    def __init__(self, shell, engine=None, renderer=None):

        self.shell = shell

        self.engine = (
            engine if engine is not None
            else MoxyAIEngine(shell)
        )

        self.renderer = (
            renderer if renderer is not None
            else ThinkingRenderer()
        )

    def register(self, registry):

        commands = (
            ("moxyai", self.ask, "Launch offline assistant"),
            ("moxyai-mode", self.mode, "Manage AI personalities"),
            ("moxyai-history", self.history, "Show AI conversations"),
            ("moxyai-reset", self.reset, "Reset AI session"),
            ("moxyai-info", self.info, "Show AI capabilities")
        )

        for name, handler, description in commands:
            registry.register(name, handler, description)

    @staticmethod
    def help_text():

        return "\n".join((
            "MOXYAI COMMAND REFERENCE",
            "",
            'moxyai "question"',
            'moxyai ask "question"',
            "moxyai chat",
            "moxyai mode [personality]",
            "moxyai memory",
            "moxyai reset",
            "moxyai info",
            "moxyai help",
            "",
            "Standalone commands:",
            "  moxyai-mode [personality]",
            "  moxyai-history",
            "  moxyai-reset",
            "  moxyai-info",
            "",
            "Offline rule-based simulation.",
            "No network or real AI model required."
        ))

    def _respond(self, question):

        request = MoxyRequest(question)

        try:
            self.renderer.animate()

        except KeyboardInterrupt:
            return "[CANCELLED] MoxyAI request interrupted."

        response = self.engine.respond(request)

        lines = [
            f"MOXYAI [{response.personality.value.upper()}]",
            "Offline simulation",
            "",
            response.text
        ]

        if response.has_suggestions:
            lines.extend((
                "",
                "Suggested commands: "
                + ", ".join(response.suggestions)
            ))

        return "\n".join(lines)

    def ask(self, args):

        if not args:
            return self.chat()

        action = args[0].lower()
        remaining = args[1:]

        if action in ("help", "--help", "-h"):
            return self.help_text()

        if action == "chat":

            if remaining:
                return "Usage: moxyai chat"

            return self.chat()

        if action == "mode":
            return self.mode(remaining)

        if action in ("memory", "history"):
            return self.history(remaining)

        if action == "reset":
            return self.reset(remaining)

        if action == "info":
            return self.info(remaining)

        if action == "ask":

            if not remaining:
                return 'Usage: moxyai ask "question"'

            return self._respond(" ".join(remaining))

        return self._respond(" ".join(args))

    def mode(self, args):

        if not args:

            lines = [
                "MOXYAI PERSONALITIES",
                "",
                f"Current: {self.engine.personality.value}",
                ""
            ]

            for profile in self.engine.list_personalities():

                marker = (
                    "*" if profile.personality
                    == self.engine.personality else " "
                )

                lines.append(
                    f"{marker} {profile.personality.value:<12}"
                    f" {profile.description}"
                )

            return "\n".join(lines)

        if len(args) != 1:
            return "Usage: moxyai-mode [personality]"

        personality = self.engine.set_personality(args[0])

        return (
            "[MOXYAI] Personality changed to "
            + personality.value.upper()
        )

    def history(self, args):

        if args:
            return "Usage: moxyai-history"

        records = self.engine.get_history()

        if not records:
            return "No MoxyAI conversations recorded."

        lines = ["MOXYAI CONVERSATION HISTORY", ""]

        for record in records:

            lines.extend((
                f"{record.sequence:02d}. "
                f"[{record.personality.upper()}]",
                f"    Question: {record.question}",
                f"    Intent: {record.intent}",
                ""
            ))

        return "\n".join(lines).rstrip()

    def reset(self, args):

        if args:
            return "Usage: moxyai-reset"

        removed = self.engine.reset()

        return (
            f"[MOXYAI] Reset complete.\n"
            f"Conversations removed: {removed}\n"
            "Personality: MOXY"
        )

    def info(self, args):

        if args:
            return "Usage: moxyai-info"

        lines = ["MOXYAI ENGINE INFORMATION", ""]

        for key, value in self.engine.info().items():

            label = key.replace("_", " ").title()
            lines.append(f"{label}: {value}")

        return "\n".join(lines)

    def chat(self):

        print("MOXYAI INTERACTIVE MODE")
        print("Offline rule-based simulation")
        print("Type /exit to return to MOXYSHELL.")
        print("Type /help for assistant commands.")
        print()

        while self.shell.session.running:

            try:

                question = input(
                    f"moxyai[{self.engine.personality.value}] > "
                ).strip()

                if not question:
                    continue

                if question.lower() in ("/exit", "/quit"):
                    break

                if question.lower() == "/help":
                    print(self.help_text())
                    continue

                if question.lower() == "/memory":
                    print(safe_terminal_text(self.history([])))
                    continue

                if question.lower() == "/info":
                    print(safe_terminal_text(self.info([])))
                    continue

                if question.lower() == "/mode":
                    print(safe_terminal_text(self.mode([])))
                    continue

                if question.lower().startswith("/mode "):
                    print(safe_terminal_text(self.mode(question.split()[1:])))
                    continue

                print(safe_terminal_text(self._respond(question)))
                print()

            except (KeyboardInterrupt, EOFError):
                print()
                break

            except (ValueError, TypeError) as error:
                print(safe_terminal_text(f"Error: {error}"))

        return "[MOXYAI] Returned to MOXYSHELL."
