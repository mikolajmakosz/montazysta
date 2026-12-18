#!/bin/zsh
# Instalator narzędzi Montażysty (uruchamiany z okna „Zainstaluj / napraw narzędzia…”).
# Idempotentny: instaluje tylko to, czego brakuje. Każdy krok wypisuje, co robi.
set -u
export PATH="/opt/homebrew/bin:/usr/local/bin:/opt/homebrew/sbin:$PATH"
echo "== Montażysta: instalacja narzędzi =="
echo ""

# 1. Homebrew
if ! command -v brew >/dev/null 2>&1; then
  echo "-- Instaluję Homebrew (może poprosić o hasło)…"
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  if [ -x /opt/homebrew/bin/brew ]; then eval "$(/opt/homebrew/bin/brew shellenv)"; fi
else
  echo "-- Homebrew: jest"
fi

# 2. Pakiety
echo ""
echo "-- Pakiety Homebrew (python@3.14, ffmpeg, node, gh, cloudflared, yt-dlp)…"
for pakiet in python@3.14 ffmpeg node gh cloudflared yt-dlp; do
  if brew list --formula "$pakiet" >/dev/null 2>&1; then
    echo "   $pakiet: jest"
  else
    echo "   $pakiet: instaluję…"
    brew install "$pakiet" || echo "   ⚠ Nie udało się zainstalować $pakiet (będzie można naprawić później)"
  fi
done

# 3. Biblioteki Pythona
echo ""
echo "-- Biblioteki Pythona (opencv, numpy, pillow, fonttools, matplotlib)…"
PY=/opt/homebrew/opt/python@3.14/bin/python3.14
[ -x "$PY" ] || PY="$(command -v python3 || true)"
if [ -n "$PY" ]; then
  if "$PY" -c "import cv2, numpy, PIL, fontTools, matplotlib" >/dev/null 2>&1; then
    echo "   biblioteki: są"
  else
    "$PY" -m pip install --upgrade opencv-python numpy pillow fonttools matplotlib || \
      "$PY" -m pip install --break-system-packages --upgrade opencv-python numpy pillow fonttools matplotlib || \
      echo "   ⚠ Nie udało się doinstalować bibliotek Pythona"
  fi
else
  echo "   ⚠ Brak Pythona — zainstaluj python@3.14 przez brew"
fi

# 4. Claude Code (aplikacja używa subskrypcji claude.ai, nie płatnego API)
echo ""
echo "-- Claude Code…"
if command -v claude >/dev/null 2>&1; then
  echo "   claude: jest ($(claude --version 2>/dev/null | head -1))"
else
  npm install -g @anthropic-ai/claude-code || echo "   ⚠ Nie udało się zainstalować Claude Code"
fi

# 5. Skille i model HyperFrames (montaż + lokalna transkrypcja Parakeet)
echo ""
echo "-- HyperFrames: skille i lokalny model transkrypcji Parakeet (pobranie może potrwać)…"
npx --yes hyperframes@0.8.193 skills || echo "   ⚠ Nie udało się zainstalować skilli HyperFrames"
npx --yes hyperframes@0.8.193 models install parakeet || echo "   ⚠ Nie udało się pobrać modelu Parakeet"

echo ""
echo "== Gotowe =="
echo "Jeśli pierwszy raz używasz Claude Code: uruchom w Terminalu \`claude\` i zaloguj się na swoje konto claude.ai."
exit 0
