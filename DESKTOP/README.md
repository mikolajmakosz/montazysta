# Montażysta na komputer (macOS) i telefon

Ta część repozytorium zamienia „serwer + przeglądarkę” w **prawdziwą aplikację na Maca**
(`Montazysta.app` / `Montazysta-1.1.0.dmg`), którą się pobiera, przeciąga do Aplikacji i uruchamia
jak każdy inny program — bez Terminala i bez karty przeglądarki. Do tego dochodzi **telefon**:
wrzucanie klipów z galerii, zaznaczanie tekstu, zlecanie montażu i oglądanie podglądu z iPhone'a.

## Co jest w tym folderze

| Plik | Co |
| --- | --- |
| `Sources/main.swift` | natywna aplikacja (AppKit + WKWebView): okno, menu, okna wyboru plików, `confirm()`/`alert()`, pobieranie plików, pilnowanie serwera, aktualizacje z GitHub Releases, instalator narzędzi |
| `Resources/Info.plist` | metadane `.app` (identyfikator `pl.mikolajmakosz.montazysta`, wersja, ikona) |
| `Resources/bootstrap.sh` | idempotentny instalator brakujących narzędzi (Homebrew, python@3.14, ffmpeg, node, gh, cloudflared, biblioteki Pythona, Claude Code, HyperFrames, model Parakeet) |
| `icon/make_icon.py` + `AppIcon.icns` | ikona aplikacji i ikony PWA telefonu (`web/ikona-192.png`, `web/ikona-512.png`) |
| `build.sh` | buduje `build/Montazysta.app` i `build/Montazysta-<wersja>.dmg` (ad-hoc podpis, bez konta Apple) |
| `../.github/workflows/desktop.yml` | GitHub Actions: po wypchnięciu tagu `v*` buduje DMG na macOS i publikuje GitHub Release (z którego aplikacja sama się aktualizuje) |

## Jak to działa

1. `Montazysta.app` ma w sobie cały kod (`Resources/ANIMATIONS`: `serwer.py`, `telefon.py`, `web/`,
   `presety/`, `INSTRUCTIONS/`, plany-wzory napisów).
2. Przy pierwszym uruchomieniu kopiuje go do
   `~/Library/Application Support/Montazysta/ANIMATIONS/` (tam wolno pisać — w `.app` nie wolno,
   bo zepsułoby to podpis). Pliki użytkownika: `dane/` (ustawienia, ostatnie projekty, sparowane
   telefony), `scenariusze/korpus*` zostają przy aktualizacjach nietknięte. Presety z nowej wersji
   aplikacji dociągają się tylko tam, gdzie ich brakuje — Twoje zmiany w stylach nie znikają.
3. Po pierwszym uruchomieniu aplikacja szuka `~/.montazysta/app/dane/ustawienia.json` (wersja
   terminalowa) i przenosi listę ostatnich projektów, model i iMessage oraz korpus scenariuszy.
   macOS poprosi wtedy raz o dostęp do folderu Desktop, jeśli stara wersja leży na Desktopie.
4. Serwer (`serwer.py --port <wolny> --bez-przegladarki --host 0.0.0.0`) startuje w tle.
   Projekty domyślnie zapisują się w `~/Movies/Montażysta/` (`MONTAZYSTA_PROJEKTY`).
   Gdy port 8765 zajmuje stara wersja z Terminala, aplikacja bierze kolejny wolny port.
5. Okno to `WKWebView` z tym samym interfejsem co wcześniej — plus obsługa rzeczy, których
   przeglądarka w Terminalu nie miała: natywne okna wyboru plików (wkładanie klipów), `confirm()`,
   pobieranie plików do `~/Pobrane`, skróty Cmd+C/V/Z, autouzupełnianie.
6. Zamknięcie okna kończy serwer. Menu **Widok → Uruchom serwer ponownie** restartuje go bez
   zamykania aplikacji, a **Pokaż log serwera** pokazuje `~/Library/Logs/Montazysta/serwer.log`.

### Brakujące narzędzia na świeżym Macu

Przy starcie aplikacja sprawdza Pythona z bibliotekami (`cv2`, `numpy`, `PIL`, `fontTools`,
`matplotlib`) oraz `ffmpeg` i `claude`. Gdy czegoś brakuje, proponuje **„Zainstaluj narzędzia”**
(menu: *Montażysta → Zainstaluj / napraw narzędzia…*), co uruchamia `bootstrap.sh` z logiem na
żywo. Po instalacji trzeba raz zalogować Claude Code (`claude` w Terminalu) — aplikacja sama nie
przechowuje kluczy API; montaż idzie z subskrypcji claude.ai, tak jak dotąd.

### Aktualizacje

Aplikacja sprawdza `https://api.github.com/repos/mikolajmakosz/montazysta/releases/latest`.
Jeśli jest nowszy tag niż wersja w `Info.plist`, proponuje pobranie DMG, podmienia `.app`
i uruchamia się ponownie (dane i projekty zostają). Ręcznie: *Montażysta → Sprawdź aktualizacje…*.

### Podpisywanie i Gatekeeper

DMG jest podpisany tylko ad-hoc (`codesign --sign -`) i nie jest notaryzowany (notaryzacja
wymaga płatnego konta Apple Developer, 99 USD/rok). Na Macu, na którym DMG został pobrany
z internetu, pierwsze uruchomienie: **prawy przycisk → Otwórz** (albo
`xattr -dr com.apple.quarantine /Applications/Montazysta.app`). Kolejne uruchomienia są normalne.
Gdy pojawi się konto Developer ID, wystarczy podmienić krok `codesign` w `build.sh` na
`codesign --sign "Developer ID Application: …" --options runtime` + `xcrun notarytool submit`.

## Budowanie

Wymaga macOS z Xcode Command Line Tools (`swiftc`) oraz `rsync`, `hdiutil`, `codesign`.

```bash
DESKTOP/build.sh 1.1.0
# → DESKTOP/build/Montazysta.app
# → DESKTOP/build/Montazysta-1.1.0.dmg  (ok. 70 MB)
```

Wydanie na GitHubie: podbij wersję w `DESKTOP/Resources/Info.plist` (albo podaj argument
`build.sh`) i wypchnij tag:

```bash
git tag v1.1.0 && git push origin v1.1.0
```

Workflow `.github/workflows/desktop.yml` zbuduje DMG na `macos-15` i dołoży je do GitHub Release.
Aktualizacje w aplikacji szukają właśnie tam.

## Telefon

Telefon łączy się z serwerem działającym na Macu — szczegóły architektury, bezpieczeństwa
i ograniczeń: [`APLIKACJA DO MONTAŻU/TELEFON.md`](../APLIKACJA%20DO%20MONTA%C5%BBU/TELEFON.md).

W skrócie, w oknie na komputerze (sekcja **Telefon** na ekranie startowym):

1. **Ta sieć Wi-Fi** działa od razu: na telefonie otwierasz `http://<ip-Maca>:<port>/m` albo
   skanujesz kod QR.
2. **Dostęp z internetu (Cloudflare Tunnel)** włącza tunel `cloudflared` (losowy adres
   `https://….trycloudflare.com`). Ponieważ Cloudflare nie zawsze przydziela DNS do szybkich
   tuneli, aplikacja sprawdza, czy adres naprawdę odpowiada, i pokazuje błąd zamiast udawanego
   „działa”. Docelowo polecany jest **stały adres** (nazwany tunel Cloudflare: token + `https://…`
   w sekcji „Stały adres z internetu”).
3. Kod QR jest jednorazowy (10 minut). Po zeskanowaniu telefon dostaje własny token urządzenia;
   listę telefonów można podejrzeć i usuwać w oknie na komputerze.
