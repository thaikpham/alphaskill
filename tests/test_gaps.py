"""Does the server notice that the trainer's notes do not answer a question? (knowledge.coverage)"""
from pathlib import Path

import pytest

ROWS = [line.split("\t") for line in (Path(__file__).parent / "fixtures/questions.tsv").read_text(encoding="utf-8").splitlines() if not line.startswith("#")]


@pytest.fixture(scope="module")
def notes():
    from sony_alpha_viet import knowledge, paths
    return knowledge.load(paths.SAMPLE)


def gaps(notes, kind):
    from sony_alpha_viet import knowledge, lessons
    asked = [q for k, q in ROWS if k == kind]
    return [q for q in asked if knowledge.coverage(q, notes) < lessons.WEAK], len(asked)


@pytest.mark.parametrize("kind", ["yes", "yes2"])
def test_answered_questions_are_not_called_gaps(notes, kind):
    assert gaps(notes, kind)[0] == []


@pytest.mark.parametrize("kind, least", [("no", 27), ("no2", 20)])
def test_most_unanswered_questions_are_noticed(notes, kind, least):
    found, asked = gaps(notes, kind)
    assert len(found) >= least, sorted({q for k, q in ROWS if k == kind} - set(found))


def test_accents_and_model_names_are_read_as_written(notes):
    from sony_alpha_viet import knowledge
    assert knowledge.coverage("chụp trăng", notes) < 0.55 <= knowledge.coverage("cân bằng trắng", notes)
    assert knowledge.coverage("khoá nét", notes) == knowledge.coverage("khóa nét", notes)
    assert knowledge._words("Sony A7 V và A7 IV", False) == ("sony", "a7v", "và", "a7iv")


def test_a_question_written_into_a_note_answers_it():
    from sony_alpha_viet import knowledge
    note = {"title": "Khác", "props": {}, "body": "", "sections": [{"heading": "Hỏi đáp", "text": "- *Chụp trăng thế nào?* Khẩu f/8, 1/125 giây, ISO 100."}]}
    assert knowledge.coverage("chụp trăng", [note]) == 1
    assert knowledge.coverage("chụp trăng", []) == 0 and knowledge.coverage("???", [note]) == 0


def test_the_public_server_says_so_without_keeping_the_question(client, monkeypatch):
    got = client.get("/v1/search_knowledge", params={"query": "máy nóng khi quay 4K"}).json()
    assert "weak_match" in got[-1] and "ghi vào" not in got[-1]["weak_match"]
    assert not any("weak_match" in r for r in client.get("/v1/search_knowledge", params={"query": "khẩu độ là gì"}).json())
