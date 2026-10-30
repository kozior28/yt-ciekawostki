"""Wspólne narzędzia: HTTP z retry, uruchamianie FFmpeg, katalog filmu."""
import json
import random
import subprocess
import time
from pathlib import Path

import requests

import config


class PipelineError(Exception):
    """Błąd z czytelnym komunikatem dla użytkownika (bez śladu stosu)."""


# Kody, przy których ponowna próba ma sens (limit zapytań / chwilowa awaria serwera).
RETRY_STATUS = {429, 500, 502, 503, 504}


def request_with_retry(method: str, url: str, *, service: str, max_tries: int = 4, **kwargs) -> requests.Response:
    """Wysyła zapytanie HTTP; przy 429/5xx/timeout czeka i ponawia z rosnącą przerwą.

    Przerwy: 2 s, 4 s, 8 s ... (+ losowy jitter). Jeśli serwer podał nagłówek
    Retry-After, respektujemy go. Błędy 4xx (zły klucz, brak limitu) NIE są
    ponawiane — od razu rzucamy czytelny komunikat.
    """
    kwargs.setdefault("timeout", 60)
    for attempt in range(1, max_tries + 1):
        try:
            resp = requests.request(method, url, **kwargs)
        except (requests.ConnectionError, requests.Timeout) as exc:
            if attempt == max_tries:
                what = "serwer nie odpowiedział w czasie (jest przeciążony?)" if isinstance(exc, requests.Timeout) else "brak połączenia, sprawdź internet"
                raise PipelineError(f"{service}: {what} ({exc.__class__.__name__}). Spróbuj ponownie za chwilę.") from exc
            _sleep(attempt, None, service, "problem z połączeniem")
            continue

        if resp.ok:
            return resp
        # Dzienny limit (np. darmowy plan Gemini: "PerDay") nie odnowi się po kilku sekundach — ponawianie tylko
        # zużywa kolejne zapytania, więc od razu zwracamy błąd (wywołujący może użyć modelu zapasowego).
        daily_limit = resp.status_code == 429 and "PerDay" in resp.text
        if resp.status_code in RETRY_STATUS and attempt < max_tries and not daily_limit:
            _sleep(attempt, resp.headers.get("Retry-After"), service, f"HTTP {resp.status_code}")
            continue
        raise PipelineError(explain_http_error(service, resp))
    raise PipelineError(f"{service}: nie udało się po {max_tries} próbach.")


def _sleep(attempt: int, retry_after: str | None, service: str, why: str) -> None:
    delay = float(retry_after) if retry_after and retry_after.isdigit() else 2 ** attempt + random.random()
    print(f"[{service}] {why} — ponawiam za {delay:.0f} s (próba {attempt})")
    time.sleep(delay)


def explain_http_error(service: str, resp: requests.Response) -> str:
    hints = {
        400: "nieprawidłowe zapytanie",
        401: "klucz API odrzucony albo wyczerpany limit znaków (sprawdź .env i panel konta)",
        402: "ta funkcja wymaga płatnego planu",
        403: "brak uprawnień do tej funkcji (plan?)",
        404: "nie znaleziono zasobu (np. zły VOICE_ID)",
        422: "serwer odrzucił dane (np. zły VOICE_ID lub parametry)",
        429: "przekroczony limit zapytań (minutowy lub dzienny) — spróbuj później",
    }
    hint = hints.get(resp.status_code, "nieoczekiwany błąd")
    return f"{service}: HTTP {resp.status_code} — {hint}. Odpowiedź serwera: {resp.text[:300]}"


def film_dir(film_id: str) -> Path:
    path = config.OUTPUT_DIR / film_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def load_script(film_id: str) -> dict:
    path = film_dir(film_id) / "script.json"
    if not path.exists():
        raise PipelineError(f"Brak {path}. Utwórz go (title, script, keywords) i spróbuj ponownie.")
    return json.loads(path.read_text(encoding="utf-8"))


def run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    """Uruchamia zewnętrzne polecenie; przy błędzie pokazuje koniec logu FFmpeg."""
    try:
        return subprocess.run(cmd, check=True, capture_output=True, text=True, cwd=cwd)
    except FileNotFoundError as exc:
        raise PipelineError(f"Nie znaleziono programu '{cmd[0]}'. Zainstaluj: brew install ffmpeg") from exc
    except subprocess.CalledProcessError as exc:
        raise PipelineError(f"{cmd[0]} zakończył się błędem:\n{exc.stderr[-1500:]}") from exc


def audio_duration(path: Path) -> float:
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", str(path)])
    return float(out.stdout.strip())
