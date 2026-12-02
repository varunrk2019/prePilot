"""Accuracy of the question detector across the ways speech-to-text can present a question."""
import random
import re
import time

import pytest

from app.detect.question import detect_question
from tests.data.corpus import NOT_QUESTIONS, QUESTIONS, SMALL_TALK


def variants(text: str):
    base = text.rstrip("?").strip()
    yield text                                          # as punctuated
    yield base.lower()                                  # lowercase, no punctuation
    yield "um " + base.lower()                          # filler
    yield "okay so " + base.lower()                     # discourse marker
    yield "so, " + base[0].lower() + base[1:] + "?"     # marker + comma + question mark
    yield re.sub(r"[?,.']", "", text).lower()           # all punctuation stripped
    yield "I was wondering if you could " + base[0].lower() + base[1:] if base.lower().startswith(
        ("tell me", "describe", "explain", "walk me")) else text


CASES = [(v, ok) for t, ok in QUESTIONS + SMALL_TALK for v in variants(t)]


@pytest.mark.parametrize("utterance,acceptable", CASES)
def test_questions_detected_with_acceptable_type(utterance, acceptable):
    got = detect_question(utterance)
    got_type = got.question_type if got else None
    assert got_type in acceptable, f"{utterance!r} -> {got_type}, wanted one of {acceptable}"


NEG = [v.rstrip("?") for t in NOT_QUESTIONS for v in variants(t)]


@pytest.mark.parametrize("utterance", NEG)
def test_statements_are_not_questions(utterance):
    assert detect_question(utterance) is None, utterance


def test_fuzz_never_raises_and_is_fast():
    rng = random.Random(1234)
    alphabet = "abcdefghij klmnop?!.,'’\n\t 0123456789😀éß"
    t0 = time.perf_counter()
    for _ in range(2000):
        s = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 300)))
        detect_question(s)  # must not raise
    assert (time.perf_counter() - t0) < 3.0
    detect_question("what " * 50000)  # pathological long input stays fast
    detect_question("?" * 100000)


def test_multi_sentence_utterance_is_still_a_question():
    got = detect_question("Thanks for that. Now, tell me about a time you led a team.")
    assert got is not None and got.question_type == "behavioral"


@pytest.mark.parametrize("text", [
    "Optimize this query for me", "Implement a trie", "Implementing a queue with two stacks",
    "Design a parking lot", "Compare Kafka and RabbitMQ", "Define idempotency",
])
def test_stem_and_plain_starters(text):
    assert detect_question(text) is not None


@pytest.mark.parametrize("text,expected_tail", [
    ("Okay. Tell me about a time you failed. What did you learn from it?", "What did you learn from it?"),
    ("We use Kafka a lot. Have you worked with it? We also use Flink.", "Have you worked with it?"),
])
def test_question_run_extraction(text, expected_tail):
    got = detect_question(text)
    assert got is not None and got.text.endswith(expected_tail)
    assert "Kafka a lot" not in got.text and "also use Flink" not in got.text


@pytest.mark.parametrize("text", ["Tell me", "Why not?", "Explain", "Okay great", "So yeah"])
def test_too_short_to_answer(text):
    assert detect_question(text) is None


@pytest.mark.parametrize("text", [
    "Tell me about the Kafka migration you led",
    "How did you use Kafka in your last project?",
    "What was your role in the migration?",
    "Have you worked with LangGraph?",
    "Why did you choose Postgres for that project?",
    "Walk me through the system you built",
    "What did you do to reduce latency?",
    "okay so how did you handle the rebalancing issues",
])
def test_questions_about_your_own_experience_are_behavioral(text):
    got = detect_question(text)
    assert got is not None and got.question_type == "behavioral", (text, got)


@pytest.mark.parametrize("text,expected", [
    ("How would you design a URL shortener?", "system_design"),
    ("Why would you choose Postgres over MongoDB?", "database"),
    ("What is the difference between LangChain and LangGraph?", "ai"),
    ("How does a HashMap work internally in Java?", "java"),
])
def test_general_knowledge_questions_stay_in_their_topic(text, expected):
    assert detect_question(text).question_type == expected
