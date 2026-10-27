"""Krok TEMAT. Uruchom: python -m pipeline.s1_topic   (wypisuje i zapisuje nowy temat)"""
import difflib
import json
import re
import sys
import unicodedata
from datetime import date

import config
from pipeline.common import PipelineError
from pipeline.providers.llm_gemini import generate_json

SCHEMA = {"type": "OBJECT", "properties": {
    "topics": {"type": "ARRAY", "items": {"type": "STRING"}}}, "required": ["topics"]}

PROMPT = """Jesteś redaktorem polskiego kanału YouTube Shorts z ciekawostkami (bez twarzy).
Zaproponuj {n} różnych tematów ciekawostek: zaskakujących, konkretnych, sprawdzalnych
(nauka, historia, natura, ciało człowieka, kosmos, technologia, geografia, psychologia).
Każdy temat to jedno krótkie zdanie po polsku, np. "Dlaczego miód nigdy się nie psuje".
Unikaj tematów niepewnych, spiskowych i mitów podawanych jako fakty.
NIE powtarzaj ani nie parafrazuj tych już użytych tematów:
{used}
"""


def normalize(text: str) -> str:
    """Małe litery, bez polskich znaków i interpunkcji — do porównywania tematów."""
    text = unicodedata.normalize("NFKD", text.lower().replace("ł", "l"))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]+", "", text).strip()


def load_log() -> list[dict]:
    if config.TOPICS_LOG.exists():
        return json.loads(config.TOPICS_LOG.read_text(encoding="utf-8"))
    return []


def save_log(log: list[dict]) -> None:
    config.TOPICS_LOG.parent.mkdir(parents=True, exist_ok=True)
    config.TOPICS_LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")


def is_duplicate(topic: str, log: list[dict], threshold: float = 0.75) -> bool:
    """Duplikat = identyczny po normalizacji LUB bardzo podobny (difflib). Próg 0.75 jest
    łagodny; jeśli odrzuca za dużo/za mało, zmień go tutaj."""
    new = normalize(topic)
    return any(difflib.SequenceMatcher(None, new, normalize(e["topic"])).ratio() >= threshold for e in log)


def pick_topic(attempts: int = 3) -> str:
    log = load_log()
    used = "\n".join(f"- {e['topic']}" for e in log[-100:]) or "(brak)"
    for _ in range(attempts):
        candidates = generate_json(PROMPT.format(n=10, used=used), SCHEMA)["topics"]
        fresh = [t for t in candidates if not is_duplicate(t, log)]   # drugie sito, lokalne
        if fresh:
            log.append({"topic": fresh[0], "date": date.today().isoformat(), "film_id": None})
            save_log(log)
            return fresh[0]
    raise PipelineError("Gemini za każdym razem podał powtarzające się tematy — spróbuj ponownie.")


def attach_film(topic: str, film_id: str) -> None:
    log = load_log()
    for e in reversed(log):
        if e["topic"] == topic:
            e["film_id"] = film_id
            break
    save_log(log)


if __name__ == "__main__":
    try:
        print(pick_topic())
    except (PipelineError, config.MissingConfig) as exc:
        sys.exit(str(exc))
