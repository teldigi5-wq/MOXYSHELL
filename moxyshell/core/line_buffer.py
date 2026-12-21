from dataclasses import dataclass


@dataclass
class LineBuffer:

    text: str = ""
    cursor: int = 0

    def insert(self, character):

        self.text = (
            self.text[:self.cursor]
            + character
            + self.text[self.cursor:]
        )

        self.cursor += len(character)

    def backspace(self):

        if self.cursor > 0:

            self.text = (
                self.text[:self.cursor - 1]
                + self.text[self.cursor:]
            )

            self.cursor -= 1

    def delete(self):

        if self.cursor < len(self.text):

            self.text = (
                self.text[:self.cursor]
                + self.text[self.cursor + 1:]
            )

    def left(self):

        self.cursor = max(
            0, self.cursor - 1
        )

    def right(self):

        self.cursor = min(
            len(self.text),
            self.cursor + 1
        )

    def home(self):

        self.cursor = 0

    def end(self):

        self.cursor = len(self.text)

    def replace(self, text):

        self.text = text
        self.cursor = len(text)

    def clear(self):

        self.text = ""
        self.cursor = 0
