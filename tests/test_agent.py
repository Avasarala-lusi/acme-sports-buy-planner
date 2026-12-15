"""Planning agent: tools, safety rules and the answer check. The model is mocked, so no API credits are used."""
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from agent import loop
from agent.tools import Toolbox
from api import main
from engine.overrides import OverrideStore
from evals.questions import CHECK_WEEKS, HELD_OUT_WEEKS, TUNING_WEEKS, build
from evals.run import has_number
from tests.conftest import needs_data

HTTP_CLIENT = httpx.Client
RUN = "MRP-WK019"
pytestmark = needs_data


@pytest.fixture(scope="module")
def tools(planner):
    return Toolbox(planner)


@pytest.fixture
def model(monkeypatch):
    """Play back scripted model turns and record what was sent."""
    monkeypatch.setenv("OPENAI_API_KEY", "test-only-secret")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-6-luna")
    monkeypatch.delenv("OPENAI_PROJECT_ID", raising=False)
    sent, turns = [], []

    def handler(request):
        sent.append(json.loads(request.content))
        turn = turns.pop(0)
        if isinstance(turn, int):
            return httpx.Response(turn, json={"error": {"message": "secret provider detail"}})
        calls = [{"type": "function_call", "call_id": f"c{len(sent)}{i}", "name": n, "arguments": json.dumps(a)} for i, (n, a) in enumerate(turn)] \
            if isinstance(turn, list) else [{"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": turn}]}]
        return httpx.Response(200, json={"output": calls, "usage": {"input_tokens": 1000, "output_tokens": 100, "input_tokens_details": {"cached_tokens": 500}}})
    monkeypatch.setattr(loop.httpx, "Client", lambda **kw: HTTP_CLIENT(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(loop.time, "sleep", lambda _: None)
    return sent, turns


def lots(planner, **match):
    d = planner.run_result(RUN).lots
    d = d[d["auto_decision"] == "Buy"]
    for k, v in match.items():
        d = d[d[k] == v]
    return d


def test_answers_with_evidence_and_cost(tools, model, planner):
    sent, turns = model
    units = int(lots(planner)["consolidated_qty"].sum())
    turns += [[("get_plan_summary", {"run_id": RUN})], f"We are buying {units:,} units. [E1]"]
    r = loop.run_agent("How many units?", RUN, tools)
    assert r["evidence"][0]["result"]["units_bought"] == units
    assert r["unverified_numbers"] == [] and r["unknown_citations"] == [] and r["proposal"] is None
    assert r["usage"]["model_calls"] == 2
    assert r["usage"]["cost_usd"] == pytest.approx((1000 * .10 + 1000 * .01 + 200 * .50) / 1e6)
    assert sent[0]["store"] is False and all(t["strict"] for t in sent[0]["tools"])
    assert json.loads(sent[1]["input"][-1]["output"])["evidence_id"] == "E1"


def test_invented_numbers_are_sent_back_once_then_flagged(tools, model):
    sent, turns = model
    turns += [[("get_plan_summary", {"run_id": RUN})], "We are buying 123,456 units. [E1]", "It is 654,321 units. [E1]"]
    r = loop.run_agent("How many units?", RUN, tools)
    assert "123,456" in sent[2]["input"][-1]["content"]
    assert r["self_corrected"] and r["unverified_numbers"] == ["654,321"]


@pytest.mark.parametrize("answer,bad", [
    ("219,000 units, or 0.2 million, at 85.6%", []), ("$20.55M in total", []), ("$20.7M in total", ["20.7 M"]),
    ("MRP-WK019-Le26a43fe95cd arrives April 16, 2026 [E12]", []), ("3 lots", []), ("42 lots", ["42"]),
])
def test_number_check_allows_rounding_only(answer, bad):
    evidence = [{"arguments": {}, "result": {"units": 219000, "pct": 85.55, "cost": 20552710.11}}]
    assert loop.unverified_numbers(answer, evidence) == bad


def test_only_one_change_is_prepared_and_nothing_is_saved(tools, model, planner, tmp_path, monkeypatch):
    sent, turns = model
    store = OverrideStore(tmp_path / "overrides.json")
    monkeypatch.setattr(main, "store", lambda: store)
    a, b = lots(planner)["lot_id"].head(2)
    change = lambda lot: ("propose_change", {"action": "cancel_lot", "run_id": RUN, "lot_id": lot, "factory": None, "customer": None})
    turns += [[change(a), change(b)], "Prepared and waiting for your approval. [E1]"]
    r = loop.run_agent("Cancel both", RUN, tools)
    assert r["proposal"]["lot_id"] == a
    assert "already prepared" in r["evidence"][1]["result"]["error"]
    assert not store.path.exists() and store.count(RUN) == 0


def test_tool_problems_are_returned_to_the_model(tools):
    assert "Unknown run" in tools.call("get_plan_summary", {"run_id": "MRP-WK250"})["error"]
    assert "find_lots" in tools.call("explain_lot", {"run_id": RUN, "lot_id": "nope"})["error"]
    assert "Unknown tool" in tools.call("delete_everything", {})["error"]
    assert "Wrong arguments" in tools.call("get_plan_summary", {"wrong": 1})["error"]
    assert "Several customers" in tools.call("simulate_customer_hold", {"run_id": RUN, "customer": "ACME Stores"})["error"]


def test_changes_respect_draft_weeks_and_certification(tools, planner):
    draft = next(r for r in planner.runs["run_id"] if not planner.run_result(r).is_buying_run)
    base = {"factory": None, "customer": None, "lot_id": None}
    assert "draft" in tools.call("propose_change", {**base, "action": "hold_customer", "run_id": draft, "customer": "KEY-AMAZON"})["error"]
    lot = lots(planner, category="footwear").iloc[0]
    assert "not certified" in tools.call("propose_change", {**base, "action": "switch_factory", "run_id": RUN, "lot_id": lot["lot_id"], "factory": "ACME-TR05"})["error"]


def test_closure_accounts_for_every_lot_and_respects_capacity(tools, planner):
    r = tools.call("simulate_factory_closure", {"run_id": RUN, "factory": "ACME-ID03"})
    d = lots(planner, assigned_factory="ACME-ID03")
    assert r["lots_that_fit_elsewhere"] + r["lots_with_no_room"] == r["lots_affected"] == len(d)
    assert r["units_affected"] == d["consolidated_qty"].sum() == r["units_with_no_room"] + sum(r["units_by_new_factory"].values())
    assert "ACME-ID03" not in r["units_by_new_factory"]


def test_provider_errors_never_leak_details(tools, model):
    _, turns = model
    turns += [401]
    with pytest.raises(loop.AgentError) as error:
        loop.run_agent("Hi", RUN, tools)
    assert "secret" not in str(error.value)
    turns += [503, 503, 503]
    with pytest.raises(loop.AgentError, match="503"):
        loop.run_agent("Hi", RUN, tools)


def test_endpoint_validates_input_and_needs_a_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    client = TestClient(main.app)
    assert client.post("/agent/ask", json={"run_id": "unknown", "question": "hi"}).status_code == 404
    assert client.post("/agent/ask", json={"run_id": RUN, "question": " "}).status_code == 422
    assert client.post("/agent/ask", json={"run_id": RUN, "question": "x" * 501}).status_code == 422
    r = client.post("/agent/ask", json={"run_id": RUN, "question": "hi"})
    assert r.status_code == 503 and "OpenAI key" in r.json()["detail"]


@pytest.mark.parametrize("weeks", [TUNING_WEEKS, CHECK_WEEKS, HELD_OUT_WEEKS])
def test_question_set_builds_for_each_week_set(planner, weeks):
    cases = build(planner, weeks)
    assert len({c.id for c in cases}) == len(cases) == 51


@pytest.mark.parametrize("answer,expected,ok", [
    ("219,000 units", 219000, True), ("$20.6M", 20552710, True), ("about 219K", 219000, True), ("218,000 units", 219000, False),
    ("two lots", 2, True), ("85.6%", 85.55, True), ("86%", 85.55, True), ("84%", 85.55, False), ("$25M", 20552710, False),
])
def test_grader_reads_numbers(answer, expected, ok):
    assert has_number(answer, expected) is ok
