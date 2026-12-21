from functools import partial

from moxyshell.services.text import TextEngine


class TextCommands:

    DESCRIPTIONS = {
        "grep": "Search matching lines",
        "find": "Find virtual files and directories",
        "head": "Display the first lines",
        "tail": "Display the last lines",
        "wc": "Count lines, words and bytes",
        "sort": "Sort text lines",
        "uniq": "Filter consecutive duplicate lines",
        "cut": "Extract delimiter-separated fields",
        "rev": "Reverse characters in each line",
        "tee": "Save and forward text streams"
    }

    def __init__(self, shell):

        self.shell = shell

    def register(self, registry):

        for name, description in self.DESCRIPTIONS.items():

            registry.register(
                name,
                partial(self.execute, name),
                description
            )

    def process(self, name, args, stdin=None):

        engine = TextEngine(
            self.shell.fs,
            self.shell.session.current_directory
        )

        return engine.process(
            name,
            args,
            stdin
        )

    def execute(self, name, args):

        return self.process(
            name,
            args
        ).removesuffix("\n")
