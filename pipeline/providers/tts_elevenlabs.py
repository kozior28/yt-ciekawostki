"""Dostawca TTS: ElevenLabs. Inny dostawca = nowy plik z funkcją synthesize() o tym samym podpisie."""
import base64
import hashlib
import json
from pathlib import Path

import config
from pipeline.common import request_with_retry

API = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps"


def synthesize(text: str, out_mp3: Path, out_alignment: Path) -> None:
    """Zapisuje audio (mp3) i czasy znaków (json). Wynik jest cache'owany po treści tekstu,
    więc ponowne uruchomienie z tym samym tekstem nie zużywa znaków z limitu."""
    voice_id = config.require("ELEVENLABS_VOICE_ID")
    key = hashlib.sha256(f"{voice_id}|{config.ELEVEN_MODEL}|{text}".encode()).hexdigest()[:16]
    cached_mp3 = config.CACHE_DIR / f"tts_{key}.mp3"
    cached_json = config.CACHE_DIR / f"tts_{key}.json"

    if not (cached_mp3.exists() and cached_json.exists()):
        print(f"[ElevenLabs] generuję lektora ({len(text)} znaków)...")
        resp = request_with_retry(
            "POST", API.format(voice_id=voice_id), service="ElevenLabs",
            headers={"xi-api-key": config.require("ELEVENLABS_API_KEY")},
            params={"output_format": "mp3_44100_128"},
            json={"text": text, "model_id": config.ELEVEN_MODEL,
                  "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}},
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
