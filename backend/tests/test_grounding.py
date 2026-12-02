import random

import pytest

from app.llm.grounding import unsupported_claims

RESUME = [
    "Senior backend engineer at Acme Corp (2019-2023). Led a Kafka migration for 12 services, "
    "cutting p99 latency from 800ms to 300ms. Mentored 4 engineers. Built payment APIs in Python.",
    "Education: B.Tech, IIT Madras. Skills: Python, Postgres, Kafka, Docker.",
]


def test_supported_claims_pass():
    ans = ("Situation: At Acme Corp I led a Kafka migration for 12 services.\n"
           "Result: p99 latency dropped from 800ms to 300ms and I mentored 4 engineers.")
    assert unsupported_claims(ans, RESUME, "Tell me about a project you led") == []


@pytest.mark.parametrize("answer,expected", [
    ("I cut costs by 40% at Acme Corp.", "40%"),
    ("I managed a team of 25 engineers at Acme Corp.", "25"),
    ("At Globex I led a Kafka migration.", "Globex"),
    ("I built the Orion platform in Python.", "Orion"),
    ("I saved $2M annually at Acme Corp.", "$2"),
    ("Our users grew 300% after launch at Acme Corp.", "300%"),
    ("I spent 7 years mentoring juniors at Acme Corp.", "7 years"),
])
def test_invented_claims_are_flagged(answer, expected):
    flagged = unsupported_claims(answer, RESUME, "")
    assert any(expected in f for f in flagged), flagged


def test_numbers_from_the_question_are_allowed():
    assert unsupported_claims("In those 90 days I shipped it.", RESUME, "Tell me about a 90 day project") == []


def test_small_plain_numbers_are_not_noise():
    assert unsupported_claims("I did three things: step 1, step 2 and step 3.", RESUME, "") == []


def test_sentence_starters_and_labels_are_not_flagged():
    ans = "Situation: Two teams disagreed.\nTask: Unblock the sprint.\nAction: I ran a session.\nResult: We shipped."
    assert unsupported_claims(ans, RESUME, "") == []


def test_number_formats_are_normalised():
    assert unsupported_claims("We handled 1,200 requests.", ["Handled 1200 requests per second"], "") == []


def test_never_raises_on_garbage_and_is_fast():
    rng = random.Random(7)
    chars = "AbC dEf 12,3.4%$ \n.!?—é😀#+&"
    for _ in range(500):
        s = "".join(rng.choice(chars) for _ in range(rng.randint(0, 400)))
        unsupported_claims(s, RESUME, s[:50])
    unsupported_claims("A " * 50000, RESUME)
