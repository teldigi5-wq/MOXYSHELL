
from collections import deque
from dataclasses import dataclass
from moxyshell.core.limits import MAX_DOWNLOAD_HISTORY
from datetime import datetime, timezone
from math import isfinite
from random import Random
from time import sleep, monotonic


@dataclass(frozen=True)
class DownloadProgress:
    filename: str
    total_mb: float
    downloaded_mb: float
    speed_mbps: float
    elapsed_seconds: float

    @property
    def percentage(self):
        return min(
            100.0,
            self.downloaded_mb / self.total_mb * 100
        )

    @property
    def remaining_mb(self):
        return max(
            0.0,
            self.total_mb - self.downloaded_mb
        )

    @property
    def eta_seconds(self):
        if self.speed_mbps <= 0:
            return 0.0

        return self.remaining_mb / self.speed_mbps


@dataclass(frozen=True)
class DownloadResult:
    filename: str
    total_mb: float
    downloaded_mb: float
    elapsed_seconds: float
    status: str
    timestamp: str

    @property
    def completed(self):
        return self.status == "completed"

    @property
    def cancelled(self):
        return self.status == "cancelled"

    @property
    def average_speed(self):
        if self.elapsed_seconds <= 0:
            return 0.0

        return self.downloaded_mb / self.elapsed_seconds


class DownloadEngine:

    MIN_SIZE_MB = 0.1
    MAX_SIZE_MB = 500.0

    def __init__(
        self,
        seed=None,
        sleeper=sleep,
        clock=monotonic
    ):
        self._random = Random(seed)
        self._sleep = sleeper
        self._clock = clock

        self._history = deque(maxlen=MAX_DOWNLOAD_HISTORY)
        self._active = False
        self._cancel_requested = False

    @property
    def active(self):
        return self._active

    def validate_filename(self, filename):
        if not isinstance(filename, str):
            raise TypeError("Filename must be a string")

        if not filename.strip():
            raise ValueError("Filename cannot be empty")

        if filename in (".", ".."):
            raise ValueError("Invalid filename")

        forbidden = '/\\:*?"<>|'

        if any(char in filename for char in forbidden):
            raise ValueError("Invalid filename character")

        if any(ord(char) < 32 for char in filename):
            raise ValueError("Invalid control character")

        if len(filename) > 128:
            raise ValueError("Filename is too long")

        return filename

    def validate_size(self, size_mb):
        if isinstance(size_mb, bool):
            raise ValueError("Invalid download size")

        try:
            size_mb = float(size_mb)

        except (TypeError, ValueError):
            raise ValueError(
                "Download size must be numeric"
            )

        if not isfinite(size_mb):
            raise ValueError("Download size must be finite")

        if not self.MIN_SIZE_MB <= size_mb <= self.MAX_SIZE_MB:
            raise ValueError(
                f"Download size must be between "
                f"{self.MIN_SIZE_MB} and "
                f"{self.MAX_SIZE_MB} MB"
            )

        return size_mb

    def cancel(self):
        if not self._active:
            return False

        self._cancel_requested = True
        return True

    def get_history(self):
        return list(self._history)

    def clear_history(self):
        self._history.clear()

    def simulate(
        self,
        filename,
        size_mb=25.0,
        on_progress=None,
        interval=0.1
    ):
        if self._active:
            raise RuntimeError(
                "A download is already active"
            )

        filename = self.validate_filename(filename)
        size_mb = self.validate_size(size_mb)

        if on_progress is not None:
            if not callable(on_progress):
                raise TypeError(
                    "Progress callback must be callable"
                )

        if (
            isinstance(interval, bool)
            or not isinstance(interval, (int, float))
            or not isfinite(interval)
            or interval <= 0
            or interval > 1
        ):
            raise ValueError(
                "Interval must be greater than 0 "
                "and no greater than 1 second"
            )

        self._active = True
        self._cancel_requested = False

        downloaded = 0.0
        status = "completed"
        started = self._clock()

        base_speed = max(2.0, size_mb / 5.0)

        try:
            while downloaded < size_mb:

                if self._cancel_requested:
                    status = "cancelled"
                    break

                speed = base_speed * self._random.uniform(
                    0.75, 1.25
                )

                remaining = size_mb - downloaded
                step_time = min(interval, remaining / speed)

                self._sleep(step_time)

                if self._cancel_requested:
                    status = "cancelled"
                    break

                downloaded = min(
                    size_mb,
                    downloaded + speed * step_time
                )

                if size_mb - downloaded < 1e-9:
                    downloaded = size_mb

                elapsed = max(
                    0.0,
                    self._clock() - started
                )

                progress = DownloadProgress(
                    filename=filename,
                    total_mb=size_mb,
                    downloaded_mb=downloaded,
                    speed_mbps=speed,
                    elapsed_seconds=elapsed
                )

                if on_progress is not None:
                    on_progress(progress)

                if (
                    self._cancel_requested
                    and downloaded < size_mb
                ):
                    status = "cancelled"
                    break

        except KeyboardInterrupt:
            if downloaded < size_mb:
                status = "cancelled"

        finally:
            self._active = False
            self._cancel_requested = False

        result = DownloadResult(
            filename=filename,
            total_mb=size_mb,
            downloaded_mb=downloaded,
            elapsed_seconds=max(
                0.0,
                self._clock() - started
            ),
            status=status,
            timestamp=datetime.now(
                timezone.utc
            ).isoformat()
        )

        self._history.append(result)

        return result
