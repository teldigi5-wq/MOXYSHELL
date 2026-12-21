from moxyshell.services.tutorial import TutorialEngine


class TutorialCommands:

    def __init__(self, shell):

        self.shell = shell
        self.engine = TutorialEngine()

    def register(self, registry):

        registry.register(
            "tutorial",
            self.execute,
            "Launch interactive terminal training"
        )

    def execute(self, args):

        if not args:

            return self.overview()

        if len(args) != 1:

            return self.help()

        action = args[0].lower()

        if action == "start":

            return self.engine.run()

        if action == "list":

            return self.engine.catalog()

        if action == "help":

            return self.help()

        return f"Unknown tutorial action: {action}\n" + self.help()

    def overview(self):

        return "\n".join([
            "MOXY ACADEMY",
            "Learn. Practice. Explore.",
            "",
            f"Version: {self.engine.VERSION}",
            f"Lessons: {self.engine.lesson_count}",
            "Mode: Isolated virtual training",
            "Network required: False",
            "",
            "tutorial start  - Begin training",
            "tutorial list   - Explore lessons",
            "tutorial help   - Show instructions"
        ])

    @staticmethod
    def help():

        return "\n".join([
            "MOXY ACADEMY COMMAND REFERENCE",
            "",
            "Usage: tutorial [start|list|help]",
            "",
            "During training:",
            "  hint   Display the expected command",
            "  /exit  Return to MOXYSHELL",
            "  Ctrl+C Cancel training",
            "",
            "Training uses a separate virtual filesystem.",
            "Your existing workspace remains unchanged."
        ])
