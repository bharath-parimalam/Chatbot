#!/bin/bash
# Double-click on a Mac to set up (first time only) and start the app.
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null; then
  echo "Python 3 is needed. Install it from https://www.python.org/downloads/"
  exit 1
fi
[ -d .venv ] || python3 -m venv .venv || exit 1
.venv/bin/python -m pip install --quiet -r requirements.txt || exit 1
(sleep 2; open "http://127.0.0.1:5050") &
PORT=5050 .venv/bin/python app.py
