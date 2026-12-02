"""Default TFT HUD Regions of Interest (normalized, calibrated for 1366x768) and JSON loader."""

from dataclasses import dataclass
import json
from pathlib import Path
import numpy as np

from tft_coach.models import ROI


@dataclass(frozen=True)
class ROISet:
    """Collection of HUD regions extracted from each frame."""

    stage: ROI
    gold: ROI
    level: ROI
    hp: ROI
    shop_slots: tuple[ROI, ...]

    def all_rois(self) -> list[ROI]:
        return [self.stage, self.gold, self.level, self.hp, *self.shop_slots]

    def crop(self, frame: np.ndarray, roi: ROI) -> np.ndarray:
        """Slice an image crop for the given normalized ROI."""
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = roi.to_pixels(w, h)
        return frame[y1:y2, x1:x2]


# Calibrated for 1366x768 Windows 10/11 windowed mode (with title bar + taskbar visible).
# Use `tft-calibrate` on a new screenshot if you switch to Borderless mode.
DEFAULT_ROIS_1366X768 = ROISet(
    stage=ROI(name="stage", x=0.382, y=0.008, w=0.065, h=0.042),
    gold=ROI(name="gold", x=0.498, y=0.762, w=0.062, h=0.036),
    level=ROI(name="level", x=0.198, y=0.760, w=0.055, h=0.036),
    hp=ROI(name="hp", x=0.922, y=0.642, w=0.048, h=0.045),
    shop_slots=tuple(
        ROI(name=f"shop_{i}", x=0.300 + i * 0.096, y=0.800, w=0.093, h=0.130)
        for i in range(5)
    ),
)


def load_rois(override_path: Path | None = None) -> ROISet:
    """Load ROIs from a JSON calibration file if provided, otherwise return 1366x768 defaults."""
    if override_path is None or not override_path.exists():
        return DEFAULT_ROIS_1366X768

    raw = json.loads(override_path.read_text(encoding="utf-8"))
    return ROISet(
        stage=ROI(name="stage", **raw["stage"]),
        gold=ROI(name="gold", **raw["gold"]),
        level=ROI(name="level", **raw["level"]),
        hp=ROI(name="hp", **raw["hp"]),
        shop_slots=tuple(ROI(name=f"shop_{i}", **slot) for i, slot in enumerate(raw["shop_slots"])),
    )


def save_rois(rois: ROISet, path: Path) -> None:
    """Persist an ROISet to JSON for easy manual tweaking after visual calibration."""
    payload = {
        "stage": {"x": rois.stage.x, "y": rois.stage.y, "w": rois.stage.w, "h": rois.stage.h},
        "gold": {"x": rois.gold.x, "y": rois.gold.y, "w": rois.gold.w, "h": rois.gold.h},
        "level": {"x": rois.level.x, "y": rois.level.y, "w": rois.level.w, "h": rois.level.h},
        "hp": {"x": rois.hp.x, "y": rois.hp.y, "w": rois.hp.w, "h": rois.hp.h},
        "shop_slots": [{"x": s.x, "y": s.y, "w": s.w, "h": s.h} for s in rois.shop_slots],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
