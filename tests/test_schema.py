"""Tests for frozen schema, lexicon, thresholds, and Pydantic invariants."""

from pathlib import Path
import json
import yaml

from src.schemas import ErrorCode, LanguagePairInfo, PredictResponse, StatusEnum


def test_config_files_valid():
    schema = yaml.safe_load(Path("config/schema.yaml").read_text(encoding="utf-8"))
    lexicon = yaml.safe_load(Path("config/lexicon.yaml").read_text(encoding="utf-8"))
    thresholds = json.loads(Path("config/thresholds.json").read_text(encoding="utf-8"))

    assert schema["schema_version"] == "1.0"
    assert schema["timezone"] == "Asia/Kolkata"
    assert set(schema["intents"].keys()) == {
        "CHECK_BILL",
        "PAY_BILL",
        "CHECK_APPLICATION_STATUS",
        "REGISTER_COMPLAINT",
        "BOOK_APPOINTMENT",
        "CANCEL_APPOINTMENT",
        "FIND_OFFICE",
        "HELP",
        "UNKNOWN",
    }
    assert len(lexicon["number_words"]["devanagari_digits"]) == 10
    assert len(lexicon["number_words"]["telugu_digits"]) == 10
    assert "top1" in thresholds and "margin" in thresholds


def test_predict_response_invariants():
    resp_clarify = PredictResponse(
        request_id="req-1",
        input_type="text",
        status=StatusEnum.CLARIFY,
        language_pair=LanguagePairInfo(value="te-en"),
        slots={"consumer_id": "004521", "application_id": "0091"},
        needs_clarification=False,  # validator enforces True
    )
    assert resp_clarify.needs_clarification is True
    assert resp_clarify.slots["consumer_id"] == "004521"
    assert isinstance(resp_clarify.slots["consumer_id"], str)

    resp_ready = PredictResponse(
        request_id="req-2",
        input_type="text",
        status=StatusEnum.READY,
        language_pair=LanguagePairInfo(value="hi-en"),
        needs_clarification=True,  # validator enforces False
    )
    assert resp_ready.needs_clarification is False
    assert set(e.value for e in ErrorCode) == {
        "INVALID_AUDIO",
        "TOO_SHORT",
        "TOO_LONG",
        "SILENCE",
        "ASR_FAILED",
        "MODEL_MISSING",
        "INTERNAL",
    }
