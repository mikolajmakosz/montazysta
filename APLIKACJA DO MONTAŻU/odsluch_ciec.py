"""Odsłuch cięć: słucha gotowego podglądu i nagrań źródłowych tak, jak Mikołaj słucha filmu.

  python3 odsluch_ciec.py <folder projektu> [--bez-whispera]  → raport, kod 1 gdy są problemy
  (raport ląduje też w MONTAZ_HF/out/odsluch.txt)

1.12.2026, ZASADY GETAFE. Mikołaj po raz kolejny: „przed »więc« jest taki lekki, dziwny dźwięk”, „»że« jest
takie ucięte, ciche, prawie go nie słychać”, „Nie wiem, dlaczego tyle razy muszę cię prosić. Znajdź jakiś sposób,
żebyś po prostu lepiej słuchał”. Transkrypcja Whispera tego nie łapie: słowa są „poprawne”, a brzmią źle.
Ten skrypt sprawdza każde cięcie liczbami:

  1. UCIĘTA GŁOSKA: w nagraniu źródłowym tuż za granicą ujęcia nadal brzmi głoska (cięcie w środku dźwięku).
     Jeśli w filmie zostaje z niej strzęp krótszy niż 60 ms, to słychać „dziwny krótki dźwięk” albo
     połknięty początek/koniec słowa (np. „ięc” zamiast „więc”).
  2. PRZERWA: cisza na cięciu dłuższa niż 0,22 s, a w środku ujęcia dłuższa niż 0,40 s.
  3. UCIĘTA / CICHA SAMOGŁOSKA przy cięciu: dźwięczny kawałek krótszy niż 60 ms albo o ≥ 10 dB cichszy od sąsiednich
     (tak brzmiało ucięte, ciche „że”).
  4. ODSZUMIANIE ZJADŁO MOWĘ: w ujęciu surowe nagranie ma mowę (> 65 dB), a odszumione jest o > 25 dB ciszej.
  3b. SYK PRZED/PO SŁOWIE: ujęcie zaczyna się (kończy) sykiem s/c/oddechu, którego nie ma w słowie (np. „c więc”).
  4b. DŹWIĘK SPOZA TEKSTU: tekst napisów wyrównany akustycznie (percepcja/wyrownaj_slowa.py, model MMS) do
     podglądu; mowa, której nie pokrywa żadne słowo („eee”, strzęp, oddech, przeciągnięcie) = problem.
  5. Tekst podglądu z zaznaczonymi cięciami (│), żeby przeczytać każde zdanie przez cięcie.
"""
import hashlib
import json
import os
import subprocess
import sys

import numpy as np

SR = 16000
H = 160  # 10 ms
TRANSKRYPCJA = os.path.expanduser("~/.claude/skills/transkrypcja/scripts/transkrybuj.py")
WYROWNAJ_PY = os.path.expanduser("~/.cache/montazysta-percepcja/venv/bin/python")
WYROWNAJ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "INSTRUCTIONS", "scripts",
                        "percepcja", "wyrownaj_slowa.py")


def audio(sciezka, od=None, dl=None, strumien=True):
    pol = ["ffmpeg", "-v", "error"]
    if od is not None:
        pol += ["-ss", f"{max(od, 0):.3f}"]
    if dl is not None:
        pol += ["-t", f"{dl:.3f}"]
    pol += ["-i", sciezka] + (["-map", "0:a:0"] if strumien else []) + ["-ac", "1", "-ar", str(SR), "-f", "s16le", "-"]
    r = subprocess.run(pol, capture_output=True)
    return np.frombuffer(r.stdout, dtype=np.int16).astype(float)


def ramki(a):
    """dB, udział wysokich częstotliwości (szum: s, sz, f, w bezdźwięczne), co 10 ms."""
    n = len(a) // H
    db, hf = np.zeros(n), np.zeros(n)
    f = np.fft.rfftfreq(H, 1 / SR)
    okno = np.hanning(H)
    for i in range(n):
        x = a[i * H:(i + 1) * H]
        db[i] = 20 * np.log10(np.sqrt((x ** 2).mean()) + 1)
        sp = np.abs(np.fft.rfft(x * okno))
        hf[i] = sp[f > 3000].sum() / (sp.sum() + 1e-9)
    return db, hf


def segmenty_planu(hf_dir, plan):
    segs, t = [], 0.0
    for i, s in enumerate(plan["segmenty"]):
        zr = os.path.normpath(os.path.join(hf_dir, s.get("zrodlo", plan.get("zrodlo"))))
        dl = s["do"] - s["od"]
        segs.append({"nr": i + 1, "zrodlo": zr, "src_od": s["od"] - s.get("przesuniecie", 0),
                     "src_do": s["do"] - s.get("przesuniecie", 0), "t0": t, "t1": t + dl,
                     "odsz": s.get("odszumianie", True)})
        t += dl
    return segs


def mmss(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def ucieta_glosna(seg, poziom_mowy, koniec):
    """Czy cięcie wypada w środku dźwięku? Patrzy 0,3 s w nagraniu źródłowym za granicą ujęcia."""
    granica = seg["src_do"] if koniec else seg["src_od"]
    od = granica - 0.30
    a = audio(seg["zrodlo"], od, 0.60)
    if len(a) < SR * 0.5:
        return None
    db, hf = ramki(a)
    g = int(round((granica - max(od, 0)) / 0.01))
    prog = poziom_mowy - 22
    if koniec:
        poza = db[g:g + 3]            # 30 ms za końcem ujęcia (wycięte)
        w_srodku = db[max(0, g - 3):g]
    else:
        poza = db[max(0, g - 3):g]    # 30 ms przed początkiem ujęcia (wycięte)
        w_srodku = db[g:g + 3]
    if len(poza) == 0 or poza.mean() < prog or w_srodku.mean() < prog:
        return None
    # ile z tej głoski zostało w filmie: od granicy w głąb ujęcia, dopóki trwa ten sam typ dźwięku
    szum = hf[g - 1 if koniec else g] > 0.5
    kier = -1 if koniec else 1
    i, zostalo = (g - 1 if koniec else g), 0
    while 0 <= i < len(db) and db[i] >= prog and (hf[i] > 0.5) == szum and zostalo < 40:
        zostalo += 1
        i += kier
    i, wyciete = (g if koniec else g - 1), 0
    while 0 <= i < len(db) and db[i] >= prog and (hf[i] > 0.5) == szum and wyciete < 40:
        wyciete += 1
        i -= kier
    return {"szum": szum, "zostalo": zostalo * 10, "wyciete": wyciete * 10, "db": float(poza.mean())}


def main():
    folder = sys.argv[1]
    bez_whispera = "--bez-whispera" in sys.argv
    hf_dir = os.path.join(folder, "MONTAZ_HF")
    plan = json.load(open(os.path.join(hf_dir, "plan.json")))
    podglad = os.path.join(hf_dir, "out", "podglad.mp4")
    segs = segmenty_planu(hf_dir, plan)
    film = audio(podglad, strumien=False)
    db, hfr = ramki(film)
    mowa = db[db > np.percentile(db, 40)]
    poziom = float(np.percentile(mowa, 70)) if len(mowa) else 70.0
    cisza = poziom - 22
    problemy, uwagi = [], []

    # 1. ucięte głoski na granicach ujęć
    def ciaglosc(a, b):
        return a["zrodlo"] == b["zrodlo"] and abs(a["src_do"] - b["src_od"]) < 0.015

    for k, s in enumerate(segs):
        for koniec in (False, True):
            if (not koniec and k == 0) or (koniec and k == len(segs) - 1):
                continue
            if (koniec and ciaglosc(s, segs[k + 1])) or (not koniec and ciaglosc(segs[k - 1], s)):
                continue
            u = ucieta_glosna(s, poziom, koniec)
            if not u:
                continue
            t = s["t1"] if koniec else s["t0"]
            gdzie = "koniec" if koniec else "początek"
            rodzaj = "głoski szumiącej (s/sz/ś/f/w/c)" if u["szum"] else "głoski dźwięcznej"
            opis = (f"[{mmss(t)}] ujęcie {s['nr']} ({gdzie}): cięcie w środku {rodzaj} — w filmie zostaje "
                    f"{u['zostalo']} ms, wycięte {u['wyciete']} ms")
            if u["zostalo"] < 60 and u["wyciete"] >= 20:
                problemy.append("UCIĘTA GŁOSKA " + opis + " → strzęp brzmi jak dziwny dźwięk albo połknięta głoska: "
                                + ("przesuń granicę tak, żeby głoska była cała albo w ogóle jej nie było"))
            elif u["szum"] and u["wyciete"] >= 30:
                problemy.append("UCIĘTA GŁOSKA " + opis + " → urwany szum; dociągnij granicę do ciszy")
            else:
                uwagi.append("cięcie w ciągłej mowie " + opis + " (przesłuchaj sklejenie)")

    # 2. przerwy (na cięciach i w środku ujęć)
    glos = db >= cisza
    i = 0
    while i < len(glos):
        if not glos[i]:
            j = i
            while j < len(glos) and not glos[j]:
                j += 1
            a, b = i * 0.01, j * 0.01
            if 0.2 < a and b < len(glos) * 0.01 - 0.2:
                na_cieciu = any(a - 0.05 <= s["t0"] <= b + 0.05 for s in segs[1:])
                limit = 0.22 if na_cieciu else 0.40
                if b - a > limit:
                    problemy.append(f"PRZERWA [{mmss(a)}–{mmss(b)}] {b - a:.2f} s ciszy"
                                    + (" na cięciu" if na_cieciu else " w środku ujęcia") + " → skróć")
            i = j
        else:
            i += 1

    # 3. ucięta/cicha samogłoska przy cięciu (z samego dźwięku podglądu, bez czasów Whispera):
    # dźwięczny kawałek mowy, który dotyka cięcia, krótszy niż 100 ms albo o ≥ 10 dB cichszy od sąsiednich
    dzw = (db >= poziom - 18) & (hfr < 0.4)
    runy, i = [], 0
    while i < len(dzw):
        if dzw[i]:
            j = i
            while j < len(dzw) and (dzw[j] or (j + 2 < len(dzw) and dzw[j:j + 2].any())):
                j += 1
            runy.append((i * 0.01, j * 0.01, float(db[i:j].max())))
            i = j
        else:
            i += 1
    ciecia_t = [s["t0"] for k, s in enumerate(segs) if k and not ciaglosc(segs[k - 1], s)]
    for i_c, c in enumerate(ciecia_t):
        # generator zaokrągla ujęcia do klatek, więc cięcie w podglądzie bywa przesunięte o kilkadziesiąt ms:
        # prawdziwe miejsce to dołek po wyciszeniach (12 ms) najbliżej przewidzianego czasu
        k0 = int(round(c / 0.01))
        okno = db[max(0, k0 - 6):k0 + 7]
        if len(okno):
            k = max(0, k0 - 6) + int(np.argmin(okno))
            ciecia_t[i_c] = c = k * 0.01
            # urwany = 30 ms przed dołkiem jeszcze pełny głos i 10 ms przed nim nadal głośno (słowo nie wygasło)
            if k >= 3 and db[k - 3] >= poziom - 12 and db[k - 1] >= poziom - 25 and db[k] < poziom - 40:
                problemy.append(f"URWANY DŹWIĘK [{mmss(c)}] głos {db[k - 3]:.0f} dB urywa się do ciszy w 10 ms → brzmi "
                                "jak ucięte słowo; tnij tam, gdzie słowo samo wygasa (albo \"wygas_s\": 0.04–0.06)")
        for a, b, szczyt in runy:
            przed = c - 0.02 <= b <= c + 0.015      # samogłoska urywa się na cięciu
            po = c - 0.015 <= a <= c + 0.02         # samogłoska startuje od razu na cięciu (ucięty początek)
            if not (przed or po):
                continue
            sas = [r[2] for r in runy if r[:2] != (a, b) and abs((r[0] + r[1]) / 2 - c) < 1.0]
            if b - a < 0.06:
                problemy.append(f"UCIĘTA SAMOGŁOSKA [{mmss(a)}] {'przed' if przed else 'po'} cięciu trwa tylko "
                                f"{(b - a) * 1000:.0f} ms → brzmi jak ucięte, ciche słowo; weź całą sylabę albo całe "
                                "słowo z innego podejścia")
            elif sas and szczyt < float(np.median(sas)) - 10:
                problemy.append(f"CICHA SAMOGŁOSKA [{mmss(a)}] przy cięciu: {float(np.median(sas)) - szczyt:.0f} dB "
                                "ciszej niż sąsiednie → słychać jak ucięte")

    # 3b. syk na cięciu (1.12: „przed »więc« pojawia się takie C”): ujęcie zaczyna się syczącym dźwiękiem
    # (s/c/oddech, środek widma > 3,5 kHz), a pierwsze słowo napisu po cięciu nie zaczyna się od głoski szumiącej
    # — albo kończy się sykiem, którego nie ma w ostatnim słowie przed cięciem.
    SZUM_POCZ = ("s", "ś", "z", "ż", "ź", "c", "ć", "f", "h", "ch", "t", "k", "p")
    SZUM_KON = ("s", "ś", "z", "ż", "ź", "c", "ć", "f", "h", "ch", "t", "k", "p", "w", "ł")
    napisy = sorted(((w[1], w[0]) for fr in plan.get("frazy", []) for w in fr if isinstance(w, list) and len(w) >= 2))
    f_ax = np.fft.rfftfreq(H, 1 / SR)
    okno_h = np.hanning(H)

    def syk(k):
        x = film[k * H:(k + 1) * H]
        if len(x) < H:
            return False
        sp = np.abs(np.fft.rfft(x * okno_h))
        return db[k] >= poziom - 36 and (sp * f_ax).sum() / (sp.sum() + 1e-9) > 3500

    for k_s, s in enumerate(segs):
        if k_s == 0 or ciaglosc(segs[k_s - 1], s):
            continue
        plan_seg = plan["segmenty"][s["nr"] - 1]
        pierwsze = [tx for tt, tx in napisy if plan_seg["od"] - 0.05 <= tt <= plan_seg["do"]]
        p_slowo = (pierwsze[0] if pierwsze else "").lower().strip("„”\"'.,?!")
        k = int(round(s["t0"] / 0.01))
        start = next((k + j for j in range(-2, 5) if syk(k + j)), None)   # syk zaczyna się do 40 ms po cięciu
        dl = 0
        while start is not None and dl < 30 and syk(start + dl):
            dl += 1
        if dl >= 4 and p_slowo and not p_slowo.startswith(SZUM_POCZ):
            problemy.append(f"SYK PRZED SŁOWEM [{mmss(s['t0'])}] ujęcie {s['nr']} zaczyna się {dl * 10} ms syczącego "
                            f"dźwięku (s/c/oddech), a pierwsze słowo to „{p_slowo}” → brzmi jak „c {p_slowo}”; "
                            "przesuń początek ujęcia za syk, na pierwszą dźwięczną klatkę słowa")
        poprz = plan["segmenty"][s["nr"] - 2]
        ostatnie = [tx for tt, tx in napisy if poprz["od"] - 0.05 <= tt <= poprz["do"]]
        o_slowo = (ostatnie[-1] if ostatnie else "").lower().strip("„”\"'.,?!")
        koniec = next((k - j for j in range(1, 6) if syk(k - j)), None)
        dl = 0
        while koniec is not None and dl < 30 and syk(koniec - dl):
            dl += 1
        if dl >= 6 and o_slowo and not o_slowo.endswith(SZUM_KON):
            problemy.append(f"SYK PO SŁOWIE [{mmss(s['t0'])}] ujęcie {s['nr'] - 1} kończy się {dl * 10} ms syczącego "
                            f"dźwięku po „{o_slowo}” → skróć koniec ujęcia do wygaśnięcia słowa")

    # 4. odszumianie zjadło mowę
    if plan.get("odszumianie"):
        bufor = os.path.join(hf_dir, ".bufor_wideo")
        for s in segs:
            if not s["odsz"]:
                continue
            klucz = hashlib.sha1(json.dumps([s["zrodlo"], os.path.getmtime(s["zrodlo"]), "df056-pf"]).encode()).hexdigest()[:16]
            odsz = os.path.join(bufor, f"odsz_{klucz}.wav")
            if not os.path.exists(odsz):
                continue
            dl = s["src_do"] - s["src_od"]
            A, _ = ramki(audio(s["zrodlo"], s["src_od"], dl))
            B, _ = ramki(audio(odsz, s["src_od"], dl, strumien=False))
            n = min(len(A), len(B))
            zle = [k for k in range(n) if A[k] > 65 and B[k] < A[k] - 25]
            if len(zle) >= 3:
                problemy.append(f"ODSZUMIANIE ZJADŁO MOWĘ [{mmss(s['t0'] + zle[0] * 0.01)}] ujęcie {s['nr']}: "
                                f"{len(zle) * 10} ms mowy ściszone o >25 dB → w planie \"odszumianie\": false")

    # 4b. dźwięki spoza tekstu: tekst napisów wyrównany akustycznie (MMS) do podglądu; mowa, której nie pokrywa
    # żadne słowo = „eee”, przeciągnięcie, strzęp głoski, oddech przed słowem (1.12: „że… eee możesz”)
    if os.path.exists(WYROWNAJ_PY) and os.path.exists(WYROWNAJ):
        slowa_napisow = [w[0] for fr in plan.get("frazy", []) for w in fr if isinstance(w, list) and w]
        if slowa_napisow:
            wyj = os.path.join(hf_dir, "out", "odsluch_wyrownanie.json")
            subprocess.run([WYROWNAJ_PY, WYROWNAJ, podglad, "--napis", " ".join(slowa_napisow), "--sprawdz",
                            "--json", wyj], capture_output=True, text=True)
            if os.path.exists(wyj) and os.path.getmtime(wyj) >= os.path.getmtime(podglad):
                wyr = json.load(open(wyj))
                # 1.12 („między »tygodniu« a »więc« jakiś dziwny dźwięk”): ujęcie zaczynało się od 120 ms samogłoski
                # wahania przed „więc” — za krótkiej na DŹWIĘK SPOZA TEKSTU. Początki słów z wyrównania są pewne,
                # więc: mowa rusza na cięciu, a pierwsze słowo dopiero > 90 ms później = coś przed słowem.
                for c in ciecia_t:
                    k = int(round(c / 0.01))
                    start = next((j for j in range(k, min(k + 30, len(db))) if db[j] >= poziom - 20), None)
                    slowo = next((w for w in wyr.get("slowa", []) if w["start"] >= c - 0.03), None)
                    if start is not None and slowo and slowo["start"] - start * 0.01 > 0.09 \
                            and slowo["start"] - c < 0.6:
                        problemy.append(f"DŹWIĘK PRZED SŁOWEM [{mmss(c)}] mowa rusza na cięciu, a „{slowo['tekst']}” "
                                        f"zaczyna się {(slowo['start'] - start * 0.01) * 1000:.0f} ms później → na początku "
                                        "ujęcia jest strzęp innego słowa / wahanie; zacznij ujęcie na pierwszej głosce słowa")
                for z in wyr.get("poza_tekstem", []):
                    problemy.append(f"DŹWIĘK SPOZA TEKSTU [{mmss(z['od'])}–{mmss(z['do'])}] "
                                    + ("szum (oddech / strzęp głoski)" if z["szum"] else "dźwięczny („eee” / przeciągnięta samogłoska)")
                                    + " — nie należy do żadnego słowa napisów → wytnij go albo weź słowo z innego podejścia")

    # 5. Whisper na podglądzie: tekst z zaznaczonymi cięciami
    tekst = ""
    if not bez_whispera and os.path.exists(TRANSKRYPCJA):
        kat = os.path.join(hf_dir, "out", "odsluch")
        os.makedirs(kat, exist_ok=True)
        subprocess.run([sys.executable, TRANSKRYPCJA, "--lokalnie", "--model-lokalny", "medium", "--katalog", kat,
                        podglad], capture_output=True)
        plik = os.path.join(kat, "podglad.slowa.json")
        if os.path.exists(plik):
            slowa = json.load(open(plik))["slowa"]
            ciecia = ciecia_t
            czesci, c = [], 0
            for w in slowa:
                while c < len(ciecia) and ciecia[c] <= w["start"] + 0.02:
                    czesci.append("│")
                    c += 1
                czesci.append(w["tekst"])
            tekst = " ".join(czesci)

    raport = [f"Odsłuch cięć: {os.path.basename(folder.rstrip('/'))} ({len(segs)} ujęć, poziom mowy {poziom:.0f} dB)"]
    raport += ["PROBLEMY:"] + [" - " + p for p in problemy] if problemy else ["Problemów nie znalazłem."]
    if uwagi:
        raport += ["Do przesłuchania:"] + [" - " + u for u in uwagi]
    if tekst:
        raport += ["Tekst podglądu (│ = cięcie):", tekst]
    wynik = "\n".join(raport)
    print(wynik)
    with open(os.path.join(hf_dir, "out", "odsluch.txt"), "w") as f:
        f.write(wynik + "\n")
    sys.exit(1 if problemy else 0)


if __name__ == "__main__":
    main()
