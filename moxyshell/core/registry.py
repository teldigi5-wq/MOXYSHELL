
class CommandRegistry:

    def __init__(self):
        self._commands = {}

    def register(self, name, handler, description=""):
        name = name.lower().strip()

        if not name:
            raise ValueError("Command name cannot be empty")

        if not callable(handler):
            raise TypeError("Command handler must be callable")

        if name in self._commands:
            raise ValueError(f"Command already registered: {name}")

        self._commands[name] = {
            "handler": handler,
            "description": description
        }

    def get(self, name):
        return self._commands.get(name.lower())

    def exists(self, name):
        return name.lower() in self._commands

    def list_commands(self):
        return sorted(self._commands.keys())

    def execute(self, name, arguments):
        command = self.get(name)

        if command is None:
            raise KeyError(f"Unknown command: {name}")

        return command["handler"](arguments)
