"""Rozsuwa ściśnięte czasy słów w plan.json (Parakeet daje kilka słów co 0,05 s) według dźwięku:
koniec paczki = pierwsza pauza w nagraniu, słowa rozłożone wg liczby sylab. Wypisuje zmiany; --zapisz zapisuje."""
import json, sys, os, re, subprocess, struct, math
plan_sc, zapisz = sys.argv[1], "--zapisz" in sys.argv
proj = os.path.dirname(plan_sc)
p = json.load(open(plan_sc, encoding="utf-8"))
SR = 16000
cache = {}
def audio(zr):
    if zr not in cache:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", zr, "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                             capture_output=True).stdout
        cache[zr] = struct.unpack("<%dh" % (len(raw) // 2), raw)
    return cache[zr]
def rms(d, a, b):
    s = d[max(int(a * SR), 0):int(b * SR)]
    return math.sqrt(sum(x * x for x in s) / max(len(s), 1))
sylaby = lambda w: max(len(re.findall(r"[aeiouyąęó]+", w.lower())), 1)

slowa = [w for fr in p["frazy"] for w in fr if isinstance(w, list)]
def segment(t):
    return next((s for s in p["segmenty"] if s["od"] - 0.1 <= t <= s["do"] + 0.1), None)
i, zmiany = 0, []
while i < len(slowa):
    j = i
    while j + 1 < len(slowa) and slowa[j + 1][1] - slowa[j][1] < 0.1 and segment(slowa[j + 1][1]) is segment(slowa[i][1]):
        j += 1
    if j > i:
        s = segment(slowa[i][1])
        zr = os.path.normpath(os.path.join(proj, s.get("zrodlo", p["zrodlo"])))
        pr = s.get("przesuniecie", 0)
        d = audio(zr)
        t0 = slowa[i][1]
        granica = min(slowa[j + 1][1] if j + 1 < len(slowa) else s["do"], s["do"])
        # próg mowy z tego segmentu
        env = [rms(d, (s["od"] - pr) + k / 100, (s["od"] - pr) + k / 100 + 0.02) for k in range(int((s["do"] - s["od"]) * 100))]
        prog = sorted(env)[int(len(env) * 0.9)] * 0.18 if env else 0
        # koniec paczki: pierwsza cisza ≥ 0,12 s po starcie (min. 0,1 s na sylabę pierwszego słowa)
        koniec, cisza, t = granica, 0, t0 + 0.08 * sylaby(slowa[i][0])
        while t < granica:
            if rms(d, t - pr, t - pr + 0.02) < prog:
                cisza += 0.01
                if cisza >= 0.12:
                    koniec = t - cisza + 0.01
                    break
            else:
                cisza = 0
            t += 0.01
        syl = [sylaby(w[0]) for w in slowa[i:j + 1]]
        razem, acc = sum(syl), 0
        for k, w in enumerate(slowa[i:j + 1]):
            nowy = round(t0 + (koniec - t0) * acc / razem, 2)
            if abs(nowy - w[1]) > 0.005:
                zmiany.append((w[0], w[1], nowy))
                w[1] = nowy
            acc += syl[k]
    i = j + 1
for z in zmiany:
    print(f"{z[0]:14s} {z[1]:7.2f} → {z[2]:7.2f}")
if zapisz:
    json.dump(p, open(plan_sc, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("zapisane")
