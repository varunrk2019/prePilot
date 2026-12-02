import pytest

from app.detect.question import UtteranceBuffer, detect_question


@pytest.mark.parametrize(
    "text,qtype",
    [
        ("Tell me about a time you handled a conflict in your team.", "behavioral"),
        ("Why are you looking to leave your current job?", "behavioral"),
        ("Write a function to reverse a linked list.", "coding"),
        ("What is the time complexity of binary search?", "coding"),
        ("Design a URL shortener that can scale to a billion links.", "system_design"),
        ("When should you choose inheritance versus composition?", "technical"),
        ("How does a Python decorator work?", "technical"),
    ],
)
def test_detects_and_classifies(text, qtype):
    found = detect_question(text)
    assert found is not None
    assert found.question_type == qtype


@pytest.mark.parametrize(
    "text",
    ["Okay great.", "I worked at Acme for three years.", "Thanks for joining", "Yes"],
)
def test_ignores_non_questions(text):
    assert detect_question(text) is None


def test_small_talk_is_tagged():
    found = detect_question("Hi, how are you doing today?")
    assert found is not None and found.question_type == "small_talk"


def test_question_mark_alone_is_enough():
    assert detect_question("You have used Kafka before?") is not None


def test_buffer_waits_for_speech_final():
    buf = UtteranceBuffer()
    assert buf.add("Tell me about", is_final=True, speech_final=False) is None
    assert buf.add("a time you failed.", is_final=True, speech_final=True) == (
        "Tell me about a time you failed."
    )
    # Buffer is cleared afterwards
    assert buf.add("Next.", is_final=True, speech_final=True) == "Next."


def test_buffer_ignores_interim_results():
    buf = UtteranceBuffer()
    assert buf.add("tell me", is_final=False, speech_final=False) is None
    assert buf.add("", is_final=True, speech_final=True) is None
