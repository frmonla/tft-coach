"""Discord voice + text output and console fallback."""

import asyncio
from pathlib import Path
import time
import discord

from tft_coach.models import AdviceEvent
from tft_coach.output.tts import EdgeTTSSynthesizer


class ConsoleOutput:
    """Dry-run output that prints advice events to stdout without Discord."""

    async def start(self) -> None:
        return None

    async def emit(self, event: AdviceEvent) -> None:
        print(f"[COACH P{int(event.priority)}] {event.speech_text}")
        if event.detail_text:
            print(f"    -> {event.detail_text}")

    async def stop(self) -> None:
        return None


class DiscordTTSOutput:
    """Connects a Discord bot to a voice channel and speaks queued AdviceEvents via TTS."""

    def __init__(
        self,
        token: str,
        voice_channel_id: int,
        text_channel_id: int | None = None,
        tts_voice: str = "es-AR-TomasNeural",
    ) -> None:
        self._token = token
        self._voice_channel_id = voice_channel_id
        self._text_channel_id = text_channel_id
        self._tts = EdgeTTSSynthesizer(voice=tts_voice)
        self._queue: asyncio.Queue[AdviceEvent] = asyncio.Queue()

        intents = discord.Intents.default()
        self._client = discord.Client(intents=intents)
        self._ready = asyncio.Event()
        self._worker_task: asyncio.Task | None = None
        self._bot_task: asyncio.Task | None = None
        self._voice_client: discord.VoiceClient | None = None

        @self._client.event
        async def on_ready() -> None:
            await self._ensure_voice_connected()
            self._ready.set()

    async def _ensure_voice_connected(self) -> discord.VoiceClient | None:
        if self._voice_client and self._voice_client.is_connected():
            return self._voice_client
        channel = self._client.get_channel(self._voice_channel_id)
        if isinstance(channel, discord.VoiceChannel):
            self._voice_client = await channel.connect()
        return self._voice_client

    async def start(self) -> None:
        if not self._token:
            raise ValueError("TFT_DISCORD_TOKEN is required when Discord output is enabled.")
        self._bot_task = asyncio.create_task(self._client.start(self._token))
        await self._ready.wait()
        self._worker_task = asyncio.create_task(self._playback_loop())

    async def emit(self, event: AdviceEvent) -> None:
        await self._queue.put(event)

    async def _playback_loop(self) -> None:
        while True:
            event = await self._queue.get()
            try:
                if event.created_at and (time.monotonic() - event.created_at) > event.ttl_sec:
                    continue

                if self._text_channel_id:
                    text_ch = self._client.get_channel(self._text_channel_id)
                    if isinstance(text_ch, discord.TextChannel):
                        msg = f"**[TFT Coach]** {event.speech_text}"
                        if event.detail_text:
                            msg += f"\n> {event.detail_text}"
                        await text_ch.send(msg)

                vc = await self._ensure_voice_connected()
                if vc is None:
                    continue

                audio_path: Path = await self._tts.synthesize(event.speech_text)
                try:
                    done = asyncio.Event()
                    loop = asyncio.get_running_loop()

                    def _after(_err: Exception | None) -> None:
                        loop.call_soon_threadsafe(done.set)

                    while vc.is_playing():
                        await asyncio.sleep(0.1)
                    vc.play(discord.FFmpegPCMAudio(str(audio_path)), after=_after)
                    await done.wait()
                finally:
                    audio_path.unlink(missing_ok=True)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                print(f"[DiscordTTSOutput] Error playing advice: {exc}")

    async def stop(self) -> None:
        if self._worker_task:
            self._worker_task.cancel()
        if self._voice_client and self._voice_client.is_connected():
            await self._voice_client.disconnect()
        await self._client.close()
        if self._bot_task:
            self._bot_task.cancel()
