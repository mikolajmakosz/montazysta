# Styl Apple: charakter (5.11.2026)

Mikołaj: „Apple bardzo mi się podoba, że wszystko jest tak bardzo płynne… zaokrąglone rogi zawsze na
zdjęciach… wszystko jest bardzo smooth”. Nie chodzi o czcionkę Apple, tylko o **ruch, kształty, wygląd
i klimat**.

Inspiracje:
- dribbble.com/search/apple-animation (obejrzane klatka po klatce 5.11):
  - powiadomienie zwijające się w ikonę;
  - dymki iMessage;
  - licznik z poświatą;
  - intro z kolorową poświatą;
  - karuzela Vision Pro;
  - Liquid Glass.
- youtube.com/shorts/UEO8euMleTk: karta z głową, karta z wykresem, kafle, przelot kamery (zmierzone
  klatka po klatce).

Wszystko poniżej jest już w bibliotece `apple.js` (wstawianej znacznikiem `{{apple}}`) i w pięciu
przykładach w `przyklady/`. **Grafiki buduj z biblioteki, nie od zera.**

## 0. BEZ TEKSTU (najważniejsza zasada, Mikołaj 5.11.2026)

**Jedyny tekst w filmie to napisy Mikołaja (captions).** W grafice nie ma:
- słów, tytułów, etykiet, podpisów;
- liczb, dat, cen;
- treści powiadomień, nazw aplikacji, przycisków ze słowem.

Znaczenie niosą:
- **kształty i ikony** (SVG: ptaszek, strzałka, serce, oko, tarcza, błyskawica, osoba);
- **zdjęcia** na kartach;
- **wykresy i słupki**, liczba kropek (•, ••, •••) jako numer kroku;
- **belki-szkielety** `a-belka`: szare zaokrąglone paski w miejscu linijek tekstu, jak w iOS, zanim
  wczyta się treść.

Generator sprawdza każdą przebitkę Apple i **zatrzymuje budowę**, gdy znajdzie w niej tekst.

Wyjątki:
- napis na zdjęciu lub zrzucie ekranu, który Mikołaj sam przypiął: to jego obraz, nie dokładamy nic;
- **napis, o który Mikołaj wprost prosi** w opisie, notatce albo feedbacku (6.11: „nad tym wideo był napis
  Sonet 4.5”, „żeby wjeżdżały te nazwy jedna po drugiej”). Taki napis MA być, prośba jest ważniejsza niż
  ta zasada. Wstaw go `Apple.napis("Sonnet 4.5", x, y)` (Helvetica Neue 600, 64 px, ciemny; generator
  wypisuje go w logu) i napisz w raporcie, z której prośby jest.

## 1. Klimat w jednym zdaniu

Spokojnie, czysto, fizycznie: jasne tło, białe karty z miękkim cieniem, duże „jabłkowe” rogi. Wszystko
wpływa z lekkiego rozmycia na sprężynie i nic nigdy nie stoi martwo ani nie skacze.

## 2. Kształty

- **Rogi jak Apple, czyli superelipsa (squircle), nie wycinek koła:** `border-radius` + `corner-shape:
  superellipse(1.6)` (klasy `a-karta`, `a-szklo`, `a-ikona` mają to same).
- **Promienie:**
  - duże karty 56–64 px;
  - kafle i zdjęcia 44–64 px;
  - ikony 30% boku;
  - pastylki i belki pełne (`a-pastylka`, `a-belka`).
- **Rogi koncentryczne:** element w karcie ma promień = promień karty − odstęp od jej krawędzi (telefon:
  obudowa 96, ekran 84 przy 14 px ramki). Nigdy duży róg w małym albo odwrotnie.
- **Zdjęcia zawsze na karcie z rogami** (`Apple.zdjecie`), kadr na twarz (`ognisko`), nigdy goły
  prostokąt.
- **Odstępy równe i hojne:** 24–32 px między kartami, 30–48 px wewnątrz karty.
- **Ikony:** cienka, zaokrąglona kreska (2–2,6 px na 24) albo pełny kształt. Biała na kolorowym kafelku
  z gradientem (np. `#ff8a5c→#ff3b30`, `#5ac8fa→#0071e3`, `#ffd60a→#ff9500`) albo ciemna `#1d1d1f` na
  jasnym `#f2f2f4`.

## 3. Kolory i światło

- Tło `#f8f8f6` (jasne, lekko ciepłe; to samo co w układzie „karta”). Karty białe. Wariant ciemny: karta
  `#1d1d1f` (belki w niej same robią się jasne).
- Akcenty systemowe: niebieski `#0071e3`, zielony `#34c759`, czerwony `#ff3b30`, pomarańczowy
  `#ff9500`. **Najwyżej jeden akcent na scenę** (plus zielony ptaszek „sukcesu”).
- Cienie warstwowe i miękkie (`--a-cien`: 2 + 24 + 60 px rozmycia, 4–9% czerni). Nigdy twardy czarny cień.
- **Szkło** (`a-szklo`: rozmycie tła 28 px, nasycenie 180%, jasna krawędź u góry) tylko na kolorowym tle
  albo zdjęciu. Na gładkim jasnym tle wygląda jak zwykła biała karta, więc wtedy `a-karta`.
- Pełny kadr (B-roll): tło + 2–3 duże, mocno rozmyte kolorowe plamy, które powoli dryfują (`plansza.html`).

## 4. Ruch (najważniejsze po braku tekstu)

| Co | Jak | Funkcja |
| --- | --- | --- |
| Sprężyny | `gladka` (0,55 s, bez odbicia): duże ruchy, kamera, karuzela; `zwinna` (0,5 s, lekkie odbicie): wejścia; `sprezysta` (0,55 s, wyraźne odbicie): ikony, ptaszki | `Apple.sprezyna` |
| Wejście | z rozmycia 14 px do ostrości, 60 px z dołu, skala 0,96→1 na sprężynie, krycie w 0,32 s | `Apple.wejscie` |
| Kilka elementów | po kolei, co 0,07 s (wiersze w karcie co ~0,3 s) | `Apple.kolejno` |
| Wyjście | 0,3 s, rozmycie + skala 0,94, przyspieszając | `Apple.wyjscie` |
| Wykres | linia się rysuje, pole pod nią się pojawia | `Apple.linia` |
| Słupki | rosną od dołu po kolei na sprężynie | `Apple.rosnij` |
| Kamera | przelot 0,75–0,8 s: szybki start, rozmycie ruchu w środku lotu, długie miękkie hamowanie (zmierzone we wzorze) | `Apple.kamera` |
| Głębia | to, na co patrzymy, ostre; reszta rozmyta 6–8 px i przygaszona | `Apple.glebia` |
| Zmiana kształtu | zamiast cięcia: pastylka → kwadrat → karta, wyspa → powiadomienie (Dynamic Island) | `Apple.morf` |
| Przycisk | wciśnięcie 0,94 i powrót na sprężystej | `Apple.wcisniecie` |
| Życie | cała scena powoli dryfuje (skala 1→1,03 przez całą przebitkę), więc nic nie stoi martwo | `Apple.dryf` |
| Kilka zdjęć | karuzela 3D (cover flow) na gładkiej sprężynie albo wachlarz | `Apple.karuzela` |

Zakazane:
- jakikolwiek tekst (§0);
- twarde pojawienie się bez rozmycia;
- ruch liniowy (poza dryfem);
- odbijanie jak piłka;
- obroty 360°;
- trzęsienie;
- neon, grube obrysy, ostre rogi;
- czerwone markery i lassa;
- tęczowe gradienty i więcej niż jeden akcent.

## 5. Układ ekranu

- **Mikołaj mówi** (typ `ja` albo `division` ze stylem Apple): układ **„karta z głową”**
  (`"uklad": "karta"`). Mikołaj jest w karcie z jabłkowymi rogami, głowa wystaje nad kartę, a napisy
  stoją nad głową (~680 px, **czarne, bez cienia**, generator robi to sam). Grafika to przebitka `"z": 2`
  z **przezroczystym** tłem (bez `a-tlo`), a treść tylko w pasie **y 40–560**, żeby nie weszła na napis
  ani głowę. (5.11 wieczór cały układ poszedł 280 px w górę: twarz na y 1250, bo opis posta na TikToku
  i Instagramie zasłaniał Mikołajowi twarz.)
- **Grafika WYPEŁNIA pas** (Mikołaj 5.11: „te ikony bardzo często są za małe. Zobacz, ile jest białej
  przestrzeni nad moją głową. Tak być nie może”):
  - 1–2 ikony: 300–320 px każda; 3 ikony: 240 px; siatka: 150 px (6 w rzędzie);
  - zdjęcie lub zrzut: 400–960 px szerokości, 300–400 px wysokości;
  - nic ważnego poniżej 120 px (wyjątek: plakietka na rogu innego elementu);
  - pas nie stoi pusty dłużej niż ~1 s, gdy Mikołaj mówi o czymś, co da się pokazać.
- **B-roll** (bez Mikołaja): pełny kadr z `a-tlo` i plamami (`plansza.html`). Treść kończy się nad
  napisami (do ~1200 px). Napisy na jasnej planszy też czarne: fraza w planie zaczyna się od
  `{"kolor": "#000000"}`.

## 6. Z opisu Mikołaja na komponenty

| Mikołaj mówi / opisuje | Zbuduj z (bez słów!) |
| --- | --- |
| „powiadomienie”, „udało się”, „konto utworzone”, „wysłane” | pastylka: ikona aplikacji + belki + zielony ptaszek, spada z góry (`statystyka.html`) |
| wzrost, wynik, statystyka, „X wyświetleń”, zasięg | karta: ikona, belki, rosnące słupki, rysujący się wykres, zielona strzałka w górę (`statystyka.html`); spadek: czerwona strzałka w dół, wykres w dół |
| kroki, „po pierwsze / drugie”, lista | kafle z ikonami i kropkami (•, ••, •••) + przelot kamery + wiersze belek z ptaszkiem (`kroki.html`) |
| aplikacja, telefon, ekran, zrzut ekranu, SMS, kod | telefon z wyspą → powiadomieniem z belkami (`telefon.html`) |
| kilka zdjęć osoby lub rzeczy | karuzela (`karuzela.html`) albo wachlarz (`plansza.html`) |
| B-roll bez Mikołaja | poświata + wachlarz zdjęć + szklana pastylka z ikonami (`plansza.html`) |
| przycisk, „kliknij”, „opublikuj” | pastylka z ikoną (bez słowa) + `Apple.wcisniecie` |
| porównanie, „zamiast”, przed/po | dwie karty obok siebie; zła z czerwonym krzyżykiem, przygaszona i rozmyta (`glebia`), dobra z zielonym ptaszkiem |
| tak/nie, dobrze/źle | zielony ptaszek / czerwony krzyżyk w kółku, wskakują na sprężystej |

- Elementy, które Mikołaj nazwał albo przypiął (zdjęcia, zrzuty), mają być **dokładnie te**; ich
  kolejność i treść są ważniejsze niż przykład.
- **Prawdziwe ikony i logo** (5.11, ARTCRAFT: „nie wziąłeś faktycznie ikon Artcrafta, tylko dałeś mi jakieś
  defaultowe”). Aplikacja, program, firma, system → jej PRAWDZIWA ikona, `Apple.aplikacja(src, bok)`:
  - najpierw strona producenta (`curl` strony, szukaj `icon`, `logo`, `apps/…/icon.webp`), potem Wikimedia
    Commons (`Special:FilePath/<plik>.svg`), potem simpleicons.org (logo jednokolorowe → `{na_karcie: true}`);
  - nigdy kafel z ogólną ikonką (aparat, play, wykres) udający produkt;
  - przykład: Artcraft → getartcraft.com/images/apps/<photocraft|filmcraft|lightcraft|…>/icon.webp;
  - pliki zapisz też do `MATERIAŁY/` projektu z plikiem ZRODLA.txt;
  - narzędzie: `python3 "APLIKACJA DO MONTAŻU/pobierz_logo.py" "Claude" <projekt>/MATERIAŁY/logo` (simpleicons +
    Wikimedia, z ZRODLA.txt). 6.11: Claude narysował „iskrę” zamiast logo Claude'a — nie wolno.
- **Wideo z linku** z opisu (Reddit, YouTube, X…) aplikacja pobiera przed montażem do `MATERIAŁY/z_linku/`
  (z arkuszem klatek). Tnij je ffmpegiem na kawałki we właściwych momentach i wstaw w kartę z jabłkowymi
  rogami (`<video id="{{id}}-gra1" class="clip" src=… data-start="{{t:…}}" data-duration=… data-track-index=… muted>`
  w `a-karta`; bez `id` wideo stoi zamrożone). Pusta karta-zaślepka zamiast wideo jest zakazana.
- **Osoba z nazwiska → jej prawdziwe zdjęcie** z sieci (profil GitHub/X przez `unavatar.io/x/<nick>`,
  artykuły, strona firmy). Sylwetka-zaślepka jest zakazana; gdy naprawdę nic nie ma, napisz to w raporcie.
- Zdjęcia osób: zasady z instrukcji §4 (prawdziwa osoba, kolorowe, bez znaków wodnych, twarz cała).
- **Zdjęcie/obrazek zamiast animacji** (np. grafika na miniaturkę, post): zbuduj tę samą scenę z
  komponentów i zapisz klatkę (`npx hyperframes snapshot` w chwili, gdy wszystko jest już na miejscu).

## 7. Sprawdzenie przed oddaniem

Snapshot w 3 momentach każdej przebitki. Sprawdź, że:
- **w grafice nie ma żadnego tekstu ani liczby**;
- rogi są jabłkowe;
- nic nie wchodzi na napis ani na głowę (pas y 40–560), a grafika ten pas wypełnia (bez wielkiej bieli);
- ikony i logo są prawdziwe, osoby mają prawdziwe zdjęcia;
- każde ważne wejście ma dźwięk z §8;
- nic nie pojawia się skokiem;
- jest najwyżej jeden akcent;
- twarze na zdjęciach są całe.

## 8. Dźwięki (5.11, Mikołaj: „efekty dźwiękowe, które będą pasowały i będą w stylu Apple”)

Pliki w `presety/apple/dzwieki/` (syntezowane skryptem `zrob_dzwieki.py`, `probka.wav` = wszystkie po kolei).
Krótkie, ciche, szklane, jak dźwięki iOS. W planie: `"dzwieki": [{"plik": "<pełna ścieżka>", "od": <czas
nagrania>, "glosnosc": …}]`, `od` = chwila wejścia elementu (to samo co w `{{t:…}}` przebitki).

| Moment w grafice | Plik | Głośność |
| --- | --- | --- |
| wejście karty, ikony, zdjęcia | `pop.wav` | 0,55 |
| kilka rzeczy po kolei (ikony na słowach) | `ton_1` → `ton_4.wav` (coraz wyżej) | 0,45 |
| „za darmo”, ptaszek, „udało się” | `sukces.wav` | 0,45 |
| powiadomienie z góry / z wyspy | `dzwonek.wav` | 0,45 |
| wyjazd, zmiana sceny, wjazd dużej karty | `szum.wav` | 0,5 |
| przelot kamery | `przelot.wav` | 0,5 |
| zmiana ostrości (głębia), wciśnięcie, rozmycie | `dotyk.wav` | 0,5 |
| „nagle wszystko” (wiele ikon naraz) | `wysyp.wav` | 0,55 |

Najwyżej jeden dźwięk na 0,1 s (dwa pop-y tuż po sobie zlewają się w trzask). Na wejściu elementu,
nie na każdym słowie. Mowa zostaje najgłośniejsza.
