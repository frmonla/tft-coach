"""Fetch and cache live TFT Set data (Spanish champion names, costs, traits) from CommunityDragon."""

from dataclasses import dataclass, field
import json
from pathlib import Path
import time
import httpx


@dataclass(frozen=True)
class ChampionMeta:
    """Static metadata for a TFT champion in the current Set."""

    name: str
    cost: int
    traits: tuple[str, ...] = ()


@dataclass
class SetCatalog:
    """In-memory lookup of champions for the active TFT Set."""

    set_number: int = 0
    champions: dict[str, ChampionMeta] = field(default_factory=dict)

    def champion_names(self) -> list[str]:
        return list(self.champions.keys())

    def get(self, name: str) -> ChampionMeta | None:
        return self.champions.get(name)


def parse_cdragon_payload(payload: dict) -> SetCatalog:
    """Extract the highest-numbered Set containing playable champions (cost 1-5)."""
    sets_dict: dict = payload.get("sets", {})
    numeric_keys = [int(k) for k in sets_dict.keys() if str(k).isdigit()]
    if not numeric_keys:
        return SetCatalog()

    # Walk from newest Set downward until we find one with standard playable champions
    for set_num in sorted(numeric_keys, reverse=True):
        raw_set = sets_dict[str(set_num)]
        raw_champs = raw_set.get("champions", [])
        champs: dict[str, ChampionMeta] = {}
        for item in raw_champs:
            name = str(item.get("name", "")).strip()
            cost = int(item.get("cost", 0) or 0)
            traits = tuple(str(t) for t in item.get("traits", []) if t)
            if name and 1 <= cost <= 5 and traits:
                champs[name] = ChampionMeta(name=name, cost=cost, traits=traits)
        if len(champs) >= 20:
            return SetCatalog(set_number=set_num, champions=champs)

    return SetCatalog()


def load_set_catalog(
    locale: str = "es_es",
    cache_dir: Path = Path("data_cache"),
    max_age_hours: float = 24.0,
    force_refresh: bool = False,
    use_pbe: bool = False,
) -> SetCatalog:
    """Load the active Set catalog from local cache, refreshing from CommunityDragon when stale or forced."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    branch = "pbe" if use_pbe else "latest"
    cache_file = cache_dir / f"cdragon_{branch}_{locale}.json"

    should_fetch = force_refresh or not cache_file.exists()
    if not should_fetch:
        age_sec = time.time() - cache_file.stat().st_mtime
        should_fetch = age_sec > max_age_hours * 3600

    if should_fetch:
        url = f"https://raw.communitydragon.org/{branch}/cdragon/tft/{locale}.json"
        try:
            with httpx.Client(timeout=20.0, follow_redirects=True) as client:
                resp = client.get(url)
                resp.raise_for_status()
                cache_file.write_bytes(resp.content)
        except httpx.HTTPError:
            if not cache_file.exists():
                return SetCatalog()

    payload = json.loads(cache_file.read_text(encoding="utf-8"))
    return parse_cdragon_payload(payload)
