import pytest

from app.stt.deepgram import DeepgramStt, parse_deepgram_message


def _msg(text, final=True, speech_final=False):
    return {
        "type": "Results",
        "is_final": final,
        "speech_final": speech_final,
        "channel": {"alternatives": [{"transcript": text}]},
    }


def test_parses_final_result():
    ev = parse_deepgram_message(_msg("hello world", True, True))
    assert ev is not None
    assert (ev.text, ev.is_final, ev.speech_final) == ("hello world", True, True)


def test_ignores_empty_and_other_types():
    assert parse_deepgram_message(_msg("   ")) is None
    assert parse_deepgram_message({"type": "Metadata"}) is None
    assert parse_deepgram_message({"type": "Results", "channel": {}}) is None


def test_requires_api_key():
    with pytest.raises(ValueError):
        DeepgramStt(api_key="")
