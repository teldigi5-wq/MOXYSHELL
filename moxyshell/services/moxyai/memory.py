from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class MemoryRecord:

    sequence: int
    question: str
    answer: str
    intent: str
    personality: str

    timestamp: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class ConversationMemory:

    DEFAULT_CAPACITY = 50
    MAX_CAPACITY = 500
    MAX_QUESTION_LENGTH = 4096
    MAX_ANSWER_LENGTH = 16384

    def __init__(self, capacity=DEFAULT_CAPACITY):

        if isinstance(capacity, bool) or not isinstance(capacity, int):
            raise TypeError("Capacity must be an integer")

        if not 1 <= capacity <= self.MAX_CAPACITY:
            raise ValueError("Capacity must be between 1 and 500")

        self._capacity = capacity
        self._records = deque(maxlen=capacity)
        self._sequence = 0

    @property
    def capacity(self):
        return self._capacity

    @property
    def count(self):
        return len(self._records)

    @property
    def total_recorded(self):
        return self._sequence

    @property
    def is_empty(self):
        return not self._records

    @staticmethod
    def _validate_text(value, label, maximum):

        if not isinstance(value, str):
            raise TypeError(f"{label} must be a string")

        value = value.strip()

        if not value:
            raise ValueError(f"{label} cannot be empty")

        if len(value) > maximum:
            raise ValueError(f"{label} exceeds maximum length")

        if any(
            (ord(char) < 32 and char not in "\n\t")
            or 127 <= ord(char) <= 159
            for char in value
        ):
            raise ValueError(f"{label} contains control characters")

        return value

    @staticmethod
    def _validate_limit(limit):

        if isinstance(limit, bool) or not isinstance(limit, int):
            raise TypeError("Limit must be an integer")

        if limit < 0:
            raise ValueError("Limit cannot be negative")

        return limit

    def remember(
        self,
        question,
        answer,
        intent="unknown",
        personality="moxy"
    ):

        question = self._validate_text(
            question, "Question", self.MAX_QUESTION_LENGTH
        )

        answer = self._validate_text(
            answer, "Answer", self.MAX_ANSWER_LENGTH
        )

        intent = self._validate_text(
            intent, "Intent", 64
        ).lower()

        personality = self._validate_text(
            personality, "Personality", 64
        ).lower()

        record = MemoryRecord(
            sequence=self._sequence + 1,
            question=question,
            answer=answer,
            intent=intent,
            personality=personality
        )

        self._records.append(record)
        self._sequence += 1

        return record

    def get_history(self):
        return tuple(self._records)

    def recent(self, limit=5):

        limit = self._validate_limit(limit)

        if limit == 0:
            return ()

        return tuple(self._records)[-limit:]

    def last(self):

        if not self._records:
            return None

        return self._records[-1]

    def search(self, query, limit=10):

        query = self._validate_text(
            query, "Search query", self.MAX_QUESTION_LENGTH
        ).casefold()

        limit = self._validate_limit(limit)

        if limit == 0:
            return ()

        matches = []

        for record in reversed(self._records):

            if (
                query in record.question.casefold()
                or query in record.answer.casefold()
            ):
                matches.append(record)

                if len(matches) >= limit:
                    break

        return tuple(matches)

    def by_intent(self, intent, limit=10):

        intent = self._validate_text(
            intent, "Intent", 64
        ).lower()

        limit = self._validate_limit(limit)

        if limit == 0:
            return ()

        return tuple(
            record
            for record in reversed(self._records)
            if record.intent == intent
        )[:limit]

    def summary(self):

        return {
            "stored_turns": self.count,
            "capacity": self.capacity,
            "total_recorded": self.total_recorded,
            "evicted_turns": self.total_recorded - self.count,
            "storage": "session-local memory",
            "persistent": False
        }

    def clear(self):

        removed = self.count

        self._records.clear()
        self._sequence = 0

        return removed
