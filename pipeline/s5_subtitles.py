"""Krok NAPISY. Uruchom: python -m pipeline.s5_subtitles <id-filmu>
Czyta alignment.json (czasy znaków z ElevenLabs) i zapisuje subs.ass."""
import json
import sys

import config
from pipeline.common import PipelineError, film_dir

MAX_WORDS = 3          # tyle słów naraz na ekranie
MAX_CHARS = 24         # i nie więcej znaków w jednym napisie
FONT, FONT_SIZE = "Arial Black", 80
OUTLINE, SHADOW = 10, 4       # gruby obrys i cień: czytelność na jasnych klipach (lodowiec, wodospad)
HIGHLIGHT = "&H0000D4FF"      # kolor aktualnie czytanego słowa (ASS: &HAABBGGRR, tu żółty); reszta jest biała
WHITE = "&H00FFFFFF"
BREAK_AFTER = ".?!…"   # koniec zdania zawsze zamyka napis


def words_from_alignment(al: dict) -> list[dict]:
    """Składa znaki z czasami w słowa: słowo = ciąg znaków bez spacji; start = początek
    pierwszego znaku, koniec = koniec ostatniego."""
    words, cur = [], None
    for ch, st, en in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            cur = None
            continue
        if cur is None:
            cur = {"text": "", "start": st, "end": en}
            words.append(cur)
        cur["text"] += ch
        cur["end"] = en
    return words


def group_words(words: list[dict]) -> list[dict]:
    """Grupuje słowa po MAX_WORDS/MAX_CHARS; koniec zdania zamyka grupę."""
    groups, cur = [], []
    for w in words:
        if cur and (len(cur) >= MAX_WORDS or len(" ".join(x["text"] for x in cur + [w])) > MAX_CHARS):
            groups.append(cur)
            cur = []
        cur.append(w)
        if w["text"][-1] in BREAK_AFTER:
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    out = []
    for g in groups:
        texts = [w["text"].upper() for w in g]
        texts[-1] = texts[-1].rstrip(",;:")
        out.append({"text": " ".join(texts), "start": g[0]["start"], "end": g[-1]["end"],
                    "words": [{"text": t, "start": w["start"]} for t, w in zip(texts, g)]})
    return out


def ass_time(t: float) -> str:
    cs = round(t * 100)
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def build_ass(groups: list[dict]) -> str:
    W, H = config.VIDEO_W, config.VIDEO_H
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Shorts,{FONT},{FONT_SIZE},{WHITE},{WHITE},&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,{OUTLINE},{SHADOW},5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    for i, g in enumerate(groups):
        # napis (grupa) trwa do startu następnego, ale najwyżej 0,4 s po ostatnim słowie
        group_end = g["end"] + 0.4
        if i + 1 < len(groups):
            group_end = min(group_end, groups[i + 1]["start"])
        group_end = max(group_end, g["end"])
        # Jedno zdarzenie na słowo: cała grupa jest widoczna, a aktualnie czytane słowo ma kolor HIGHLIGHT.
        # Zdarzenie słowa trwa od jego startu do startu następnego (bez dziur i migania).
        for j, w in enumerate(g["words"]):
            start = g["start"] if j == 0 else w["start"]
            end = g["words"][j + 1]["start"] if j + 1 < len(g["words"]) else group_end
            text = " ".join(f"{{\\1c{HIGHLIGHT}&}}{x['text']}{{\\1c{WHITE}&}}" if k == j else x["text"]
                            for k, x in enumerate(g["words"]))
            events.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Shorts,,0,0,0,,{text}")
    return head + "\n".join(events) + "\n"


def run_step(film_id: str) -> None:
    out = film_dir(film_id)
    al_path = out / "alignment.json"
    if not al_path.exists():
        raise PipelineError(f"Brak {al_path.name} — najpierw krok lektora.")
    groups = group_words(words_from_alignment(json.loads(al_path.read_text(encoding="utf-8"))))
    (out / "subs.ass").write_text(build_ass(groups), encoding="utf-8")
    print(f"Zapisano {out / 'subs.ass'} ({len(groups)} napisów)")


if __name__ == "__main__":
    try:
        run_step(sys.argv[1])
    except (PipelineError, config.MissingConfig, IndexError) as exc:
        sys.exit(str(exc) or "Użycie: python -m pipeline.s5_subtitles <id-filmu>")
