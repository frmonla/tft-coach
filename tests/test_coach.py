"""Tests for CommunityDragon parser and CoachEngine tactical rules/cooldowns."""

from tft_coach.coach.engine import CoachEngine
from tft_coach.data.cdragon import ChampionMeta, SetCatalog, parse_cdragon_payload
from tft_coach.models import GameState, Priority, ShopSlot


def test_parse_cdragon_payload_picks_latest_playable_set():
    payload = {
        "sets": {
            "10": {
                "champions": [
                    {"name": f"Old{i}", "cost": 1, "traits": ["Pop"]} for i in range(25)
                ]
            },
            "14": {
                "champions": [
                    {"name": f"Champ{i}", "cost": (i % 5) + 1, "traits": ["Rebelde"]}
                    for i in range(30)
                ]
            },
            "99": {
                "champions": [
                    {"name": "Dummy", "cost": 1, "traits": []}
                ]
            },
        }
    }
    catalog = parse_cdragon_payload(payload)
    assert catalog.set_number == 14
    assert len(catalog.champions) == 30
    assert catalog.get("Champ0") == ChampionMeta(name="Champ0", cost=1, traits=("Rebelde",))


def test_coach_emits_pair_and_respects_voice_cooldown():
    catalog = SetCatalog(set_number=14)
    coach = CoachEngine(catalog=catalog, voice_cooldown_sec=10.0)

    shop = [
        ShopSlot(index=0, champion_name="Jinx", cost=2),
        ShopSlot(index=1, champion_name="Vi", cost=2),
        ShopSlot(index=2, champion_name="Jinx", cost=2),
    ]
    events_1 = coach.evaluate(GameState(timestamp=1.0, stage="2-2", gold=18, level=4, hp=92, shop=shop))
    assert len(events_1) == 1
    assert "Jinx" in events_1[0].speech_text
    assert events_1[0].priority == Priority.NORMAL

    # 3 seconds later: LOW priority interest nudge should be suppressed by 10s voice cooldown
    events_2 = coach.evaluate(GameState(timestamp=4.0, stage="2-2", gold=19, level=4, hp=92, shop=shop))
    assert events_2 == []


def test_coach_critical_hp_bypasses_normal_cooldown():
    catalog = SetCatalog(set_number=14)
    coach = CoachEngine(catalog=catalog, voice_cooldown_sec=10.0)

    coach.evaluate(GameState(timestamp=1.0, stage="4-5", gold=28, level=7, hp=40))
    events = coach.evaluate(GameState(timestamp=3.0, stage="4-5", gold=28, level=7, hp=22))
    assert len(events) == 1
    assert events[0].priority == Priority.CRITICAL
    assert "22" in events[0].speech_text
