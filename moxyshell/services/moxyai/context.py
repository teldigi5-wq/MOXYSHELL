from dataclasses import dataclass


@dataclass(frozen=True)
class ContextSnapshot:

    username: str
    hostname: str
    current_directory: str
    theme: str
    version: str
    uptime_seconds: int
    command_names: tuple[str, ...]
    directory_entries: tuple[str, ...]
    history_count: int
    completed_downloads: int
    cancelled_downloads: int
    downloaded_files: tuple[str, ...]
    memory_count: int
    last_question: str | None
    running: bool

    @property
    def command_count(self):
        return len(self.command_names)

    @property
    def directory_count(self):
        return len(self.directory_entries)


class ContextProvider:

    def __init__(self, shell, memory=None):
        self.shell = shell
        self.memory = memory

    def capture(self):

        session = self.shell.session
        fs = self.shell.fs

        directory = fs.resolve(session.current_directory)

        entries = tuple(
            name + ("/" if directory.get(name).is_directory else "")
            for name in directory.list_names()
        )

        records = self.shell.download_commands.engine.get_history()

        completed = tuple(
            record for record in records
            if record.completed
        )

        cancelled = tuple(
            record for record in records
            if record.cancelled
        )

        files = ()

        if fs.is_directory("/downloads"):
            files = tuple(
                name
                for name in fs.list_directory("/downloads")
                if fs.is_file(f"/downloads/{name}")
            )

        last = self.memory.last() if self.memory is not None else None

        return ContextSnapshot(
            username=session.username,
            hostname=session.hostname,
            current_directory=session.current_directory,
            theme=session.theme,
            version=session.environment.get("VERSION", "unknown"),
            uptime_seconds=int(session.get_uptime()),
            command_names=tuple(
                self.shell.registry.list_commands()
            ),
            directory_entries=entries,
            history_count=len(session.get_history()),
            completed_downloads=len(completed),
            cancelled_downloads=len(cancelled),
            downloaded_files=files,
            memory_count=(
                self.memory.count
                if self.memory is not None else 0
            ),
            last_question=last.question if last else None,
            running=session.running
        )

    def answer(self, question):

        if not isinstance(question, str):
            raise TypeError("Question must be a string")

        query = " ".join(
            question.casefold().strip().rstrip("?!").split()
        )

        if not query:
            raise ValueError("Question cannot be empty")

        context = self.capture()

        if query in (
            "where am i",
            "what is my current directory",
            "current directory",
            "show my current directory"
        ):
            return (
                f"Your current virtual directory is "
                f"{context.current_directory}."
            )

        if query in (
            "who am i",
            "what is my username",
            "current user"
        ):
            return (
                f"You are {context.username} "
                f"on {context.hostname}."
            )

        if query in (
            "what files are here",
            "list my files",
            "show current files"
        ):
            if not context.directory_entries:
                return "Your current virtual directory is empty."

            return (
                f"Entries in {context.current_directory}:\n"
                + "\n".join(
                    f"  {name}"
                    for name in context.directory_entries
                )
            )

        if query in (
            "how many commands are available",
            "how many commands",
            "command count"
        ):
            return (
                f"There are {context.command_count} "
                "registered shell commands."
            )

        if query in (
            "what have i downloaded",
            "show my downloads",
            "list my downloads"
        ):
            if not context.downloaded_files:
                return "No virtual download files are available."

            return (
                "Current virtual download files:\n"
                + "\n".join(
                    f"  {name}"
                    for name in context.downloaded_files
                )
            )

        if query in (
            "download status",
            "show download status"
        ):
            return (
                f"Completed transfers: {context.completed_downloads}\n"
                f"Cancelled transfers: {context.cancelled_downloads}"
            )

        if query in (
            "how long have i been here",
            "session uptime",
            "show uptime"
        ):
            return (
                f"Your session has been running for "
                f"{context.uptime_seconds} seconds."
            )

        if query in (
            "what was my last question",
            "what did i ask last",
            "last question"
        ):
            if context.last_question is None:
                return "There are no previous conversations."

            return (
                f"Your last question was: "
                f"{context.last_question}"
            )

        if query in (
            "how many conversations",
            "memory status",
            "conversation count"
        ):
            return (
                f"I currently retain {context.memory_count} "
                "conversation turns in session memory."
            )

        if query in (
            "what theme am i using",
            "current theme"
        ):
            return f"Your selected theme is {context.theme}."

        if query in (
            "show my system status",
            "system status",
            "shell status",
            "session status"
        ):
            return self.format_status(context)

        return None

    @staticmethod
    def format_status(context):

        return "\n".join([
            "MOXYSHELL SESSION STATUS",
            "",
            f"User: {context.username}",
            f"Host: {context.hostname}",
            f"Directory: {context.current_directory}",
            f"Theme: {context.theme}",
            f"Version: {context.version}",
            f"Uptime: {context.uptime_seconds}s",
            f"Commands: {context.command_count}",
            f"History entries: {context.history_count}",
            f"Completed downloads: {context.completed_downloads}",
            f"Cancelled downloads: {context.cancelled_downloads}",
            f"Memory turns: {context.memory_count}",
            f"Session: {'active' if context.running else 'ended'}",
            "Mode: Offline simulation"
        ])
