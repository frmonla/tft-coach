"""Tests for 1366x768 ROIs, change detection, and Spanish OCR parsing."""

from pathlib import Path
import numpy as np

from tft_coach.models import ROI
from tft_coach.vision.change_detector import ROIChangeDetector
from tft_coach.vision.ocr import (
    TFTVisionParser,
    match_champion_name,
    parse_first_int,
    parse_stage,
)
from tft_coach.vision.rois import DEFAULT_ROIS_1366X768, load_rois, save_rois


class FakeOCRBackend:
    def __init__(self, responses: list[list[str]]) -> None:
        self._responses = list(responses)

    def read_text(self, image: np.ndarray) -> list[str]:
        if not self._responses:
            return []
        return self._responses.pop(0)


def test_roi_pixels_1366x768_bounds():
    roi = ROI(name="test", x=0.5, y=0.5, w=0.2, h=0.1)
    x1, y1, x2, y2 = roi.to_pixels(1366, 768)
    assert (x1, y1, x2, y2) == (683, 384, 956, 461)


def test_rois_json_roundtrip(tmp_path: Path):
    target = tmp_path / "rois.json"
    save_rois(DEFAULT_ROIS_1366X768, target)
    loaded = load_rois(target)
    assert loaded.stage == DEFAULT_ROIS_1366X768.stage
    assert len(loaded.shop_slots) == 5


def test_change_detector_flags_only_modified_regions():
    frame = np.zeros((768, 1366, 3), dtype=np.uint8)
    detector = ROIChangeDetector(DEFAULT_ROIS_1366X768, threshold=3.0)

    first = detector.changed_regions(frame)
    assert len(first) == 9  # 4 HUD fields + 5 shop slots

    second = detector.changed_regions(frame)
    assert second == set()

    # Paint bright block inside gold ROI only
    gx1, gy1, gx2, gy2 = DEFAULT_ROIS_1366X768.gold.to_pixels(1366, 768)
    frame[gy1:gy2, gx1:gx2] = 255
    third = detector.changed_regions(frame)
    assert third == {"gold"}


def test_parse_stage_and_integers():
    assert parse_stage(["Ronda 3 - 2"]) == "3-2"
    assert parse_stage(["2-1"]) == "2-1"
    assert parse_stage(["sin ronda"]) is None
    assert parse_first_int(["Oro: 48"], max_val=300) == 48
    assert parse_first_int(["9999"], max_val=120) is None


def test_match_champion_name_fuzzy_spanish():
    champs = ["Jinx", "Bardo", "Maestro Yi", "Kha'Zix", "Aurelion Sol"]
    name, cost = match_champion_name(["Jinx 2"], champs)
    assert (name, cost) == ("Jinx", 2)

    fuzzy_name, fuzzy_cost = match_champion_name(["Aurelion S0l", "5"], champs)
    assert (fuzzy_name, fuzzy_cost) == ("Aurelion Sol", 5)


def test_vision_parser_updates_only_changed_rois():
    frame = np.zeros((768, 1366, 3), dtype=np.uint8)
    backend = FakeOCRBackend(
        [
            ["3-2"],
            ["39"],
            ["6"],
            ["78"],
            ["Jinx 2"],
            ["Vi 2"],
            ["Jinx 2"],
            ["Lulu 3"],
            ["Bardo 4"],
        ]
    )
    parser = TFTVisionParser(
        rois=DEFAULT_ROIS_1366X768,
        known_champions=["Jinx", "Vi", "Lulu", "Bardo"],
        backend=backend,
    )
    state = parser.parse(frame, timestamp=1.0)
    assert state.stage == "3-2"
    assert state.gold == 39
    assert state.level == 6
    assert state.hp == 78
    assert state.shop_names() == ["Jinx", "Vi", "Jinx", "Lulu", "Bardo"]
