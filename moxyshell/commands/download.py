
from moxyshell.services.download import DownloadEngine
from moxyshell.core.limits import MAX_DOWNLOAD_HISTORY
from moxyshell.ui.progress import ProgressRenderer


class DownloadCommands:

    def __init__(self, shell, engine=None, renderer=None):
        self.shell = shell
        self.fs = shell.fs

        self.engine = (
            DownloadEngine()
            if engine is None
            else engine
        )

        self.renderer = (
            ProgressRenderer(
                theme_provider=lambda: self.shell.session.theme
            )
            if renderer is None
            else renderer
        )

    def register(self, registry):
        commands = [
            (
                "download",
                self.download,
                "Simulate a virtual file download"
            ),
            (
                "downloads",
                self.downloads,
                "List downloaded virtual files"
            ),
            (
                "download-history",
                self.history,
                "Display simulated transfer history"
            ),
            (
                "download-info",
                self.info,
                "Display download engine information"
            ),
        ]

        for name, handler, description in commands:
            registry.register(
                name,
                handler,
                description
            )

    def download(self, args):
        if not 1 <= len(args) <= 2:
            return "Usage: download <filename> [size_mb]"

        filename = self.engine.validate_filename(
            args[0]
        )

        size = self.engine.validate_size(
            args[1] if len(args) == 2 else 25.0
        )

        destination = f"/downloads/{filename}"

        if self.fs.exists(destination):
            return (
                f"Error: Download already exists: "
                f"{filename}"
            )

        self.fs.mkdir(
            "/downloads",
            parents=True
        )

        self.renderer.start(filename, size)

        result = self.engine.simulate(
            filename,
            size,
            on_progress=self.renderer.render
        )

        self.renderer.finish(result)

        if result.cancelled:
            return (
                "[CANCELLED] No virtual file created."
            )

        if not result.completed:
            return "Error: Transfer did not complete."

        content = "\n".join([
            "MOXYSHELL VIRTUAL DOWNLOAD",
            "Mode: Offline simulation",
            f"Filename: {result.filename}",
            f"Simulated size: {result.total_mb:.2f} MB",
            f"Duration: {result.elapsed_seconds:.2f}s",
            f"Average speed: {result.average_speed:.2f} MB/s",
            f"Timestamp: {result.timestamp}",
            "Status: completed",
            "This is a virtual file record.",
            "No real network transfer occurred.",
        ])

        self.fs.write_file(
            destination,
            content
        )

        return f"[SAVED] {destination}"

    def downloads(self, args):
        if args:
            return "Usage: downloads"

        if not self.fs.exists("/downloads"):
            return "No virtual downloads available."

        names = self.fs.list_directory(
            "/downloads"
        )

        if not names:
            return "No virtual downloads available."

        lines = ["Virtual downloads:", ""]

        for name in names:
            node = self.fs.resolve(
                f"/downloads/{name}"
            )

            suffix = "/" if node.is_directory else ""

            lines.append(f"  {name}{suffix}")

        return "\n".join(lines)

    def history(self, args):
        if args:
            return "Usage: download-history"

        records = self.engine.get_history()

        if not records:
            return "No download history available."

        lines = ["Download history:", ""]

        for index, record in enumerate(
            records,
            start=1
        ):
            lines.append(
                f"{index:>3}. "
                f"{record.filename} | "
                f"{record.status.upper()} | "
                f"{record.downloaded_mb:.2f}/"
                f"{record.total_mb:.2f} MB | "
                f"{record.elapsed_seconds:.2f}s"
            )

        return "\n".join(lines)

    def info(self, args):
        if args:
            return "Usage: download-info"

        return "\n".join([
            "MOXYSHELL DOWNLOAD ENGINE",
            "",
            "Engine version : 1.0",
            "Mode           : Offline simulation",
            "Repository     : Virtual",
            "Default size   : 25.00 MB",
            "Minimum size   : 0.10 MB",
            "Maximum size   : 500.00 MB",
            "Destination    : /downloads",
            "Cancellation   : Ctrl+C",
            "Overwrite      : Disabled",
            "Network usage  : None",
            f"History limit  : {MAX_DOWNLOAD_HISTORY} latest transfers",
            "Dependencies   : Python standard library",
        ])
