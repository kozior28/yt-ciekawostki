"""Dostawca TTS: ElevenLabs. Inny dostawca = nowy plik z funkcją synthesize() o tym samym podpisie."""
import base64
import hashlib
import json
from pathlib import Path

import config
from pipeline.common import request_with_retry

API = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps"


def synthesize(text: str, out_mp3: Path, out_alignment: Path, voice: dict | None = None) -> None:
    """Zapisuje audio (mp3) i czasy znaków (json). `voice` = {"id", "name", + opcjonalne ustawienia};
    bez niego bierzemy ELEVENLABS_VOICE_ID z .env. Wynik jest cache'owany po tekście, głosie i ustawieniach,
    więc ponowne uruchomienie z tym samym wejściem nie zużywa znaków z limitu."""
    voice = voice or {"id": config.require("ELEVENLABS_VOICE_ID")}
    voice_id = voice["id"]
    cfg = {**config.VOICE_DEFAULTS, **{k: v for k, v in voice.items() if k in config.VOICE_DEFAULTS}}
    key = hashlib.sha256(f"{voice_id}|{config.ELEVEN_MODEL}|{sorted(cfg.items())}|{text}".encode()).hexdigest()[:16]
    cached_mp3 = config.CACHE_DIR / f"tts_{key}.mp3"
    cached_json = config.CACHE_DIR / f"tts_{key}.json"

    if not (cached_mp3.exists() and cached_json.exists()):
        print(f"[ElevenLabs] generuję lektora {voice.get('name', voice_id)} ({len(text)} znaków)...")
        resp = request_with_retry(
            "POST", API.format(voice_id=voice_id), service="ElevenLabs",
            headers={"xi-api-key": config.require("ELEVENLABS_API_KEY")},
            params={"output_format": "mp3_44100_128"},
            json={"text": text, "model_id": config.ELEVEN_MODEL,
                  "voice_settings": {"stability": cfg["stability"], "similarity_boost": cfg["similarity"],
                                     "style": cfg["style"], "speed": cfg["speed"], "use_speaker_boost": True}},
            timeout=120,
        )
        data = resp.json()
        config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cached_mp3.write_bytes(base64.b64decode(data["audio_base64"]))
        cached_json.write_text(json.dumps(data["alignment"], ensure_ascii=False), encoding="utf-8")
    else:
        print("[ElevenLabs] użyto cache — 0 znaków z limitu.")

    out_mp3.write_bytes(cached_mp3.read_bytes())
    out_alignment.write_bytes(cached_json.read_bytes())


# --- konto i biblioteka głosów ---

def list_account_voices() -> list[dict]:
    """Głosy dostępne na koncie (własne, dodane z biblioteki, domyślne)."""
    resp = request_with_retry("GET", "https://api.elevenlabs.io/v2/voices", service="ElevenLabs",
                              headers={"xi-api-key": config.require("ELEVENLABS_API_KEY")}, params={"page_size": 100})
    return resp.json().get("voices", [])


def search_library(language: str = "pl", query: str = "", pages: int = 2) -> list[dict]:
    """Przeszukuje publiczną bibliotekę głosów (odczyt, nic nie kosztuje)."""
    voices = []
    for page in range(pages):
        resp = request_with_retry("GET", "https://api.elevenlabs.io/v1/shared-voices", service="ElevenLabs",
                                  headers={"xi-api-key": config.require("ELEVENLABS_API_KEY")},
                                  params={"language": language, "page_size": 30, "page": page,
                                          "sort": "trending", "search": query})
        voices += resp.json().get("voices", [])
    return voices


def add_library_voice(public_owner_id: str, voice_id: str, name: str) -> str:
    """Dodaje głos z biblioteki do Twojego konta (zajmuje jedno z miejsc na głosy w planie)."""
    resp = request_with_retry("POST", f"https://api.elevenlabs.io/v1/voices/add/{public_owner_id}/{voice_id}",
                              service="ElevenLabs", headers={"xi-api-key": config.require("ELEVENLABS_API_KEY")},
                              json={"new_name": name})
    return resp.json()["voice_id"]
