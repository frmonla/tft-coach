"""Computer vision modules: ROIs, change detection, and OCR parsing."""

from tft_coach.vision.change_detector import ROIChangeDetector
from tft_coach.vision.ocr import TFTVisionParser
from tft_coach.vision.rois import ROISet, load_rois

__all__ = ["ROIChangeDetector", "ROISet", "TFTVisionParser", "load_rois"]
