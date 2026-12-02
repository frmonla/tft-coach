"""OCR extraction and Spanish TFT text normalization."""

from difflib import get_close_matches
import re
from typing import Protocol
import cv2
import numpy as np

from tft_coach.models import GameState, ShopSlot
from tft_coach.vision.rois import ROISet


_STAGE_RE = re.compile(r"([1-8])\s*[-–]\s*([1-7])")
_INT_RE = re.compile(r"\d+")


class OCRBackend(Protocol):
    """Minimal protocol so RapidOCR can be swapped or mocked cleanly in tests."""

    def read_text(self, image: np.ndarray) -> list[str]:
        """Return recognized text lines from a BGR crop."""


class RapidOCRBackend:
    """Lazy-initialized RapidOCR ONNX backend for CPU-friendly local OCR."""

    def __init__(self) -> None:
        self._engine = None

    def _ensure_engine(self) -> None:
        if self._engine is None:
            from rapidocr_onnxruntime import RapidOCR

            self._engine = RapidOCR()

    def read_text(self, image: np.ndarray) -> list[str]:
        self._ensure_engine()
        result, _ = self._engine(image)  # type: ignore[misc]
        if not result:
            return []
        return [str(item[1]).strip() for item in result if len(item) >= 2 and str(item[1]).strip()]


def preprocess_hud_crop(crop: np.ndarray, scale: int = 2) -> np.ndarray:
    """Upscale and enhance contrast on small 1366x768 HUD text crops before OCR."""
    if scale > 1:
        crop = cv2.resize(crop, (crop.shape[1] * scale, crop.shape[0] * scale), interpolation=cv2.INTER_CUBIC)
    return crop


def parse_stage(lines: list[str]) -> str | None:
    """Extract TFT stage string like '3-2' from OCR output."""
    joined = " ".join(lines)
    match = _STAGE_RE.search(joined)
    if not match:
        return None
    return f"{match.group(1)}-{match.group(2)}"


def parse_first_int(lines: list[str], max_val: int = 999) -> int | None:
    """Extract the first plausible integer from OCR lines."""
    for line in lines:
        for raw in _INT_RE.findall(line):
            val = int(raw)
            if 0 <= val <= max_val:
                return val
    return None


def match_champion_name(lines: list[str], known_champions: list[str]) -> tuple[str | None, int | None]:
    """Match shop footer text against known champion names in Spanish (fuzzy) and optional cost."""
    if not lines:
        return None, None

    cost: int | None = None
    candidate_parts: list[str] = []
    for line in lines:
        digits = _INT_RE.findall(line)
        if digits and cost is None:
            maybe_cost = int(digits[-1])
            if 1 <= maybe_cost <= 5:
                cost = maybe_cost
        cleaned = re.sub(r"[^A-Za-zÁÉÍÓÚÜÑáéíóúüñ' -]", " ", line).strip()
        if cleaned:
            candidate_parts.append(cleaned)

    text = " ".join(candidate_parts).strip()
    if not text or not known_champions:
        return None, cost

    lower_map = {name.lower(): name for name in known_champions}
    if text.lower() in lower_map:
        return lower_map[text.lower()], cost

    matches = get_close_matches(text.lower(), list(lower_map.keys()), n=1, cutoff=0.72)
    if matches:
        return lower_map[matches[0]], cost
    return None, cost


class TFTVisionParser:
    """Parses changed HUD ROIs into an updated `GameState` snapshot."""

    def __init__(
        self,
        rois: ROISet,
        known_champions: list[str] | None = None,
        backend: OCRBackend | None = None,
    ) -> None:
        self._rois = rois
        self._known_champions = known_champions or []
        self._backend: OCRBackend = backend or RapidOCRBackend()
        self._last_state = GameState(timestamp=0.0)

    def update_known_champions(self, names: list[str]) -> None:
        self._known_champions = names

    def parse(self, frame: np.ndarray, timestamp: float, changed_rois: set[str] | None = None) -> GameState:
        """Parse only changed regions (or all regions if `changed_rois` is None)."""
        run_all = changed_rois is None
        stage = self._last_state.stage
        gold = self._last_state.gold
        level = self._last_state.level
        hp = self._last_state.hp

        if run_all or "stage" in changed_rois:
            crop = preprocess_hud_crop(self._rois.crop(frame, self._rois.stage))
            stage = parse_stage(self._backend.read_text(crop)) or stage

        if run_all or "gold" in changed_rois:
            crop = preprocess_hud_crop(self._rois.crop(frame, self._rois.gold))
            parsed_gold = parse_first_int(self._backend.read_text(crop), max_val=300)
            if parsed_gold is not None:
                gold = parsed_gold

        if run_all or "level" in changed_rois:
            crop = preprocess_hud_crop(self._rois.crop(frame, self._rois.level))
            parsed_lvl = parse_first_int(self._backend.read_text(crop), max_val=11)
            if parsed_lvl is not None and 1 <= parsed_lvl <= 11:
                level = parsed_lvl

        if run_all or "hp" in changed_rois:
            crop = preprocess_hud_crop(self._rois.crop(frame, self._rois.hp))
            parsed_hp = parse_first_int(self._backend.read_text(crop), max_val=120)
            if parsed_hp is not None:
                hp = parsed_hp

        prev_slots = {s.index: s for s in self._last_state.shop}
        shop: list[ShopSlot] = []
        for idx, slot_roi in enumerate(self._rois.shop_slots):
            if not run_all and slot_roi.name not in changed_rois and idx in prev_slots:
                shop.append(prev_slots[idx])
                continue
            full_card = self._rois.crop(frame, slot_roi)
            # Focus OCR on the bottom ~28% of the card where champion name and cost appear
            footer_start = int(full_card.shape[0] * 0.72)
            footer = preprocess_hud_crop(full_card[footer_start:, :])
            lines = self._backend.read_text(footer)
            champ, cost = match_champion_name(lines, self._known_champions)
            shop.append(
                ShopSlot(
                    index=idx,
                    champion_name=champ,
                    cost=cost,
                    raw_text=" | ".join(lines),
                    confidence=1.0 if champ else 0.0,
                )
            )

        state = GameState(
            timestamp=timestamp,
            stage=stage,
            hp=hp,
            gold=gold,
            level=level,
            shop=shop,
        )
        self._last_state = state
        return state
