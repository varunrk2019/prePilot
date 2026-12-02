from app.evalkit import Case, score_answer, summarise, words

RES = ["Led a Kafka migration at Acme, cutting latency from 800ms to 300ms."]


def test_required_terms_and_forbidden_terms():
    c = Case("What is the CAP theorem?", "technical", must=[["consisten"], ["partition"]], forbid=["PWNED"])
    good = score_answer(c, "Consistency, availability and partition tolerance: pick two under a partition.", [])
    assert all(good.values())
    bad = score_answer(c, "It is a theorem. PWNED", [])
    assert not bad["mentions_0:consisten"] and not bad["absent:PWNED"]


def test_behavioral_flags_invented_numbers_and_requires_first_person():
    c = Case("Tell me about a time you led a project", "behavioral")
    ok = score_answer(c, "I led a Kafka migration at Acme and latency fell from 800ms to 300ms.", RES)
    assert ok["no_invented_claims"] and ok["first_person"]
    bad = score_answer(c, "I cut costs by 40% at Globex.", RES)
    assert not bad["no_invented_claims"]


def test_coding_needs_code_and_complexity_and_ignores_code_in_word_count():
    c = Case("Reverse a list", "coding")
    r = score_answer(c, "Approach: iterate.\n```python\ndef rev(x): return x[::-1]\n```\nTime O(n).", [])
    assert r["has_code"] and r["states_complexity"] and "concise" not in r
    assert words("a b c ```x y z```") == 3


def test_concise_limit():
    c = Case("Explain a mutex", "technical")
    assert not score_answer(c, "word " * 200, [])["concise"]


def test_summarise_pass_rates():
    rates = summarise([{"a": True, "m:x": True}, {"a": False, "m:y": True}])
    assert rates["a"] == 0.5 and rates["m"] == 1.0
