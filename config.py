"""Ścieżki i klucze. Klucze czytamy z .env dopiero wtedy, gdy są potrzebne."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

MUSIC_DIR = ROOT / "music"
CACHE_DIR = ROOT / "data" / "cache"
OUTPUT_DIR = ROOT / "output"

VIDEO_W, VIDEO_H, FPS = 1080, 1920, 30
VOICE_MEAN_DB = -22.0        # docelowa średnia głośność lektora; głosy ElevenLabs różnią się nagraniem nawet o 25 dB
MUSIC_MEAN_DB = -31.3        # docelowa średnia głośność muzyki w miksie (lektor ma ok. -22,6 dB); mniejsza liczba = ciszej
VIDEO_DIM = -0.05            # lekkie przyciemnienie tła (eq brightness), żeby napisy były czytelne na jasnych klipach
TAIL_SECONDS = 0.6           # cisza po ostatnim słowie lektora

ELEVEN_MODEL = "eleven_multilingual_v2"
CHANNEL_CTA = "Subskrybuj po nowe ciekawostki 3 razy w tygodniu."     # stopka opisu każdego filmu
BASE_HASHTAGS = ["Shorts", "ciekawostki"]                              # YouTube pokazuje nad tytułem pierwsze 3
VOICES_FILE = ROOT / "voices.json"     # lista lektorów w rotacji (patrz README)
# Domyślne ustawienia syntezy; każdy głos w voices.json może je nadpisać (stability, similarity, style, speed).
VOICE_DEFAULTS = {"stability": 0.5, "similarity": 0.75, "style": 0.0, "speed": 1.0}
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
GEMINI_FALLBACK = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-flash-lite-latest")   # gdy główny jest przeciążony (503)

TOPICS_LOG = ROOT / "data" / "topics.json"
BAD_CLIPS = ROOT / "data" / "bad_clips.json"     # klipy odrzucone przez Ciebie (swap) — nie wrócą
SCRIPT_WORDS = (75, 125)     # ~30-50 s czytania po polsku (ok. 2,5 słowa/s)


class MissingConfig(Exception):
    pass


def require(name: str) -> str:
    """Zwraca zmienną z .env albo rzuca czytelny błąd (bez wypisywania wartości)."""
    value = os.getenv(name, "").strip()
    if not value:
        raise MissingConfig(f"Brak {name} w pliku .env — uzupełnij go i spróbuj ponownie.")
    return value
