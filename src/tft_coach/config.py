"""Typed configuration for TFT Coach."""

from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_prefix="TFT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Video input (OBS local network stream or file path)
    stream_url: str = "srt://0.0.0.0:9000?mode=listener&latency=50000"
    target_fps: float = Field(default=3.0, gt=0.1, le=30.0)

    # Game resolution & locale
    frame_width: int = 1366
    frame_height: int = 768
    locale: str = "es_es"
    rois_override_path: Path | None = None

    # Cache & debugging
    cache_dir: Path = Path("data_cache")
    debug_crops_dir: Path = Path("debug_crops")

    # Coach & TTS
    voice_cooldown_sec: float = Field(default=10.0, ge=0.0)
    tts_voice: str = "es-AR-TomasNeural"

    # Discord bot
    discord_token: str = ""
    discord_guild_id: int | None = None
    discord_voice_channel_id: int | None = None
    discord_text_channel_id: int | None = None
