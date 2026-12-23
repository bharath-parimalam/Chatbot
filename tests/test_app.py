import io
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ai
import app as web
from documents import Doc


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    web.docs.clear()
    return web.app.test_client()


def upload(client, data, name="policy.txt"):
    return client.post("/api/upload", data={"file": (io.BytesIO(data), name)})


class Reply:
    def __init__(self, status, body):
        self.status_code, self.ok, self._body = status, status < 400, body

    def json(self):
        return self._body


def test_search_mode_finds_the_right_passage(client):
    filler = "The office has plants and a kitchen. " * 60
    text = filler + "\nRefunds are accepted within 30 days.\n" + filler
    doc = upload(client, text.encode()).get_json()
    result = client.post("/api/ask", json={"id": doc["id"], "question": "What is the refund period?"}).get_json()
    assert result["mode"] == "search"
    assert "30 days" in result["passages"][0]["text"]


def test_no_match(client):
    doc = upload(client, b"Hello world").get_json()
    result = client.post("/api/ask", json={"id": doc["id"], "question": "zebra?"}).get_json()
    assert result["passages"] == []


def test_word_file_with_table():
    from docx import Document

    source, buffer = Document(), io.BytesIO()
    source.add_paragraph("Price list")
    row = source.add_table(rows=1, cols=2).rows[0]
    row.cells[0].text, row.cells[1].text = "Widget", "$12"
    source.save(buffer)
    assert "Widget | $12" in Doc("prices.docx", buffer.getvalue()).text


@pytest.mark.parametrize("name,data", [("a.exe", b"x"), ("a.txt", b"  "), ("a.pdf", b"junk"), ("a.docx", b"junk")])
def test_bad_files_give_a_message(client, name, data):
    response = upload(client, data, name)
    assert response.status_code == 400 and response.get_json()["error"]


def test_bad_requests(client):
    assert client.post("/api/upload").status_code == 400
    assert client.post("/api/ask", json=[1]).status_code == 400
    assert client.post("/api/ask", json={"id": "x", "question": ""}).status_code == 400
    assert client.post("/api/ask", json={"id": "x", "question": "hi"}).status_code == 404
    assert upload(client, b"x" * (21 * 1024 * 1024)).status_code == 413


def test_ai_mode_sends_file_and_history(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    sent = {}

    def fake_post(url, **kwargs):
        sent.update(kwargs["json"])
        return Reply(200, {"content": [{"type": "text", "text": "30 days."}], "stop_reason": "end_turn"})

    monkeypatch.setattr(ai.requests, "post", fake_post)
    doc = upload(client, b"Refunds within 30 days.").get_json()
    history = [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello"}, "junk"]
    result = client.post("/api/ask", json={"id": doc["id"], "question": "Refunds?", "history": history}).get_json()
    assert result == {"mode": "ai", "answer": "30 days."}
    assert "Refunds within 30 days." in sent["system"]
    assert [m["content"] for m in sent["messages"]] == ["Hi", "Hello", "Refunds?"]


def test_bad_key_message(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "bad")
    monkeypatch.setattr(ai.requests, "post", lambda *a, **k: Reply(401, {}))
    doc = upload(client, b"Hello").get_json()
    response = client.post("/api/ask", json={"id": doc["id"], "question": "Hi"})
    assert response.status_code == 502 and "API key" in response.get_json()["error"]


def test_long_files_send_only_relevant_passages():
    text = "Plants are green and leafy. " * 8000 + "\nThe secret code is 4417."
    _, context = ai._context(Doc("long.txt", text.encode()), "What is the secret code?", [])
    assert "4417" in context and len(context) < ai.FULL_TEXT_LIMIT
