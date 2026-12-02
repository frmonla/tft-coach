"""TTS audio synthesis helpers."""

from pathlib import Path
import uuid
import edge_tts


class EdgeTTSSynthesizer:
    """Generates Spanish neural TTS MP3 clips using `edge-tts`."""

    def __init__(self, voice: str = "es-AR-TomasNeural", out_dir: Path = Path("data_cache/tts")) -> None:
        self._voice = voice
        self._out_dir = out_dir
        self._out_dir.mkdir(parents=True, exist_ok=True)

    async def synthesize(self, text: str) -> Path:
        """Synthesize `text` into a temporary MP3 file and return its path."""
        target = self._out_dir / f"clip_{uuid.uuid4().hex[:10]}.mp3"
        communicate = edge_tts.Communicate(text=text, voice=self._voice)
        await communicate.save(str(target))
        return target
