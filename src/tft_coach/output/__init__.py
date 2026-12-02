"""Output adapters (Discord Voice TTS and console dry-run)."""

from tft_coach.output.discord_bot import ConsoleOutput, DiscordTTSOutput
from tft_coach.output.tts import EdgeTTSSynthesizer

__all__ = ["ConsoleOutput", "DiscordTTSOutput", "EdgeTTSSynthesizer"]
