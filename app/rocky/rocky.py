import os
import json
from collections.abc import Iterator
from itertools import chain
import requests

try:
    import streamlit as st
except ImportError:
    st = None


DEFAULT_URL = "https://rocky.cs.kent.edu"

# Temporary: while TEMP_OPENAI_KEY is set, Rocky's requests go to OpenAI instead
# of the CS department server. Remove the key to switch back.
OPENAI_URL = "https://api.openai.com"
OPENAI_DEFAULT_MODEL = "gpt-4.1-mini"


def _setting(name: str) -> str | None:
    """Read a setting from the environment, falling back to Streamlit secrets."""
    value = os.getenv(name)
    if not value and st is not None:
        try:
            value = st.secrets[name]
        except Exception:
            pass
    return value


def _api_root(address: str | None, default: str = DEFAULT_URL) -> str:
    """Turn ROCKY_URL into an API root ending in /v1.

    Accepts a bare address such as 10.0.0.5:8000 (assumed http), or a URL with or
    without /v1, /v1/models or /v1/responses on the end.
    """
    address = (address or "").strip() or default
    if "://" not in address:
        address = f"http://{address}"
    address = address.rstrip("/")
    for suffix in ("/responses", "/models", "/v1"):
        address = address.removesuffix(suffix)
    return f"{address}/v1"


class rocky():
    def __init__(self):
        openai_key = (_setting("TEMP_OPENAI_KEY") or "").strip()
        self.key = openai_key or _setting("ROCKY_KEY")

        # Set ROCKY_URL to point every AI request at a different server.
        root = _api_root(
            _setting("ROCKY_URL"), OPENAI_URL if openai_key else DEFAULT_URL,
        )
        self.url = f"{root}/responses"
        
        # HEADER for auth given by CS DEPT (or OpenAI while TEMP_OPENAI_KEY is set)
        self.heads = {"Authorization": f"Bearer {self.key}"}

        # Set ROCKY_MODEL to name the model, e.g. on a server that offers several.
        # Otherwise use the one model rocky is currently running. OpenAI lists
        # many models, so it gets a fixed default instead of the first listed.
        self.model = (_setting("ROCKY_MODEL") or "").strip()
        if not self.model and openai_key:
            self.model = OPENAI_DEFAULT_MODEL
        if not self.model:
            models_response = requests.get(
                f"{root}/models",
                headers = self.heads,
                timeout=30
            )
            models_response.raise_for_status()
            self.model = models_response.json()["data"][0]["id"]
        self.payload = None

    # Prepares to send a payload to rocky
    def make_payload(
        self, inpt: str, max_tokens: int = 300, store: bool = False,
        stream: bool = False,
    ):
        """Prepare a request; streaming responses yield text chunks instead of a string."""
        self.payload =  {
            "model": self.model,
            "input": inpt,
            "max_output_tokens": max_tokens,
            "store": store,
            "stream": stream,
        }

    def send_payload(self) -> str | Iterator[str]:
        """Send the saved request, returning text or a lazy iterator of text deltas.

        Consume or close a streaming iterator to release its HTTP connection.
        Errors while streaming are raised when the iterator is consumed.
        """
        if not self.payload:
            raise ValueError("Payload must be valid")
        payload = self.payload
        self.payload = None
        if payload.get("stream", False):
            return self._stream_response(payload)
        with requests.post(
            self.url, headers=self.heads, json=payload, timeout=390, stream=False,
        ) as response:
            response.raise_for_status()
            return self._output_text(response.json())

    @staticmethod
    def _output_text(body: dict) -> str:
        """Return the reply text, reading the output items when output_text is absent.

        Rocky adds an output_text shortcut; OpenAI's raw API only sends output items.
        """
        if "output_text" in body:
            return body["output_text"]
        return "".join(
            part.get("text", "")
            for item in body.get("output", [])
            if item.get("type") == "message"
            for part in item.get("content", [])
            if part.get("type") == "output_text"
        )

    def _stream_response(self, payload: dict) -> Iterator[str]:
        with requests.post(
            self.url, headers=self.heads, json=payload, timeout=390, stream=True,
        ) as response:
            response.raise_for_status()
            response.encoding = "utf-8"
            for data in self._stream_events(response):
                if data == "[DONE]":
                    return
                event = json.loads(data)
                event_type = event.get("type")
                if event_type == "response.output_text.delta":
                    yield event["delta"]
                elif event_type == "response.completed":
                    return
                elif event_type in {"error", "response.failed", "response.incomplete"}:
                    raise requests.exceptions.RequestException(
                        f"Rocky stream ended with {event_type}", response=response,
                    )
            raise requests.exceptions.RequestException(
                "Rocky stream ended before completion", response=response,
            )

    @staticmethod
    def _stream_events(response: requests.Response) -> Iterator[str]:
        """Read SSE data frames, ignoring comments and event/id metadata."""
        data = []
        line = ""
        # Read without buffering tokens; split explicitly so CRLF boundaries do
        # not become extra blank frames when network chunks split a line ending.
        chunks = response.iter_content(chunk_size=1, decode_unicode=True)
        for chunk in chain(chunks, ["\n"]):
            if chunk != "\n":
                line += chunk
                continue
            line = line.removesuffix("\r")
            if not line:
                if data:
                    yield "\n".join(data)
                    data = []
            elif line.startswith("data:"):
                data.append(line[5:].removeprefix(" "))
            line = ""
        if data:
            yield "\n".join(data)
