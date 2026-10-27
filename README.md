# yt-ciekawostki

Lokalny pipeline do polskich YouTube Shorts z ciekawostkami (bez twarzy):
temat (Gemini) → scenariusz (Gemini) → **Twoja weryfikacja** → lektor (ElevenLabs) → napisy → tło (Pixabay) → montaż (FFmpeg) → `final.mp4` + `metadata.txt`.
Nic nie wysyła się na YouTube. Publikujesz ręcznie.

## Wymagania i instalacja

- macOS, Homebrew, Python 3.12, FFmpeg z `libass` (tap `homebrew-ffmpeg/ffmpeg`)
- Środowisko wirtualne i zależności:

```bash
cd /Users/kozior/yt-ciekawostki
/opt/homebrew/bin/python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env      # i wpisz klucze
```

Klucze w `.env`: `GEMINI_API_KEY`, `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `PIXABAY_API_KEY`.
Opcjonalnie `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL`. Plik `.env` jest w `.gitignore`. Nigdy nie wklejaj kluczy do czatu ani do commitów.

Uwaga o głosach: darmowy plan ElevenLabs nie pozwala używać przez API głosów z biblioteki (błąd 402). Działają głosy `premade`.

## Codzienna praca

Wszystkie komendy uruchamiasz z folderu projektu jako `.venv/bin/python cli.py ...`

| Komenda | Co robi |
|---|---|
| `run` | nowy temat + scenariusz + `claims.md`, potem **stop** do zatwierdzenia |
| `review <id>` | (od)nowa tworzy `claims.md` do ręcznej kontroli |
| `approve <id>` | zatwierdza (wymaga odhaczonych `[x]` w `claims.md`; `--force` pomija) |
| `reject <id> [powód]` | odrzuca scenariusz |
| `run <id>` | po zatwierdzeniu: lektor → napisy → tło → montaż → metadane |
| `list` | filmy i ich status |
| `clips <id>` | ponumerowane klipy tła + `clips_sheet.png` |
| `swap <id> <nr> [zapytanie]` | podmienia klip (stary trafia na czarną listę) |
| `remix <id>` | składa film od nowa z wybranych klipów, bez lektora (nie zużywa limitu ElevenLabs) |
| `rescene <id>` | nowe zapytania scen z Gemini (tekst bez zmian) |

Przepływ: `run` → sprawdź `claims.md` (zmień `- [ ]` na `- [x]`) → `approve <id>` → `run <id>` → obejrzyj → ewentualnie `clips` / `swap` / `remix`.

Wynik trafia do `output/<id>/`: `final.mp4`, `metadata.txt` (tytuł, opis, tagi, atrybucja, lista kontrolna).

## Struktura

```
cli.py                  # punkt wejścia
config.py               # ścieżki, stałe, czytanie .env
pipeline/
  common.py             # retry HTTP, FFmpeg, błędy
  s1_topic.py           # temat + log duplikatów (data/topics.json)
  s2_script.py          # scenariusz JSON z Gemini
  s3_review.py          # claims.md, approve/reject, bramka
  s4_voice.py           # lektor (+ czasy znaków do napisów)
  s5_subtitles.py       # napisy ASS
  s6_background.py      # klipy Pixabay, clips/swap
  s7_render.py          # montaż FFmpeg 1080x1920
  s8_package.py         # metadata.txt
  providers/            # llm_gemini.py, tts_elevenlabs.py (do podmiany)
music/                  # Twoja muzyka royalty-free + LICENSES.md
data/                   # topics.json, bad_clips.json, cache/
output/                 # gotowe filmy
tests/
```

Każdy krok uruchomisz osobno, np. `.venv/bin/python -m pipeline.s5_subtitles <id>`. Kroki rozmawiają przez pliki w `output/<id>/`.
Inny dostawca TTS: nowy plik w `pipeline/providers/` z funkcją `synthesize(text, out_mp3, out_alignment)` i zmiana importu w `s4_voice.py`.

## Strojenie

- Napisy: `FONT_SIZE`, `OUTLINE`, `SHADOW`, `HIGHLIGHT`, `MAX_WORDS`, `MAX_CHARS` na górze `pipeline/s5_subtitles.py`; przyciemnienie tła: `VIDEO_DIM` w `config.py`
- Głośność muzyki: `MUSIC_MEAN_DB` w `config.py` (docelowa średnia w miksie, wyrównuje różne utwory)
- Długość scenariusza: `SCRIPT_WORDS` w `config.py`
- Próg duplikatów tematów: `threshold` w `is_duplicate` (`s1_topic.py`)

## Testy

```bash
.venv/bin/python -m pytest -q tests
```

## Przed publikacją (szczegóły w metadata.txt)

- Obejrzyj film, sprawdź twierdzenia w niezależnych źródłach.
- Licencja muzyki (wpisz w `music/LICENSES.md`).
- Darmowy plan ElevenLabs: brak użycia komercyjnego, wymóg podania źródła.
- Zasady YouTube o treściach syntetycznych i licencja Pixabay (mogą się zmienić).
