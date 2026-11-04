"""Automatyczne cięcie klipu zaraz po transkrypcji: zostaje ostatnie podejście.

Mikołaj nagrywa zdanie kilka razy z rzędu („Taki ze…”, „Taki ze mnie Polak.”, „Taki z niego Polak,
jak ze mnie Chińczyk.”, „Taki ze mnie Polak, jak ze mnie Chińczyk. Nikt…”) i zawsze bierze ostatnią
wersję. Wcześniejsze podejścia oznaczamy jako „Wytnij”, zanim cokolwiek zaznaczy (31.10: „jak
wgrywam klipy, od razu je tnij”). Oznaczenie da się zdjąć w transkrypcji jak każde inne.

Podejście = mowa od pauzy (≥ 0,25 s). Wcześniejsze podejście jest powtórzone, gdy któreś następne
podejście (do 25 s później) zaczyna się tym samym słowem, a jego początek ma co najmniej 60% słów
wcześniejszego w tej samej kolejności (przy zdaniu z min. 5 słów wystarczy 75% słów bez wymogu
pierwszego słowa). Do tego zająknięcia: to samo słowo dwa razy pod rząd.

Użycie testowe: python3 autociecie.py mapa.json   (wypisze, co zostaje, a co idzie do wycięcia)
"""
import json
import re
import sys
import unicodedata

PAUZA = 0.25        # s — przerwa, po której zaczyna się nowe podejście
ZASIEG = 25.0       # s — jak daleko szukać powtórki
PROG = 0.6          # część słów wcześniejszego podejścia, która musi się powtórzyć


def norm(t):
    t = unicodedata.normalize("NFKD", t.lower().replace("ł", "l")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", t)


def podobne(a, b):
    if a == b:
        return True
    if min(len(a), len(b)) < 4:
        return False
    # literówki transkrypcji („Chińczyk” / „Chinczyk”, odmiana): wspólny początek ≥ 75% krótszego słowa
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return n >= 0.75 * min(len(a), len(b))


def lcs(p, q):
    t = [[0] * (len(q) + 1) for _ in range(len(p) + 1)]
    for i in range(len(p)):
        for j in range(len(q)):
            t[i + 1][j + 1] = t[i][j] + 1 if podobne(p[i], q[j]) else max(t[i][j + 1], t[i + 1][j])
    return t[-1][-1]


def ciecia(slowa):
    """slowa: [{t, s, e}] całego klipu. Zwraca zakresy indeksów [(w0, w1)] do wycięcia (włącznie)."""
    n = len(slowa)
    if n < 2:
        return []
    tk = [norm(w["t"]) for w in slowa]
    starty = [0] + [i for i in range(1, n) if slowa[i]["s"] - slowa[i - 1]["e"] >= PAUZA]
    zakresy = []
    k = 0
    while k < len(starty):
        a = starty[k]
        trafienie = None
        for b in starty[k + 1:]:
            if slowa[b]["s"] - slowa[a]["s"] > ZASIEG:
                break
            p = [x for x in tk[a:min(b, a + 8)] if x]
            q = [x for x in tk[b:b + len(p) + 4] if x]
            if not p:
                continue
            zgodne = lcs(p, q) / len(p)
            # to samo pierwsze słowo i 60% słów, albo długie zdanie powtórzone prawie całe („i parę dni…” / „a parę dni…”)
            if (tk[a] and podobne(tk[a], tk[b]) and zgodne >= PROG) or (len(p) >= 5 and zgodne >= 0.75):
                trafienie = b
                break
        if trafienie is not None:
            zakresy.append((a, trafienie - 1))
            k = starty.index(trafienie)
        else:
            k += 1
    # zająknięcia: to samo słowo dwa razy pod rząd, blisko siebie
    for i in range(n - 1):
        if tk[i] and tk[i] == tk[i + 1] and slowa[i + 1]["s"] - slowa[i]["e"] < 0.6 \
                and not any(a <= i <= b for a, b in zakresy):
            zakresy.append((i, i))
    return sorted(zakresy)


# 4.11 (FOCUS): każde podejście było osobnym plikiem, więc ciecia() nic nie złapało i Claude wstawił do filmu
# wszystkie wersje po kolei. Mikołaj: „zawsze ostatni take jest tym prawidłowym”, niezależnie od kolejności
# klipów w filmie. Ostatni = nagrany najpóźniej (numer pliku z telefonu, IMG_3407 po IMG_3401).
ZASIEG_KLIPOW = 6     # tyle następnych nagrań sprawdzamy
PROG_KLIPU = 0.6      # część słów wcześniejszego klipu, która musi wrócić w późniejszym, w tej samej kolejności
POWTORZ = re.compile(r"\b(again|once again|one more time|jeszcze raz|od nowa|jeszcze jeden)\b", re.I)


def powtorzone_klipy(klipy):
    """klipy: [(id, slowa)] w kolejności NAGRANIA. Zwraca id klipów, które w całości są wcześniejszym
    podejściem (ich tekst wraca w którymś z kolejnych nagrań) albo samym „again, again” (nieudany start)."""
    wynik = []
    tk = [(kid, [norm(w["t"]) for w in sl if norm(w["t"])]) for kid, sl in klipy]
    for i, (kid, p) in enumerate(tk):
        if len(p) < 3:
            continue
        for _, q in tk[i + 1:i + 1 + ZASIEG_KLIPOW]:
            if not q:
                continue
            wspolne = lcs(p, q)
            zgodne = wspolne / len(p)
            # albo późniejsze nagranie składa się głównie ze słów wcześniejszego (inny pierwszy wyraz:
            # „Okay, so now let's proceed…” / „So now let's proceed…”, „Now I have…” / „No. Now I have…”)
            if (podobne(p[0], q[0]) and zgodne >= PROG_KLIPU) or (len(p) >= 5 and zgodne >= 0.7) \
                    or (zgodne >= PROG_KLIPU and wspolne / len(q) >= 0.7):
                wynik.append(kid)
                break
        else:
            tekst = " ".join(w["t"] for w in dict(klipy)[kid])
            if len(POWTORZ.findall(tekst)) >= 2:
                wynik.append(kid)
    return wynik


def slowa_z_mapy(mapa):
    return [{"t": s["tekst"], "s": s["start"], "e": s["koniec"]} for fr in mapa["fragmenty"] for s in fr["slowa"]]


if __name__ == "__main__":
    for sciezka in sys.argv[1:]:
        sl = slowa_z_mapy(json.load(open(sciezka, encoding="utf-8")))
        cz = ciecia(sl)
        wyc = {i for a, b in cz for i in range(a, b + 1)}
        print(f"== {sciezka.split('/')[-1]}: {len(cz)} cięć")
        print("  ✂ " + " | ".join(" ".join(w["t"] for w in sl[a:b + 1]) for a, b in cz))
        print("  ✓ " + " ".join(w["t"] for i, w in enumerate(sl) if i not in wyc))
