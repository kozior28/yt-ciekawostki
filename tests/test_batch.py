import json

import pytest

import cli
import config
from pipeline.common import PipelineError


def make_film(root, name, status, final=False):
    d = root / name
    d.mkdir(parents=True)
    (d / "script.json").write_text(json.dumps({"status": status}), encoding="utf-8")
    if final:
        (d / "final.mp4").write_bytes(b"x")


def test_build_all_builds_only_approved_without_final(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path)
    make_film(tmp_path, "a-approved", "approved")
    make_film(tmp_path, "b-done", "approved", final=True)
    make_film(tmp_path, "c-pending", "pending_review")
    built = []
    for step in (cli.s4_voice, cli.s5_subtitles, cli.s6_background, cli.s7_render, cli.s8_package):
        monkeypatch.setattr(step, "run_step", lambda film_id, _s=step: built.append((_s.__name__, film_id)))
    monkeypatch.setattr(cli.s6_background, "list_clips", lambda film_id: None)
    assert cli.build_all() == ["a-approved"]
    assert {film for _, film in built} == {"a-approved"} and len(built) == 5


def test_build_all_continues_after_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path)
    make_film(tmp_path, "a", "approved")
    make_film(tmp_path, "b", "approved")

    def voice(film_id):
        if film_id == "a":
            raise PipelineError("limit")

    monkeypatch.setattr(cli.s4_voice, "run_step", voice)
    for step in (cli.s5_subtitles, cli.s6_background, cli.s7_render, cli.s8_package):
        monkeypatch.setattr(step, "run_step", lambda film_id: None)
    monkeypatch.setattr(cli.s6_background, "list_clips", lambda film_id: None)
    assert cli.build_all() == ["b"]


def test_batch_makes_n_scripts_and_stops_after_two_failures(monkeypatch):
    calls = iter(["f1", "f2", "f3"])
    monkeypatch.setattr(cli, "new_film", lambda: next(calls))
    assert cli.batch(3) == ["f1", "f2", "f3"]

    attempts = []

    def failing():
        attempts.append(1)
        raise PipelineError("limit Gemini")

    monkeypatch.setattr(cli, "new_film", failing)
    assert cli.batch(5) == [] and len(attempts) == 2


def test_approve_accepts_several_ids(monkeypatch, capsys):
    approved = []
    monkeypatch.setattr(cli.s3_review, "approve", lambda film_id, force=False: approved.append(film_id))
    monkeypatch.setattr("sys.argv", ["cli.py", "approve", "id1", "id2"])
    cli.main()
    assert approved == ["id1", "id2"]


def test_approve_reports_failures_but_continues(monkeypatch):
    approved = []

    def approve(film_id, force=False):
        if film_id == "bad":
            raise PipelineError("nieodhaczone")
        approved.append(film_id)

    monkeypatch.setattr(cli.s3_review, "approve", approve)
    monkeypatch.setattr("sys.argv", ["cli.py", "approve", "bad", "good"])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert "bad" in str(exc.value) and approved == ["good"]
