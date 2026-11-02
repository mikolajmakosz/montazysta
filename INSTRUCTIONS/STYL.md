# Styl — skąd każda liczba

Wszystkie pomiary z plików w `ANIMATIONS/EXAMPLES` (2160×3840, 60 kl/s),
przeliczone na kadr 1080×1920 (÷2). Wartości robocze siedzą w `styl.json`;
ten plik mówi, skąd się wzięły, żeby dało się je zweryfikować albo powtórzyć
pomiar na nowym przykładzie.

## Napisy

| Cecha | Wartość | Skąd |
| --- | --- | --- |
| Krój | „Capital" (nazwa w programie użytkownika); roboczo **Anton** | Porównanie proporcji 18 krojów przy tej samej wysokości wersalika: wzorzec 8,26, Anton 7,64, Oswald 8,85, Montserrat 14,04. Krój „Capital" z Qbotype odpada — nie ma ą/ę/ł/ż, a przykłady je mają. |
| Wysokość wersalika | 59,5 px (3,1% kadru) | `d0f2…` 8,5 s, „NA PEWNO NIE MA": 119 px w 4K |
| Rozmiar fontu | 69 px | 59,5 / 0,86 (wersalik Antona to 0,86 em) |
| Rozstrzelenie | 0,033 em | domyka różnicę szerokości Anton vs wzorzec (909 → 983 px w 4K) |
| Środek pierwszej linii | 1430 px (74,5%) | `d0f2…` 73,5–76%; `f747…` do 77,5% |
| Biel | `#FFFFFF` | |
| Lawenda | `#DA80FA` | `f747…` 0,8 s, „SPŁAKANY", najczęstszy kolor w 4K. W `d0f2…` wychodzi `#EF81FA` — różnica między rolkami/kompresją |
| Zielony | `#60FC08` | `f747…` 52–53 s, podpis „47 BRAMEK" |
| Poświata | czarna, rozmyta ~10–12 px, lekko w dół | przekrój jasności pod literą: 200 → 43 → 29 dB ponad 20–24 px w 4K, ciemniej tuż pod literą |
| Kontur | **brak twardego konturu** | to, co wygląda na kontur, to poświata |

### Animacja napisów

Zmierzona klatka po klatce w 60 kl/s (`d0f2…` 0,00–0,77 s; `f747…` 2,98–3,25 s):

- **słowo po słowie**: każde słowo pojawia się, gdy pada w mowie
  (`NIE` 0,13 s → `NIE MA` 0,33 s → `NIE MA POLAKA` 0,47 s);
- słowa stoją **od razu na docelowych miejscach** — linia jest wyśrodkowana
  pod pełną frazę, więc pierwsze słowo pojawia się z lewej strony;
- wejście słowa: rozjaśnienie w **~0,05–0,1 s** (3–6 klatek przy 60 kl/s),
  bez skalowania i bez ruchu;
- fraza znika w chwili, gdy pada pierwsze słowo następnej — także po cięciu.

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
