import pytest

from core.parsers import (
    apply_confidence_weights,
    extract_confidence,
    extract_key_findings,
    extract_search_queries,
    format_brief_for_agents,
    parse_kronos_brief,
    parse_themis_scores,
)


@pytest.mark.parametrize(
    "reply",
    [
        '{"one_liner": "Boats"}',
        'My analysis:\n```json\n{"one_liner": "Boats"}\n```\nDone.',
        'Fill in {name} first. {"one_liner": "Boats"}',
        'Brief: {"problem": "close the } early", "one_liner": "Boats"} done',
        '{"nested": {"a": {"b": 1}}, "one_liner": "Boats"} trailing text',
    ],
)
def test_reads_json_from_agent_replies(reply):
    assert parse_kronos_brief(reply)["one_liner"] == "Boats"


@pytest.mark.parametrize(
    "reply",
    [
        "",
        "no json here",
        "[1, 2]",
        "42",
        '{"one_liner": "Boats", "agent_relevance": {"market": 80}',  # cut off
        '{"one_liner": "Boats", "agent_relevance": {"market": 80},}',  # invalid
    ],
)
def test_unusable_brief_falls_back(reply):
    brief = parse_kronos_brief(reply)

    assert brief["one_liner"] == "Idea brief (parse failed)"
    assert brief["_raw"] == reply
    assert set(brief["agent_relevance"]) == {"market", "technical", "gtm", "financial", "risk"}


def test_brief_without_relevance_gets_defaults():
    brief = parse_kronos_brief('{"one_liner": "Uber for boats"}')

    assert brief["one_liner"] == "Uber for boats"
    assert brief["agent_relevance"]["market"] == 80


@pytest.mark.parametrize(("score", "passed"), [(64, False), (65, True)])
def test_missing_passed_flag_comes_from_the_score(score, passed):
    scores = parse_themis_scores(f'{{"agent_scores": {{"risk": {{"score": {score}}}}}}}')

    assert scores["agent_scores"]["risk"]["passed"] is passed


def test_explicit_passed_flag_is_kept():
    scores = parse_themis_scores('{"agent_scores": {"risk": {"score": 90, "passed": false}}}')

    assert scores["agent_scores"]["risk"]["passed"] is False


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ('{"confidence": 140}', 100),
        ('{"confidence": -5}', 0),
        ('{"confidence": "high"}', 70),
        ('cut off "confidence": 55', 55),
        ("nothing", 70),
    ],
)
def test_confidence_is_always_0_to_100(reply, expected):
    assert extract_confidence(reply) == expected


def test_key_findings_are_limited_to_three():
    assert extract_key_findings("risk", '{"key_findings": ["a", "b", "c", "d"]}') == ["a", "b", "c"]


def test_search_queries_skip_empty_tags():
    reply = "<search>boat market</search> <SEARCH> pricing\n</SEARCH> <search> </search>"

    assert extract_search_queries(reply) == ["boat market", "pricing"]


def test_brief_leaves_out_missing_context():
    assert "Context" not in format_brief_for_agents({"one_liner": "x"})
    assert "Context / Timing**: now" in format_brief_for_agents({"context": "now"})


@pytest.mark.parametrize(
    ("confidence", "weight"), [(80, "HIGH"), (79, "MEDIUM"), (60, "MEDIUM"), (59, "LOW")]
)
def test_confidence_weights(confidence, weight):
    text = apply_confidence_weights([{"agent": "risk", "confidence": confidence}], "body")

    assert f"confidence {confidence} → weight {weight}" in text
    assert text.endswith("body")
