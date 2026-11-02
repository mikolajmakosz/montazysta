"""Porównanie WYGLĄDU wzoru i renderu — to, czego średnia jasność nie widzi (31.10: TV i gazeta
„tania podróbka”, choć jasność się zgadzała).

  python3 wyglad.py --wzor wzor/wzor.mp4 --render _test/render.mp4 --dlugosc 1.0 --cel _test

W <cel>/:
  duze/para_N.jpg        wzór | render w pełnej wielkości (720×1280 każde) w 5 chwilach efektu
  duze/zblizenie_N.jpg   to samo, środek kadru powiększony 2× (litery, faktura, krawędzie)
  wyglad.txt             cechy wyglądu wzór vs render i werdykt przy każdej:
    ostrość w 5 pasach od góry do dołu (głębia ostrości: rozmyta góra/dół, ostry środek)
    gęstość krawędzi (ile „rysunku”: drobny tekst daje dużo, duże litery mało)
    wielkość szczegółu (typowa wysokość ciemnych kształtów, np. liter, w px kadru 1080)
    kontrast, nasycenie, kolor średni (Lab), udział cieni i świateł, winieta (brzeg/środek), ziarno
Treść testowa (zdjęcia, słowa) różni się od wzoru, więc patrz na cechy STYLU, nie treści.
"""
import argparse
import os
import shutil
import subprocess

import cv2
import numpy as np

ZAPAS = 0.3
CHWILE = (0.04, 0.25, 0.5, 0.75, 0.96)


def klatka(wideo, t):
    cap = cv2.VideoCapture(wideo)
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, f = cap.read()
    if not ok:
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(n - 2, 0))
        ok, f = cap.read()
    return cv2.resize(f, (720, 1280), interpolation=cv2.INTER_AREA) if ok else None


def cechy(f):
    g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
    h, w = g.shape
    lap = cv2.Laplacian(g, cv2.CV_64F)
    pasy = [float(lap[int(i * h / 5):int((i + 1) * h / 5)].var()) for i in range(5)]
    kraw = cv2.Canny(g, 60, 160)
    # wielkość szczegółu: wysokość ciemnych kształtów (litery, kontury) po progu adaptacyjnym
    bin_ = cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 51, 15)
    n, _, st, _ = cv2.connectedComponentsWithStats(bin_)
    wys = [s[3] for s in st[1:] if 40 < s[4] < h * w * 0.02 and s[3] > 4]
    lab = cv2.cvtColor(f, cv2.COLOR_BGR2LAB).reshape(-1, 3).mean(0)
    hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)
    brzeg = np.concatenate([g[:h // 10].ravel(), g[-h // 10:].ravel(), g[:, :w // 10].ravel(), g[:, -w // 10:].ravel()])
    srodek = g[h * 3 // 10:h * 7 // 10, w * 3 // 10:w * 7 // 10]
    szum = g.astype(float) - cv2.GaussianBlur(g, (0, 0), 1.2).astype(float)
    return {"ostrosc": pasy, "krawedzie": float((kraw > 0).mean() * 100),
            "szczegol": float(np.median(wys) * 1920 / h) if wys else 0.0,
            "kontrast": float(g.std()), "nasycenie": float(hsv[..., 1].mean()),
            "L": float(lab[0] * 100 / 255), "a": float(lab[1] - 128), "b": float(lab[2] - 128),
            "cienie": float((g < 40).mean() * 100), "swiatla": float((g > 220).mean() * 100),
            "winieta": float(brzeg.mean() / max(srodek.mean(), 1)), "ziarno": float(szum.std())}


def werdykt(nazwa, w, r):
    """(tekst, ok). Progi luźne, bo treść testowa jest inna — łapią różnicę charakteru, nie detalu."""
    if nazwa == "ostrosc":
        nw, nr = np.array(w) / (max(w) or 1), np.array(r) / (max(r) or 1)
        ok = bool(np.all(np.abs(nw - nr) < 0.45))
        return (" ".join(f"{v:4.2f}" for v in nw) + "  |  " + " ".join(f"{v:4.2f}" for v in nr)
                + "   (profil ostrości od góry, 1 = najostrzejszy pas)"), ok
    progi = {"krawedzie": ("rel", .45), "szczegol": ("rel", .30), "kontrast": ("rel", .25), "nasycenie": ("abs", 18),
             "L": ("abs", 8), "a": ("abs", 6), "b": ("abs", 6), "cienie": ("abs", 12), "swiatla": ("abs", 10),
             "winieta": ("abs", .15), "ziarno": ("rel", .5)}
    rodzaj, p = progi[nazwa]
    ok = abs(r - w) <= (p * max(abs(w), 1e-6) if rodzaj == "rel" else p)
    return f"{w:8.2f} | {r:8.2f}", ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wzor", required=True)
    ap.add_argument("--render", required=True)
    ap.add_argument("--dlugosc", type=float, required=True)
    ap.add_argument("--cel", required=True)
    x = ap.parse_args()
    duze = os.path.join(x.cel, "duze")
    shutil.rmtree(duze, ignore_errors=True)
    os.makedirs(duze)
    linie = ["Cecha            wzór |   render   werdykt   (każda chwila osobno)"]
    zle = {}
    for i, u in enumerate(CHWILE, 1):
        t = u * x.dlugosc
        fw, fr = klatka(x.wzor, t + ZAPAS), klatka(x.render, t)
        if fw is None or fr is None:
            continue
        para = np.hstack([fw, np.full((1280, 12, 3), 255, np.uint8), fr])
        cv2.putText(para, f"WZOR  t={t:.2f}s", (16, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 0, 255), 3)
        cv2.putText(para, "RENDER", (748, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 0, 255), 3)
        cv2.imwrite(os.path.join(duze, f"para_{i}.jpg"), para, [cv2.IMWRITE_JPEG_QUALITY, 88])
        wyc = lambda f: cv2.resize(f[320:960, 180:540], (720, 1280), interpolation=cv2.INTER_CUBIC)
        cv2.imwrite(os.path.join(duze, f"zblizenie_{i}.jpg"),
                    np.hstack([wyc(fw), np.full((1280, 12, 3), 255, np.uint8), wyc(fr)]), [cv2.IMWRITE_JPEG_QUALITY, 88])
        cw, cr = cechy(fw), cechy(fr)
        linie.append(f"\n— chwila {i}: t={t:.2f}s (para_{i}.jpg)")
        for k in cw:
            tekst, ok = werdykt(k, cw[k], cr[k])
            linie.append(f"  {k:10s} {tekst}   {'OK' if ok else 'INACZEJ'}")
            if not ok:
                zle[k] = zle.get(k, 0) + 1
    stale = [k for k, n in zle.items() if n >= 3]
    linie.append("\nWYNIK: " + ("wygląd zbliżony w liczbach (to nie zwalnia z oglądania par)" if not stale else
                                "WYGLĄD INNY w większości chwil: " + ", ".join(stale)))
    open(os.path.join(x.cel, "wyglad.txt"), "w", encoding="utf-8").write("\n".join(linie) + "\n")
    print("\n".join(linie[-1:]) + f"\n  pary: {duze}/para_1–5.jpg, zbliżenia: zblizenie_1–5.jpg, cechy: {x.cel}/wyglad.txt")


if __name__ == "__main__":
    main()
