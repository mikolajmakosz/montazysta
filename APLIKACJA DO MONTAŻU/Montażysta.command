#!/bin/zsh
# Dwuklik w Finderze uruchamia aplikację do montażu i otwiera ją w przeglądarce.
# Okno Terminala zostaw otwarte, bo zamknięcie go wyłącza aplikację.
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if curl -s -o /dev/null http://127.0.0.1:8765/api/stan; then
  open http://127.0.0.1:8765
else
  python3 serwer.py
fi
