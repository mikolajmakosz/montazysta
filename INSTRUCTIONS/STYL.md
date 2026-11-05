# Styl — skąd każda liczba

Wszystkie pomiary z plików w `ANIMATIONS/EXAMPLES` (2160×3840, 60 kl/s),
przeliczone na kadr 1080×1920 (÷2). Wartości robocze siedzą w `styl.json`;
ten plik mówi, skąd się wzięły, żeby dało się je zweryfikować albo powtórzyć
pomiar na nowym przykładzie.

## Napisy (od 4.11.2026: 1:1 jak u montażysty)

Mikołaj 4.11: napisy mają być **jeden do jednego** jak w najnowszych filmach jego montażysty
(Dysk: folder z filmami, `secret2.2.mp4` 26.10, `secret1.mp4`, `dyscypliny2.mp4`). Pomiary w 4K
(2160×3840, 60 kl/s), przeliczone ÷2. Wzorcem jest najnowszy `secret2.2` (montażysta ustawia
wielkość ręcznie, więc w starszych filmach rozstaw linii bywa 95–117 px). Klatki wzoru:
`STYLE/TFF/wzor_*.jpg`.

| Cecha | Wartość | Skąd |
| --- | --- | --- |
| Krój | **Staatliches** (`fonts/Staatliches-Regular.ttf`, OFL, ma ą ę ł ż ś ź ć ń ó) | porównanie 56 krojów przy tej samej wysokości wersalika: pokrycie liter „BO Z NAZWISKIEM" 0,82 (Barlow Condensed 0,77, Bebas 0,72, Anton 0,65) i szerokości 3 linii ±6 px |
| Wysokość wersalika | 78,5 px | „BO Z NAZWISKIEM": 157 px w 4K (samo białe wypełnienie) |
| Rozstrzelenie | −0,015 em, spacja +0,012 em | szerokości linii co do piksela: „BO Z NAZWISKIEM" 623 px, „TY STARY" 323 px; przerwy między literami jak we wzorze |
| Środek pierwszej linii | 1329 px | góra wersalika 1284–1291 px, dół 1358–1367 px w 8 klatkach |
| Rozstaw linii | 108 px | druga linia 1389–1399 px od góry |
| Wyrównanie | każda linia wyśrodkowana w swojej **pełnej** postaci; słowa od razu na docelowym miejscu | „BO" pojawia się z lewej, linia rośnie w prawo |
| Najdłuższa linia | 680 px, dłuższa się zmniejsza | „TEGO PIŁKARSKIEGO" i „I NUMEREM PIŁKARZA" mają po 678–680 px i mniejszy wersalik |
| Biel | `#FFFFFF` | |
| Fiolet | `#FE90FF` | „NADZIEJĘ" na ciemnym tle; na jasnym wychodzi `#FFA0FA` (kompresja) |
| Zielony | **brak** | Mikołaj: zielony to zupełnie inny napis (np. „KOD: MIKOŁAJ5" u góry); klasa `zielony` jest fioletowa |
| Obrys | ciemnoszary `#282828`, 9,5 px, zaokrąglony, krawędź rozmyta 1 px, **pod** poświatą | pasma jasności co 4–8 px od litery na ciemnym jeansie (`MAM NADZIEJĘ`) i na białej koszulce (`TEGO PIŁKARSKIEGO`); model dopasowany symulacją, błąd ~6/255 |
| Poświata | w kolorze słowa (biała/różowa), **krótka**: rozmyte litery `0 0 6px` + `0 0 14px`, **nad** obrysem, pod literami; stale krycie 0,2; przy wejściu rozbłysk 0,6, gaśnie do ~0,4 s | 5.11 (Mikołaj: „zbyt świecą”): po wejściu wzór nie ma szerokiej poświaty, tylko słaby blask przy literach; rozbłysk sięga ~8 px. Dawne `0 0 30px` usunięte |
| Wejście słowa | ~0,2 s: krycie 0→1 w 0,08 s; skala 100→**108%** w 0,07 s i z powrotem w 0,1 s; poświata rozbłyska do 0,6 w 0,1 s i gaśnie do 0,2 w 0,4 s (5.11); obrys dochodzi od 0,06 s przez 0,14 s | „NADZIEJĘ” (0,15–0,35 s) i „NUMEREM” klatka po klatce w 60 kl/s; render kalibracyjny na tym samym tle: rozbłysk ±10–20 jasności w każdej klatce |
| Wyjście frazy | twarde, gdy pada pierwsze słowo następnej | |
| Interpunkcja | bez przecinków i kropek, zostają `?` i `!` (generator sam usuwa `,.;:…`) | „BOXA?”, „DOWALONE!”, ale „TY STARY A JAKBYM” bez przecinka |

Fiolet (dobór z 3 filmów): **jedno słowo-klucz na frazę**, czasem dwa albo żadne: rzeczownik, o który
chodzi („NADZIEJĘ", „BOXA?", „KOSZULKĘ?", „KLUB", „ANGLII?", „ERLING", „REPREZENTACJA",
„EUROBASKECIE"), nazwy, **liczby też fioletowe** („249 ZŁOTYCH", „DRUGIE MIEJSCE"). Frazy: 1–2 linie,
2–4 słowa w linii, do ~18 znaków.

Poprzedni styl TFF (Anton, lawenda `#DA80FA` + zielony `#60FC08`, poświata bez obrysu, pomiary
z `ANIMATIONS/EXAMPLES`) jest zapisany w `styl.json → _tff_do_3_11_2026`.

## Zdjęcia

| Cecha | Wartość | Skąd |
| --- | --- | --- |
| Szerokość | ~53–58% kadru (do ~580 px) | `f747…` 0,8 s (Ronaldo) i 9,1 s (drużyna) |
| Położenie | wyśrodkowane w poziomie, na klatce piersiowej osoby, tuż nad napisem | j.w. |
| Zaokrąglenie rogów | ~12 px | wycinek rogu w 4K: łuk ~25 px |
| Cień | miękki, ~30 px, ~50% krycia, lekko w dół | profil jasności przy krawędzi: 175 → 95 na 60 px w 4K |
| Ramka / flaga / obrót | **brak** | |
| Wejście | zoom od ~20% rozmiaru do 100% z rozmyciem znikającym w trakcie, **~0,18 s**, wyhamowanie | `f747…` 8,93–9,10 s, 10 klatek |
| Wyjście | twarde, razem z cięciem albo podmianą na następne zdjęcie | `f747…` ok. 3,1 s |

Uwaga o kadrowaniu: rozmiary zdjęć z przykładów działają przy planie średnim
(widać klatkę piersiową). Przy bliskim selfie zasłaniają usta — wtedy
zmniejsz zdjęcia w `plan.json → styl` (patrz LEKCJE §6).

## Rytm

| Cecha | Wartość | Skąd |
| --- | --- | --- |
| Cięcia | co 1,6–2,3 s (4 z 5 przykładów); jeden 4,5 s | `ffmpeg select=gt(scene,0.3)` na każdym przykładzie |
| Typ cięcia | twarde, bez przejść | klatki wokół cięć w 60 kl/s |
| Przeplot | dwa ujęcia / dwa stroje na zmianę + przybliżenia | przegląd klatek co 2 s |

## Do zweryfikowania

- Prawdziwy plik kroju „Capital" — po zdobyciu podmień w `styl.json` i
  `fonts/`, a pomiar proporcji z tabeli powtórz, żeby potwierdzić.
- Czy przykłady mają efekty dźwiękowe (whoosh przy zdjęciach, pop przy
  słowach) i muzykę w tle — nie sprawdzone.

---

# Styl edytorski

Wprowadzony w rolce CLAUDE W 4 KROKACH na prośbę użytkownika („tym razem
napisy mają być inne, zmienne estetycznie"). Źródło: 5 inspiracji w
`CLAUDE W 4 KROKACH/CAPTIONS DO INSPIRACJI`; **bazą jest inspiracja 4**
(`cc3cfcff…`, „create culture not content") — wybór użytkownika.

## Kroje (rozpoznane porównawczo, jak Anton w stylu TFF)

| Rola | Krój | Skąd |
| --- | --- | --- |
| grotesk (wszystko poza kluczami ozdobnymi) | **Helvetica Neue** — systemowa w macOS, `local()` w Chrome | inspiracje 2, 3, 4, 5: kształty a/e/g/y, ciasne odstępy |
| szeryfowa kursywa | **EB Garamond Italic** | insp. 5 „is built in private": kształt b/p, jednopiętrowe a; Playfair za kontrastowy, Instrument Serif za wąski |
| pisany | **Pinyon Script** | insp. 1 „Seize": „z" z długą pętlą pod linią, „S" z zawijasem; ma „Ś" |

## Inspiracja 4 w liczbach (kadr 1080×1920, ten sam co nasz)

| Element | Rozmiar | Krój |
| --- | --- | --- |
| „create" — wstęp | ~54 px | Helvetica Neue Regular |
| „culture" — klucz | ~184 px | Helvetica Neue **Medium**, odstępy ~−0,045 em |
| „not" | ~54 px | Regular, pod kluczem od ~45% szerokości |
| „content" — dopowiedzenie | ~87 px | Regular |

W inspiracji kompozycja stoi na 22–38% wysokości, biała na szarej ścianie.
U użytkownika ściana jest prawie biała, a głowa zaczyna się na ~33% —
dlatego tekst jest **ciemny** (`#161616`) i stoi w pasie **215–600 px**.

## Ruch

Inspiracje są statyczne, więc ruch przeniesiony z rytmu rolek TFF: każde
słowo wchodzi na swój start w mowie, w docelowym miejscu, z rozjaśnieniem i
uniesieniem o 10 px w 0,16 s (miękkie, „edytorskie" — do potwierdzenia
przez użytkownika). Pigułka wchodzi skalą 0,9 → 1 w 0,22 s.

## Akcent

`#D97757` — pomarańcz z materiałów Claude'a i z pigułki „VIDEOGRAPHER" w
insp. 1. Na jasnej ścianie sam kontur ma kontrast 1,9:1, więc pigułka jest
**wypełniona** z ciemnym tekstem (~5,7:1).
