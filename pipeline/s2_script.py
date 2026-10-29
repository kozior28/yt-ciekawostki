"""Krok SCENARIUSZ. Uruchom: python -m pipeline.s2_script "<temat>" <id-filmu>"""
import json
import sys

import config
from pipeline.common import PipelineError, film_dir
from pipeline.providers.llm_gemini import generate_json

SCHEMA = {"type": "OBJECT", "properties": {
    "title": {"type": "STRING"},
    "script": {"type": "STRING"},
    "keywords": {"type": "ARRAY", "items": {"type": "STRING"}},
    "scene_queries": {"type": "ARRAY", "items": {"type": "STRING"}},
    "description": {"type": "STRING"},
    "tags": {"type": "ARRAY", "items": {"type": "STRING"}},
    "claims": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
        "claim": {"type": "STRING"}, "source_hint": {"type": "STRING"}},
        "required": ["claim", "source_hint"]}}},
    "required": ["title", "script", "keywords", "scene_queries", "description", "tags", "claims"]}

PROMPT = """Napisz scenariusz polskiego YouTube Shorts (lektor, bez twarzy) na temat: "{topic}".

Zasady:
- script: czysty tekst do przeczytania na głos, {lo}-{hi} słów (ok. 30-50 sekund), po polsku.
- Pierwsze zdanie to mocny hook, który zatrzymuje scrollowanie (pytanie, paradoks, liczba).
- Krótkie zdania, potoczny ale poprawny język, zakończ puentą lub pytaniem do widza.
- Bez emotikon, nawiasów, didaskaliów, list i nagłówków — tylko tekst lektora.
- Liczby i skróty pisz słowami tak, jak się je czyta ("dwa tysiące", nie "2000").
- Tylko fakty, które jesteś pewien; nie wymyślaj liczb, nazwisk ani źródeł.
- title: chwytliwy tytuł do 70 znaków.
- keywords: 3-5 ANGIELSKICH haseł do wyszukania filmów w stock wideo (konkretne obrazy,
  np. "honey jar", "ancient egypt"), od najlepszego.
- scene_queries: 7-9 ANGIELSKICH zapytań do stock wideo, PO KOLEI jak w scenariuszu (jedno na ok. 5 sekund
  lektora). Każde to 2-4 słowa opisujące KONKRETNY, FILMOWALNY obraz pasujący do tego fragmentu
  (np. "greenland shark swimming", "arctic ice underwater"), nie pojęcia abstrakcyjne ("longevity").
  Jeśli temat jest niszowy i trudno o dosłowne ujęcia, użyj ogólniejszych, ale realnych (np. "deep ocean").
- description: 2-3 zdania opisu pod filmem po polsku: konkretna obietnica lub hak, najważniejszy fakt, a na końcu
  krótkie pytanie do widzów (np. "A Ty, wiesz...? Napisz w komentarzu!"). Jeśli scenariusz coś upraszcza lub
  twierdzenie zależy od warunków, dodaj jedno zdanie zastrzeżenia. Bez hashtagów, linków i dopisku o subskrypcji.
- tags: 6-10 polskich tagów YouTube (krótkie frazy, bez #).
- claims: WSZYSTKIE twierdzenia faktograficzne ze scenariusza (liczby, daty, nazwy, zależności),
  każde jako osobne zdanie, z podpowiedzią źródła (source_hint: np. nazwa instytucji lub
  hasło do sprawdzenia; wpisz "brak pewnego źródła", jeśli nie wiesz).
"""


def word_count(text: str) -> int:
    return len(text.split())


SCENE_PROMPT = """Do poniższego scenariusza polskiego Shorts podaj 7-9 ANGIELSKICH zapytań do stock wideo,
PO KOLEI jak w tekście (jedno na ok. 5 sekund lektora). Każde: 2-4 słowa opisujące konkretny, filmowalny
obraz pasujący do danego fragmentu, bez pojęć abstrakcyjnych.

Scenariusz:
{script}
"""
SCENE_SCHEMA = {"type": "OBJECT", "properties": {"scene_queries": {"type": "ARRAY", "items": {"type": "STRING"}}},
                "required": ["scene_queries"]}


def rescene(film_id: str) -> list[str]:
    """Generuje scene_queries dla istniejącego scenariusza (stare filmy lub ponowne losowanie).
    Nie zmienia tekstu, więc zatwierdzenie (hash) zostaje ważne."""
    from pipeline.common import load_script
    d = load_script(film_id)
    d["scene_queries"] = generate_json(SCENE_PROMPT.format(script=d["script"]), SCENE_SCHEMA, temperature=0.7)["scene_queries"]
    (film_dir(film_id) / "script.json").write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    return d["scene_queries"]


def write_script(topic: str, film_id: str, attempts: int = 3) -> dict:
    lo, hi = config.SCRIPT_WORDS
    prompt = PROMPT.format(topic=topic, lo=lo + 10, hi=hi - 10)   # celujemy w środek zakresu
    for _ in range(attempts):
        data = generate_json(prompt, SCHEMA, temperature=0.8)
        n = word_count(data["script"])
        if lo <= n <= hi and data["keywords"] and data["claims"]:
            data.update(topic=topic, status="pending_review")   # etap 3: zatwierdzenie
            (film_dir(film_id) / "script.json").write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            return data
        print(f"[Scenariusz] {n} słów poza zakresem {lo}-{hi} — generuję ponownie...")
    raise PipelineError(f"Gemini nie trzymał się długości {lo}-{hi} słów po {attempts} próbach.")


if __name__ == "__main__":
    try:
        d = write_script(sys.argv[1], sys.argv[2])
        print(f"{d['title']}\n\n{d['script']}")
    except (PipelineError, config.MissingConfig, IndexError) as exc:
        sys.exit(str(exc) or 'Użycie: python -m pipeline.s2_script "<temat>" <id-filmu>')
