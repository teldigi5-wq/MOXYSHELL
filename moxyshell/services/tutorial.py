import shlex

from dataclasses import dataclass


@dataclass(frozen=True)
class TutorialLesson:

    title: str
    description: str
    command: str


LESSONS = (

    TutorialLesson(
        "Discover your location",
        "Use pwd to display your current directory.",
        "pwd"
    ),

    TutorialLesson(
        "Explore the filesystem",
        "Use ls to list virtual files and directories.",
        "ls"
    ),

    TutorialLesson(
        "Create a workspace",
        "Use mkdir to create a virtual directory.",
        "mkdir /projects/tutorial"
    ),

    TutorialLesson(
        "Navigate directories",
        "Use cd to enter your new workspace.",
        "cd /projects/tutorial"
    ),

    TutorialLesson(
        "Write your first file",
        "Redirect echo output into a virtual file.",
        'echo "Hello Mozilla" > notes.txt'
    ),

    TutorialLesson(
        "Read a virtual file",
        "Use cat to display file contents.",
        "cat notes.txt"
    ),

    TutorialLesson(
        "Append additional content",
        "Use >> to append without replacing content.",
        'echo "Open source" >> notes.txt'
    ),

    TutorialLesson(
        "Build your first pipeline",
        "Combine cat, grep and wc to process text.",
        "cat notes.txt | grep Mozilla | wc -l"
    )

)


class TutorialEngine:

    VERSION = "1.0.0"

    def __init__(self, shell_factory=None):

        self.shell_factory = shell_factory
        self.lessons = LESSONS

    def create_sandbox(self):

        if self.shell_factory is not None:
            return self.shell_factory()

        from moxyshell.core.shell import MoxyShell

        return MoxyShell()

    @property
    def lesson_count(self):

        return len(self.lessons)

    def catalog(self):

        lines = [
            "MOXY ACADEMY",
            "",
            "Available lessons:",
            ""
        ]

        for index, lesson in enumerate(
            self.lessons, start=1
        ):

            lines.append(
                f"  {index:02d}. {lesson.title}"
            )

        return "\n".join(lines)

    @staticmethod
    def matches(command, expected):

        try:

            return (
                shlex.split(command)
                == shlex.split(expected)
            )

        except ValueError:

            return False

    def run(self, input_func=None, emit=None):

        if input_func is None:
            input_func = input

        if emit is None:
            emit = print

        sandbox = self.create_sandbox()

        completed = 0
        total = self.lesson_count

        emit("")
        emit("======================================")
        emit("          M O X Y  A C A D E M Y")
        emit("         Learn. Practice. Explore.")
        emit("======================================")
        emit("")
        emit("Interactive terminal training")
        emit("Mode: isolated virtual workspace")
        emit("Your existing workspace is protected.")
        emit("")
        emit("Type hint for assistance.")
        emit("Type /exit to leave the tutorial.")
        emit("")

        try:

            for index, lesson in enumerate(
                self.lessons, start=1
            ):

                emit(
                    f"LESSON {index:02d}/{total:02d}"
                )

                emit("-" * 38)
                emit(lesson.title)
                emit(lesson.description)
                emit("")
                emit(f"Task: {lesson.command}")

                while True:

                    cwd = (
                        sandbox.session.current_directory
                    )

                    answer = input_func(
                        f"student@moxy:{cwd} $ "
                    ).strip()

                    if answer.lower() == "/exit":

                        return (
                            "[CANCELLED] Tutorial ended. "
                            f"Completed: {completed}/{total}"
                        )

                    if answer.lower() == "hint":

                        emit(
                            f"[HINT] Enter: {lesson.command}"
                        )

                        continue

                    if not answer:
                        continue

                    if not self.matches(
                        answer, lesson.command
                    ):

                        emit(
                            "[TRY AGAIN] Follow the task "
                            "or type hint."
                        )

                        continue

                    # Execute only the trusted lesson command.
                    # Never execute arbitrary tutorial input.

                    result = sandbox.execute(
                        lesson.command
                    )

                    if result is not None:

                        if str(result).startswith("Error:"):

                            emit(str(result))

                            return (
                                "[ERROR] Tutorial sandbox "
                                "could not complete the lesson."
                            )

                        emit(str(result))

                    completed += 1

                    percentage = (
                        completed * 100 // total
                    )

                    filled = completed * 20 // total

                    progress = (
                        "=" * filled
                        + "." * (20 - filled)
                    )

                    emit("[PASS] Lesson completed!")
                    emit(
                        f"[{progress}] {percentage}%"
                    )
                    emit("")

                    break

        except (KeyboardInterrupt, EOFError):

            emit("")

            return (
                "[CANCELLED] Tutorial interrupted. "
                f"Completed: {completed}/{total}"
            )

        emit("======================================")
        emit("          TRAINING COMPLETE")
        emit("======================================")
        emit("You have completed MOXY ACADEMY.")
        emit("Your original workspace is unchanged.")
        emit("")

        return (
            "[COMPLETE] Tutorial completed: "
            f"{completed}/{total} lessons."
        )
