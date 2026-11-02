# Raport budowy: POJEDYNCZE HASŁO Z GAZETY (1.11, wieczór)

Wzór (pin 926897167079011015, 0–3 s, 720×1280, 30 kl/s): co 3–4 klatki inna strona tej samej pomiętej kartki;
10 różnych stron w pętli. Zmierzone narzędziem na każdej stronie:
- marker żółty, zawsze w tym samym miejscu: x 172–548, środek y 526 (kadr 720) → x 258–822, y 788 (kadr 1080);
  kolor na papierze rgb(223,218,106) → mnożony #FCF579; wysokość markera ≈ 1,83 × wysokość wielkiej litery;
- słowo wypełnia marker (atrament ok. 470 px w kadrze 1080, ~115 px wysokości liter, Oswald ~150 px);
- rytm stron: 4,4,3,3,4,3,3,3,3,4 klatki;
- linie nad (nagłówek, ścieżka strony) i pod słowem (akapit); rozmycie rośnie z odległością od słowa, pod słowem pionowe smugi.

Zbudowane:
- papier: prawdziwa kartka ze wzoru bez tekstu (97. percentyl jasności z 30 stron, pole markera uzupełnione fakturą
  z góry, duchy rozmytego tekstu wygładzone) → _wspolne/gazeta-slowo/papier.jpg;
- 7 krojów Google (OFL) jak we wzorze, lokalnie w _wspolne/gazeta-slowo/fonty;
- szerokość słowa liczona z tablicy szerokości znaków (bez czekania na fonty w przeglądarce), więc każde polskie słowo
  trafia w marker; długie słowo = mniejsze litery i szerszy marker (sprawdzone na „odpowiedzialność”);
- 10 stron odtworzonych ze wzoru (krój, grubość, układ linii), tekst wokół po polsku (do zmiany w USTAWIENIACH).

Ławka 3,0 s broll + 1,2 s division: marker, położenie słowa, kroje, rytm i papier zgodne. wyglad.txt zgłasza różnice
(krawędzie, kontrast, ostrość) — inny tekst wokół (polski zamiast angielskiego) i trochę inne gęstości linii.
Co jeszcze się różni: linie pierwszego akapitu na kilku stronach są nieco ostrzejsze niż we wzorze; papier w dolnej
części ma lekkie ślady tekstu wzoru (pod rozmytym akapitem prawie niewidoczne). Krytyka nie uruchamiałem.
Narzędzia: narzedzia/buduj_gazete.py + szablon_wzor.html (pomiary stron i metryki krojów).
