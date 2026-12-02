"""Video capture adapters."""

from tft_coach.capture.base import FramePacket, FrameSource
from tft_coach.capture.media_file import MediaFileSource
from tft_coach.capture.obs_stream import OBSStreamSource

__all__ = ["FramePacket", "FrameSource", "MediaFileSource", "OBSStreamSource"]
