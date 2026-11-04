# Zasady stylów animacji (od Mikołaja)

Obowiązują Claude'a w aplikacji i każdego, kto poprawia szablony w `presety/<styl>/szablon.html`.
Wzór każdego stylu: film z Pinteresta w czasie podanym w Wordzie (fragment i arkusz klatek leżą
w `presety/<styl>/`). **Efekt ma być prawie 1:1 ze wzorem.** Uproszczona wersja „w tym klimacie”
to błąd. Jeśli coś się różni od wzoru, poprawia się szablon, a nie zgaduje w filmie.

## Wszystkie style

- Zdjęcia **bez znaków wodnych**, logo agencji i podpisów stocka (Getty, „NEWS AGENCY”,
  „© …”, paski z nazwą). Takie zdjęcie odrzuć i szukaj innego albo wykadruj je tak, żeby znaku
  nie było widać.
- **Żadnych dopisanych tekstów spoza filmu**: bez „Time for Football”, „edycja specjalna”,
  dat i nazw gazet. Na ekranie jest tylko to, co wynika z tego, co Mikołaj mówi.
- **Napisy (captions): biały tekst z oryginalną poświatą stylu Division** (jak w KANE VS LEWY
  i ZŁOTA PIŁKA: `0 0 3px rgba(0,0,0,.95), 0 2px 8px rgba(0,0,0,.8), 0 5px 24px rgba(0,0,0,.6)`). Na Division zostaje też miękkie
  przyciemnienie nad szwem (`#cien`), dokładnie jak w KANE VS LEWY. **Zakazany jest długi, płaski,
  szary pas** w poprzek kadru pod napisem (tak jak był na B-rollu z gazetą 31.10). Na B-rollu,
  Gazecie i tablicach napis leży bezpośrednio na animacji, tylko z poświatą.

## Paper PNG (domyślny styl Division i B-rollu)

- Gdy Mikołaj nie wybierze stylu, fragment Division albo B-roll dostaje **Paper PNG**
  (`presety/paper-png/szablon.html`). Dawniej nazywało się to „bez stylu”.
- Zawodnik **wycięty z tła**, z białą, papierową obwódką i cieniem, na jasnym papierze.
  Wjeżdża od dołu skokowo, jak wycinanka.
- **Bez czerwonego lassa i bez markera.**
- Postać jest **wyśrodkowana i wypełnia większość wolnej przestrzeni** (w Division górną
  połówkę). Każdą wycinkę najpierw przytnij do samej postaci (`presety/paper-png/przytnij.py`),
  bo przezroczyste marginesy przesuwają zawodnika w bok i go zmniejszają.

## Gazeta

- **Napisy niżej**, pod zdjęciem (`{"srodek_y_px": 1480}`), żeby nie zasłaniały twarzy.
- **Nic na czerwono** (Mikołaj 4.11: „nie chcę, żebyś od tej pory czegokolwiek zaznaczał na czerwono,
  nie ma być lassa”): bez kółka wokół twarzy, kreski i podkreślenia. Szablon ich już nie ma, nie
  dorabiaj ich. `twarz` z twarz.py służy tylko do ustawienia kamery na bohaterze.
- Na zdjęciu w ramce **widać całą głowę** (bez uciętego czoła). Zdjęcie z uciętą głową odrzuć.
- Cały tytuł mieści się w kadrze (szablon sam go dopasowuje).
- Zdjęcie na stronie **w kolorze** (raster druku zostaje, ale bez odbarwiania na czarno-biało).
- Tytuł gazety to jedno kluczowe hasło z fragmentu, np. „985 bramek”, i **wypełnia całą
  szerokość strony** (szablon dopasowuje wielkość sam).
- Reszta jak we wzorze: przewrócenie kartki, zbliżenie, oddalenie z obrotem, tytuł pisany
  litera po literze. Bez czerwonego markera.

## Tablica korkowa + kartki

- **Scena o wydarzeniu** (wojna, mecz, katastrofa): `const temat = "zdarzenie"` i zdjęcia samego
  zdarzenia: czołgi, wyrzutnie, wybuchy, zniszczenia, trybuny. Nie portrety żołnierzy czy kibiców
  (4.11 PZPN: „klipy wojenne, a nie zdjęcia żołnierzy, ma być jakiś czołg”). To samo w Instaxie.

- Tło to **prawdziwe zdjęcie korka** (`presety/_wspolne/korek.jpg`, CC0 z ambientCG), a nie
  wygenerowana faktura.
- Kartki **wypełniają całą tablicę**, a korek widać tylko w szczelinach między nimi. Kamera jest
  tuż przy kartkach, z mocnym światłem i cieniem z okna oraz płytką ostrością.
- To kartki A4 (część w linie), z obrazem wydrukowanym na papierze. Nie ma tu ramek polaroid,
  pinezek ani sznurków, bo to cechy Instaxa.

- **Na każdej kartce, na którą najeżdża kamera, człowiek (albo główny obiekt) musi być w całości widoczny**,
  nic go nie zasłania (Mikołaj 31.10: twarz pod sąsiednią kartką, połowa piłkarza = „karygodne”).
  Kartki ze zdjęciami nachodzą na siebie tylko rogami; kadr zdjęcia liczy `presety/tablica-kartki/kadry.py`
  z wykrytej twarzy. Gdy skrypt ostrzega, zmień zdjęcie.

## Instax na tablicy

- **Napisy (captions) są jak wszędzie** (na środku, `{"srodek_y_px": 960}`). Mikołaj, 31.10:
  „tu powinny być przecież captions, normalnie tak jak wszędzie”.
- **Na samej tablicy nie ma tekstu**: żadnych karteczek z hasłami, podpisów pod zdjęciami
  ani napisów na zdjęciach.
- Wszystko jest **połączone czerwonymi sznurkami**: od każdej pinezki idą sznurki do kilku
  sąsiednich zdjęć i poza kadr, jak sieć na tablicy detektywa.
- Tło to prawdziwe zdjęcie korka (ciemniejsze niż w „kartkach”). Zdjęcia w białych ramkach
  Instax leżą gęsto, z czerwoną pinezką u góry i wyraźnym rastrem. Na jednym zdjęciu jest czerwone
  kółko markerem wokół twarzy.
- Kamera: blisko jednego zdjęcia, przejazd wzdłuż sznurka do kolejnych, na końcu oddalenie
  na całą, gęsto zapełnioną tablicę.

## Migawki (szybkie zdjęcia + nametag)

Wzór: Pinterest pin 1138636718319647851, 0:02,5–0:05,7 (Mikołaj, 27.10 i 31.10: „ma być bardzo
dokładny”). Zmierzone klatka po klatce, szczegóły w `presety/migawki/szablon.html`.
- Zdjęcia przeskakują **co 4 klatki (1/6 s)**, bez ruchu w trakcie. Ostatnie przed zatrzymaniem też stoi 4 klatki.
- **Twarz na każdym zdjęciu w tym samym miejscu i tej samej wielkości** (środek na 50% szerokości,
  szerokość 22,5% wysokości kadru). To robi cały efekt: wygląda jak jedna postać, nie losowe zdjęcia.
- Błyski: 55% bieli → biała klatka → zdjęcie z 56% bieli. Przed głównym: 42% → biała → 55%.
- Główne zdjęcie: szarpany najazd ×1,22 w 10 klatek, potem przyspieszająca jazda w lewo o 16% szerokości.
- Nametag jak w Minecrafcie: pikselowe litery 5×7, ciemne półprzezroczyste tło, nad głową.
  Na pierwszym zdjęciu sam napis z kursorem, od drugiego z tłem. Kamera na końcu porusza też tag.
- Tiki pod każdy przeskok (pojedyncze kliknięcie) i whoosh na zatrzymaniu.
- Za mało miejsca nad głową: skrypt dobudowuje górę gładkim przedłużeniem kolorów tła (bez odbić,
  które dawały „ducha” głowy). Zdjęć, których nie da się wyrównać, nie wpuszcza.

## Czym różnią się Instax i tablica z kartkami

| | Tablica + kartki | Instax |
| --- | --- | --- |
| Co wisi | kartki A4, obraz wydrukowany na papierze | zdjęcia Instax w białych ramkach |
| Mocowanie | brak (kartki leżą jedna na drugiej) | czerwone pinezki + sieć sznurków |
| Ile korka widać | prawie nic, kartki zakrywają tablicę | korek między zdjęciami, ciemny |
| Kolory | wyblakłe, szaro-papierowe | nasycone zdjęcia, raster |
| Wejście | kartki wjeżdżają z boków na pustą tablicę | od razu zbliżenie, potem przejazd |

## Grafika na starym telewizorze

Wzor: Pinterest pin 1063623637048241384, 0:00-0:01. BUDOWA OD NOWA (poprzednia, rysowana w CSS,
odrzucona jako tania podrobka). Szczegoly: presety/grafika-na-starym-telewizorze/szablon.html, plata.py
i RAPORT_BUDOWY.md.
- **Baza to PRAWDZIWE klatki ze zrodla, nie rysunek** (WYTYCZNE B1, zgoda autora). plata.py robi 30 klatek
  realnego kineskopu Panasonic. Dzieki temu obrot, dolly, cien, krzywizna szkla, blik, pokoj i magnetowid
  to oryginalne piksele - TEN SAM telewizor co we wzorze. Nie wolno wracac do rysowania TV w CSS.
- **Obraz MUSI byc ZA szyba, nie przed** (runda krytyka 2): plate to klatki RGBA z PRZEZROCZYSTA DZIURA na
  ekran (pl*.png), lezace NA WIERZCHU tresci. Tresc jest dodatkowo przycieta do ksztaltu szkla (czworokat
  tresci = dokladnie dziura, #szklo overflow:hidden + zaokraglenie), bo matrix3d robi kontekst 3D i z-index
  bywa zawodny. Obraz NIGDY nie moze wystawac poza ekran na obudowe/pokoj (to byl blad: plywajacy prostokat).
- **Z ekranu usun tresc autora, wstaw tresc Mikolaja w to samo miejsce**: portret autora, oba rzedy OSD
  i podpis sa zakryte/usuniete w plate; grafika Mikolaja jest warpowana na ekran matrix3d (telewizor_track.json)
  i jedzie dokladnie z telewizorem.
- **Ekran (szklo)**: start x 5-91%, y 15,5-66% kadru, koniec x 4-92%, y 14,5-66% - prawie 4:3, zmierzone
  recznie na pelnych klatkach. Czworokat recesowany rosnie mniej niz front (inna plaszczyzna) - nie nakladaj
  homografii frontu na ekran.
- **Optyka szkla na wierzchu** (warstwy, nie zamiast realu): czarno-biel (ekran_look), scanlines,
  winieta-krzywizna (ciemne zaokraglone rogi = kopula CRT), blik (sheen lewy-gorny + skos), ziarno VHS.
- **Obrot, cien i blysk sa z realnych klatek** - to wprost odpowiada na poprawke Mikolaja (telewizor sie
  obraca, szklo zakrzywione, sa cienie i blysk). Nie udawaj ich CSS-em, skoro mamy oryginal.
- **Tryby tresci**: grafika=["a"] - jeden obraz stoi; grafika=["a","b"...] - powolny pokaz slajdow;
  film w telewizorze - podaj klatki nagrania jako liste (jada wpieczone, razem z ekranem). dopasuj=cover
  wypelnia ekran jak wzor.
- **Rzedy OSD VHS** (runda krytyka): we wzorze na ekranie sa dwa rzedy napisow VHS (gora i dol) - dodane
  jako STYLIZOWANA, nieczytelna warstwa optyki szkla (mix-blend screen), lezaca NA obrazie. To nie jest
  wymyslony ozdobnik - jest we wzorze. osd=false wylacza.
- **Po rundzie krytyka (trwale zasady)**: tresc wypelnia szklo EDGE-TO-EDGE (bez ciemnej obwodki/marginesu);
  gleboki kontrast i czernie, bez mlecznej zaslony (winieta/scanline/blur delikatne); barrel-warp tresci +
  wciagniete, ciemne rogi (kopula CRT); cienkie rysy/kurz szyby NA obrazie (szklo_brud.png, subtelnie);
  perspektywa tresci dokrecona do L/P ok. 1,2 (prawa krawedz sie cofa = obrot); scanlines subtelne, wtopione
  w ziarno. Panasonic i front zostaja realne, nic innego spoza wzoru.
- **Napisy**: generator klada je na srodku; tu podpis wzoru jest POD ekranem na froncie - przesun napisy
  nizej (y ok. 1250 px), zeby nie lezaly na obrazie.
- **Ograniczenie zrodla 720p**: wzor jest 720x1280; po skali do 1080 render ma troche mniej krawedzi niz
  natywny wzor (ostrosc/krawedzie w lawce). ruch.py szumi na ciemnym froncie - ruch jest 1:1 z konstrukcji
  (te same klatki), nie naciagaj ani nie poprawiaj go rysowaniem.

## Pojedyncze haslo z gazety

Wzor: Pinterest pin 926897167079011015, 0,0-3,0 s. Zmierzone klatka po klatce (30 kl/s),
szczegoly w presety/pojedyncze-haso-z-gazety/szablon.html i RAPORT_BUDOWY.md.
- **Jedno slowo na srodku** - Claude wybiera JEDNO slowo pasujace do fragmentu (USTAWIENIE slowo);
  to ono jest podswietlone zoltym markerem i ZAWSZE dokladnie na srodku kadru. Styl czysto
  typograficzny - zdjec nie trzeba.
- **Przegladanie stosu gazet**: cala strona (naglowek, nawigacja, akapity, przechyl) przeskakuje
  co 0,1 s (3 klatki @30) na inny artykul, SKOKOWO - strona stoi ~3 klatki, przeskok. Podswietlone
  slowo zostaje to samo. To jest sedno, o ktore prosil Mikolaj ("jakbys mial mnostwo gazet").
- **Slowo zawsze wysrodkowane**: prefiks dosuniety do prawej, slowo na srodku, sufiks do lewej -
  czyta sie naturalnie ("...to Create the...") a slowo nie ucieka z osi, bez wzgledu na dlugosc sasiadow.
- **Glebia ostrosci**: ostry tylko pas przez srodek z haslem; gora i dol rozmyte. Kremowy pomiety
  papier, lekka winieta, jasnosc i przechyl kazdej "gazety" troche inne (jak rozne gazety).
- **Nic spoza wzoru**: bez czerwonych markerow/kolek, logo, pieczatek - tylko zolty highlighter.
- **Napisy**: nizej, pod haslem (y ok. 1500 px), bo haslo zajmuje srodek kadru.
- **Slowo w srodku grubego paragrafu (poprawka 31.10)**: gesty, gruby tekst wypelnia CALY kadr; podswietlone slowo jest w srodku rozbudowanego paragrafu, otoczone literami ze wszystkich stron (nad, pod, po bokach) - a NIE jako osobny tytul z malym akapitem pod spodem. Interlinia luzna, zeby bylo widac kremowy papier (jasnosc jak we wzorze).
