"""Low-latency network stream capture from OBS (SRT, UDP, RTSP, RTMP)."""

import os
import threading
import time
import cv2
import numpy as np

from tft_coach.capture.base import FramePacket, FrameSource


class OBSStreamSource(FrameSource):
    """Reads an OBS network stream on a background thread so `read_latest` never blocks on stale buffered frames."""

    def __init__(
        self,
        stream_url: str,
        target_size: tuple[int, int] | None = (1366, 768),
        reconnect_delay_sec: float = 2.0,
    ) -> None:
        self._stream_url = stream_url
        self._target_size = target_size
        self._reconnect_delay_sec = reconnect_delay_sec

        self._lock = threading.Lock()
        self._latest_packet: FramePacket | None = None
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def open(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        # Hint FFmpeg backend inside OpenCV to minimize buffering for live SRT/RTSP streams
        os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "fflags;nobuffer|flags;low_delay")
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._reader_loop, name="obs-stream-reader", daemon=True)
        self._thread.start()

    def _reader_loop(self) -> None:
        while not self._stop_event.is_set():
            cap = cv2.VideoCapture(self._stream_url, cv2.CAP_FFMPEG)
            if not cap.isOpened():
                cap.release()
                self._stop_event.wait(self._reconnect_delay_sec)
                continue

            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            try:
                while not self._stop_event.is_set():
                    ok, frame = cap.read()
                    if not ok or frame is None:
                        break
                    if self._target_size is not None:
                        tw, th = self._target_size
                        if frame.shape[1] != tw or frame.shape[0] != th:
                            frame = cv2.resize(frame, (tw, th), interpolation=cv2.INTER_AREA)
                    packet = FramePacket(timestamp=time.monotonic(), frame=frame)
                    with self._lock:
                        self._latest_packet = packet
            finally:
                cap.release()

            if not self._stop_event.is_set():
                self._stop_event.wait(self._reconnect_delay_sec)

    def read_latest(self) -> FramePacket | None:
        with self._lock:
            packet = self._latest_packet
            self._latest_packet = None
            return packet

    def close(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=3.0)
            self._thread = None
