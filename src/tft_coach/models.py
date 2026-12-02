"""Core domain models shared across capture, vision, coach, and output."""

from dataclasses import dataclass, field
from enum import IntEnum


class Priority(IntEnum):
    """Advice urgency; higher values interrupt or bypass normal cooldowns."""

    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


@dataclass(frozen=True)
class ROI:
    """Normalized region of interest (0.0 - 1.0) convertible to pixel bounds."""

    name: str
    x: float
    y: float
    w: float
    h: float

    def to_pixels(self, frame_w: int, frame_h: int) -> tuple[int, int, int, int]:
        """Return clamped (x1, y1, x2, y2) pixel coordinates."""
        x1 = max(0, min(frame_w - 1, int(round(self.x * frame_w))))
        y1 = max(0, min(frame_h - 1, int(round(self.y * frame_h))))
        x2 = max(x1 + 1, min(frame_w, int(round((self.x + self.w) * frame_w))))
        y2 = max(y1 + 1, min(frame_h, int(round((self.y + self.h) * frame_h))))
        return x1, y1, x2, y2


@dataclass(frozen=True)
class ShopSlot:
    """Single unit card parsed from the 5-slot TFT shop."""

    index: int
    champion_name: str | None = None
    cost: int | None = None
    raw_text: str = ""
    confidence: float = 0.0


@dataclass
class GameState:
    """Structured snapshot of the visible TFT state at a point in time."""

    timestamp: float
    stage: str | None = None
    hp: int | None = None
    gold: int | None = None
    level: int | None = None
    shop: list[ShopSlot] = field(default_factory=list)
    augments_visible: list[str] = field(default_factory=list)

    def shop_names(self) -> list[str]:
        """Return recognized champion names currently in the shop."""
        return [slot.champion_name for slot in self.shop if slot.champion_name]


@dataclass(frozen=True)
class AdviceEvent:
    """Actionable coaching message queued for Discord TTS and text output."""

    key: str
    speech_text: str
    detail_text: str | None = None
    priority: Priority = Priority.NORMAL
    created_at: float = 0.0
    ttl_sec: float = 6.0
