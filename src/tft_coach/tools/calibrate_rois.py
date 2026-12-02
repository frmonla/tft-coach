"""Visual ROI calibration helper: draws configured ROIs on a screenshot or 1 OBS frame."""

import argparse
from pathlib import Path
import cv2

from tft_coach.capture import MediaFileSource, OBSStreamSource
from tft_coach.config import Settings
from tft_coach.vision.rois import load_rois, save_rois


def draw_rois_overlay(frame, rois) -> object:
    """Return a copy of `frame` with labeled bounding boxes for every tracked ROI."""
    annotated = frame.copy()
    h, w = annotated.shape[:2]
    colors = {
        "stage": (0, 255, 255),
        "gold": (0, 215, 255),
        "level": (255, 200, 0),
        "hp": (0, 128, 255),
    }
    for roi in rois.all_rois():
        x1, y1, x2, y2 = roi.to_pixels(w, h)
        color = colors.get(roi.name, (80, 255, 80))
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
        cv2.putText(
            annotated,
            roi.name,
            (x1, max(14, y1 - 4)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            color,
            1,
            cv2.LINE_AA,
        )
    return annotated


def cli() -> None:
    parser = argparse.ArgumentParser(description="Render TFT ROI boxes onto a screenshot or OBS frame.")
    parser.add_argument("--input", help="Path to a screenshot/video. Omit to capture 1 frame from OBS stream.")
    parser.add_argument("--output", default="debug_crops/rois_preview.png", help="Where to save the annotated image.")
    parser.add_argument("--export-json", help="Optional path to write default ROIs JSON for manual adjustment.")
    args = parser.parse_args()

    settings = Settings()
    rois = load_rois(settings.rois_override_path)

    if args.export_json:
        save_rois(rois, Path(args.export_json))
        print(f"Exported ROIs JSON to {args.export_json}")

    size = (settings.frame_width, settings.frame_height)
    source = MediaFileSource(args.input, size) if args.input else OBSStreamSource(settings.stream_url, size)

    packet = None
    with source:
        for _ in range(50):
            packet = source.read_latest()
            if packet is not None:
                break
            cv2.waitKey(100)

    if packet is None:
        raise SystemExit("No frame received. Check the image path or make sure OBS is streaming.")

    annotated = draw_rois_overlay(packet.frame, rois)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_path), annotated)
    print(f"Saved ROI preview to {out_path} ({settings.frame_width}x{settings.frame_height})")
