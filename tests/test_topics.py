import pipeline.s1_topic as t
from pipeline.s2_script import word_count


def test_normalize_strips_polish_chars():
    assert t.normalize("Dlaczego Łódź?") == "dlaczego lodz"


def test_duplicate_detection():
    log = [{"topic": "Dlaczego miód nigdy się nie psuje"}]
    assert t.is_duplicate("Dlaczego miod nigdy sie nie psuje?", log)
    assert not t.is_duplicate("Ile serc ma ośmiornica", log)


def test_word_count():
    assert word_count("jeden dwa  trzy") == 3
