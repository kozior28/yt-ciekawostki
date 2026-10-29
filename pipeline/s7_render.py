"""Krok MONTAŻ. Uruchom: python -m pipeline.s7_render <id-filmu>"""
import json
import random
import re
import sys

import config
from pipeline.common import PipelineError, audio_duration, film_dir, run


def licensed(track) -> bool:
    """Utwór jest dozwolony tylko wtedy, gdy jego nazwa pliku jest wpisana w music/LICENSES.md."""
    registry = config.MUSIC_DIR / "LICENSES.md"
    return registry.exists() and track.name in registry.read_text(encoding="utf-8")


def mean_volume_db(track) -> float:
    """Średnia głośność utworu w dB (filtr volumedetect). Służy do wyrównania różnych utworów."""
    err = run(["ffmpeg", "-hide_banner", "-i", str(track), "-af", "volumedetect", "-vn", "-f", "null", "-"]).stderr
    m = re.search(r"mean_volume: (-?[\d.]+) dB", err)
    if not m:
        raise PipelineError(f"Nie udało się zmierzyć głośności {track.name}.")
    return float(m.group(1))


def voice_gain_db(voice_mean_db: float) -> float:
    """O ile dB zmienić lektora, by jego średnia wypadła na VOICE_MEAN_DB (zakres -20...+20 dB)."""
    return max(-20.0, min(20.0, config.VOICE_MEAN_DB - voice_mean_db))


def music_gain_db(track_mean_db: float) -> float:
    """O ile dB zmienić utwór, by jego średnia wypadła na MUSIC_MEAN_DB (ograniczone do -30...+6 dB)."""
    return max(-30.0, min(6.0, config.MUSIC_MEAN_DB - track_mean_db))


def pick_music():
    tracks = [p for p in config.MUSIC_DIR.glob("*") if p.suffix.lower() in {".mp3", ".wav", ".m4a"}]
    allowed = [t for t in tracks if licensed(t)]
    for t in tracks:
        if t not in allowed:
            print(f"[Montaż] POMIJAM {t.name}: brak wpisu w music/LICENSES.md (wpisz źródło i licencję).")
    if not allowed:
        print("[Montaż] UWAGA: brak utworów z wpisem w LICENSES.md — film bez muzyki.")
        return None
    return random.choice(allowed)


def run_step(film_id: str) -> None:
    out = film_dir(film_id)
    voice, manifest = out / "voice.mp3", out / "bg_clips.json"
    for f in (voice, manifest):
        if not f.exists():
            raise PipelineError(f"Brak {f.name} — uruchom wcześniejsze kroki (lektor, tło).")
    clips = json.loads(manifest.read_text(encoding="utf-8"))

    total = audio_duration(voice) + config.TAIL_SECONDS
    seg = total / len(clips)          # każdy klip dostaje równy kawałek filmu
    music = pick_music()
    (out / "music_used.txt").write_text(music.name if music else "brak", encoding="utf-8")
    W, H = config.VIDEO_W, config.VIDEO_H

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for c in clips:
        # -stream_loop zapętla klip krótszy niż jego kawałek, -t ucina do długości kawałka
        cmd += ["-stream_loop", "-1", "-t", f"{seg:.3f}", "-i", c["file"]]
    n = len(clips)
    cmd += ["-i", str(voice)]                                  # wejście n: lektor
    # Każdy klip: kadr pionowy 1080x1920, jednakowy fps; potem concat skleja je w jedno wideo.
    parts = [f"[{i}:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
             f"setsar=1,fps={config.FPS},setpts=PTS-STARTPTS[c{i}]" for i in range(n)]
    video = ";".join(parts) + ";" + "".join(f"[c{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0"
    video += f",eq=brightness={config.VIDEO_DIM}"      # przyciemnienie przed napisami (napisy zostają jasne)
    if (out / "subs.ass").exists():
        video += ",ass=subs.ass"      # ścieżka względna: ffmpeg odpala się w folderze filmu
    else:
        print("[Montaż] brak subs.ass — film bez napisów.")
    video += ",format=yuv420p[v]"
    # Lektor: wyrównujemy głośność (głosy bywają bardzo ciche lub głośne), a alimiter chroni przed
    # przesterowaniem po podbiciu (level=disabled = bez automatycznego podbijania, tylko ucinanie szczytów).
    vgain = voice_gain_db(mean_volume_db(voice))
    audio = f"[{n}:a]volume={vgain:.1f}dB,alimiter=limit=0.89:level=disabled[vo];"
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]         # wejście n+1: muzyka, zapętlona
        gain = music_gain_db(mean_volume_db(music))
        # Muzyka dostaje taki zysk (dB), by jej średnia głośność wyniosła MUSIC_MEAN_DB niezależnie od utworu;
        # amix bez normalizacji, by lektor nie stał się cichszy.
        audio += (f"[{n + 1}:a]volume={gain:.1f}dB[m];"
                  f"[vo][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95:level=disabled[a]")
    else:
        audio += "[vo]anull[a]"
    cmd += ["-filter_complex", f"{video};{audio}", "-map", "[v]", "-map", "[a]",
            "-t", f"{total:.2f}",
            "-c:v", "libx264", "-crf", "20", "-preset", "medium",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            str(out / "final.mp4")]
    print(f"[Montaż] składam film {total:.1f} s z {n} klipów...")
    run(cmd, cwd=out)
    print(f"Gotowe: {out / 'final.mp4'}")


if __name__ == "__main__":
    try:
        run_step(sys.argv[1])
    except (PipelineError, config.MissingConfig, IndexError) as exc:
        sys.exit(str(exc) or "Użycie: python -m pipeline.s7_render <id-filmu>")
