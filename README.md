# Chatbot

Upload a file, then ask questions about it. Works with PDF, Word (.docx), text, Markdown and CSV files up to 20 MB.

## Start it

On a Mac, double-click `start.command`. Or, in Terminal, from this folder:

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py
```

Then open http://127.0.0.1:5050. You need Python 3.9 or newer.

## Turn on AI answers

Without an API key, the app shows the passages that best match your question. With one, Claude writes the answer.

1. Get a key from https://platform.claude.com (usage is paid).
2. Copy `.env.example` to `.env` and paste the key after `ANTHROPIC_API_KEY=`.
3. Restart the app.

`.env` is ignored by git, so your key stays off GitHub.

## Good to know

- Files are kept in memory only and are gone when the app stops.
- With AI answers on, text from your file is sent to Anthropic's API. Without a key, nothing leaves your computer.
- For long files (over about 100,000 characters), only the most relevant passages are sent, so questions about the whole document may be incomplete.
- Scanned PDFs need OCR first, because they contain pictures of text.
- It is built to run on your own computer, not as a public website.

## Tests

```
.venv/bin/pip install pytest
.venv/bin/python -m pytest
```
