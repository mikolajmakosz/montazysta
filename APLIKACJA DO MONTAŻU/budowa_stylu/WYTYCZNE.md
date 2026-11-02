# Wytyczne jakości: styl ma być 1:1 ze wzorem

Czytaj przed KAŻDĄ budową i poprawką stylu (razem z `METODA.md`). Mikołaj ogląda wzór i render
obok siebie. Jeśli widzi „inną rzecz w podobnym klimacie”, styl jest zły, nawet gdy liczby w raporcie
wyglądają dobrze. Jego słowa z 1.11: „tańsza, podrobiona wersja tego, co jest na oryginalnym filmie”.

## A. Co poszło źle 31.10, żeby się nie powtórzyło

**Telewizor („Grafika na starym telewizorze”)**
- Wzór to fotorealistyczny, brudny kineskop z zakrzywionym szkłem, mocnym blikiem, cieniami,
  magnetowidem pod spodem i drewnianą półką.
- Build narysował telewizor w CSS: płaskie prostokąty z zaokrąglonymi rogami.
- Ruch: we wzorze telewizor **obraca się w bok** (stosunek lewej do prawej krawędzi 1,00 → 1,16)
  i **najeżdża** (+8%). Render tylko się przesuwał.
- Raport napisał „zgodne”, bo mierzył średnią jasność i przesuw w poziomie.

**Gazeta („Pojedyncze hasło z gazety”)**
- Wzór:
  - duże litery wąskiego kroju groteskowego, ok. 110 px wysokości w kadrze 1080×1920;
  - 5–6 linii w kadrze;
  - słowo w środku zwartego akapitu;
  - głęboka głębia ostrości z pionowym rozmazaniem;
  - prawdziwy pomięty papier.
- Render: tekst 42 px, szeroki krój, 15 drobnych linii, papier z szumu SVG.

**Wniosek:** jasność, pozycja i tempo to za mało. Trzeba porównać **wygląd** (materiał, optyka,
skala liter, krój) i **ruch w 3D** narzędziami oraz własnymi oczami w pełnej wielkości.

## B. Zasady

1. **Prawdziwe zdjęcia zamiast rysunku.** Gdy we wzorze jest sfotografowana albo wyrenderowana rzecz
   (sprzęt, papier, pokój, stół, ściana, ręka), bazą stylu jest prawdziwe zdjęcie
   (`szukaj_zdjec.py`: Wikimedia Commons, wolne licencje).
   - CSS/SVG tylko dla tego, co we wzorze jest płaską grafiką: napisy, paski, kształty.
   - Faktury (papier, korek, kurz, szkło) też ze zdjęć, a nie z `feTurbulence`.
   - Wybierz zdjęcie o tym samym kącie, świetle i proporcjach co wzór. Wycinaj tło
     (`npx hyperframes remove-background`) albo maskuj. Przyciemnij i przebarw do kolorów wzoru (pomiar).
   - **Materiał z samego wzoru: tylko ze zgodą.** Domyślnie wzór służy wyłącznie do pomiaru (cudza praca,
     a Mikołaj publikuje swoje filmy). Gdy polecenie mówi **„Mikołaj ma zgodę autora wzoru”** (pole
     `budowa.zgoda_autora`), bierz materiał prosto ze wzoru, bo to najkrótsza droga do 1:1:
     - tło, przedmiot, faktury i całe ujęcie z `wzor/zrodlo.*` (cały film, nie tylko zakres; często jest
       tam dłuższe albo czystsze ujęcie tej samej sceny);
     - z wyciętego materiału usuń **treść autora**: jego napisy, obraz na ekranie, twarze, logo. Zakryj je
       łatką z sąsiednich klatek albo z czystego fragmentu;
     - treść Mikołaja wstaw w to samo miejsce, śledzoną rogami z `ruch.py` (`ruch_wzor.json` →
       `matrix3d` na klatkę), z blikiem, krzywizną i ziarnem nałożonymi na wierzch jak we wzorze;
     - wzór ma zwykle niższą rozdzielczość (np. 720×1280): skaluj do 1080×1920 bez rozmazania (lanczos +
       lekkie wyostrzenie) i napisz w raporcie, jaka była rozdzielczość źródła;
     - efekt dłuższy niż ujęcie we wzorze: zwolnij albo zapętl tak, żeby nie było widać szwu
       (np. odbicie w czasie), i opisz to w raporcie.
   - Bez zgody, gdy nie ma identycznej rzeczy na wolnej licencji, weź najbliższą i napisz w raporcie, czym się różni.
2. **Optyka warstwami.** Wszystko, co wzór robi „obiektywem” i światłem, to osobna warstwa,
   sprawdzona w zbliżeniu (`duze/zblizenie_*.jpg`):
   - głębia ostrości (rozmycie rośnie z odległością od płaszczyzny ostrości, często kierunkowe);
   - blik i odblask na szkle;
   - krzywizna ekranu (beczka);
   - winieta;
   - cienie (kontaktowe i od obiektu);
   - poświata, aberracja, ziarno;
   - brud i rysy.

   Każdą warstwę z „Rozpisu wzoru” wypisz i odhacz.
3. **Ruch w 3D.** Zmierz go `ruch.py` na płaskiej, stałej rzeczy (obudowa, brzeg kartki).
   - Zmienia się L/P albo G/D → rzecz **obraca się w przestrzeni**. Użyj `perspective` + `rotateY/rotateX`
     albo `matrix3d` z rogów (`ruch_wzor.json` ma rogi na każdą klatkę, można je wpisać jako klatki kluczowe).
   - Zmienia się „szer” → najazd.
   - Odwzoruj całą krzywą, nie tylko początek i koniec. Cel: `ruch_porownanie.txt` → „ruch zgodny”.
   - **matrix3d tylko przez `attr`**: `tl.set(el, {attr: {style: "transform:matrix3d(...)"}})`. GSAP przy
     `{transform: "matrix3d(...)"}` rozkłada macierz na x/y/skalę i gubi perspektywę, więc obraz „pływa”
     jako płaski równoległobok (telewizor 1.11, trzy rundy po 5/10).
   - Miejsce, w które wklejasz treść (ekran, kartka), mierz **na każdej klatce** wzoru, a nie start/koniec
     z interpolacją. Uwaga na treść, która rusza się sama (najazd na zdjęcie w ekranie): śledź ramkę, nie treść.
4. **Skala i krój pisma.**
   - Zmierz wysokość wielkich liter i małego „x” w px kadru 1080×1920
     (`wyglad.txt` → „szczegol”, plus pomiar na pełnej klatce `ffmpeg … -frames:v 1`) i ile linii mieści się w kadrze.
   - Ustal krój: szeryfowy czy bez, wąski czy szeroki, grubość. Dobierz font z bundla HyperFrames
     albo systemu (`fc-list`).
   - Porównaj wyrenderowane słowo z wycinkiem wzoru obok siebie, aż kształt liter się zgadza.
   - Wzór miesza kroje (różne gazety)? Mieszaj tak samo.
5. **Różnorodność jak we wzorze.** Gdy wzór co chwilę pokazuje inną stronę, gazetę czy zdjęcie, każda
   wersja różni się tym samym co we wzorze (krój, wielkość, układ, odcień papieru, przechył), a nie samym tekstem.
6. **Kolor i światło.** Zmierz kolor cieni i świateł, kierunek światła i temperaturę. Gradacja
   (`npx hyperframes media-treatment`) na końcu, a nie zamiast.
7. **Treść a styl.** Treść zastępują USTAWIENIA, ale wygląd i miejsce treści należą do stylu. Przykład:
   obraz na ekranie TV jest czarno-biały, zakrzywiony razem ze szkłem, pod blikiem.
8. **Raport bez naciągania.** „Zgodne” piszesz tylko tam, gdzie narzędzie mówi OK (`ZGODNOSC.txt`,
   `wyglad.txt`, `ruch_porownanie.txt`). Wszystko, co jeszcze się różni, wypisz wprost, także
   w podsumowaniu dla Mikołaja.
9. **Kiedy oddać:**
   - `ZGODNOSC.txt` bez „INNY/NIEZGODNY” (albo z wyjaśnieniem, że różnica to treść testowa);
   - obejrzane wszystkie `duze/para_*.jpg` i `duze/zblizenie_*.jpg`;
   - w raporcie lista „co jeszcze różni”;
   - **minimum 3 rundy ławki**.
10. **Ławka z treścią podobną do wzoru.** Gdy wzór ma portret, daj portret. Gdy wzór ma słowo „Create”,
    daj podobne słowo. Wtedy różnice na parach to różnice stylu, a nie treści.

## C. Krytyk

Po Twoim oddaniu aplikacja uruchamia **niezależnego krytyka**: osobnego Claude'a, który nie zna Twojej
rozmowy i dostaje tylko pary wzór | render, zbliżenia, `ZGODNOSC.txt` i opis Mikołaja. Wystawia ocenę
1–10 i listę różnic.
- Poniżej 8 dostajesz tę listę z powrotem. Popraw każdą pozycję i przepuść ławkę.
- Nie tłumacz się. Jeśli różnica wynika z treści testowej, zmień treść ławki (zasada 10).

## D. Na co Mikołaj patrzy (z jego poprawek)

- Czy rzecz się **obraca**, a nie tylko przesuwa; czy szkło jest **zakrzywione**; czy są **cienie i błysk**.
- **Skala**: duże litery, mało linii, słowo „otoczone literami ze wszystkich stron” jak w środku grubego akapitu.
- Czy to **ten sam przedmiot**, a nie „jakiś telewizor”.
- Twarz zawsze w centrum i cała, nic jej nie zasłania (Migawki, tablica).
- Nic, czego nie ma we wzorze (ozdobniki, pasy, logo).
