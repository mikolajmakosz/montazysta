"""Uszy montażu: co naprawdę słychać w nagraniu, co 10 ms (lokalnie, numpy + ffmpeg, koszt 0 zł).

  python3 dzwiek.py NAGRANIE [--slowa X.slowa.json] [--od S --do S] [--json wynik.json] [--tekst]

1.12.2026 (ZASADY GETAFE): wszystkie błędy cięć z ostatnich dni wzięły się z decyzji podjętych na czasach
słów z Whispera/Parakeeta, które mijają się z dźwiękiem o 50–300 ms: ucięte „w” w „więc”, strzęp „t” przed
„to nie grasz”, zjedzone „sz” w „grasz”, przeciągnięte „żeee”, „tygodniuuu”. Ten skrypt mierzy dźwięk:

  • pauzy: przedziały ciszy (≥ 80 ms) z oznaczeniem oddechu (szum w pauzie),
  • bezpieczne_ciecia: dla każdej pauzy ≥ 0,12 s „koniec_ujecia” (60 ms za ostatnim dźwiękiem słowa, żeby nie
    uciąć końcówki) i „poczatek_ujecia” (50 ms przed pierwszym dźwiękiem następnego słowa),
  • slowa (gdy podasz --slowa z transkrypcji): czasy Whispera dociągnięte do prawdziwego początku/końca dźwięku,
    z flagą „ciagla_mowa”, gdy między słowami nie ma ciszy (cięcie tam = ryzyko ucięcia głoski; podany jest
    najcichszy punkt między nimi), oraz głośność słowa (szczyt dB i dynamika względem całego nagrania),
  • przeciagniecia: samogłoska trzymana > 0,35 s („żeee”, „tygodniuuu”) — kandydaci do skrócenia albo innego
    podejścia,
  • glosnosc: krzywa energii głosu co 0,25 s (gdzie mówi z energią, a gdzie płasko).
"""
import argparse
import json
import subprocess
import sys

import numpy as np

SR = 16000
H = 160  # 10 ms


def wczytaj(sciezka, od=None, do=None):
    pol = ["ffmpeg", "-v", "error"]
    if od is not None:
        pol += ["-ss", f"{od:.3f}"]
    if do is not None:
        pol += ["-t", f"{do - (od or 0):.3f}"]
    pol += ["-i", sciezka, "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"]
    r = subprocess.run(pol, capture_output=True)
    if r.returncode:
        sys.exit(f"✗ ffmpeg nie odczytał dźwięku: {r.stderr.decode()[-300:]}")
    return np.frombuffer(r.stdout, dtype=np.int16).astype(np.float64)


def cechy(a):
    """dB, udział > 3 kHz (szumiące s/sz/ś/c/f), dźwięczność (autokorelacja 80–400 Hz) — co 10 ms."""
    n = len(a) // H
    ramki = a[:n * H].reshape(n, H)
    db = 20 * np.log10(np.sqrt((ramki ** 2).mean(axis=1)) + 1)
    widmo = np.abs(np.fft.rfft(ramki * np.hanning(H), axis=1))
    f = np.fft.rfftfreq(H, 1 / SR)
    hf = widmo[:, f > 3000].sum(axis=1) / (widmo.sum(axis=1) + 1e-9)
    X = np.fft.rfft(ramki - ramki.mean(axis=1, keepdims=True), n=2 * H, axis=1)
    ac = np.fft.irfft(np.abs(X) ** 2, axis=1)[:, :H]
    dzw = ac[:, 40:min(200, H)].max(axis=1) / (ac[:, 0] + 1e-9)
    return db, hf, np.clip(dzw, 0, 1)


def przedzialy(maska, min_ramek=1):
    wynik, i = [], 0
    while i < len(maska):
        if maska[i]:
            j = i
            while j < len(maska) and maska[j]:
                j += 1
            if j - i >= min_ramek:
                wynik.append((i, j))
            i = j
        else:
            i += 1
    return wynik


def analiza(sciezka, slowa_plik=None, od=None, do=None):
    a = wczytaj(sciezka, od, do)
    t0 = od or 0.0
    db, hf, dzw = cechy(a)
    tlo = float(np.percentile(db, 10))
    mowa_poziom = float(np.percentile(db[db > tlo + 15], 75)) if (db > tlo + 15).any() else tlo + 30
    prog = max(tlo + 10, mowa_poziom - 32)
    mowa = db >= prog
    # zawias: 30 ms dziury w mowie to jeszcze mowa (zwarcie przed „t”, „k”)
    for i, j in przedzialy(~mowa):
        if j - i <= 3 and i > 0 and j < len(mowa):
            mowa[i:j] = True
    T = lambda k: round(t0 + k * 0.01, 3)

    pauzy, ciecia = [], []
    for i, j in przedzialy(~mowa, 8):
        if i == 0 or j == len(mowa):
            continue
        dl = (j - i) * 0.01
        odd = bool(((db[i:j] > tlo + 6) & (hf[i:j] > 0.35)).sum() >= 8)   # szum w pauzie = oddech
        pauzy.append({"od": T(i), "do": T(j), "dl": round(dl, 2), "oddech": odd})
        if dl >= 0.12:
            ciecia.append({"koniec_ujecia": T(min(i + 6, j - 1)), "poczatek_ujecia": T(max(j - 5, i + 1)),
                           "pauza_s": round(dl, 2)})

    przec = []
    for i, j in przedzialy((dzw > 0.55) & (hf < 0.3) & (db >= mowa_poziom - 10), 35):
        przec.append({"od": T(i), "do": T(j), "dl": round((j - i) * 0.01, 2)})

    wynik = {"plik": sciezka, "od": t0, "dl_s": round(len(db) * 0.01, 2), "tlo_db": round(tlo, 1),
             "mowa_db": round(mowa_poziom, 1), "prog_mowy_db": round(prog, 1),
             "pauzy": pauzy, "bezpieczne_ciecia": ciecia, "przeciagniecia": przec,
             "glosnosc": [round(float(db[k:k + 25].max()), 1) for k in range(0, len(db), 25)]}

    if slowa_plik:
        slowa = json.load(open(slowa_plik))
        slowa = slowa["slowa"] if isinstance(slowa, dict) else slowa
        szczyty = []
        poprawione = []
        for w in slowa:
            s, e = w["start"] - t0, w.get("koniec", w.get("end")) - t0
            if e < 0 or s > len(db) * 0.01:
                continue
            ks, ke = int(round(s / 0.01)), int(round(e / 0.01))
            # początek: najbliższe wejście z ciszy w mowę w ±150 ms; koniec: najbliższe zejście w ciszę
            okno = range(max(1, ks - 15), min(len(mowa), ks + 16))
            wej = [k for k in okno if mowa[k] and not mowa[k - 1]]
            ks2 = min(wej, key=lambda k: abs(k - ks)) if wej else ks
            okno = range(max(1, ke - 15), min(len(mowa), ke + 16))
            zej = [k for k in okno if not mowa[k] and mowa[k - 1]]
            ke2 = min(zej, key=lambda k: abs(k - ke)) if zej else ke
            if ke2 <= ks2:
                ks2, ke2 = ks, max(ke, ks + 1)
            ks2, ke2 = min(max(ks2, 0), len(db) - 1), min(max(ke2, 1), len(db))
            szczyt = float(db[ks2:ke2].max()) if ke2 > ks2 else float(db[ks2])
            szczyty.append(szczyt)
            # pauza w środku słowa wg Whispera = jego czasy mijają się z dźwiękiem (np. przy przeciągniętej
            # samogłosce); takich czasów nie używaj do cięcia, tylko wyrównania (wyrownaj_slowa.py)
            niepewne = any(p["od"] > T(ks2) + 0.03 and p["do"] < T(ke2) - 0.03 for p in pauzy) or \
                any(T(ks2) < p["od"] < T(ke2) - 0.05 and p["dl"] >= 0.15 for p in pauzy)
            poprawione.append({"tekst": w.get("tekst", w.get("word", "")), "start": T(ks2), "koniec": T(ke2),
                               "whisper": [round(w["start"], 3), round(w.get("koniec", w.get("end")), 3)],
                               "szczyt_db": round(szczyt, 1), **({"niepewne": True} if niepewne else {})})
        med = float(np.median(szczyty)) if szczyty else 0
        for k, w in enumerate(poprawione):
            w["dynamika_db"] = round(w["szczyt_db"] - med, 1)
            if k + 1 < len(poprawione):
                nast = poprawione[k + 1]
                a1, b1 = int((w["koniec"] - t0) / 0.01), int((nast["start"] - t0) / 0.01)
                if b1 <= a1 + 2 or mowa[max(0, a1):max(a1 + 1, b1)].all():
                    w["ciagla_mowa"] = True
                    lo, hi = int((w["start"] - t0) / 0.01), int((nast["koniec"] - t0) / 0.01)
                    srodek = int(((w["koniec"] + nast["start"]) / 2 - t0) / 0.01)
                    lo, hi = max(lo, srodek - 8), min(hi, srodek + 8)
                    if hi > lo:
                        w["najcichszy_punkt"] = T(lo + int(np.argmin(db[lo:hi])))
        wynik["slowa"] = poprawione
    return wynik


def tekst(w):
    out = [f"{w['plik']}: {w['dl_s']} s, tło {w['tlo_db']} dB, mowa {w['mowa_db']} dB"]
    out.append(f"Pauzy ({len(w['pauzy'])}): " + ", ".join(
        f"{p['od']:.2f}–{p['do']:.2f}{' oddech' if p['oddech'] else ''}" for p in w["pauzy"]))
    if w["przeciagniecia"]:
        out.append("Przeciągnięte samogłoski: " + ", ".join(f"{p['od']:.2f}–{p['do']:.2f} ({p['dl']} s)"
                                                           for p in w["przeciagniecia"]))
    if "slowa" in w:
        out.append("Słowa (granice dociągnięte do dźwięku; ~ = brak ciszy do następnego słowa; ? = czasy Whispera "
                   "kłócą się z dźwiękiem):")
        out.append(" ".join(f"{s['tekst']}[{s['start']:.2f}-{s['koniec']:.2f}]{'~' if s.get('ciagla_mowa') else ''}"
                            f"{'?' if s.get('niepewne') else ''}"
                            for s in w["slowa"]))
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="Uszy montażu: pauzy, oddechy, bezpieczne cięcia, granice słów")
    ap.add_argument("plik")
    ap.add_argument("--slowa", help="transkrypcja *.slowa.json (czasy słów do dociągnięcia)")
    ap.add_argument("--od", type=float)
    ap.add_argument("--do", type=float)
    ap.add_argument("--json", help="zapisz wynik do pliku")
    ap.add_argument("--tekst", action="store_true", help="wypisz czytelne podsumowanie zamiast JSON-a")
    a = ap.parse_args()
    w = analiza(a.plik, a.slowa, a.od, a.do)
    if a.json:
        json.dump(w, open(a.json, "w"), ensure_ascii=False, indent=1)
    print(tekst(w) if a.tekst else json.dumps(w, ensure_ascii=False))


if __name__ == "__main__":
    main()
