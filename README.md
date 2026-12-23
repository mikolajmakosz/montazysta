# Montażysta

Aplikacja do montażu rolek 9:16 w stylu Time for Football / Time for Marketing.
Wrzucasz nagrania, zaznaczasz tekst w transkrypcji, wybierasz typ fragmentu i styl animacji.
Claude buduje montaż w HyperFrames, a aplikacja renderuje gotowy film. Umie też napisać
scenariusz (scenka albo news) z tematu lub linku do artykułu.

Repozytorium jest publiczne. Autor: Mikołaj Makosz.

## Co jest w repozytorium

| Folder | Co |
| --- | --- |
| [`APLIKACJA DO MONTAŻU/`](APLIKACJA%20DO%20MONTA%C5%BBU/) | sama aplikacja: serwer, interfejs (komputer + telefon), style animacji, budowa stylów, scenariusze |
| [`DESKTOP/`](DESKTOP/) | natywna aplikacja macOS (`Montazysta.app`), budowa DMG, aktualizacje z GitHub Releases, instalator narzędzi |
| [`INSTRUCTIONS/`](INSTRUCTIONS/) | skill `rolka-tff`: zasady montażu, style napisów, fonty, skrypty (transkrypcja, budowa rolki, kontrola) |
| `RONALDO 1000/…/plan.json` i inne `plan.json` | gotowe plany montażu, z których aplikacja bierze wzory stylów napisów |

## Aplikacja desktopowa i telefon

- **Montażysta.app / DMG:** pobierz `Montazysta-<wersja>.dmg` z
  [GitHub Releases](https://github.com/mikolajmakosz/montazysta/releases), przeciągnij do
  Aplikacji i uruchom (pierwszy raz: prawy przycisk → Otwórz). To natywne okno na macOS —
  bez Terminala i przeglądarki, z autoaktualizacją. Budowa: [`DESKTOP/README.md`](DESKTOP/README.md).
- **Telefon:** w oknie na komputerze jest sekcja **Telefon** z kodem QR. Telefon otwiera mobilną
  wersję aplikacji: wrzuca klipy z galerii, zaznacza tekst, zleca montaż, poprawki i render,
  ogląda podgląd i gotowy film. Działa w domowej Wi-Fi od razu, a przez internet tunelem
  Cloudflare (szybki tunel albo stały adres z nazwanego tunelu). Architektura, bezpieczeństwo
  i ograniczenia: [`APLIKACJA DO MONTAŻU/TELEFON.md`](APLIKACJA%20DO%20MONTA%C5%BBU/TELEFON.md).
- **Model montażu:** Claude na Twojej subskrypcji claude.ai, dobierany do trudności zadania: Haiku 5.5 do drobiazgów,
  Sonnet 5.6 do średnich zadań, Opus 5.6 do montażu i trudnych poprawek (tabela i przełącznik na DeepSeeka w
  [`APLIKACJA DO MONTAŻU/README.md`](APLIKACJA%20DO%20MONTA%C5%BBU/README.md), sekcja „Bezpieczeństwo i koszty”).
- **Miniaturka z Canvy → prompt:** wrzucasz szkic z Canvy w panelu **Miniaturka (z Canvy → prompt)**, a aplikacja
  czyta szkic i pisze gotowy prompt po angielsku w stylu Twoich promptów do Higgsfielda — kopiujesz jednym
  kliknięciem; „Popraw prompt wg uwag” dopracowuje go bez zmiany układu i treści.

## Dokumentacja

- [Jak używać aplikacji](APLIKACJA%20DO%20MONTA%C5%BBU/README.md): uruchomienie, praca krok po kroku, co gdzie leży, koszty.
- [Instrukcja dla Claude'a](APLIKACJA%20DO%20MONTA%C5%BBU/INSTRUKCJA_DLA_CLAUDE.md): jak Claude zamienia zaznaczenia na montaż.
- [Zasady montażu (skill rolka-tff)](INSTRUCTIONS/SKILL.md), [styl](INSTRUCTIONS/STYL.md), [lekcje z poprawek](INSTRUCTIONS/LEKCJE.md), [nagrywanie](INSTRUCTIONS/NAGRYWANIE.md).
- [Style napisów](INSTRUCTIONS/STYLE/README.md): TFF, Division, Edytorski.
- [Budowa stylów animacji](APLIKACJA%20DO%20MONTA%C5%BBU/budowa_stylu/METODA.md), [wytyczne jakości](APLIKACJA%20DO%20MONTA%C5%BBU/budowa_stylu/WYTYCZNE.md), [krytyk](APLIKACJA%20DO%20MONTA%C5%BBU/budowa_stylu/KRYTYK.md).
- [Zasady stylów animacji](APLIKACJA%20DO%20MONTA%C5%BBU/STYLE%20ANIMACJI/ZASADY.md) i raporty budowy w `presety/<styl>/RAPORT_BUDOWY.md`.
- Przewodniki scenariuszy: [scenka](APLIKACJA%20DO%20MONTA%C5%BBU/scenariusze/PRZEWODNIK_SCENKA.md), [news](APLIKACJA%20DO%20MONTA%C5%BBU/scenariusze/PRZEWODNIK_NEWS.md).

## Instalacja na nowym Macu

Potrzebny jest Mac z Apple Silicon i konto claude.ai z Claude Code.

1. Narzędzia (Homebrew):
   ```bash
   brew install python ffmpeg node gh
   ```
2. Biblioteki Pythona:
   ```bash
   python3 -m pip install opencv-python numpy pillow fonttools matplotlib
   ```
3. Claude Code, zalogowany na swoje konto claude.ai (aplikacja korzysta z subskrypcji, nie z płatnego API):
   ```bash
   npm install -g @anthropic-ai/claude-code
   ```
   Potem uruchom raz `claude` i zaloguj się.
4. Pobierz repozytorium. Folder może się nazywać dowolnie, na przykład `ANIMATIONS`:
   ```bash
   gh repo clone mikolajmakosz/montazysta ANIMATIONS
   ```
5. Podłącz skill montażu do Claude Code (link do folderu `INSTRUCTIONS`):
   ```bash
   mkdir -p ~/.claude/skills && ln -s "$PWD/ANIMATIONS/INSTRUCTIONS" ~/.claude/skills/rolka-tff
   ```
   Skille HyperFrames, z których Claude korzysta przy montażu, instaluje:
   ```bash
   npx --yes hyperframes@0.8.193 skills
   ```
6. Lokalny model transkrypcji (darmowy, działa bez internetu):
   ```bash
   npx --yes hyperframes@0.8.193 models install parakeet
   ```
7. Uruchom: pobierz DMG z GitHub Releases (albo zbuduj `DESKTOP/build.sh`) i uruchom
   `Montazysta.app`. Wersja terminalowa: dwuklik na `APLIKACJA DO MONTAŻU/Montażysta.command` —
   aplikacja otworzy się pod `http://127.0.0.1:8765`.

Aplikacja desktopowa domyślnie zapisuje projekty w `~/Movies/Montażysta/` (wersja terminalowa:
w folderze repozytorium obok `APLIKACJA DO MONTAŻU`). Git ich nie widzi, więc nagrania nie trafiają
na GitHuba. Przy pierwszym uruchomieniu aplikacja desktopowa przenosi ustawienia (listę ostatnich
projektów, model, iMessage) i korpus scenariuszy z `~/.montazysta/app`, jeśli ta wersja była używana.

## Czego nie ma w repozytorium

Celowo zostaje tylko na komputerze Mikołaja:

- **projekty filmów** z nagraniami i renderami (gigabajty);
- **korpus scenariuszy** (`scenariusze/korpus*`) i szkice. To prywatne teksty Mikołaja.
  Bez nich generator scenariuszy nie ma wzorów: wrzuć swoje scenariusze do folderu
  `Social media scripts` obok repozytorium i zbuduj własny `scenariusze/korpus.json`;
- **filmy-wzory innych twórców** (`presety/*/wzor/`, `wzor_*.mp4`, porównania). Gotowe style
  działają bez nich. Potrzebne są tylko do przebudowy stylu od nowa;
- `dane/` (ustawienia i lista ostatnich projektów), stare wersje stylów i rendery testowe;
- folder miniaturek `THUMBNAIL DESIGN` i przykłady `EXAMPLES`.

## Aktualizacje

Każda zmiana w aplikacji trafia od razu do tego repozytorium. Żeby mieć najnowszą wersję:

```bash
git pull
```

Serwer sam uruchamia się od nowa po zmianie `serwer.py`. Zmiany w interfejsie widać po odświeżeniu strony. Karta otwarta przed aktualizacją nic nie zapisze (komunikat „Odśwież stronę”), żeby nie nadpisać nowszych danych starą wersją.
