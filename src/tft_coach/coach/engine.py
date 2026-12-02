"""Deterministic real-time TFT Coach engine with event deduplication and voice cooldowns."""

from collections import Counter
from tft_coach.data.cdragon import SetCatalog
from tft_coach.models import AdviceEvent, GameState, Priority


# Standard TFT tempo checkpoints: stage -> (recommended_min_level, concise Spanish tip)
_LEVEL_CHECKPOINTS: dict[str, tuple[int, str]] = {
    "2-1": (4, "Ronda 2-1: evalúa subir a nivel 4 si tienes tablero fuerte o racha."),
    "2-5": (5, "Ronda 2-5: buen punto para subir a nivel 5 y proteger racha."),
    "3-2": (6, "Ronda 3-2: sube a nivel 6 y estabiliza tras el segundo aumento."),
    "4-1": (7, "Ronda 4-1: momento estándar de nivel 7 si necesitas estabilizar."),
    "4-2": (8, "Ronda 4-2: si tienes buena economía, busca nivel 8 y rolea por tus carries."),
}


class CoachEngine:
    """Evaluates `GameState` transitions and emits prioritized, non-spammy coaching advice."""

    def __init__(self, catalog: SetCatalog, voice_cooldown_sec: float = 10.0) -> None:
        self._catalog = catalog
        self._voice_cooldown_sec = voice_cooldown_sec
        self._prev_state: GameState | None = None
        self._last_spoken_at: float = -1e9
        self._last_key_time: dict[str, float] = {}
        self._seen_stages: set[str] = set()

    def _can_emit(self, key: str, now: float, priority: Priority, per_key_cooldown: float = 25.0) -> bool:
        if now - self._last_key_time.get(key, -1e9) < per_key_cooldown:
            return False
        if priority < Priority.HIGH and (now - self._last_spoken_at) < self._voice_cooldown_sec:
            return False
        return True

    def _mark_emitted(self, events: list[AdviceEvent], now: float) -> None:
        if not events:
            return
        self._last_spoken_at = now
        for ev in events:
            self._last_key_time[ev.key] = now

    def evaluate(self, state: GameState) -> list[AdviceEvent]:
        """Compare `state` against previous snapshot and return ordered advice events."""
        now = state.timestamp
        candidates: list[AdviceEvent] = []

        # 1. Stage-based leveling checkpoints (fires once per stage)
        if state.stage and state.stage not in self._seen_stages:
            self._seen_stages.add(state.stage)
            checkpoint = _LEVEL_CHECKPOINTS.get(state.stage)
            if checkpoint is not None:
                target_lvl, msg = checkpoint
                if state.level is None or state.level < target_lvl:
                    candidates.append(
                        AdviceEvent(
                            key=f"stage_tempo:{state.stage}",
                            speech_text=msg,
                            priority=Priority.HIGH,
                            created_at=now,
                        )
                    )

        # 2. Shop duplicates (pairs or triples visible in the same shop)
        names = state.shop_names()
        prev_names = self._prev_state.shop_names() if self._prev_state else []
        if names and names != prev_names:
            counts = Counter(names)
            pairs = [name for name, qty in counts.items() if qty >= 2]
            if pairs:
                label = ", ".join(pairs)
                candidates.append(
                    AdviceEvent(
                        key=f"shop_pair:{label}",
                        speech_text=f"Tienes copias repetidas en tienda de {label}.",
                        detail_text=f"Tienda: {', '.join(names)}",
                        priority=Priority.NORMAL,
                        created_at=now,
                    )
                )

        # 3. Gold interest threshold nudges (1 or 2 gold short of 10/20/30/40/50)
        if state.gold is not None and 8 <= state.gold <= 49:
            remainder = state.gold % 10
            if remainder in (8, 9):
                next_bracket = ((state.gold // 10) + 1) * 10
                missing = next_bracket - state.gold
                candidates.append(
                    AdviceEvent(
                        key=f"interest_near:{next_bracket}",
                        speech_text=f"Estás a {missing} de oro del interés de {next_bracket}.",
                        priority=Priority.LOW,
                        created_at=now,
                    )
                )

        # 4. Critical low HP alert
        if state.hp is not None and state.hp <= 25:
            prev_hp = self._prev_state.hp if self._prev_state else None
            if prev_hp is None or prev_hp > 25:
                candidates.append(
                    AdviceEvent(
                        key="low_hp_alert",
                        speech_text=f"Alerta: {state.hp} de vida. Prioriza gastar oro y estabilizar tablero.",
                        priority=Priority.CRITICAL,
                        created_at=now,
                    )
                )

        self._prev_state = state

        # Sort highest priority first and emit the single best eligible spoken event to avoid overlapping voice
        candidates.sort(key=lambda e: int(e.priority), reverse=True)
        for ev in candidates:
            if self._can_emit(ev.key, now, ev.priority):
                self._mark_emitted([ev], now)
                return [ev]
        return []
