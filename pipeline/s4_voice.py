"""Krok LEKTOR. Uruchom: python -m pipeline.s4_voice <id-filmu>"""
import sys

import config

from pipeline.common import PipelineError, film_dir
from pipeline.s3_review import require_approved
from pipeline.providers import tts_elevenlabs as tts   # podmień tu, by zmienić dostawcę


def run_step(film_id: str) -> None:
    script = require_approved(film_id)   # bez zatwierdzenia nie zużywamy znaków z limitu
    out = film_dir(film_id)
    tts.synthesize(script["script"], out / "voice.mp3", out / "alignment.json")
    print(f"Zapisano {out / 'voice.mp3'}")


if __name__ == "__main__":
    try:
        run_step(sys.argv[1])
    except (PipelineError, config.MissingConfig, IndexError) as exc:
        sys.exit(str(exc) or "Użycie: python -m pipeline.s4_voice <id-filmu>")
