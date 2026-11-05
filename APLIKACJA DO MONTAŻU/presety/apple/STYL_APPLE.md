# Styl Apple: charakter (5.11.2026)

Mikołaj: „Apple bardzo mi się podoba, że wszystko jest tak bardzo płynne… zaokrąglone rogi zawsze na
zdjęciach… wszystko jest bardzo smooth”. Nie chodzi o czcionkę Apple, tylko o **ruch, kształty, wygląd
i klimat**. Inspiracje:
- dribbble.com/search/apple-animation, obejrzane klatka po klatce 5.11:
  - powiadomienie zwijające się w ikonę;
  - dymki iMessage;
  - licznik z poświatą;
  - intro z kolorową poświatą;
  - karuzela Vision Pro;
  - Liquid Glass;
- youtube.com/shorts/UEO8euMleTk: karta z głową, statystyka, kafle 1-2-3, przelot kamery, zmierzony
  klatka po klatce.

Wszystko poniżej jest już w bibliotece `apple.js` (wstawianej znacznikiem `{{apple}}`) i w pięciu
przykładach w `przyklady/`. **Grafiki buduj z biblioteki, nie od zera.**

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
  - przyciski i plakietki to pełne pastylki (`a-pastylka`).
- **Rogi koncentryczne:** element w karcie ma promień = promień karty − odstęp od jej krawędzi (telefon:
  obudowa 96, ekran 84 przy 14 px ramki). Nigdy duży róg w małym albo odwrotnie.
- **Zdjęcia zawsze na karcie z rogami** (`Apple.zdjecie`), kadr na twarz (`ognisko`), nigdy goły
  prostokąt.
- **Odstępy równe i hojne:** 24–32 px między kartami, ~48 px wewnątrz karty, wyrównanie do lewej
  krawędzi treści.

## 3. Kolory i światło

- Tło `#f8f8f6` (jasne, lekko ciepłe; to samo co w układzie „karta”). Karty białe. Wariant ciemny: karta
  `#1d1d1f` z tekstem `#f5f5f7`.
- Tekst `#1d1d1f`, drugi poziom `#6e6e73`.
- Akcenty systemowe: niebieski `#0071e3`, zielony `#34c759`, czerwony `#ff3b30`, pomarańczowy
  `#ff9500`. **Najwyżej jeden akcent na scenę** (plus zielony ptaszek „sukcesu”).
- Cienie warstwowe i miękkie (`--a-cien`: 2 + 24 + 60 px rozmycia, 4–9% czerni). Nigdy twardy czarny cień.
- **Szkło** (`a-szklo`: rozmycie tła 28 px, nasycenie 180%, jasna krawędź u góry) tylko na kolorowym tle
  albo zdjęciu. Na gładkim jasnym tle wygląda jak zwykła biała karta, więc wtedy `a-karta`.
- Pełny kadr (B-roll): tło + 2–3 duże, mocno rozmyte kolorowe plamy, które powoli dryfują (`tytul.html`).

## 4. Pismo

- Helvetica Neue (nie SF, Mikołaj nie chce czcionki Apple).
- Tytuły 600–700, ciasno (`letter-spacing: -0.025em`); opisy 500, szare.
- Liczby `a-liczba`: grube, ciasne, cyfry równej szerokości, odstęp tysięcy („12 480”).
- Mało tekstu na grafice: hasło, liczba, krótki podpis. Resztę mówią napisy filmu.

## 5. Ruch (najważniejsze)

| Co | Jak | Funkcja |
| --- | --- | --- |
| Sprężyny | `gladka` (0,55 s, bez odbicia): duże ruchy, kamera, karuzela; `zwinna` (0,5 s, lekkie odbicie): wejścia; `sprezysta` (0,55 s, wyraźne odbicie): ikony, ptaszki, plakietki | `Apple.sprezyna` |
| Wejście | z rozmycia 14 px do ostrości, 60 px z dołu i skala 0,96→1 na sprężynie, krycie w 0,32 s | `Apple.wejscie` |
| Kilka elementów | po kolei, co 0,07 s (wiersze listy co ~0,3 s) | `Apple.kolejno` |
| Tekst | słowo po słowie z rozmycia, co 0,06–0,09 s | `Apple.slowa` |
| Wyjście | 0,3 s, rozmycie + skala 0,94, przyspieszając | `Apple.wyjscie` |
| Liczby | doliczają się 1,4–1,6 s z długim hamowaniem | `Apple.licznik` |
| Wykres | linia się rysuje, pole pod nią się pojawia | `Apple.linia` |
| Kamera | przelot 0,75–0,8 s: szybki start, rozmycie ruchu w środku lotu, długie miękkie hamowanie (zmierzone we wzorze) | `Apple.kamera` |
| Głębia | to, na co patrzymy, ostre; reszta rozmyta 6–8 px i przygaszona | `Apple.glebia` |
| Zmiana kształtu | zamiast cięcia: pastylka → kwadrat → karta, wyspa → powiadomienie (Dynamic Island) | `Apple.morf` |
| Przycisk | wciśnięcie 0,94 i powrót na sprężystej | `Apple.wcisniecie` |
| Życie | cała scena powoli dryfuje (skala 1→1,03 przez całą przebitkę); nic nie stoi martwo | `Apple.dryf` |
| Kilka zdjęć | karuzela 3D (cover flow) na gładkiej sprężynie | `Apple.karuzela` |

**Zakazane:**
- twarde pojawienie się bez rozmycia;
- ruch liniowy (poza dryfem);
- odbijanie jak piłka;
- obroty 360°;
- trzęsienie;
- neon, grube obrysy, ostre rogi;
- czerwone markery i lassa;
- tęczowe gradienty i więcej niż jeden akcent.

## 6. Układ ekranu

- **Mikołaj mówi** (typ `ja` albo `division` ze stylem Apple): układ **„karta z głową”**
  (`"uklad": "karta"`). Mikołaj jest w karcie z jabłkowymi rogami, głowa wystaje nad kartę, a napisy
  stoją nad głową. Grafika to przebitka `"z": 2` z **przezroczystym** tłem (bez `a-tlo`), a treść tylko
  w pasie **y 60–780**, żeby nie weszła na napis ani głowę.
- **B-roll** (bez Mikołaja): pełny kadr z `a-tlo` (i plamami, jak w `tytul.html`), treść na środku.

## 7. Z opisu Mikołaja na komponenty

| Mikołaj mówi / opisuje | Zbuduj z |
| --- | --- |
| „powiadomienie”, „udało się”, „konto utworzone”, „wysłane” | pastylka z ptaszkiem spadająca z góry (`statystyka.html`) |
| liczba, wynik, statystyka, „X wyświetleń”, „Y złotych” | karta z licznikiem, plakietką i wykresem (`statystyka.html`) |
| kroki, „po pierwsze / drugie”, lista | kafle 1-2-3 + przelot kamery + wiersze (`kroki.html`) |
| aplikacja, telefon, ekran, zrzut ekranu, SMS, kod | telefon z wyspą → powiadomieniem (`telefon.html`) |
| kilka zdjęć osoby lub rzeczy | karuzela (`karuzela.html`) albo siatka kart co 24–28 px |
| hasło, tytuł, pytanie (na pełnym ekranie) | tytuł słowami na poświacie (`tytul.html`) |
| przycisk, „kliknij”, „opublikuj” | pastylka + `Apple.wcisniecie` |
| porównanie, „zamiast”, przed/po | dwie karty obok siebie, druga wchodzi po pierwszej; zła przygaszona i rozmyta (`glebia`) |

- Elementy, które Mikołaj nazwał albo przypiął (zdjęcia, zrzuty), mają być **dokładnie te**; ich
  kolejność i treść są ważniejsze niż przykład.
- Zdjęcia osób: zasady z instrukcji §4 (prawdziwa osoba, kolorowe, bez znaków wodnych, twarz cała).
- **Zdjęcie/obrazek zamiast animacji** (np. grafika na miniaturkę, post): zbuduj tę samą scenę z
  komponentów i zapisz klatkę (`npx hyperframes snapshot` w chwili, gdy wszystko jest już na miejscu).

## 8. Sprawdzenie przed oddaniem

Snapshot w 3 momentach każdej przebitki. Sprawdź, że:
- rogi są jabłkowe, a karty i zdjęcia nie mają ostrych rogów;
- nic nie wchodzi na napis ani na głowę (pas y 60–780);
- nic nie pojawia się skokiem (wejście zawsze z rozmycia);
- jest najwyżej jeden kolor akcentu;
- twarze na zdjęciach są całe.
