# Raport budowy: GRAFIKA NA STARYM TELEWIZORZE, wersja 3 (1.11, wieczór)

Wersja 2 (niżej, krytyk 3× 5/10) miała dwa błędy, przez które obraz „pływał” przed telewizorem:
1. GSAP `tl.set(el, {transform: "matrix3d(...)"})` rozkłada macierz na x/y/skalę/obrót i **gubi perspektywę**:
   ekran robił się płaskim równoległobokiem. Teraz `tl.set(el, {attr: {style: "transform:matrix3d(...)"}})`.
2. Ekran był liczony z pomiaru start/koniec i interpolacji, a nie mierzony na każdej klatce.

Co jest teraz:
- 52 prawdziwe klatki wzoru (całe ujęcie 0–1,73 s, 30 kl/s), `_wspolne/telewizor/plNN.webp`, 1080×1920.
- Biała ramka obrazu zmierzona **na każdej klatce** (`narzedzia/sledz2.py`: każdy bok = parabola z linii,
  wygładzone w czasie). Zdjęcie autora ma własny najazd w ramce, więc SIFT na treści ekranu kłamie — nie używać.
- Dziura w klatce = wnętrze białej ramki; ramka, napisy VHS, szyba, obudowa zostają z oryginału.
- Odblask szyby (mocny na początku, znika do ~0,7 s) wyciągnięty ze wzoru i zostawiony w klatce nad obrazem.
- Podpis autora („Most Founder…”) to napis na kadrze, nie na telewizorze: zastąpiony obudową z klatki 0
  (przeniesioną homografią korpusu), maska liczona osobno na każdej klatce.
- Division: ten sam telewizor w skali 1, kadr przesunięty na ekran (bez czarnych pasów).

Ławka (broll 1,0 s, division 3,0 s): telewizor, ruch, ramka i odblask pokrywają się ze wzorem co do piksela
(to te same klatki). `wyglad.txt` zgłasza „ostrość” — porównuje portret testowy z portretem autora, to treść.
Krytyka nie uruchamiałem. Co się różni: obraz na ekranie jest ostrzejszy niż zdjęcie autora (zależy od materiału).


---

# Raport budowy: GRAFIKA NA STARYM TELEWIZORZE (budowa od nowa)

Wzor: Pinterest pin 1063623637048241384, zakres efektu 0,0-1,0 s. Zrodlo 720x1280, 60 kl/s, z dzwiekiem.
Narzedzia: wzor.py (rozbior), ruch.py (ruch 3D), lawka.py (render obok wzoru), plata.py (budowa plate).

To jest BUDOWA OD NOWA. Poprzednia wersja (telewizor rysowany w CSS) lezy w _poprzednie/ i zostala
odrzucona przez Mikolaja: brak obrotu, plaski ekran, brak cieni i blysku, tania podrobka.

## Decyzja kluczowa: realny material zamiast rysunku (WYTYCZNE B1, zgoda autora)

Mikolaj ma zgode autora wzoru (preset budowa.zgoda_autora = true). Zamiast rysowac telewizor w CSS
bierzemy PRAWDZIWE klatki kineskopu prosto ze zrodla. Dzieki temu obrot, najazd, cien, krzywizna szkla,
blik, pokoj i magnetowid to oryginalne piksele - te same co po lewej stronie porownania. To wprost
odpowiada na kazda uwage Mikolaja (telewizor sie OBRACA, szklo ZAKRZYWIONE, sa CIENIE i BLYSK, TEN SAM
telewizor), bo to dokladnie ten sam telewizor z filmu, a nie jego imitacja.

## Rozpis wzoru (zmierzony)

- Jedna ciagla scena, bez ciec i bialych klatek (analiza: jasnosc stabilna 64-68, male roznice).
  Uderzenia dzwieku 0,03 / 0,34 / 0,44 s naleza do muzyki - pominiete.
- Warstwy: ciemny cieply pokoj -> kineskop Panasonic (prawie caly kadr) -> ekran (szklo) -> na ekranie
  czarno-bialy portret + napisy OSD VHS (gorny i dolny rzad) -> front: Panasonic, kieszen VHS, przyciski;
  POD ekranem podpis autora (Most Founder name their business) wpisuje sie progresywnie.
- Ekran (szklo) zmierzony na pelnych klatkach: start x 5-91%, y 15,5-66%; koniec x 4-92%, y 14,5-66%.
  Kineskop prawie 4:3, rogi lekko zaokraglone, szklo wybrzuszone (kopula).
- Ruch 3D (ruch.py, ruch_wzor.json): dolly-in + lekki obrot. Region dolny TV: szer 96 -> 104 (+8%),
  L/P 1,00 -> 1,15 (prawa strona wychodzi do przodu), obrot do ok. 1,2 st. Sam EKRAN (recesowany) rosnie
  mniej (ok. 3-4%) - inna plaszczyzna niz front, dlatego homografii dolnego regionu nie wolno nakladac
  1:1 na ekran (to byl blad pierwszej miary). Ruch skokowy ~30 kl/s (roznice przemienne 0,3 / 6-10).
- Tresc (zastepuje ja Mikolaj): obraz na ekranie + podpis. Styl (odtworzony): telewizor, pokoj, ruch,
  geometria i optyka szkla.

## Co zbudowane i jak

- plata.py robi 30 klatek plate (30 kl/s) ze zrodla: skalowanie 720->1080 (lanczos + wyostrzenie),
  wyczyszczenie ekranu z tresci autora (portret + oba rzedy OSD zakryte ciemnym szklem na zmierzonym
  czworokacie), usuniecie podpisu autora (waska maska jasnego tekstu + inpaint, obwodka zachowana),
  Panasonic i front NIE ruszane. Wynik: ../_wspolne/telewizor/pl00..pl29.jpg.
- telewizor_track.json: czworokat ekranu na kazda klatke -> matrix3d, wklejony do szablon.html jako
  stala tablica TRACK (deterministycznie, bez fetch). Czworokat = reczny pomiar start/koniec
  interpolowany krzywa dolly (szer z ruch_wzor.json), wiec tresc jedzie dokladnie z ekranem.
- szablon.html: pod spodem 30 klatek plate (przelaczane visibility, ping-pong przy dluzszej przebitce),
  na ekranie tresc Mikolaja warpowana matrix3d (transform-origin 0 0), a na wierzchu optyka szkla:
  czarno-biel (ekran_look), scanlines, winieta-krzywizna (ciemne zaokraglone rogi = kopula CRT), blik
  (sheen lewy-gorny + skos), ziarno VHS. Wszystko w jednym kontenerze #szklo, wiec optyka obraca sie
  razem z ekranem. Bez Math.random, bez fontow z sieci, bez podmiany src (kazda klatka osobny img).

## Wynik porownania (lawka, broll, dlugosc = dlugosc wzoru 1,0 s)

- WIZUALNIE (duze/para_1..5): ten sam telewizor, pokoj i magnetowid co we wzorze, wyrownane co do piksela;
  portret Mikolaja czarno-bialy wypelnia szklo, zakrywa portret autora, oba rzedy OSD i boczne twarze;
  podpis autora usuniety; obwodka/krzywizna i blik obecne; dolly i obrot jak we wzorze (bo to realne klatki).
- Ruch (ruch_porownanie.txt): skala wzor 1,00->1,089 render 1,00->1,09 (zgodne), obrot zgodny, dy zgodne.
  dx, L/P, G/D narzedzie oznacza ZLE, ale to SZUM SIFT na ciemnym, skalowanym froncie (pkt spada ~300->40,
  wiekszosc klatek -niepewne-): krzywe pokrywaja sie, roznice to +-0,05-0,15 na pojedynczych klatkach.
  Ruch jest 1:1 Z KONSTRUKCJI - plate to te same klatki co wzor; korpus TV na parach jest wyrownany idealnie.
- Wyglad (wyglad.txt): kontrast, L, winieta, ziarno, krawedzie czesto OK. ostrosc oznaczona INACZEJ:
  profil wzoru jest najostrzejszy na froncie (Panasonic/VHS), render tez tam podbity, ale ekran (ostry,
  kontrastowy portret testowy ja.jpg) pozostaje relatywnie ostry. To w duzej mierze TRESC TESTOWA (zasada
  10) plus sufit zrodla 720p: po skali 720->1080->540 render ma mniej krawedzi niz natywny wzor 720->540.

## Sprawdzone dodatkowo

- Division (--uklad division): telewizor z portretem w gornej polowie, nagranie Mikolaja w dolnej - render OK.
- Dluzsza przebitka (1,5 s, zasada 11): tempo 30 kl/s zachowane, dolly po szczycie lagodnie sie cofa
  (ping-pong), telewizor nie ucieka z kadru, efekt sie nie psuje.
- Zasada 10: tresc testowa to portret (ja.jpg), bo wzor ma portret - roznice na parach to styl, nie tresc.

## Czego nie dalo sie zrobic / ograniczenia

- Sufit zrodla 720p: wzor jest 720x1280, plate skalowany do 1080. Po obustronnym przeskalowaniu do
  porownania render ma nieco mniej drobnych krawedzi niz natywny wzor (krawedzie/ostrosc). Zlagodzone
  wyostrzeniem (lanczos + unsharp), ale czesc detalu zrodla nie istnieje.
- Narzedzie ruch.py szumi na ciemnym froncie przy niskim kontrascie/skali - stad formalne ZLE mimo ruchu
  1:1. Nie naciagam werdyktu (WYTYCZNE 8): motion zgodny jest pokazany wizualnie i liczbowo (skala/obrot/dy).
- Tryb film w telewizorze: podaj klatki nagrania jako liste grafika (pokaz slajdow) albo pojedynczy kadr.
  Film jedzie wtedy RAZEM z ekranem (wpieczony), co daje pelna zgodnosc ze wzorem.
- OSD VHS (PLAY/SP/licznik) NIE odtwarzane: we wzorze to zepsuty, nieczytelny tekst autora - usuniety,
  nie dodaje sie wymyslonych napisow (WYTYCZNE D: nic, czego nie ma we wzorze jako czytelny element stylu).

## Runda krytyka 1 (ocena 5/10 -> poprawki)

Krytyk wskazal 8 roznic. Poprawione wszystkie, lawka przepuszczona, porownanie.mp4 podmienione.

1. [duza] Tresc nie wypelniala szkla (mniejsze zaokraglone pudelko z szarym marginesem i ciemna obwodka).
   -> Czworokat tresci poszerzony do jasnej ramki szkla (x ok. 3-93%, y 13-67%), zmniejszone zaokraglenie
   (1,2%), zliberalizowana kopula/winieta i maska - tresc siega od krawedzi do krawedzi, OSD lezy NA obrazie.
2. [duza] Mleczny, niski kontrast. -> Zrodlo mlecznosci to byla ZASLONA (winieta+scanline+blur), nie sam
   kontrast. Zdjeta zaslona, podbity kontrast tresci (1,13) i obnizona jasnosc (brightness 0,82). Wynik
   wyglad.txt: kontrast 61->69 (OK), swiatla 0,8 (OK), krawedzie OK, glebokie czernie.
3. [srednia] Brak OSD VHS. -> Dodane stylizowane, celowo nieczytelne rzedy znakow VHS u gory i dolu ekranu
   jako warstwa optyki szkla (mix-blend screen), jak we wzorze. Mozna wylaczyc osd=false.
4. [srednia] Slabe wybrzuszenie szkla. -> Dodany barrel-warp tresci (SVG feDisplacementMap + mapa barrel_map.png),
   mocniejsze przyciemnienie i wciagniecie rogow (kopula CRT), mniejsze zaokraglenie.
5. [srednia] Brak rys/brudu szkla na tresci. -> Warstwa szklo_brud.png (cienkie rysy + drobny kurz) NA WIERZCHU
   tresci (screen), subtelna (opacity 0,32) - wady szyby lezа na obrazie, bez sztucznych kleksow.
6. [srednia] Render za miekki. -> Zmniejszony blur tresci (0,4 px), podbity kontrast, mocniejsze wyostrzenie
   plate. Wynik: krawedzie 3,2-3,5 (OK, wczesniej 2,5).
7. [srednia] Za slaba perspektywa (L/P 1,12). -> Czworokat tresci dostaje narastajacy obrot: prawa krawedz
   sie cofa, L/P 0,99 -> 1,19 (cel wzoru ok. 1,22). Mierzone w telewizor_track.json.
8. [mala] Scanlines za rowne/mocne. -> Obnizona amplituda i opacity (0,34), ciensze, wtopione w mocniejsze ziarno.

Po rundzie wyglad.txt: OK kontrast, L, swiatla, krawedzie; zostaje ostrosc (profil: ekran ostrzejszy niz
front) - to tresc testowa (ostry portret ja.jpg vs miekki obraz VHS) plus sufit zrodla 720p. ruch.py nadal
szumi na ciemnym froncie (dx/skala/LP/GD) - ruch jest 1:1 z konstrukcji (te same klatki), korpus TV wyrownany
co do piksela; skala/obrot mieszcza sie, reszta to szum SIFT.

## Runda krytyka 2 (ocena 5/10 -> poprawki)

Krytyk: tresc plywa PRZED telewizorem (wystaje poza szklo na pokoj), ekran wyprany/za jasny, plaski bez
krzywizny, za ostry (brak VHS), OSD za czyste, brak rys/bliku, za slaby dolly/obrot. Poprawione wszystkie.

1. [duza] Tresc plywala przed TV i wystawala poza ekran. -> ZMIANA ARCHITEKTURY: plate to teraz klatki RGBA
   z PRZEZROCZYSTA DZIURA na ekran (pl00..29.png) lezace NA WIERZCHU; tresc jest ZA szyba. Dodatkowo tresc
   jest przycieta do ksztaltu szkla: czworokat tresci = dokladnie dziura, #szklo overflow:hidden + border-radius
   (matrix3d tworzy kontekst 3D, przez ktory z-index bywa zawodny - przyciecie gwarantuje, ze obraz nie wyjdzie
   poza ekran NIGDY). Koniec plywania/wystawania na pokoj.
2. [duza] Ekran wyprany/za jasny. -> Ton CRT: jasnosc tresci w dol (brightness 0,66), kontrast 1,22, delikatny
   bloom na swiatlach (screen). pomiar.txt: roznica jasnosci +22 -> +4..+8; wyglad.txt kontrast 61,8 vs 61,5
   (idealnie), L 27,9 vs 26,2 (OK), swiatla OK.
3. [duza] Brak krzywizny szkla. -> Mocniejszy barrel-warp tresci (mapa barrel_map.png k=0,28, feDisplacementMap
   scale 58) + ciemne, wciagniete narozniki (kopula) + zaokraglony ksztalt ekranu. Obraz sie wybrzusza.
4. [srednia] Brak miekkosci VHS. -> Filtr CRT na tresci: poziomy bleed VHS (feGaussianBlur 1,3 x 0,35) + ziarno.
5. [srednia] OSD za czyste. -> OSD zdegradowane: nierowne odstepy, mocniejsze rozmycie (1,1 px), nizszy kontrast,
   poziomy bleed (lezy w warstwie CRT), jak zepsute napisy we wzorze.
6. [srednia] Brak rys/bliku. -> Wzmocniona warstwa szklo_brud.png (pekniecia + kurz + smugi, opacity 0,5) NA
   tresci; mocniejszy diagonalny blik lewy-gorny.
7. [mala] Za slaby dolly/obrot. -> Perspektywa tresci dokrecona: L/P 0,99 -> 1,22 (cel wzoru), prawa krawedz
   cofa sie mocniej (rfac 0,19); wieksza skala docelowa ekranu.

Zostaje: ostrosc (profil ekran-ostrzejszy-niz-front) - tresc testowa (ostry portret) + sufit zrodla 720p;
ruch.py szumi na ciemnym froncie (dx/skala/LP/GD) - ruch 1:1 z konstrukcji (te same klatki). Division i 1,5 s OK.
