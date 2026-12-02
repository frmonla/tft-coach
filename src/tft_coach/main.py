"""Main entry point orchestrating Capture -> Change Detection -> OCR -> Coach -> Discord TTS."""

import argparse
import asyncio
from pathlib import Path
import time
import cv2

from tft_coach.capture import FrameSource, MediaFileSource, OBSStreamSource
from tft_coach.coach import CoachEngine
from tft_coach.config import Settings
from tft_coach.data import load_set_catalog
from tft_coach.output import ConsoleOutput, DiscordTTSOutput
from tft_coach.vision import ROIChangeDetector, TFTVisionParser, load_rois


async def run_pipeline(
    settings: Settings,
    source: FrameSource,
    dry_run: bool = False,
    save_debug_crops: bool = False,
    refresh_data: bool = False,
    use_pbe: bool = False,
) -> None:
    """Run the main real-time loop until interrupted or media input ends."""
    catalog = load_set_catalog(
        locale=settings.locale,
        cache_dir=settings.cache_dir,
        force_refresh=refresh_data,
        use_pbe=use_pbe,
    )
    print(f"[Init] Set {catalog.set_number} cargado ({len(catalog.champions)} campeones, locale={settings.locale})")

    rois = load_rois(settings.rois_override_path)
    detector = ROIChangeDetector(rois)
    parser = TFTVisionParser(rois=rois, known_champions=catalog.champion_names())
    coach = CoachEngine(catalog=catalog, voice_cooldown_sec=settings.voice_cooldown_sec)

    if dry_run or not settings.discord_token or not settings.discord_voice_channel_id:
        if not dry_run:
            print("[Init] Sin credenciales de Discord configuradas; iniciando en modo consola.")
        output = ConsoleOutput()
    else:
        output = DiscordTTSOutput(
            token=settings.discord_token,
            voice_channel_id=settings.discord_voice_channel_id,
            text_channel_id=settings.discord_text_channel_id,
            tts_voice=settings.tts_voice,
        )

    await output.start()
    interval = 1.0 / settings.target_fps
    is_media_file = isinstance(source, MediaFileSource)

    try:
        with source:
            while True:
                loop_start = time.monotonic()
                packet = source.read_latest()
                if packet is None:
                    if is_media_file:
                        break
                    await asyncio.sleep(0.05)
                    continue

                changed = detector.changed_regions(packet.frame)
                if changed:
                    if save_debug_crops:
                        settings.debug_crops_dir.mkdir(parents=True, exist_ok=True)
                        for roi in rois.all_rois():
                            if roi.name in changed:
                                crop = rois.crop(packet.frame, roi)
                                cv2.imwrite(str(settings.debug_crops_dir / f"{roi.name}.png"), crop)

                    state = parser.parse(packet.frame, timestamp=packet.timestamp, changed_rois=changed)
                    events = coach.evaluate(state)
                    for event in events:
                        await output.emit(event)

                elapsed = time.monotonic() - loop_start
                sleep_for = interval - elapsed
                if sleep_for > 0:
                    await asyncio.sleep(sleep_for)
    finally:
        await output.stop()


def cli() -> None:
    parser = argparse.ArgumentParser(description="TFT Real-Time Coach (OBS network + Vision + Discord TTS)")
    parser.add_argument("--source", help="Optional screenshot or video file instead of live OBS stream.")
    parser.add_argument("--dry-run", action="store_true", help="Print advice to console instead of Discord TTS.")
    parser.add_argument("--save-debug-crops", action="store_true", help="Save changed ROI crops to debug_crops/.")
    parser.add_argument("--rois", type=Path, help="Path to calibrated ROIs JSON.")
    parser.add_argument("--refresh-data", action="store_true", help="Force re-download of Set metadata from CommunityDragon.")
    parser.add_argument("--pbe", action="store_true", help="Use CommunityDragon PBE branch instead of Live.")
    args = parser.parse_args()

    settings = Settings()
    if args.rois:
        settings.rois_override_path = args.rois

    size = (settings.frame_width, settings.frame_height)
    source: FrameSource = (
        MediaFileSource(args.source, size)
        if args.source
        else OBSStreamSource(settings.stream_url, size)
    )

    try:
        asyncio.run(
            run_pipeline(
                settings,
                source,
                dry_run=args.dry_run,
                save_debug_crops=args.save_debug_crops,
                refresh_data=args.refresh_data,
                use_pbe=args.pbe,
            )
        )
    except KeyboardInterrupt:
        print("\n[Stop] TFT Coach detenido.")
