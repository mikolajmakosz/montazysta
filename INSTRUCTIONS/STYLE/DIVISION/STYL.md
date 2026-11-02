# Styl DIVISION

Nazwę i opis podał użytkownik przy rolce ZŁOTA PIŁKA LEWY EWA (27.10.2026). Wzór układu i
napisów: jego własny short https://www.youtube.com/shorts/Meeo7Spd2Ho. Wzór animacji górnej
połówki: 4 piny (Pinterest), czyli papier, wycinki, gazeta.

## Układ (kadr 1080×1920)

| Element | Wartość | Skąd |
| --- | --- | --- |
| Podział | dokładnie w połowie: góra 0–960, dół 960–1920 | short: szew w 640/1280 |
| Dół | nagranie, twarz na środku panelu; wycinek źródła od `zrodlo_y0` (np. 260 px), czubek głowy ~100 px pod szwem | short |
| Góra | animacja (nie same zdjęcia): wycinki na papierze | prośba użytkownika |
| Czasem | przebitka na cały kadr (sam głos), np. pierwsze sekundy hooka | prośba użytkownika |

W planie:

```json
"styl": {"uklad": "division", "division": {"panel_y": 960, "panel_h": 960, "zrodlo_y0": 260}, ...},
"przebitki": [{"od": START, "do": KONIEC, "html": "przebitki/gora.html", "z": 2}]
```

`z: 2` kładzie przebitkę pod napisami (napisy mają z-index 3). Z animacją `"obserwuj"` daj
`z: 1`: przebitka jest wtedy nad nagraniem, ale pod awatarem. Na cały kadr przebitka
wychodzi przez `clip-path` na `#warstwa`: `inset(0 0 0% 0)` to cały kadr, `inset(0 0 50% 0)`
to góra.

## Napisy

| Cecha | Wartość | Skąd |
| --- | --- | --- |
| Krój | **Bebas Neue** (`fonts/BebasNeue-Regular.ttf`, OFL, ma polskie znaki) | short: wąskie wersaliki, proste „R" |
| Wersalik | ~60 px (font 86 px, wersalik 0,7 em) | short: ~40 px w 720 px szerokości |
| Kolor | **w pełni biały**, bez akcentów kolorystycznych | prośba użytkownika |
| Położenie | środek na szwie (960 px) | short |
| Rytm | **jedno słowo naraz**; słówka ≤ 2 litery doklejają się do następnego („DO HISTORII", „W PRZYPADKU") | short |
| Wejście | od razu (bez rozjaśniania) | short |
| Poświata | `0 0 3px rgba(0,0,0,.95), 0 2px 8px rgba(0,0,0,.8), 0 5px 24px rgba(0,0,0,.6)` | biel na jasnym papierze miała kontrast 2,2:1, a z tym jest ≥ 3:1 |

Generator używa silnika TFF (`"frazy"`) z nadpisaniem `styl.font` i `styl.napis`. Każda
fraza to jedno słowo albo słówko + słowo. Gotowy plan: `plan_przyklad.json`.

## Uwagi użytkownika do wersji 1 — obowiązują zawsze

1. **Prosto.** Żadnych dodatkowych elementów: pieczątek („HISTORIA"), dat w rogu, nagłówków
   gazetowych („Najlepszy wynik w historii"), podpisów pod herbami. Zostają same postacie,
   herby, trofea, zdjęcie i czerwony marker tam, gdzie wskazuje osoby.
2. **Ruch delikatny i płynny.** Bez drżenia postaci. Po wejściu tylko powolny dryf
   (`scale` 1 → 1,035, `y` −8 przez całą scenę, `sine.inOut`).
3. **15 kl/s.** Wszystkie ruchy idą po zwykłej krzywej, ale wartość zmienia się tylko co
   1/15 s. Robi to funkcja `e15(baza, czas)` w `gora_przyklad.html`. Charakter jak w pinie
   https://pl.pinterest.com/pin/1086986060087480861/.
4. **Napis, gdy przebitka jest na cały kadr, nie może wejść na twarze.** Frazy z tego
   momentu dostają `{"srodek_y_px": 1400}` jako pierwszy element (pod zdjęciem). Po
   podziale ekranu napis wraca na szew.
5. **Porównanie „przed nimi byli…":** postacie z pierwszego planu cofają się w tło
   (`scale` 0,84, `brightness` 0,42), a na nie wjeżdżają zwycięzcy.
5b. **Napis nad postaciami ze strzałkami:** gdy mówisz o tym, co łączy dwie osoby
   („drugie miejsce w rankingu", „napastnicy"), nad nimi stoi jeden napis (Bebas 74 px na
   papierowym pasku). Od niego dwie czerwone strzałki rysują się do każdej osoby. Napis
   zmienia treść razem z mową, a strzałki zostają. Nie ma osobnych etykiet przy postaciach.
6. **Głowa w głowę:** dwie głowy obok siebie, pod każdą wjeżdża jej trofeum.
7. **Obserwowanie:** tylko animacja z TikToka (awatar, czerwony plus, tik), czyli
   `"obserwuj"` w planie. Przebitka ma wtedy `"z": 1`, żeby animacja była nad nią.
9. **Bez fleszy.** W wersji 3 dodane błyski na przejściach (białe przez 0,27 s) użytkownik
   kazał usunąć („źle wygląda"). Cięcia są czyste: generator pomija jasną pierwszą klatkę
   eksportu Apple (LEKCJE §30).
11. **Kolor nagrania zostaje oryginalny.** Filtr studyjny z wersji 4 (jaśniejsza ściana i
    twarz, nasycenie ×1,1) użytkownik odrzucił i wrócił do starego. Nowy filtr pokazuj
    najpierw na klatce przed/po.
10. **Koniec bez pauzy:** ostatni segment kończy się ~0,1 s po ostatnim słowie.
8. **Zdjęcia muszą być z właściwego wydarzenia.** Alexia miała być z gali 2026, a nie ze
   starej. Szukaj z filtrem czasu (Bing `qft=+filterui:age-lt10080`).

## Górna połówka — klimat z inspiracji

- **Tło:** papier generowany w PIL, bez pobierania (beż `#E8E1D3`, ziarno, włókna, winieta).
  Nad szwem dodaj przyciemnienie (`#cien`), żeby biały napis był czytelny.
- **Złota Piłka w rękach:** model wycina ją razem z tłem. Znajdź złote piksele (R>110,
  R−B>45), dopasuj okrąg kuli i elipsę podstawy, a potem dodaj je do maski.
- **Wycinki:** postacie i trofea z wyciętym tłem (`npx hyperframes remove-background`),
  z **białą obwódką ~14 px** jak cięte nożyczkami, lekko wyblakłym kolorem, ziarnem druku
  i cieniem.
  - Maska: zamknięcie i wypełnienie dziur, bo model potrafi wyciąć środek złotej piłki
    albo całą statuetkę.
  - Zawsze obejrzyj wycinki przed użyciem.
- **Ruch:** wycinek wyjeżdża z dołu (power3.out przy 15 kl/s), potem powoli dryfuje.
  Herby i etykiety wchodzą przez „pop" (back.out przy 15 kl/s). **Bez drżenia** (uwaga 2).
- **Detale:**
  - czerwony marker `#D62828`, który się rysuje (`stroke-dashoffset`): kółka na twarzach,
    nitki między herbami;
  - taśma na rogach zdjęć;
  - etykiety Bebas na papierowych paskach tylko wtedy, gdy niosą treść („2. MIEJSCE · 2026");
  - **nie** dodawaj pieczątek, dat, nagłówków ani podpisów herbów (uwaga 1).
- **Kontrast scen:** jedna ciemna scena dla odmiany (pin 1: jasne ↔ ciemne), np. trofea.
- **Polskie litery w Playfair:** sprawdź na podglądzie. Przy „cj" wyszła dziura, więc
  tytuły krótkie dawaj w Bebas.

Wzór całej górnej połówki: `gora_przyklad.html` (6 scen, czasy `{{t:…}}`).

## Uwagi użytkownika do rolki KANE VS LEWY (27.10.2026) — obowiązują zawsze

12. **Dolna połówka bez pustej ściany nad głową.** „Jak ja mam tę swoją dolną część, to nie
    może być pustych przestrzeni nade mną." `zrodlo_y0` ustawiaj **osobno dla każdego
    segmentu** (`segmenty[].zrodlo_y0`) — czubek głowy wędruje między ujęciami o ponad
    200 px. Włosy mogą być lekko ucięte, ale wtedy szew musi mieć gradient (p. 13).
    W Division **nie dawaj `kadry` innych niż 1.0** — zbliżenie podnosi głowę i zjada czubek.
13. **Szew z gradientem.** Między nagraniem a górną połówką ma być miękkie przejście:
    ciemny gradient ~150 px schodzący w dół na nagranie, spięty z przyciemnieniem nad szwem.
14. **Nie może być widać, że wycinanka jest ucięta.** Cięcie w pasie chowaj, stawiając
    wycinankę dołem na szwie. Cięcie z boku chowaj, wypychając ją poza kadr (ucięta z lewej
    → lewa kolumna, ujemny `left`). Ucięta z obu stron — weź inne zdjęcie.
    Po każdym wycięciu sprawdzaj, których krawędzi dotyka maska.
15. **Liczby za postaciami.** Przy porównaniach liczby wychodzą zza wycinanek: mocny font,
    wchodzą migając (kilka skoków przezroczystości przez ~0,45 s), potem powoli rosną.
    Każda na słowie, które o niej mówi. Ma być widać **większość liczby** — stoi wysoko
    (`top` ~26 px, ~430 px wysokości), a wycinanki nie przekraczają ~720 px.
    To nie zastępuje podświetlania: zwycięzca punktu dalej jest jaśniejszy, drugi przygaszony.
16. **Wstęp montażowy.** Pierwsze sekundy to pełnoekranowe zdjęcia zmieniane co ~0,11 s,
    zatrzymujące się na jednym, które zostaje (wzór: pin użytkownika, 2–5 s). Do tego tiki
    pod każdy przeskok i whoosh na cięciu i na zatrzymaniu.
17. **Efekty dźwiękowe przy wyborze zwycięzcy.** Każda postać ma swój ding (jedna wyżej,
    druga niżej), a dwa kluczowe momenty dostają mocne basowe uderzenie. Poziomy: tiki
    ~0,18, dingi ~0,24, uderzenie ~0,17 przy plikach znormalizowanych do szczytu 0,9.
18. **Wycinanki, nie odbitki.** Postacie mają wycięte tło i kremową obwódkę, tak jak
    w ZŁOTA PIŁKA LEWY EWA. Zdjęcia w ramkach „jak z gazety" użytkownik odrzucił.

19. **Zdjęcia najlepiej gotowe, wycięte (PNG).** Szukaj renderów zawodników, nie zdjęć
    prasowych — postać jest wtedy cała, a trofeum w rękach nie rozpada się przy wycinaniu.
    Białe tło zdejmuj wypełnieniem od brzegu, żeby nie wyciąć białej flagi ani pasków
    na koszulce.
20. **Żadnego segmentu krótszego niż ~0,6 s.** Pojedyncze słowo po pauzie scal z sąsiednim
    segmentem — osobne ujęcie na 13 klatek wygląda jak wrzucony obcy klip.

21. **Solo = zdjęcie całe.** Postać stojąca sama na środku górnej połówki musi być
    nieucięta ze wszystkich stron; przesuwanie poza kadr ratuje tylko kolumnę przy brzegu.
22. **Koniec kwestii = cięcie od razu.** Tnij 0,06–0,08 s po tym, jak gaśnie ostatnie
    słyszalne słowo (licząc z obwiedni, nie z mapy mowy). Żadnych ogonów, oddechów
    ani szeptanych końcówek.

23. **Ucięty piłkarz nie wchodzi.** Zasada twarda (LEKCJE §47): każdą wycinankę mierz
    przy krawędziach (góra/lewo/prawo powyżej ~3 % nieprzezroczystych pikseli = odpada)
    i obejrzyj na arkuszu. Dotyczy też fragmentów innych osób przy krawędzi.
24. **Wysokość wycinanki dobierz tak, żeby szerokość nie przekroczyła 600 px** —
    `max-width` inaczej ściśnie obrazek i postać robi się przysadzista.

## Uwagi użytkownika do rolki PUCHAROWICZE (29.10.2026) — obowiązują zawsze

25. **Division tylko tam, gdzie Mikołaj o to poprosi.** „Tam, gdzie mówię Ci, że ma być
    Division, to ma być Division, czyli klip ze mną plus animacja. A tam, gdzie nie mówię,
    po prostu zrób B-roll z moim voice-overem wziętym z klipu i z określoną animacją, którą
    wyszczególniam w scenariuszu." Czyli rolka bywa mieszana: większość scen to pełny kadr
    na papierze (Mikołaja w ogóle nie widać), a podział ekranu wchodzi punktowo.
    Przełącza to `clip-path` na `#warstwa` w jednej przebitce na cały film:
    `inset(0 0 0% 0)` pełny kadr ↔ `inset(0 0 50% 0)` górna połówka.
26. **Dwie wysokości napisu.** Pełny kadr: napis na 1560 px nad własnym pasem przyciemnienia,
    treść w pasie 190–1360 px. Division: napis na szwie (960), `#cien` nad nim, `#brzeg` pod.
27. **Wklejone filmy są bez dźwięku.** „Jak wrzucasz te filmy, to mają być bez dźwięku."
    Wyjątek to klip, który sam jest treścią (hook z cytatem) — ten wchodzi jako segment,
    żeby generator wyciął go razem z dźwiękiem (LEKCJE §64).
28. **Klip na papierze wygląda jak wklejony, nie jak telefon.** Mikołaj: „nie chciałbym, żeby
    to było w telefonie, ale mogą być lekko zaokrąglone rogi i widać tło jakby za filmem".
    Boks: `border-radius` ~30 px, cień, lekki retrofiltr
    (`contrast(.93) saturate(.86) sepia(.10) brightness(1.03)`), papier dookoła.
29. **Wypalone napisy i naklejki oryginalnych shortów trzeba odciąć.** Kadruj w boksie
    (`overflow: hidden` + ujemny `top`), nie przez `crop` przy cięciu segmentu (LEKCJE §63).
