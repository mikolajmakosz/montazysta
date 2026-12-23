# Montażysta: aplikacja do montażu

Wrzucasz klipy, zaznaczasz tekst, wybierasz typ i styl. Claude montuje na Twojej
subskrypcji claude.ai (Enterprise), bez klucza API i bez dokupowania tokenów.

## Uruchomienie

**Aplikacja desktopowa (zalecane):** pobierz `Montazysta-<wersja>.dmg` z
[GitHub Releases](https://github.com/mikolajmakosz/montazysta/releases), przeciągnij
`Montazysta.app` do Aplikacji i uruchom (pierwszy raz: prawy przycisk → Otwórz). To natywne okno
bez Terminala i przeglądarki; aplikacja sama pilnuje serwera, instaluje brakujące narzędzia
i aktualizuje się z GitHub Releases. Szczegóły, budowanie i podpisywanie:
[`DESKTOP/README.md`](../DESKTOP/README.md).

**Wersja terminalowa:** dwuklik na **`Montażysta.command`**. Otworzy się Terminal (zostaw go
otwartego, bo to jest serwer aplikacji) i przeglądarka z adresem `http://127.0.0.1:8765`.
Za pierwszym razem macOS może zapytać, czy otworzyć plik z internetu: prawy klik →
Otwórz. Wyłączenie: zamknij okno Terminala albo Ctrl+C.

**Telefon:** w oknie aplikacji na ekranie startowym jest sekcja **Telefon** — pokaż kod QR
i zeskanuj go aparatem (ta sama sieć Wi-Fi działa od razu; „Dostęp z internetu” włącza tunel
Cloudflare, a „Stały adres z internetu” — nazwany tunel z własną domeną). Na telefonie
otwiera się mobilna wersja aplikacji (`/m`): wrzucasz klipy z galerii, zaznaczasz tekst,
zlecasz montaż, poprawki i render, oglądasz podgląd i gotowy film. Architektura, bezpieczeństwo
i ograniczenia: [`TELEFON.md`](TELEFON.md).

Po zmianie kodu serwera (`serwer.py`) aplikacja sama uruchamia się od nowa w tym samym
oknie Terminala, gdy nic nie trwa. Zmiany w interfejsie widać po odświeżeniu strony (Cmd+R).

## Jak się pracuje

1. **Nowy projekt:** nazwa, notatka o czym jest film, folder zapisu (domyślnie
   `ANIMATIONS/<NAZWA>`). Tam trafiają klipy, materiały i gotowy film. Wybierz („Wybierz…”)
   folder, w którym już leżą nagrania: projekt powstaje w nim i wszystkie nagrania od razu są na
   liście klipów. Podfolder z nazwą filmu aplikacja zakłada tylko w pustym folderze.
   **Napisy** (lewa kolumna): styl dla całego filmu: 1 · TFF (Anton), 2 · Division (Bebas
   Neue, jak Pajor / Kane vs Lewy), 3 · Edytorski (mieszany, Time for Marketing). Zmiana po
   montażu wchodzi przez „Popraw”.
2. **Klipy:** nagrania z folderu projektu wgrywają się same przy tworzeniu. Później dorzucone
   upuść na listę albo wrzuć do folderu projektu i kliknij „Z folderu”.
   Kolejność = kolejność w filmie (strzałki ↑↓). Każdy klip dostaje lekką kopię do
   podglądu i transkrypcję (Parakeet, lokalnie i za darmo).
   **Wyrównaj głośność klipów** (przełącznik pod listą): każdy klip osobno do −16 LUFS, a potem
   każdy wycięty kawałek dociągnięty do tego poziomu, więc cichy i głośny klip brzmią w filmie tak
   samo. Nawet bardzo cichy klip jest podbijany do pełna, chyba że wyszedłby szum tła. Wyłączony: jedno wzmocnienie dla całego filmu,
   różnice między klipami zostają. Po przełączeniu aplikacja sama robi nowy podgląd.

3. **Zaznaczanie:** zaznacz tekst myszką → wybierz **Ja / Division / B-roll / Wytnij**.
   Niezaznaczony tekst to „Ja + napisy”. Klik w słowo przewija wideo; klik w
   zaznaczony fragment otwiera jego ustawienia po prawej.
   **Scena z kilku linii:** zaznacz naraz dwie, trzy albo więcej linii (także z cięciem pomiędzy
   albo przez dwa klipy) i wybierz typ. To jedna scena: wspólny typ, styl, grafiki i notatka
   (zmiana w jednej części zmienia wszystkie), a Claude robi dla niej jedną animację, która leci
   bez przerwy przez całą scenę. Klik w dowolną część podkreśla całą scenę. „Rozdziel” robi
   z części osobne fragmenty. Zaznaczenie na istniejących fragmentach tego samego typu zachowuje
   ich notatki, styl i grafiki.
   **Materiały z folderu:** zdjęcia i klipy (np. gol z YouTube'a) nie muszą trafiać do
   aplikacji. Wrzuć je do folderu projektu albo folderu nad nim (np. `RONALDO 1000` nad
   `RONALDO 100`) i napisz w notatce fragmentu, co z nimi zrobić („najpierw gol z klipu, potem
   trzy zdjęcia cieszynki”). Claude dostaje spis z podglądami i sam dobiera pliki. Lewa kolumna
   pokazuje, co znalazł („+ Inny folder” dodaje kolejny). Pomija klipy z mową, gotowe filmy
   i inne projekty. Plik JPEG XL / HEIC aplikacja zamienia na PNG. Kopie robi w
   `MONTAZ_HF/assets/materialy` jako klon APFS, więc nie zajmują miejsca, a oryginały zostają
   nietknięte. Notatka wskazująca pliki z folderu wygrywa z „Tylko szukaj”.
4. **Ustawienia fragmentu:** styl animacji (zapisany preset), inspiracje tylko dla tego
   fragmentu (zrzuty ekranu i/lub linki), Twoje grafiki, szukanie grafik
   (tylko moje / moje + szukaj / tylko szukaj), format (PNG bez tła / dowolny) i notatka.
5. **Generuj podgląd:** Claude buduje montaż i renderuje szybki podgląd (30 kl/s).
   Pojawi się w zakładce „Podgląd montażu”. Raport Claude'a jest w panelu „Generowanie”.
6. **Zaktualizuj film** (u góry, po pierwszym podglądzie): gdy oznaczysz nowe fragmenty, zmienisz
   typ, styl animacji albo styl napisów, przycisk podświetla się z liczbą niezastosowanych zmian.
   Klik = Claude wprowadza je do obecnego montażu (jak „Popraw”, ok. 5 min). „Montaż od nowa”
   robi cały film od zera (15–20 min).
   **Popraw:** wpisz uwagi, a Claude poprawi ten sam montaż (pamięta poprzednią rozmowę).
7. **Poprawki cięć bez Claude'a:** po pierwszym podglądzie transkrypcja przełącza się na
   **„Po montażu”** (tekst, który został w filmie, z czasami gotowego filmu). Zaznacz słowa →
   **Wytnij**. W tym widoku możesz też nadać typ (Ja / Division / B-roll) i styl animacji,
   a potem kliknąć „Popraw” (może być bez uwag), bo animacje robi Claude. Cięcie jest od razu, odtwarzacz gra je na żywo z klipów (bez napisów), a podgląd
   z napisami renderuje się w tle (~30–45 s). **↶ Cofnij cięcie** cofa ostatnie. Nie zużywa limitu
   Claude'a. Przy „Popraw” Claude dostaje listę Twoich cięć i ich nie przywraca. Cięcia w miejscu
   animacji B-roll aplikacja odrzuca, bo animację musi dopasować Claude (użyj „Popraw”).
8. **Render finalny:** 1080×1920 / 60 kl/s + automatyczna kontrola. Robi to aplikacja
   sama, bez Claude'a, więc nie zużywa limitu. Film ląduje w folderze projektu.

**Gotowe animacje stylów:** Gazeta, Tablica korkowa + kartki i Instax na tablicy mają w swoim
folderze (`presety/<styl>/szablon.html`) animację zbudowaną i sprawdzoną klatka po klatce z filmem z Pinteresta.
Claude nie wymyśla jej od nowa, tylko wstawia zdjęcia i hasło z fragmentu, więc efekt jest za każdym razem ten sam.

**Style** (przycisk u góry): zestawy inspiracji (zrzuty z Pinteresta, linki do filmów)
+ opis słowami. Wybierasz je potem dla fragmentów Division i B-roll. Linki do wideo
(TikTok, YouTube, Instagram, Pinterest) aplikacja pobiera i robi z nich arkusz 9 klatek,
który Claude ogląda. Gdy link się nie pobierze (np. Pinterest za logowaniem), wrzuć
zrzut ekranu.

**Scenariusz** (przed nagraniem): wpisujesz temat albo link do artykułu i wybierasz scenkę
albo news. Claude pisze na wzór Twoich scenariuszy i zawsze tylko z najnowszych informacji
(reguła 14 w `ZASADY-SCENARIUSZE-MIKOLAJ.md`): dostaje dzisiejszą datę, nic nie bierze z pamięci,
szuka w sieci z bieżącym miesiącem i przy każdym źródle wpisuje datę publikacji. Potem aplikacja
sama sprawdza te daty. Gdy najnowsze źródło ma ponad 14 dni albo dat brak, Claude szuka jeszcze
raz, a jeśli dalej nic nowszego nie ma, w uwagach do scenariusza pojawia się ostrzeżenie ⚠.
Data najnowszego źródła stoi przy „Źródła i fakty”.

**Nauka z poprawek** (reguła 13): każda poprawka uczy. Po każdym „Popraw” Claude w tle porównuje
wersje i Twoje uwagi i wypisuje lekcje na przyszłość. Aplikacja dopisuje je razem z Twoimi słowami
do sekcji „Czego uczę się z poprawek” w `ZASADY-SCENARIUSZE-MIKOLAJ.md`. To samo dzieje się przy
zatwierdzeniu, jeśli zmieniałeś tekst ręcznie. Każdy nowy scenariusz zaczyna się od przeczytania
tego pliku. W oknie scenariusza widać „✓ Poprawka zapisana w zasadach scenariuszy”.

**Napisy TFF** (styl 1): od 4.11.2026 jeden do jednego jak w filmach montażysty: Staatliches, biel +
fiolet `#FE90FF`, ciemny zaokrąglony obrys, bez zieleni (`INSTRUCTIONS/STYL.md`, sekcja „Napisy”).
Projekty z własnym krojem w planie (Division, Bebas Neue) wyglądają jak dawniej.

**Pauzy:** przed każdym renderem podglądu aplikacja sama skraca ciszę dłuższą niż 0,30 s w środku
ujęcia do ~0,07 s (mierzy dźwięk, nie transkrypcję). W logu: „✂ pauza 0,52 s między …”.

**Zerwane połączenie z API** („socket connection was closed”, przeciążenie, błąd 5xx): aplikacja
sama czeka 30 s, 90 s, 180 s i wznawia tę samą rozmowę Claude'a od miejsca przerwania. W logu widać
„⚠ Zerwane połączenie z API…”. Dopiero po trzech nieudanych próbach zadanie kończy się błędem.

## Miniaturka z Canvy → prompt (dla Higgsfielda)

W panelu **Miniaturka (z Canvy → prompt)** wrzucasz szkic zrobiony w Canvie (PNG/JPG) i klikasz **Zrób prompt**.
Aplikacja robi to, co wcześniej Claude przed wrzuceniem do Higgsfielda:

1. model wizyjny (`google/gemini-3.1-flash-lite` przez OpenRouter) czyta szkic — napisy z polskimi znakami,
   kolory, postać, herb, wstążkę, tło — i pisze **gotowy prompt po angielsku** w Twoim stylu
   (według `miniaturki_ai/INSTRUKCJA_PROMPTU.md`, z Twoim promptem „JAKI CHCESZ ZAWÓD” jako wzorem),
2. prompt pokazuje się w polu **Prompt dla Higgsfielda** z przyciskiem **Kopiuj prompt** — kopiujesz go i wklejasz
   do Higgsfielda / Nano Banana Pro razem ze swoimi referencjami („JAKI KRAJ”, Curaçao, Japonia, ulubione),
3. **Popraw prompt wg uwag**: wpisz w „Uwagi do promptu” np. „mocniej podkreśl usunięcie mikrofonu, dodaj opis herbu”
   i kliknij **Popraw prompt wg uwag** — model dostaje Twój szkic, poprzedni prompt i uwagi, i zwraca poprawioną wersję.

Prompt zapisuje się w `.montaz/miniaturka_ai/prompt.txt` i `prompt_wynik.json`. Koszt: ok. **$0,002–0,003 za prompt**
(kredyt OpenRouter). Model piszący prompt można zmienić w `dane/ustawienia.json`: `"miniaturka_ai_model_prompt"`.
Bezpośrednie generowanie obrazu (Nano Banana Pro, `miniaturka_ai.py` → `zrob`, ok. $0,14 za miniaturkę 2K) zostaje
w kodzie jako opcja dla później, ale panel w aplikacji służy teraz do pisania promptu. Stara miniaturka
(składacz lokalny bez AI) została w zwijanym **Stara miniaturka (składacz bez AI)**.

## Co gdzie leży

| Ścieżka | Co |
| --- | --- |
| `serwer.py` | serwer aplikacji (Python, bez dodatkowych bibliotek) |
| `telefon.py` | dostęp z telefonu: parowanie QR, tokeny urządzeń, tunel Cloudflare (`TELEFON.md`) |
| `miniaturka_ai.py` + `miniaturki_ai/` | miniaturka z Canvy przez AI (OpenRouter/Nano Banana Pro): instrukcja promptu, referencje stylu, referencje zdjęć |
| `web/` | interfejs na komputer (`index.html`, `app.js`, `style.css`) i na telefon (`m.html`, `m.js`, `m.css`, `manifest.webmanifest`, `qrcode.js`) |
| `../DESKTOP/` | natywna aplikacja macOS (`Montazysta.app`), budowa DMG, aktualizacje, instalator narzędzi |
| `INSTRUKCJA_DLA_CLAUDE.md` | jak Claude zamienia Twoje zaznaczenia na montaż. Popraw ją, gdy chcesz zmienić jego zachowanie |
| `presety/` | Twoje style animacji |
| `dane/ustawienia.json` | ostatnie projekty, model Claude'a |
| `<projekt>/.montaz/` | projekt: zaznaczenia, kopie do podglądu, transkrypcje, zlecenie, logi Claude'a, raport |
| `<projekt>/MONTAZ_HF/` | projekt HyperFrames zbudowany przez Claude'a (`plan.json`) |

## Bezpieczeństwo i koszty

- Montaż w tle prowadzi Claude Code (`claude -p`) **na Twojej subskrypcji claude.ai**. Aplikacja usuwa klucze API
  ze środowiska, więc nic nie idzie z płatnego API. Gdy Claude Code jest wylogowany: `claude auth login` w Terminalu.
- Model dobiera się sam do trudności zadania (`"model": "auto"`):

  | Model | Zadania |
  | --- | --- |
  | Haiku 5.5 | ocena trudności poprawek, drobne poprawki, pierwsza próba naprawy napisów, lekcje z feedbacku |
  | Sonnet 5.6 | średnie poprawki, miniaturka, szukanie filmu-wzoru, pierwsza próba naprawy zdjęć i mediów |
  | Opus 5.6 | pierwszy montaż, trudne poprawki, style, scenariusze, naprawy, które tańszemu modelowi nie wyszły |

  Przy niejasnej ocenie wybierany jest Opus. Tańszy model nie wznawia bardzo długiej rozmowy (ponad 150 tys.
  tokenów), tylko zaczyna nową od plików projektu. Tabela modeli: `MODELE` w `serwer.py`. Zawsze jeden model:
  `"model": "claude-opus-5-6"` w `dane/ustawienia.json`.
- Powrót do DeepSeeka (płatny kredyt OpenRouter): `"silnik": "openrouter"` w `dane/ustawienia.json`, klucz w
  `"openrouter_klucz"`, model w `"openrouter_model"`. Rozmowy zaczętej na jednym silniku drugi nie wznawia.
- Silnik w tle ma tylko listę poleceń potrzebnych do montażu (`python3`, `ffmpeg`,
  `ffprobe`, `npx hyperframes`, `curl`, `mkdir`, `ls`, `cp`, czytanie i zapis plików,
  wyszukiwarka). Innych poleceń nie wykona. Lista: `UPRAWNIENIA` w `serwer.py`.
- W logu zadania przy każdym przebiegu widać model (`— Model: Sonnet 5.6 (zadanie średnie)`) i tokeny (`— tokeny: wejście …, wyjście …`).
