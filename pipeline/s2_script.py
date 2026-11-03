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

SCENE_RULES = """5-7 ANGIELSKICH zapytań do stock wideo, PO KOLEI jak w scenariuszu (jedno na ok. 5 sekund lektora).
  Wyszukiwarka stock wideo dopasowuje luźno po tagach autorów, więc:
  * PIERWSZE zapytanie to najbardziej wyrazisty, ruchomy i barwny obraz wprost z tematu (pospolite hasło tematu, np.
    "octopus", "mushroom"): pierwsza klatka decyduje, czy widz zostanie, więc nie zaczynaj od ogólników ani laboratoriów;
  * co drugie zapytanie to samo główne hasło tematu, jedno lub dwa pospolite słowa (np. "banana", "octopus", "radiation");
  * pozostałe to proste, konkretne obrazy z 2-3 pospolitych słów (np. "banana plantation", "ocean waves");
  * NIE używaj rzadkich czynności ani fraz opisowych ("tentacles crawling", "heart beating slow"), zwracają przypadkowe
    klipy (karuzele, meduzy); NIE pisz "person holding X", "eating X", bo wychodzą przypadkowi ludzie i zwierzęta;
  * NIE używaj pojęć abstrakcyjnych ("longevity", "science concept") ani nazw własnych i zawodów;
  * zapytania mają pasować do tonu filmu: jeśli film uspokaja (np. "nie ma się czego bać"), unikaj mrocznych obrazów
    (opuszczone budynki, ruiny); jeśli temat jest niszowy, użyj ogólniejszego, ale realnego obrazu (np. "deep ocean")."""

PROMPT = """Napisz scenariusz polskiego YouTube Shorts (lektor, bez twarzy) na temat: "{topic}".

Zasady:
- script: czysty tekst do przeczytania na głos, {lo}-{hi} słów (ok. 25-30 sekund), po polsku.
- Pierwsze zdanie (maks. 10 słów) to od razu zaskakujące twierdzenie, paradoks lub liczba, np. "Zachód słońca na Marsie
  jest niebieski." Bez wstępów i definicji typu "X jest nazywany...", "Czy wiesz, że...", "Dzisiaj opowiem...".
- Krótkie zdania, potoczny ale poprawny język.
- Zakończenie: jedno krótkie pytanie do widza, na które łatwo odpowiedzieć lub się pokłócić (np. "Wiedziałeś o tym?",
  "Co zaskoczyło Cię bardziej?"), nie "Chciałbyś...?". Najlepiej, gdy ostatnie zdanie płynnie wraca do hooka,
  żeby film dobrze się zapętlał.
- Bez emotikon, nawiasów, didaskaliów, list i nagłówków — tylko tekst lektora.
- Liczby i skróty pisz słowami tak, jak się je czyta ("dwa tysiące", nie "2000").
- Tylko fakty, które jesteś pewien; nie wymyślaj liczb, nazwisk ani źródeł.
- title: chwytliwy tytuł do 70 znaków.
- keywords: 3-5 ANGIELSKICH haseł do wyszukania filmów w stock wideo (konkretne obrazy,
  np. "honey jar", "ancient egypt"), od najlepszego.
- scene_queries: {scene_rules}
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


SCENE_PROMPT = """Do poniższego scenariusza polskiego Shorts podaj {scene_rules}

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
    d["scene_queries"] = generate_json(SCENE_PROMPT.format(scene_rules=SCENE_RULES, script=d["script"]), SCENE_SCHEMA, temperature=0.7)["scene_queries"]
    (film_dir(film_id) / "script.json").write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    return d["scene_queries"]


def write_script(topic: str, film_id: str, attempts: int = 3) -> dict:
    lo, hi = config.SCRIPT_WORDS
    prompt = PROMPT.format(topic=topic, lo=lo + 10, hi=hi - 10, scene_rules=SCENE_RULES)   # celujemy w środek zakresu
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
