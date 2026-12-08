"""Rocky transport tests use mocks, regardless of local credentials."""
from unittest.mock import MagicMock, patch

import pytest
import requests

from rocky.rocky import rocky


@pytest.mark.parametrize("status", [200, 401, 403])
def test_rocky_models_endpoint(status, monkeypatch):
    monkeypatch.delenv("ROCKY_URL", raising=False)
    monkeypatch.delenv("ROCKY_MODEL", raising=False)
    response = MagicMock()
    response.json.return_value = {"data": [{"id": "test-model"}]}
    if status != 200:
        response.raise_for_status.side_effect = requests.HTTPError(str(status))
    with patch("rocky.rocky.requests.get", return_value=response) as get:
        if status == 200:
            assert rocky().model == "test-model"
        else:
            with pytest.raises(requests.HTTPError):
                rocky()
    assert get.call_args.args == ("https://rocky.cs.kent.edu/v1/models",)
    assert get.call_args.kwargs["timeout"] == 30


def make_client():
    client = object.__new__(rocky)
    client.model = "test-model"
    client.heads = {"Authorization": "Bearer test-key"}
    client.url = "https://rocky.cs.kent.edu/v1/responses"
    client.payload = None
    return client


def test_rocky_client_payload_construction():
    client = make_client()
    client.make_payload("Review logic.", max_tokens=250, store=False)
    assert client.payload == {
        "model": "test-model", "input": "Review logic.",
        "max_output_tokens": 250, "store": False, "stream": False,
    }
    client.payload = None
    with pytest.raises(ValueError, match="Payload must be valid"):
        client.send_payload()


@pytest.mark.parametrize("status", [200, 401, 403])
def test_rocky_responses_endpoint_auth(status):
    client = make_client()
    client.make_payload("Review logic.")
    response = MagicMock()
    response.__enter__.return_value = response
    response.json.return_value = {"output_text": "Practice truth tables."}
    if status != 200:
        response.raise_for_status.side_effect = requests.HTTPError(str(status))
    with patch("rocky.rocky.requests.post", return_value=response) as post:
        if status == 200:
            assert client.send_payload() == "Practice truth tables."
        else:
            with pytest.raises(requests.HTTPError):
                client.send_payload()
    assert client.payload is None
    assert post.call_args.kwargs["json"]["input"] == "Review logic."
    assert post.call_args.kwargs["headers"] == client.heads


@pytest.mark.parametrize("address, root", [
    ("10.0.0.5:8000", "http://10.0.0.5:8000/v1"),
    ("http://10.0.0.5:8000/", "http://10.0.0.5:8000/v1"),
    ("https://ai.example.test/v1", "https://ai.example.test/v1"),
    ("https://ai.example.test/v1/responses", "https://ai.example.test/v1"),
    ("https://ai.example.test/proxy/v1/models/", "https://ai.example.test/proxy/v1"),
    ("  ", "https://rocky.cs.kent.edu/v1"),
])
def test_rocky_url_overrides_the_endpoint(address, root, monkeypatch):
    monkeypatch.setenv("ROCKY_URL", address)
    monkeypatch.delenv("ROCKY_MODEL", raising=False)
    response = MagicMock()
    response.json.return_value = {"data": [{"id": "test-model"}]}
    with patch("rocky.rocky.requests.get", return_value=response) as get:
        client = rocky()
    assert get.call_args.args == (f"{root}/models",)
    assert client.url == f"{root}/responses"


def test_rocky_model_setting_skips_model_lookup(monkeypatch):
    monkeypatch.setenv("ROCKY_URL", "https://api.openai.com")
    monkeypatch.setenv("ROCKY_MODEL", " chosen-model ")
    with patch("rocky.rocky.requests.get") as get:
        client = rocky()
    get.assert_not_called()
    assert client.model == "chosen-model"
    assert client.url == "https://api.openai.com/v1/responses"


def test_reply_text_is_read_from_output_items_without_output_text():
    client = make_client()
    client.make_payload("Review logic.")
    response = MagicMock()
    response.__enter__.return_value = response
    response.json.return_value = {"output": [
        {"type": "reasoning", "summary": []},
        {"type": "message", "content": [
            {"type": "output_text", "text": "Practice "},
            {"type": "refusal", "refusal": "ignored"},
            {"type": "output_text", "text": "truth tables."},
        ]},
    ]}
    with patch("rocky.rocky.requests.post", return_value=response):
        assert client.send_payload() == "Practice truth tables."


def test_temp_openai_key_switches_rocky_to_openai(monkeypatch):
    monkeypatch.delenv("ROCKY_URL", raising=False)
    monkeypatch.delenv("ROCKY_MODEL", raising=False)
    monkeypatch.setenv("ROCKY_KEY", "rocky-key")
    monkeypatch.setenv("TEMP_OPENAI_KEY", "openai-key")
    with patch("rocky.rocky.requests.get") as get:
        client = rocky()
    get.assert_not_called()
    assert client.url == "https://api.openai.com/v1/responses"
    assert client.heads == {"Authorization": "Bearer openai-key"}
    assert client.model == "gpt-4.1-mini"
