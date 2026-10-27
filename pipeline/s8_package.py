"""Krok WYNIK. Uruchom: python -m pipeline.s8_package <id-filmu>
Zapisuje metadata.txt (tytuł, opis, tagi, atrybucja, lista kontrolna) obok final.mp4."""
import json
import re
import sys

import config
from pipeline.common import PipelineError, film_dir, load_script

TITLE_MAX, TAGS_MAX_CHARS = 100, 500       # limity YouTube


def fallback_description(script: str) -> str:
    """Dla starszych scenariuszy bez pola description: dwa pierwsze zdania lektora."""
    sentences = re.split(r"(?<=[.?!])\s+", script.strip())
    return " ".join(sentences[:2])


def fit_tags(tags: list[str]) -> list[str]:
    """Usuwa duplikaty i przycina listę do limitu 500 znaków YouTube."""
    out, total = [], 0
    for t in dict.fromkeys(x.strip().lstrip("#") for x in tags if x.strip()):
        if total + len(t) + 1 > TAGS_MAX_CHARS:
            break
        out.append(t)
        total += len(t) + 1
    return out


def build_metadata(d: dict, clips: list[dict], music: str) -> str:
    title = d["title"][:TITLE_MAX]
    description = d.get("description") or fallback_description(d["script"])
    tags = fit_tags(d.get("tags") or d.get("keywords", []))
    hashtags = "#Shorts #ciekawostki " + " ".join("#" + re.sub(r"\W+", "", t) for t in tags[:3])
    credits = "\n".join(f"- {c['author']} — {c['page']}" for c in clips) or "- (brak)"
    return f"""TYTUŁ
{title}

OPIS (wklej do YouTube)
{description}

{hashtags}

Wideo w tle: Pixabay (licencja Pixabay). Autorzy klipów:
{credits}
Muzyka: {music}
Lektor: wygenerowany syntetycznie (ElevenLabs).

TAGI (po przecinku)
{", ".join(tags)}

LISTA KONTROLNA PRZED PUBLIKACJĄ
[ ] Obejrzałem film w całości (obraz pasuje do treści, napisy zgadzają się z głosem)
[ ] Twierdzenia w claims.md sprawdziłem w niezależnych źródłach
[ ] Muzyka z folderu music/ ma licencję zezwalającą na YouTube/monetyzację (music/LICENSES.md)
[ ] Plan ElevenLabs pozwala na użycie komercyjne (darmowy plan: nie) i spełniam wymóg podania źródła
[ ] Sprawdziłem aktualne zasady YouTube o oznaczaniu treści syntetycznych/zmienionych
[ ] Sprawdziłem aktualną licencję Pixabay: https://pixabay.com/service/license-summary/
"""


def run_step(film_id: str) -> None:
    d = load_script(film_id)
    out = film_dir(film_id)
    if not (out / "final.mp4").exists():
        raise PipelineError("Brak final.mp4 — najpierw montaż.")
    clips_path = out / "bg_clips.json"
    clips = json.loads(clips_path.read_text(encoding="utf-8")) if clips_path.exists() else []
    music_path = out / "music_used.txt"
    music = music_path.read_text(encoding="utf-8") if music_path.exists() else "brak"
    (out / "metadata.txt").write_text(build_metadata(d, clips, music), encoding="utf-8")
    print(f"Gotowe: {out / 'final.mp4'}\n        {out / 'metadata.txt'}")


if __name__ == "__main__":
    try:
        run_step(sys.argv[1])
    except (PipelineError, config.MissingConfig, IndexError) as exc:
        sys.exit(str(exc) or "Użycie: python -m pipeline.s8_package <id-filmu>")
