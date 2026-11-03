"""Krok TŁO (Pixabay). Uruchom: python -m pipeline.s6_background <id-filmu>
Wybiera po jednym klipie na ~5 s lektora, w kolejności scen, i zapisuje listę w bg_clips.json.
Podmiana pojedynczego klipu: .venv/bin/python cli.py swap <id> <numer> [nowe zapytanie]"""
import json
import math
import sys

import config
from pipeline.common import PipelineError, audio_duration, film_dir, load_script, request_with_retry

API = "https://pixabay.com/api/videos/"
SECONDS_PER_CLIP = 5.0
MIN_CLIP_SECONDS = 4
# Klipy z takimi tagami to materiał do kompozycji (zielone tło, przezroczystość) — w filmie wyglądają źle.
BAD_TAGS = ("green screen", "greenscreen", "chroma", "alpha", "transparent", "overlay", "background loop")


def load_bad_ids() -> set[int]:
    if config.BAD_CLIPS.exists():
        return set(json.loads(config.BAD_CLIPS.read_text(encoding="utf-8")))
    return set()


def ban_clip(clip_id: int) -> None:
    ids = load_bad_ids() | {clip_id}
    config.BAD_CLIPS.parent.mkdir(parents=True, exist_ok=True)
    config.BAD_CLIPS.write_text(json.dumps(sorted(ids)), encoding="utf-8")


def acceptable(hit: dict, bad_ids: set[int]) -> bool:
    tags = hit.get("tags", "").lower()
    return (hit["id"] not in bad_ids and hit.get("duration", 99) >= MIN_CLIP_SECONDS
            and not any(b in tags for b in BAD_TAGS))


def search(query: str) -> list[dict]:
    """Zwraca przefiltrowane klipy dla hasła. 'medium' (zwykle 1080p) przed 'large' (często 4K, ogromne
    pliki); odrzucamy małe klipy, filmy animowane (video_type=film), zielone ekrany i klipy z blacklisty."""
    resp = request_with_retry("GET", API, service="Pixabay", params={
        "key": config.require("PIXABAY_API_KEY"), "q": query, "per_page": 30,
        "safesearch": "true", "video_type": "film"})
    bad = load_bad_ids()
    clips = []
    for hit in resp.json().get("hits", []):
        if not acceptable(hit, bad):
            continue
        for quality in ("medium", "large"):
            v = hit["videos"].get(quality)
            if v and v["url"] and max(v["width"], v["height"]) >= 1080:
                clips.append({"id": hit["id"], "url": v["url"], "author": hit["user"],
                              "page": hit["pageURL"], "query": query})
                break
    return clips


def pick_in_order(pools: list[list[dict]], n: int) -> list[dict]:
    """Klip i bierze z listy i (zapytanie dla i-tej sceny); gdy ta lista jest pusta albo wyczerpana,
    bierze pierwszy wolny z innej. Żaden klip nie powtarza się."""
    chosen, seen = [], set()
    for i in range(n):
        order = pools[i % len(pools):] + pools[:i % len(pools)]
        for pool in order:
            clip = next((c for c in pool if c["id"] not in seen), None)
            if clip:
                seen.add(clip["id"])
                chosen.append(clip)
                break
    return chosen


def download(clip: dict) -> str:
    path = config.CACHE_DIR / f"pixabay_{clip['id']}.mp4"
    if not path.exists():
        print(f"[Pixabay] pobieram klip {clip['id']}...")
        config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_bytes(request_with_retry("GET", clip["url"], service="Pixabay", timeout=180).content)
    return str(path)


def run_step(film_id: str, refresh: bool = False) -> None:
    """Dobiera klipy; jeśli bg_clips.json już istnieje, zachowuje go (Twoje swap-y i klipy skopiowane z wersji
    polskiej nie giną przy ponownym run). Nowy dobór: refresh=True (cli.py newclips <id>)."""
    script = load_script(film_id)
    out = film_dir(film_id)
    if (out / "bg_clips.json").exists() and not refresh:
        print("[Pixabay] zachowuję istniejące klipy (bg_clips.json). Nowy dobór: .venv/bin/python cli.py newclips " + film_id)
        return
    voice = out / "voice.mp3"
    if not voice.exists():
        raise PipelineError("Brak voice.mp3 — najpierw krok lektora (potrzebna długość filmu).")
    need = max(1, math.ceil((audio_duration(voice) + config.TAIL_SECONDS) / SECONDS_PER_CLIP))

    queries = script.get("scene_queries") or script["keywords"]    # stare scenariusze: słowa kluczowe
    pools = [search(q) for q in queries]
    chosen = pick_in_order(pools, need)
    if not chosen:
        raise PipelineError(f"Pixabay: brak klipów dla {queries}. Spróbuj innych (angielskich) zapytań.")
    manifest = [{**c, "file": download(c)} for c in chosen]
    (out / "bg_clips.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Zapisano bg_clips.json: {len(manifest)} klipów (potrzeba było {need})")


def list_clips(film_id: str) -> None:
    """Wypisuje ponumerowane klipy z czasem startu i zapytaniem oraz zapisuje clips_sheet.png
    (klatki w tej samej kolejności, od lewej)."""
    from pipeline.common import run
    out = film_dir(film_id)
    manifest = json.loads((out / "bg_clips.json").read_text(encoding="utf-8"))
    seg = (audio_duration(out / "voice.mp3") + config.TAIL_SECONDS) / len(manifest)
    for i, c in enumerate(manifest, 1):
        print(f"{i:2}. od {(i - 1) * seg:4.1f}s  [{c.get('query', '?')}]  {c['page']}")
    mids = "+".join(f"eq(n,{int((i + 0.5) * seg * config.FPS)})" for i in range(len(manifest)))
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(out / "final.mp4"),
         "-vf", f"select='{mids}',scale=216:-1,tile={len(manifest)}x1", "-frames:v", "1", str(out / "clips_sheet.png")])
    print(f"Podgląd: {out / 'clips_sheet.png'}")
    print("Sprawdź, czy każdy klip pokazuje to, o czym mówi lektor (np. Księżyc zamiast Marsa). "
          "Pierwszy klip to miniatura, więc musi pasować najbardziej. Podmiana: swap <id> <nr> [zapytanie].")


def swap_clip(film_id: str, number: int, query: str | None = None) -> None:
    """Podmienia klip nr `number` (od 1): szuka nowego (dla starego zapytania albo podanego),
    wyklucza klipy już użyte w filmie, a stary dopisuje do blacklisty (data/bad_clips.json)."""
    out = film_dir(film_id)
    manifest = json.loads((out / "bg_clips.json").read_text(encoding="utf-8"))
    if not 1 <= number <= len(manifest):
        raise PipelineError(f"Numer klipu musi być 1-{len(manifest)}.")
    old = manifest[number - 1]
    q = query or old.get("query") or load_script(film_id)["keywords"][0]
    used = {c["id"] for c in manifest}
    new = next((c for c in search(q) if c["id"] not in used), None)
    if not new:
        raise PipelineError(f"Brak nowych klipów dla '{q}'. Podaj inne zapytanie: swap {film_id} {number} \"<zapytanie>\"")
    ban_clip(old["id"])
    manifest[number - 1] = {**new, "file": download(new)}
    (out / "bg_clips.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Klip {number}: {old['id']} -> {new['id']} ({q}). Zmontuj ponownie: .venv/bin/python cli.py remix {film_id}")


if __name__ == "__main__":
    try:
        run_step(sys.argv[1])
    except (PipelineError, config.MissingConfig, IndexError) as exc:
        sys.exit(str(exc) or "Użycie: python -m pipeline.s6_background <id-filmu>")
