"""Fast ROI-based frame change detection to avoid redundant OCR work on static screens."""

import cv2
import numpy as np

from tft_coach.vision.rois import ROISet


class ROIChangeDetector:
    """Compares downscaled grayscale thumbnails of tracked HUD regions."""

    def __init__(self, rois: ROISet, threshold: float = 4.0) -> None:
        self._rois = rois
        self._threshold = threshold
        self._previous: dict[str, np.ndarray] = {}

    @staticmethod
    def _fingerprint(crop: np.ndarray) -> np.ndarray:
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
        return cv2.resize(gray, (32, 16), interpolation=cv2.INTER_AREA)

    def changed_regions(self, frame: np.ndarray) -> set[str]:
        """Return names of ROIs whose visual content changed beyond `threshold`."""
        changed: set[str] = set()
        for roi in self._rois.all_rois():
            crop = self._rois.crop(frame, roi)
            fp = self._fingerprint(crop)
            prev = self._previous.get(roi.name)
            if prev is None:
                changed.add(roi.name)
            else:
                diff = float(np.mean(np.abs(fp.astype(np.float32) - prev.astype(np.float32))))
                if diff >= self._threshold:
                    changed.add(roi.name)
            self._previous[roi.name] = fp
        return changed
