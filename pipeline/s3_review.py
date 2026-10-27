"""Krok WERYFIKACJA. Uruchom:
  python -m pipeline.s3_review review  <id>   # tworzy claims.md
  python -m pipeline.s3_review approve <id> [--force]
  python -m pipeline.s3_review reject  <id> [powód]
"""
import hashlib
import json
import sys
from datetime import datetime

import config
from pipeline.common import PipelineError, film_dir, load_script


def script_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def save_script(film_id: str, data: dict) -> None:
    (film_dir(film_id) / "script.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def write_claims(film_id: str, force: bool = False) -> str:
    """Tworzy claims.md: scenariusz + lista twierdzeń z polami wyboru do odhaczenia ręcznie.
    Istniejący plik nie jest nadpisywany (zniknęłyby Twoje odhaczenia) bez force=True."""
    path = film_dir(film_id) / "claims.md"
    if path.exists() and not force:
        raise PipelineError(f"{path.name} już istnieje i może zawierać Twoje odhaczenia. "
                            f"Aby go zastąpić nowym: .venv/bin/python cli.py review {film_id} --force")
    d = load_script(film_id)
    lines = [f"# Weryfikacja: {d['title']}", "", f"Status: **{d.get('status', 'brak')}**", "",
             "## Scenariusz (możesz go poprawić w script.json — zmiana unieważnia zatwierdzenie)", "",
             d["script"], "", "## Twierdzenia do sprawdzenia",
             "Sprawdź każde w niezależnym źródle (podpowiedź od AI może być błędna lub zmyślona).",
             "Odhacz `[x]` po sprawdzeniu. Potem: `.venv/bin/python cli.py approve " + film_id + "`", ""]
    for c in d["claims"]:
        lines += [f"- [ ] {c['claim']}", f"  - podpowiedź źródła (AI, niezweryfikowana): {c['source_hint']}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(path)


def unchecked_claims(film_id: str) -> int:
    path = film_dir(film_id) / "claims.md"
    if not path.exists():
        raise PipelineError(f"Brak {path}. Najpierw: .venv/bin/python cli.py review {film_id}")
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("- [ ]"))


def approve(film_id: str, force: bool = False) -> None:
    d = load_script(film_id)
    left = unchecked_claims(film_id)
    if left and not force:
        raise PipelineError(f"{left} twierdzeń w claims.md nie jest odhaczonych [x]. "
                            "Sprawdź je albo użyj --force (na własną odpowiedzialność).")
    d.update(status="approved", approved_at=datetime.now().isoformat(timespec="seconds"),
             approved_hash=script_hash(d["script"]))
    save_script(film_id, d)
    print(f"Zatwierdzono: {d['title']}")


def reject(film_id: str, reason: str = "") -> None:
    d = load_script(film_id)
    d.update(status="rejected", reject_reason=reason)
    d.pop("approved_hash", None)
    save_script(film_id, d)
    print(f"Odrzucono: {d['title']}")


def require_approved(film_id: str) -> dict:
    """Bramka dla kroków kosztujących limity (lektor itd.). Zatwierdzenie dotyczy konkretnego tekstu:
    jeśli ktoś zmieni scenariusz po approve, hash przestaje pasować i trzeba zatwierdzić ponownie."""
    d = load_script(film_id)
    if d.get("status") != "approved":
        raise PipelineError(f"Scenariusz '{film_id}' nie jest zatwierdzony (status: {d.get('status', 'brak')}). "
                            f"Sprawdź claims.md i uruchom: .venv/bin/python cli.py approve {film_id}")
    if d.get("approved_hash") != script_hash(d["script"]):
        raise PipelineError("Scenariusz zmieniono po zatwierdzeniu — sprawdź go i zatwierdź ponownie: "
                            f".venv/bin/python cli.py approve {film_id}")
    return d


if __name__ == "__main__":
    try:
        cmd, fid, *rest = sys.argv[1:]
        if cmd == "review":
            print(write_claims(fid, "--force" in rest))
        elif cmd == "approve":
            approve(fid, "--force" in rest)
        elif cmd == "reject":
            reject(fid, " ".join(rest))
        else:
            raise IndexError
    except (PipelineError, config.MissingConfig, ValueError, IndexError) as exc:
        sys.exit(str(exc) or __doc__)
