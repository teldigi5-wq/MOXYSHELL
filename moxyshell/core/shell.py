
from datetime import datetime
from difflib import get_close_matches

from moxyshell.core.parser import parse_command
from moxyshell.core.limits import validate_command
from moxyshell.core.aliases import AliasResolver
from moxyshell.core.pipeline import PipelineParser
from moxyshell.core.pipeline_executor import PipelineExecutor
from moxyshell.core.registry import CommandRegistry
from moxyshell.core.session import ShellSession
from moxyshell.vfs.filesystem import VirtualFileSystem
from moxyshell.commands.filesystem import FileCommands
from moxyshell.commands.download import DownloadCommands
from moxyshell.commands.moxyai import MoxyAICommands
from moxyshell.commands.mozkit import MozKitCommands
from moxyshell.commands.terminal import TerminalCommands
from moxyshell.commands.aliases import AliasCommands
from moxyshell.commands.state import StateCommands
from moxyshell.commands.text import TextCommands
from moxyshell.commands.tutorial import TutorialCommands
from moxyshell.commands.utilities import UtilityCommands
from moxyshell.ui.banner import StartupBanner, render_prompt
from moxyshell.ui.help_view import HelpRenderer
from moxyshell.ui.output import OutputRenderer
from moxyshell.ui.line_editor import InteractiveLineEditor


class MoxyShell:

    def __init__(self):
        self.session = ShellSession()
        self.registry = CommandRegistry()

        self.fs = VirtualFileSystem()
        self.pipeline_executor = PipelineExecutor(self)

        self._register_commands()

        self.file_commands = FileCommands(self)
        self.file_commands.register(self.registry)

        self.download_commands = DownloadCommands(self)
        self.download_commands.register(self.registry)

        self.mozkit_commands = MozKitCommands(self)
        self.mozkit_commands.register(self.registry)

        self.terminal_commands = TerminalCommands(self)
        self.terminal_commands.register(self.registry)

        self.alias_commands = AliasCommands(self)
        self.alias_commands.register(self.registry)

        self.state_commands = StateCommands(self)
        self.state_commands.register(self.registry)

        self.text_commands = TextCommands(self)
        self.text_commands.register(self.registry)

        self.tutorial_commands = TutorialCommands(self)
        self.tutorial_commands.register(self.registry)

        self.utility_commands = UtilityCommands(self)
        self.utility_commands.register(self.registry)

        self.moxyai_commands = MoxyAICommands(self)
        self.moxyai_commands.register(self.registry)

    def _register_commands(self):
        commands = [
            ("echo", self._echo, "Display text"),
            ("help", self._help, "List available commands"),
            ("exit", self._exit, "Close MOXYSHELL"),
            ("history", self._history, "Show command history"),
            ("pwd", self._pwd, "Show current directory"),
            ("whoami", self._whoami, "Show current user"),
            ("date", self._date, "Show current date"),
            ("time", self._time, "Show current time"),
            ("uptime", self._uptime, "Show session uptime"),
            ("version", self._version, "Show shell version"),
        ]

        for name, handler, description in commands:
            self.registry.register(
                name, handler, description
            )

    def execute(self, raw_input):
        if not self.session.running:
            return "Shell session has ended."

        try:
            validate_command(raw_input, max_length=PipelineParser.MAX_LENGTH)
        except (TypeError, ValueError) as error:
            return f"Error: Invalid input: {error}"

        if not raw_input.strip():
            return None


        self.session.add_history(raw_input)

        try:

            plan = PipelineParser.parse(raw_input)

        except ValueError as error:

            return f"Error: Invalid syntax: {error}"

        if plan.is_compound:

            try:

                return self.pipeline_executor.execute(plan)

            except (OSError, ValueError, TypeError) as error:

                return f"Error: {error}"

        try:
            name, arguments = parse_command(raw_input)
        except ValueError as error:
            return f"Error: {error}"

        if name is None:
            return None

        try:
            name, arguments = AliasResolver.expand(
                name,
                arguments,
                self.session.aliases
            )
        except (ValueError, TypeError) as error:
            return f"Error: {error}"

        if not self.registry.exists(name):
            suggestions = get_close_matches(
                name,
                self.registry.list_commands(),
                n=1,
                cutoff=0.6
            )

            message = f"Unknown command: {name}"

            if suggestions:
                message += (
                    f"\nDid you mean '{suggestions[0]}'?"
                )

            return message

        try:
            return self.registry.execute(name, arguments)

        except (OSError, ValueError, TypeError) as error:
            return f"Error: {error}"

    def _echo(self, args):
        return " ".join(args)


    def _help(self, args):

        renderer = HelpRenderer(self.registry)

        if not args:
            return renderer.render()

        if len(args) != 1:
            return "Usage: help [command]"

        return renderer.detail(args[0])

    def _exit(self, args):
        self.session.stop()
        return "Goodbye, explorer!"

    def _history(self, args):
        return "\n".join(
            f"{index:>4}  {command}"
            for index, command in enumerate(
                self.session.get_history(), start=1
            )
        )

    def _pwd(self, args):
        return self.session.current_directory

    def _whoami(self, args):
        return self.session.username

    def _date(self, args):
        return datetime.now().strftime("%Y-%m-%d")

    def _time(self, args):
        return datetime.now().strftime("%H:%M:%S")

    def _uptime(self, args):
        seconds = int(self.session.get_uptime())
        return f"Session uptime: {seconds} seconds"

    def _version(self, args):
        version = self.session.environment["VERSION"]
        return f"MOXYSHELL v{version}"

    def run(self):
        renderer = self.terminal_commands.renderer
        output_renderer = OutputRenderer(renderer)
        line_editor = InteractiveLineEditor(self)

        print(StartupBanner.render(
            renderer,
            self.session,
            len(self.registry.list_commands())
        ))

        while self.session.running:
            try:
                raw_input = line_editor.read(
                    render_prompt(renderer, self.session)
                )

                result = self.execute(raw_input)

                if result is not None:
                    print(output_renderer.render(
                        raw_input,
                        result,
                        self.session.theme
                    ))

            except KeyboardInterrupt:
                print("\nUse 'exit' to close MOXYSHELL.")

            except EOFError:
                self.session.stop()
                print("\nGoodbye, explorer!")
