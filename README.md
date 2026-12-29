# yt-ciekawostki

**EN:** A command-line Python pipeline that produces vertical trivia videos (YouTube Shorts) in Polish and English: topic and script generation, a manual fact-checking gate, AI voice-over, word-highlighted subtitles, stock footage selection and video assembly. Documentation below is in Polish.

**PL:** Lokalny pipeline w Pythonie do YouTube Shorts z ciekawostkami (bez twarzy), po polsku i po angielsku:
temat (Gemini) → scenariusz (Gemini) → **ręczna weryfikacja faktów** → lektor (ElevenLabs) → napisy → tło (Pixabay) → montaż (FFmpeg) → `final.mp4` + `metadata.txt`.
Nic nie wysyła się na YouTube automatycznie. Publikuje się ręcznie.

## Najważniejsze rozwiązania

- **Człowiek zatwierdza fakty:** lektor i montaż ruszają dopiero po odhaczeniu listy twierdzeń; zmiana tekstu scenariusza unieważnia zatwierdzenie (hash SHA-256).
- **Odporność na błędy API:** ponawianie z narastającą przerwą, brak ponawiania po wyczerpaniu limitu dziennego, zapasowy model Gemini.
- **Napisy z podświetlaniem słowa:** format ASS generowany z czasów znaków zwracanych przez syntezę mowy.
- **Dźwięk:** wyrównywanie głośności lektorów i muzyki, rotacja głosów między filmami.
- **Praca wsadowa i dwa kanały:** generowanie i montaż wielu filmów naraz, tłumaczenie zatwierdzonych scenariuszy na angielski.

**Technologie:** Python 3.12, FFmpeg (libass), REST API (Gemini, ElevenLabs, Pixabay), pytest.

## Wymagania i instalacja

- macOS, Homebrew, Python 3.12, FFmpeg z `libass` (tap `homebrew-ffmpeg/ffmpeg`)
- Środowisko wirtualne i zależności:

```bash
git clone https://github.com/kozior28/yt-ciekawostki.git
cd yt-ciekawostki
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env      # i wpisz klucze
```

Klucze w `.env`: `GEMINI_API_KEY`, `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `PIXABAY_API_KEY`.
Opcjonalnie `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL`. Plik `.env` jest w `.gitignore`. Nigdy nie wklejaj kluczy do czatu ani do commitów.

Uwaga o głosach: darmowy plan ElevenLabs nie pozwala używać przez API głosów z biblioteki (błąd 402) ani używać wyników komercyjnie. Do monetyzacji potrzebny jest płatny plan (od Startera). Szczegóły o lektorach: sekcja „Lektorzy (rotacja głosów)".

## Codzienna praca

Wszystkie komendy uruchamiasz z folderu projektu jako `.venv/bin/python cli.py ...`

| Komenda | Co robi |
|---|---|
| `run` | nowy temat + scenariusz + `claims.md`, potem **stop** do zatwierdzenia |
| `review <id>` | (od)nowa tworzy `claims.md` do ręcznej kontroli |
| `approve <id>` | zatwierdza (wymaga odhaczonych `[x]` w `claims.md`; `--force` pomija) |
| `reject <id> [powód]` | odrzuca scenariusz |
| `run <id>` | po zatwierdzeniu: lektor → napisy → tło → montaż → metadane |
| `batch <n>` | n nowych scenariuszy naraz (1–10), jedna weryfikacja faktów dla wszystkich |
| `buildall` | montuje wszystkie zatwierdzone filmy bez `final.mp4` i robi podglądy klipów (działa też z `-k en`) |
| `approve <id1> <id2> ...` | zatwierdza wiele filmów naraz (tak samo `translate`) |
| `list` | filmy i ich status |
| `clips <id>` | ponumerowane klipy tła + `clips_sheet.png` |
| `swap <id> <nr> [zapytanie]` | podmienia klip (stary trafia na czarną listę) |
| `remix <id>` | składa film od nowa z wybranych klipów, bez lektora (nie zużywa limitu ElevenLabs) |
| `rescene <id>` | nowe zapytania scen z Gemini (tekst bez zmian) |
| `voices` | głosy na koncie i w rotacji (`*` = w rotacji) |
| `voices add <voice_id>` | dodaje głos z biblioteki do konta i rotacji (zajmuje miejsce w planie) |
| `voices use <voice_id>` / `voices drop <voice_id>` | dodaje głos z konta do rotacji / usuwa go z rotacji |
| `library [fraza]` | polskie głosy z biblioteki i linki do próbek |
| `voice-test <id>` | próbki wszystkich głosów z rotacji na tym samym fragmencie (zużywa ok. 200 znaków na głos) |

Przepływ: `run` → sprawdź `claims.md` (zmień `- [ ]` na `- [x]`) → `approve <id>` → `run <id>` → obejrzyj → ewentualnie `clips` / `swap` / `remix`.

Tydzień naraz: `batch 5` → sprawdź `claims.md` każdego → `approve <id1> ... <id5>` → `buildall` → obejrzyj `clips_sheet.png` i podmień klipy (`swap`, `remix`) → `translate <id1> ... <id5>` → sprawdź angielskie `claims.md` → `-k en approve <id1> ...` → `-k en buildall`. Publikacje planujesz w Studio (data i godzina przy wgrywaniu). Limit Gemini (free: ok. 20 zapytań dziennie na główny model) wystarcza na kilka scenariuszy dziennie, więc przy `batch 5` możliwy jest przestój na modelu zapasowym.

Wynik trafia do `output/<id>/`: `final.mp4`, `metadata.txt` (tytuł, opis, tagi, atrybucja, lista kontrolna).

## Lektorzy (rotacja głosów)

Każdy nowy film dostaje **inny głos niż poprzedni**, wybrany spośród tych z `voices.json`, najrzadziej używanych (losowo przy remisie). Wybór zapisuje się w `output/<id>/script.json` (pole `voice`), więc `remix` i ponowne `run <id>` używają zawsze tego samego lektora. Głos jest losowany dopiero w kroku lektora, po `approve`.

`voices.json` (same identyfikatory głosów, nie klucze API):

```json
{"voices": [
  {"id": "rGH9gtijy0D7F144XWGo", "name": "Jacek"},
  {"id": "hq1SDzCP9HutY7Ea9PAW", "name": "Kinga", "speed": 1.05, "stability": 0.45}
]}
```

Każdy głos może nadpisać ustawienia syntezy `stability`, `similarity`, `style`, `speed`. Wartości domyślne: `VOICE_DEFAULTS` w `config.py` (0,5 / 0,75 / 0 / 1,0).

Jak dodać nowy głos: `library` → odsłuchaj próbkę z linku → `voices add <voice_id>` → `voice-test <id-filmu>` i odsłuchaj `output/voice_samples/`. Plan Starter ma 10 miejsc na głosy.

Bez `voices.json` używany jest jeden głos z `ELEVENLABS_VOICE_ID` w `.env`.

Uwagi: głosy z biblioteki mają własne warunki użycia komercyjnego, które sprawdzasz sam. Nie dodawaj klonów prawdziwych osób bez ich zgody. Głosy mówią w różnym tempie (ta sama treść trwa 14–20 s), więc przy wolnych głosach pilnuj długości Shorta (do 60 s).

## Kanał angielski (tłumaczenia)

Drugi kanał (`en`, odbiorcy międzynarodowi, jednostki metryczne) powstaje z **tłumaczeń zatwierdzonych polskich filmów**. Fakty sprawdzasz raz, po polsku; w angielskiej wersji kontrolujesz tylko tłumaczenie.

```bash
.venv/bin/python cli.py translate <id>        # tłumaczy zatwierdzony polski film (do output_en/<id>/)
.venv/bin/python cli.py -k en approve <id>    # po sprawdzeniu output_en/<id>/claims.md
.venv/bin/python cli.py -k en run <id>        # angielski lektor + napisy + ten sam montaż
```

Flaga `-k en` (lub `--kanal en`) przełącza dowolną komendę na kanał angielski: osobny folder `output_en/`, osobna rotacja lektorów (`voices_en.json`; głosy: `-k en library`, `-k en voices add <voice_id>`), angielska stopka opisu i hashtagi (`config.CHANNELS`). Klipy tła i muzyka są wspólne: `translate` kopiuje `bg_clips.json` z polskiego filmu (łącznie z Twoimi `swap`). `run` zachowuje istniejące klipy; nowy dobór: `newclips <id>`. Na kanale `en` komenda `new` jest zablokowana (filmy powstają z tłumaczeń).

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
  voices.py             # rotacja lektorów (wybór głosu per film)
  voices_cmd.py         # komendy voices / library / voice-test
  s5_subtitles.py       # napisy ASS
  s6_background.py      # klipy Pixabay, clips/swap
  s7_render.py          # montaż FFmpeg 1080x1920
  s8_package.py         # metadata.txt
  translate.py          # tłumaczenie zatwierdzonego filmu na angielski
  providers/            # llm_gemini.py, tts_elevenlabs.py (do podmiany)
voices.json             # lektorzy w rotacji (kanał angielski: voices_en.json)
music/                  # Twoja muzyka royalty-free + LICENSES.md
data/                   # topics.json, bad_clips.json, cache/
output/                 # gotowe filmy
tests/
```

Każdy krok uruchomisz osobno, np. `.venv/bin/python -m pipeline.s5_subtitles <id>`. Kroki rozmawiają przez pliki w `output/<id>/`.
Inny dostawca TTS: nowy plik w `pipeline/providers/` z funkcją `synthesize(text, out_mp3, out_alignment, voice)` (`voice` to słownik z `voices.json`) i zmiana importu w `s4_voice.py`.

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
