"""Komendy do zarządzania lektorami: voices, voices use/drop/add, library, voice-test."""
import re

import config
from pipeline import voices
from pipeline.common import PipelineError, film_dir, load_script
from pipeline.providers import tts_elevenlabs as tts


def show() -> None:
    rotation = {v["id"]: v for v in voices.load_rotation()}
    print("Głosy na koncie (* = w rotacji):")
    for v in tts.list_account_voices():
        if v.get("category") == "premade":
            continue
        mark = "*" if v["voice_id"] in rotation else " "
        print(f" {mark} {v['voice_id']}  {v['name']}  [{v.get('category')}]")
    print("\nRotacja:", ", ".join(v.get("name", v["id"]) for v in rotation.values()) or "(pusta — używany ELEVENLABS_VOICE_ID z .env)")


def use(voice_id: str, name: str | None = None) -> None:
    """Dodaje głos z konta do rotacji (voices.json)."""
    account = {v["voice_id"]: v for v in tts.list_account_voices()}
    if voice_id not in account:
        raise PipelineError(f"Głosu {voice_id} nie ma na Twoim koncie. Głos z biblioteki najpierw dodaj: voices add {voice_id}")
    rotation = [v for v in voices.load_rotation() if v["id"] != voice_id]
    rotation.append({"id": voice_id, "name": name or account[voice_id]["name"]})
    voices.save_rotation(rotation)
    print(f"W rotacji: {len(rotation)} głosów.")


def drop(voice_id: str) -> None:
    rotation = [v for v in voices.load_rotation() if v["id"] != voice_id]
    voices.save_rotation(rotation)
    print(f"W rotacji: {len(rotation)} głosów.")


def library(query: str = "") -> None:
    """Wypisuje polskie głosy z biblioteki z linkiem do próbki, żeby je odsłuchać przed dodaniem."""
    for v in tts.search_library("pl", query):
        print(f"{v['voice_id']} | {v['name'][:40]:40} | {v.get('gender', '')} {v.get('age', '')} | "
              f"{v.get('use_case', '')} | {v.get('descriptive', '')}\n    próbka: {v.get('preview_url', '-')}")


def add(voice_id: str) -> None:
    """Dodaje głos z biblioteki do konta (zajmuje miejsce w planie) i do rotacji."""
    found = next((v for v in tts.search_library("pl", "", pages=4) if v["voice_id"] == voice_id), None)
    if not found:
        raise PipelineError(f"Nie znalazłem {voice_id} w polskiej bibliotece (komenda library pokazuje dostępne).")
    new_id = tts.add_library_voice(found["public_owner_id"], voice_id, found["name"])
    print(f"Dodano do konta: {found['name']}")
    use(new_id, found["name"])


def sample(film_id: str) -> None:
    """Czyta ten sam początek scenariusza (do ~200 znaków) każdym głosem z rotacji.
    Zużywa ok. 200 znaków z planu na głos. Pliki: output/voice_samples/<nazwa>.mp3"""
    rotation = voices.load_rotation()
    if not rotation:
        raise PipelineError("Rotacja jest pusta — najpierw: voices use <voice_id>")
    text = load_script(film_id)["script"]
    cut = text[:220]
    text = cut[: cut.rfind(" ")] if len(text) > 220 else text
    out = config.OUTPUT_DIR / "voice_samples"
    out.mkdir(parents=True, exist_ok=True)
    for v in rotation:
        name = re.sub(r"[^\w-]+", "_", v.get("name", v["id"]))[:40]
        tts.synthesize(text, out / f"{name}.mp3", out / f"{name}.json", v)
        print(f"  {out / (name + '.mp3')}")
