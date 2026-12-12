# Lekcje — błędy, które już się zdarzyły

Czytaj przed każdym montażem. Każdy punkt to realny błąd z realnej rolki,
z objawem, przyczyną i tym, co robić.

## 1. Obraz położony na bok

**Objaw:** cały film obrócony o 90°.
**Przyczyna:** telefon zapisuje pion jako 1920×1080 z `rotation=-90`;
ffmpeg stosuje obrót sam przy dekodowaniu, a dodatkowe `transpose=1`
obróciło obraz drugi raz.
**Rób tak:** sprawdź `ffprobe -show_entries stream_side_data=rotation`.
Do cięcia wystarczy `scale=1080:1920`. Nigdy `transpose`.

## 2. Cięcia w środku zdania i napisy nad ciszą

**Objaw:** ucięta końcówka słowa, napis „OSKAR" wisi nad ciszą.
**Przyczyna:** Whisper `small` dzieli nagranie na 7-sekundowe paczki i
rozkłada słowa równo w każdej — znaczniki są zmyślone. „Oskar" dostał 0,00 s,
a mowa zaczynała się na 1,46 s. Cięcie na 2,8 s wypadło w środku mowy.
**Rób tak:** `scripts/mapa_mowy.py` (Parakeet + obwiednia głośności).
Granice cięć zawsze z fragmentów mowy, nigdy z samych znaczników słów.

## 3. HyperFrames po cichu wraca do Whispera

**Objaw:** `--engine parakeet --language pl` daje wynik z Whispera.
**Przyczyna:** przy `--language` HyperFrames sprawdza, czy Parakeet „pokrywa"
język, i bez ostrzeżenia przełącza się na Whispera.
**Rób tak:** Parakeet bez `--language` (sam wykrywa język). Sprawdzaj
`"engine"` w podsumowaniu — `mapa_mowy.py` przerywa, jeśli to nie Parakeet.

## 4. Parakeet też się myli — ale przewidywalnie

**Objaw:** napisy minimalnie przed albo po słowie.
**Przyczyna:** czasy na siatce 80 ms; pierwsze słowo po ciszy startuje do
0,35 s za wcześnie; ostatnie słowo przed pauzą ma przeciągnięty koniec;
pojedyncze słowa bywają 0,1–0,2 s za późno („razy": 20,72 → faktycznie 20,53).
**Rób tak:** wewnątrz zdania ufaj Parakeetowi (±0,1 s), pierwsze słowo i
słowa po pauzach dociągaj do obwiedni (robi to skrypt), resztę sprawdź na
`mapa_mowy.png`. **Nie** dociągaj do każdego dołka obwiedni — łapie się
wtedy dołki między sylabami (próbowane, zepsuło „z nową").

## 5. Napisy i zdjęcia nawarstwiają się w renderze

**Objaw:** podgląd poprawny, a w gotowym MP4 wszystkie frazy naraz.
**Przyczyna:** render z `<video>` chodzi w trybie zrzutów ekranu i przy
przewijaniu do przodu nie zwija okien `data-start`/`data-duration` klipów
w podkompozycjach.
**Rób tak:** widocznością fraz i zdjęć steruj jawnie z osi czasu
(`tl.set(el, {opacity:1}, start)` / `{opacity:0}, koniec`). Generator tak
robi. Zawsze oglądaj klatki z **gotowego pliku**, nie tylko podgląd.

## 6. Zdjęcia zasłaniają usta

**Objaw:** przebitka wchodzi na brodę i usta.
**Przyczyna:** wymiary zdjęć z przykładów działają przy planie średnim.
Bliskie selfie ma brodę ~1060–1100 px, tam gdzie w przykładach jest góra
zdjęcia.
**Rób tak:** podgląd każdego zdjęcia przed renderem. Przy bliskim kadrze w
`plan.json → styl`: `zdjecie.max_wys_px` ~280, `napis.srodek_pierwszej_linii_px`
~1470, a gdy stoi zdjęcie — kadr 1,0 (przybliżenie obniża twarz).

## 7. Zła treść napisu

**Objaw:** napis „ZNOWU MA KONTUZJĘ", a padło „z nową kontuzją".
**Przyczyna:** tekst zrekonstruowany z błędnej transkrypcji Whispera.
**Rób tak:** tekst z Parakeeta; gdzie niepewny — pytaj. Nie wymyślaj słów.

## 8. Za duże napisy

**Objaw:** napisy wyraźnie większe niż w przykładach.
**Przyczyna:** rozmiar fontu dobrany na oko (82 px) zamiast z wysokości
wersalika (59,5 px ÷ 0,86 = 69 px).
**Rób tak:** rozmiar zawsze z wysokości wersalika — liczy to generator.

## 9. Zła animacja napisów i zdjęć

**Objaw:** cała fraza wskakuje naraz z przyskokiem; zdjęcia jako kartki z
białą ramką, flagą i obrotem.
**Przyczyna:** animacja zgadnięta, nie zmierzona. Próbka klatek trafiła w
moment, gdy napis już stał.
**Rób tak:** animacje tylko ze `STYL.md`. Mierząc nowy przykład — najpierw
znajdź moment zmiany (różnica klatek), dopiero potem wycinaj klatki 60 kl/s.

## 10. Pełny dysk

**Objaw:** render odmawia startu („Low disk space").
**Przyczyna:** dysk zapełniony w 99%; modele i środowiska zajmują GB.
**Rób tak:** `df -h` przed renderem; render 10 s w 60 kl/s potrzebuje
~0,5 GB tymczasowo. Modele (Parakeet 640 MB) trzymaj, ale nie instaluj
dodatkowych bez potrzeby.

## 11. Ciche nagranie

**Objaw:** gotowy film na −28 LUFS.
**Rób tak:** generator mierzy głośność wszystkich wybranych segmentów razem
i nakłada **jedno** wzmocnienie do −16 LUFS plus limiter. Nie normalizuj
segmentów osobno — skakałaby głośność między cięciami.

## 12. Film wychodzi w HDR

**Objaw:** gotowy plik to HEVC 10-bit BT.2020 (HLG), a przykłady to H.264
SDR; na Macu wygląda jaśniej niż na Instagramie i zwykłych ekranach.
**Przyczyna:** iPhone nagrywa w HDR (HLG). HyperFrames widzi HDR w źródle i
sam przełącza wynik na HDR („HDR auto-promotion" w logu).
**Rób tak:** render zawsze z `--sdr` (generator tak robi). Mapowania
HDR→SDR w ffmpeg nie rób — ten build nie ma `zscale` ani `libplacebo`,
a sam `tonemap` bez nich daje złe kolory. Chrome w HyperFrames mapuje dobrze.
Sprawdź po renderze: `ffprobe … color_transfer` nie może być `arib-std-b67`.

## 13. Cisza w większości filmu

**Objaw:** `hyperframes audio` pokazuje ciszę od 0,7 s do końca; segmenty
2 i 3 mają −91 dB.
**Przyczyna:** przy `-ss` **po** `-i` ffmpeg filtruje cały plik od zera i
dopiero potem odrzuca początek. `afade=t=out:st=6.668` liczył się więc od
początku nagrania i wyciszył wszystko po 6,7 s pliku — czyli cały segment
od 14,30 s. `asetpts=PTS-STARTPTS` tego **nie** naprawia (sprawdzone).
**Rób tak:** `-ss` **przed** `-i` — znaczniki startują od zera, a przy
przekodowaniu cięcie i tak jest dokładne co do klatki (generator tak robi). Po wycięciu sprawdź każdy segment:
`ffmpeg -i seg.mp4 -af volumedetect -f null -` — średnia nie może być −91 dB.

## 14. Fałszywy alarm kontroli zgodności

**Objaw:** kontrola zgłasza „JAK" i „ŻE" jako 0,12–0,14 s za wcześnie.
**Przyczyna:** detektor szukał skoku głośności o 15 dB, czyli samogłoski.
Słowa na miękką spółgłoskę (j, ż, w, z, l, m, n) zaczynają się cicho —
samogłoska przychodzi 0,1–0,15 s po początku słowa.
**Rób tak:** początek słowa = pierwszy wzrost o ≥ 5 dB po dołku (tak liczy
`kontrola.py`). Zanim poprawisz czas słowa po alarmie — obejrzyj obwiednię.

## 15. Wyprany, „czarno-biały" obraz po zamianie HDR → SDR

**Objaw:** gotowa rolka jaśniejsza i szarawa w porównaniu z tym, jak nagranie
wygląda w telefonie. Użytkownik: „nie chcę czarno-białego vibe'u, nie zmieniaj
filtru".
**Przyczyna:** `render --sdr` w HyperFrames mapuje HDR (HLG z iPhone'a) przez
Chrome. Zmierzone na PIETUSZEWSKI względem mapowania Apple: **+59% jasności,
−33% nasycenia**. HyperFrames sam ostrzega w logu, że wychodzi inaczej.
`avconvert` robi poprawne SDR, ale jego presety H.264 obcinają do 30 kl/s.
**Rób tak:** segmenty z HDR tnij przez `scripts/sdr_apple` (AVFoundation,
mapowanie Apple, 60 kl/s) — generator robi to sam, gdy wykryje HLG/PQ.
Kolor nagrania to dla użytkownika „filtr" i **ma zostać jak w telefonie** —
nie koryguj, nie rozjaśniaj, nie desaturuj bez wyraźnej prośby.

## 16. Wykrywanie HDR po cichu nie działało

**Objaw:** segmenty z iPhone'a wychodziły z `arib-std-b67`, w logu brak
linii o mapowaniu Apple.
**Przyczyna:** `ffprobe … -of csv=p=0` zwraca `arib-std-b67,` — z przecinkiem
(pusta kolumna danych bocznych); porównanie z `"arib-std-b67"` zawsze
fałszywe. (To znaczy, że PIETUSZEWSKI też poszło przez Chrome.)
**Rób tak:** `split(",")[0]`. Generator ma teraz strażnika: segment z HDR
po cięciu musi być w bt709, inaczej przerywa.

## 17. `hyperframes init` odmawia

**Objaw:** „Directory already exists and is not empty".
**Rób tak:** init **przed** zapisaniem czegokolwiek do `MONTAZ_HF`
(mapy mowy, plan). Gdy już za późno: init do katalogu tymczasowego i
przenieś `index.html`, `hyperframes.json`, `package.json`, `meta.json`,
`CLAUDE.md`, `AGENTS.md`.

## 18. Kolizje liter w napisach edytorskich

**Objaw:** drobna linia nachodzi na wydłużenia słowa-klucza („tego całego"
na „claude'a"), dopowiedzenie na ogonek „p" w kursywie, napis na linii sufitu.
**Rób tak:** po każdej zmianie planu podgląd każdej frazy w chwili, gdy
stoi w całości, wycinek samego pasa napisów w powiększeniu. Odstępy
poprawiaj `dy` o 20–30 px — zmiana o 10–15 px jest na podglądzie
praktycznie niewidoczna. Sprawdzaj też tło za napisem (linie, krawędzie).

## 19. Kontrola synchronizacji mierzyła poprzednie słowo

**Objaw:** `kontrola.py` zgłaszała 22 słowa, z czego połowa fałszywie:
okno ±0,18 s sięgało do startu poprzedniego słowa („nie" dostawało start
„jeżeli").
**Rób tak:** okno detektora jest teraz przycięte do przedziału między
sąsiednimi słowami (`lewo + 0,04`, `prawo − 0,02`). Zostające zgłoszenia
sprawdzaj na obwiedni co 20 ms. Fałszywe bywają słowa na spółgłoskę
cichą: s/z/sz (szum), m/n (nosowa), oraz start na zwarciu p/t/k. Wtedy
głos „rośnie" dopiero na samogłosce. ±0,09 s na takim słowie zostaw.

## 20. Parakeet na długim nagraniu gubi słowa

**Objaw:** w napisie „zwykły czat do plików", a mówione było „czat
**z dostępem** do plików". Parakeet w transkrypcji całego 2-minutowego
pliku wchłonął dwa słowa w „czat" (79,13–80,17, czyli 1 s na jedno słowo).
**Rób tak:**
- Słowo dłuższe niż ~0,5 s w mapie mowy to sygnał ostrzegawczy.
  Przetranskrybuj sam wycinek (2–3 s): `ffmpeg -ss … -t … k.wav` i
  `npx hyperframes transcribe k.wav --engine parakeet`.
- Po renderze przetranskrybuj **gotowy MP4** i porównaj tekst z napisami
  słowo po słowie. To łapie każdy brak.

## 21. Fragment mowy zaczynał się od oddechu

**Objaw:** segment „Claude Cowork" startował 0,3 s przed pierwszą sylabą.
Wdech (−60 dB przy szumie −75) przekroczył próg fragmentu (szum + 15 dB).
Na ekranie był martwy moment, a napis pojawił się za wcześnie.
**Rób tak:** dla każdego segmentu sprawdź, po ilu sekundach od `od`
obwiednia pierwszy raz przekracza −45 dB. Jeśli po więcej niż ~0,1 s,
przesuń `od` na 0,06 s przed ten moment. Przesuń też pierwsze słowo i
zdjęcie, które na nim wchodzą.

## 22. Grafiki „wskakiwały" (feedback do CLAUDE W 4 KROKACH)

**Objaw:** użytkownikowi nie podobało się, że grafiki pojawiają się, „nie
wjeżdżają ładnie": nie powiększały się powoli i nie malały na wyjściu.
Zmierzone wejście z przykładów TFF (0,18 s) i twarde wyjście wyglądały
przy edytorskim stylu za ostro.
**Rób tak:** w stylu edytorskim działają `edytorski.zdjecie` w `styl.json`
(SKILL §5). Wyjście kończy się na `do` zdjęcia. Jeśli `do` wypada na
cięciu, grafika maleje jeszcze przed cięciem.

## 23. Trzęsąca się kamera → przebitka, nie przycinanie

**Objaw:** w hooku („bardzo prosto ci to wytłumaczę") kamera się trzęsła.
**Rób tak:** nie wycinaj zdania, tylko zakryj obraz przebitką (SKILL §5b),
bo mowa jest potrzebna. Wcześniejszą zmianę kadru tuż przed przebitką
usuń (tu 30,08 s), bo inaczej na 5 klatek przed przebitką mignie skok kadru.

## 24. Render padł: brak miejsca na klatki

**Objaw:** „Disk capture may need ~2348 MB of temporary frame storage… only
985 MB is free". Przy kilku wątkach HyperFrames zapisuje każdą klatkę na
dysk, co daje ok. 60 MB na sekundę filmu 1080×1920.
**Rób tak:** generator sam przełącza się na `--workers 1`, gdy wolnego
miejsca jest mniej niż ok. 1,5× tyle. Jeden wątek przesyła klatki prosto do
enkodera: jest wolniej, ale się mieści. Własne pliki tymczasowe (venv,
testy) usuwaj od razu po użyciu.

## 25. Kilka klipów: kolejność filmu = kolejność przesunięć

**Objaw:** generator sortuje segmenty po `od`, więc kolejność w filmie
wynika z przesunięć, a nie z kolejności w `segmenty`.
**Rób tak:** przesunięcia nadawaj klipom w kolejności, w jakiej mają iść w
filmie (+1000 wstęp, +2000 pierwszy temat…), nie według numerów plików.

## 26. Porównania i grafiki na cały film = jedna przezroczysta przebitka

W rolce ZŁOTA PIŁKA porównania (dwie karty, „VS", procenty, podświetlenie
wygranego) i karta subskrypcji to jedna kompozycja `przebitki/porownania.html`
na cały film (`od` = start, `do` = koniec), z czasami `{{t:…}}`. Tło
przezroczyste, więc nagranie i napisy są widoczne. Wzór:
`szablony/porownania_przyklad.html`.
**Uwaga:** GSAP 3 nie animuje `className`. Podświetlenie ustawiaj
właściwościami (`color`, `textShadow`).

## 27. Gotowy plik głośniejszy niż cel

**Objaw:** w rolce ZŁOTA PIŁKA cięcie celowało w −16 LUFS, a gotowy MP4
miał −13,9 LUFS. Mowa była bliżej mikrofonu i bardziej skompresowana,
miksu efektów było mało.
**Rób tak:** zawsze czytaj LUFS z `kontrola.py` na gotowym pliku. Jeśli
wychodzi poza −15…−17, przesuń `glosnosc_lufs` w planie o różnicę i wytnij
ponownie (bez `--bez-ciecia`, bo wzmocnienie nakłada się przy cięciu).

## 28. Jedno słowo naraz wymaga dokładniejszych czasów

**Objaw:** w stylu Division każde słowo zastępuje poprzednie, więc rozjazd 0,1 s widać od
razu. Po pierwszym renderze `kontrola.py` zgłosiła 20 słów (0,08–0,18 s).
**Rób tak:** po pierwszym renderze przesuń zgłoszone słowa o zmierzoną różnicę (głos −
napis) i wyrenderuj ponownie. Zostające zgłoszenie sprawdź na obwiedni. Detektor myli się
po wielosylabowym imieniu: przy „Alexia, jak" złapał sylabę „-ksja" jako start „jak".

## 29. Pusta górna połówka

**Objaw:** w Division górna połówka stała pusta przez 1,5–3 s na wstępach zdań („Bo
spójrzcie…", „I co ciekawe…").
**Rób tak:** każda scena musi mieć coś na ekranie od pierwszego słowa. Przedłuż poprzednią
scenę albo pokaż pierwszy element sceny (herb, tytuł) od razu, a resztę na słowach-kluczach.


## 30. Błysk na każdym cięciu (pierwsza klatka eksportu Apple)

**Objaw:** na każdym cięciu nagrania jedna klatka była ~30 poziomów jaśniejsza.
`sdr_apple` (AVAssetExportSession) oddaje pierwszą klatkę bez pełnego mapowania tonów.
**Rób tak:** generator eksportuje od 2 klatek wcześniej i te klatki pomija przy cięciu
(`zapas` w `wytnij`). Sprawdzisz to tak: średnia jasność pierwszych klatek `seg_N.mp4`
ma być równa.

## 31. Drugi „pop" tego samego elementu psuł pierwszy

**Objaw:** napis „DRUGIE MIEJSCE W RANKINGU" był za mały. Późniejszy `fromTo` (pop na
„napastnikami") z `immediateRender` ustawił skalę 0,6 już od początku osi czasu.
**Rób tak:** kolejne animacje tego samego elementu rób z `immediateRender: false` albo
podawaj pełny stan (`scale: 1`) w pierwszej animacji.

## 32. Pusta ściana nad głową w układzie Division

**Objaw:** w dolnej połówce nad czubkiem głowy zostawał pas pustej ściany; użytkownik:
„jak ja mam tę swoją dolną część, to nie może być pustych przestrzeni nade mną".
**Przyczyna:** jedno `zrodlo_y0` dla całej rolki. Między ujęciami głowa wędruje —
w tej rolce czubek siedział raz na 283 px, raz na 499 px (różnica ponad 200 px).
**Rób tak:**
- `zrodlo_y0` podawaj **osobno dla segmentu** (`segmenty[].zrodlo_y0`, generator to umie);
- zmierz czubek głowy co ~0,35 s w obrębie segmentu i weź `min + 0,3 × (max − min)` —
  przy jego najwyższej pozycji ucina się trochę włosów, przy najniższej zostaje wąski pas;
- **włosy mogą być lekko ucięte**, pod warunkiem że szew ma miękkie przejście (§33);
- w Division **nie dawaj przybliżeń `kadry`** — przy tak ciasnym kadrze każde zbliżenie
  podnosi głowę i zjada czubek. Rytm niosą zmiany w górnej połówce.

## 33. Twarda krawędź na szwie

**Objaw:** widać ostrą linię między nagraniem a górną połówką, a przy uciętych włosach
wygląda to na błąd, nie na zamysł.
**Rób tak:** `#brzeg` to nie 26-px kreska, tylko ciemny gradient ~150 px schodzący **w dół,
na nagranie** (`rgba(18,13,7,.46)` → przezroczysty), a `#cien` nad szwem zaczyna się
odpowiednio wyżej, żeby oba przechodziły w siebie płynnie. Ciemny, nie jasny — pod spodem
stoi biały napis i musi zachować kontrast.

## 34. Widać, że wycinanka jest ucięta

**Objaw:** użytkownik: „wziąłeś zdjęcie Lewandowskiego, które jest kompletnie ucięte —
ma ucięte ręce i tułów… to jest dramat".
**Przyczyna:** kadr pod wycinanie obcinał ręce w połowie, a wycinanka stała na środku
kolumny, więc amputacja była na widoku.
**Rób tak:**
- po wycięciu **sprawdź, których krawędzi dotyka maska** (alfa w pasie 3 px przy każdym
  brzegu) — to jedna linijka i od razu wiadomo, czy coś jest ucięte;
- cięcie **w pasie** jest w porządku, jeśli wycinanka stoi dołem na szwie — podział ekranu
  je chowa;
- cięcie **z boku** chowaj, wypychając wycinankę poza kadr: ucięta z lewej idzie do lewej
  kolumny z ujemnym `left`, ucięta z prawej do prawej;
- ucięta **z obu stron** nie nadaje się — poszerz kadr albo weź inne zdjęcie;
- nigdy nie odbijaj zdjęcia w poziomie, żeby cięcie „trafiło" na dobrą stronę — numery
  i herby wyjdą lustrzane.

## 35. Model wycina trofeum razem z tłem — kiedy odpuścić

**Objaw:** przy Pucharze Ligi Mistrzów model zostawiał samą głowę, a po ratowaniu maski
progiem koloru puchar wychodził jako sinawa plama. Użytkownik: „ten puchar kompletnie
jest źle wycięty".
**Rób tak:** trofeum w rękach próbuj najwyżej dwa razy (inne ujęcie, maska z progu koloru).
Jak nadal wygląda źle — **weź czyste zdjęcie bez trofeum**, a punkt niech poniesie liczba
i napis. Lepsza czysta sylwetka niż rozpoznawalne trofeum w kawałkach.

## 36. Podmiana `src` w locie gubi obrazek w renderze

**Objaw:** w podglądzie wszystko gra, a w renderze górna połówka stoi pusta od pierwszej
zmiany zdjęcia.
**Przyczyna:** `tl.set(img, {attr:{src:…}})` — renderer robi zrzut, zanim przeglądarka
zdąży wczytać i zdekodować nowy plik. Ukryty „zapas" z tymi samymi plikami nie wystarcza.
**Rób tak:** wszystkie wersje trzymaj jako **osobne warstwy w drzewie** i przełączaj samą
przezroczystością — tak jak działa montaż wstępu. Żadnego `src` na osi czasu.

## 37. Liczby schowane za postacią

**Objaw:** użytkownik: „tych liczb nie zawsze widać".
**Przyczyna:** liczba wyśrodkowana na wysokości tułowia znika za sylwetką.
**Rób tak:** liczba ma stać **wysoko** (`top` ~26 px) i być na tyle duża (~430 px),
żeby nad głową zostało widoczne **ponad połowę jej wysokości**. Wysokość wycinanek ogranicz
do ~720 px, żeby było na to miejsce. Sprawdź to na klatce, nie na oko w kodzie.

## 38. Ogon segmentu łapie początek następnego take'a

**Objaw:** użytkownik: „tam wydaje jakiś dziwny dźwięk na koniec, który nie jest ucięty",
„wstawiasz jakiś taki dziwny klip, jak mlaskasz".
**Przyczyna:** `do` ustawione „0,08 s po ostatnim słowie" z mapy mowy, a mapa kończyła
słowo za późno — w zapasie mieścił się początek kolejnego podejścia albo mlaśnięcie.
**Rób tak:** dla **każdego** końca segmentu obejrzyj obwiednię 1 s za `do`. Jeśli po
ostatnim słowie obwiednia znowu rośnie w ciągu 0,3 s, to nie jest cisza — tnij tuż za
spadkiem. Szczególnie na segmentach, które kończą myśl.

## 39. Zgłoszenia kontroli dopasowane po tekście, nie po kolejności

**Objaw:** po `kontrola.py` przesunąłem „że", „ale" i „miał" — ale nie te, o które chodziło,
bo każde z nich występuje w rolce kilka razy.
**Rób tak:** lista z kontroli jest **w kolejności filmu**. Dopasowuj ją wskaźnikiem, który
idzie do przodu po słowach posortowanych po czasie filmu, nigdy „pierwszym pasującym
tekstem". Po poprawkach sprawdź, czy czasy w każdej frazie dalej rosną.

## 40. Dwa sąsiednie słowa z tym samym startem

**Objaw:** kontrola żąda przesunięcia „cztery" w przód i „bramki" w tył — po obu
poprawkach oba napisy stanęłyby w tej samej klatce.
**Przyczyna:** słowa wymawiane jednym tchem nie mają między sobą dołka obwiedni, więc
detektor znajduje dla nich jeden start.
**Rób tak:** gdy dwa sąsiednie zgłoszenia pokazują ten sam „głos", **zostaw oba** i napisz
to w raporcie. Poprawiaj tylko te, które mają własny, odrębny start.

## 41. Szukaj zdjęć, które są już wycięte (PNG)

**Uwaga użytkownika:** „na przyszłość szukaj zdjęć, które oryginalnie są w formacie PNG".
**Dlaczego:** gotowe rendery zawodników (PNG z przezroczystością albo na białym tle) nie
wymagają modelu — postać jest cała, trofeum w rękach jest całe, nic nie trzeba ratować.
Dwa zdjęcia, które użytkownik podrzucił sam, rozwiązały w minutę problem, z którym model
przegrał pięć razy.
**Rób tak:**
- w wyszukiwarce zaczynaj od `filetype:png` / „png render" / „cutout" i dopiero potem od
  zwykłych zdjęć prasowych;
- białe tło zdejmuj **wypełnieniem od brzegu** (biel połączona z krawędzią), nie progiem
  jasności — inaczej wytniesz białą flagę albo białe paski na koszulce;
- dopiero gdy nie ma gotowego PNG, idź do `remove-background`.

## 42. Krótki segment to „wrzucony obcy klip"

**Objaw:** użytkownik: „po tej części pojawia się jakieś takie dziwne cięcie, tak jakbyś
wrzucił pół sekundy jakiegoś innego klipu".
**Przyczyna:** pojedyncze słowo po pauzie (tu „spotkań.") wycięte jako **osobny segment**
trwający 0,22 s. Dwa twarde cięcia wokół 13 klatek innego kadru czytają się jak wpadka
montażowa, nawet jeśli dźwięk jest poprawny.
**Rób tak:** segment krótszy niż ~0,6 s nie może stać sam. Albo **scal go z sąsiednim**
(zostaje naturalna pauza, znika cięcie), albo wytnij to słowo razem z pauzą. Pauza
w środku zdania jest mniej widoczna niż mignięcie kadru.

## 43. „0,08 s po ostatnim słowie" to za mało, gdy zaraz jest mlask

**Objaw:** mimo docięcia końcówki użytkownik dalej słyszał mlaśnięcie po „o dwie więcej".
**Przyczyna:** liczyłem zapas od **końca słowa z mapy mowy** (7,67 s), a słowo naprawdę
gaśnie wcześniej (7,33 s) — mapa doliczyła do niego ciszę. W zapasie zmieścił się cały
mlask (7,43–7,53).
**Rób tak:** koniec segmentu bierz z **obwiedni**, nie z mapy: znajdź ostatni moment, gdy
sygnał spada poniżej ~−55 dB i już nie wraca, i tnij 0,06 s za nim. Obwiednię oglądaj
**na wyciętym segmencie**, nie tylko na źródle — tam od razu widać, co zostało w ogonie.

## 44. Wycinanka stojąca sama na środku nie ma gdzie schować ucięcia

**Objaw:** na wstępie do porównań stał sam Lewy z fotki uciętej z lewej. Przesunięcie
w bok (§34) nic nie dało — w środku kadru nie ma krawędzi, za którą cięcie znika,
więc użytkownik widział postać bez ręki.
**Przyczyna:** sztuczka z przesuwaniem działa **tylko w kolumnie dotykającej brzegu ekranu**.
**Rób tak:** na solo bierz wyłącznie zdjęcie całe ze wszystkich stron (najlepiej gotowy
render PNG albo materiał od użytkownika). Fotki ucięte zostaw do scen dwukolumnowych,
i to po tej stronie, w którą są ucięte.

## 45. Nie podmieniaj postaci pół sekundy po tym, jak weszła

**Objaw:** Kane wchodził na „porównajmy go z Kane'em", a 0,5 s później pierwszy punkt
podmieniał obie postacie na inne zdjęcia — wyglądało jak mignięcie.
**Rób tak:** jeśli wstęp do porównań i pierwszy punkt dzieli mniej niż ~1,5 s, **wstęp ma
pokazać tę samą parę co pierwszy punkt**. Pierwszy punkt wtedy tylko zapala liczby
i przestawia światło. Oszczędza to jedno cięcie i czyta się spokojniej.

## 46. Słowo wypowiedziane szeptem to nie jest słowo w filmie

**Objaw:** „spotkań" po 0,76 s ciszy miało w nagraniu ~−48 dB przy mowie na −14 dB.
W filmie było niesłyszalne, a zostawiało 0,9 s martwego kadru z napisem i dziwną
końcówką, na którą użytkownik narzekał dwa razy.
**Rób tak:** zanim zostawisz ostatnie słowo zdania, sprawdź jego poziom w obwiedni.
Jeśli jest ponad ~25 dB poniżej reszty mowy, **zakończ zdanie na ostatnim słyszalnym
słowie** i skasuj tamtą frazę z napisów. „Lewy rozegrał trochę mniej." jest po polsku
pełnym zdaniem — lepsze niż szept z pauzą.

## 47. ZASADA TWARDA: ucięty piłkarz nie wchodzi do filmu

**Mikołaj, 28.10.2026:** „jeżeli piłkarz jest ucięty, ma ucięte zdjęcie, to nie masz prawa
wrzucać go do filmu".
To nie jest wskazówka do rozważenia, tylko warunek wejścia. Dotyczy też **fragmentów
innych osób** przyklejonych do wycinanki — ręki, głowy, kawałka koszulki przy krawędzi.

**Jak sprawdzać (zanim zdjęcie trafi do kompozycji):** policz, jaka część 4-pikselowego
paska przy każdej krawędzi PNG jest nieprzezroczysta. Dół prawie zawsze dotyka (postać
stoi na szwie) i to jest w porządku. **Góra, lewo, prawo powyżej ~3 % = ucięcie** —
zdjęcie odpada. Potem i tak obejrzyj wszystkie wycinanki na jednym arkuszu, bo liczba
nie pokaże, że obok głównej postaci stoi pół kolegi z drużyny.

**Czego NIE robić:** nie ratuj takiego zdjęcia przesuwaniem poza kadr (działa tylko
w kolumnie przy brzegu, §44) ani wymazywaniem prostokątów — zostają proste krawędzie
i kremowe dziury po obwódce, czyli widać, że ktoś ciął. Sprawdziłem, wygląda gorzej
niż oryginał.

**Co robić:** szukaj zdjęcia, na którym postać stoi sama. Najpewniejsze są renderery
PNG (wallpapers.com, uniqrenders, citypng — sprawdź plik, bo część „przezroczystych"
podglądów ma tło) i zdjęcia z meczu, gdzie zawodnik biegnie w pustym kadrze.
**Zdjęcia z dekoracji za puchar prawie zawsze odpadają** — tam zawsze stoi tłum.
Jeśli nie ma całego zdjęcia z danego trofeum, **lepiej pokazać zawodnika bez pucharu**
niż wyciętego kolegę obok: punkt niosą liczby i to, co mówi Mikołaj.

## 48. Czasy w przebitce są w czasie PLANU, nie nagrania

**Objaw:** „✗ przebitka 1: czas 17.91 poza segmentami”.
**Przyczyna:** `{{t:…}}` generator przelicza funkcją `os_czasu`, która zna czasy **planu** —
czyli z doliczonym `przesuniecie` segmentu (LEKCJE §25). W rolce z kilku nagrań czas
17.91 z drugiego klipu to w planie 2017.91.
**Rób tak:** w szablonie przebitki pisz te same liczby, co w `segmenty` i `frazy_edytorskie`.
Gdy przebitkę generuje skrypt, trzymaj przesunięcie w jego danych, nie dolepiaj go w locie.

## 49. Napis „za sylwetką" — jak ustawić wysokość

**Skąd:** CLAUDE 4 KROKI _2 (Time for Marketing), prośba o napisy jak na wisprflow.ai —
„czasami za mną, czasami przede mną".
**Jak to działa:** wycinek gotowego segmentu przez `npx hyperframes remove-background`
→ przezroczysty WebM → przebitka z `"z": 4` (nad napisami, które mają 3). Napis spod
spodu chowa się dokładnie tam, gdzie stoi postać.
**Rób tak:**
- zmierz **czubek głowy w tym konkretnym segmencie** (między ujęciami wędruje o 100 px i więcej);
- słowo-klucz ustaw tak, żeby jego linia bazowa była ~80–120 px **poniżej** czubka. Mniej niż
  40 px nie czyta się jako „za", tylko jako błąd; więcej niż ~200 px chowa pół słowa;
- okno wycinki **nie może zawierać zmiany kadru** (`kadry`) — wycinka nie jest skalowana
  razem z nagraniem i rozjedzie się o piksele;
- w oknie wycinki nie pokazuj **zdjęć** (warstwa `zdjecia` ma z-index 2, czyli pod wycinką) —
  grafika na klatce piersiowej zniknęłaby za postacią.

## 50. Wycinka sylwetki rozjeżdża się o klatkę i widać dwóch Mikołajów

**Objaw:** Mikołaj: „jak patrzę na swoją warstwę wyciętą z tła, chyba jestem tam dwa razy".
Przy włosach widać drugi, przesunięty kontur.
**Przyczyna:** przezroczysty WebM z `remove-background` dostał inną długość niż wycinek,
z którego powstał (0,80 s zamiast 0,82 s), więc leżał na nagraniu przesunięty o klatkę.
Przy ruchomych włosach to od razu widać jako duch.
**Rób tak:** albo sprawdź po wygenerowaniu, czy `ffprobe` daje WebM-owi **dokładnie** tę samą
liczbę klatek co wycinkowi (i porównaj jedną klatkę pikselowo), albo nie używaj tej sztuczki —
napis nad głową robi to samo bez ryzyka. W CLAUDE 4 KROKI _2 wycinki zostały usunięte.

## 51. Napisy nachodzą, bo liczyłem pudełko wiersza, a nie farbę

**Objaw:** Mikołaj: „bardzo często teksty na siebie nachodzą". Kursywa Garamonda schodzi
ogonkami `p`, `g`, `j` grubo poniżej swojego pudełka `line-height`, a następna linia
stoi tam, gdzie kończy się pudełko.
**Rób tak:** `MONTAZ_HF/sprawdz_napisy.py` (CLAUDE 4 KROKI _2) odtwarza układ generatora,
rysuje każdą linię pikselowo z tym samym half-leading co CSS i porównuje **pola farby**
parami. Przy okazji mierzy czubek głowy w oknie, w którym fraza stoi, i zgłasza, jeśli napis
schodzi poniżej. Kopiuj ten skrypt do każdej nowej rolki i puszczaj po każdej zmianie planu.

## 52. „Krok 1 / 4", podpis i stopka to śmieci na ekranie

**Mikołaj, 28.10.2026:** „mega mi się nie podoba fakt, że dajesz na przykład »krok jeden
z czterech«, »time for marketing«. Po co to? To ma być proste. Mają być tylko zdjęcia.
Napisy mają się pojawiać tylko wtedy, jak np. mówię o skillu — to ma być po prostu »skill«."
**Rób tak:** na przebitce stoi grafika i **tylko to słowo, które w tym momencie pada**.
Żadnych numerów kroków, podpisów pod grafiką ani nazwy kanału w stopce.

## 53. Ruch ma chodzić w krokach, nie płynnie

**Mikołaj:** „chciałbym, żeby te animacje nie były takie smuów, tylko żeby to było takie
trochę lekko przycinane, tak jakby brakowało pewnych klatek".
**Rób tak:** cała animacja przebitki siedzi na osi wewnętrznej, a zewnętrzna przestawia ją
tylko na pełne 1/12 s:
```js
const in_ = gsap.timeline({ paused: true });
const KROK = 1/12;
const tl = gsap.timeline({ paused: true, onUpdate: () =>
  in_.time(Math.floor(tl.time() / KROK) * KROK) });
tl.to({}, { duration: DLUGOSC });
window.__timelines[id] = tl;
```
Sprawdź to tak: dwie klatki w obrębie jednego kroku muszą wyjść co do piksela identyczne.

## 54. Paleta rolki bierze się ze zdjęcia profilowego kanału

**Mikołaj:** „pobierz kolory mojej marki z mojego zdjęcia profilowego. To one mają dyktować
kolory, jakie będą pojawiały się na filmie".
**Rób tak:** zmierz awatar (pierścień tła poza sylwetką, końce gradientu, kolor ubrania),
nie dobieraj na oko. Dla Time for Marketing wyszło: atrament `#121225`, indygo `#3130BB`,
denim `#324761`. Odznaka obserwowania też idzie w kolor marki, nie w czerwień TikToka.

## 55. Grafika w prostokątnej karcie to nie jest wycinanka

**Mikołaj, 28.10.2026:** „nie chcę, żebyś wstawił grafiki w tych prostokątach. One mają być
wycięte w stół. To jest dla mnie najważniejsze."
**Rób tak:** znak ma leżeć na tle bez ramki, bez białej karty i bez cienia pod spodem.
Kolejność szukania materiału:
1. **oryginalny SVG** (wektor, idealne krawędzie, Chrome renderuje go w `<img>` z gradientami
   — tak poszło logo Canvy i znak Claude z Wikimedia Commons);
2. **PNG z przezroczystością** — Mikołaj: „szukaj zdjęć, które są w oryginale PNG, bo wtedy
   masz pewność, że są dobrze wycięte". Sprawdź `mode` i realną alfę, bo favicony bywają
   PNG z pełnym tłem;
3. dopiero na końcu zdejmowanie tła z og-obrazka (`przebitki/wytnij.py`, wypełnienie
   od brzegu — LEKCJE §41).
Znak jasny na kolorowym tle przemaluj na atrament, inaczej zginie na papierze.

## 56. B-roll ma odgrywać zdanie, nie ilustrować hasła

**Mikołaj:** „problem z tymi b-rollami to że one są takie statyczne… B-rolle muszą dokładnie
odzwierciedlać to, co mówię w danym momencie."
**Rób tak:** rozpisz zdanie na czasowniki i zbuduj z nich scenę. „Wgrana instrukcja" to
kartka wjeżdżająca w szczelinę i tik; „zwykły czat" to dwa dymki z kropkami pisania;
„sterować komputerem" to kursor, który przejeżdża po terminalu, klika i ciągnie pasek;
„metoda, dzięki której Claude" to graf połączeń, w którego środku na słowo „claude" staje
znak Claude. Żaden element nie stoi dłużej niż ~1,5 s bez zmiany.

## 57. Captions lecą też nad b-rollem — jedną warstwą

**Mikołaj:** „nawet jak masz b-roll, to chcę, żeby był napis z tego, co mówię w danym
momencie… ten zwykły napis, hasło, nic mi nie daje."
**Rób tak:** daj przebitce `"z": 2` (pod warstwą „napisy", która ma 3) i pisz wszystkie
captions w `frazy_edytorskie`. Jeden system nad całym filmem, jeden styl i jedna kontrola
(`sprawdz_napisy.py`). Napisów w samym HTML przebitki nie dubluj.

## 58. Przybliżenie podnosi głowę — kontrola napisów musi to wiedzieć

**Objaw:** napisy sprawdzone przy skali 1,0 wchodzą na włosy, gdy ujęcie ma przybliżenie.
**Przyczyna:** `transform-origin: 50% 40%`, czyli y = 768 px. Punkt `y` przechodzi na
`768 + (y − 768) × skala`, więc przy 1,12 czubek 530 px ląduje na 501 px.
**Rób tak:** `sprawdz_napisy.py` bierze największą skalę obowiązującą w oknie frazy
(z `kadry` segmentu) i przelicza przez nią zmierzony czubek głowy.

## 59. Dwa układy napisów: pod twarzą na biało, na środku na czarno

**Mikołaj, 28.10.2026:** „kiedy są klipy ze mną, chciałbym, żeby napisy były pod moją twarzą
i białe. W sytuacji, w której pojawia się B-roll, napisy bardziej na środku, w okolicach
35–40 % od dołu, a nad nimi grafiki, i czarne, bo są na białym tle."
**Rób tak:**
- nad ujęciem: `"kolor": "jasny"`, `y` = górna krawędź bluzy + ~30 px (mierzona w oknie frazy
  i przeliczona przez przybliżenie), wyrównanie do lewej;
- nad b-rollem: linie z `"x": "srodek"` (edytorski.py centruje po zmierzeniu szerokości),
  blok wyśrodkowany w pionie na ~1200 px, kolor atramentowy;
- scena b-rolla mieści się wtedy w pasie 380–1010 px, nad napisem.
Białe napisy na ciemnej bluzie z jasnym nadrukiem potrzebują poświaty — bez niej gubią się
na literach „WARSAW".

## 60. Logo ma wjechać na swoim słowie

**Mikołaj o hooku:** „jak mówię »Clodda«, to żeby wjechało to logo Clodda."
**Rób tak:** na b-rollu, gdzie pada nazwa, nie trzymaj znaku przez całą scenę — niech wjedzie
dokładnie na tym słowie (tu: wjazd z prawej, 0,34 s, `power3.out`, plus kreska akcentu
0,2 s później). Przed tym słowem na papierze stoi sam napis.

## 61. Animacja obserwowania idzie nad głowę, nie na klatkę piersiową

**Mikołaj, 28.10.2026:** „chciałbym, żeby ta animacja obserwacji była nad moją głową".
**Rób tak:** `obserwuj.srodek_y_px` ustaw tak, żeby **odznaka** (nie sam okrąg) kończyła się
nad czubkiem głowy. Odznaka sięga `srednica/2 + 0,18 × srednica` poniżej środka awatara,
czyli dla 220 px jest to 150 px. Czubek mierz przy **największym przybliżeniu** w oknie,
w którym awatar stoi (tu: 542 px przy skali 1,09), i zostaw ~40 px zapasu.
W CLAUDE 4 KROKI _2 wyszło `srodek_y_px: 350, srednica_px: 220`.

## 62. „Od razu" znaczy bez tweena, nie „szybko"

**Mikołaj o kwiatku Claude na wstępie:** „żeby się od razu pojawił, nie w formie animacji,
tylko od razu. I nie chciałbym, żeby to był ten kwiatek i napis, tylko sam kwiatek."
**Rób tak:** element bez żadnego `fromTo`/`set` na osi — stoi w HTML z `opacity: 1` od
pierwszej klatki przebitki. Żadnego wejścia 0,1 s „dla efektu". I bierz wtedy sam znak
(`claude-symbol.svg`), nie lockup z wordmarkiem (`claude-logo.svg`).

## 63. Klip z innego nagrania rozciąga się przy cięciu

**Objaw:** wklejony short (1080×1230 po kadrowaniu) wyszedł w segmencie rozciągnięty w pionie.
**Przyczyna:** `wytnij` tnie każdy segment przez `scale=1080:1920` **bez zachowania proporcji** —
cokolwiek przyjdzie, zostanie naciągnięte do kadru rolki.
**Rób tak:** klip obcego nagrania zostawiaj w oryginalnych proporcjach 9:16 (bez `crop`),
a kadruj go dopiero w przebitce: boks z `overflow: hidden` i wideo przesunięte ujemnym
`left`/`top`. Tak samo chowa się wypalone napisy i naklejki oryginalnego shorta.

## 64. Klip w boksie na papierze: dźwięk z segmentu, obraz z przebitki

**Po co:** hook ma być „ładnie wklejony" na papier, a nie na cały kadr — ale mowa z klipu
musi lecieć w filmie.
**Rób tak:** klip wchodzi **jako segment** (`zrodlo` + `przesuniecie`), więc generator wycina go
razem z dźwiękiem i wyrównuje głośność. Obraz segmentu zakrywa pełnoekranowa przebitka
z papierem, a w niej drugi `<video muted>` z tego samego pliku, ustawiony w boksie.
Dwie kopie tego samego pliku na tej samej osi nie rozjeżdżają się (inaczej niż wycinka
z `remove-background`, LEKCJE §50).
**Uwaga na poziom:** zmierz obcy klip przed cięciem. Tu był 7,8 dB głośniejszy od nagrania
Mikołaja, a generator nakłada **jedno** wzmocnienie na wszystko — różnica zostałaby w filmie.
Wyrównanie (`volume=-7dB`) wchodzi przy cięciu klipu, nie w planie.

## 65. Wideo w przebitce musi pokrywać całą scenę

**Objaw:** boks z reakcją Siarki robił się pustą, białą kartką w połowie sceny.
**Przyczyna:** `data-duration` wideo (9,2 s) było krótsze niż scena (12,9 s). Po końcu klipu
element nie znika — zostaje pusty prostokąt.
**Rób tak:** policz długość sceny w **czasie filmu** (`{{t:koniec}} − {{t:start}}`) i wytnij klip
co najmniej tak długi. Jeśli materiału nie starcza, zamień go na stopklatkę przez przełączenie
przezroczystości (osobna warstwa, LEKCJE §36) — nigdy nie zostawiaj pustego boksu.

## 66. GSAP interpolujący `filter` od „none" daje czarne sylwetki

**Objaw:** w połowie tweena przyciemniającego grupę pucharów wszystkie trzy wychodziły jako
czarne kształty; na początku i na końcu były poprawne.
**Przyczyna:** element nie miał własnego `filter`, więc GSAP interpolował od `none` do
`brightness(.66) saturate(.55)` i po drodze składał nieprawidłową listę funkcji.
**Rób tak:** elementowi, któremu będziesz animować `filter`, wpisz stan wyjściowy wprost
w `style` (`filter: brightness(1) saturate(1)`). Wtedy interpolacja idzie liczba po liczbie.
Sprawdzaj to **w środku** tweena, nie tylko na jego końcach.

## 67. Grafiki o różnych proporcjach w jednym rzędzie

**Objaw:** Puchar Ligi Mistrzów, trofeum Ekstraklasy i Premier League ustawione na tę samą
wysokość miały zupełnie różne szerokości — jedno wychodziło poza kadr, drugie ginęło.
**Rób tak:** każda grafika dostaje **stałe pudełko** (`width` + `height`) i `object-fit: contain`,
a nie samą wysokość. Maska błysku musi mieć wtedy `mask-size: contain` i `mask-position: center`,
żeby trzymała się obrazka.
**Srebro na beżowym papierze** gubi kontur — dodaj `brightness(.9) contrast(1.14)` i cienką
ciemną obwódkę `drop-shadow(0 0 3px …)`, inaczej puchar wygląda jak duch.

## 68. Sceny pełnoekranowe w Division potrzebują własnej wysokości napisu

**Objaw:** przy pełnoekranowej przebitce treść siedziała w górnych dwóch trzecich, a dolna
jedna trzecia kadru stała pusta.
**Rób tak:** w rolce mieszanej (część scen Division, część na pełnym kadrze) ustal dwa pasy:
treść 190–1360 px i napis na 1560 px z własnym pasem przyciemnienia (`#pasCien`), a w scenach
Division napis zostaje na szwie (960). Biel na papierze bez przyciemnienia ma kontrast 2,2:1.

## 69. Awatar w animacji obserwowania to profilowe kanału, nie kadr z nagrania

**Mikołaj (2.11, Diomande):** „Czy to wygląda jak moje profilowe Time for Football TV? (…) nigdy nie
odwalaj już takich amatorskich błędów.” W kółku była wycięta klatka z filmu: włosy i pół twarzy na szarej ścianie.
**Rób tak:** awatar bierze się wyłącznie z `marka/` (`awatar_tff.jpg` dla Time for Football,
`awatar_tfm.png` dla Time for Marketing). `zbuduj_rolke.py` (`awatar_kanalu`) podmienia każdy inny plik
i wypisuje ostrzeżenie. Po renderze obejrzyj klatkę z animacją: w kółku ma być grafika profilu, a nie nagranie.


## 70. Wyrównanie głośności nie może mieć sztywnego limitu decybeli

**Objaw:** w rolce JESUS (3.11) klipy IMG_3348–3351 były nagrane stereo, około 30 dB ciszej niż
reszta (−54…−56 LUFS wobec −24…−28). Wyrównanie miało limit +15 dB ponad wspólne wzmocnienie, więc
druga połowa filmu wyszła o 14 dB za cicho (−29…−34 LUFS). Mikołaj od razu to usłyszał.
**Rób tak:** granicą podbicia jest szum tła mierzony na CAŁYM nagraniu (5. percentyl okien 50 ms;
w pociętych segmentach przerw już nie ma), a nie liczba decybeli. Po klipie każdy segment dociągnij
do celu (±6 dB), bo różne zdania mają różną siłę głosu. Sprawdzaj LUFS każdego `seg_N.mp4`, nie tylko
całego filmu: średnia całości wyglądała dobrze (−16), a połowa filmu była za cicha.

## 71. Wycinanka bez obcych kawałków, nawet gdy nie mają twarzy

3.11, JESUS, Division „Lekarze przez całą noc walczyli o jego życie”: remove-background zostawił przy
Jesusie nogi trzech innych piłkarzy z tła. Kontrola liczy twarze (zasada 7), a nogi twarzy nie mają, więc
przeszło. Do tego zdjęcie miało 418 px wysokości, głowa i ręka dotykały kadru, a Jesus się cieszył, choć
notatka prosiła o smutną twarz. Teraz `kontrola_przebitek.py` (zasada 8) liczy osobne plamy na wycince:
każda ≥ 2 % powierzchni postaci to błąd. Zastępstwo szukaj w artykułach (`zbierz_zdjecia.py`), a twarz
porównaj z pewnym zdjęciem bohatera: na stronie Tenerife był też Enric Gallego, podobny z daleka.

## 72. Między przebitkami jedna po drugiej nie może prześwitywać nagranie

3.11, JESUS: „między brollami widać mnie, jak się przełączają”. Przebitka kończyła się dokładnie w chwili
startu następnej, a ta wchodzi z przezroczystości, więc przez jej wejście widać było Mikołaja. Do tego
0,06–0,08 s dziury tam, gdzie przebitka zaczynała się od pierwszego słowa, a nie od początku ujęcia.
`zbuduj_rolke.py` sam to skleja: gdy następna przebitka zaczyna się w ciągu 0,5 s, poprzednia trwa do jej
startu, a przed pełnoekranową jeszcze 0,4 s pod jej wejściem (przed Division tylko do startu, bo dolna
połówka to nagranie). Przebitki układają się po czasie, więc późniejsza zawsze leży wyżej.

## 73. Gazeta: kadr pokazuje główną postać, nie największą twarz

3.11, JESUS, Gazeta „zderzył się z bramkarzem”: „tu go nie widać, jak leży”. `presety/gazeta/twarz.py` brał
największą twarz, a Jesus leżał twarzą w dół, więc wygrał cieszący się rywal. Kadr pojechał w lewo, Jesus
wypadł z ramki, kółko trafiło na obcego. Teraz `twarz.py` najpierw szuka głównej postaci (największa
sylwetka z Apple Vision, `sylwetka`), kółko kładzie tylko na twarz na niej, a kadr musi pokazać ≥ 85 % tej
postaci. Gdy jej twarzy nie widać, kończy się błędem i każe podać głowę (`--glowa x,y`). `--podglad` rysuje
ramkę i kółko na zdjęciu do obejrzenia. `kontrola_przebitek.py` sprawdza to samo po każdym montażu.

## 74. Pauzy wycina aplikacja, nie tylko instrukcja

3.11, JESUS: „po »dzisiaj nie żyje« strasznie długa pauza, miało nie być pauzy”. Zasada „pauzy > 0,35 s
wycinaj” była tylko w instrukcji dla Claude'a, a Claude zostawił pierwsze ujęcie w jednym kawałku: w filmie
było 10 pauz po 0,31–0,70 s. Teraz `serwer.py → wytnij_pauzy` przed każdym renderem podglądu szuka
przerw między słowami, mierzy ciszę w dźwięku klipu (próg od głośności mowy obok, oddech 30 dB pod mową
to też cisza) i każdą ciszę > 0,30 s skraca do ~0,07 s. Działa też pod animacjami: znaczniki `{{t:…}}`
z wyciętej ciszy `zbuduj_rolke.py` przesuwa na cięcie. Transkrypcja zaniża przerwy (końce słów za późno),
więc mierz dźwięk, nie czasy słów.

## 75. Napisy TFF 1:1 jak u montażysty

4.11, Mikołaj: dotychczasowy wzór napisów był „mega nie w linii” z filmami jego montażysty; ma być
jeden do jednego, bez zieleni. Wzorce: `secret2.2`, `secret1`, `dyscypliny2` z jego Dysku (4K, 60 kl/s).
Krój dobrany porównawczo spośród 56 (Staatliches), a każdy parametr zmierzony i sprawdzony próbnym
renderem obok wzoru: szerokości linii ±1,5 px, odstępy liter i słów ±1–3 px w 4K, pozycja ±5 px.
Wnioski na przyszłość: (1) najpierw porównaj kształt liter i SZEROKOŚCI kilku linii naraz, jedna linia
oszukuje (Barlow pasował do „BO Z NAZWISKIEM”, ale był 8% za szeroki na „TY STARY”); (2) ciemny „kontur”
mierz nad jasnym tłem (biała koszulka), nad ciemnym go nie widać; (3) montażysta ustawia wielkość ręcznie,
więc za wzór bierz najnowszy film; (4) linie zachodzą na siebie (ogonek Ę i kropka Ż), więc
`data-layout-allow-overlap` na napisach z obrysem. Wartości: `styl.json`, opis: `STYL.md`.

## 76. Napisy montażysty świecą i „wyskakują” — mierz animację, nie tylko klatkę stojącą

4.11, Mikołaj po pierwszej próbce: „nie ma żadnego podświetlenia, jest zwykły wjazd, bez powiększenia”.
Pierwszy pomiar patrzył na napisy stojące i na wejście w niskiej rozdzielczości, więc przeoczył: (1) stałą
poświatę w kolorze słowa NAD ciemnym obrysem, (2) wejście z rozbłyskiem poświaty ~3–5x, (3) powiększenie do
108% i powrót, (4) obrys dochodzący na końcu wejścia. Jak mierzyć: pasma jasności co kilka px od litery,
klatka po klatce w 60 kl/s, na dwóch tłach (ciemne i jasne), a skalę z położenia przerw między literami
(sama obwiednia kłamie, bo poświata ją poszerza). Potem render kalibracyjny na jednolitym tle o tej samej
jasności co wzór i porównanie tych samych pasm. Model dopasowany symulacją (scipy) zamiast zgadywania.

## 77. Ostatni take, sceny po kolei, ujęcia bez mowy i końcówki (FOCUS, 4.11.2026)

**Co się stało.** Film instruktażowy po angielsku z 38 klipów. W filmie zostały po 2–4 wersje tych
samych kwestii (każde podejście było osobnym plikiem, więc autocięcie w obrębie klipu nic nie
złapało), dograne ujęcie blokady ekranu poszło na koniec zamiast po „turn on focus”, trzy ujęcia
Thomasa oglądającego Bundesligę wypadły, a 63 ze 147 ujęć kończyło się mniej niż 0,06 s po słowie.

**Zasady.** Zawsze zostaje ostatni take (nagrany najpóźniej), gdziekolwiek leży. Nowe nagranie tej
samej sceny idzie w jej miejsce w historii, nie na koniec. Ujęcie bez mowy wstawiasz tam, gdzie mowa
się do niego odnosi. Ujęcie kończysz 0,12–0,20 s po ostatnim słowie.

**Co pilnuje.** `autociecie.powtorzone_klipy` + `serwer.py → auto_wytnij_klipy` (całe klipy
z wcześniejszym podejściem → Wytnij), `dopelnij_konce` (zapas 0,15 s po ostatnim słowie przed
każdym renderem), `wytnij_pauzy` zostawia teraz 0,10 s po dźwięku i ≥ 0,08 s po słowie.

## 78. PZPN 4.11: błysk twarzy po animacji, czerwony marker, zły człowiek, żołnierze zamiast wojny

- **Błysk twarzy i czarna góra na końcu.** Zapas na końcówki (§77) wydłużał ujęcia o 0,15 s, a przebitki
  kończyły się w starym miejscu: przy „Mistrzostwa Świata” i „Sam nie wiem” mignęła twarz, a na końcu
  Division góra była czarna. Teraz `dopelnij_konce` przedłuża przebitkę do końca ujęcia, gdy kończy się
  mniej niż 0,25 s przed nim. Zmieniając długość ujęć, zawsze sprawdź granice animacji.
- **Gazeta bez czerwonego.** Mikołaj: „nie chcę, żebyś od tej pory czegokolwiek zaznaczał na czerwono”.
  Marker (kreska, kółko, podkreślenie) usunięty z szablonu, nie dorabiaj go.
- **Zły człowiek na zdjęciu.** Claude wziął wszystkie obrazki z artykułów o Kuleszy; jeden był
  Maciejem Skorżą (tekst o wyborze selekcjonera), na arkuszu był też Boniek. Zawsze arkusz: zdjęcie
  wzorcowe obok każdego kandydata, inna twarz = odrzucona (INSTRUKCJA, zdjęcia, zasada 0).
- **Wojna = zdarzenie.** Kontrola wymagała twarzy na kartkach tablicy, więc pod „wojna na Ukrainie”
  poszły portrety żołnierzy, choć czołgi i wyrzutnie były pobrane. Teraz `const temat = "zdarzenie"`
  zdejmuje wymóg twarzy, a kontrola odrzuca portrety w takiej scenie.
- **Szablon telewizora** stylował korzeń klasą `.k-root`; HyperFrames check to odrzucał i podgląd się nie
  renderował (został stary plik). Korzeń szablonu zawsze `#root`.

## 79. FOCUS 4.11 (poprawki): widoczne przełączenia, jeden klip z meczem, koniec w dźwięku

- Ujęcia startowały od pierwszego słowa, więc nie było widać, jak mecz zmienia się w blokadę Focus ani
  jak blokada zmienia się w Excela. Zmiana na ekranie ma być w kadrze (INSTRUKCJA, „Zmiana na ekranie”).
- Trzy ujęcia tego samego meczu → ma być jedno. Z dwóch wejść na stronę (landing page wprost i przez
  link z maila) zostaje to, o którym mówi narracja: link z maila.
- „What a fantastic student”: transkrypcja przesunęła słowa, ujęcie ucinało „student”. Teraz
  `koniec_mowy` przedłuża ujęcie, dopóki w dźwięku słychać mowę.

## 80. Napisy „zbyt świecą” i styl „Rozmowa” (5.11.2026)

- **Blask napisów.** Kalibracja 4.11 dała stałą poświatę 0,15 z szerokim `0 0 30px`, więc słowa świeciły
  cały czas aż do ~25 px od liter. Pomiar na „STARY” i „TAK” na czarnym pudełku (secret2.2): po wejściu
  przy literach jest tylko słaby blask, dalej nic; rozbłysk przy wejściu sięga ~8 px i gaśnie do ~0,35 s.
  Teraz krótki blask `0 0 6px` + `0 0 14px`, stała 0,2, szczyt 0,6. Uwaga przy pomiarach: jasne napisy obok
  słowa (nadruk na pudełku) zawyżają „tło” i udają szeroki cień — sprawdzaj profil na dwóch tłach.
- **Styl „Rozmowa”** (`presety/rozmowa`): karta ze zdjęciem pod brodą mówiącego, zmierzona klatka po klatce
  (flaga Anglii, logo LM, trzy koszulki). Szerokość karty w teście różni się od wzoru o ≤ 2 px od 0,17 s.

## 81. UCL 5.11: brakujące kwestie, „grafiki z meczami”, tempo rozmowy i karty „Rozmowa”

- **Kwestia z opisu podmieniona inną.** Mikołaj rozpisał dialog: po „Jakiś dowód?” ma paść argument o golu
  Zielińskiego. Transkrypcja przekręciła go („gońskiego? Parcyzać”), więc Claude wziął podobną kwestię
  drugiego gościa. Teraz: każda kwestia z opisu pada, przekręcone miejsca przepisuje się lokalnie
  (Whisper medium), a czego nie nagrano, idzie na początek raportu (INSTRUKCJA, „Scenka-rozmowa”).
- **Pytanie bez odpowiedzi.** Animacja obserwowania weszła na „skąd ty o tym wiesz?”, bo odpowiedzi
  „obserwuję tego gościa” nie było w żadnym nagraniu. Trzeba to było zgłosić od razu, nie po fakcie.
- **„Grafiki z meczami” to mecze, nie symbol.** Stara piłka LM na podłodze nie pokazuje meczu. Mikołaj
  chciał kadrów z meczów (Polska–Rumunia, Polska–Szwecja).
- **Za wolno.** Zapasy z FOCUS (≥ 0,15 s po słowie) dawały 0,25–0,31 s ciszy na każdej zmianie mówiącego.
  W rozmowie (`"tempo": "rozmowa"` albo karty „Rozmowa”) `dopelnij_konce` tnie 0,05 s po dźwięku i 0,03 s
  przed słowem, także SKRACA za długie końce: ~0,10–0,13 s na zmianie.
- **Karty „Rozmowa”.** Za małe (trzy poziome zdjęcia), za kwadratowe rogi (7 px), za wysoko (60 px nad
  napisem). Teraz: dół karty 1262 px (napis od ~1285), rogi 24 px, kilka kart = pionowe 3:4 kadrowane na
  twarz (`ogniska` z `pod_twarza.py`).
- **Pierwsza karta niewidoczna w MP4.** `tl.set(…, 0)` w kompozycji startującej od 0:00 nie działał w
  renderze (snapshot ją pokazywał). Stan początkowy przez `gsap.set` albo bez ukrywania.
- **Zdjęcia z artykułów.** Skóraś miał w kadrze ramki z tekstem artykułu, Zieliński bandę „…ONS LEAGUE”,
  Nowak schodził z boiska zamiast się cieszyć. Oglądaj każdy obraz w pełnej wielkości przed użyciem.

## 82. Licznik procentowy i kadr na twarz (5.11.2026)

- **Licznik.** Mikołaj chciał widzieć, ile procent pracy jest zrobione. Serwer liczy `postep` każdego zadania:
  część Claude'a to przybliżenie z liczby kroków (Claude często pisze plan i animacje skryptem, więc sztywne
  etapy z logu kłamały: snapshot w 12. kroku dawał 70 %), render to dokładny procent z `@hf-progress` w
  `out/render.log`. Aplikacja pokazuje pasek „~46% · Buduje animacje · 12 min” i procent na przycisku.
- **Ronaldo bez głowy.** Pionowe zdjęcia w poziomej ramce Division przycięte od środka (`object-fit: cover`)
  ucięły twarz na 3 zdjęciach. Teraz kadr na twarz (`object-position`), INSTRUKCJA „Kadr na twarz”.
- **Screenshot w klipach.** PNG wrzucony do klipów stał się „klipem”, transkrypcja padła i montaż czekał bez
  końca. Obraz wrzucony do klipów trafia teraz sam do materiałów.

## 83. Ronaldo 5.11 (poprawki): posąg w migawkach, za mało zdjęć, nie ten płacz

- Migawka 13,6 s miała 4 zdjęcia w kółko, w tym brązowe popiersie z Madery (plik z Pixabay podpisany jako
  „Cristiano Ronaldo”). Teraz 7 różnych zdjęć z reprezentacji (2010–2026), minimum w kontroli 7.
- „Mecz pożegnalny… zapłakany”: była wycinanka klęczącego Ronaldo bez łez. Teraz zdjęcie ze łzami.
- Trzy zdjęcia w Division ucinały głowę (kadr od środka) — §82, kadr na twarz.


## 84. Układ „Karta z głową” (5.11.2026)

Mikołaj chciał efekt z youtube.com/shorts/UEO8euMleTk: on w karcie z zaokrąglonymi rogami, w karcie
widać jego tło, a głowa, wycięta z tła, wystaje nad kartę. Zrobione jako układ generatora
(`"uklad": "karta"`, `KARTA` w `zbuduj_rolke.py`) i styl w aplikacji (`presety/karta-z-glowa`).
- **Wymiary z wzoru.** Karta x 119–961, od y 1200 do dołu, rogi 54 px. Twarz ~520 px, czubek głowy
  ~110 px nad kartą, napis ~945 px. Karta wchodzi i schodzi twardym cięciem.
- **Wycięcie z Apple Vision, nie `remove-background`.** Na jego nagraniu przy oknie `remove-background`
  zostawił przy włosach płat niebieskiej ściany i pasek lampy. `VNGeneratePersonSegmentationRequest`
  (`.accurate`, sekwencja klatek) wycina czysto, z kosmykami, i jest 3× szybsze (16 kl/s).
  Narzędzie: `scripts/glowa_wideo.swift`, a jego wynik to WebM VP9 z alfą, tylko górny pas klatki.
- **Kadr po czubku głowy, nie tylko po twarzy.** Przy samej twarzy jego wyższe włosy wystawały 260 px
  i wchodziły pod napis. Teraz czubek stoi najwyżej 110 px nad kartą. Twarz może zejść do 1610 px,
  a dalej maleje skala.
- **Szew na krawędzi karty niewidoczny.** Ta sama klatka w karcie i nad nią, zsynchronizowana;
  sprawdzone na 4 klatkach z ruchem.

## 85. Styl Apple (5.11.2026)

Mikołaj: „od tej pory robił wszystko w stylu Apple”, czyli płynnie, z zaokrąglonymi rogami, smooth, ale
nie czcionką Apple. Styl Apple ma włączać od razu kartę z głową.
- **Skąd charakter.** Z Dribbble („apple animation”) obejrzałem 5 animacji klatka po klatce, bez
  pobierania (arkusz klatek w przeglądarce):
  - powiadomienie, które zwija się w ikonę z rozmyciem w ruchu;
  - słowa z rozmycia i dymki;
  - licznik z poświatą;
  - intro z kolorowymi plamami;
  - karuzela 3D Vision Pro;
  - Liquid Glass.
  Do tego z wzoru shorts zmierzony przelot kamery: ~0,3 s lotu z rozmyciem i długie hamowanie,
  z głębią ostrości.
- **Narzędzia.** `presety/apple/`:
  - `STYL_APPLE.md` (zasady);
  - `apple.js` (biblioteka: sprężyny jak SwiftUI .smooth/.snappy/.bouncy, wejście z rozmycia,
    kamera, głębia, morf, licznik, wykres, karuzela, dryf);
  - 5 przykładów;
  - preset „Apple” z `"uklad": "karta"`.
  Generator podmienia `{{apple}}` na bibliotekę.
- **Jabłkowe rogi działają w renderze.** Chrome 152 w HyperFrames obsługuje `corner-shape:
  superellipse(1.6)`. Karta z nagraniem ma je teraz też: 70 px superelipsy ≈ 54 px łuku ze wzoru.
- **Pułapki:**
  - `</script>` w komentarzu biblioteki zamykał skrypt („Unterminated comment”, check nie przeszedł);
  - `onUpdate` nie działa przy przewijaniu osi czasu w renderze, więc licznik i karuzela używają setterów;
  - w liczbach odstęp tysięcy U+2009 był niewidoczny w Helvetica Neue, więc jest twarda spacja;
  - karta statystyki 560 px wchodziła pod dwulinijkowy napis, więc treść ma być w pasie y 60–780.

## 86. Apple bez tekstu (5.11.2026)

Mikołaj o pierwszej wersji stylu Apple: „żeby tutaj nie było tekstu. Jedynym tekstem, jaki ma być, jest
to, co jest w moich captions”. Tytuły, etykiety, licznik „12 480”, treść powiadomień i cyfry 1-2-3 na
kaflach były zbędne.
- **Wzory przerobione na grafiki bez słów:**
  - zamiast linijek tekstu są szare belki `a-belka`, jak w iOS przed wczytaniem treści;
  - numer kroku pokazują kropki;
  - znaczenie niosą ikony, wykres, słupki (`Apple.rosnij`), strzałka i ptaszek;
  - „tytuł” zastąpiła „plansza” (poświata + wachlarz zdjęć + szklana pastylka z ikonami).
- Z biblioteki usunięte są `Apple.slowa`, `Apple.licznik` i klasy pisma.
- **Blokada.** `zbuduj_rolke.py` (`tekst_w_grafice`) zatrzymuje budowę, gdy przebitka Apple ma tekst:
  - w znacznikach;
  - w `textContent`/`innerText`;
  - w `innerHTML` w skrypcie.
  Sprawdzone: 5 nowych wzorów przechodzi, 4 stare z tekstem są zatrzymane z wypisanymi słowami.

## 87. Feedback do filmu ARTCRAFT (5.11.2026, wieczór)

Pierwszy montaż w stylu Apple przez aplikację. Uwagi Mikołaja i co się zmieniło:
- **„Nie wziąłeś faktycznie ikon Artcrafta, tylko dałeś mi jakieś defaultowe”.** Claude narysował kafle
  z ogólnymi ikonkami (aparat, play), a Brandona zastąpił sylwetką.
  - Teraz: prawdziwe ikony ze strony producenta (getartcraft.com/images/apps/<app>/icon.webp: lis, sowa,
    ryś…), `Apple.aplikacja`;
  - osoba z nazwiska = prawdziwe zdjęcie (GitHub, `unavatar.io/x/<nick>`).
- **„Ikony bardzo często są za małe. Zobacz, ile jest białej przestrzeni nad moją głową”.** Ikony miały
  ~110 px w pasie 720 px. Teraz grafika wypełnia pas: 1–2 ikony po 300–320 px, zdjęcia do 960 px.
- **„Jestem za nisko. Napisy na TikToku czy Instagramie będą zasłaniały mi twarz”.** Układ karta poszedł
  280 px w górę:
  - twarz 1530 → 1250;
  - karta 1200 → 920;
  - napis 945 → 680 (dwie linie: o pół linii wyżej, nie o całą);
  - pas grafiki y 60–780 → 40–560.
- **„Napisy mogą być kompletnie czarne, bez cienia”.** W układzie karta generator daje frazom
  `{"kolor": "#000000"}`: bez obrysu, poświaty i blasku.
- **„Efekty dźwiękowe w stylu Apple”.** `presety/apple/dzwieki/` (syntezowane, bez licencji): pop, dotyk,
  tony 1–4, sukces, dzwonek, szum, przelot, wysyp. Pierwsza wersja szumu syczała do 20 kHz, a dzwonki
  urywały się klikiem: spektrogram to pokazał, więc dodany jest filtr 150 Hz–5 kHz i łagodne wygaszenie.
- **„Brakuje mi planszy na feedback”.** Pole „Poprawki” było schowane w zakładce Generowanie. Teraz
  pod „Opisem montażu” jest plansza „Feedback do filmu”:
  - tekst i wklejone zrzuty (Cmd+V);
  - wysyła do tej samej rozmowy Claude'a;
  - historia poprzednich uwag.

## 88. Film o modelach Claude'a: prośby z opisu ważniejsze niż zasady stylu (6.11.2026)

Mikołaj po montażu „HAIKU, OPUS FABLE” przez aplikację: „znowu nie dałeś prawdziwych ikon, extra napisów
tam, gdzie prosiłem, filmów z gry (dałem ci przecież link)… napisy pojawiają się w złych momentach i mają złą
transkrypcję moich faktycznych słów”.

Przyczyny i zmiany:
- **Wideo z linku.** Reddit odmawia pobrania bez zalogowania (yt-dlp: „Account authentication is required”),
  a Claude w tle po 20 minutach oddał puste karty.
  - Teraz aplikacja pobiera linki z opisu PRZED Claude'em (`linki_z_opisu` → `MATERIAŁY/z_linku`).
  - Gdy wideo z serwisu się nie pobierze, montaż nie startuje i mówi Mikołajowi, co zrobić.
  - Mikołaj zgodził się, żeby yt-dlp brał jego logowanie z Chrome (`dane/ustawienia.json`:
    `"ciasteczka_ytdlp": "chrome"`).
- **Napisy w grafice, o które prosił** („nad wideo napis Sonnet 4.5”). Zasada „bez tekstu” z §86 je
  zablokowała. Teraz prośba z opisu wygrywa: `Apple.napis(…)`, a generator wypisuje takie napisy w logu.
- **Logo.** Claude narysował „iskrę” zamiast logo Claude'a. Teraz jest `pobierz_logo.py` (simpleicons +
  Wikimedia), a rysowane zamienniki są zakazane.
- **Napisy bez polskich znaków.** Claude pisał plan przez powłokę i zgubił ogonki („sie”, „gre”,
  „przelomowy”).
  - `kontrola_napisow.py` po każdym montażu i przed renderem porównuje każde słowo z transkrypcją
    (czas ± 0,3 s).
  - Ogonki poprawia sama; słowa w złym miejscu i niedające się dopasować wracają do Claude'a.
  - Pliki tylko przez Write/Edit.
- **Podejścia.** Przy Haiku Claude wziął pierwsze podejście (z „Brawissimo”). Zasada mówi: ostatnie.

## 89. Pełne napisy i podpisane loga modeli (6.11.2026, wieczór)
- Mikołaj w aplikacji: „usuń napisy podpisujące model”. Chodziło o tekst NAD wideo z gry (nazwa jest już
  w nagraniu gry). Claude w aplikacji wyciął też nazwy modeli z napisów jego mowy. Mikołaj: „captions mają
  być pełne… chodziło mi tylko o te teksty na górze”.
  - `kontrola_napisow.py` sprawdza teraz, czy każde słowo, które słychać w segmentach, ma napis.
- Przy tej samej turze w intro wróciły kolorowe kafle z gwiazdką zamiast podpisanych modeli. Mikołaj: „żeby
  było widać te modele podpisane, tak jakbyś tworzył ich faktyczne loga”. Teraz: karta = prawdziwe logo
  Claude + „Claude” + nazwa modelu (`Apple.napis`).
- Przyczyna cofnięć: aplikacja wznawia starą sesję Claude'a, która nie wiedziała o ręcznych poprawkach z czatu
  i wróciła do swoich przebitek (i do pierwszego podejścia Haiku). W poprawkach polecenie każe teraz najpierw
  przeczytać aktualny plan i przebitki i zmieniać tylko to, czego dotyczy feedback.

## 90. Feedback z aplikacji: AMD (17.11.2026)
> Mikołaj: „[podgląd 1:02.5] Tu jest jakiś error. Widzisz, że się dubluje? [podgląd 1:03.0] Tutaj się pojawia moment ze sceny, w której nic nie mówię. Wytnij ją… jest po prostu taka niezręczna cisza”

1. **Głowa nie może wyjść za kartę w układzie „karta z głową”.** Kadr ustawia się z mediany kilku klatek, a gdy
   Mikołaj pochyla się w bok pod koniec ujęcia, włosy nad kartą wychodzą poza jej krawędź i są ucięte prostą
   linią na wysokości górnej krawędzi karty. Wygląda to jak zdublowana głowa. **Od teraz:** po renderze
   sprawdź pas tuż nad kartą, po lewej i prawej stronie karty, w całym filmie (co 0,1 s). Jeśli coś tam jest,
   daj temu segmentowi `"karta": {"skala": …, "lewo": …}` tak, żeby głowa została nad kartą.
2. **Słowo z transkrypcji to nie zawsze mowa.** Whisper przypisał „cenę” do cichego szumu (−32 dB przy mowie
   około −20 dB), a prawdziwe „cenę” padło wcześniej, tuż po „samą”. Osobny krótki segment z tym „słowem”
   dał niezręczną ciszę. **Od teraz:** segment krótszy niż około 0,5 s, który zawiera jedno słowo, sprawdź
   głośnością. Jeśli jest dużo ciszej niż mowa obok, wytnij go i przesuń napis na prawdziwe miejsce słowa.

## 91. Feedback z aplikacji: AI ZOOM (18.11.2026)
> Mikołaj: „Komentarze z osi czasu (czas „podgląd” = gotowy film MONTAZ_HF/out/podglad.mp4; przy klipie = czas surowego nagrania). Każdy dotyczy sceny w tym miejscu — obejrzyj tę klatkę, zanim poprawisz: - [podgląd 0:56.9] Tutaj widzisz, miał być styl Apple, klasyczny na białym tle, a tutaj mi dorzuciłeś jakiś kremowy prostokąt, który zresztą na mnie nachodzi. Nie wiem, o co tu chodzi.”

1. **Wybrany styl musi być czysty — żaden relikt innego stylu nie wchodzi do kadru.** Mikołaj: „miał być styl Apple, klasyczny na białym tle, a tutaj mi dorzuciłeś jakiś kremowy prostokąt”. Tu końcówka (animacja obserwowania) dalej rysowała beżowy „papier” `#e8e1d3` z Paper/Division, choć reszta filmu była Apple. **Od teraz:** gdy film jest w jednym stylu (np. Apple = czyste białe tło), sprawdź KAŻDĄ scenę, czy nie ciągnie elementów z innego stylu (kremowe tła, ziarno, winieta, ramki). Blokada w generatorze: w trybie Apple żaden element tła innego niż białe nie może się wyrenderować.

2. **Nic nie może nachodzić na głowę/twarz bohatera.** Mikołaj: „kremowy prostokąt, który zresztą na mnie nachodzi”. To powtórka lekcji §61 (animacja obserwowania idzie NAD głowę, nie na nią) i §32/§87 („Jestem za nisko… napisy będą zasłaniały mi twarz”) — pokazuje, że tego trzeba pilnować najmocniej. **Od teraz:** po renderze obejrzyj pas twarzy i nad głową w każdej scenie (co 0,1 s); cokolwiek tam wchodzi (tło, karta, grafika, odznaka) odsuń lub zablokuj zanim Mikołaj to zauważy.

3. **Animację obserwowania w Apple buduj od zera jako czystą przebitkę, nie przez `plan.obserwuj`.** To `plan.obserwuj` uruchamiał kremowy papier starego stylu. Powtórka tego, co już jest w pamięci (montaz-apple-obserwuj). **Od teraz:** w stylu Apple obserwowanie to okrągły awatar kanału na czystym białym tle (plus→tik), nigdy stary generator `obserwuj`.

## 92. Feedback z aplikacji: kosuzlki polski (18.11.2026)
> Mikołaj: „Komentarze z osi czasu (czas „podgląd” = gotowy film MONTAZ_HF/out/podglad.mp4; przy klipie = czas surowego nagrania). Każdy dotyczy sceny w tym miejscu — obejrzyj tę klatkę, zanim poprawisz: - [podgląd 0:00.7] Nie chodziło mi o stare, tylko o to, żebym mówił „stary”. - [podgląd 0:01.8] Nie polskiej, tylko polski. No dobra, to chciałbym, żebyś podjaśnił moje klipy, bo są za ciemne. Mają być dużo bardziej podjaśnione. Kolejna sprawa: jak mówię o Potulskim i Bednarku, to chciałem, żeby pojawiały się ich zdjęcia w tych koszulkach. Jak zauważysz, w bibliotece mediów masz to zdjęcie z tymi reprezentantami Polski. Potulski to ten, który jest w prawym górnym rogu, w tej koszulce. Bednarek to jest t”

1. **Klipy bohatera domyślnie wychodzą za ciemne — podjaśniaj je od razu, zanim poprosi.** Mikołaj: „podjaśnij moje klipy, bo są za ciemne… mają być dużo bardziej podjaśnione”, i powtórzył „przede wszystkim skup się na tym, żeby podjaśnić te klipy, to jest dla mnie bardzo ważne” (powtórzenie = pilnuj najmocniej). To nie łamie §15/§135 (nie ruszaj „filtru/koloru” bez prośby) — tu prośba jest wyraźna i trwała dla jego własnych ujęć. **Od teraz:** przed renderem zmierz jasność twarzy w jego ujęciach; jeśli są ciemne, mocno podjaśnij (gamma + jasność, jak w tym filmie z ~77→~133 na niebieskim, ~117→~169 na szarym) i napisz w raporcie zmierzone wartości. Nie czekaj na uwagę — ciemne ujęcie to domyślny problem jego nagrań.

2. **Gdy mówi o konkretnej osobie z nazwiska, pokaż zdjęcie TEJ osoby na jej słowie — zidentyfikowane z materiału, który dał.** Mikołaj: „jak mówię o Potulskim i Bednarku, to chciałem, żeby pojawiały się ich zdjęcia w tych koszulkach… w bibliotece mediów masz to zdjęcie z reprezentantami” (i dokładnie wskazał, który to który). **Od teraz:** przy każdym nazwisku padającym w narracji sprawdź bibliotekę mediów/materiały — jeśli jest tam zdjęcie tej osoby, wytnij ją i wstaw jej zdjęcie dokładnie na jej słowie (tak jak pozostałych bohaterów), zamiast zostawiać scenę bez niej. Osobę ze zbiorowego zdjęcia identyfikuj po jego opisie, nie zgaduj.

3. **Powtórka: biała koszulka reprezentacji myli się kontroli z „wycinkiem z miniaturki”.** Mikołaja miniaturka sama pokazuje białą koszulkę, więc SIFT dopasowuje do niej każde zdjęcie białej koszulki (fałszywy alarm `kontrola_przebitek`, pokrewne §14/§123). **Od teraz:** zanim zgłosisz „wycinek z miniaturki”, sprawdź, czy to nie po prostu ten sam motyw (biała koszulka) na obu — i nie podmieniaj pliku użytkownika na internetowy z tego powodu.

## 93. Feedback z aplikacji: kosuzlki polski (19.11.2026)
> Mikołaj: „Ten film jest dobrze zmontowany, tylko dwie uwagi: - Przyciemniłeś go albo on jest teraz taki wyblakły, a miał być jaśniejszy klip, po prostu rozumiesz? - Na końcu, jak jest ta animacja, to ten ptaszek zaznacza się za późno.”

1. **„Jaśniejszy" znaczy jasny I żywy, nie wyblakły — podjaśnianie nie może sprać koloru.** Mikołaj: „przyciemniłeś go albo on jest teraz taki wyblakły, a miał być jaśniejszy klip". Powtórka §92.1 (jego klipy domyślnie podjaśniaj), ale z nową pułapką: pierwsza poprawka (wysoka gamma, niski kontrast) dała mleczny, szarawy obraz — czyli wpadłeś w dokładnie ten wyprany look, przed którym ostrzega §15. **Od teraz:** podjaśniając jego ujęcia podbijaj jasność razem z nasyceniem i kontrastem (tu zadziałało gamma≈1,26 + brightness + saturation≈1,22 + contrast≈1,09), i po renderze zmierz nie tylko jasność twarzy, ale też nasycenie — jeśli kolory zblakły względem oryginału, to jest błąd, nie poprawka. Jasno i żywo naraz.

2. **Znak potwierdzenia (ptaszek) na końcu musi zdążyć się narysować, zanim scena się skończy — kotwicz go wcześniej niż na ostatnim słowie.** Mikołaj: „ten ptaszek zaznacza się za późno". `klik` siedział na ostatnim słowie sceny, więc animacja rysowania ptaszka nie miała gdzie się dokończyć. **Od teraz:** każdą animację, która coś „domyka" na końcu (ptaszek, tik, odznaka), startuj na tyle wcześnie, by jej pełny przebieg (tu ~0,3–0,5 s) zmieścił się przed końcem ujęcia, i sprawdź na klatce blisko końca, że element jest już w stanie końcowym (ptaszek narysowany, „+" zniknął). Nie wieszaj domknięcia na ostatnim słowie.

## 94. Jasność jego ujęć = poziom poprzednich filmów (Nowe koszulki, 19.11.2026)
> Mikołaj: „Jeszcze jaśniej. Zobacz moje poprzednie filmy. Musi być jeszcze jaśniej. Wyrównaj do tego samego poziomu.”

Powtórka §92.1 i §93.1, trzeci raz w dwa dni: pilnuj najmocniej. Ustawienie z §93.1 (gamma 1,26, contrast 1,09) okazało się
**za ciemne**: twarz wyszła 118, a w jego poprzednich filmach jest wyraźnie jaśniej.
- **Cel liczbowy:** jasność twarzy (Y 0–255, środek prostokąta twarzy z Vision) około **140–150**. Zmierzone 19.11 na gotowych
  filmach: Ronaldo 152, Jesus 143, Polska–Szwecja 139, UCL 134, PZPN 126 (najciemniejszy). Nowe koszulki po poprawce: 146.
- **Jak rozjaśniać (19.11, druga uwaga tego dnia):** „Teraz są jakieś wyblakłe znowu. Masz mi to podjaśnić, jak w takim
  typowym programie montażowym, gdy zwiększam jasność.” Gamma (także z kontrastem) podnosi czerń: 26 → 83, a to jest
  właśnie mleko. **Nie używaj gamma do rozjaśniania jego ujęć.** Użyj `"jasnosc": <mnożnik>` w `styl` planu (albo
  w segmencie). To suwak jak w programie do montażu (`krzywa_jasnosci` w zbuduj_rolke.py): czerń zostaje głęboka, kolor
  się nie spiera, światła hamują łagodnie. Ten aparat i ten pokój (C32xx, surowa twarz około 83): `"jasnosc": 1.85`
  daje twarz 146, czerń około 49 i nasycenie twarzy 0,46 (surowe 0,49).
- **Od teraz:** przed oddaniem podglądu zmierz jasność twarzy na kilkunastu klatkach i porównaj z celem. Poniżej 135
  podjaśnij, zanim on zobaczy film. W raporcie podaj zmierzoną wartość.
- **Za jasno też jest źle (19.11, trzecia uwaga):** „Teraz klipy są trochę zbyt przepalone.” Przy ×1,85 ponad 20% obrazu
  miało jasność ponad 230 (ściana i światła na twarzy), a w jego gotowych filmach to 1–2%. Potem Mikołaj poprosił:
  „Zaprojektuj mi w programie suwak tak, żebym mógł sam dostosować jasność.” Montażysta ma od teraz suwak „Jasność
  klipów” w projekcie (`projekt.json` → `"jasnosc"`). Jego wartość aplikacja wpisuje do `styl.jasnosc` planu przed
  każdym renderem i ona wygrywa z planem. **Gdy projekt ma ustawioną jasność, nie zmieniaj jej w planie.** Bez
  suwaka zaczynaj od około ×1,6 (twarz około 127, czerń głęboka, kolor jak w surowym nagraniu) i pilnuj, żeby
  pikseli powyżej 230 było najwyżej kilka procent.

## 95. Feedback z czatu: Nowy selekcjoner (20.11.2026) — zdjęcia, przybliżenia, obserwowanie w dialogu
> Mikołaj: „zdjęcia, które tam wrzucasz, one się tak nagle przybliżają (…) nigdy tak nie było w moich
> przykładach”; „za mało przybliżeń i są za mało dynamiczne. Nie pojawiają się wtedy, kiedy (…) coś
> podkreślam”; „animacja w przypadku dialogów (…) nie na tym kremowym tle. Ma być przezroczysta”.

1. **Zdjęcia nie wlatują z przybliżenia.** Było: skala 0,2 → 1 z rozmyciem 24 px (warstwa zdjęć) i
   0,6 → 1 + powolne powiększanie 1,03 w przebitkach. Wzór (`timeforfootball/EXAMPLES`, 8d9f…, 17,3 s):
   zdjęcia płynnie się pojawiają w ~0,13 s, jedno po drugim, bez skoku skali. **Od teraz:** wejście =
   krycie 0 → 1 w 0,15 s (skala najwyżej 0,96 → 1, bez rozmycia), bez dryfu i bez powiększania przy
   „podświetleniu” (podświetlenie = jasność). `styl.json → zdjecie` ma już te wartości.
2. **Przybliżenia jak w przykładach: często, na akcentach, z ruchem.** Zmierzone w EXAMPLES: kadr
   zmienia się co ~0,8–1,5 s (szeroko ↔ blisko), skok pada na podkreślanym słowie, a między skokami
   kadr powoli najeżdża. U nas było 18 zmian na 54 s, o 6–8 % — niewidoczne. **Od teraz:** w filmach
   „ja” i w scenkach-rozmowach plan ma `"przyblizenia": "dynamiczne"`: generator sam stawia skoki
   1,0 ↔ 1,14 na słowach w kolorze (co najmniej 0,8 s odstępu, a po 1,3 s spokoju na początku frazy) i
   najazd +5 %/s (maks. +7 %) do następnego skoku. Środek przybliżenia liczy z twarzy tak, żeby włosy
   nie wyszły poza kadr. Nie wpisuj ręcznie `kadry` z 1,06–1,08.
3. **Obserwowanie bez kremowego tła poza Division.** Kremowy „papier” jest tylko w układzie Division.
   W zwykłym filmie i w dialogu samo kółko stoi nad nagraniem na klatce piersiowej pod brodą (jak w
   EXAMPLES); `srodek_y_px` w górnej połowie jest wtedy ignorowany (to twarz). Powtórka §91 (kremowy
   prostokąt w Apple): relikt innego stylu znowu wszedł do kadru.

## 96. Feedback z aplikacji: Getafe siłownia #1 (26.11.2026)
> Mikołaj: „Dobra, tam jest jeden problem, bo ty zrobiłeś generalnie b-rola, jak Krzysztof mówi o wskazówkach, a to ma być tak: zauważ, że ten zawodnik w przypadku Lecha mówi, co będzie robił, i później zaczyna robić te ćwiczenie. Chciałem, żeby było tak samo, żeby on powiedział i później zaczął robić.”

1. **W filmie instruktażowym bohater najpierw mówi, potem pokazuje — nie rób ćwiczenia pod głosem.** Mikołaj: „zauważ, że ten zawodnik w przypadku Lecha mówi, co będzie robił, i później zaczyna robić te ćwiczenie. Chciałem, żeby było tak samo". Zrobiłem odwrotnie: nałożyłem ćwiczenie jako b-roll (kompozyt obraz+audio) pod wypowiedź o wskazówce. **Od teraz:** we wzorze „mówi → robi" każda porada idzie w dwóch krokach — bohater wygłasza całą kwestię do kamery, a dopiero osobne cięcie PO niej pokazuje samo ćwiczenie. Nie składaj ćwiczenia pod głos. Pamięć [[montaz-silownia-film-wzor]] jest już poprawiona (mowa do kamery, potem osobne cięcie z ćwiczeniem, bez kompozytów).

2. **Zanim wybierzesz, jak zmontować scenę demonstracyjną, zmierz strukturę wzoru: czy głos i akcja lecą równocześnie, czy po kolei.** To rozszerzenie zasady „mierz wzór, nie zgaduj" (§9, §75, §82): błąd nie był w treści ani czasach, tylko w samym sposobie montażu, bo założyłem kompozyt zamiast sprawdzić, że we wzorze Lecha wypowiedź i ćwiczenie są rozdzielone w czasie. **Od teraz:** przy filmie „z przykładem/wzorem" najpierw ustal na nim porządek mowy i akcji (równolegle vs sekwencyjnie) i dopiero wtedy decyduj o montażu.

## 97. Feedback z aplikacji: REAKCJE PIŁKARZA (27.11.2026)
> Mikołaj: „Ale w tym filmie reakcji piłkarza Getafe na początku brakuje tej kwestii, jak mówię wspólnie z nim, jak stoję razem z nim przed kamerą. To ma być wstęp. To feedback, tak. * Pobrałem teraz zdjęcie Legii Warszawa i Getafe. Chciałbym, żebyś w ogóle te zdjęcia wstawiał w taki sposób, żeby były lekko nad napisami, żeby nie było nad moją głową, tylko żeby były lekko nad napisami moimi, jak o tym wspominam. * Jak mówię o powołaniu dla Polski i Hiszpanii, to chciałbym, żeby pojawiły się herby Polski i Hiszpanii obok siebie nad moim napisem, iżby one tak ładnie wjeżdżały taką animacją, tak jak na przykładzie z tamtego filmu. * Teraz pobrałem też zdjęcie Carvahala i chciałbym, żebyś stawił to zdjęcie,”

1. **Wstęp = klip, w którym Mikołaj stoi z bohaterem przed kamerą — nie pomijaj go i nie podmieniaj własnym początkiem.** Mikołaj: „brakuje tej kwestii, jak mówię wspólnie z nim, jak stoję razem z nim przed kamerą. To ma być wstęp… tę pierwszą część po prostu usuń i wrzuć tam wstęp". **Od teraz:** zanim ułożysz początek, przejrzyj materiał pod kątem ujęcia, gdzie Mikołaj występuje razem z bohaterem — jeśli jest, ono jest wstępem i idzie na sam początek; nie zostawiaj zamiast niego starej scenki-łącznika ani wymyślonego otwarcia.

2. **Zdjęcia i karty stawiaj lekko NAD linią napisów (na wysokości klatki piersiowej), nigdy nad głową.** Mikołaj: „żeby były lekko nad napisami moimi, jak o tym wspominam… żeby nie było nad moją głową". To powtórka §32/§61/§87/§91.2 (nic nie nachodzi na głowę/twarz, grafika siedzi przy napisie) — trzeci-czwarty raz, więc pilnuj najmocniej: kotwicz grafikę do napisu, a nie do górnej krawędzi kadru.

3. **Gdy wymienia dwie strony (dwa kraje/drużyny), pokaż OBA herby obok siebie, wjeżdżające animacją na odpowiednich słowach.** Mikołaj: „jak mówię o powołaniu dla Polski i Hiszpanii, to chciałbym, żeby pojawiły się herby Polski i Hiszpanii obok siebie nad moim napisem, żeby ładnie wjeżdżały, jak na przykładzie z tamtego filmu". **Od teraz:** parę symboli (herb+herb, logo+logo) stawiaj razem w jednym rzędzie nad napisem, każdy wjeżdża na swoim słowie („Polski"→„Hiszpanii"), ruch zmierzony ze wzoru, nie zgadnięty.

4. **Przy nazwisku/stronie użyj PLIKU, który Mikołaj dał, a nie własnego zdjęcia.** Mikołaj: „pobrałem teraz zdjęcie Carvajala i chciałbym, żebyś wstawił to zdjęcie, a nie to, które masz". Powtórka §92.2/§88 (gdy pada konkretna osoba, bierz jej zdjęcie z materiałów, które dostarczył) — gdy w bibliotece/materiałach jest jego plik, zawsze on wygrywa z internetowym.

5. **Żadnych dodatkowych napisów u góry — zostają tylko automatyczne captions mowy i samo logo drużyny.** Mikołaj: „nie dodawaj nowych napisów na górze, tylko zostaw same napisy typu captions… i zostaw tylko logo Getafe". Powtórka §52/§86/§88/§89 (żadnych haseł/etykiet nad captions). Jedyny dozwolony element nad głowami to herb/logo drużyny — i może być trochę większy, bo tego akurat chce.

6. **(dopisane z czatu) Nazwy własne w napisach zawsze poprawnie, a krótkie słowa sprawdzaj na wycinku.** Po tej
   turze napisy wstępu brzmiały „REAKCJA PIŁKA ŻA GATAFĘ” (bełkot z transkrypcji, bo kontrola napisów nie
   przepuściła poprawki z „ę” na „e”), a na końcu zabrakło „nie” w „To nie wiesz, co robisz?” — szybkie „nie”
   zgubiły dwie transkrypcje całego zdania, a Whisper na samym wycinku 0,8 s wokół słowa je usłyszał.
   **Od teraz:** nazwa klubu, zawodnika, miejsca idzie w napisie poprawnie (Getafe, piłkarza), nawet gdy
   transkrypcja ją przekręca; gdy Mikołaj cytuje słowo, którego transkrypcja nie ma, przepisz sam wycinek
   ±0,4 s wokół tego miejsca, zanim napiszesz, że go nie powiedział. Poprawione ręcznie 27.11 w planie.

## 98. Feedback z czatu: REAKCJE PIŁKARZA, napisy i końcówka (27.11.2026)
> Mikołaj: „zdjęcie Carvahala wcześniej znika niż jak się kończy klip. Te napisy są też niedopasowane
> dokładnie (…) mówię „Carvahala” i później dodajesz słowo „hala” (…) Szybciej zakończ (…) zaobserwuj ten profil.”

1. **Zdjęcie osoby trwa do końca ujęcia, w którym o niej mowa**, nie znika w połowie zdania („czy raczej pełny
   szacunek…” to dalej rozmowa o Carvajalu). `do` zdjęcia = koniec segmentu.
2. **Jedno nazwisko = jedno słowo w napisie.** Transkrypcja rozbija nazwiska („Karwa Hala”); w napisie idzie
   „Carvajala” raz, bez doklejonego „hala”.
3. **Ściśnięte czasy słów.** Parakeet daje paczki słów co 0,05 s („w tym samym czasie” w 0,15 s), więc napisy
   wyskakują, zanim słowa padną. Po zbudowaniu planu uruchom `python3 INSTRUCTIONS/scripts/rozsun_napisy.py
   MONTAZ_HF/plan.json --zapisz`: rozkłada takie paczki do najbliższej pauzy w dźwięku wg sylab. Czasy słów po
   pauzie zostają (dźwięk potwierdził, że są dobre; Whisper w tym filmie mylił się o 0,3–0,5 s).
4. **Napis znika razem ze swoim ujęciem** (generator: było +0,4 s, przez co słowa jednej osoby wisiały na drugiej).
5. **Końcówka bez martwych pauz:** po ostatnim słowie ~0,15 s i koniec; pauzę między pytaniem a „Zaobserwuj”
   skróć do ~0,1 s.
6. **Szumy tła (krzyki dzieci, wiatr):** przełącznik „Usuń szumy tła” w projekcie = `"odszumianie": true` w planie.
   Generator puszcza dźwięk każdego nagrania przez DeepFilterNet 3 (`~/.cache/deepfilter/deep-filter`, lokalnie)
   i tnie segmenty z odszumionej ścieżki. Tu: tło −39,5 → −47,4 dB (w samych przerwach do −70…−80), mowa bez zmian,
   Whisper słyszy wszystkie słowa, synchronizacja 0 ms. Gdy Mikołaj mówi o szumach/hałasie, włącz to zamiast filtrów
   ffmpeg (afftdn/agate na krzyki nie działają).

## 99. Feedback z czatu: ZASADY GETAFE (30.11.2026)
> Mikołaj: „ta pomarańczowa smuga (…) zakrywa go, a to ma być tak, że on ma być wycięty z tła i ma się za nim taki
> obrys zrobić”; „zanim pojawiła się taka wielka litera 1 (…) on był wycięty z tła i za nią”; „jak jest b-roll, (…)
> lekkie przybliżenie”; „Messiego i Ronaldo muszą być mniejsze, tak żeby nie zasłaniały jego twarzy”.

1. **Efekt „za osobą” (poświata, wielka cyfra, napis za plecami) = osoba wycięta z tła na wierzchu.** Nigdy plama
   koloru na cały kadr. W przebitce: tło efektu, a nad nim `<video class="clip" src="{{osoba}}" data-start="0"
   data-duration="{{osoba_dl}}" muted>` — generator sam wycina postać (Apple Vision) z AKTUALNYCH ujęć przy każdej
   przebudowie. Nie rób ręcznie seg_N_person.webm: aplikacja przesuwa starty ujęć i taki plik się rozjeżdża (podwójny obraz).
2. **Wielkie cyfry zasad (1/2/3) w Bebas Neue za wyciętym mówiącym**, wskakują na „pierwsza/druga/trzecia”.
3. **Logo wchodzi na słowo, które je nazywa** („…Akademii Getafe”), nie od początku ujęcia.
4. **B-roll pełnoekranowy zawsze z lekkim najazdem** (np. 1,00 → 1,08 przez czas b-rolla), nigdy statyczne zdjęcie.
5. **Zdjęcia osób przy mówiącym: małe, pod brodą, nad napisem.** Powtórka §6/§97.2 — nic nie zasłania twarzy.
6. **Przeciągnięte słowo** („najważnieeejsza”) przyspiesz samo (obraz + dźwięk, atempo ≈1,3–1,35) jako osobny plik
   w MATERIAŁY i osobny segment — inne take'i też je przeciągały. Ujęcie nie zaczyna się od końcówki poprzedniego
   słowa („…kej” z „okej”): granice tnij po energii dźwięku, nie po czasach transkrypcji.

## 100. Feedback z aplikacji: ZASADY GETAFE (30.11.2026)
> Mikołaj: „No dobra, ale jest za mało przybliżeń i oddalej, więc jest z tym problem. Druga sprawa jest taka, że jak on mówi w hiszpańskiej Akademii Getafe, to zrób bardzo mocne przybliżenie na niego, i żeby to logo pojawiło się lekko nad napisami, ale żeby nie wchodziło mu na twarz. Jak on też mówi, czyli skarpetki, to niech pojawią się takie białe skarpetki, ale w pełni wycięte, nie takie ucięte w połowie, tylko takie, jakbyś wziął całą skarpetkę i wyciął. Niech się taka mała pojawi nad napisami. Zdjęcie Messiego i Ronaldo daj trochę niżej, tak żeby było bliżej napisu. Tam, jak on mówi „druga zasada”, i tam jest coś skopane. Jak on mówi „druga zasada”, to po tym mówi jakieś takie dziwne słowo i się uc”

1. **Przybliżeń wciąż za mało — to powtórka §95.2 (i §99.4), więc pilnuj tego najmocniej.** Powiedział: „jest za mało przybliżeń i oddaleń, więc jest z tym problem”. **Od teraz:** samo włączenie `"przyblizenia": "dynamiczne"` to za mało — domyślny zakres 1,0↔1,14 jest dla niego niewidoczny; podnieś częstość i amplitudę skoków (szeroko↔mocno blisko), tak żeby ruch kadru było naprawdę widać, i sprawdź na gotowym pliku, że zmian jest wyraźnie więcej niż poprzednio, zanim oddasz.

2. **Gdy wymienia konkretną nazwę/miejsce/rzecz, wrzuć bardzo mocne, punktowe zbliżenie na mówiącego — mocniejsze niż zwykły skok dynamiczny.** Powiedział: „jak on mówi w hiszpańskiej Akademii Getafe, to zrób bardzo mocne przybliżenie na niego”. **Od teraz:** kluczowe, nazwane momenty dostają osobny, mocny zoom (rzędu 1,5–1,7 na twarz), a nie tylko standardowy akcent — to miejsca, gdzie ma być „uderzenie”.

3. **Zbliżenie na mówiącego także na emocjonalnej/ostatniej kwestii i w puencie.** Powiedział: „na końcu też… zrób takie bliższe przybliżenie na Krzysztofa jeszcze”. **Od teraz:** końcówka i mocne zdania zamykające idą w cięciu bliżej na twarz, nie w planie szerokim.

4. **Przedmiot/produkt, który nazywa, pokaż jako PEŁNĄ wycinankę (nie uciętą w połowie), małą, nad napisem — powtórka §34/§47/§55 (ucięte odpada) + §99.5 (grafika mała, przy napisie).** Powiedział: „niech pojawią się takie białe skarpetki, ale w pełni wycięte, nie takie ucięte w połowie… niech się taka mała pojawi nad napisami… wytnij też te skarpetki z tła”. **Od teraz:** b-roll pełnoekranowy to osobna rzecz, ale gdy pada nazwa przedmiotu, dołóż jego całą wycinankę z tła (cały obiekt, zero amputacji), małą, zakotwiczoną do linii napisów.

5. **Logo/grafika lekko nad napisami, nigdy na twarz — powtórka §97.2/§99.5.** Powiedział: „żeby to logo pojawiło się lekko nad napisami, ale żeby nie wchodziło mu na twarz”, oraz „zdjęcie Messiego i Ronaldo daj trochę niżej, tak żeby było bliżej napisu”. **Od teraz:** kotwicz grafikę do napisu i obniż ją tak, by siedziała tuż nad captionem i pod twarzą — sprawdzaj to na klatce z największym przybliżeniem danego ujęcia.

6. **Tnij na dynamiczny flow: wywalaj zawahania („e”, „no to”) i martwe pauzy w środku zdania.** Powiedział: „na początku przy trzeciej zasadzie robi takie »e«, więc zrób po prostu: trzecia zasada”, „jest taka dziwna przerwa… to musi być takie dynamiczne”. **Od teraz:** po zbudowaniu planu przejrzyj każde zdanie pod kątem wtrąceń i nienaturalnych przerw i dociśnij cięcia tak, żeby mowa płynęła bez zacięć (osobne słowo-filler usuń razem z pauzą, §42/§46).

## 100. Feedback z czatu: ZASADY GETAFE, cięcia (1.12.2026)
> Mikołaj: „jak mówi druga zasada, to mówi chyba myślę, i to nie zostało ucięte (…) po «możesz zawalić egzamin»
> pojawia się słowo «bo», a ma się pojawić od razu «ale» (…) powtarza «tak tutaj, tak tutaj» (…) końcowe zbliżenie
> jest nie w rytm”.

1. **Granice cięć ustalaj w dźwięku, nie w transkrypcji.** Parakeet ściska i przesuwa słowa (np. „zasada” kończy
   się według niego 0,5 s później, a tam już jest „myślę”). Kandydata na cięcie sklej (ffmpeg concat samych zakresów)
   i przepisz Whisperem: ma wyjść dokładnie zdanie, które Mikołaj chce („Możesz zawalić egzamin, ale jesteś…”).
2. **Ujęcie zmierzone ręcznie ma `"reczne_granice": true`** — aplikacja nie przedłuża go wtedy „do pierwszej ciszy”
   (przy szybkiej mowie bez przerw doklejała następne słowo: „zasada, myślę”).
3. **Wtrącenia i powtórki wycinaj w środku ujęcia:** „egzamin | bo | ale” → bez „bo”; „tak tutaj to… tak tutaj to nie
   działa” → „No niestety” + drugie pełne podejście; „Więc… więc tak to wygląda” → tylko drugie. Przerwy ≥0,16 s
   w środku zdania tnij do ~0,05 s z każdej strony.
4. **Przybliżenie w rytm:** skok kadru razem z cięciem albo na akcentowanym słowie (wejście nowego mówiącego od razu
   blisko, drugi skok na słowie-kluczu), nie 0,1–0,2 s po nim. Efekt (poświata) startuje razem z frazą, którą opisuje.

## 101. Feedback z czatu: ZASADY GETAFE, druga runda cięć (1.12.2026)
> Mikołaj: „ucięte jest słowo «druga zasada» (…) «jeżeli nie ma, nie macie na treningu» — tam są te powtórzenia (…)
> powinno być «jeżeli nie macie na treningu, to nie grasz meczu» (…) musisz znaleźć jakiś odpowiedni klip (…) trójka
> pojawia się przed nim na moment (…) «ale jesteś najlepszy w zespole» — b-roll z treningu, inny niż ostatnio”.

1. **Nielogiczne zdanie → poszukaj słowa w innym podejściu i doklej pod b-rollem.** „…to nie trenujesz” zamienione na
   „to nie grasz meczu” z innego take'u (250,90–251,85 s); pod pełnoekranowym b-rollem doklejenia nie widać. Taki
   kawałek dostaje własne "przesuniecie", żeby w planie stał po kolei. Zawsze odsłuchaj całe sklejone zdanie.
2. **Nie tnij na styk końca słowa** („druga zasada” ucięte): koniec ~0,1 s po energii słowa, sprawdzony odsłuchem
   kandydatów (110,20 / 110,30 / 110,40 → wybierz ostatni czysty).
3. **Przeciągnięte głoski** („że…”, „tygodniuuu”, „najważnieeejsza”) → osobny plik z samym tym kawałkiem
   przyspieszonym (atempo 1,35–1,9, obraz razem), nie cięcie w środku samogłoski (to brzmi jak „error”).
4. **B-roll dzielisz zdaniem:** „możesz zawalić egzamin” = klasa, „ale jesteś najlepszy w zespole, więc będziesz grał”
   = trening (inny fragment niż poprzedni b-roll treningu).
5. **Efekt „za osobą” (cyfry 1/2/3) startuje ~0,4 s wcześniej, w poprzednim ujęciu z tą osobą** — wycinek potrzebuje
   ~0,15 s na pierwszą klatkę, inaczej cyfra miga przed twarzą. Kawałki wycinka nie zachodzą na siebie (zakładka =
   klatka podwójnego człowieka). Przebitkę, która przez to wchodzi pod inną (logo we wstępie), daj niżej ("z": 1).

## 102. Feedback z aplikacji: ZASADY GETAFE (01.12.2026)
> Mikołaj: „Komentarze z osi czasu (czas „podgląd” = gotowy film MONTAZ_HF/out/podglad.mp4; przy klipie = czas surowego nagrania). Każdy dotyczy sceny w tym miejscu — obejrzyj tę klatkę, zanim poprawisz: - [podgląd 0:17.1] Tutaj jest nagle takie: „jeżeli ma, to ma być, jeżeli nie ma cię na treningu”. Tutaj wstawiasz jakieś randomowe, a nie wiem, po co. - [podgląd 0:22.1] Tutaj coś napisał cięło, bo nie ma wszystkich napisów, które mówi. - [podgląd 0:26.5] Przed tym, jak on mówi: „jeżeli myślisz, że i tam jest takie jakieś e, takie dziwne”, chcę, żeby się usunął i żebyś przeszedł od razu. Możesz, no możesz.”

1. **Bełkot na cięciu = długie słowo przecięte w pół; sklej i przesłuchaj Whisperem, zanim oddasz.** Powiedział: „jest nagle takie »jeżeli ma, to ma być, jeżeli nie ma cię na treningu«… wstawiasz jakieś randomowe”. To powtórka §100.1 i §101.2 (granice w dźwięku, nie w transkrypcji) — czyli pilnuj tego najmocniej. **Od teraz:** każdy kandydat na cięcie sklejam (ffmpeg concat) i przepisuję Whisperem — musi wyjść dokładnie czyste zdanie, nigdy start/koniec w środku słowa (szczególnie długich jak „nie” 0,64 s).

2. **„Nie odsłucham w trybie bez okna” to nie jest usprawiedliwienie — mapa mowy nie wystarcza do cięć.** W raporcie napisał sam zastrzeżenie, że cięcia opiera na mapie mowy, i właśnie te cięcia Mikołaj zgłosił jako bełkot i ucięte napisy. **Od teraz:** skoro nie słyszę dźwięku, tym bardziej weryfikuję każde cięcie Whisperem na sklejonym fragmencie (§100.1); nie oddaję montażu z adnotacją „gdyby zgrzytało, podaj czas” — to zrzucanie na niego roboty, którą mam zrobić skryptem.

3. **Napisy muszą pokrywać WSZYSTKO, co pada — brak frazy = błąd, nie detal.** Powiedział: „coś cięło, bo nie ma wszystkich napisów, które mówi”. Powtórka §89 i §2 (pełne napisy). **Od teraz:** po każdej zmianie planu transkrybuję gotowy MP4 i porównuję słowo po słowie z napisami; brakująca fraza („w tygodniu”, „Więc tak to wygląda”) wychodzi natychmiast i nie przepuszczam renderu z dziurą w captionach.

4. **„Usuń się i przejdź od razu” = wytnij filler z pauzą i zrób czyste cięcie, nie zostawiaj „e”.** Powiedział: „przed »jeżeli myślisz« jest takie dziwne »e«, chcę żebyś się usunął i przeszedł od razu”. Powtórka §100.6 i §101.3 (wtrącenia + martwe pauzy wycinaj razem). **Od teraz:** przed oddaniem przeglądam każde przejście pod kątem wtrąceń („e”, „no to”) i resztek sąsiedniego słowa i dociskam cięcie tak, żeby następna myśl wchodziła bez zacięcia.

## 103. Feedback z aplikacji: ZASADY GETAFE (01.12.2026)
> Mikołaj: „Komentarze z osi czasu (czas „podgląd” = gotowy film MONTAZ_HF/out/podglad.mp4; przy klipie = czas surowego nagrania). Każdy dotyczy sceny w tym miejscu — obejrzyj tę klatkę, zanim poprawisz: - [podgląd 0:23.8] Przed tym więc jest jakiś taki dziwny, krótki dźwięk. Coś mi tu nie pasuje. Popraw to, żeby było lepsze flow. - [podgląd 0:26.4] Zamiast „po, że takie krótkie e”, i chciałbym, żeby się wyciął. To ma być: „jeżeli myślisz, że możesz”, a nie „jeżeli myślisz, że e możesz”.”

1. **Przyspieszony/samodzielnie zrobiony plik dźwięku może mieć na końcu pusty ogon, który w renderze staje się cyfrowym zerem i trzaska.** Mikołaj: „przed tym jest jakiś taki dziwny, krótki dźwięk, coś mi tu nie pasuje, popraw to, żeby było lepsze flow”. Tu wstawka atempo („w tygodniu”) miała ogon pustej ścieżki = cisza na −210 dB, czyli klik na szwie. **Od teraz:** każdy plik, który sam robię (atempo, concat, przyspieszenia z §99.6/§101.3), po wygenerowaniu przycinam do samej mowy i sprawdzam obwiednię końcówki — żadnej próbki na cyfrowym zerze przy cięciu; szew ma schodzić do szumu tła (~−57 dB), nie do −210 dB. Pustego ogona nie zostawiam i nie „ratuję” go wymianą na inny fragment, tylko domykam źródło.

2. **Przeciągnięta głoska na końcu wstawki brzmi jak osobne „e” — to powtórka §100.6 / §101.3 / §102.4 (wtrącenia i przeciągnięte głoski tnij do czystego słowa), więc pilnuj tego najmocniej.** Mikołaj: „ma być »jeżeli myślisz, że możesz«, a nie »że e możesz«”. Przyciąłem ogon „że” — ten sam błąd zgłaszany już wielokrotnie.

3. **Nie oddawaj montażu z adnotacją „nie dało się odsłuchać, sprawdziłem po energii / jak wolisz inaczej, powiedz” — to powtórka §102.2 (weryfikuj Whisperem, nie zrzucaj wyboru na niego).** W raporcie znów zrobiłem zastrzeżenie o braku odsłuchu i zostawiłem mu decyzję „przyspieszona czy naturalna, wtedy trzask może wrócić”. **Od teraz:** rozwiązuję to sam (zostawiam wersję, której chciał, i usuwam trzask u źródła), a każdy szew weryfikuję przez sklejenie + Whisper, a nie samą obwiednią.

## 104. Feedback z czatu: ZASADY GETAFE, „że” wciąż za długie (1.12.2026)
> Mikołaj: „po tym »jeżeli myślisz, że« dalej jest za długa przerwa. Od razu ma wjechać »możesz zawalić egzamin«”.

1. **Przeciągniętą samogłoskę skracasz do naturalnej długości (~0,1–0,15 s), a nie tylko przyspieszasz.** Przyspieszenie
   ×1,9 zrobiło z 0,7 s „eee” nadal 0,37 s — dla ucha to pauza. Działa: początek samogłoski (~0,08 s) + jej
   naturalne wygaszenie z końca (~0,09 s), sklejone `acrossfade` 30 ms (ta sama wysokość tonu, szwu nie słychać);
   obraz z tego kawałka przyspieszony do tej samej długości. Szukaj samogłoski po obwiedni + dźwięczności
   (autokorelacja) i udziale wysokich częstotliwości (sz/ś/ż), nie po czasach Whispera — on rozkłada je równo.
2. **Cisza między słowami po cięciu: najwyżej ~0,05 s, gdy mówca ciągnie myśl dalej.** Sprawdź obwiednię sklejonego
   fragmentu i przepisz go Whisperem (§102.1).
3. **Prawdziwą przyczyną „przerwy” było odszumianie (DeepFilterNet), które zjadło „ż” w „możesz”**: 0,25 s mowy na
   77 dB zeszło do ~32 dB, więc słychać było „mo… żesz”. Mierz zawsze dźwięk z GOTOWEGO podglądu, nie z surowego
   nagrania (surowe było czyste). Przy włączonym odszumianiu porównaj obwiednię surową z odszumioną dla każdego
   segmentu: ramki, gdzie surowe >65 dB, a odszumione o >25 dB ciszej, to zjedzona mowa. Taki segment dostaje w planie
   `"odszumianie": false` (generator bierze wtedy surowy dźwięk tylko dla niego).
4. Przy wycinaniu z 4K zawsze `-ss` przed `-i`; `atrim` od zera dekoduje cały plik (minuty zamiast sekund).

## 105. Feedback z aplikacji: ZASADY GETAFE (01.12.2026)
> Mikołaj: „Komentarze z osi czasu (czas „podgląd” = gotowy film MONTAZ_HF/out/podglad.mp4; przy klipie = czas surowego nagrania). Każdy dotyczy sceny w tym miejscu — obejrzyj tę klatkę, zanim poprawisz: - [podgląd 0:02.0] Niech to logo odrazu wjedzie jak on zacznie mówić”

1. **Logo wstępu/brandu wjeżdża z pierwszym słowem, nie czeka na swoje słowo‑nazwę.** Mikołaj: „niech to logo odrazu wjedzie jak on zacznie mówić". To doprecyzowanie (częściowo kontra) §60/§97.3/§99.3, które mówią „logo wchodzi na słowo, które je nazywa" — ta reguła dotyczy loga pojawiającego się w środku, gdy pada jego nazwa. **Od teraz:** rozróżniaj dwa przypadki. Logo/herb drużyny w otwarciu (wstęp, scena „kto to jest") traktuj jak element tożsamości sceny i wpuszczaj je animacją dokładnie na pierwszym słowie ujęcia, żeby górna połówka nie stała pusta (spójne z §29/§96 — coś na ekranie od pierwszego słowa). Logo wywoływane nazwą w narracji dalej wjeżdża na tym słowie. Gdy masz wątpliwość, czy dane ujęcie to „otwarcie", pytaj, bo źle zgadnięty moment wjazdu to uwaga, którą zauważa od razu.

## 106. Feedback z czatu: ZASADY GETAFE, przyspieszony obraz i b-roll z wywiadami (1.12.2026)
> Mikołaj: „Znowu jest problem, że tak nagle przyspiesza ten klip, więc zrób tak, że b-roll pojawia się po tym, jak mówię
> »jeżeli myślisz«… klipy z treningu, tam są momenty wywiadów. Chodzi mi o to, żeby cały czas było widać, jak piłkarze
> grają, najlepiej piłkarze z pola… dziesiąty raz poprawiasz to samo. Skup się na tym, żeby po prostu dobrze ciąć.”

1. **Przyspieszony fragment (atempo + setpts) ZAWSZE chowasz pod b-rollem.** Przyspieszony dźwięk przejdzie, przyspieszona
   twarz nie: widać szarpnięcie. B-roll zaczyna się tuż przed przyspieszeniem, na granicy słów („jeżeli myślisz” → b-roll →
   „że możesz…”). Jeśli nie ma czym zakryć, nie przyspieszaj obrazu.
2. **B-roll „trening/gra” = w każdej klatce zawodnicy z pola przy piłce.** Żadnych wywiadów, gadających głów, gestów do
   kamery, pustej murawy, siatki bramki, bramkarza, masażu, rozciągania. Ze zwiastuna bierz 0,4–0,9 s kawałki samej gry
   i sklejaj (cięcia z `select='gt(scene,0.12)'`, każdy kawałek sprawdź arkuszem klatek). Kadr 9:16 ustaw na akcję
   (`crop` z własnym x, a gdy akcja jedzie w bok, x zmienny w czasie); arkusz gotowego b-rolla oglądasz przed wstawieniem.
3. **Przed oddaniem: arkusz klatek z gotowego podglądu w każdym miejscu, które zmieniłem** (8–20 kl./s), nie tylko odsłuch.

## 107. Feedback z czatu: ZASADY GETAFE, „dziwny dźwięk przed »więc«” i ciche „że” — percepcja zamiast tekstu (1.12.2026)
> Mikołaj: „Dalej, przed »więc«, jest taki lekki, dziwny dźwięk… »jeżeli myślisz, że« … takie ucięte, takie ciche…
> to musi być płynne. Nie wiem, dlaczego tyle razy muszę cię prosić. Znajdź jakiś sposób, żebyś po prostu lepiej słuchał.”

1. **Przyczyna wszystkich powtórek: decyzje o cięciach z czasów słów Whispera.** Mijają się z dźwiękiem o 50–500 ms,
   a „eee” i powtórzenia Whisper dokleja do słów albo scala („że… eee możesz” zapisał jako „że możesz”, „nie ma…
   nie ma cię” jako „nie ma cię”). Tak przez kilka rund w filmie siedziały: „eee” przed „czyli skarpetki”, „eee”
   przed „możesz”, powtórzone „nie ma”, strzęp „w” przed „więc” (ujęcie zaczynało się 5 ms przed końcem tej głoski).
2. **Od teraz percepcja (scripts/percepcja/, README tam):** `wyrownaj_slowa.py` (model akustyczny MMS: czasy słów
   z dźwięku, `--sprawdz` = mowa spoza tekstu), `dzwiek.py` (pauzy, oddechy, bezpieczne cięcia, przeciągnięcia),
   `obraz.py` (ujęcia b-rolla: akcja/wywiad/pusty, kadr 9:16 na akcję, arkusz), a po każdym podglądzie
   `odsluch_ciec.py` (aplikacja uruchamia sama). Nic nie oddaję, dopóki odsłuch ma PROBLEMY.
3. **Ciągła mowa sklejana bez pauzy = jeden plik z `acrossfade` 20–40 ms**, nie dwa segmenty (każdy ma wyciszenie
   12 ms → dołek do zera, słychać „ucięte”). Ujęcie, które kończy się na słowie płynącym dalej: `"wygas_s"` 0,06–0,09.
4. **Ręcznie ustawione granice zawsze z `"reczne_granice": true`** — inaczej aplikacja dociąga początek do mapy mowy
   i przywraca wycięte „eee” (tak wróciło „eee czyli”).
5. Generator: odszumiony dźwięk nie jest już kasowany przy sprzątaniu bufora (każdy podgląd odszumiał całe nagranie
   od nowa), segment może mieć własne `wygas_s`/`wejscie_s`.

## 108. Feedback z czatu: ZASADY GETAFE, „c więc” (1.12.2026)
> Mikołaj: „przed tym, jak on mówi »więc tak to wygląda«, tam się pojawia jakieś takie C… A ma być po prostu
> »więc tak to wygląda«. Oceń to i powiedz, co było problemem, i popraw.”

1. **Syk przed słowem to nie jego głoska — sprawdź WIDMO, nie tylko głośność.** Przed „więc” było 150 ms syku
   ze środkiem widma ~5,2 kHz (tak brzmi s/c/oddech). Uznałem go za bezdźwięczne „w” i dołączyłem cały → „c więc”.
   „w”, „m”, „n”, „l”, „j” i samogłoski są dźwięczne (środek widma < 1,5 kHz); syk > 3,5 kHz może należeć tylko do
   słowa, które zaczyna się (kończy) od s/sz/ś/c/cz/ć/z/ż/f/h/ch (lub zwarcia t/k/p). Inaczej to szum — ujęcie zaczyna
   się na pierwszej dźwięcznej klatce słowa (tu 121,75 s), z krótkim wejściem `"wejscie_s": 0.008`.
2. Odsłuch cięć ma regułę SYK PRZED/PO SŁOWIE (porównuje syk na cięciu z pierwszą/ostatnią literą napisu) —
   złapała ten błąd na starym podglądzie i nic poza nim.

## 109. Feedback z czatu: ZASADY GETAFE, „między »tygodniu« a »więc« dziwny dźwięk, nie ma flow” (1.12.2026)
> Mikołaj: „tam dalej jest problem pomiędzy tym, jak on mówi »dwa razy w tygodniu«, a »więc tak to wygląda«. Tam jest
> jakiś taki dziwny dźwięk, nie ma takiego ładnego flow. Coś tu nie gra.”

1. **Prawdziwy układ nagrania: „tygodniu. [pauza] Więc… [e] więc tak to wygląda”** — dwa „więc” i samogłoska wahania
   między nimi. Ani Whisper (całość: „Więc tak to wygląda”), ani ja tego nie widzieliśmy, bo słuchaliśmy całych zdań.
   §108 brał „c” pierwszego „więc” za syk, a cięcie 121,75 s startowało na samogłosce wahania („e-więc”).
   **Od teraz:** każde miejsce, które Mikołaj zgłasza drugi raz, rozbieram na kawałki 0,15–0,4 s i przepisuję
   każdy osobno (Whisper) + wyrównuję z WARIANTAMI tekstu (np. „więc tak” i „więc więc tak”) — dopiero wtedy wiem,
   co tam naprawdę jest.
2. Między zdaniami zostaw ~0,15 s naturalnej ciszy z nagrania (nie dokładaj słowa do słowa) — tu „tygodniu.” +
   0,15 s + „więc tak to wygląda” z drugiego, płynnego podejścia, od pierwszej klatki „w”.
3. Sklejki próbne rób `percepcja/sklej.py` (dokładne długości); ręczny łańcuch ffmpeg z wieloma wejściami
   wydłużył mi sklejki o 0,3–1,6 s i Whisper „słyszał” powtórzenia, których nie było.
4. Odsłuch cięć ma regułę DŹWIĘK PRZED SŁOWEM (mowa rusza na cięciu, a pierwsze wyrównane słowo > 90 ms później).

## 110. Feedback z czatu: SECRET BALL ŚWIĘTA, scenka z grafikami (3.12.2026)
> Mikołaj: „nie rób podziału, tylko zrób tak, żeby widać było moje całe tło. Jest po prostu wycięty ten pasek tła
> i widać, jak wpisuję”; „nie ma być biroli, to ma być po prostu wycięty taki kwadracik nade mną”; „ty to tak
> zedytowałeś, że to wygląda mega scam (…) widać, że wrzuciłeś jakiś biały kwadrat”; „efekt anielski (…) ma być
> jakby za koszulką, nie nachodzić”; „kod rabatowy na zielono na końcu, tak jak w pozostałych filmach”.

1. **Grafika w scence = okienko wycięte w ścianie NAD głową, nie Division i nie pełnoekranowy B-roll.** Pełny kadr
   mówiącego, w tle nad głową zaokrąglone okienko (pasek tła rozsuwa się od środka), postać wycięta z tła
   (`{{osoba}}`) na wierzchu, kadr segmentu stały (`kadry_reczne` + `[[od, 1.0]]`), żeby ściana się nie ruszała.
   Wzór: `timeforfootball/SECRETBALL/Scenka na świeta/.montaz/narzedzia/przebitki.py` (funkcja `okno`).
2. **Czynność pokazuj nagraniem, nie zrzutem** („widać, jak wpisuję”): kawałek nagrania ekranu w okienku,
   mocno przybliżony, w razie potrzeby zwolniony.
3. **Nigdy nie przerabiaj zrzutu ekranu łatkami** (biały prostokąt na usuniętym wierszu, podmieniona liczba).
   Liczba, której nie ma na stronie (198,55 zł) = czysta karta zbudowana od zera w HTML, jedną czcionką, w stylu
   strony (jak karta „Podsumowanie” Kuby). Prawdziwy zrzut tylko bez zmian (np. pasek koszyka 209 zł, klatka bez kursora).
4. **Efekt „za przedmiotem” (anielska poświata za koszulką) = poświata pod wyciętą postacią.** Maska Apple Vision
   łapie trzymaną koszulkę razem z człowiekiem. Delikatnie: poświata ≤ 0,75, promienie ≤ 0,5.
5. **Kod rabatowy Secret Ball na końcu, jak w filmach Kuby Batora:** „KOD: MIKOŁAJ5”, Bebas Neue, #0DFF01, twardy
   czarny cień, wskakuje na słowo „kodem”. Gdy góra kadru jest zajęta okienkiem, kod idzie na klatkę piersiową
   pod brodą (nad napisami).
6. **Kwestia z opisu, której nie ma w nagraniach projektu, bywa w pliku obok** (C3482 nie był dodany do projektu
   i nie miał mapy mowy): przepisz go, zanim powiesz, że czegoś nie nagrano. Mapa mowy z wysokim progiem
   potrafi pominąć cichszy początek klipu; puść ją jeszcze raz z niższym `--prog`.
7. **Aligner MMS potrafi dać start słowa 0,1–0,2 s za późno** („Weź”, „Dobra”, „Stary”), a wtedy cięcie wypada
   w środku pierwszej głoski. Początek ujęcia ustawiaj na obwiedni dźwięku (pierwszy skok > ~45 dB), a regułę
   „DŹWIĘK PRZED SŁOWEM” sprawdzaj obwiednią, zanim cokolwiek przesuniesz.

### 110.2 Druga runda (3.12.2026): TikTok, przejścia, tempo
> Mikołaj: „grafiki aż tak wysoko nie były, bo będą zahaczały o napis »dla ciebie« na TikToku”; „pojawia się zdjęcie,
> a jedno jeszcze nie zeszło — ma być, że jedno znika i drugie się pojawia w tym samym momencie”; „po »Leo Messi
> wielki« od razu ucinaj”; „nie chcę tej części z pudełkiem, bo to za długo trwa”.

1. **Bezpieczna góra kadru TikToka: nic ważnego powyżej ~220 px** (pasek „Obserwowani | Dla Ciebie”). Okienka nad
   głową od 225 px; żeby było na nie miejsce, ujęcie przybliż od góry (`kadry` `[[od, 1.3]]` +
   `srodek_przyblizenia: "540px 0px"`) — głowa zjeżdża niżej, wycinek postaci idzie za kadrem sam.
2. **Dwie grafiki pod rząd = ten sam prostokąt i podmiana w jednej klatce**, bez drugiego rozsuwania i bez
   przenikania (przenikanie przez białe tło okienka dawało biały błysk). Sprawdzaj klatki ±0,05 s wokół cięcia.
3. **Reakcja kończy się na słowie-puencie** („wielki!”) — cięcie ~0,05 s po jego końcu, bez śmiechu i ruchu po nim.
4. **Czynność, która nic nie mówi (otwieranie pudełka), wylatuje** — od kwestii od razu do efektu (obrót koszulki),
   a efekt dźwiękowy (chór) startuje razem z ujęciem, nie dopiero na odsłonięciu.
5. **Kwestia o cenie = zdjęcie produktu z ceną ze screenów Mikołaja** (folder Desktop/SCREENY), w okienku nad głową,
   ułożone obok siebie: zdjęcie + nazwa i cena, bez zmian w pikselach.

## 111. Feedback z czatu: BUTY – AUTA, „tak jak we wzorze” (4.12.2026)

- **Film-wzór znaczy wygląd wzoru, nie luźna inspiracja.** Wzór (peterreitano): zdjęcie auta na CAŁY ekran, produkt
  wycięty unosi się nad nim, autor mały w rogu. Białe/pastelowe tło z kartami i pusty biały „stół” pod postacią to
  inny styl — Mikołaj odrzucił. Przy zdjęciach poziomych: rozmyte tło z tego samego zdjęcia + ostry pas z autem
  (maska zanikająca góra/dół), dół przyciemniony gradientem, żeby nie było szarej plamy.
- **Zdjęcie z opisu, którego nie ma na dysku, = pytanie do Mikołaja od razu**, nie cichy wstęp bez zdjęcia.
- **Zrzuty sklepu: jego czyste zrzuty z Desktop/SCREENY mają pierwszeństwo** przed zrzutami z linku (tam wyskakuje
  okno cookies na pół karty).
- **Nie szlifuj w nieskończoność.** Claude w aplikacji przebudował film 44 razy przez 3 h, gonił fałszywe alarmy
  odsłuchu („FG”, „1979” mówione całością), a Mikołaj czekał bez podglądu. Fałszywy alarm odsłuchu = zostaw i oddaj film.
- **Wycinki postaci w VP8 z alfą** (zbuduj_rolke, glowa_karty). VP9 hyperframes check konwertował przy każdej
  przebudowie (~40 min, „Generuję… ~75%” bez ruchu). Po zmianie podgląd 8 min.

### 111.2 Druga runda (4.12.2026): styl wzoru = zero animacji
- **Postać nie jeździ.** Zmiana miejsca = twarde cięcie na cięciu nagrania (tl.set), jak u gościa z wzoru. Żadnych
  wjazdów, rozmyć, sprężyn, „pop” buta, Ken Burnsa na zdjęciach. Zdjęcia, buty i postać przełączają się w jednej klatce.
- **Cały film w wycięciu**, także wstęp i ujęcia bez tematu — żadnych ujęć „ja na tle biura” pomiędzy.
- **Zdjęcie wypełnia cały ekran** (pionowe zdjęcia od Mikołaja), bez rozmytego pasa góra/dół. Zdjęcia < ~650 px
  szerokości odrzucaj (po powiększeniu do 1080 rozmyte). Sprawdzaj rogi: znaki wodne (✦) przycinaj.
- **Postać podniesiona** ~330 px (dół TikToka zasłania opis), skala ~0.36.
- **Bez dźwięków efektów** (pikanie, plumkanie) w tym formacie.
- **Kod rabatowy w stylu napisów TFF** (Staatliches, biel + #FE90FF, ciemny obrys), logo na białej pigułce, w jednym
  rzędzie poziomo, nisko pod paskiem „Dla Ciebie” (top ≥ 290 px).
- **Whisper potrafi dopisać sylabę („STO-by”)**, której nie ma. Zanim skrócisz ujęcie, sprawdź głośność: cięcie w
  środku głoski = „URWANY DŹWIĘK” w odsłuchu. Tnij w dołku głośności.

### 111.3 Trzecia runda (4.12.2026): napisy, twarz, pisownia
- **Napis nie wchodzi na twarz.** Postać mała w dolnym rogu, napis OBOK twarzy po przeciwnej stronie
  (frazy: "srodek_x_px", "skala" ~0.8, "max_szerokosc_px"). Postać nie zasłania auta: zdjęcie przybliżone od dołu
  (transform-origin 50% 100%, ~1.2×), but tuż nad autem — bez dziury między butem a autem.
- **Nazwy jak w oryginale:** Huracan (bez akcentu), Mercurial (przez C), LFA razem. Słowa z modelu marki
  (Copa, LFA) aligner gubi („Aida”, „le fej”) — dopisz je z czasem z pauz w nagraniu.
- **Nie ucinaj kwestii.** „bym powiedział” było rozbite na dwa podejścia (cichy „bym” + głośny „powiedział”):
  sklej oba, głośniejsze ściszone "korekta_db": -5, koniec "wygas_s": 0.05.
- **Transkrypcja podglądu w out/odsluch bywa STARA** (aplikacja nie odpala Whispera) — zanim powołasz się na
  „Whisper słyszy…”, zrób świeżą: transkrybuj.py --lokalnie na aktualnym podglądzie (~10 s).
- **Whisper źle podaje czasy słów** (±0.5–1 s w miejscach); o momencie napisu decyduje mapa + pauzy w nagraniu.
- **Jedna myśl = jedno zdjęcie** („zarazem LFA, jak i korki Mizuno…” nie przeskakuje na cięciu).
- **Klipy z Mikołajem lekko rozjaśnione** (jasnosc 1.15) — z kamery są za ciemne.

### 111.4 Czwarta runda (4.12.2026): „przeskok” postaci, dubel kwestii
- **Wycięta postać znikała na 1 klatkę na każdym cięciu** („dziwny efekt przeskoku”). Przyczyna: kawałek nagrania
  startuje od 0.02 s, czytnik Apple dokłada wtedy pustą klatkę → pierwsza klatka wycinka przezroczysta, maski o klatkę
  za obrazem. Naprawa: glowa_karty zeruje czas (setpts) przed maskami; glowa_wideo.swift bierze maskę poprzedniej
  klatki, gdy Vision odda pustą. Sprawdzaj: limonkowa koszulka w każdej klatce wokół cięcia.
- **Grafiki z wpisanymi na sztywno granicami ujęć rozjeżdżają się z cięciem**, bo aplikacja przesuwa granice przy
  każdej przebudowie. Granice brać z plan.json i zamrażać ("reczne_granice": true).
- **Fraza napisów nie przechodzi przez cięcie** — dziel ją na cięciu, bo postać zmienia stronę i napis wchodzi na twarz.
- **Mapa słów potrafi źle nazwać podejście** („powiedział” było naprawdę „No bo wie…” innego take'u) → przed sklejeniem
  słowa z innego podejścia przepisz ten kawałek nagrania osobno (transkrybuj.py na wycinku audio).

## 112. Feedback z czatu: GETAFE SIŁOWNIA 2, ćwiczenia i dyktafon (5.12.2026)
- **Cisza w ujęciu z ćwiczeniem to akcja, nie pauza.** Automat aplikacji (wytnij_pauzy) wyciął 0,75 s ze środka skoku
  na skrzynię i 0,2 s między „military” a „press” („jak skoczę na boks, widać, że coś pocięte”, „rób military press
  też ucięte”). Ujęcia z ćwiczeniem i całą krótką kwestią: segment z "bez_ciecia_pauz": true (serwer go pomija).
  Kwestia płynnie w całości, dopiero potem cięcie na ćwiczenie.
- **Stabilizacja z ręki:** scripts/stabilizuj.py (OpenCV, wygładzanie ~12 klatek, przybliżenie 1.06, korekta nie
  większa niż zapas, szarpnięcia > 60 px zostają jako ruch zamierzony). Kolor 1:1, bo klatki idą w YUV, nie przez RGB
  (przez RGB obraz ciemniał o 3–5 poziomów). Wynik w .montaz/stab/, NIE w assets/ (1 GB plików spowalnia render).
- **Napisy = to, co słychać, nie scenariusz.** W scenariuszu „skoki na box / skoki boczne z nogi na nogę”, a mówi
  „rób skoki na skrzynię”, „to rób dynamiczne skoki w bok”. Cichą kwestię zza kamery przepisz osobno na wycinku
  (large-v3, z kontekstem zdania).
- **Pełne odszumianie (DeepFilterNet) zjada cichy głos zza kamery** i zeruje dźwięk ćwiczenia (−85 dB, znika stuk
  lądowania). Głos: "odszumianie": false; ćwiczenie: "odszumianie": 12 (liczba = szum ściszony najwyżej o tyle dB).
  Przełącznik projektu „Usuń szumy tła” nadpisuje plan przy każdym podglądzie, więc musi być włączony w projekt.json.
- **Raport z pracy aplikacji może się rozjechać z planem** (raport: „odszumianie włączone”, plan: false). Sprawdzaj plan.
- **Outro: Mikołaj ma zaczynać mówić od razu po cięciu** („szybciej muszę zacząć mówić”). Ujęcie startuje 0–2 klatki
  przed pierwszą głoską (mierz głośność, nie mapę), a poprzednie ćwiczenie tnij na szczycie ruchu, nie po
  opuszczeniu ciężaru (cisza w końcówce ćwiczenia = „zamuła” przed outro).
- **Ostatnie słowo filmu nie może kończyć się na ostatniej klatce** („pod koniec jest ucięte”): po „profil” zostaje
  ~0,5 s obrazu, żeby animacja obserwowania wybrzmiała.
- **Animacja obserwowania nad głową, gdy Mikołaj tak prosi** ("obserwuj": "nad_glowa": true, "srodek_x_px",
  "srodek_y_px"): kółko nad głową osoby, która mówi „zaobserwuj”, nie na jej klatce piersiowej.
- **Osoba mówiąca puentę ma być na środku kadru** („niech on będzie bardziej wycentrowany, zarazem animacja, jak
  i on”). Gdy w pionowym nagraniu stoi z boku, wytnij kadr z oryginału 4K (ffmpeg crop wokół głowy, osobny plik
  dla tego ujęcia) zamiast przybliżać gotowy obraz 1080 — zostaje ostry. Kółko obserwowania na środku nad głową,
  poniżej górnego paska TikToka (góra kółka ≥ ~300 px).
- **Ćwiczenie ma wybrzmieć** („niech on trochę dłużej robi to military press”): pokaż co najmniej dwa pełne
  powtórzenia, cięcie na szczycie ostatniego.
- **Odpowiedź od razu po pytaniu** („niech szybciej powie »rób military press«”): hasło z dyktafonu tnij ~0,06 s po
  końcu ostatniego słowa, odpowiedź zaczynaj 0,04 s przed pierwszą głoską — razem ≤ 0,15 s ciszy.
- **Ćwiczenie kończy się PRZED krzykiem/stęknięciem** („niech się zakończy przed tym krzykiem na końcu”): znajdź
  skok głośności w ćwiczeniu i tnij tuż przed nim, nawet jeśli ruch nie dobił do szczytu.

## 113. Feedback z czatu: POLSKA KADRA, kafelki na twarzy i złe zdjęcia (8.12.2026)

- **Zdjęcia nie mogą wchodzić na twarz** („nachodzą te grafiki na moją twarz”). W ujęciu „gadająca głowa” broda
  kończy się ok. 800–830 px (1080×1920); kafelki i duże zdjęcie zaczynaj od ~850 px, a kończ nad napisami
  (napis ~1275 px). Zawsze sprawdź klatkę z kafelkami, czy nie zasłaniają ust ani brody.
- **Druga runda (8.12): „za często mi te zdjęcia nachodzą na twarz”.** Winne były dynamiczne przybliżenia: skala
  wokół środka twarzy spycha brodę w dół (~+50–150 px), prosto na zdjęcia. Gdy pod twarzą stoją zdjęcia, plan ma
  `"przyblizenia_kotwica": "broda"` (przybliżenie wokół brody — twarz rośnie w górę, broda stoi), napisy
  `styl.napis.srodek_pierwszej_linii_px` ~1460, zdjęcia od ~930 px (bliskie ujęcie ~960 px). Sprawdzaj brodę w
  KAŻDEJ klatce ze zdjęciem (Vision, kontur twarzy; Vision zawyża brodę o ~50 px), nie na 3 przykładowych.
- **Trzy kafelki „X, Y, Z → zawód”: wszystkie wchodzą RAZEM i od razu rozmyte, a każdy wyostrza się NAGLE
  (~0,12 s), gdy pada jego słowo** („żeby się tak nagle odblurowywały”). Nie wchodzą po kolei z niczego. Ta
  konkretna prośba wygrywa z ogólną zasadą „bez wskakiwania z rozmycia”.
- **Zdjęcia od Mikołaja (Pobrane, ten sam dzień) zastępują dobrane przeze mnie.** Zestaw je z kwestiami po treści
  (budzik 3:00 → „do trzeciej nad ranem”, oko → „oczy dookoła głowy”, polscy kibice → „tłum 500”). Zdjęcia
  „stockowe na siłę” z Commons (ochroniarz Putina, CCTV zamiast oczu, budzik 6:37 przy „trzeciej”) były
  „kompletnie złe”: zdjęcie ma pokazywać DOKŁADNIE to, co pada w kwestii, z piłkarskim kontekstem, jeśli się da.

## 114. Feedback z czatu: UNITED CZY UNITED, wycięcie z tła i zdjęcia drużyn (10.12.2026)

- **„Jestem wycięty z tła, za mną zdjęcia” = układ z BUTY – AUTA (§111), nie postać na cały ekran.** Mikołaj mały
  w dolnym rogu (skala ~0.34, dół ~1600 px), na każdym cięciu przeskakuje na drugą stronę (tl.set, bez ruchu),
  napis obok twarzy po przeciwnej stronie (frazy: srodek_x_px 320/760, srodek_y_px 1120, skala 0.8).
  W środku jednej kwestii przeciętej pauzą postać zostaje po tej samej stronie.
- **Zdjęcia dynamicznie: „hop, hop, hop”.** Nowe zdjęcie na cały ekran co ~0,3 s i na każdym cięciu, każde inne.
  Jeden kolaż na całą kwestię („wklej i tyle”) = źle.
- **Bez przejść i bez ciemnego gradientu.** Żadnych zanikań, winiet, ciemnych teł kolażu, Ken Burnsa — twarde cięcia.
- **Jakość zdjęć to wymaganie, nie dodatek.** Sukces = kinowe, ładne (podnoszenie pucharu, konfetti, race,
  drużyna z trofeum), porażka = widać, że drużyna jest smutna (głowy w dłoniach, płacz, na kolanach), dramat
  z okładki/ostatniej strony gazety. Kadr 9:16 ze zdjęcia ma mieć ≥ 700 px szerokości (pionowe ≥ 700 px szer.,
  poziome ≥ 1250 px wys.), bez znaków wodnych, bez napisów stron, bez zrzutów ekranu wyników. Zastępniki „w
  nastroju” z Commons (kibice zamiast spadku, płaczący Messi w stroju Argentyny przy Barcelonie) = za słabe:
  szukaj w artykułach portali (Guardian, BBC, Marca, kicker, strona klubu), większe wersje z parametrów CDN.
- **Zdjęcia od Mikołaja mogą leżeć w Pobranych**, nie w folderze projektu: gdy opis mówi „popobierałem zdjęcia”,
  sprawdź ~/Downloads z tego dnia, zanim powiesz, że ich nie ma. Jego niskiej rozdzielczości (< 650 px) i zrzuty
  wyników/tabel, których nie da się przyciąć do pionu, zastąp lepszymi z tej samej chwili.
- **Słowo pod progiem mapy mowy.** Mapa przy progu −45 dB zgubiła ciche „kibicujesz” przed „Schalke” (mikrofon
  odłożony) i w filmie zostało samo „Schalke”, choć napis mówił „kibicujesz?”. Przy cichym nagraniu policz mapę
  jeszcze raz z --prog −55 dla każdej kwestii i porównaj granice segmentów z obwiednią głośności.
- **„Wow” + cięcie + „kibicujesz Schalke” = źle**; zostaje samo pełne „Kibicujesz Schalke?”.
- **Sprawdź, co naprawdę jest w planie, zanim opiszesz to w raporcie:** raport mówił o odszumianiu DeepFilterNet,
  a plan miał "odszumianie": false.

### 114.1 Druga runda (10.12.2026): strona = nastrój, porażka ciemniej i wolniej, głos
- **Strona postaci zależy od nastroju, nie od cięcia.** Ekscytacja (sukces) zawsze po jednej stronie, spokojne
  „Czy… kibicujesz X” (porażka) zawsze po drugiej. Przeskok na każdym cięciu = „za często switchowałeś”.
- **Część negatywna:** zdjęcia 2× rzadziej (~0,6 s, tempo liczone po całym bloku, bez dodatkowej zmiany na cięciu
  „Czy…” → kwestia), przyciemnione (brightness ~0.55, lekko mniej nasycone), postać też przyciemniona (~0.72)
  i trochę większa (0.34 → 0.42). Zmiana wyglądu postaci twardo, na granicy sukces/porażka.
- **Jego ujęcia trochę jaśniejsze** ("jasnosc" segmentu ~1.15; wycinek postaci powstaje z segmentów, więc też).
- **Głos z odłożonego mikrofonu:** samo odszumianie nie wystarcza — dudni (200–500 Hz ~8 dB nad 1–4 kHz) i jest
  cichy (−19 LUFS). Plan: "filtr_glosu": true (FILTR_GLOSU_DALEKI w zbuduj_rolke.py: highpass 90, −6 dB @250,
  −3 dB @450, +5 dB @2,8 kHz, +3 dB półka 6,5 kHz, kompresor 3:1). Sprawdzaj pasma i LUFS gotowego podglądu.
  „makeup” w acompressor to MNOŻNIK, nie dB (5 = +14 dB, film wyszedł −12 LUFS); 2,8 daje −16 LUFS.

### 114.2 Trzecia runda (10.12.2026): muzyka z memów pod nastrój
- **Mikołaj sam pobiera muzykę** (tu dwa memy Mr Incredible do ~/Downloads: „Becoming Canny” = coraz radośniej,
  „Becoming Uncanny” = coraz mroczniej). Szukaj świeżych mp3 w Pobranych, kopiuj do assets/dzwieki.
- **Taki utwór to ciąg krótkich części** (każda ~3–4 s). „N-ty dźwięk od początku” = N-ta część. Granice
  znajdź na spektrogramie (ffmpeg showspectrumpic: pionowe cięcia) i potwierdź skokiem głośności w oknach 10 ms.
  Uncanny: 4. część = 11,08–14,80 s.
- **Pod entuzjazm część pozytywna, pod spokojne pytanie część negatywna**, jeden dźwięk na cały blok nastroju
  (nie osobno na każde cięcie). Kolejne drużyny dostają coraz dalsze, mocniejsze części rosnącego utworu.
- Wycinek przycięty do długości bloku, 0,15 s wyciszenia na końcu, każdy wyrównany do −25 LUFS (≈9 dB pod
  głosem −16), w planie "dzwieki" z "glosnosc": 1.

## 115. Feedback z aplikacji: CS GO (12.12.2026)
> Mikołaj: „Brakuje przejść pomiędzy klipami, na przykład, żeby było widać, że biorę pudełko, otwieram i jest strzał, nie? Nie masz pokazywać klipu ze strzałem z pistoletu, tylko ma być sam dźwięk. Strzał ma się pojawić od razu, gdy otwieram pudełko, za każdym razem. Jak masz te skrzynki z sesa, to masz pokazać od razu już ten klip, jak te skrzynki się przesuwają, prawda? Jak jest to losowanie Jak mówię, jest koszulka piłkarska, to fajnie, żeby te trzy koszulki były tak razem obok siebie, żeby one miały taki lekki cień za sobą, ale żeby były PNG, żeby nie były na białym tle. I po tym, jak mówię: „jest koszulka piłkarska”, to żeby było cięcie, bo w tym momencie jest taka przerwa, że odkładam pudełko i ta”

1. **Rzecz, do której się odwołujesz dźwiękiem, pokazuj dźwiękiem, nie klipem — i zgraj go z akcją na ekranie.** Mikołaj: „nie masz pokazywać klipu ze strzałem z pistoletu, tylko ma być sam dźwięk… strzał ma się pojawić od razu, gdy otwieram pudełko". **Od teraz:** efekt dźwiękowy (strzał, chór) startuje dokładnie w klatce akcji na nagraniu (otwarcie pudełka), a źródłowego klipu, do którego się odnosi, nie wstawiam w obraz. Pokrewne §110.2.4 (dźwięk startuje z ujęciem, nie na odsłonięciu).

2. **Gdy on reaguje głosem, otwieranie/reakcję ZOSTAW; wycinaj tylko czynność niemą.** Mikołaj: „przed boxem z Messim musi być widać, jak otwieram, parę sekund… mówię »o kurde« i pokazuję koszulkę". **Od teraz:** to doprecyzowanie §110.2.4 (tam niemе otwieranie pudełka wylatywało). Rozróżniaj: akcja bez słowa → wytnij; akcja z reakcją/mową („o kurde") → pokaż kilka sekund przed odsłonięciem. Ustal jeden schemat (otwieram → reakcja → strzał → koszulka) i trzymaj go.

3. **Ustalony schemat stosuj do KAŻDEGO powtórzenia, nie tylko pierwszego.** Mikołaj: „za każdym razem", „w przypadku Arsenalu zabrakło procesu", „w przypadku Liverpoolu też zabrakło". **Od teraz:** kiedy wypracuję wzorzec sceny (otwieranie+reakcja+strzał, karta ceny, ikonografika), przechodzę po wszystkich wystąpieniach i sprawdzam, że każde jest zrobione tak samo. Brak konsekwencji między boxami to uwaga, którą zauważa od razu.

4. **Klip, do którego się odnosisz („losowanie", przesuwające się skrzynki), pokaż od razu na słowie, które go nazywa.** Mikołaj: „jak masz te skrzynki z cs-a, to masz pokazać od razu już ten klip, jak te skrzynki się przesuwają… jak jest to losowanie". **Od teraz:** gdy narracja odwołuje się do konkretnej animacji/klipu, wstawiam go dokładnie na tej kwestii, zamiast opisywać słowem.

5. **Grupę produktów pokazuj jako wycinki PNG z miękkim cieniem, nigdy na białym tle.** Mikołaj: „żeby te trzy koszulki były obok siebie, lekki cień za sobą, ale żeby były PNG, żeby nie były na białym tle". **Od teraz:** kilka produktów układam obok siebie jako PNG z przezroczystością + delikatny cień (powiązane §41/§47 — szukaj gotowego PNG, białe tło zdejmij wypełnieniem od brzegu).

6. **Karta ceny = mało napisów, produkt po lewej, cena po prawej, wg jego screena.** Mikołaj: „przemodeluj, żeby było mniej napisów, żeby było widać ten box i po prawej cenę, tak jak kiedyś mi to zrobiłeś". Powtórka §110.2.5 i §79 (zdjęcie + cena, bez zmian w pikselach, ze screenów z Desktop/SCREENY) — pilnuj tego najmocniej.

7. **Po kwestii-kluczu tnij od razu, nie zostawiaj martwej przerwy (odkładanie, bezruch).** Mikołaj: „po »jest koszulka piłkarska« żeby było cięcie, bo w tym momencie jest przerwa, że odkładam pudełko i nie chcę tego". Powtórka §100.6/§101.3/§102.4 (wtrącenia i martwe pauzy wycinaj) — rozciągnięta na pauzy wypełnione niemą czynnością.

8. **Nie dodawaj ozdobnych strzałek/wskaźników, jeśli o nie nie prosił.** Mikołaj: „usuń tę strzałkę, bo nie podoba mi się". **Od teraz:** do kierowania uwagi używam ruchu/światła/skali, nie dorysowuję strzałek na własną rękę.

9. **Podsumowanie buduj jako czystą ikonografikę wg jego struktury, z animowanym ujawnieniem rabatu.** Mikołaj: „małe ikonografiki trzech boxów… łączna suma koszulek, poniżej koszt 209 × 3 i profit… jak przekreślasz kodem, niech suma zniknie i pojawi się obniżona o -5% i nowy profit… gdzie pokazuję palcem, pokaż kod zielony »MIKOLAJ5« jak w starych filmach". **Od teraz:** składam HTML w jego kolejności (suma produktów → koszt → profit), rabat ujawniam przez zniknięcie starej liczby i pojawienie się nowej, a zielony kod wpuszczam dokładnie na geście/słowie, które go wywołuje. Zielony kod na cue to powtórka §110.5.

## 115. Feedback z czatu: SECRET BALL – BOX CS (12.12.2026)
- **„Losowanie” ze skrzynki CS = moment, gdy skiny przesuwają się w pasku**, nie zamknięta skrzynka na starcie
  nagrania z gry. Wycinek z linku zaczynaj od pierwszej klatki paska (tu 7,25 s z 16 s nagrania). Sprawdź
  kontaktówką samego pliku w assets, czy pierwsza klatka to już ruch. Montażysta dwa razy wziął początek
  nagrania (stojąca skrzynka), choć notatka w planie mówiła „losowanie od razu”.
- **Otwieranie boxa przed każdą koszulką**: krótko widać, jak otwiera, plus jego reakcja. Sam dźwięk strzału
  (bez obrazu pistoletu) w chwili otwarcia, za każdym razem.
- **Plansza ceny** = sam produkt plus duża cena po prawej, prawie bez napisów, bez strzałek. Ceny z jego
  zrzutów; euro przeliczane na zł (kurs w raporcie).
- **Podsumowanie** = ikonki 3 koszulek z sumą, ikonki 3 boxów z kosztem, zysk. Po „z moim kodem” stary koszt
  się przekreśla, wchodzi koszt −5% i nowy zysk, a pod palcem zielony kod MIKOLAJ5.
- Limit użycia w trakcie montażu w aplikacji („You've hit your session limit”) zatrzymuje zadanie jako błąd.
  Po odnowieniu wznów „poprawki” w tej samej sesji, zamiast zaczynać od nowa.
- **(runda 2, ten sam dzień) Przy poprawkach sprawdzaj CAŁY pierwotny opis, nie tylko ostatni feedback.**
  Mikołaj wkleił ponownie cały opis montażu. Po sprawdzeniu brakowało trzech rzeczy z pierwszej wersji opisu:
  - wycentrowania („klip jest przesunięty za bardzo do prawej”);
  - licznika „ile wychodzimy na plus” przy kwestii o cenie;
  - szybkich cięć otwierania pierwszego boxa (zrywanie pasków → wieko → „o kurde”).
  **Od teraz:** przed każdym podglądem przechodzę punkt po punkcie przez `opis_montazu` z projekt.json.
- **Wycentrowanie = `"przytnij": [x, y, szer, wys]` w segmencie** (piksele nagrania po obrocie, proporcja 9:16).
  Wycinek robiony jest przed skalowaniem, więc z 4K nie traci ostrości. Gdzie jest twarz, mierzy
  `scripts/twarz` na segmencie. Tu twarz była przy x ≈ 690/1080. Ujęcia z koszulką w rękach zostają
  szerokie, bo koszulka wypełnia prawą stronę.
- **Dźwięk z jego linku ma pochodzić z tego linku.** Montażysta podpisał jako „strzał” syntetyczny szum
  (anoisesrc), zamiast wyciąć strzał z filmu z linku. **Od teraz:** efekt wycinam z pobranego pliku (tu
  szczyt przy 3,2 s) i sprawdzam w logu, skąd wziął się każdy plik w assets.
- **Licznik zysku** = biała liczba w zielonej pastylce, rośnie od 0 do zysku na słowie „plusie” / „na plusie”.
  Stawiaj go tam, gdzie nie ma głowy (przy Messim pod kartą produktu). Zielony tekst nad włosami był
  nieczytelny, a szary „BOX −209 ZŁ” zlewał się ze ścianą, więc dla szarego używaj #3a3a3c.
  Przy kolejnej koszulce rośnie dalej, łącznie. Licznik liczy setter (onUpdate nie działa w renderze, §85).

### 115.1 Trzecia runda BOX CS (12.12.2026): karty cen, cisza w cięciach, kod jak u Kuby
- **Karta ceny = POZIOMO, jak listing w sklepie:** zdjęcie po lewej, tytuł i opis po prawej, cena pod spodem.
  Robiona jako JEDEN obrazek (`.montaz/karty_cen.py`, Avenir Next), a nie zrzut pionowy ani obrazek z tekstem
  dołożonym obok jako osobny obiekt. Gdy cena ma być zaakcentowana (tu box), **czerwony flamaster** podkreśla ją
  na słowie o cenie (`Apple.linia`, dwie kreski).
- **Wszystkie ceny w grafikach zawsze w złotówkach.** Euro ze zrzutu przeliczam po kursie z dnia (tu 4,45).
- **Bez liczników różnicy przy koszulkach.** Przy każdej koszulce pokazuję samą cenę. Bilans jest dopiero w
  podsumowaniu.
- **Podsumowanie = biały blok jak wklejona grafika z Canvy:** 3 koszulki obok siebie + cena, 3 boxy obok siebie
  + cena, pod spodem zysk. Jedno białe tło, wszystko w jednym obrazku. Stan „z kodem −5%” to drugi obrazek,
  który się podmienia. Box = wycinanka z jego zdjęcia produktu.
- **Kod rabatowy = styl z jego wcześniejszego filmu, nie mój pomysł.** Najpierw szukam wzoru na Drive (tu
  „secret2.2.mp4” Kuby Batora): jaskrawozielony #0AFE00, Anton, czarny cień, nad głową, wjazd z rozmyciem.
  Mikołaj: „dajesz po prostu swoje założenia i nie sprawdziłeś tego”.
- **Wycinaj każdą chwilę bez mowy:** odkładanie pudełka po zdaniu (stuk), przebieranie koszulki w pudełku,
  zawieszenie w środku zdania („Kurde, ale… aż się nie spodziewałem” = dwa cięcia).
- **Kolejność kwestii od Mikołaja to scenariusz.** Usuwam to, czego nie chce słyszeć (tu „biorąc pod uwagę cenę
  boxa i koszulki”), i zaczynam część od momentu, który wskazał (wieczko + „chwila prawdy”, strzał przed
  następną kwestią).
- **PNG obok siebie: przytnij do treści i daj równe kolumny.** Różne marginesy w plikach przesunęły koszulkę
  Man Utd w prawo.

### 115.2 Czwarta runda BOX CS (12.12.2026): riser + błysk, kod przy palcach
- **Każde podniesienie koszulki to klimaks.** Lekko przed nim (1,6 s) narasta riser i urywa się dokładnie w chwili,
  gdy koszulka jest w górze. Wtedy przez koszulkę przechodzi skośny pas światła z cichym „dzyń”.
  Riser musi naprawdę rosnąć od ciszy: gotowy `riser.wav` z PUCHAROWICZE od 0,8 s był płaski, więc
  zrobiłem własny `riser_koszulka.wav`.
- **Błysk tylko po koszulce:** maska z klatki po kolorze koszulki (czarna/różowa, czerwona, turkusowa). Maska
  musi mieć PRZEZROCZYSTOŚĆ (RGBA), bo szary PNG przepuszcza wszystko i pas szedł przez cały kadr. Adres
  maski podaję z ukrytego `<img>` (`mk.src`), nie z `url()` w CSS szablonu.
- **Kod pokazywany gestem stoi tam, gdzie są palce,** a nie nad głową. Rozciąga się od środka razem z
  rozsuwaniem dłoni. Pod nim nie ma jego napisów. Budownik ma teraz poprawkę: ostatnia fraza znika z
  końcem swojego ujęcia, zamiast wisieć do końca filmu.
- Słowo zapowiadające przed lepszą kwestią („Lionel” przed „The one and only Leo Messi”) wycinam.
- Własne dźwięki trzymam w `assets/materialy`, bo budownik sam kopiuje do `assets/sfx` i wywraca się na tym
  samym pliku.

### 115.3 Piąta runda BOX CS (12.12.2026): bez risera, błysk w ramach koszulki
- **Riser wycięty w całości** („jakiś do kitu, nie chcę w ogóle risera”). Mój syntetyczny riser się nie sprawdził.
  Riserów nie dodaję, dopóki Mikołaj sam o nie nie poprosi z konkretnym przykładem. **Dźwięk błysku zostaje**
  (`blysk.wav`, „bardzo dobry”).
- **Błysk NIE może wyjść poza koszulkę.** Jedna maska z jednej klatki nie wystarcza, gdy koszulka się rusza (przy
  Messim pas wychodził poza czarną koszulkę). Robię maskę DLA KAŻDEJ KLATKI (30/s) z czystego źródła, w tym samym
  kadrze co w filmie (przybliżenie i przesunięcie dopasowane do podglądu), i podmieniam ją setterem. Maska:
  największy spójny kawałek, bez krawędzi pudełka i półki, lekko zwężona (erozja 3 px). Lepiej, żeby błysk nie
  doszedł do samej krawędzi, niż żeby wyszedł poza nią.
