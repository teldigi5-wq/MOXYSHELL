from dataclasses import dataclass
from random import Random
from types import MappingProxyType

from moxyshell.services.moxyai.models import Intent


@dataclass(frozen=True)
class KnowledgeEntry:
    title: str
    description: str
    syntax: str = ""
    examples: tuple[str, ...] = ()
    suggestions: tuple[str, ...] = ()

    def render(self):
        lines = [self.title, "", self.description]

        if self.syntax:
            lines.extend(["", f"Syntax: {self.syntax}"])

        if self.examples:
            lines.extend(["", "Examples:"])
            lines.extend(
                f"  {example}"
                for example in self.examples
            )

        return "\n".join(lines)


COMMAND_DATA = {
    "ls": (
        "List virtual directory contents.",
        "ls [path]",
        ("ls", "ls /downloads")
    ),
    "mkdir": (
        "Create a virtual directory. Use -p to create missing parents.",
        "mkdir [-p] <path>",
        ("mkdir projects", "mkdir -p /projects/demo/src")
    ),
    "touch": (
        "Create an empty virtual file or update its modification time.",
        "touch <file>",
        ("touch notes.txt",)
    ),
    "cat": (
        "Read the contents of a virtual file.",
        "cat <file>",
        ("cat /home/guest/welcome.txt",)
    ),
    "cd": (
        "Change the virtual working directory. Without arguments, return home.",
        "cd [path]",
        ("cd /projects", "cd ..", "cd ~")
    ),
    "pwd": (
        "Display the current virtual working directory.",
        "pwd",
        ("pwd",)
    ),
    "write": (
        "Write text to a virtual file, replacing existing contents.",
        "write <file> <content>",
        ('write notes.txt "Hello Mozilla"',)
    ),
    "append": (
        "Append text to a virtual file without replacing its contents.",
        "append <file> <content>",
        ('append notes.txt " More text"',)
    ),
    "rm": (
        "Remove a virtual file. Use -r for directories. Review the path first.",
        "rm [-r] <path>",
        ("rm notes.txt", "rm -r /projects/demo")
    ),
    "rmdir": (
        "Remove an empty virtual directory.",
        "rmdir <directory>",
        ("rmdir empty-folder",)
    ),
    "cp": (
        "Copy a virtual file or directory to a new explicit destination. Existing destinations are protected.",
        "cp [-r] <source> <destination>",
        ("cp notes.txt backup.txt", "cp -r demo demo-copy")
    ),
    "mv": (
        "Move or rename a virtual file or directory. Existing destinations are protected.",
        "mv <source> <destination>",
        ("mv notes.txt renamed.txt",)
    ),
    "tree": (
        "Display the virtual directory hierarchy.",
        "tree [path]",
        ("tree", "tree /")
    ),
    "stat": (
        "Display virtual file or directory metadata.",
        "stat <path>",
        ("stat notes.txt",)
    ),
    "du": (
        "Display actual virtual content size in bytes, not simulated download size.",
        "du [path]",
        ("du /downloads",)
    ),
    "echo": (
        "Display text in the shell.",
        "echo <text>",
        ('echo "Hello Mozilla"',)
    ),
    "help": (
        "List commands by category or inspect detailed usage.",
        "help [command]",
        ("help", "help mkdir", "help download")
    ),
    "history": (
        "Display commands entered during the current shell session.",
        "history",
        ("history",)
    ),
    "exit": (
        "End the current MOXYSHELL session.",
        "exit",
        ("exit",)
    ),
    "whoami": (
        "Display the current virtual username.",
        "whoami",
        ("whoami",)
    ),
    "date": (
        "Display the current local date.",
        "date",
        ("date",)
    ),
    "time": (
        "Display the current local time.",
        "time",
        ("time",)
    ),
    "uptime": (
        "Display the duration of the current shell session.",
        "uptime",
        ("uptime",)
    ),
    "version": (
        "Display the MOXYSHELL version.",
        "version",
        ("version",)
    ),
    "download": (
        "Simulate an offline download between 0.1 and 500 MB. "
        "The default is 25 MB. Press Ctrl+C to cancel. "
        "No real network transfer occurs.",
        "download <filename> [size_mb]",
        ("download mozkit.zip 25", 'download "demo file.zip" 50')
    ),
    "downloads": (
        "List entries in the virtual download directory.",
        "downloads",
        ("downloads",)
    ),
    "download-history": (
        "Display completed and cancelled simulated transfers.",
        "download-history",
        ("download-history",)
    ),




    "alias": (
        "Create, list or inspect session-local command shortcuts. "
        "Aliases cannot replace built-in commands.",
        "alias [name] [command]",
        (
            "alias",
            "alias ll ls",
            'alias projects "cd /projects"',
            "alias ll"
        )
    ),
    "unalias": (
        "Remove a command alias from the current shell session.",
        "unalias <name>",
        ("unalias ll",)
    ),


    "save": (
        "Save virtual files, directories, metadata, current "
        "directory, aliases and theme to a local JSON snapshot. "
        "Replaces the previous snapshot. History is not saved.",
        "save",
        ("save",)
    ),
    "load": (
        "Preview or restore the saved virtual workspace. "
        "Restoration replaces the current virtual filesystem. "
        "Use --yes to confirm.",
        "load [--yes]",
        (
            "load",
            "load --yes"
        )
    ),
    "state": (
        "Inspect local workspace persistence, snapshot version, "
        "storage size and saved preferences. "
        "Persistence is manual and unencrypted.",
        "state",
        ("state",)
    ),


    "grep": (
        "Filter lines containing literal text. Supports "
        "case-insensitive, numbered and inverted matching. "
        "Accepts a virtual file or piped input.",
        "grep [-i] [-n] [-v] <pattern> [file]",
        (
            "grep Mozilla notes.txt",
            "grep -i -n mozilla notes.txt",
            "cat notes.txt | grep Mozilla",
            "grep Mozilla < notes.txt"
        )
    ),
    "find": (
        "Recursively locate virtual files and directories. "
        "Supports wildcard filename matching.",
        "find [path] [-name pattern]",
        (
            "find /projects",
            'find /projects -name "*.py"',
            'find / -name "*.txt"'
        )
    ),
    "head": (
        "Display the first ten lines by default. "
        "Use -n to select the number of lines.",
        "head [-n count] [file]",
        (
            "head notes.txt",
            "head -n 5 notes.txt",
            "cat notes.txt | head -n 3"
        )
    ),
    "tail": (
        "Display the last ten lines by default. "
        "Use -n to select the number of lines.",
        "tail [-n count] [file]",
        (
            "tail notes.txt",
            "tail -n 5 notes.txt",
            "cat notes.txt | tail -n 3"
        )
    ),
    "wc": (
        "Count newline characters, words and UTF-8 bytes. "
        "Use -l, -w or -c to display one statistic.",
        "wc [-l|-w|-c] [file]",
        (
            "wc notes.txt",
            "wc -l notes.txt",
            "ls | wc -l",
            "wc -l < notes.txt"
        )
    ),


    "tutorial": (
        "Launch MOXY ACADEMY interactive terminal training. "
        "Complete eight practical lessons inside an isolated "
        "virtual workspace without modifying existing files.",
        "tutorial [start|list|help]",
        (
            "tutorial",
            "tutorial start",
            "tutorial list",
            "tutorial help"
        )
    ),


    "sort": (
        "Sort virtual text lines. Supports reverse "
        "sorting and removal of duplicate lines.",
        "sort [-r] [-u] [file]",
        (
            "sort names.txt",
            "sort -r names.txt",
            "sort -u names.txt",
            "cat names.txt | sort"
        )
    ),
    "uniq": (
        "Filter consecutive duplicate lines. "
        "Use -c to count occurrences.",
        "uniq [-c] [file]",
        (
            "uniq names.txt",
            "uniq -c names.txt",
            "sort names.txt | uniq -c"
        )
    ),
    "cut": (
        "Extract delimiter-separated fields using "
        "one-based field numbers or inclusive ranges.",
        "cut -d <delimiter> -f <fields> [file]",
        (
            'cut -d "," -f 1 data.csv',
            'cut -d "," -f 1,3 data.csv',
            'cut -d "," -f 2-4 data.csv'
        )
    ),
    "rev": (
        "Reverse the characters in each line "
        "of a virtual text file or piped input.",
        "rev [file]",
        (
            "rev notes.txt",
            "echo Mozilla | rev",
            "rev < notes.txt"
        )
    ),


    "tee": (
        "Write piped or redirected input into a virtual "
        "file while forwarding the original text stream. "
        "Use -a to append instead of replacing content.",
        "tee [-a] <file>",
        (
            "echo Mozilla | tee notes.txt",
            "echo Firefox | tee -a notes.txt",
            "sort names.txt | tee sorted.txt | uniq",
            "tee copy.txt < notes.txt"
        )
    ),


    "basename": (
        "Extract the final component of a virtual path "
        "without accessing the physical filesystem.",
        "basename <path>",
        (
            "basename /projects/main.py",
            "basename /projects/demo/"
        )
    ),
    "dirname": (
        "Extract the parent component of a virtual path "
        "without checking whether it exists.",
        "dirname <path>",
        (
            "dirname /projects/main.py",
            "dirname welcome.txt"
        )
    ),
    "which": (
        "Identify a registered MOXYSHELL built-in command "
        "or display a session-local alias expansion.",
        "which <command>",
        (
            "which moxyai",
            "which ls",
            "which ll"
        )
    ),
    "env": (
        "Display virtual session environment variables. "
        "Physical operating system variables are not exposed.",
        "env [variable]",
        (
            "env",
            "env VERSION",
            "env MODE",
            "env SHELL"
        )
    ),
    "clear-history": (
        "Clear command history in the current session. "
        "Explicit confirmation is required. "
        "Virtual files and assistant memory are unaffected.",
        "clear-history --yes",
        (
            "clear-history",
            "clear-history --yes"
        )
    ),


    "calc": (
        "Evaluate arithmetic and advanced numerical mathematics "
        "offline. Scientific mode supports large integers, "
        "high-precision decimals, trigonometry, logarithms, "
        "statistics, factorials and combinatorics. "
        "No arbitrary Python execution is permitted.",
        "calc [--scientific] [--precision digits] <expression>",
        (
            "calc 10 + 20",
            "calc (25 + 75) * 4",
            "calc 2 ** 10",
            "calc --scientific factorial(100)",
            "calc --scientific sin(45)",
            "calc --scientific sqrt(987654321)",
            "calc --scientific mean(10,20,30)",
            "calc --precision 100 1 / 7",
            "calc --help"
        )
    ),

    "clear": (
        "Clear the visible terminal screen without deleting "
        "virtual files or command history.",
        "clear",
        ("clear",)
    ),
    "theme": (
        "List or select one of six terminal color themes. "
        "Theme selection applies to the current shell session.",
        "theme [name]",
        (
            "theme",
            "theme ember",
            "theme midnight",
            "theme arctic",
            "theme forest",
            "theme violet",
            "theme default"
        )
    ),

    "mozkit": (
        "Provision virtual workspaces using bundled TOML presets. "
        "Inspired by SLIIT Mozilla's MozKit. "
        "No physical software installation takes place.",
        "mozkit [list | inspect | plan | apply | info | help]",
        (
            "mozkit list",
            "mozkit inspect developer",
            "mozkit plan developer",
            "mozkit apply developer",
            "mozkit info"
        )
    ),

    "moxyai": (
        "Launch the offline rule-based assistant, ask questions "
        "or enter interactive conversation mode. "
        "No external AI service is used.",
        "moxyai [question | ask | chat | help]",
        (
            'moxyai "How do I use mkdir?"',
            'moxyai ask "Where am I?"',
            "moxyai chat",
            "moxyai help"
        )
    ),
    "moxyai-mode": (
        "View or switch assistant personalities. Available modes "
        "are MOXY, ARCHITECT, SENTINEL, EXPLORER and NOVA.",
        "moxyai-mode [personality]",
        (
            "moxyai-mode",
            "moxyai-mode architect",
            "moxyai-mode sentinel",
            "moxyai-mode explorer",
            "moxyai-mode nova",
            "moxyai-mode moxy"
        )
    ),
    "moxyai-history": (
        "Display recorded assistant conversations from the current "
        "session. Conversation memory is stored locally in memory.",
        "moxyai-history",
        ("moxyai-history", "moxyai memory")
    ),
    "moxyai-reset": (
        "Clear assistant conversation memory and restore the "
        "default MOXY personality. Virtual files are unaffected.",
        "moxyai-reset",
        ("moxyai-reset", "moxyai reset")
    ),
    "moxyai-info": (
        "Display assistant version, simulation mode, personalities, "
        "supported intents, knowledge coverage and memory capacity.",
        "moxyai-info",
        ("moxyai-info", "moxyai info")
    ),

    "download-info": (
        "Display simulated download engine information and limits.",
        "download-info",
        ("download-info",)
    ),
}


COMMANDS = MappingProxyType({
    name: KnowledgeEntry(
        title=f"Command: {name}",
        description=data[0],
        syntax=data[1],
        examples=data[2]
    )
    for name, data in COMMAND_DATA.items()
})


TOPICS = MappingProxyType({

    Intent.HELP: KnowledgeEntry(
        "MOXYSHELL assistance",
        "Ask about shell commands, virtual files, simulated downloads, "
        "programming, security or Mozilla.",
        suggestions=("help", "tree /", "download-info")
    ),

    Intent.FILESYSTEM: KnowledgeEntry(
        "Virtual filesystem",
        "MOXYSHELL stores virtual files and directories in memory. "
        "Use forward slashes for paths. These operations do not "
        "modify your real computer files.",
        examples=(
            "mkdir projects",
            "cd projects",
            "touch notes.txt",
            'write notes.txt "Hello Mozilla"',
            "cat notes.txt"
        ),
        suggestions=("ls", "tree", "pwd")
    ),

    Intent.DOWNLOAD: KnowledgeEntry(
        "Simulated downloads",
        "Downloads are offline simulations with progress, speed, "
        "ETA and cancellation. Completed transfers create lightweight "
        "virtual records under /downloads.",
        examples=(
            "download mozkit.zip 25",
            "downloads",
            "download-history"
        ),
        suggestions=("download-info", "ls /downloads")
    ),

    Intent.SYSTEM_STATUS: KnowledgeEntry(
        "Shell status",
        "Use shell commands to inspect your current virtual session. "
        "Live contextual status will be supplied by the context layer.",
        suggestions=("whoami", "pwd", "uptime", "version")
    ),

    Intent.SECURITY: KnowledgeEntry(
        "Security fundamentals",
        "Use unique passwords, enable multi-factor authentication, "
        "validate inputs, keep software updated and apply least privilege. "
        "Never share credentials with an assistant.",
        suggestions=("help",)
    ),

    Intent.PROGRAMMING: KnowledgeEntry(
        "Programming fundamentals",
        "Break problems into smaller functions, validate inputs, "
        "handle exceptions and write repeatable tests. "
        "Prefer readable code and clear responsibilities.",
        examples=(
            "Python: def greet(name): return 'Hello ' + name",
            "Testing: python -m unittest discover -s tests"
        )
    ),

    Intent.MOZILLA: KnowledgeEntry(
        "Mozilla and the open web",
        "Mozilla promotes an open and accessible internet. "
        "Firefox is its open-source web browser. "
        "Open-source development encourages collaboration, "
        "transparency and community participation."
    ),

    Intent.MOZKIT: KnowledgeEntry(
        "MozKit",
        "MozKit is referenced by the SLIIT Mozilla coding challenge. "
        "MOXYSHELL plans a small simulated tribute to the project. "
        "The official project's implementation has not been verified."
    ),

    Intent.PERSONALITY: KnowledgeEntry(
        "Assistant personalities",
        "MoxyAI supports MOXY, ARCHITECT, SENTINEL, EXPLORER and NOVA. "
        "Personalities change response presentation, not factual knowledge."
    ),

    Intent.MEMORY: KnowledgeEntry(
        "Conversation memory",
        "Conversation memory is stored in the current shell session. "
        "It requires no cloud storage and is cleared on reset."
    ),
})


RANDOM_RESPONSES = MappingProxyType({

    Intent.MOTIVATION: (
        "Build one working feature at a time. Progress compounds.",
        "A failed test is information. Investigate, correct and improve.",
        "Consistency matters more than a perfect first attempt.",
        "Understand what you build. Knowledge outlasts the project.",
        "Work with focus, test carefully and make time to recover."
    ),

    Intent.JOKE: (
        "Why did the programmer use glasses? To improve C#.",
        "A programmer's favorite place to relax? The cache.",
        "My virtual filesystem has trust issues. It checks every path.",
        "The download was imaginary, but the progress bar was committed.",
        "Why did the function leave early? It had a return statement."
    ),

    Intent.THANKS: (
        "You're welcome, explorer!",
        "Happy to help. Keep learning!",
        "Anytime. Your next command awaits."
    ),
})


class KnowledgeBase:

    def __init__(self, seed=None):
        self._random = Random(seed)
        self._last = {}

    @property
    def command_count(self):
        return len(COMMANDS)

    @property
    def topic_count(self):
        return len(TOPICS)

    def list_commands(self):
        return tuple(sorted(COMMANDS))

    def get_command(self, name):

        if not isinstance(name, str):
            raise TypeError("Command name must be a string")

        return COMMANDS.get(name.strip().lower())

    def get_topic(self, intent):

        if not isinstance(intent, Intent):
            raise TypeError("Expected an Intent")

        return TOPICS.get(intent)

    def random_response(self, intent):

        if not isinstance(intent, Intent):
            raise TypeError("Expected an Intent")

        options = RANDOM_RESPONSES.get(intent)

        if not options:
            return None

        previous = self._last.get(intent)

        candidates = tuple(
            text for text in options
            if text != previous
        )

        response = self._random.choice(
            candidates or options
        )

        self._last[intent] = response

        return response

    def lookup(self, match):

        if match.intent == Intent.COMMAND_HELP:
            if match.target is None:
                return None
            return self.get_command(match.target)

        return self.get_topic(match.intent)

    def answer(self, match):

        entry = self.lookup(match)

        if entry is not None:
            return entry.render()

        return self.random_response(match.intent)
