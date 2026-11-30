"""OpenAI interpretation contract, using mocked responses and no API credits."""
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from api import main, plain_english
from tests.test_client_clarifications import small_planner


HTTP_CLIENT = httpx.Client

FACTORIES = [{"factory_id": "ACME-VN01", "country": "Vietnam"}]


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-only-secret")
    monkeypatch.setenv("OPENAI_PROJECT_ID", "proj_test")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-6-luna")


def response(result):
    return {"status": "completed", "output": [
        {"type": "message", "content": [{"type": "output_text", "text": json.dumps(result)}]}
    ]}


def mock_provider(monkeypatch, handler):
    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(plain_english.httpx, "Client",
                        lambda **kwargs: HTTP_CLIENT(transport=transport, **kwargs))


def test_interprets_varied_wording_with_structured_output(monkeypatch, configured):
    def handler(request):
        assert request.url == "https://api.openai.com/v1/responses"
        assert request.headers["OpenAI-Project"] == "proj_test"
        payload = json.loads(request.content)
        assert payload["model"] == "gpt-6-luna"
        assert payload["input"] == "Vietnam might fall behind by four days. What happens?"
        assert payload["store"] is False
        assert payload["text"]["format"]["strict"] is True
        assert "net_sales_value" not in request.content.decode()
        return httpx.Response(200, json=response({
            "intent": "production_delay", "factory": "ACME-VN01", "days": 4, "message": "",
        }))
    mock_provider(monkeypatch, handler)
    result = plain_english.interpret_question("Vietnam might fall behind by four days. What happens?", FACTORIES)
    assert result == {"proposal": {"intent": "production_delay", "factory": "ACME-VN01", "days": 4}}


def test_unsupported_request_returns_clarification(monkeypatch, configured):
    mock_provider(monkeypatch, lambda _: httpx.Response(200, json=response({
        "intent": "clarify", "factory": None, "days": None, "message": "Please ask about a production delay.",
    })))
    assert "proposal" not in plain_english.interpret_question("Hold Amazon", FACTORIES)


@pytest.mark.parametrize("factory,days", [("unknown", 4), ("ACME-VN01", None)])
def test_missing_or_unknown_details_cannot_make_a_proposal(monkeypatch, configured, factory, days):
    mock_provider(monkeypatch, lambda _: httpx.Response(200, json=response({
        "intent": "production_delay", "factory": factory, "days": days, "message": "",
    })))
    assert "proposal" not in plain_english.interpret_question("a question", FACTORIES)


@pytest.mark.parametrize("days", [0, 61, 4.5, True, "4"])
def test_invalid_duration_is_rejected(monkeypatch, configured, days):
    mock_provider(monkeypatch, lambda _: httpx.Response(200, json=response({
        "intent": "production_delay", "factory": "ACME-VN01", "days": days, "message": "",
    })))
    with pytest.raises(plain_english.InterpretationError, match="unreadable"):
        plain_english.interpret_question("a question", FACTORIES)


@pytest.mark.parametrize("status", [401, 429, 500])
def test_errors_are_sanitized_and_not_retried(monkeypatch, configured, status):
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(status, json={"error": "secret-or-provider-detail"})
    mock_provider(monkeypatch, handler)
    with pytest.raises(plain_english.InterpretationError) as error:
        plain_english.interpret_question("a question", FACTORIES)
    assert len(requests) == 1
    assert "secret-or-provider-detail" not in str(error.value)
    assert "test-only-secret" not in str(error.value)


def test_missing_configuration_makes_no_request(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(plain_english.httpx, "Client", lambda **_: pytest.fail("Unexpected API call"))
    with pytest.raises(plain_english.InterpretationError, match="not configured"):
        plain_english.interpret_question("a question", FACTORIES)


def test_incomplete_and_refused_output(monkeypatch, configured):
    mock_provider(monkeypatch, lambda _: httpx.Response(200, json={"status": "incomplete"}))
    with pytest.raises(plain_english.InterpretationError, match="did not finish"):
        plain_english.interpret_question("a question", FACTORIES)
    mock_provider(monkeypatch, lambda _: httpx.Response(200, json={
        "status": "completed", "output": [{"type": "message", "content": [{"type": "refusal"}]}],
    }))
    assert "message" in plain_english.interpret_question("a question", FACTORIES)


def test_api_interpretation_does_not_plan_or_save_decisions(monkeypatch):
    planner = small_planner()
    planner.factories["country"] = "Vietnam"
    monkeypatch.setattr(main, "planner", lambda: planner)
    monkeypatch.setattr(main, "automatic_planner", lambda: planner)
    monkeypatch.setattr(plain_english, "interpret_question",
                        lambda question, factories: {"proposal": {"factory": "F", "days": 4}})
    client = TestClient(main.app)
    result = client.post("/ask/interpret", json={"run_id": "R2", "question": "Vietnam is running four days behind"})
    assert result.status_code == 200 and result.json()["proposal"]["days"] == 4
    assert planner.processed == -1
    assert not planner.decisions
    assert client.post("/ask/interpret", json={"run_id": "unknown", "question": "delay"}).status_code == 404
    assert client.post("/ask/interpret", json={"run_id": "R2", "question": " "}).status_code == 422
    assert client.post("/ask/interpret", json={"run_id": "R2", "question": "x"*301}).status_code == 422


@pytest.mark.parametrize("fields,expected", [
    ({"intent": "customer_hold", "customer": "KEY-AMAZON"}, {"intent": "customer_hold", "customer": "KEY-AMAZON"}),
    ({"intent": "factory_switch", "factory": "ACME-VN01", "lot_id": "LOT-123"}, {"intent": "factory_switch", "factory": "ACME-VN01", "lot_id": "LOT-123"}),
    ({"intent": "factory_closure", "factory": "ACME-VN01", "start": "2026-09-01", "end": "2026-10-31"}, {"intent": "factory_closure", "factory": "ACME-VN01", "start": "2026-09-01", "end": "2026-10-31"}),
    ({"intent": "open_page", "page": "forecast"}, {"intent": "open_page", "page": "forecast", "path": "/forecast"}),
])
def test_extended_tools(monkeypatch, configured, fields, expected):
    mock_provider(monkeypatch, lambda _: httpx.Response(200, json=response({**fields, "message": ""})))
    assert plain_english.interpret_question("a question", FACTORIES) == {"proposal": expected}


@pytest.mark.parametrize("fields", [
    {"intent": "customer_hold", "customer": " "},
    {"intent": "factory_switch", "factory": "ACME-VN01", "lot_id": None},
    {"intent": "factory_closure", "factory": "ACME-VN01", "start": "2026-10-31", "end": "2026-09-01"},
    {"intent": "factory_closure", "factory": "unknown", "start": "2026-09-01", "end": "2026-10-31"},
    {"intent": "open_page", "page": "https://evil.example"},
])
def test_incomplete_or_unsafe_tool_proposals_are_not_returned(monkeypatch, configured, fields):
    mock_provider(monkeypatch, lambda _: httpx.Response(200, json=response({**fields, "message": ""})))
    assert "proposal" not in plain_english.interpret_question("a question", FACTORIES)


def test_schema_requires_all_fields_without_sending_customer_directory(monkeypatch, configured):
    def handler(request):
        payload = json.loads(request.content)
        schema = payload["text"]["format"]["schema"]
        assert set(schema["required"]) == set(schema["properties"])
        assert schema["additionalProperties"] is False
        assert "customer_id" not in payload["instructions"]
        return httpx.Response(200, json=response({"intent": "clarify", "message": "Which customer?"}))
    mock_provider(monkeypatch, handler)
    assert plain_english.interpret_question("hold a customer", FACTORIES)["message"] == "Which customer?"


def test_customer_list_ignores_empty_held_lots_and_deduplicates_prs(monkeypatch):
    from types import SimpleNamespace
    import pandas as pd
    p = small_planner()
    p.run_result = lambda _: SimpleNamespace(lots=pd.DataFrame({"pr_ids": ["", "P0", "P0,", None]}))
    p.prs["customer_id"] = "KEY-AMAZON"
    p.data.tables["customers"] = pd.DataFrame({"customer_id": ["KEY-AMAZON"], "name": ["Amazon"]})
    monkeypatch.setattr(main, "planner", lambda: p)
    result = TestClient(main.app).get("/runs/R2/customers")
    assert result.status_code == 200
    assert result.json()[0]["customer_id"] == "KEY-AMAZON"
    assert result.json()[0]["n_prs"] == 1
