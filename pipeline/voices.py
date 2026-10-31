"""Rotacja lektorów. Plik voices.json: {"voices": [{"id": "...", "name": "...", "speed": 1.05}, ...]}.
Każdy nowy film dostaje głos inny niż poprzedni, a wybór zapisuje się w script.json (pole "voice"),
więc remix i ponowne budowanie filmu zawsze używają tego samego lektora."""
import json
import random
from datetime import datetime

import config
from pipeline.common import PipelineError


def load_rotation() -> list[dict]:
    if config.VOICES_FILE.exists():
        return json.loads(config.VOICES_FILE.read_text(encoding="utf-8")).get("voices", [])
    return []


def save_rotation(voices: list[dict]) -> None:
    config.VOICES_FILE.write_text(json.dumps({"voices": voices}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def history() -> list[str]:
    """Id głosów użytych w dotychczasowych filmach, od najstarszego."""
    used = []
    for p in config.OUTPUT_DIR.glob("*/script.json"):
        v = json.loads(p.read_text(encoding="utf-8")).get("voice")
        if v:
            used.append((v.get("chosen_at", ""), v["id"]))
    return [vid for _, vid in sorted(used)]


def pick(rotation: list[dict], past: list[str], rng=random) -> dict:
    """Wybiera głos: nie ten sam co w poprzednim filmie, spośród najrzadziej używanych (losowo przy remisie)."""
    if len(rotation) == 1:
        return rotation[0]
    pool = [v for v in rotation if not past or v["id"] != past[-1]]
    fewest = min(past.count(v["id"]) for v in pool)
    return rng.choice([v for v in pool if past.count(v["id"]) == fewest])


def voice_for(script: dict, save) -> dict | None:
    """Zwraca głos filmu: zapisany w script.json albo nowo wybrany z rotacji (i zapisuje go przez `save`).
    None = brak voices.json, wtedy provider użyje ELEVENLABS_VOICE_ID z .env."""
    if script.get("voice"):
        return script["voice"]
    rotation = load_rotation()
    if not rotation:
        if config.CHANNEL != "pl":
            raise PipelineError(f"Kanał '{config.CHANNEL}' nie ma lektorów ({config.VOICES_FILE.name}). Dodaj głosy: "
                                f".venv/bin/python cli.py -k {config.CHANNEL} library, potem voices add <voice_id>")
        return None
    chosen = {**pick(rotation, history()), "chosen_at": datetime.now().isoformat(timespec="seconds")}
    script["voice"] = chosen
    save(script)
    return chosen
