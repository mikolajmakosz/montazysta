---
name: rolka-tff
description: Montaż rolek 9:16 w stylu Time for Football / Time for Business — z surowego nagrania (wideo albo sama ścieżka dźwiękowa) do gotowego MP4 z napisami słowo po słowie, przebitkami zdjęć i cięciami jak w przykładach z ANIMATIONS/EXAMPLES. Użyj zawsze, gdy użytkownik wrzuca nagranie do zmontowania na rolkę, reels, TikTok lub shorts, prosi o napisy w stylu przykładów albo o montaż według wypowiedzi. Wyzwalacze: zmontuj rolkę, zrób film z tego nagrania, rolka jak w przykładach, napisy jak zawsze, montaż do folderu.
---

# Rolka TFF — workflow montażu

Zamienia surowe nagranie w rolkę 1080×1920 / 60 kl/s, która wygląda jak
przykłady z `ANIMATIONS/EXAMPLES`. Każda wartość stylu jest **zmierzona** na
przykładach (nie dobrana na oko) i trzymana w `styl.json`. Montaż opisuje się
w `plan.json`, a projekt HyperFrames generuje skrypt — nie pisze się go ręcznie.

| Plik | Do czego |
| --- | --- |
| `styl.json` | krój, kolory, poświata, pozycje, czasy animacji — jedno źródło prawdy |
| `STYL.md` | skąd każda liczba w `styl.json` (przykład, sekunda, metoda pomiaru) |
| `LEKCJE.md` | błędy, które już się zdarzyły, i jak ich nie powtórzyć — **czytaj przed każdym montażem** |
| `NAGRYWANIE.md` | jak nagrywać, żeby montaż mógł wyglądać jak przykłady |
| `scripts/mapa_mowy.py` | dokładne czasy słów i fragmentów mowy |
| `scripts/zbuduj_rolke.py` | `plan.json` → projekt HyperFrames → render |
| `scripts/kontrola.py` | kontrola gotowego pliku: format, dźwięk, zgodność napisów z głosem |
| `scripts/edytorski.py` | napisy edytorskie (mieszana typografia) i animacja obserwowania z plusem → tik |
| `scripts/sdr_apple.swift` | HDR z iPhone'a → SDR mapowaniem Apple, 60 kl/s (kolor jak w telefonie) |
| `szablony/plan_edytorski_przyklad.json` | kompletny plan z rolki CLAUDE W 4 KROKACH (styl edytorski, dwa nagrania, przebitka, dźwięki) |
| `szablony/przebitka_przyklad.html` | przebitka (B-roll) z tej rolki — wzór kompozycji z czasami `{{t:…}}` |
| `szablony/porownania_przyklad.html` | nakładka na cały film: porównania „A vs B” z procentami i podświetleniem + karta subskrypcji (ZŁOTA PIŁKA) |
| `szablony/plan_przyklad.json` | kompletny plan z rolki PIETUSZEWSKI do skopiowania |
| `fonts/` | krój napisów |

Ścieżki (skill jest dowiązaniem do `ANIMATIONS/INSTRUCTIONS`, więc to ten sam folder):

```bash
S="$HOME/.claude/skills/rolka-tff"                                         # skrypty, styl, fonty
A="/Users/mikolajmakosz/Desktop/CLAUDE/BRAND IDENTITY/MATERIAŁY BRAND IDENTITY /ANIMATIONS"   # rolki i przykłady
```

Uwaga na spację na końcu „MATERIAŁY BRAND IDENTITY " — jest częścią nazwy folderu.

Wymagania: ffmpeg, Node 22+, Python 3 z Pillow i numpy, HyperFrames
(`npx hyperframes`), model Parakeet (`npx hyperframes models install parakeet`).

---

## 0. Przyjęcie materiałów

Użytkownik wrzuca folder rolki do `$A/<NAZWA>/`:

```
<NAZWA>/
  nagranie.MOV          surówka (albo plik audio — patrz krok 0b)
  MATERIAŁY/            zdjęcia do przebitek
  SFX/                  (opcjonalnie) efekty dźwiękowe
  MUZYKA/               (opcjonalnie) podkład
```

Zanim cokolwiek zrobisz:

1. `ffprobe` każdego nagrania — **sprawdź `rotation`** w side data. Telefon
   zapisuje pion jako 1920×1080 z `rotation=-90`; ffmpeg obraca sam przy
   dekodowaniu. Nie dodawaj `transpose` (patrz LEKCJE §1).
2. Obejrzyj zdjęcia (rozdzielczość, orientacja, kto na nich jest).
3. Zadaj pytania o wszystko, czego materiał nie rozstrzyga: który take jest
   docelowy, czy coś pominąć, gdzie użyć zdjęć, czy jest karta końcowa.
   Pytaj wszystkim naraz, nie po jednym.

### 0b. Sama ścieżka dźwiękowa

Gdy jest tylko audio: kroki 1–4 jak niżej, ale obraz trzeba zbudować.
Domyślnie: zdjęcia z `MATERIAŁY/` pełnoekranowo z powolnym zbliżeniem,
zmiana co 1,6–2,3 s, napisy w tym samym miejscu i stylu. **Zapytaj** przed
budową, bo to układ nieobecny w przykładach.

## 1. Mapa mowy

Najpierw szkielet projektu — `hyperframes init` wymaga **pustego** katalogu:

```bash
cd "$A/<NAZWA>" && npx hyperframes init MONTAZ_HF && cd MONTAZ_HF
```

```bash
python3 "$S/scripts/mapa_mowy.py" <nagranie> --wynik mapa_mowy.json --wykres mapa_mowy.png
```

Daje fragmenty mowy (z obwiedni głośności co 10 ms) i słowa z czasami
(tekst z Parakeeta, czasy poprawione tam, gdzie Parakeet się myli).
**Obejrzyj `mapa_mowy.png`** — fioletowe kreski to starty słów na tle
obwiedni. Słowo powinno startować tam, gdzie obwiednia rośnie po dołku.

Typowe poprawki ręczne (sprawdź na obwiedni co 20 ms):
- Parakeet scala imię z nazwiskiem w jedno słowo („Oskaruszepski") — rozdziel
  i znajdź start nazwiska po zwarciu przed spółgłoską zwartą (p/t/k/b/d/g).
- Słowo po długiej sylabie bywa 0,1–0,2 s za późno — szukaj wzrostu obwiedni.
- Liczby Parakeet zapisuje cyframi — tak zostaw, przykłady też mają cyfry.

## 2. Wybór treści

Przeczytaj transkrypcję i znajdź:
- **dubel i przejęzyczenia**: „usuń to", „jeszcze raz", powtórzone zdanie,
  urwane zdanie. Właściwy jest **zawsze ostatni** take (nagrany najpóźniej), także gdy powtórka
  jest w innym pliku albo kilka klipów dalej. Wcześniejsze wersje wypadają w całości.
- **hook**: pierwsze mocne zdanie z nazwiskiem / liczbą / zaskoczeniem.
- **CTA**: „napisz…", „daj znać…" na końcu.

Gdy wybór nie jest oczywisty — zapytaj, pokazując tabelę: czas, treść, ocena.

## 3. Cięcia

**Percepcja przed cięciem (1.12.2026, twarda zasada).** Nie decyduj o cięciu ani o b-rollu z samego tekstu
transkrypcji: Whisper dobrze rozpoznaje SŁOWA, ale ich CZASY mijają się z dźwiękiem o 50–500 ms i gubi
„eee”/powtórzenia (dokleja je do słów). Narzędzia (`scripts/percepcja/`, opis w `README.md` tam):
- `wyrownaj_slowa.py` (venv `~/.cache/montazysta-percepcja/venv/bin/python`) — kładzie tekst na dźwięk modelem
  akustycznym; `--sprawdz` wypisuje DŹWIĘK SPOZA TEKSTU (eee, powtórzenie, strzęp, oddech). Każdy kandydat na
  cięcie: wyrównaj, a sklejkę przepuść przez `--sprawdz` i Whisper — oba muszą dać czyste zdanie.
- `dzwiek.py` — pauzy, oddechy, bezpieczne punkty cięcia (60 ms za końcem słowa / 50 ms przed początkiem),
  przeciągnięte samogłoski, dynamika słów.
- `obraz.py` — ujęcia b-rolla z etykietami (akcja / wywiad / pusty / nieostre), ruch, kadr 9:16 na akcję,
  arkusz klatek (`--arkusz`, obejrzyj go). Do b-rolla bierz tylko „akcja” zgodną z treścią zdania.
- Po podglądzie: `APLIKACJA DO MONTAŻU/odsluch_ciec.py <projekt>` — każdy punkt z PROBLEMY poprawiasz.
- Gdy dwa kawałki ciągłej mowy trzeba skleić bez pauzy („jeżeli | nie macie”), zrób jeden plik w
  `MATERIAŁY/` z `acrossfade` 20–40 ms (dwa segmenty = dwa wyciszenia 12 ms = słyszalny dołek).

- Granice segmentu = granice fragmentu mowy z mapy: wejście 0,06 s przed
  startem, wyjście 0,08 s po końcu. **Nigdy nie tnij wewnątrz fragmentu.**
- Pauzy między zdaniami dłuższe niż ~0,35 s wycinaj (twarde cięcie) —
  przykłady nie mają martwych momentów.
- Pierwszy kadr filmu = pierwsza sylaba. Żadnej ciszy na starcie.

## 4. Frazy i kolory

Fraza to kawałek wypowiedzi, który stoi na ekranie naraz:
- 1–2 linie, do ~18 znaków w linii, łamanie na przecinku lub pauzie;
- fraza stoi od swojego pierwszego słowa do pierwszego słowa następnej frazy
  (także przez cięcie — tak jest w przykładach);
- każde słowo pojawia się na swoim starcie, w docelowym miejscu.

Kolory (zasada potwierdzona przez użytkownika):
- **fiolet** `#FE90FF` (klasa `lawenda`): jedno słowo-klucz frazy (czasem dwa albo żadne), nazwiska,
  kluby, CTA, **także liczby** („249 ZŁOTYCH");
- **zieleni w napisach TFF nie ma** (Mikołaj 4.11: zielony to zupełnie inny napis); klasa `zielony`
  i tak wychodzi fioletowa;
- reszta biała. Wygląd 1:1 jak u montażysty: `STYL.md` → „Napisy", klatki `STYLE/TFF/wzor_*.jpg`.

## 4b. Style — zapytaj, który (spis: `STYLE/README.md`)

| Styl | Kiedy | W planie |
| --- | --- | --- |
| **TFF** (domyślny) | jak u montażysty Mikołaja: Staatliches, biel + fiolet, ciemny obrys, słowo po słowie na klatce | `"frazy"`, bez `styl.font`/`styl.napis` |
| **edytorski** | gdy użytkownik da inne inspiracje typografii; baza: inspiracja 4 z CLAUDE W 4 KROKACH | `"frazy_edytorskie"` |
| **Division** | podzielony ekran: u góry animowane wycinki na papierze, na dole nagranie, jedno białe słowo (Bebas Neue) na szwie | `"styl": {"uklad": "division"}` + `"frazy"` + przebitka `gora.html` z `"z": 2` — opis: `STYLE/DIVISION/STYL.md` |

Styl edytorski (`styl.json → edytorski`, opis w `STYL.md`):
- fraza = mała kompozycja: drobne słowa (`m`, `s`) wokół **jednego ogromnego
  słowa-klucza**; klucz zmienia krój fraza po frazie, żeby całość była
  „zmienna estetycznie": `k` Helvetica Medium, `kk` Garamond kursywa,
  `ki` Helvetica pochyła, `kp` Pinyon (pisany, oszczędnie);
- małe litery, akronimy wersalikami (MCP, AI);
- tytuł kroku: pigułka `p` („krok 1 / 4") + klucz;
- napisy w **pustym pasie kadru** (jasna ściana nad głową → ciemny tekst;
  ciemna koszulka → `"kolor": "jasny"`); **nigdy na twarzy**;
- zdjęcia wtedy na klatce piersiowej: `styl.zdjecie.srodek_y_px`;
- po każdej zmianie podgląd fraz — litery sąsiednich linii nie mogą się
  stykać (ogonki p/g/y, wydłużenia l/d, linia sufitu za tekstem). Poprawiaj
  `dy` linii; zmiana o < 15 px jest prawie niewidoczna.

### Animacja obserwowania (plus → tik)

`"obserwuj"` w planie: awatar z grafiki profilu kanału, zawsze z `marka/` (`awatar_tff.jpg` albo
`awatar_tfm.png`, pole `kanal`: „tff” / „tfm”; generator bierze ten plik bez względu na `awatar`; nigdy
kadr z nagrania), okrąg wycinany sam,
czerwona odznaka TikToka `#FE2C55` z plusem, na `klik` plus obraca się i znika,
odznaka bieleje, rysuje się czerwony tik. Wejście jak zdjęcia (zoom z
rozmyciem). Ustaw `od` na słowo z nazwą profilu, `klik` na „profil" /
„obserwuj".

### Kilka nagrań w jednej rolce

Segment może mieć `"zrodlo"` i `"przesuniecie"`: czasy drugiego nagrania
zapisuj w planie z dodanym przesunięciem (np. +1000), żeby nie myliły się z
pierwszym. Generator odejmie je przy cięciu.

## 4c. Kolor nagrania = „filtr" użytkownika

**Nie zmieniaj go.** Nagrania z iPhone'a są w HDR; generator sam wykrywa
HLG i tnie przez `sdr_apple` (mapowanie Apple, 60 kl/s). Nigdy nie
renderuj HDR przez samo `--sdr` w Chrome — wychodzi wyprany, szary obraz
(LEKCJE §15). Nie rozjaśniaj, nie desaturuj, nie dodawaj „klimatu" z
inspiracji — chyba że użytkownik wprost o to poprosi.

Gdy poprosi (ZŁOTA PIŁKA LEWY EWA: „bardziej studyjny filtr, jestem wyblakły i
przyciemniony”), ustaw `"styl": {"korekta_obrazu": "<filtr ffmpeg>"}`. Generator dokłada go
przy cięciu segmentów, więc wytnij bez `--bez-ciecia`. Sprawdzony „studyjny”:
`curves=all='0/0 0.13/0.04 0.42/0.56 0.78/0.95 1/1',eq=saturation=1.1`.
Przed wyborem zmierz twarz i ścianę (średnia jasność) i pokaż porównanie przed/po.
Nasycenie 1,18 z ociepleniem dawało za czerwoną skórę.
**Ten „studyjny" filtr użytkownik ostatecznie odrzucił** („ten filtr jest zły, daj taki,
jaki był stary"). Nie stosuj go domyślnie. Przy prośbie o „studyjny filtr" najpierw pokaż
porównanie przed/po na jednej klatce i poczekaj na decyzję, zanim wyrenderujesz cały film.

## 5. Zdjęcia

- Wchodzą na słowie, które je przywołuje (nazwisko, „ten zawodnik").
- Stoją do następnego cięcia, następnego zdjęcia albo końca myśli; ~2–3 s.
- Wyśrodkowane w poziomie, **na klatce piersiowej, pod brodą**. Nie mogą
  zasłaniać ust — sprawdź na podglądzie każde zdjęcie. Przy bliskim kadrze
  (selfie) zmniejsz je i obniż napis w `plan.json → styl` (LEKCJE §6).
- Wygląd i wejście bierz ze `styl.json` — nie dodawaj ramek, flag, obrotów.
- Styl edytorski ma własny ruch (`styl.json → edytorski.zdjecie`), o który
  prosił użytkownik. Grafika ma się „powoli powiększać na wejściu i
  zmniejszać na wyjściu":
  - wejście 0,55 s ze skali 0,55 i z przezroczystości;
  - lekki dryf +4% przez cały czas na ekranie;
  - wyjście 0,32 s do skali 0,6 z wygaszeniem, kończy się dokładnie na `do`.
  
  Styl TFF zostaje przy zmierzonym, szybkim wejściu i twardym wyjściu.

## 5b. Przebitka (B-roll) zamiast twarzy

Gdy ujęcie jest słabe (trzęsąca się kamera, zła mina), a mowa ma lecieć
dalej, zakryj je pełnoekranową animacją:

- `"przebitki": [{"od", "do", "html"}]`, czasy w czasie nagrania. Przebitka
  leży nad wszystkim (z-index 4), a dźwięk nagrania gra pod nią.
- Plik HTML to szablon kompozycji. Czasy pisz jako `{{t:30.48}}` (czas
  nagrania), a generator zamieni je na czas od startu przebitki. `{{id}}`
  to id kompozycji. Wzór: `szablony/przebitka_przyklad.html`.
- Słowa wypowiadane pod przebitką są **w samej przebitce**. Usuń ich frazę
  z napisów. Poprzedniej frazie daj `"do"` na start przebitki, inaczej
  mignie po cięciu.
- Styl z inspiracji użytkownika (pin „Motion inspiration – Frames"):
  - krótkie sceny po ~1 s z twardym cięciem;
  - jasna scena: kremowe tło, siatka, obiekt, drobny detal (kod kreskowy);
  - ciemna scena: czarne tło, świecące słowo w akcencie;
  - małe ciemne słowa plus jedno duże w akcencie.

## 5c. Efekty dźwiękowe

Użytkownik chce:
- **riser na początku**, którego spadek wypada na pierwszym mocnym momencie
  obrazu (np. wejście przebitki);
- **piknięcie przy każdym kroku** (pigułka „krok n / 4”), za każdym razem
  wyżej: +0 / +2 / +4 / +7 półtonów.

Jak to zrobić:
- Pliki bierz z biblioteki HyperFrames
  (`~/.claude/skills/media-use/audio/assets/sfx/`: `riser.mp3`, `ping.mp3`,
  `pop.mp3`…). Przycinaj ffmpegiem do `<rolka>/MONTAZ_HF/sfx/`.
- Uwaga, `riser.mp3` narasta do ~3 s, a **spadek ma w 4,16 s** — opis w
  manifeście („szczyt na końcu 10 s") się nie zgadza. `ping.mp3` ma 0,31 s
  ciszy na początku, więc ją wytnij.
- W planie: `"dzwieki": [{"plik", "od", "przesuniecie_s", "glosnosc"}]`.
  `od` to czas nagrania, a dźwięk ma startować razem z obrazem albo klatkę
  po nim.
- Poziomy z tej rolki: riser 0,12, ping 1,5. Mowa zostaje na −16 LUFS.
- `"wyrownaj_klipy": true` w planie: każde nagranie źródłowe dostaje własne wzmocnienie do `glosnosc_lufs` (granicą jest szum tła, nie liczba dB), a potem każdy segment jest dociągany do celu o najwyżej ±6 dB (cichy i głośny klip brzmią tak samo, LEKCJE §70). Bez tego jedno wzmocnienie dla całości. W aplikacji ustawia to przełącznik „Wyrównaj głośność klipów”, więc nie zmieniaj tego klucza sam.
  Sprawdź obwiednię gotowego pliku w miejscach efektów.

## 6. Kadry (rytm cięć)

Jedno ciągłe ujęcie tniemy rytmem jak w przykładach: zmiana kadru co
**1,6–2,3 s**, na granicy frazy, twardo (bez przejścia). Skale 1,0 / 1,06–1,14.
Gdy na ekranie jest zdjęcie, a kadr jest bliski — trzymaj 1,0, żeby twarz
była jak najwyżej.

## 7. Budowa, kontrola, render

```bash
cp "$S/szablony/plan_przyklad.json" plan.json      # styl TFF; edytorski: plan_edytorski_przyklad.json
python3 "$S/scripts/zbuduj_rolke.py" plan.json                          # projekt
npx hyperframes snapshot --at <czasy kluczowych momentów>               # podgląd
python3 "$S/scripts/zbuduj_rolke.py" plan.json --bez-ciecia --render
python3 "$S/scripts/kontrola.py" plan.json                               # lista niżej, automatycznie
```

`kontrola.py` sprawdza punkty poniżej na gotowym pliku i kończy się błędem,
jeśli któryś nie przechodzi. Arkusz klatek (`out/kontrola_klatki.jpg`)
**obejrzyj** — skrypt nie oceni, czy zdjęcie zasłania usta.

Lista kontrolna:
- [ ] `ffprobe`: 1080×1920, 60 kl/s, długość zgodna z planem, jest audio,
      **SDR** (`color_transfer` ≠ `arib-std-b67`, kodek h264 jak w przykładach)
- [ ] `npx hyperframes audio <plik>`: −14 do −18 LUFS, szczyt ≤ −1 dBTP
- [ ] klatki z **gotowego MP4** (nie z podglądu): każda fraza osobno, słowa
      dochodzą po kolei, zdjęcia nie zasłaniają ust, obraz w pionie
- [ ] start każdego słowa w gotowym pliku zgadza się z dźwiękiem (±0,08 s)
- [ ] pierwszy kadr to mowa, nie cisza
- [ ] każdy segment: głos (> −45 dB) najpóźniej 0,1 s po `od` (LEKCJE §21)
- [ ] transkrypcja gotowego MP4 zgadza się z napisami słowo w słowo (LEKCJE §20)

## 8. Oddanie

Gotowy plik do folderu rolki (`<NAZWA>/<NAZWA>_9x16.mp4`). W raporcie dla
użytkownika napisz uczciwie, co zmierzone, a czego nie sprawdzono
(dźwięku nie da się odsłuchać — tylko zmierzyć).

Po każdej rolce: jeśli coś poszło inaczej niż w tym pliku — dopisz to do
`LEKCJE.md` albo popraw ten plik. Ten folder ma się uczyć z każdej rolki.
