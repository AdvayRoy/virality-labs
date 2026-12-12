"""Compress a deterministic ten-thousand-viewer run for the landing page."""
import base64
import json
from functools import lru_cache
from pathlib import Path

from .simulation import simulate


@lru_cache(maxsize=6)
def preview(index):
    from .reference_trial import build_asset
    root = Path(__file__).resolve().parents[1]
    item = json.loads((root / 'data/oriane_examples.json').read_text())[index]
    asset = build_asset(item, "0" * 32)
    first = bytearray(10_000)
    snapshots = []
    # Particle ID i always encodes agent i. Zero means never reached.
    for packet in simulate(asset, 42, 10_000):
        if packet['type'] != 'tick':
            continue
        for i, _, _ in packet['updates']:
            if first[i] == 0:
                first[i] = packet['tick']
        snapshots.append(packet['stats'])
    return {'seed': 42, 'population': len(first), 'stats': snapshots,
            'first': base64.b64encode(first).decode('ascii')}


def experiment(index: int, mode: str, seed: int):
    """Run matched trials in lockstep. Never calls a provider or saves user data."""
    from .reference_trial import build_asset
    root = Path(__file__).resolve().parents[1]
    post = json.loads((root / 'data/oriane_examples.json').read_text())[index]
    asset = build_asset(post, '0'*32)
    rate = {'off': 0.0, 'standard': 1.0, 'double': 2.0}[mode]

    def ticks(scale):
        for packet in simulate(asset, seed, 10000, social_scale=scale, emit_agents=False):
            if packet["type"] == "tick":
                yield packet

    for baseline, trial in zip(ticks(1.), ticks(rate), strict=True):
        public = ("reached", "watches", "exposures", "shares", "social", "skips")
        # The viewer ID belongs to this exact tick, not a random presentation seed.
        first = next((p for p in trial["events"] if p["action"] == "skip"), None)
        yield {"tick":trial["tick"], "mode":mode, "seed":seed,
               "base":{k:baseline["stats"][k] for k in public},
               "test":{k:trial["stats"][k] for k in public}, "skip":first}
