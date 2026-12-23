"""Chat with a file: upload a document, then ask questions about it."""
import os
import uuid
from collections import OrderedDict
from pathlib import Path

from flask import Flask, jsonify, render_template, request

import ai
from documents import SUPPORTED, Doc, DocumentError

MAX_UPLOAD_MB = 20
MAX_DOCS = 20  # files kept in memory; the oldest is dropped first


def load_env(path=Path(__file__).with_name(".env")):
    """Load KEY=value lines from .env without overriding existing settings."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        key, separator, value = line.partition("=")
        if separator and not key.strip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_env()
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
docs = OrderedDict()


def problem(message, status=400):
    return jsonify(error=message), status


@app.get("/")
def home():
    return render_template("index.html", ai_on=ai.has_key(), accept=",".join(SUPPORTED))


@app.post("/api/upload")
def upload():
    uploaded = request.files.get("file")
    if not uploaded or not uploaded.filename:
        return problem("Choose a file first.")
    try:
        doc = Doc(uploaded.filename, uploaded.read())
    except DocumentError as exc:
        return problem(str(exc))
    doc_id = uuid.uuid4().hex
    docs[doc_id] = doc
    while len(docs) > MAX_DOCS:
        docs.popitem(last=False)
    return jsonify(id=doc_id, name=doc.name, words=len(doc.text.split()))


@app.post("/api/ask")
def ask():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return problem("Invalid request.")
    question = str(body.get("question") or "").strip()
    if not question:
        return problem("Type a question first.")
    if len(question) > 4000:
        return problem("That question is too long.")
    doc = docs.get(str(body.get("id")))
    if doc is None:
        return problem("That file is no longer loaded. Please upload it again.", 404)

    if ai.has_key():
        try:
            return jsonify(mode="ai", answer=ai.ask(doc, question, clean_history(body.get("history"))))
        except ai.AIError as exc:
            return problem(str(exc), 502)

    found = doc.search(question)
    if found:
        answer = "These parts of the file best match your question:"
    else:
        answer = "I could not find anything in the file that matches those words. Try different ones."
    return jsonify(mode="search", answer=answer, passages=found)


def clean_history(raw):
    """Keep recent question/answer pairs, in order, and ignore anything malformed."""
    pairs = []
    items = raw if isinstance(raw, list) else []
    for first, second in zip(items, items[1:]):
        if not (isinstance(first, dict) and isinstance(second, dict)):
            continue
        if first.get("role") == "user" and second.get("role") == "assistant":
            texts = first.get("content"), second.get("content")
            if all(isinstance(t, str) and t.strip() for t in texts):
                pairs.append(texts)
    messages = []
    for question, answer in pairs[-(ai.MAX_HISTORY // 2):]:
        messages.append({"role": "user", "content": question})
        messages.append({"role": "assistant", "content": answer})
    return messages


@app.errorhandler(413)
def too_large(_):
    return problem("That file is too large. The limit is %d MB." % MAX_UPLOAD_MB, 413)


if __name__ == "__main__":
    # 127.0.0.1 means only this computer can open the app.
    port = int(os.environ.get("PORT", 5050))
    print("\nOpen http://127.0.0.1:%d in your browser. Press Ctrl+C here to stop.\n" % port)
    app.run(host="127.0.0.1", port=port)
