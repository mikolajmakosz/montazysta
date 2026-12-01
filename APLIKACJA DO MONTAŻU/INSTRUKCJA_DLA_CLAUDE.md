# Montaż ze zlecenia aplikacji

Uruchamia Cię „Aplikacja do montażu” (Claude Code bez okna, `claude -p`). Mikołaj
**sam zdecydował**, co ma być w filmie: zaznaczył fragmenty transkrypcji i dla
każdego wybrał typ, styl i materiały. Twoja praca to wykonać te decyzje
w istniejącym pipelinie `rolka-tff`, a nie podejmować je od nowa.

**Nikt nie odpowie na pytania.** Nie pytaj, tylko zrób najlepszą rozsądną wersję. To,
czego nie dało się zrobić, opisz w raporcie (krok 6).

## 0. Najpierw przeczytaj

`INSTRUCTIONS` (w poleceniach niżej `$S`) to `ANIMATIONS/INSTRUCTIONS`. Pełna ścieżka
jest w poleceniu, które dostałeś.

- `INSTRUCTIONS/SKILL.md`: workflow montażu (to jest skill `rolka-tff`)
- `INSTRUCTIONS/LEKCJE.md`: błędy, które już się zdarzyły
- `INSTRUCTIONS/STYL.md` i `INSTRUCTIONS/styl.json`: styl napisów TFF
- dla Division: `INSTRUCTIONS/STYLE/DIVISION/STYL.md` (tylko układ ekranu, bo animacje
  bierzesz z inspiracji w zleceniu, a sam styl Division jest jeszcze w poprawkach)
- zlecenie: ścieżka podana w poleceniu (`<projekt>/.montaz/zlecenie.json`)

## 1. Zlecenie: co jest czym

| Pole | Znaczenie |
| --- | --- |
| `notatka` | o czym jest film. Kontekst do tonu, grafik i animacji |
| `klipy[]` | **kolejne części jednego filmu**, w podanej kolejności. `zrodlo` to surówka, `mapa` to gotowa mapa mowy (`mapa_mowy.py`), `przesuniecie` to stała dodawana do czasów klipu w planie |
| `przebieg[]` | cały film po kolei: każdy kawałek tekstu z typem. To jest Twój scenariusz |
| `segmenty[]` | szczegóły zaznaczonych fragmentów: inspiracje, media, grafiki, notatka |
| `sceny[]` | kilka części zaznaczonych przez Mikołaja **naraz jako jedna scena** (`scena`, `segmenty` = id części, `od_planu`/`do_planu`, `tekst`). Części mają ten sam typ, styl, grafiki i notatkę. Zasady niżej, „Sceny” |
| `opis_montazu` | **jeden opis całego filmu** wpisany przez Mikołaja pod podglądem (`tekst`), albo `null`. `czasy`: `film` = czasy z podglądu po montażu (przeliczasz je przez `film_po_montazu[]`: `film_od_s`, `plan_od`/`plan_do`, `tekst` linii), `nagranie` = czasy z surówki, czyli czasy planu. Zasady niżej, „Opis montażu” |
| `tryb` | `podglad` (pierwsza wersja) albo `poprawki` (zmiany według `uwagi`) |
| `zmiany_od_ostatniej_tury[]` | w `poprawki`: lista tego, co Mikołaj zmienił od Twojej poprzedniej tury (segment, `co`: np. `preset: None → 'gazeta'`). **Każdą pozycję wprowadź** i w raporcie odhacz po kolei. Zmiana `preset` oznacza przebitkę do zbudowania od nowa według wzoru (krok 3) |
| `materialy_folderu` | zdjęcia, wideo i dźwięki, które Mikołaj **wrzucił do folderu** projektu albo folderu nad nim (`foldery`), bez klipów z mową. Każdy plik: `plik` (oryginał), `kopia` (gotowa kopia w `MONTAZ_HF/assets/materialy/`, a dla JPEG XL czy HEIC już jako PNG), `rodzaj`, `wymiary`, `dlugosc`, `podglad` (miniatura zdjęcia albo arkusz 3×3 klatek wideo, czasy klatek w `klatki_czasy`, czytane wierszami). Zasady w kroku 4 |
| `biblioteka_mediow[]` | pliki wrzucone do aplikacji (do konkretnych fragmentów trafiają przez `segment.media`) |
| `wyciete_recznie[]` | słowa, które Mikołaj sam wyciął z gotowego montażu w aplikacji (`klip`, `od`/`do` w czasie klipu, `tekst`). Aplikacja zmieniła już `plan.json`. **Nie przywracaj ich**, także przy montażu od nowa |

**Mapy mowy są gotowe. Nie transkrybuj ponownie.** Czasy słów w `przebieg` pochodzą
z tych map, a czasy w planie są czasami klipu plus `przesuniecie` (konwencja z SKILL.md:
klucz `przesuniecie` w segmencie planu).

## 2. Typy fragmentów

| Typ | Co zrobić |
| --- | --- |
| `ja` (także każdy niezaznaczony tekst) | **Sam Mikołaj na całym ekranie + napisy. Bez zdjęć, wycinanek i grafik**, także bez zdjęcia na klatce piersiowej z SKILL.md §5. Wyjątek tylko wtedy, gdy Mikołaj o to prosi: przypiął `media` do tego fragmentu albo napisał o tym w jego notatce. Rytm cięć i kadrów jak w SKILL.md §3 i §6 |
| `division` | Segment planu z `"uklad": "division"`: nagranie w dolnej połowie, u góry animacja (przebitka z `"z": 2` i `clip-path: inset(0 0 50% 0)`). Napisy ze środkiem na szwie (`{"srodek_y_px": 960}` jako pierwszy element frazy w silniku `frazy`), czytelne na obu połówkach |
| `broll` | Przebitka na cały kadr (`"z": 4`), głos leci pod spodem. **Na B-rollu nigdy nie widać Mikołaja**: także bez stylu animacji budujesz pełnoekranową animację ze zdjęć (sekcja 4), a nie zostawiasz nagrania „na później”. Napisy: zobacz „Pozycja napisów” niżej (w stylu `division` zostają, na środku kadru). W innych stylach słowa spod przebitki są w samej animacji, więc ich frazę usuń z napisów (SKILL.md §5b) |
| `wytnij` | Nie wchodzi do filmu. Cięcie na granicy fragmentu mowy (nigdy w środku słowa) |
| `wytnij` z `"auto": true` | Aplikacja oznaczyła to sama zaraz po transkrypcji: wcześniejsze podejścia do tego samego zdania i zająknięcia (zostaje ostatnie podejście, jak montuje Mikołaj), a przy `id` `autoklip…` cały klip, którego kwestia wraca w późniejszym nagraniu. Traktuj jak zwykłe „Wytnij”. Jeśli przez to w filmie zostaje urwane zdanie, napisz o tym w raporcie |

Pauzy dłuższe niż ~0,35 s wycinaj jak w SKILL.md §3, także w niezaznaczonym tekście.
Format zawsze 1080×1920.

**Napisy w stylu, który wybrał Mikołaj (`zlecenie.napisy`):** `styl` to `tff`, `division`
albo `edytorski`; `silnik` to klucz planu (`"frazy"` albo `"frazy_edytorskie"`); `opis` mówi,
skąd wziąć parametry, a `wzory` to plany rolek w tym stylu. Przeczytaj je i trzymaj się
ich kroju, rozmiarów i kolorów, a pozycję dopasuj do swojego kadru. W trybie `poprawki`
sprawdź, czy plan używa wybranego stylu, bo Mikołaj mógł go zmienić. Jeśli nie, przerób
napisy na wybrany styl. Tekst jednej frazy (słowa i czasy) zostaje ten sam.

**Pozycja napisów w stylu `division` (Bebas Neue), zależnie od typu fragmentu:**

| Typ | Gdzie napis |
| --- | --- |
| `division` | na środku, na szwie (`{"srodek_y_px": 960}`) |
| `broll` w stylu Gazeta | **niżej, pod zdjęciem** (`{"srodek_y_px": 1480}`), żeby napis nie zasłaniał twarzy |
| `broll` | **też na środku** (`{"srodek_y_px": 960}`), nie na dole. Napisy zostają na przebitce, a animacja zostawia wolny pas na środku (hasła i grafiki nad nim albo pod nim) |
| `ja` | na dole, nad pasem przyciemnienia (zasada 26) |

Ustaw to jawnie w pierwszym elemencie każdej frazy, nie polegaj na domyślnym `styl.napis`.

**Napisy: biały tekst z oryginalną poświatą Division** (`styl.napis.poswiata` =
`"0 0 3px rgba(0,0,0,.95), 0 2px 8px rgba(0,0,0,.8), 0 5px 24px rgba(0,0,0,.6)"`, jak w KANE VS LEWY). Na Division zostaje miękkie przyciemnienie nad
szwem (`#cien` z `STYLE/DIVISION/STYL.md`), jak w KANE VS LEWY. **Zakazany jest długi, płaski, szary
pas** w poprzek kadru pod napisem: na B-rollu i w szablonach napis leży wprost na animacji. **Na fragmentach w stylu „Instax na
tablicy” napisy są jak na każdym B-rollu** (na środku); bez tekstu jest tylko sama tablica
(żadnych karteczek z hasłami). Pełne zasady Mikołaja dla stylów:
`STYLE ANIMACJI/ZASADY.md` (obok tej instrukcji). Przeczytaj je, gdy w zleceniu jest jakiś `preset`.

Generator obsługuje Division per segment: `"uklad": "division"` w segmencie planu (domyślne
wartości panelu są w `zbuduj_rolke.py → DIVISION`, plan może je nadpisać w `styl.division`).
**Styl domyślny to Apple (od 8.11.2026).** Mikołaj 5.11: „od tej pory wszystko w stylu Apple”. Cały
film bez wybranego stylu robisz w stylu Apple (`presety/apple`, STYL_APPLE.md): gdy mówi, segment
ma `"uklad": "karta"`; grafiki z `apple.js`. Styl wybrany przy fragmencie wygrywa tylko w nim.
Paper PNG tylko wtedy, gdy fragment ma go wybranego: `preset` „Paper PNG” z szablonem
(`presety/paper-png/szablon.html`): wycięty z tła zawodnik
w papierowej obwódce, wjeżdża od dołu, **bez czerwonego lassa i markera**. Wycinki przytnij do
samej postaci: `python3 "<APLIKACJA>/presety/paper-png/przytnij.py" we.png wy.png`. Szablon
sam wyśrodkuje postać i wypełni nią wolne miejsce.
**Kadru dolnej połówki nie ustawiaj** (`zrodlo_y0`): generator sam wykrywa twarz w każdym
ujęciu Division i stawia ją na środku dolnej połówki (Mikołaj: twarz w centrum, górę można
uciąć). W logu budowy widać `segment N (Division): … zrodlo_y0 = …`. Ręczny kadr tylko na
prośbę Mikołaja, z `"kadr_twarzy": false` w segmencie.

**Powtórki: zawsze ostatni take (zasada Mikołaja, bez wyjątków).** Gdy ta sama kwestia jest nagrana kilka
razy, w filmie zostaje **tylko ostatnie podejście**, czyli nagrane najpóźniej (wyższy numer pliku, IMG_3407
po IMG_3401), niezależnie od tego, czy jest w tym samym klipie, w następnym, czy kilka klipów dalej, i od
tego, gdzie stoi na liście klipów. Wcześniejsze podejścia wycinasz w całości, także gdy wydają Ci się
lepsze. Porównuj sens, nie tylko słowa: „Okay, so now let's proceed to the student perspective…” i „So
now let's proceed…” to ta sama kwestia. Nieudane starty („okay, again, again”, „no, once again”, „no it
doesn't work”, bełkot) wycinasz zawsze. Aplikacja oznacza część takich klipów sama (`wytnij`, `auto`,
`id` zaczyna się od `autoklip`), ale **nie łapie wszystkiego**: przejdź cały `przebieg` i wytnij każde
wcześniejsze podejście, które zostało. W raporcie wypisz: kwestia → który klip zostaje, które wypadły.
(4.11, FOCUS: w filmie zostały po 2–4 wersje tych samych zdań.)

**Jedna myśl = jedno podejście (10.11, BLOKOWANIE GIER: „zbyt pocięty, jakbyś wziął go z dwóch różnych
take'ów… chcę, żeby to był po prostu ten jeden take, który ewentualnie podzielisz na parę części”).**
Zdania jednej myśli nie sklejasz z kawałków różnych podejść („Ludzie są nieco o tym oburzeni” z 1. take'u
+ „Bo blokuje…” z 4. + „A niekoniecznie…” z dogrywki): zmienia się intonacja i sens się rwie. Bierzesz
**ostatnie podejście, w którym cała myśl pada w całości**; jeśli ostatnie jest urwane albo kończy się
pomyłką, bierzesz ostatnie pełne. Jedno podejście możesz podzielić na kilka ujęć (wycięte przerwy,
przebitki) i to jest w porządku. W raporcie napisz, z którego podejścia jest każda myśl.

**Nowe nagranie tej samej sceny idzie w jej miejsce, nie na koniec.** Klipy dograne później, żeby lepiej
pokazać to samo (np. ekran, który zmienia się na żywo), zastępują starą wersję tam, gdzie stała w
historii. Film opowiada po kolei to, co się dzieje, a nie kolejność nagrywania. (4.11, FOCUS: dograne
ujęcie blokady ekranu wylądowało na końcu filmu zamiast zaraz po „turn on focus”.)

**Klipy bez mowy to obraz do sceny, nie śmieć.** Ujęcie bez słów (ekran, ktoś coś robi, np. uczeń ogląda
mecz zamiast lekcji) zostało nagrane po coś: wstaw je tam, gdzie mowa się do niego odnosi, z jego
własnym dźwiękiem ściszonym albo bez, i napisz w raporcie, gdzie poszło. (4.11, FOCUS: trzy ujęcia
Thomasa oglądającego Bundesligę wypadły, a reakcja „Thomas is not such a good student” zawisła bez obrazu.)

**Zmiana na ekranie musi być widoczna.** Gdy klip pokazuje, jak coś się przełącza (mecz → blokada Focus,
blokada → Excel, wiadomość → strona po kliknięciu linku), ujęcie zaczyna się PRZED tą zmianą, także jeśli
mowa rusza później. Obejrzyj arkusz klatek klipu (początek!) i dobierz start tak, żeby widz zobaczył
przełączenie. Urwany start mowy („No.”) wytnij osobno, a obraz przed nim zostaw. Ujęć bez mowy tej samej
czynności (ten sam mecz z trzech stron) daj **jedno**, najlepsze. (4.11, FOCUS: obie zmiany ekranu
wypadły, bo ujęcia startowały od pierwszego słowa; poszły 3 klipy z meczem zamiast jednego.)

**Końcówki: daj zdaniu wybrzmieć.** Ujęcie kończ 0,12–0,20 s po końcu ostatniego słowa (po spadku
obwiedni, nie w nim), nigdy na samym końcu słowa z transkrypcji: ciche końcówki (s, t, wydech) giną
pierwsze, zwłaszcza po angielsku. Aplikacja dociąga końce do 0,15 s przed renderem, ale zaczynaj dobrze
sam. Między zdaniami dalej bez „zamuły”: pauza po cięciu ok. 0,15–0,25 s. (4.11, FOCUS: 63 ze 147 ujęć
kończyło się mniej niż 0,06 s po słowie.)

**Opis montażu: Mikołaj opisuje cały film słowami.** Gdy `opis_montazu` nie jest pusty, to jest
główne polecenie tej tury (dostajesz go też wprost w poleceniu). Zamiast zaznaczać fragment po
fragmencie, Mikołaj patrzy na tekst filmu i pisze, co ma się dziać, np. „0:13 zdjęcie Kuleszy w
gazecie, 0:24–0:30 grafika grupy Ligi Narodów, końcówka spokojnie, bez przebitek”. **Ty dzielisz
to na fragmenty i sam dobierasz** typ (ja / Division / B-roll / wytnij), styl animacji z
`STYLE ANIMACJI` (szablony w `presety/`, zasady w `STYLE ANIMACJI/ZASADY.md`), zdjęcia i efekty.
Jeśli nazwie styl („gazeta”, „tablica”, „migawki”, „Paper PNG”), użyj jego szablonu dokładnie jak
przy `segment.preset.szablon` (krok 3). Czas z opisu przypnij do najbliższej granicy zdania z
`film_po_montazu` albo `przebieg`, nie w środku słowa. Gdy opis i zaznaczenia z aplikacji mówią o
tym samym momencie co innego, wygrywa opis (jest nowszy), a w raporcie to wypisz. Momentów, o
których opis milczy, nie ruszaj: zostają jak w zaznaczeniach albo w obecnym montażu. W raporcie
zrób listę „Opis montażu → co zrobiłem”: każde życzenie z opisu po kolei, z czasem w filmie i
użytym stylem, a czego nie dało się zrobić i dlaczego.

**Film-wzór (26.11).** Gdy polecenie ma sekcję FILM-WZÓR, Mikołaj nagrał kolejną część starego formatu
(np. siłownia: Lech → Getafe) i chce go 1:1. Read wszystkich arkuszy klatek, tekstu i scenariusza wzoru, a gdy
wzór to projekt Montażysty, jego plan.json i przebitek; kopiuj formę (układ, ikony, napisy, przejścia, rytm,
koniec), podmieniaj treść. W raporcie tabela „Wzór → ten film”. Opis montażu wygrywa z wzorem.

**Przybliżenia i zdjęcia jak w przykładach (20.11, Nowy selekcjoner; LEKCJE §95).** W filmie „ja” i w
scence-rozmowie wpisz w plan `"przyblizenia": "dynamiczne"` i NIE pisz ręcznie `kadry`: generator sam
stawia skoki szeroko ↔ blisko na słowach w kolorze i powolny najazd między nimi (Mikołaj: „za mało
przybliżeń i są za mało dynamiczne”). Zdjęcia w przebitkach pojawiają się płynnie (krycie 0 → 1 w
0,15 s, skala najwyżej od 0,96), nigdy nie wlatują z małej skali ani z rozmycia i nie powiększają się
potem (Mikołaj: „nagle się przybliżają, nigdy tak nie było w moich przykładach”). Gotowych
szablonów stylów (`presety/…`, np. „Rozmowa”) to nie zmienia: ich ruch jest zmierzony i zatwierdzony. Animacja obserwowania
poza Division jest przezroczysta, na klatce piersiowej: nie ustawiaj jej `srodek_y_px` w górnej połowie.

**Scenka-rozmowa: każda kwestia z opisu pada, w jego kolejności (5.11, UCL).** Gdy Mikołaj rozpisuje
dialog („on mówi…, ten odpowiada…”), każda przytoczona kwestia jest w filmie, w tej kolejności i u tej
osoby. Nie podmieniaj jej podobną kwestią z innego klipu (UCL: zamiast argumentu „A widziałeś gola
Zielińskiego? Palce lizać!” poszło „No dobra, to jest nasz wielki Zielu” drugiego gościa). Kwestii nie
ma w transkrypcji? Najpewniej jest przekręcona (UCL: „gońskiego? Parcyzać”): szukaj podobnych dźwięków
we wszystkich klipach, a podejrzany kawałek przepisz jeszcze raz lokalnie (`ffmpeg -ss … -to … -vn
-ac 1 -ar 16000 kawałek.wav`, potem `python3 ~/.claude/skills/transkrypcja/scripts/transkrybuj.py
kawałek.wav --lokalnie --model-lokalny medium`). Dopiero gdy naprawdę jej nie nagrano, napisz to
**na samym początku** podsumowania i raportu (np. „brak nagrania «obserwuję tego gościa»”). Animacja
obserwowania wchodzi na odpowiedź „obserwuję…”, nie na samo pytanie. W planie rozmowy wpisz
`"tempo": "rozmowa"`: aplikacja skraca wtedy ciszę na zmianie mówiącego do ~0,1 s (zwykle ~0,25 s).
**„Grafiki z meczami” to prawdziwe obrazy meczów** (kadr z transmisji z wynikiem, tablica wyniku tych
meczów), nigdy symbol (piłka, logo). Gdy Mikołaj nazywa mecze (Polska–Rumunia), pokaż dokładnie te,
a jego własne screeny z folderu projektu i biblioteki mediów idą przed wszystkim z internetu.

**Sceny: kilka części = jedna animacja.** Gdy segmenty mają to samo pole `scena` (lista w
`sceny[]`), Mikołaj zaznaczył je naraz jako jedną scenę: zwykle dwie linie z wyciętą powtórką
pomiędzy albo koniec jednego klipu i początek następnego. Zbuduj dla sceny **jedną przebitkę**
(jeden plik HTML, jeden wpis w `plan.przebitki`) od `od_planu` pierwszej części do `do_planu`
ostatniej. Oś czasu filmu przeskakuje cięcia, więc animacja leci bez przerwy przez całą scenę.
Nie zaczynaj jej od nowa w drugiej części i nie dawaj częściom różnych stylów ani zdjęć.
Znaczniki `{{t:…}}` stawiaj tylko na czasach słów z części sceny (nie w wyciętej przerwie).
Przy Division każda część dostaje w planie `"uklad": "division"`, a górna animacja i tak jest jedna.
Wyjątek: gdy w `przebieg` między częściami jest inny fragment, który zostaje w filmie, przerwij
scenę na ten czas, ale po nim wróć tą samą animacją. W raporcie wypisz scenę jako jedną pozycję.
(3.11, JESUS: dwie linie zaznaczone razem dostały dwie różne przebitki.)

## 3. Styl animacji (division, broll)

**Gdy `segment.preset.szablon` istnieje, animacja jest już gotowa.** To przebitka zbudowana
i sprawdzona klatka po klatce ze wzorem. Wtedy:

1. Skopiuj szablon (narzędziem Read + Write) do `MONTAZ_HF/przebitki/<nazwa>.html`.
2. Zmień **tylko** blok `USTAWIENIA` (opis pól jest na górze pliku):
   - `const START = {{t:<od>}}, KONIEC = {{t:<do>}};`, czyli czasy nagrania z segmentu planu,
     w formacie `{{t:22.24}}`, a nie zwykłe liczby;
   - `uklad`: `"broll"` dla typu `broll`, `"division"` dla typu `division`;
   - zdjęcia: ścieżki od `MONTAZ_HF` (`assets/materialy/…` z `kopia`, a pobrane skopiuj do
     `MONTAZ_HF/assets/…`). Zawsze dobieraj je do treści fragmentu i notatki. **Tylko kolorowe zdjęcia
     bez znaków wodnych i logo agencji** (obejrzyj każde, zanim go użyjesz);
   - hasła i tekst: krótkie, z tego, co Mikołaj mówi w tym fragmencie (tytuł gazety np. „985 bramek”),
     bez dopisków spoza filmu („Time for Football”, „edycja specjalna”);
   - `twarz` / `kadr`: z twarz.py (Gazeta) albo obejrzyj zdjęcie: kamera startuje na twarzy bohatera. W Gazecie **nic na czerwono** (bez kółka, kreski, lassa i podkreśleń, Mikołaj 4.11).
   - Tablica korkowa + kartki: `kadry` **tylko** z `python3 "<APLIKACJA>/presety/tablica-kartki/kadry.py" zdj1 zdj2 …`
     (twarz na środku kartki). Ostrzeżenie skryptu = wymień zdjęcie. Na każdej kartce człowiek ma być
     w całości widoczny przy zbliżeniu (snapshot w momencie zbliżenia na każdą kartkę).
3. Ruchu kamery, faktur, światła, markerów ani układu **nie zmieniaj**.
4. W planie przebitka z szablonu ma `"z": 2` (także B-roll). Wtedy napisy generatora (warstwa 3)
   leżą na wierzchu, na środku kadru, zgodnie z tabelą „Pozycja napisów”. Nie dorabiaj napisów
   w samej przebitce.
5. Zrób snapshot w 3 momentach przebitki i sprawdź, czy zdjęcia się wczytały i bohater jest w kadrze.

**Styl „Karta z głową” (`presety/karta-z-glowa`, `preset.uklad = "karta"`) to układ ekranu, nie przebitka**
(5.11.2026, wzór youtube.com/shorts/UEO8euMleTk; Mikołajowi „bardzo na tym zależy”). Każdy segment planu
z takiego fragmentu dostaje `"uklad": "karta"`, niezależnie od typu fragmentu. Resztę robi `zbuduj_rolke.py`:
- jasne tło;
- nagranie w karcie z jabłkowymi rogami (superelipsa 70 px ≈ łuk 54 px ze wzoru) od y 920 do dołu
  (5.11 wieczór: Mikołaj wyżej, bo opis posta na TikToku/Instagramie zasłaniał twarz);
- głowa wycięta z tła maską Apple Vision, wystająca nad kartę (czubek najwyżej 110 px);
- twarz ~520 px, jej środek na y 1250;
- napisy tych fraz na ~680 px, a dwulinijkowe o pół linii wyżej, **czarne, bez cienia i obrysu** (generator
  robi to sam; 5.11: „na tym tle napisy mogą być kompletnie czarne”).

Nie ustawiaj tym frazom `srodek_y_px` i nie dawaj przybliżeń `kadry`, bo układ je pomija. Karta wchodzi
i schodzi twardym cięciem. Grafika u góry to przebitka `"z": 2` z **przezroczystym** tłem i treścią tylko
w pasie y 40–560 (niżej są napis i głowa) i ma ten pas **wypełniać**: główne elementy 240–320 px
(ikony, kafle), zdjęcia i zrzuty na 400–960 px szerokości, nic ważnego mniejszego niż 120 px. 5.11 Mikołaj:
„ikony są za małe, zobacz, ile jest białej przestrzeni nad moją głową. Tak być nie może”. Po podglądzie obejrzyj klatkę z każdego takiego fragmentu. Sprawdź, że głowa jest
cała i nie ma przy włosach resztek tła, a grafika nie zasłania głowy ani napisu. Gdy generator napisze
„NIE ZNALAZŁEM TWARZY”, podaj w segmencie `"karta": {"skala": …, "lewo": …, "gora": …}` i napisz o tym
w raporcie.

**Styl „Apple” (`presety/apple`) to cały charakter filmu.** Mikołaj chce, żeby było płynnie, sprężyście,
z jabłkowymi rogami i miękkimi cieniami (5.11.2026). Styl zawiera układ „karta z głową” (`preset.uklad =
"karta"`, jak wyżej), a na B-rollu pełny kadr. Zanim zbudujesz grafikę:
1. Przeczytaj w całości `presety/apple/STYL_APPLE.md` i przykłady `presety/apple/przyklady/*.html`.
2. Każdą przebitkę buduj z biblioteki `apple.js`: `<script>{{apple}}</script>` przed skryptem przebitki,
   generator wstawia bibliotekę sam.
3. Ruch rób tylko funkcjami `Apple.*`. Wygląd: klasy `a-karta`, `a-szklo`, `a-pastylka`, `a-ikona`, `a-belka`.
4. Zacznij od najbliższego przykładu (tabela „Z opisu Mikołaja na komponenty”) i wstaw to, co Mikołaj
   opisał albo przypiął.
5. **Bez tekstu w grafice.** Jedyny tekst filmu to napisy Mikołaja (5.11.2026). Słowa, liczby i etykiety
   zastępujesz ikonami, kształtami, zdjęciami, wykresami i belkami `a-belka`. Generator zatrzyma budowę,
   gdy znajdzie tekst w przebitce Apple.
6. Nie dorabiaj ruchu GSAP od zera ani ostrych rogów.
7. Gdy Mikołaj prosi o zdjęcie/obrazek zamiast animacji, zbuduj tę samą scenę i zapisz klatkę snapshotem.
8. **Prawdziwe ikony i logo.** Gdy w opisie pada aplikacja, program, firma albo system (Photoshop, Artcraft,
   GitHub, Windows), pobierz jej PRAWDZIWĄ ikonę: strona producenta (np. getartcraft.com/images/apps/…),
   Wikimedia Commons, simpleicons.org. Wstaw ją `Apple.aplikacja(src, bok)`. Nigdy nie rysuj zamiennika z
   ogólnych ikon (5.11: „nie wziąłeś faktycznie ikon Artcrafta, tylko dałeś mi jakieś defaultowe zdjęcia”).
   Osoba z nazwiska to jej prawdziwe zdjęcie z sieci (profil GitHub/X, prasa), nie sylwetka-zaślepka.
9. **Dźwięki Apple.** Każde ważne wejście w grafice dostaje cichy efekt z `presety/apple/dzwieki/` (tabela
   w STYL_APPLE.md §8) w `plan.dzwieki` (pełna ścieżka do pliku, `od` = czas słowa/wejścia).
10. Napisy na B-rollu Apple (jasna plansza): fraza zaczyna się od `{"kolor": "#000000"}` (czarne, bez cienia).
11. **Prośby z opisu są ważniejsze niż te zasady** (6.11). Napis, o który Mikołaj prosi („nad wideo napis
   Sonnet 4.5”), robisz przez `Apple.napis`. Wideo z linku z opisu leży w `MATERIAŁY/z_linku/` (aplikacja
   pobiera je przed montażem): tniesz je na właściwe kawałki, nigdy nie dajesz pustych kart. Logo: skrypt
   `pobierz_logo.py`.
12. Pliki (plan.json, przebitki) zapisuj narzędziami Write/Edit, nie przez powłokę: 6.11 w powłoce zginęły
   wszystkie polskie znaki w napisach. Po montażu aplikacja porównuje napisy z transkrypcją
   (`kontrola_napisow.py`).

**Styl „Rozmowa” (`presety/rozmowa`) to nakładka na nagranie, nie zasłona.** Mówiący zostaje na pełnym
kadrze (segment w planie jak „ja”, bez `"uklad": "division"`), a szablon rysuje tylko kartę pod jego brodą
(wzór: filmy Kuby Batora, flaga Anglii / logo LM / Haaland / trzy koszulki). Karta pojawia się od START
fragmentu, bez opóźnienia. `broda_y`, `proporcje` i `ogniska` wpisujesz tylko z
`python3 "<APLIKACJA>/presety/rozmowa/pod_twarza.py" <klip> <od> <do> --obrazy <obrazy>` (czasy KLIPU);
gdy skrypt mówi, że nie widać twarzy, napisz o tym w raporcie zamiast stawiać kartę na oko. `tlo: "biale"`
dla produktu na białym tle (koszulka, PNG), `"zdjecie"` dla zdjęcia, flagi, herbu, zrzutu ekranu.
`wyjscie: false`, gdy karta trwa do cięcia (we wzorze znika razem z nim), inaczej `true`. Obraz musi być
wyraźny i bez znaków wodnych, bez tekstu artykułu i bandy reklamowej przy krawędzi (przytnij albo
zamaluj); flaga czy herb najlepiej z Wikimedia (SVG → PNG). Kilka kart obok siebie = pionowe 3:4,
przycięte tak, żeby twarz była na środku: `ogniska` to środek twarzy bohatera na każdym obrazie. Gdy
skrypt ostrzega, że na obrazie jest kilka twarzy, obejrzyj obraz i wpisz środek bohatera ręcznie
(5.11: na radości Nowaka największa była twarz obrońcy Arsenalu). Ruchu, rozmiaru, rogów (24 px) i
miejsca (dół karty tuż nad napisem) nie zmieniaj: ruch zmierzony we wzorze, miejsce i rogi ustawione
z Mikołajem 5.11. Napisy zostają jak zawsze (pod kartą).

**Wyjątek: styl „Migawki” (`presety/migawki`) nie kopiujesz ręcznie.** Przebitkę pisze skrypt,
który też kadruje zdjęcia pod twarz (Apple Vision) i ustawia nametag nad głową:
```
python3 "<APLIKACJA>/presety/migawki/zbuduj.py" --projekt MONTAZ_HF --nazwa <nazwa> \
    --uklad broll|division --podpis "<imię/ksywka>" --start <od> --koniec <do> \
    [--glowne-od <czas słowa, na którym ma wejść główne zdjęcie>] \
    --glowne <zdjęcie na zatrzymanie> <zdjęcie1> <zdjęcie2> … (6–10 zdjęć)
```
- Czasy w czasie nagrania, jak w planie. Wpis do `przebitki` skrypt wypisuje (`"z": 2`).
- `--podpis`: krótko, jak mówi Mikołaj („Lewy”, „Kane”); długie nazwisko robi mały tag.
- Zdjęcia: **jedna postać, twarz dobrze widoczna, najlepiej pionowe albo zbliżenia** (portrety,
  cieszynki, konferencje), min. ok. 1000 px wysokości, kolorowe, bez znaków wodnych. Szukając,
  dodawaj „portrait”/„close up”, Wikimedia Commons ma pionowe zdjęcia na wolnej licencji.
  Zdjęcia poziome z meczu (mała twarz, kilku zawodników) skrypt odrzuci.
- Przeczytaj ostrzeżenia skryptu. „POMINIĘTE” to zdjęcie, które psułoby efekt (twarz za duża,
  za wysoko, za mała rozdzielczość): dobierz inne, aż zostanie min. 6 zdjęć do przeskoków.
  „dwie podobne twarze”: obejrzyj kadr w `assets/migawki/<nazwa>/`, czy to właściwa osoba.
- **Dawaj skryptowi oryginalne zdjęcia. Nie przerabiaj ich sam** (żadnych własnych kadrów 9:16
  z rozmytym tłem, przycinania, powiększania): skrypt sam stawia twarz na środku i dobudowuje
  brakujące tło gładko. Przerobione zdjęcie daje ostry prostokąt krzywo na tle (ESSAM 31.10,
  Mikołaj: „zdjęcia muszą być zawsze w centrum”). Gdy zostaje za mało zdjęć, poszukaj innych
  albo zostaw 3–4 (zdjęcia się zapętlają) i napisz o tym w raporcie.
- Nie zmieniaj potem pliku przebitki ręcznie; przy zmianie zdjęć albo czasów uruchom skrypt
  jeszcze raz. Snapshot: biała klatka na starcie, 2–3 przeskoki, główne zdjęcie.

Bez szablonu (`szablon: null`) obowiązuje to, co niżej.

**`segment.preset` to wzór do odtworzenia, nie luźny nastrój.** Mikołaj wybrał go, bo chce
dokładnie taki efekt jak na wzorze: ta sama scena, materiały, ruch kamery, kolejność kroków
i akcenty. Animacja „w podobnym klimacie” to błąd, a podmiana zdjęcia w starej przebitce
też nie wystarczy. Dla każdego segmentu z `preset`, także w trybie `poprawki`, gdy preset się
zmienił albo przebitka go jeszcze nie odtwarza:

1. Przeczytaj cały `preset.opis` (kroki przebiegu, wygląd, akcenty) i otwórz narzędziem Read
   **każdą** inspirację presetu: `klatki` (arkusz klatek wzoru, czytany wierszami, od lewej)
   i każdy obraz (stopklatki od Mikołaja). Wzór wideo leży w `plik`, więc możesz z niego wyciągnąć
   więcej klatek: `ffmpeg -ss … -i <plik> -frames:v 1 <projekt>/.montaz/narzedzia/wzor_N.jpg`.
2. Wypisz w raporcie, z czego składa się wzór: tło i jego faktura, obiekty, światło i cienie,
   ruch kamery krok po kroku, typografia, akcenty (marker, sznurki, pinezki).
3. Zbuduj przebitkę **od nowa** według tej listy. Do treści dopasuj tylko zawartość (zdjęcia,
   hasła z tego fragmentu). Ruch kamery robisz transformacją całej sceny (scale / translate /
   rotate na kontenerze, ewentualnie `perspective`), tak jak na wzorze.
4. Zrób snapshoty w tych samych fazach co klatki wzoru i porównaj je obok siebie. Jeśli
   ktoś, kto zna wzór, nie rozpoznałby go od razu, poprawiaj dalej. W raporcie napisz, czym
   Twoja wersja wciąż różni się od wzoru.

Gdy preset i notatka segmentu się różnią, notatka mówi, **co** pokazać, a preset **jak**.

- `segment.inspiracje[]` to inspiracje tylko tego fragmentu. Też otwórz każdą narzędziem Read.
  Dla linków do wideo dostajesz `klatki`, czyli arkusz klatek z filmu. Inspiracje segmentu
  są ważniejsze niż presetu.
- Gdy link nie dał się pobrać (`status: "blad"`), masz tylko adres. Napisz to w raporcie,
  nie zgaduj, co było pod linkiem.
- Wzór techniczny przebitki: `INSTRUCTIONS/szablony/przebitka_przyklad.html` (czasy
  `{{t:…}}`). Ruch płynny, bez drżenia, bez dodatkowych ozdobników, o które nikt nie prosił.

## 4. Grafiki i materiały

**Prawdziwe media z sieci, nie atrapy (twarda zasada od 8.11.2026).** Gdy opis prosi o
screen, artykuł, tytuł, wykres, wyniki, sprawozdanie (Financial Statement), zdjęcie albo film
„z internetu”, w grafice jest PRAWDZIWY plik z sieci. W filmie BAŃKA AI zamiast nich były
schematy Apple („karta artykułu” z samym logo, narysowane słupki wyborów, animowana
serwerownia, makieta cennika ChatGPT), a Mikołaj: „nie użyłeś prawdziwych zdjęć z artykułów,
tylko animacji”.

- Zrzut strony / artykułu / wykresu: WebSearch → adres → `python3 zrzut_artykulu.py "<adres>"
  --cel MONTAZ_HF/assets/zrzuty/<nazwa>.png --zaznacz "<zdanie w języku strony>"`. Skrypt
  otwiera stronę w Chrome, zamyka okna cookies i zwraca prostokąty zdania (piksele zrzutu):
  żółty zakreślacz / podkreślenie rysuj dokładnie na nich. Read zrzutu: widać artykuł? Gdy
  paywall albo blokada, weź inny artykuł o tym samym.
- Zdjęcia z artykułów: `zbierz_zdjecia.py`. Nagrania: Wikimedia Commons (API; webm →
  ffmpeg do mp4). YouTube blokuje pobieranie: nie obchodź tego. Gdy nagrania wydarzenia nie
  ma, prawdziwe zdjęcie prasowe tego wydarzenia z artykułu (powolny ruch kamery).
- W stylu Apple prawdziwy plik wchodzi w `a-karta` (jabłkowe rogi, cień); animacja i
  zaznaczenia idą NA niego. Logo marki nad zrzutem może zostać.
- Każdy plik wpisz do `MONTAZ_HF/zrodla.json` (`prosba`, `plik`, `zrodlo` = adres strony,
  `przebitka`). Aplikacja sprawdza to po montażu (`kontrola_zrodel.py`) i odsyła do poprawki.

**Materiały Mikołaja to `segment.media` i `materialy_folderu`.** Mikołaj zwykle nie
przypina plików do fragmentów, tylko wrzuca je do folderu i opisuje w notatce, co z nimi
zrobić („klip z golem z folderu”, „te trzy zdjęcia”). Dlatego na początku pracy:

1. Otwórz narzędziem Read **każdy** `podglad` z `materialy_folderu` (miniatury i arkusze
   klatek), żeby wiedzieć, co jest na każdym pliku. Nazwy plików bywają przypadkowe.
2. Dla każdego fragmentu dobierz pliki według jego `notatka`, `tekst` i `notatka` filmu.
   Notatka mówi, który plik i jak (kolejność, „najpierw klip, potem zdjęcia”). Gdy notatka
   o plikach nie mówi, a któryś pasuje do treści fragmentu, i tak go użyj, bo Mikołaj
   wrzucił go po to.
3. Gdy notatka wskazuje materiały z folderu („w folderze”, „załączyłem”, „moje zdjęcia”), to
   jest ważniejsze niż ustawienie `grafiki`, także przy `tylko_szukaj`. Jeśli takich plików
   nie ma, nie zastępuj ich po cichu znalezionymi w sieci: napisz w raporcie, czego zabrakło.
4. Używaj każdego pliku raz, chyba że notatka mówi inaczej. Wiele fragmentów z tym samym
   zdjęciem wygląda powtarzalnie (twarda zasada: „Zdjęcia w przebitkach” niżej).

`segment.grafiki` mówi, co robić, gdy materiałów Mikołaja brakuje:
- `tylko_moje`: tylko `segment.media` i `materialy_folderu`. Nic nie szukasz.
- `moje_i_szukaj`: najpierw materiały Mikołaja, brakujące dociągasz.
- `tylko_szukaj`: szukasz sam, ale materiały wskazane w notatce mają pierwszeństwo (punkt 3).

Jak używać plików z folderu:
- **Pracuj na `kopia`, nie na `plik`.** Aplikacja już ją zrobiła (w HTML-u przebitki:
  `assets/materialy/<nazwa>`, jak inne pliki z `assets`). Nie kopiuj nic spoza projektu (`cp` z innego folderu
  odrzuca filtr ścieżek) i nie zmieniaj, nie przenoś ani nie usuwaj oryginałów. Przycięte
  fragmenty i wycinki zapisuj obok kopii w `MONTAZ_HF/assets/materialy/`. Gdy jakiś plik
  nie ma `kopia`, czytaj oryginał ffmpeg-iem i zapisz wynik do tego katalogu.
- Wideo: wybierz moment z arkusza klatek (`klatki_czasy`), w razie potrzeby obejrzyj więcej
  klatek (`ffmpeg -ss … -frames:v 1`), i wytnij ffmpeg-iem fragment do H.264 bez dźwięku
  (`-an`), co najmniej tak długi jak scena (LEKCJE §65). Kadruj w przebitce, nie przy cięciu
  (LEKCJE §63). Wypalone napisy i naklejki obcego klipu schowaj kadrem albo przykryj.
  Gdy dźwięk klipu ma być słyszalny, klip wchodzi jako segment (LEKCJE §64).
- Wycinka postaci ze zdjęcia: `npx hyperframes@0.8.193 remove-background`, potem sprawdzenie
  krawędzi jak niżej. Format PNG z przezroczystością obowiązuje wycinki. Zdjęcie użyte jako
  zdjęcie (pełny kadr, ramka, mashup) może zostać JPG-iem.
- W raporcie, przy każdym fragmencie, wypisz, których plików z folderu użyłeś. Wypisz też
  pliki, których nie użyłeś nigdzie.

Szukanie: Wikimedia Commons, oficjalne materiały klubów, związków i firm, a dla bieżących
tematów (np. nowy zawodnik) artykuły portali sportowych. Pobrane pliki zapisuj w
`MONTAZ_HF/assets/materialy/`, a źródło (adres strony) każdego pliku wpisz do raportu.

**Grafika nie może być poucinana.** Cały obiekt mieści się w kadrze: sprawdź, czy
nieprzezroczyste piksele nie dotykają krawędzi pliku. Gdy `segment.png` to `png`:
plik PNG z kanałem alfa i przezroczystym tłem (sprawdź Pillow: tryb `RGBA` i
przezroczyste rogi). Odrzuć grafikę, która tego nie spełnia, i szukaj dalej. Gdy
`dowolne`: każdy format, ale nadal nieucięty.

### Notatka do fragmentu = najwyższy priorytet (1.11)

To, co Mikołaj wpisze w notatce do fragmentu, jest ważniejsze niż styl, zasady ogólne i Twoje pomysły.
Konkretna rzecz w notatce to dokładnie ta rzecz. Przykład: „złota karta Bartka Nowaka w FIFIE” to obrazek
karty z gry, a nie zdjęcie piłkarza. Takie karty są na fut.gg, futbin, futwiz i ea.com (ratings).
`zbierz_zdjecia.py` z adresem strony gracza pobiera kartę.
- Szukasz tego, o co prosi notatka, aż znajdziesz (kilka haseł, kilka stron). Nie podmieniasz po cichu
  na coś „podobnego”.
- Jeśli mimo to nie ma: **pierwsze zdanie podsumowania** mówi, której notatki nie spełniłeś i czego
  brakuje („k3: nie znalazłem złotej karty — wrzuć obrazek do folderu”). Nie chowaj tego w środku.
- W raporcie tabela: każdy fragment z notatką → co zrobiłeś → spełnione TAK/NIE.

### Zdjęcia w przebitkach — twarde zasady (1.11, film o Nowaku: „to jest jakiś dramat”)

**Mała karta pod brodą (10.11, KRAKÓW: „zdjęcie nachodzi na twarz… niech zajmuje szerokość, ale wysokości
nie”, „rogi są za mało zaokrąglone, zobacz na przykładach”).** Karta ze zdjęciem w stylu dialogowym ma
stałą ramkę `width` + `height` w px, `object-fit: cover` i `object-position` na najważniejszy fragment.
Góra karty jest co najmniej 40 px pod brodą: za wysokie zdjęcie przycinasz na wysokość, szerokość zostaje
(np. 860×420). Pionowe zdjęcie też idzie w poziomą ramkę. Rogi `border-radius` to co najmniej 4,5 %
krótszego boku (420 px → 19–23 px), jak w `timeforfootball/EXAMPLES`. `kontrola_przebitek.py` (zasada 10)
sprawdza oba warunki.

**Migawki i zdjęcia osoby (5.11, Ronaldo: „brakuje zdjęć, jakiś posąg”).** Na zdjęciu osoby jest ta osoba,
nie jej pomnik, popiersie, mural, figura woskowa ani grafika. Migawki: co najmniej 7 RÓŻNYCH zdjęć (różne
lata, stroje, mecze), przy długiej migawce więcej; dwa przycięcia tego samego zdjęcia to jedno zdjęcie.
Bierz plany średnie (cała głowa, ramiona, miejsce nad głową), nie ciasne zbliżenia; co `zbuduj.py` pominie
(„POMINIĘTE”), zastąp innym zdjęciem, zamiast zostawić mniej. Zdjęć z miniaturki filmu nie używasz.
Scena „zapłakany” = widać łzy albo płacz, nie sama poważna mina.

**Kadr na twarz (5.11, Ronaldo).** Zdjęcie w ramce przycinane przez `object-fit: cover` (pionowe zdjęcie
w poziomej ramce Division) tnie od środka, więc głowa odpada: 3 zdjęcia Ronaldo wyszły bez twarzy. Każdy
taki obraz dostaje `object-position` ustawione na twarz (środek twarzy z `presety/rozmowa/pod_twarza.py
--obrazy`, ok. 38% wysokości okna) i sprawdzasz go na snapshocie. Ucięta głowa = błąd jak ucięta wycinanka.

Na cały film o Nowaku poszły DWA „zdjęcia”, oba wycięte z miniaturki filmu, wstawione do 9 przebitek.
Wycinanka miała proste cięcia i schodek. Pod animację obserwowania trafiła jeszcze wycinanka.
Mikołaj: „tu muszą być inne zdjęcia”. Dlatego:

0. **Na zdjęciu osoby jest NA PEWNO ta osoba (4.11 PZPN: przy „polityka polityką” poszła wycinka
   Macieja Skorży jako „Kulesza”, a na arkuszu Kuleszy był też Boniek).** Artykuł o kimś ma też zdjęcia
   innych ludzi (trenerzy, kandydaci, działacze, piłkarze), więc **nie bierz wszystkich obrazków
   z artykułu**. Zanim użyjesz zdjęć osoby: (a) weź zdjęcie wzorcowe z jej nazwiskiem w nazwie pliku
   albo podpisie (Wikimedia „Imię_Nazwisko.jpg”, oficjalna strona), (b) zrób arkusz: wzorzec obok
   KAŻDEGO kandydata, (c) Read arkusza i odrzuć każdą twarz, która nie jest tą osobą, także gdy
   „chyba podobna”. Wątpliwe = odrzucone. W raporcie przy każdej przebitce z osobą napisz, że
   sprawdziłeś tożsamość na arkuszu.
1. **Scena o wydarzeniu pokazuje zdarzenie, nie ludzi (4.11 PZPN: „klipy wojenne, a nie zdjęcia
   żołnierzy, ma być jakiś czołg”).** Wojna: czołgi, wyrzutnie, wybuchy, zniszczenia, kolumny wojska;
   stadion: trybuny, oprawa; katastrofa: skutki. Portret żołnierza czy kibica to nie scena wojny ani
   meczu. Na tablicy i Instaxie ustaw wtedy `const temat = "zdarzenie"` (kontrola nie wymaga twarzy,
   ale odrzuca portrety). Gdy mowa jest o osobie, zostaje `"osoba"`.
1. **Każda przebitka = inne zdjęcia.** To samo zdjęcie (też przycięte, wycięte z tła, przerobione) nie
   wraca w innej przebitce filmu. Na początku pracy policz miejsca na zdjęcia w całym filmie (tablica
   3–5, Instax 6, Migawki 5–8, Gazeta 1, Paper PNG 1–3, Division 1–2) i **zbierz co najmniej tyle
   różnych prawdziwych zdjęć**. Szukaj szeroko (Wikimedia, strona klubu i ligi, artykuły portali,
   relacje meczowe, różne sezony i sytuacje: mecz, radość, portret, trening). Nie przestawaj na 2–3.
2. **W jednej przebitce każde miejsce = inne zdjęcie.** Oryginał i jego wycinka to to samo zdjęcie.
3. **Wycinanka tylko z całą postacią w kadrze** (bez prostych cięć z lewej, prawej i u góry). Zdjęcie,
   na którym postać jest ucięta, bierzesz w pełnym kadrze (Gazeta, tablica, Instax), nie jako wycinankę.
4. **Animacja Mikołaja (obserwowanie, `plan.obserwuj`) to cały ten fragment.** Bez przebitki pod nią.
   Notatka prosi o animację → jest animacja. Notatka prosi o zdjęcie → jest zdjęcie. Nigdy oba.
   **Awatar w tej animacji to zawsze profilowe kanału** z `INSTRUCTIONS/marka/` (`awatar_tff.jpg`:
   Time for Football TV; `awatar_tfm.png`: Time for Marketing). Nigdy kadr z nagrania ani zdjęcie Mikołaja
   z folderu. Ustaw `plan.obserwuj.kanal` („tff” albo „tfm”). `zbuduj_rolke.py` i tak bierze plik z `marka/`
   (2.11, Diomande: w kółku była klatka z filmu z połową twarzy, „to wygląda jak moje profilowe?”).
5. **Miniaturka filmu (`miniaturka*.png`) nie jest materiałem.** Nie wycinaj z niej postaci.
6. **Nie usuwaj przebitek i nie zmieniaj stylu, który wybrał Mikołaj**, żeby obejść brak zdjęć (1.11:
   tablica, Instax i Gazeta zniknęły z filmu, „żeby kontrola przeszła” — to gorsze niż powtórka).
   Gdy naprawdę brakuje zdjęć: zrób przebitki ze zdjęciami, które masz (bez powtórek tam, gdzie się da),
   a w raporcie i w podsumowaniu napisz wprost: ilu zdjęć brakuje, do których fragmentów, i poproś
   Mikołaja, żeby wrzucił je do folderu filmu. Szukaj też: `python3 "<APLIKACJA>/budowa_stylu/szukaj_zdjec.py"
   --szukaj "<imię nazwisko>" --cel MONTAZ_HF/assets/materialy/_szukaj` (Wikimedia Commons).

**Skąd brać dużo zdjęć.** Wyszukiwarki grafik (Bing, DuckDuckGo, Google) blokują pobieranie, więc tak
nie szukaj. Zrób kilka razy WebSearch z różnymi hasłami (relacje z meczów, wywiady, transfer, gol z X,
galeria klubu, strona ligi) i daj adresy artykułów do skryptu:
`python3 "<APLIKACJA>/zbierz_zdjecia.py" --cel MONTAZ_HF/assets/materialy/_kandydaci --strony <adres> <adres> … [--commons "Imię Nazwisko"]`.
Skrypt pobiera zdjęcia z artykułów, pomija duplikaty, liczy twarze i robi arkusz `arkusz.jpg` do obejrzenia (Read).
Dokładaj strony, aż masz zapas: min. tyle zdjęć, ile miejsc w filmie, plus kilka.
- **Sprawdź, że to ten człowiek** (twarz, numer, koszulka klubu). Wikimedia zwraca też imienników:
  1.11 pod „Bartosz Nowak” był muzyk.
- **Wycinanka = zdjęcie z jedną twarzą** (na arkuszu „twarze: 1”) i całą postacią. Sceny z kilkoma
  piłkarzami dawaj w pełnym kadrze (tablica, Instax, Gazeta), nigdy jako wycinankę.

**Sprawdzenie (obowiązkowe, przed raportem):**
`python3 "<APLIKACJA>/kontrola_przebitek.py" "<projekt>"`. Rozpoznaje te same zdjęcia po treści, nie po
nazwie. Powtarzaj poprawki, aż wypisze OK. Aplikacja uruchamia ją też sama po Twojej pracy i odsyła
Ci błędy.

## 5. Budowa i podgląd

`<projekt>/MONTAZ_HF` już istnieje: szkielet HyperFrames zakłada aplikacja. Twoja praca
to `MONTAZ_HF/plan.json` (+ `MONTAZ_HF/przebitki/*.html`) i zbudowanie projektu:

```bash
python3 "<INSTRUCTIONS>/scripts/zbuduj_rolke.py" "<projekt>/MONTAZ_HF/plan.json"
npx hyperframes@0.8.193 snapshot "<projekt>/MONTAZ_HF" --at 0.5,3.2,7.9 --no-end
```

- `plan.json`: `"wynik": "../<NAZWA>_9x16.mp4"`, czyli gotowy film ląduje w folderze projektu.
- Snapshoty w kluczowych momentach (wejście każdej przebitki, każdego division, każdego
  zdjęcia). Obejrzyj klatki: napisy nie na ustach, grafiki całe, nic nie wychodzi za kadr.
- **Podgląd renderuje aplikacja**, gdy skończysz (`zbuduj_rolke.py --podglad`, 30 kl/s,
  do `MONTAZ_HF/out/podglad.mp4`). Możesz go zrobić sam tym samym poleceniem. **Nie rób
  renderu finalnego** (`--render`), bo robi go aplikacja na prośbę Mikołaja.
- Tryb `poprawki`: wprowadź `uwagi`. Jeśli segmenty (cięcia) się nie zmieniły, buduj
  z `--bez-ciecia`, bo tak jest szybciej.
- **Odsłuch cięć (obowiązkowy, 1.12).** Po każdej zmianie cięć zrób podgląd (`--podglad`) i uruchom
  `python3 "<APLIKACJA>/odsluch_ciec.py" "<projekt>"`. Każdy punkt z „PROBLEMY” poprawiasz, zanim skończysz:
  UCIĘTA GŁOSKA = przesuń granicę do ciszy (cała głoska albo wcale), URWANY DŹWIĘK = tnij tam, gdzie słowo
  samo wygasa, albo daj segmentowi `"wygas_s": 0.05`, UCIĘTA/CICHA SAMOGŁOSKA = weź całe słowo (najlepiej
  z innego podejścia, gdzie mówi je płynnie), PRZERWA = skróć, ODSZUMIANIE ZJADŁO MOWĘ = `"odszumianie": false`
  w tym segmencie. Przeczytaj też „Tekst podglądu” z zaznaczonymi cięciami (│): każde zdanie przez cięcie musi
  brzmieć jak jedno zdanie. Granice szukaj w obwiedni dźwięku co 10 ms, nie w czasach Whispera.
- Przyspieszonego obrazu (setpts/atempo) nie zostawiaj na twarzy: chowaj go pod b-rollem (LEKCJE §106).
- **Percepcja zamiast zgadywania z tekstu (1.12).** Czasy słów z mapy mowy/Whispera mijają się z dźwiękiem
  (do 0,5 s), a Whisper dokleja „eee” i powtórzenia do słów. Przed każdym cięciem:
  `python3 "<INSTRUCTIONS>/scripts/percepcja/wyrownaj_slowa.py" "<nagranie>" --napis "<słowa>" --od S --do S --tekst`
  (czasy z modelu akustycznego) i na sklejce `--sprawdz` (DŹWIĘK SPOZA TEKSTU = wytnij). B-roll z filmu:
  `python3 "<INSTRUCTIONS>/scripts/percepcja/obraz.py" "<wideo>" --tekst --arkusz "<projekt>/.montaz/arkusz.jpg"`
  i obejrzyj arkusz — bierz tylko ujęcia „akcja” pasujące do zdania, kadr 9:16 z `kadr_9x16_x`. Opis: README.md
  w tym folderze.

### Polecenia w tle

Masz tylko te polecenia: `python3`, `ffmpeg`, `ffprobe`, `npx hyperframes@0.8.193`,
`curl`, `mkdir`, `ls`, `cp` (i narzędzia Read/Write/Edit/Glob/Grep/WebSearch). Inne
Claude Code odrzuci bez pytania, więc:
- pełne ścieżki w cudzysłowach; **bez zmiennych powłoki** (`P=…; "$P/…"`), bez
  `cd … && …`, bez potoków do innych programów;
- pomocniczy skrypt (np. sprawdzenie PNG Pillowem) zapisz jako plik
  `<projekt>/.montaz/narzedzia/*.py` i uruchom `python3 plik.py`.

## 6. Raport

Na koniec nadpisz `<projekt>/.montaz/raport.md` (po polsku, krótko):
- co zrobione, z czasami w gotowym filmie;
- czego nie zrobiono lub co jest niepewne (np. link się nie pobrał, nie znalazłem
  grafiki PNG bez ucięcia, więc użyłem…);
- skąd są pobrane grafiki.

Ostatnia wiadomość = 2–3 zdania podsumowania (aplikacja pokazuje ją Mikołajowi).

## Zasady

- Nie usuwaj plików Mikołaja. Nie ruszaj innych projektów w `ANIMATIONS`.
- Nie zmieniaj decyzji ze zlecenia (typów, kolejności). Jeśli coś jest technicznie
  niemożliwe, zrób najbliższą wersję i napisz to w raporcie.
- Nie zmieniaj plików w `INSTRUCTIONS` (skrypty, `LEKCJE.md`, style). Techniczną lekcję z montażu
  (obejście skryptu, pułapka narzędzia) wpisz do raportu w sekcji „Propozycje do LEKCJE.md”.
  Lekcje z feedbacku Mikołaja aplikacja dopisuje do `LEKCJE.md` sama po każdych poprawkach
  (17.11: „za każdym razem, gdy daję Ci feedback, masz aktualizować swoją wiedzę”). Dlatego
  czytaj `LEKCJE.md` do końca: najnowsze wpisy „Feedback z aplikacji” są na samym dole.
