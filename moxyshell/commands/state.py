from moxyshell.services.state import StateStore


class StateCommands:

    def __init__(self, shell, store=None):

        self.shell = shell

        self.store = (
            store if store is not None
            else StateStore()
        )

    def register(self, registry):

        registry.register(
            "save",
            self.save,
            "Save the virtual workspace"
        )

        registry.register(
            "load",
            self.load,
            "Restore a saved virtual workspace"
        )

        registry.register(
            "state",
            self.state,
            "Inspect workspace persistence"
        )

    def save(self, args):

        if args:
            return "Usage: save"

        result = self.store.save(self.shell)

        return "\n".join([
            "[COMPLETE] Workspace saved",
            "",
            f"Size       : {result['bytes']} bytes",
            f"Saved at   : {result['saved_at']}",
            "Format     : JSON",
            "Mode       : Local / Offline",
            "History    : Not persisted"
        ])

    def load(self, args):

        if args not in ([], ["--yes"]):
            return "Usage: load [--yes]"

        if not self.store.exists():
            return "Error: No saved workspace found."

        if not args:

            data = self.store.read()

            restored = self.store.validate(
                data,
                self.shell
            )

            return "\n".join([
                "WORKSPACE RESTORE PREVIEW",
                "",
                f"Nodes     : {restored['nodes']}",
                f"Directory : {restored['current_directory']}",
                f"Theme     : {restored['theme'].title()}",
                f"Aliases   : {len(restored['aliases'])}",
                "",
                "[WARNING] Unsaved workspace changes "
                "will be replaced.",
                "Run 'load --yes' to confirm restoration."
            ])

        result = self.store.load(self.shell)

        return "\n".join([
            "[COMPLETE] Workspace restored",
            "",
            f"Nodes      : {result['nodes']}",
            f"Directory  : {self.shell.session.current_directory}",
            f"Theme      : {self.shell.session.theme.title()}",
            f"Aliases    : {len(self.shell.session.aliases)}",
            "History    : Current session preserved"
        ])

    def state(self, args):

        if args:
            return "Usage: state"

        lines = [
            "WORKSPACE STATE",
            "",
            "Format       : JSON",
            f"Version      : {self.store.VERSION}",
            "Persistence  : Manual",
            "Auto-load    : Disabled",
            "Encryption   : None",
            "Network      : Not required",
            "History      : Not persisted",
            "AI memory    : Not persisted",
            ""
        ]

        if not self.store.exists():

            lines.extend([
                "Snapshot     : Not found",
                "Run 'save' to create a workspace snapshot."
            ])

            return "\n".join(lines)

        data = self.store.read()

        restored = self.store.validate(
            data,
            self.shell
        )

        lines.extend([
            "Snapshot     : Available",
            f"Saved at     : {data['saved_at']}",
            f"Saved nodes  : {restored['nodes']}",
            f"Saved theme  : {restored['theme'].title()}",
            f"Saved aliases: {len(restored['aliases'])}",
            f"Saved cwd    : {restored['current_directory']}",
            f"Size         : {self.store.path.stat().st_size} bytes"
        ])

        return "\n".join(lines)
