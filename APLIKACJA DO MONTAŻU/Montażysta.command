#!/bin/zsh
# Dwuklik w Finderze uruchamia aplikację do montażu i otwiera ją w przeglądarce.
# Okno Terminala zostaw otwarte, bo zamknięcie go wyłącza aplikację.
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if curl -s -o /dev/null http://127.0.0.1:8765/api/stan; then
  open http://127.0.0.1:8765
else
  # 30.11: Homebrew przy aktualizacji yt-dlp podmienił python3 na 3.15 (bez PIL/numpy) — aplikacja chodzi na 3.14
  PY=/opt/homebrew/opt/python@3.14/bin/python3.14
  [ -x "$PY" ] || PY=python3
  "$PY" serwer.py
fi
