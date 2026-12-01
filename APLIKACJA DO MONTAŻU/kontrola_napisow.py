"""Kontrola napisów planu z transkrypcją (mapy mowy klipów), po każdym montażu Claude'a i przed renderem.

  python3 kontrola_napisow.py <folder projektu> [--napraw]   → lista błędów, kod 1 gdy są

6.11.2026, film HAIKU/OPUS/FABLE. Mikołaj: „napisy pojawiają się w złych momentach i mają złą transkrypcję
moich faktycznych słów”. Claude w tle zapisał cały plan bez polskich znaków („sie”, „gre”, „wyszly”,
„przelomowy”), bo pisał pliki przez powłokę i zgubił ogonki.

Każde słowo napisu w planie ([tekst, czas, …]) porównuję ze słowem transkrypcji w tym samym klipie
i w tym samym czasie (± TOL s):
  1. Słowo bez polskich znaków, które w transkrypcji je ma („zdziwie” ↔ „zdziwię”): --napraw wpisuje
     wersję z transkrypcji, bez pytania (to zawsze błąd zapisu, nie zamierzona zmiana).
  2. Słowo bez polskich znaków, którego nie da się dopasować (np. „wyszla” przy transkrypcji „wysła”):
     błąd, wraca do Claude'a.
  3. Słowo, przy którym w transkrypcji nic nie ma (± TOL s): napis w złym momencie, błąd.
  4. Cały plan bez ani jednego polskiego znaku, gdy w transkrypcji są: błąd.
Zmiany pisowni nazw (Opust 48 → Opus 4.8) są dozwolone: liczy się czas, nie litery.
"""
import json
import os
import re
import sys

TOL = 0.3
PL = "ąćęłńóśźżĄĆĘŁŃÓŚŹŻ"
DO_ASCII = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")


def rdzen(s):
    return re.sub(r"[^0-9a-z]", "", s.lower().translate(DO_ASCII))


def ma_pl(s):
    return any(c in PL for c in s)


def wczytaj(sciezka):
    with open(sciezka, encoding="utf-8") as f:
        return json.load(f)


def main():
    folder = os.path.abspath(sys.argv[1])
    napraw = "--napraw" in sys.argv
    projekt = wczytaj(os.path.join(folder, ".montaz", "projekt.json"))
    plan_sc = os.path.join(folder, "MONTAZ_HF", "plan.json")
    plan = wczytaj(plan_sc)
    if "frazy" not in plan:
        print("OK: plan bez fraz (napisy edytorskie albo brak napisów)")
        return 0
    # słowa transkrypcji każdego klipu (czasy klipu) + słownik pisowni z polskimi znakami z całego projektu
    slowa, slownik = {}, {}
    for k in projekt.get("klipy", []):
        if not k.get("mapa") or not os.path.exists(os.path.join(folder, k["mapa"])):
            continue
        m = wczytaj(os.path.join(folder, k["mapa"]))
        ws = [(s["start"], s["tekst"]) for fr in m["fragmenty"] for s in fr["slowa"]]
        slowa[os.path.basename(k["plik"]).lower()] = ws
        for _, t in ws:
            czyste = re.sub(r"[^\wąćęłńóśźżĄĆĘŁŃÓŚŹŻ]", "", t)
            if ma_pl(czyste):
                slownik.setdefault(rdzen(czyste), czyste)
    segmenty = plan["segmenty"]
    domyslne = plan.get("zrodlo")

    def transkrypcja_przy(t):
        for s in segmenty:
            if s["od"] - 0.05 <= t <= s["do"] + 0.05:
                zr = os.path.basename(s.get("zrodlo", domyslne) or "").lower()
                lok = t - s.get("przesuniecie", 0)
                ws = slowa.get(zr)
                if not ws:
                    return None, None
                st, tx = min(ws, key=lambda w: abs(w[0] - lok))
                return st - lok, tx
        return None, None

    bledy, poprawki, pl_w_planie, pl_w_mowie = [], [], 0, 0
    for fraza in plan["frazy"]:
        for el in fraza:
            if not isinstance(el, list) or len(el) < 2:
                continue
            tekst, t = el[0], el[1]
            if ma_pl(tekst):
                pl_w_planie += 1
            dt, tx = transkrypcja_przy(t)
            if tx is None:
                continue                      # poza segmentami: generator i tak je pominie
            if ma_pl(tx):
                pl_w_mowie += 1
            if abs(dt) > TOL and not any(s.get("czasy_wyrownane") and s["od"] - 0.05 <= t <= s["do"] + 0.05
                                         for s in segmenty):
                # 1.12: segment z "czasy_wyrownane": true ma czasy napisów z wyrównania akustycznego
                # (percepcja/wyrownaj_slowa.py) — mapa mowy myli się tam o pół sekundy, więc jej nie wierzymy
                bledy.append(f"„{tekst}” @ {t:.2f} s: w nagraniu w tym miejscu nie ma słowa (najbliższe „{tx}” "
                             f"o {dt:+.2f} s) — napis w złym momencie, czas weź z transkrypcji")
                continue
            if ma_pl(tekst) or not ma_pl(tx) or re.search(r"\d", tekst):
                continue                      # liczby („5” za „piąta”) to celowy zapis nazwy
            koniec = re.search(r"[?!]+$", tekst)
            if rdzen(tekst) == rdzen(tx):
                nowy = re.sub(r"[^\wąćęłńóśźżĄĆĘŁŃÓŚŹŻ]", "", tx)
            elif rdzen(tekst) in slownik:
                nowy = slownik[rdzen(tekst)]
            else:
                bledy.append(f"„{tekst}” @ {t:.2f} s: bez polskich znaków (w nagraniu „{tx}”) — wpisz poprawnie po polsku")
                continue
            nowy = (nowy.upper() if tekst.isupper() else nowy) + (koniec.group(0) if koniec else "")
            poprawki.append(f"„{tekst}” → „{nowy}” @ {t:.2f} s")
            el[0] = nowy
            pl_w_planie += 1
    # 5. Napisy PEŁNE (6.11 wieczór, Mikołaj: „captions mają być pełne, a ty mi uciąłeś, jak mówię modele”):
    #    każde słowo, które słychać w filmie (w segmentach planu), musi mieć napis — także nazwy modeli,
    #    marek i liczby. Prośba „usuń napisy podpisujące X” dotyczy tekstu w GRAFICE, nigdy jego napisów.
    czasy = [el[1] for fr in plan["frazy"] for el in fr if isinstance(el, list) and len(el) >= 2]
    # 8.11 (KORZYSTANIE Z AI): Mikołaj może WPROST poprosić, żeby czegoś nie było w napisach („procenty tylko
    # na kafelku u góry, nie w captions”, „zwrot z inwestycji jako hasło, nie captions”). Takie miejsca plan
    # wpisuje w "bez_napisow": [[od, do, "cytat jego prośby"], …] (czas filmu, jak frazy) i tu są pomijane.
    wyjatki = [w for w in plan.get("bez_napisow", []) if isinstance(w, list) and len(w) >= 3 and str(w[2]).strip()]
    for w in plan.get("bez_napisow", []):
        if not (isinstance(w, list) and len(w) >= 3 and str(w[2]).strip()):
            bledy.append(f"bez_napisow {w}: każdy wpis to [od, do, \"cytat prośby Mikołaja\"] — bez cytatu się nie liczy")
    for s in segmenty:
        if s.get("czasy_wyrownane"):
            continue
        zr = os.path.basename(s.get("zrodlo", domyslne) or "").lower()
        prz = s.get("przesuniecie", 0)
        for st, tx in slowa.get(zr, []):
            t = st + prz
            if not (s["od"] - 0.03 <= t <= s["do"] - 0.08) or tx.rstrip().endswith("..."):
                continue
            if any(w[0] - 0.05 <= t <= w[1] + 0.05 for w in wyjatki):
                continue
            if not any(abs(c - t) < 0.15 for c in czasy):
                bledy.append(f"brak napisu dla słowa „{tx}” @ {t:.2f} s — napisy mają być pełne (każde słowo, "
                             f"które słychać, także nazwy modeli/marek i liczby). Jeśli Mikołaj WPROST prosił, żeby "
                             f"tego nie było w napisach, dodaj do plan.json \"bez_napisow\": [[od, do, \"cytat jego "
                             f"prośby\"]] (czas filmu)")
    if pl_w_mowie >= 5 and pl_w_planie == 0:
        bledy.insert(0, "cały plan napisów jest bez polskich znaków, a w nagraniu są — napisz frazy po polsku "
                        "(narzędziem Write/Edit, nie przez powłokę)")
    if poprawki and napraw:
        with open(plan_sc, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=1)
    print(("OK" if not bledy else f"BŁĘDY: {len(bledy)}")
          + (f" (poprawione polskie znaki: {len(poprawki)})" if poprawki and napraw else
             f" (do poprawy polskie znaki: {len(poprawki)}, uruchom z --napraw)" if poprawki else ""))
    for p in poprawki:
        print("  ✓ " + p if napraw else "  • " + p)
    for b in bledy:
        print("  ✗ " + b)
    return 1 if bledy else 0


if __name__ == "__main__":
    sys.exit(main())
