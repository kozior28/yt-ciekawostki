"""Użycie:
Kanały: domyślnie polski. Flaga -k en (lub --kanal en) przełącza na angielski (osobny folder output_en/ i osobne głosy), np.
  .venv/bin/python cli.py -k en approve <id>
  .venv/bin/python cli.py translate <id>    # tłumaczy zatwierdzony polski film na angielski (do output_en/)
  .venv/bin/python cli.py new               # temat -> scenariusz (nowy folder w output/, tylko kanał pl)
  .venv/bin/python cli.py review <id>       # (od)nowa twórz claims.md do ręcznej kontroli
  .venv/bin/python cli.py approve <id> [--force] | reject <id> [powód]
  .venv/bin/python cli.py clips <id>        # ponumerowane klipy + clips_sheet.png
  .venv/bin/python cli.py newclips <id>     # losuje klipy tła od nowa (run zachowuje istniejące)
  .venv/bin/python cli.py swap <id> <nr> [zapytanie]  # podmień klip (stary trafia na blacklistę)
  .venv/bin/python cli.py rescene <id>      # nowe zapytania scen z Gemini (tekst bez zmian)
  .venv/bin/python cli.py remix <id>        # tło (od nowa) -> montaż -> metadata (bez lektora)
  .venv/bin/python cli.py voices [use <id> [nazwa] | drop <id> | add <id>]  # lektorzy w rotacji
  .venv/bin/python cli.py library [fraza]   # polskie głosy z biblioteki + linki do próbek
  .venv/bin/python cli.py voice-test <id>   # próbka każdego głosu z rotacji na tym samym tekście
  .venv/bin/python cli.py list              # filmy i ich status
  .venv/bin/python cli.py build <id-filmu>  # lektor -> napisy -> tło -> montaż -> metadata.txt (tylko zatwierdzone)
  .venv/bin/python cli.py run [id]          # bez id: nowy temat+scenariusz (i stop do zatwierdzenia); z id: build
"""
import json
import re
import sys
import unicodedata
from datetime import date

import config
from pipeline import translate, s1_topic, s2_script, s3_review, s4_voice, s5_subtitles, s6_background, s7_render, s8_package, voices_cmd
from pipeline.common import PipelineError


def slugify(text: str) -> str:
    return re.sub(r"\s+", "-", s1_topic.normalize(text))[:40].strip("-")


def new_film() -> str:
    topic = s1_topic.pick_topic()
    film_id = f"{date.today().isoformat()}-{slugify(topic)}"
    print(f"Temat: {topic}\nPiszę scenariusz...")
    data = s2_script.write_script(topic, film_id)
    s1_topic.attach_film(topic, film_id)
    claims = s3_review.write_claims(film_id)
    print(f"\n{data['title']}\n\n{data['script']}\n\nSłowa: {s2_script.word_count(data['script'])} | folder: output/{film_id}\n\nSprawdź twierdzenia: {claims}\nPotem: .venv/bin/python cli.py approve {film_id}")
    return film_id


def main() -> None:
    args = sys.argv[1:]
    try:
        for flag in ("--kanal", "-k"):                      # wspólna flaga wyboru kanału (pl domyślnie)
            if flag in args:
                i = args.index(flag)
                config.set_channel(args[i + 1] if i + 1 < len(args) else "")
                del args[i:i + 2]
        if args == ["new"]:
            if config.CHANNEL != "pl":
                sys.exit("Na kanale angielskim filmy powstają przez tłumaczenie: .venv/bin/python cli.py translate <id>")
            new_film()
        elif len(args) >= 2 and args[0] == "translate":
            d = translate.translate_film(args[1], "--force" in args)
            print(f"{d['title']}\n\n{d['script']}\n\nUwagi tłumacza: {d['translation_notes']}\n\n"
                  f"Sprawdź: output_en/{args[1]}/claims.md\nPotem: .venv/bin/python cli.py -k en approve {args[1]}")
        elif len(args) == 2 and args[0] == "review":
            print(s3_review.write_claims(args[1], "--force" in args))
        elif len(args) >= 2 and args[0] == "approve":
            s3_review.approve(args[1], "--force" in args)
        elif len(args) >= 2 and args[0] == "reject":
            s3_review.reject(args[1], " ".join(args[2:]))
        elif args[:1] == ["voices"]:
            sub = args[1:2]
            if not sub:
                voices_cmd.show()
            elif sub == ["use"] and len(args) >= 3:
                voices_cmd.use(args[2], " ".join(args[3:]) or None)
            elif sub == ["drop"] and len(args) == 3:
                voices_cmd.drop(args[2])
            elif sub == ["add"] and len(args) == 3:
                voices_cmd.add(args[2])
            else:
                sys.exit(__doc__)
        elif args[:1] == ["library"]:
            voices_cmd.library(" ".join(args[1:]))
        elif len(args) == 2 and args[0] == "voice-test":
            voices_cmd.sample(args[1])
        elif len(args) == 2 and args[0] == "newclips":
            s6_background.run_step(args[1], refresh=True)
        elif len(args) == 2 and args[0] == "clips":
            s6_background.list_clips(args[1])
        elif len(args) >= 3 and args[0] == "swap":
            s6_background.swap_clip(args[1], int(args[2]), " ".join(args[3:]) or None)
        elif len(args) == 2 and args[0] == "rescene":
            print("\n".join(s2_script.rescene(args[1])))
        elif len(args) == 2 and args[0] == "remix":
            for step in (s7_render, s8_package):      # zachowuje wybrane klipy; lektor i napisy bez zmian
                step.run_step(args[1])
        elif args[:1] == ["run"] and len(args) <= 2:
            if len(args) == 1:
                new_film()           # tu pipeline celowo się zatrzymuje: czeka na Twoje approve
            else:
                for step in (s4_voice, s5_subtitles, s6_background, s7_render, s8_package):
                    step.run_step(args[1])
        elif args == ["list"]:
            for p in sorted(config.OUTPUT_DIR.glob("*/script.json")):
                d = json.loads(p.read_text(encoding="utf-8"))
                print(f"{d.get('status', 'brak'):15} {p.parent.name}")
        elif len(args) == 2 and args[0] == "build":
            for step in (s4_voice, s5_subtitles, s6_background, s7_render, s8_package):
                step.run_step(args[1])
        else:
            sys.exit(__doc__)
    except (PipelineError, config.MissingConfig) as exc:
        sys.exit(f"BŁĄD: {exc}")


if __name__ == "__main__":
    main()
