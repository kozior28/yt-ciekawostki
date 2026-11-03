"""Tłumaczenie zatwierdzonego polskiego scenariusza na angielski (kanał en).
Uruchom: .venv/bin/python cli.py translate <id-filmu>
Fakty były sprawdzone w polskim filmie, więc w wersji angielskiej kontrolujesz tylko tłumaczenie."""
import json
import sys

import config
from pipeline.common import PipelineError
from pipeline.providers.llm_gemini import generate_json
from pipeline.s2_script import word_count

SCHEMA = {"type": "OBJECT", "properties": {
    "title": {"type": "STRING"},
    "script": {"type": "STRING"},
    "description": {"type": "STRING"},
    "tags": {"type": "ARRAY", "items": {"type": "STRING"}},
    "notes": {"type": "ARRAY", "items": {"type": "STRING"}}},
    "required": ["title", "script", "description", "tags", "notes"]}

PROMPT = """Translate and adapt the Polish YouTube Shorts script below into natural spoken English for an
INTERNATIONAL audience (not specific to the US or UK). The narration will be read aloud by a voice actor.

Rules:
- Do NOT add, remove or change any facts, numbers, names or hedges ("about", "may"). Keep the meaning exactly.
- Keep the strong hook as the first sentence, short spoken sentences, and end with a question to the viewers.
- script: {lo}-{hi} words, plain text for narration only: no emoji, brackets, lists or stage directions.
- Write numbers the way they are spoken ("four hundred", "nine tonnes"); use metric units.
- References that only a Polish audience understands: keep the fact but add a few words of context (for example
  "King Sigismund III Vasa of Poland"). List every such adaptation in "notes" (one short sentence each, in English).
  Also list in "notes" anything you could not translate literally.
- title: catchy, at most 70 characters, no clickbait that the facts do not support.
- description: write it fresh from the translated script (do NOT translate the Polish description word for word, it may
  be generic): 2-3 sentences with a concrete hook, the key fact, a one-sentence caveat if the original simplifies
  something, and a short question to viewers at the end. No hashtags, links or subscribe lines.
- tags: 6-10 English YouTube tags (short phrases, no #).

Polish source (JSON):
{source}
"""


def src_path(film_id: str):
    return config.CHANNELS["pl"]["output"] / film_id / "script.json"


def translate_film(film_id: str, force: bool = False) -> dict:
    path = src_path(film_id)
    if not path.exists():
        raise PipelineError(f"Brak polskiego filmu {film_id} (szukano w {path.parent}).")
    src = json.loads(path.read_text(encoding="utf-8"))
    if src.get("status") != "approved":
        raise PipelineError("Tłumaczyć można tylko zatwierdzony scenariusz (fakty muszą być sprawdzone). "
                            f"Najpierw: .venv/bin/python cli.py approve {film_id}")
    dest_dir = config.CHANNELS["en"]["output"] / film_id
    dest = dest_dir / "script.json"
    if dest.exists() and not force:
        raise PipelineError(f"Film {film_id} jest już przetłumaczony ({dest}). Użyj --force, aby nadpisać.")

    n_src = word_count(src["script"])          # długość tłumaczenia wynika z oryginału, nie z limitu nowych scenariuszy
    lo, hi = round(n_src * 0.8), round(n_src * 1.25)
    payload = json.dumps({k: src.get(k) for k in ("title", "script", "description", "tags", "claims")},
                         ensure_ascii=False, indent=2)
    for _ in range(3):
        t = generate_json(PROMPT.format(lo=round(n_src * 0.9), hi=round(n_src * 1.1), source=payload), SCHEMA, temperature=0.4)
        n = word_count(t["script"])
        if lo <= n <= hi:
            break
        print(f"[Tłumaczenie] {n} słów poza zakresem {lo}-{hi} — tłumaczę ponownie...")
    else:
        raise PipelineError(f"Tłumaczenie nie mieści się w {lo}-{hi} słowach po 3 próbach.")

    data = {**src, "title": t["title"], "script": t["script"], "description": t["description"], "tags": t["tags"],
            "language": "en", "translation_notes": t["notes"], "status": "pending_review",
            "source": {"channel": "pl", "film_id": film_id}}
    for k in ("approved_at", "approved_hash", "voice", "reject_reason"):
        data.pop(k, None)             # zatwierdzenie i lektor dotyczą polskiego tekstu, nie angielskiego
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    (dest_dir / "claims.md").write_text(review_text(film_id, src, data), encoding="utf-8")
    clips = path.parent / "bg_clips.json"
    if clips.exists():                       # to samo tło (łącznie z Twoimi swap-ami): klipy nie zależą od języka
        (dest_dir / "bg_clips.json").write_text(clips.read_text(encoding="utf-8"), encoding="utf-8")
    return data


def review_text(film_id: str, src: dict, dst: dict) -> str:
    notes = "\n".join(f"- {n}" for n in dst["translation_notes"]) or "- (brak)"
    claims = "\n".join(f"- {c['claim']}" for c in src.get("claims", []))
    return f"""# Kontrola tłumaczenia: {dst['title']}

Status: **pending_review**. Fakty zostały sprawdzone w polskim filmie; tu sprawdzasz tylko, czy tłumaczenie ich nie zmieniło.

## Polski oryginał (zatwierdzony)

{src['script']}

## Tłumaczenie angielskie (możesz je poprawić w script.json — zmiana unieważnia zatwierdzenie)

{dst['script']}

## Uwagi tłumacza (adaptacje)

{notes}

## Twierdzenia z oryginału (do porównania)

{claims}

## Lista kontrolna (odhacz `[x]`)
Potem: `.venv/bin/python cli.py -k en approve {film_id}`

- [ ] Liczby, jednostki i nazwy zgadzają się z polskim oryginałem
- [ ] Tłumaczenie niczego nie dodaje ani nie zmienia (przeczytaj uwagi tłumacza)
- [ ] Brzmi naturalnie czytane na głos, hak na początku działa
"""


if __name__ == "__main__":
    try:
        d = translate_film(sys.argv[1], "--force" in sys.argv)
        print(f"{d['title']}\n\n{d['script']}")
    except (PipelineError, config.MissingConfig, IndexError) as exc:
        sys.exit(str(exc) or "Użycie: python -m pipeline.translate <id-filmu>")
