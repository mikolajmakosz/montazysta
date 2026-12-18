#!/bin/zsh
# Buduje Montazysta.app i Montazysta-<wersja>.dmg (macOS, Apple Silicon).
# Użycie: DESKTOP/build.sh [wersja]   (domyślnie 1.1.0)
# Wymaga: swiftc (Xcode Command Line Tools), ditto, hdiutil, codesign, rsync.
set -euo pipefail
TUTAJ="${0:A:h}"
REPO="${TUTAJ:h}"
WERSJA="${1:-1.1.0}"
BUD="${TUTAJ}/build"
APP="${BUD}/Montazysta.app"
ZAS="${APP}/Contents/Resources/ANIMATIONS"

echo "== Buduję Montażystę ${WERSJA} =="
rm -rf "$APP" "${BUD}/dmg" "${BUD}/Montazysta-${WERSJA}.dmg"
mkdir -p "${APP}/Contents/MacOS" "${APP}/Contents/Resources" "${BUD}/dmg"

echo "-- kompiluję aplikację (Swift)…"
swiftc -O -framework Cocoa -framework WebKit \
  -o "${APP}/Contents/MacOS/Montazysta" "${TUTAJ}/Sources/main.swift"

cp "${TUTAJ}/Resources/Info.plist" "${APP}/Contents/Info.plist"
/usr/libexec/PlistBuddy \
  -c "Set :CFBundleShortVersionString ${WERSJA}" \
  -c "Set :CFBundleVersion ${WERSJA}" \
  "${APP}/Contents/Info.plist" >/dev/null
cp "${TUTAJ}/icon/AppIcon.icns" "${APP}/Contents/Resources/AppIcon.icns"
cp "${TUTAJ}/Resources/bootstrap.sh" "${APP}/Contents/Resources/bootstrap.sh"
chmod +x "${APP}/Contents/Resources/bootstrap.sh"

echo "-- pakuję kod aplikacji, style i instrukcje…"
mkdir -p "${ZAS}/APLIKACJA DO MONTAŻU"
rsync -a \
  --exclude 'dane' --exclude '__pycache__' --exclude '*.pyc' --exclude '.DS_Store' \
  --exclude 'scenariusze/korpus' --exclude 'scenariusze/korpus.json' --exclude 'scenariusze/szkice' \
  --exclude 'presety/_proba_zapisu' \
  "${REPO}/APLIKACJA DO MONTAŻU/" "${ZAS}/APLIKACJA DO MONTAŻU/"
rsync -a --exclude '.DS_Store' "${REPO}/INSTRUCTIONS/" "${ZAS}/INSTRUCTIONS/"

# plany-wzory napisów (małe pliki JSON, bez nagrań)
for p in \
  "RONALDO 1000/RONALDO 100/MONTAZ_HF/plan.json" \
  "KANE VS LEWY/MONTAZ_HF/plan.json" \
  "ZŁOTA PIŁKA LEWY EWA/MONTAZ_HF/plan.json" \
  "CLAUDE W 4 KROKACH/MONTAZ_HF/plan.json" \
  "timeformarkting.tv/CLAUDE 4 KROKI _2/MONTAZ_HF/plan.json"; do
  if [ -f "${REPO}/${p}" ]; then
    mkdir -p "${ZAS}/$(dirname "${p}")"
    cp "${REPO}/${p}" "${ZAS}/${p}"
  fi
done

echo "-- podpisuję (ad-hoc; bez konta Apple Developer)…"
codesign --force --deep --sign - "$APP" >/dev/null 2>&1 || true

echo "-- tworzę DMG…"
cp -R "$APP" "${BUD}/dmg/Montazysta.app"
ln -sfn /Applications "${BUD}/dmg/Aplikacje"
cat > "${BUD}/dmg/PRZECZYTAJ.txt" <<'EOF'
Montażysta — instalacja
1. Przeciągnij Montazysta.app do folderu Aplikacje.
2. Pierwsze uruchomienie: kliknij aplikację prawym przyciskiem → Otwórz (macOS pyta tak, bo aplikacja
   nie jest podpisana certyfikatem Apple Developer). Potem uruchamia się już normalnie.
3. Jeśli na Macu brakuje narzędzi (Python z bibliotekami, ffmpeg, Claude Code), aplikacja sama zaproponuje
   instalator. Potrzebne jest konto claude.ai zalogowane w Claude Code (subskrypcja, bez płatnego API).
EOF
hdiutil create -volname "Montazysta ${WERSJA}" -srcfolder "${BUD}/dmg" -ov -format UDZO \
  "${BUD}/Montazysta-${WERSJA}.dmg" >/dev/null

echo "OK: ${APP}"
echo "OK: ${BUD}/Montazysta-${WERSJA}.dmg"
du -sh "$APP" "${BUD}/Montazysta-${WERSJA}.dmg"
