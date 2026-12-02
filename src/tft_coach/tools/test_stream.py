"""Quick network stream diagnostic tool to verify OBS -> Laptop video reception."""

import argparse
from pathlib import Path
import socket
import time
import cv2

from tft_coach.capture import OBSStreamSource
from tft_coach.config import Settings


def _local_ipv4() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def cli() -> None:
    settings = Settings()
    parser = argparse.ArgumentParser(description="Verify live OBS SRT/UDP stream reception on the laptop.")
    parser.add_argument("--url", default=settings.stream_url, help="Stream URL to listen/connect to.")
    parser.add_argument("--seconds", type=float, default=15.0, help="How long to measure FPS once connected.")
    parser.add_argument(
        "--save-frame",
        type=Path,
        default=Path("debug_crops/stream_preview.png"),
        help="Save first received frame to verify resolution and sharpness.",
    )
    args = parser.parse_args()

    ip = _local_ipv4()
    print(f"[StreamTest] IP local detectada en esta PC: {ip}")
    print(f"[StreamTest] Escuchando en: {args.url}")
    print(f"[StreamTest] En OBS (PC Gamer) apunta a: srt://{ip}:9000?latency=50000")
    print("[StreamTest] Esperando frames de OBS (Ctrl+C para salir)...")

    source = OBSStreamSource(args.url, target_size=(settings.frame_width, settings.frame_height))
    frames = 0
    saved = False
    start_counting: float | None = None

    try:
        with source:
            while True:
                packet = source.read_latest()
                if packet is None:
                    time.sleep(0.02)
                    continue

                if start_counting is None:
                    start_counting = time.monotonic()
                    h, w = packet.frame.shape[:2]
                    print(f"[StreamTest] Conexion recibida! Resolucion frame: {w}x{h}")

                frames += 1
                if not saved and args.save_frame:
                    args.save_frame.parent.mkdir(parents=True, exist_ok=True)
                    cv2.imwrite(str(args.save_frame), packet.frame)
                    print(f"[StreamTest] Primer frame guardado en: {args.save_frame}")
                    saved = True

                elapsed = time.monotonic() - start_counting
                if elapsed >= args.seconds:
                    fps = frames / elapsed
                    print(f"[StreamTest] OK: {frames} frames en {elapsed:.1f}s (~{fps:.1f} FPS reales)")
                    break
                time.sleep(0.01)
    except KeyboardInterrupt:
        if start_counting is not None and frames > 0:
            elapsed = max(0.001, time.monotonic() - start_counting)
            print(f"\n[StreamTest] Detenido: {frames} frames (~{frames / elapsed:.1f} FPS)")
        else:
            print("\n[StreamTest] Detenido antes de recibir video.")
