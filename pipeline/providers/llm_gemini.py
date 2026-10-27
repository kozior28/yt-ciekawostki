"""Klient Gemini. Inny model/dostawca = nowy plik z funkcją generate_json() o tym samym podpisie."""
import json

import config
from pipeline.common import PipelineError, request_with_retry

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def generate_json(prompt: str, schema: dict, temperature: float = 1.0) -> dict:
    """Próbuje głównego modelu; jeśli jest przeciążony (503 mimo retry), próbuje modelu zapasowego."""
    try:
        return _call(config.GEMINI_MODEL, prompt, schema, temperature)
    except PipelineError as exc:
        if "HTTP 503" not in str(exc) and "nie odpowiedział" not in str(exc):
            raise
        print(f"[Gemini] {config.GEMINI_MODEL} przeciążony — próbuję {config.GEMINI_FALLBACK}")
        return _call(config.GEMINI_FALLBACK, prompt, schema, temperature)


def _call(model: str, prompt: str, schema: dict, temperature: float) -> dict:
    """Wysyła prompt i zwraca sparsowany JSON zgodny z `schema`.

    responseMimeType + responseSchema każą Gemini odpowiadać wyłącznie poprawnym JSON-em
    o zadanej strukturze — nie musimy wyciągać go regexem z gadaniny modelu.
    """
    resp = request_with_retry(
        "POST", API.format(model=model), service="Gemini",
        headers={"x-goog-api-key": config.require("GEMINI_API_KEY")},   # klucz w nagłówku, nie w URL
        json={"contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"temperature": temperature,
                                   "responseMimeType": "application/json",
                                   "responseSchema": schema}},
        timeout=120,
    )
    data = resp.json()
    try:
        return json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
    except (KeyError, IndexError, json.JSONDecodeError) as exc:
        reason = (data.get("promptFeedback") or {}).get("blockReason") or data.get("candidates", [{}])[0].get("finishReason")
        raise PipelineError(f"Gemini zwrócił nieczytelną odpowiedź (powód: {reason}). Spróbuj ponownie.") from exc
