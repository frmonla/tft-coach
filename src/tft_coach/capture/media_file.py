"""Offline image/video frame source for testing and ROI calibration without a live match."""

from pathlib import Path
import time
import cv2

from tft_coach.capture.base import FramePacket, FrameSource


_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


class MediaFileSource(FrameSource):
    """Reads frames from a static screenshot or recorded video file."""

    def __init__(self, path: str | Path, target_size: tuple[int, int] | None = (1366, 768)) -> None:
        self._path = Path(path)
        self._target_size = target_size
        self._is_image = self._path.suffix.lower() in _IMAGE_EXTS
        self._cap: cv2.VideoCapture | None = None
        self._image_sent = False

    def open(self) -> None:
        if not self._path.exists():
            raise FileNotFoundError(f"Media file not found: {self._path}")
        if not self._is_image:
            self._cap = cv2.VideoCapture(str(self._path))
            if not self._cap.isOpened():
                raise RuntimeError(f"Could not open video file: {self._path}")
        self._image_sent = False

    def read_latest(self) -> FramePacket | None:
        if self._is_image:
            if self._image_sent:
                return None
            frame = cv2.imread(str(self._path))
            if frame is None:
                raise RuntimeError(f"Could not decode image: {self._path}")
            self._image_sent = True
        else:
            if self._cap is None:
                return None
            ok, frame = self._cap.read()
            if not ok or frame is None:
                return None

        if self._target_size is not None:
            tw, th = self._target_size
            if frame.shape[1] != tw or frame.shape[0] != th:
                frame = cv2.resize(frame, (tw, th), interpolation=cv2.INTER_AREA)
        return FramePacket(timestamp=time.monotonic(), frame=frame)

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None
