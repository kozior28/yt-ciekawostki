"""Krok LEKTOR. Uruchom: python -m pipeline.s4_voice <id-filmu>"""
import sys

import config

from pipeline.common import PipelineError, film_dir
from pipeline import voices
from pipeline.s3_review import require_approved, save_script
from pipeline.providers import tts_elevenlabs as tts   # podmień tu, by zmienić dostawcę


def run_step(film_id: str) -> None:
    script = require_approved(film_id)   # bez zatwierdzenia nie zużywamy znaków z limitu
    out = film_dir(film_id)
    voice = voices.voice_for(script, lambda d: save_script(film_id, d))   # ten sam lektor przy każdym ponownym uruchomieniu
    tts.synthesize(script["script"], out / "voice.mp3", out / "alignment.json", voice)
    print(f"Zapisano {out / 'voice.mp3'}")


if __name__ == "__main__":
    try:
        run_step(sys.argv[1])
    except (PipelineError, config.MissingConfig, IndexError) as exc:
        sys.exit(str(exc) or "Użycie: python -m pipeline.s4_voice <id-filmu>")
