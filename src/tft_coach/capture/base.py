"""Abstract frame source interface for decoupled video ingestion."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class FramePacket:
    """Single BGR video frame paired with capture timestamp."""

    timestamp: float
    frame: np.ndarray


class FrameSource(ABC):
    """Input adapter interface (OBS network stream, capture card, local media, WGC)."""

    @abstractmethod
    def open(self) -> None:
        """Open the underlying video stream or device."""

    @abstractmethod
    def read_latest(self) -> FramePacket | None:
        """Return the newest available frame, dropping stale buffered frames if needed."""

    @abstractmethod
    def close(self) -> None:
        """Release capture resources."""

    def __enter__(self) -> "FrameSource":
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
