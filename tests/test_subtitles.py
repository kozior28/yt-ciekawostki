from pipeline import s5_subtitles as s


def alignment(text, step=0.1):
    return {"characters": list(text),
            "character_start_times_seconds": [i * step for i in range(len(text))],
            "character_end_times_seconds": [(i + 1) * step for i in range(len(text))]}


def test_words_and_times():
    words = s.words_from_alignment(alignment("ala ma kota"))
    assert [w["text"] for w in words] == ["ala", "ma", "kota"]
    assert words[0]["start"] == 0 and round(words[0]["end"], 2) == 0.3


def test_grouping_breaks_on_sentence_end_and_limit():
    words = s.words_from_alignment(alignment("To jest test. Drugie zdanie jest dluzsze"))
    texts = [g["text"] for g in s.group_words(words)]
    assert texts[0] == "TO JEST TEST."
    assert all(len(t.split()) <= s.MAX_WORDS for t in texts)


def test_ass_time():
    assert s.ass_time(3661.5) == "1:01:01.50"


def test_pick_in_order_and_filters():
    from pipeline.s6_background import acceptable, pick_in_order
    pools = [[{"id": 1}, {"id": 2}], [{"id": 1}, {"id": 3}], []]
    assert [c["id"] for c in pick_in_order(pools, 4)] == [1, 3, 2]   # 4. klipu nie ma z czego wziąć
    assert acceptable({"id": 1, "tags": "shark, ocean", "duration": 10}, set())
    assert not acceptable({"id": 1, "tags": "shark, green screen", "duration": 10}, set())
    assert not acceptable({"id": 1, "tags": "shark", "duration": 2}, set())
    assert not acceptable({"id": 1, "tags": "shark", "duration": 10}, {1})


def test_metadata_fallbacks_and_limits():
    from pipeline import s8_package as p
    assert p.fallback_description("Pierwsze. Drugie? Trzecie.") == "Pierwsze. Drugie?"
    tags = p.fit_tags(["a", "#a", "b" * 300, "c" * 300])
    assert tags == ["a", "b" * 300] and sum(len(t) + 1 for t in tags) <= p.TAGS_MAX_CHARS
    text = p.build_metadata({"title": "T" * 150, "script": "Ala. Ma kota.", "keywords": ["x y"]},
                            [{"author": "Jan", "page": "http://p"}], "m.mp3")
    assert "Jan" in text and "m.mp3" in text and ("T" * 100) in text and ("T" * 101) not in text


def test_word_highlight_events():
    groups = s.group_words(s.words_from_alignment(alignment("ala ma kota")))
    ass = s.build_ass(groups)
    events = [l for l in ass.splitlines() if l.startswith("Dialogue")]
    assert len(events) == 3                          # jedno zdarzenie na słowo
    assert events[0].count(s.HIGHLIGHT) == 1 and "ALA" in events[0]
    assert "KOTA" in events[2]


def test_hashtags_deduplicated_and_limited():
    from pipeline.s8_package import make_hashtags
    assert make_hashtags(["ciekawostki", "kości", "biologia"]) == "#Shorts #ciekawostki #kości"
    assert make_hashtags(["Ciekawostki"]) == "#Shorts #ciekawostki"
