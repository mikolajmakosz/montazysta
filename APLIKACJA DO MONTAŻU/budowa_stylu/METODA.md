# Budowa stylu animacji z filmu-wzoru

Mikołaj zobaczył gdzieś efekt (Instagram, YouTube, Pinterest, TikTok) i chce go mieć jako styl
w Montażyście. Twoje zadanie: **gotowy szablon, który odtwarza ten efekt 1:1**, sprawdzony renderem
obok wzoru. Tak powstały Gazeta, Tablica + kartki, Instax i Migawki (`presety/*`) — zajrzyj do nich,
szczególnie `presety/migawki/` (szablon + skrypt `zbuduj.py`): to wzorzec jakości.

**Najpierw Read `budowa_stylu/WYTYCZNE.md`** — zasady jakości i błędy z 31.10 (telewizor narysowany
w CSS, gazeta z za małym tekstem). Obowiązują razem z tą metodą; przy sprzeczności wygrywają wytyczne.

Mikołaj ocenia, porównując klatki z wzorem. Wyłapuje odchylenia, których „na oko” nie widać.
„W podobnym klimacie” to dla niego błąd. Każdą liczbę (czas, pozycję, skalę, kolor) **zmierz**.

## 0. Co dostajesz

W poleceniu: folder stylu `presety/<slug>/`, link albo plik wzoru, zakres czasu efektu (od–do),
opis Mikołaja, co mu się podoba, i dla jakiego układu ma działać (B-roll / Division / oba).
Opis Mikołaja jest ważniejszy niż Twoja interpretacja: jeśli pisze, co jest kluczowe, to jest kluczowe.

## 1. Rozłóż wzór na klatki

```
python3 "<APLIKACJA>/budowa_stylu/wzor.py" --zrodlo "<link albo plik>" --od <od> --do <do> --cel "<folder stylu>"
```
Potem **obejrzyj (Read) wszystkie arkusze** `wzor/arkusz_*.jpg` i przeczytaj `wzor/analiza.txt`
(jasność, różnica, cięcia, białe klatki, uderzenia dźwięku). Nie pomijaj arkuszy — błysk trwa 1–2 klatki.
Pojedyncze klatki w pełnej rozdzielczości: `ffmpeg -ss <t+0.3> -i wzor/wzor.mp4 -frames:v 1 k.png`.

Zapisz w `RAPORT_BUDOWY.md` sekcję **„Rozpis wzoru”**, zanim napiszesz kod:
- oś czasu klatka po klatce: co się dzieje od której do której klatki (np. „#8 biała, #9 zdjęcie 1 z 56% bieli”);
- warstwy od spodu do wierzchu; co jest tłem, co wjeżdża, co stoi;
- **tempo**: co ile klatek cięcie / ruch; czy ruch jest płynny, czy skokowy (12/15 kl/s) — sprawdź po
  `różnica` w analizie: przemienne 0/duża = skokowy;
- **ruch kamery i elementów zmierzony**: wybierz element (np. napis, krawędź zdjęcia, twarz — wykryjesz ją
  `presety/migawki/twarz_zdjecie plik.png`), zmierz jego pozycję/wielkość w 5–10 klatkach, z tego skala,
  przesunięcie, punkt zaczepienia i krzywa (dopasuj easing do zmierzonych punktów albo wpisz punkty wprost);
- kolory zmierzone z pikseli (RGB), krój pisma (podobny z bundla HyperFrames albo litery rysowane, jak
  pikselowy nametag w Migawkach), wielkości liter w px kadru 1080×1920;
- faktury: ziarno, papier, światło, winieta, rozmycie — z tego, co widać;
- dźwięki efektu (uderzenia z analizy), jeśli należą do efektu, a nie do muzyki;
- **ruch w 3D zmierzony narzędziem**: `python3 "<APLIKACJA>/budowa_stylu/ruch.py" --wideo wzor/wzor.mp4
  --obszar x0,y0,x1,y1` (płaska, stała rzecz, w % kadru 1. klatki). Tabela: przesuw, najazd (szer),
  obrót, L/P i G/D (obrót w przestrzeni). Wpisz do rozpisu krzywe, nie tylko „lekki ruch”;
- **materiały**: co jest zdjęciem / renderem 3D (→ potrzebne prawdziwe zdjęcie, `szukaj_zdjec.py`),
  a co płaską grafiką; **skala pisma** w px kadru 1080×1920 i liczba linii w kadrze;
- lista warstw optyki (głębia ostrości, blik, krzywizna, winieta, cienie, ziarno) — każdą odhaczysz na ławce;
- **co jest treścią wzoru, a co stylem**: konkretne zdjęcia, imiona, teksty zastąpią USTAWIENIA;
  układ, czasy, ruch, faktury odtwarzasz dokładnie.

## 1b. Materiały

Gdy we wzorze jest sfotografowana rzecz albo faktura, znajdź zdjęcie na wolnej licencji:
```
python3 "<APLIKACJA>/budowa_stylu/szukaj_zdjec.py" --szukaj "crt television" --cel "<folder stylu>/_zdjecia"
python3 "<APLIKACJA>/budowa_stylu/szukaj_zdjec.py" --pobierz 7 --lista "<folder stylu>/_zdjecia/lista_crt-television.json" --jako "<APLIKACJA>/presety/_wspolne/<styl>_tv.jpg"
```
Kilka haseł po angielsku, obejrzyj arkusze, wybierz kąt/światło/proporcje jak we wzorze. Wycinanie tła:
`npx hyperframes remove-background`. Obróbkę zdjęcia (wycięcie ekranu, maska, przebarwienie) zrób skryptem
w folderze stylu, żeby dało się ją powtórzyć. Licencja trafia do `LICENCJA.txt` sama.

## 2. Szablon `presety/<slug>/szablon.html` — kontrakt aplikacji

Wzór techniczny: `presety/migawki/szablon.html` i `presety/tablica-kartki/szablon.html`.
- `<template>` z `#root` `data-composition-id="{{id}}"`, 1080×1920, skrypt rejestruje
  `window.__timelines["{{id}}"] = tl` (paused). Na górze komentarz: co to za efekt, przebieg, pola.
- Blok `// ===== USTAWIENIA (zmieniaj tylko to) =====` … `// ======`: `START = {{t:START}}`,
  `KONIEC = {{t:KONIEC}}`, `uklad = "broll"` (Division: `root.style.clipPath = "inset(0 0 50% 0)"`,
  wysokość sceny 960), listy zdjęć / tekstów. Wszystko inne liczy się samo z długości `KONIEC − START`.
- Tylko deterministycznie: bez `Math.random()` (stałe tablice albo ziarno), bez fontów z sieci,
  bez `fetch`. Pliki stylu (faktury, dźwięki) do `presety/_wspolne/` (aplikacja kopiuje je do
  `assets/style/`), w szablonie ścieżka `assets/style/<plik>`.
- Napisów w szablonie **nie rób**: napisy generatora leżą na wierzchu na środku kadru (y ≈ 960 px,
  na ławce to „PRZYKŁAD”). Gdy efekt ma ważny element na środku, napisz w opisie stylu, gdzie mają iść napisy.
- Jeśli zdjęcia trzeba przygotować (kadr pod twarz, wycięcie tła, wspólna wielkość twarzy),
  **napisz skrypt w folderze stylu** (wzór: `presety/migawki/zbuduj.py`, `presety/tablica-kartki/kadry.py`),
  a nie zostawiaj tego Claude'owi przy montażu. Skrypt ma odrzucać zdjęcia, które zepsują efekt, i mówić czemu.

## 3. Znane błędy — sprawdź każdy przed oddaniem

Z poprawek, które Mikołaj musiał wymuszać (szczegóły: `INSTRUCTIONS/LEKCJE.md`, `STYLE ANIMACJI/ZASADY.md`):
1. **`fromTo` / `from` w GSAP rysuje stan startowy od razu** (najazd kamery widoczny od 1. klatki).
   Ruchy w dalszej części osi: `tl.set` i `tl.to` z `immediateRender: false`, stan startowy `tl.set(…, 0)`.
2. **Nie podmieniaj `src` obrazka w trakcie** — renderer łapie klatkę przed wczytaniem (LEKCJE §36).
   Każde zdjęcie to osobny `<img>`, przełączany `visibility`.
3. **Twarz zawsze na środku i w całości widoczna**: nic jej nie zasłania (inne zdjęcia, kartki, napisy),
   nie jest ucięta krawędzią, nie jest przesunięta w bok („krzywo”, „karygodne” — 31.10).
4. **Ucięta postać nie wchodzi do filmu** (LEKCJE §47): wycinanka z obciętą głową/ramieniem = zmień zdjęcie.
5. **Pomiar tekstu przed wczytaniem fontu** daje złą szerokość i napis wychodzi poza kadr — mierz na canvasie
   z fallbackiem albo rysuj litery sam.
6. **Nic, czego nie ma we wzorze**: żadnych czerwonych lass, pieczątek, „edycja specjalna”, logo kanału,
   ciemnych pasów pod napisami, ozdobników „dla klimatu” (LEKCJE §52, ZASADY).
7. **Ruch skokowy tam, gdzie wzór jest skokowy** (LEKCJE §53), płynny tam, gdzie płynny. „Od razu” = bez tweena.
8. **Dźwięk z jednym uderzeniem**: sprawdź obwiednię pliku (np. `click.mp3` ma dwa uderzenia, bierz 0,03–0,115 s);
   biblioteka: `~/.claude/skills/media-use/audio/assets/sfx`. Głośność ok. `data-volume="0.18"`.
9. **GSAP interpolujący `filter` od „none”** daje czarne sylwetki (LEKCJE §66) — ustaw filtr startowy jawnie.
10. Zdjęcia w efekcie: kolorowe, bez znaków wodnych i logo agencji.
11. Efekt nie może zależeć od tego, ile trwa przebitka w sposób, który go psuje: przetestuj długość wzoru
    i dłuższą (np. ×1,5) — czy tempo zostaje takie jak we wzorze, a dodatkowy czas idzie tam, gdzie powinien.

## 4. Ławka: render obok wzoru, poprawki, powtórka

Zrób kopię szablonu `presety/<slug>/_test.html` z wypełnionymi USTAWIENIAMI: czasy `{{t:0}}` i
`{{t:<długość efektu>}}`, zdjęcia `assets/test/zdjecia/01.jpg`…`08.jpg` (piłkarz, różne kadry; jeśli styl
ma skrypt przygotowania zdjęć, uruchom go na nich), tekst jak we wzorze. Potem:
```
python3 "<APLIKACJA>/budowa_stylu/lawka.py" --styl "<folder stylu>" --test "<folder stylu>/_test.html" --dlugosc <D> --obszar x0,y0,x1,y1 [--uklad division]
```
(`--obszar` jak w ruch.py: płaska rzecz, której ruch porównać; bez niego ruch nie jest sprawdzony.)
Obejrzyj (Read) **każdą** parę `_test/duze/para_*.jpg` i `_test/duze/zblizenie_*.jpg` w pełnej wielkości,
`_test/porownanie_klatki.jpg` (rytm co 0,1 s), przeczytaj `_test/ZGODNOSC.txt`, `wyglad.txt`, `ruch_porownanie.txt`.
Po każdej rundzie wypisz w raporcie, co na parach jeszcze się różni (materiał, optyka, skala, ruch, kolor).
Popraw i powtórz, **min. 3 razy, aż**:
- cięcia, błyski i zmiany zdjęć wypadają w tych samych chwilach co we wzorze (±1 klatka);
- elementy stoją w tych samych miejscach (±3% kadru) i mają te same proporcje;
- ruch ma ten sam zakres i charakter (±10%), łącznie z obrotem w przestrzeni i najazdem (`ruch zgodny`);
- `wyglad.txt` nie mówi „WYGLĄD INNY” (wielkość pisma, ostrość w pasach, kontrast, ziarno), albo
  różnica wynika tylko z treści testowej (zasada 10 w WYTYCZNE);
- patrząc na pary, nie umiesz wskazać różnicy materiału, optyki ani skali;
- nic z listy w punkcie 3.
Jeśli styl ma działać w Division, przetestuj też `--uklad division`.
Na koniec skopiuj `_test/porownanie.mp4` do `presety/<slug>/porownanie.mp4` (to obejrzy Mikołaj).

## 5. Oddanie

- `preset.json`: `nazwa`, `opis` (pierwsze zdanie: „Gotowa animacja: szablon.html w folderze stylu…”;
  potem przebieg efektu, co Claude ustawia przy montażu, jakich zdjęć potrzeba, gdzie napisy),
  `referencje` zostaw (aplikacja dopisała link i wzór).
- `RAPORT_BUDOWY.md`: rozpis wzoru, co odtworzone i jak zmierzone, wynik porównania (konkretnie:
  „błyski w klatkach #8 i #68 jak we wzorze, najazd 1→1,22 w 10 klatkach…”), czego nie dało się zrobić
  i dlaczego. Pisz prosto, po polsku.
- Krótka sekcja stylu w `STYLE ANIMACJI/ZASADY.md` (2–5 punktów: co jest kluczowe w tym efekcie).
- Nie zmieniaj innych stylów, `serwer.py`, `web/` ani instrukcji montażu.

Po oddaniu aplikacja uruchamia **krytyka** (`budowa_stylu/KRYTYK.md`, osobny Claude). Ocena poniżej 8/10
wraca do Ciebie jako lista różnic — popraw wszystkie, ławka, raport (do 3 rund).

## 6. Poprawki od Mikołaja

Dostaniesz je w tej samej rozmowie po obejrzeniu `porownanie.mp4`. Każda uwaga to **trwała zasada stylu**:
popraw szablon, przepuść ławkę jeszcze raz, dopisz zasadę do komentarza w szablonie i do ZASADY.md,
uzupełnij RAPORT_BUDOWY.md („Poprawka N: …, sprawdzone: …”).
