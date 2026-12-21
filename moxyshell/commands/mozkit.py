
from moxyshell.services.mozkit.engine import MozKitEngine


class MozKitCommands:

    def __init__(self, shell):

        self.shell = shell
        self.engine = MozKitEngine(shell.fs)

    def register(self, registry):

        registry.register(
            "mozkit",
            self.execute,
            "Provision virtual workspaces using TOML presets"
        )

    @staticmethod
    def help_text():

        return "\n".join((
            "MOZKIT - Virtual Workspace Provisioning",
            "",
            "Usage:",
            "  mozkit list",
            "  mozkit inspect <preset>",
            "  mozkit plan <preset>",
            "  mozkit apply <preset>",
            "  mozkit info",
            "  mozkit help",
            "",
            "Inspired by MozKit from SLIIT Mozilla.",
            "All workspace operations are virtual.",
            "No real packages are installed."
        ))

    def overview(self):

        return "\n".join((
            " __  __  ___  ____  _  _____ _____ ",
            "|  \\/  |/ _ \\|_  /| |/ /_ _|_   _|",
            "| |\\/| | | | | / / | ' / | |  | |  ",
            "| |  | | |_| |/ /_ | . \\ | |  | |  ",
            "|_|  |_|\\___//____||_|\\_\\___| |_|  ",
            "",
            "MOXYSHELL Workspace Provisioner",
            "Inspired by SLIIT Mozilla's MozKit.",
            "",
            f"Available presets: {self.engine.preset_count}",
            "Configuration: TOML",
            "Mode: Offline virtual simulation",
            "",
            "Use 'mozkit list' to explore presets.",
            "Use 'mozkit help' for instructions."
        ))

    def list_presets(self):

        lines = [
            "AVAILABLE WORKSPACE PRESETS",
            ""
        ]

        for preset in self.engine.list_presets():

            lines.append(
                f"  {preset.name:<14} {preset.title}"
            )

            lines.append(
                f"    {preset.description}"
            )

            lines.append(
                f"    Templates: {preset.file_count}"
            )

            lines.append("")

        return "\n".join(lines).rstrip()

    def inspect(self, name):

        preset = self.engine.get_preset(name)

        lines = [
            f"PRESET: {preset.name.upper()}",
            "",
            f"Title: {preset.title}",
            f"Description: {preset.description}",
            f"Destination: {preset.workspace_path}",
            "",
            "Included templates:"
        ]

        for filename, content in preset.files:

            size = len(content.encode("utf-8"))

            lines.append(
                f"  {filename:<22} {size} bytes"
            )

        return "\n".join(lines)

    def plan(self, name):

        plan = self.engine.plan(name)

        lines = [
            "MOZKIT PROVISIONING PLAN",
            "",
            f"Preset: {plan['preset']}",
            f"Destination: {plan['destination']}",
            "",
            "Planned operations:",
            f"  MKDIR {plan['destination']}"
        ]

        for path in plan["files"]:
            lines.append(f"  CREATE {path}")

        lines.append("")

        if plan["already_exists"]:
            lines.append(
                "[BLOCKED] Destination already exists."
            )
        else:
            lines.append(
                "[READY] Workspace can be provisioned."
            )

        lines.append(
            "Preview only. No changes applied."
        )

        return "\n".join(lines)

    def apply(self, name):

        try:
            result = self.engine.apply(name)

        except KeyboardInterrupt:
            return (
                "[CANCELLED] Provisioning interrupted."
            )

        preset = self.engine.get_preset(name)

        lines = [
            "MOZKIT WORKSPACE PROVISIONING",
            "",
            f"[OK] Created {result['destination']}"
        ]

        for filename, _ in preset.files:
            lines.append(f"[OK] Created {filename}")

        lines.extend((
            "",
            "[COMPLETE] Workspace ready.",
            f"Files created: {result['files_created']}",
            f"Location: {result['destination']}",
            "",
            "Enter workspace:",
            f"  cd {result['destination']}",
            "",
            "No physical files or packages installed."
        ))

        return "\n".join(lines)

    def info(self):

        lines = [
            "MOZKIT PROJECT INFORMATION",
            ""
        ]

        for key, value in self.engine.info().items():

            label = key.replace("_", " ").title()

            lines.append(f"{label}: {value}")

        return "\n".join(lines)

    def execute(self, args):

        if not args:
            return self.overview()

        action = args[0].lower()
        remaining = args[1:]

        if action in ("help", "-h", "--help"):
            return self.help_text()

        if action in ("list", "info"):

            if remaining:
                return f"Usage: mozkit {action}"

            if action == "list":
                return self.list_presets()

            return self.info()

        handlers = {
            "inspect": self.inspect,
            "plan": self.plan,
            "apply": self.apply
        }

        if action not in handlers:
            return (
                f"Unknown MozKit action: {action}\n"
                "Use 'mozkit help' for instructions."
            )

        if len(remaining) != 1:
            return f"Usage: mozkit {action} <preset>"

        return handlers[action](remaining[0])
