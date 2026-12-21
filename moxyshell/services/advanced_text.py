from itertools import groupby


class AdvancedTextEngine:

    MAX_FIELDS = 10000

    @staticmethod
    def lines(content):

        if not isinstance(content, str):

            raise TypeError(
                "Text content must be a string"
            )

        if not content:
            return []

        lines = content.replace("\r\n", "\n").split("\n")

        if lines[-1] == "":
            lines.pop()

        return lines

    @staticmethod
    def render(lines):

        return "".join(
            line + "\n"
            for line in lines
        )

    @classmethod
    def sort(
        cls,
        content,
        reverse=False,
        unique=False
    ):

        lines = sorted(
            cls.lines(content),
            reverse=reverse
        )

        if unique:

            lines = list(
                dict.fromkeys(lines)
            )

        return cls.render(lines)

    @classmethod
    def uniq(cls, content, count=False):

        output = []

        for line, group in groupby(
            cls.lines(content)
        ):

            occurrences = sum(
                1 for _ in group
            )

            if count:

                output.append(
                    f"{occurrences} {line}"
                )

            else:

                output.append(line)

        return cls.render(output)

    @classmethod
    def parse_fields(cls, selection):

        if not isinstance(selection, str):

            raise TypeError(
                "Field selection must be a string"
            )

        if not selection:

            raise ValueError(
                "Field selection cannot be empty"
            )

        selected = set()

        for token in selection.split(","):

            parts = token.split("-")

            if len(parts) not in (1, 2):

                raise ValueError(
                    "Invalid field selection"
                )

            if any(
                not part.isascii()
                or not part.isdigit()
                or len(part) > 5
                for part in parts
            ):

                raise ValueError(
                    "Invalid field number"
                )

            start = int(parts[0])
            end = int(parts[-1])

            if (
                start < 1
                or end < start
                or end > cls.MAX_FIELDS
            ):

                raise ValueError(
                    "Field selection is out of range"
                )

            selected.update(
                range(start, end + 1)
            )

        return tuple(sorted(selected))

    @classmethod
    def cut(
        cls,
        content,
        delimiter,
        fields
    ):

        if (
            not isinstance(delimiter, str)
            or len(delimiter) != 1
            or delimiter in "\r\n\x00"
        ):

            raise ValueError(
                "Delimiter must be one valid character"
            )

        selected = cls.parse_fields(fields)

        output = []

        for line in cls.lines(content):

            if delimiter not in line:

                output.append(line)

                continue

            columns = line.split(delimiter)

            extracted = [
                columns[index - 1]
                for index in selected
                if index <= len(columns)
            ]

            output.append(
                delimiter.join(extracted)
            )

        return cls.render(output)

    @classmethod
    def rev(cls, content):

        return cls.render(
            line[::-1]
            for line in cls.lines(content)
        )
