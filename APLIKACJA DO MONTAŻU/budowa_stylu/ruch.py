"""Ruch płaszczyzny klatka po klatce: przesunięcie, skala, obrót i PERSPEKTYWA (skręt w bok / w pion).

  python3 ruch.py --wideo wzor/wzor.mp4 --obszar 10,15,90,45 [--pomin 0.3] [--do 1.0] [--co 2]
  python3 ruch.py --wideo wzor/wzor.mp4 --obszar … --porownaj _test/render.mp4 [--obszar2 …]

--obszar x0,y0,x1,y1 to prostokąt w % kadru na PIERWSZEJ klatce: płaska rzecz, która się rusza
(telewizor, kartka, zdjęcie, ekran). Śledzę go punktami SIFT względem pierwszej klatki (homografia),
więc widać nie tylko przesuw, ale też to, że rzecz się obraca w przestrzeni (lewa krawędź rośnie,
prawa maleje = skręt w bok) — tego zwykłe porównanie jasności nie złapie (TV, 31.10).
Treść, która zmienia się w środku obszaru (napisy, obraz na ekranie), psuje pomiar: wybierz
obszar ze stałym wyglądem (obudowa, ramka, brzeg kartki) albo kilka mniejszych prób.

Wynik (obok wideo): ruch_<nazwa>.txt i ruch_<nazwa>.json; z --porownaj także ruch_porownanie.png
(wykresy wzór vs render) i tabela odchyłek. Kolumny:
  x, y      środek obszaru w % szerokości/wysokości kadru
  szer      szerokość obszaru w % kadru (rośnie = najazd)
  obrot     kąt górnej krawędzi w stopniach (przechył w płaszczyźnie kadru)
  L/P       wysokość lewej krawędzi / prawej (>1 = lewa bliżej kamery = skręt w prawo)
  G/D       szerokość górnej krawędzi / dolnej (>1 = góra bliżej = pochylenie)
  pkt       ile punktów się zgodziło (mniej niż 25 = pomiar niepewny)
"""
import argparse
import json
import math
import os
import sys

import cv2
import numpy as np


def klatki(wideo, pomin, do, co):
    cap = cv2.VideoCapture(wideo)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        t = n / fps - pomin
        n += 1
        if t < -1e-6 or (do is not None and t > do + 1e-6):
            continue
        if (n - 1) % co:
            continue
        yield t, cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)


def sledz(wideo, obszar, pomin=0.0, do=None, co=1):
    sift = cv2.SIFT_create(4000)
    bf = cv2.BFMatcher()
    wiersze, k0, d0, H_poprz = [], None, None, None
    for t, g in klatki(wideo, pomin, do, co):
        h, w = g.shape
        if k0 is None:
            x0, y0, x1, y1 = [v / 100 for v in obszar]
            maska = np.zeros_like(g)
            maska[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = 255
            k0, d0 = sift.detectAndCompute(g, maska)
            rogi = np.float32([[x0 * w, y0 * h], [x1 * w, y0 * h], [x1 * w, y1 * h], [x0 * w, y1 * h]]).reshape(-1, 1, 2)
            H, pkt = np.eye(3), len(k0)
        else:
            k, d = sift.detectAndCompute(g, None)
            dobre = [a for a, b in (m for m in bf.knnMatch(d0, d, k=2) if len(m) == 2) if a.distance < 0.72 * b.distance]
            H, pkt = None, len(dobre)
            if len(dobre) >= 8:
                H, inl = cv2.findHomography(np.float32([k0[m.queryIdx].pt for m in dobre]),
                                            np.float32([k[m.trainIdx].pt for m in dobre]), cv2.RANSAC, 3.0)
                pkt = int(inl.sum()) if inl is not None else 0
            if H is None:
                H = H_poprz
        H_poprz = H
        c = cv2.perspectiveTransform(rogi, H).reshape(-1, 2).astype(float)
        lewa, prawa = np.linalg.norm(c[3] - c[0]), np.linalg.norm(c[2] - c[1])
        gora, dol = np.linalg.norm(c[1] - c[0]), np.linalg.norm(c[2] - c[3])
        wiersze.append({"t": round(t, 3), "x": round(float(c[:, 0].mean()) / w * 100, 2), "y": round(float(c[:, 1].mean()) / h * 100, 2),
                        "szer": round(float(gora + dol) / 2 / w * 100, 2),
                        "obrot": round(math.degrees(math.atan2(c[1, 1] - c[0, 1], c[1, 0] - c[0, 0])), 2),
                        "LP": round(float(lewa / prawa), 3), "GD": round(float(gora / dol), 3), "pkt": int(pkt),
                        "rogi": [[round(float(px) / w * 100, 2), round(float(py) / h * 100, 2)] for px, py in c]})
    return wiersze


def tabela(w):
    out = ["    t      x      y   szer  obrot    L/P    G/D   pkt"]
    for r in w:
        out.append(f"{r['t']:5.2f} {r['x']:6.1f} {r['y']:6.1f} {r['szer']:6.1f} {r['obrot']:6.2f} {r['LP']:6.3f} {r['GD']:6.3f} "
                   f"{r['pkt']:5d}{'  ← niepewne' if r['pkt'] < 25 else ''}")
    return "\n".join(out)


def zmiany(w):
    """Ruch względem pierwszej klatki — to porównujemy, bo układ może być inny niż we wzorze."""
    a = w[0]
    return [{"t": r["t"], "dx": r["x"] - a["x"], "dy": r["y"] - a["y"], "skala": r["szer"] / a["szer"],
             "obrot": r["obrot"] - a["obrot"], "LP": r["LP"] / a["LP"], "GD": r["GD"] / a["GD"]} for r in w]


def porownaj(wz, rd, plik_png):
    zw, zr = zmiany(wz), zmiany(rd)
    tr = np.array([r["t"] for r in zr])
    linie, zle = ["Ruch względem 1. klatki: wzór → render (różnica)"], []
    progi = {"dx": 1.5, "dy": 1.5, "skala": 0.03, "obrot": 0.6, "LP": 0.025, "GD": 0.025}
    for k, prog in progi.items():
        vw = np.array([r[k] for r in zw])
        vr = np.interp([r["t"] for r in zw], tr, [r[k] for r in zr])
        roz = np.abs(vw - vr)
        zakres = vw.max() - vw.min()
        ok = roz.max() <= max(prog, 0.15 * zakres)
        if not ok:
            zle.append(k)
        linie.append(f"  {k:6s} wzór {vw.min():+.3f}…{vw.max():+.3f}  render {vr.min():+.3f}…{vr.max():+.3f}  "
                     f"max różnica {roz.max():.3f}  {'OK' if ok else 'ŹLE'}")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(2, 3, figsize=(13, 6.5))
        for a, k in zip(ax.flat, progi):
            a.plot([r["t"] for r in zw], [r[k] for r in zw], "k-", lw=2, label="wzór")
            a.plot(tr, [r[k] for r in zr], "r--", lw=2, label="render")
            a.set_title(k)
            a.grid(alpha=.3)
        ax[0, 0].legend()
        fig.tight_layout()
        fig.savefig(plik_png, dpi=80)
    except Exception as e:
        linie.append(f"(bez wykresu: {e})")
    linie.append("WYNIK: " + ("ruch zgodny" if not zle else "RUCH NIEZGODNY w: " + ", ".join(zle)))
    return "\n".join(linie), not zle


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wideo", required=True)
    ap.add_argument("--obszar", required=True, help="x0,y0,x1,y1 w %% kadru na 1. klatce")
    ap.add_argument("--pomin", type=float, default=None, help="sekundy do pominięcia (wzor.mp4: 0.3, domyślnie samo)")
    ap.add_argument("--do", type=float, default=None, help="do której sekundy efektu")
    ap.add_argument("--co", type=int, default=1, help="co którą klatkę")
    ap.add_argument("--porownaj", help="render do porównania (od t=0)")
    ap.add_argument("--obszar2", help="obszar na renderze, jeśli inny niż na wzorze")
    x = ap.parse_args()
    ob = [float(v) for v in x.obszar.split(",")]
    pomin = x.pomin if x.pomin is not None else (0.3 if os.path.basename(x.wideo) == "wzor.mp4" else 0.0)
    wz = sledz(x.wideo, ob, pomin, x.do, x.co)
    if not wz:
        sys.exit("✗ brak klatek")
    kat = os.path.dirname(os.path.abspath(x.wideo))
    nazwa = os.path.splitext(os.path.basename(x.wideo))[0]
    open(os.path.join(kat, f"ruch_{nazwa}.json"), "w").write(json.dumps(wz))
    open(os.path.join(kat, f"ruch_{nazwa}.txt"), "w").write(tabela(wz) + "\n")
    print(f"== {x.wideo}\n" + tabela(wz))
    if x.porownaj:
        ob2 = [float(v) for v in x.obszar2.split(",")] if x.obszar2 else ob
        rd = sledz(x.porownaj, ob2, 0.0, x.do if x.do is not None else wz[-1]["t"], x.co)
        kat2 = os.path.dirname(os.path.abspath(x.porownaj))
        png = os.path.join(kat2, "ruch_porownanie.png")
        tekst, ok = porownaj(wz, rd, png)
        open(os.path.join(kat2, "ruch_porownanie.txt"), "w").write(f"obszar wzór {x.obszar}, render {x.obszar2 or x.obszar}\n"
                                                                   + tekst + "\n\n== render\n" + tabela(rd) + "\n")
        print("\n" + tekst + f"\n  wykres: {png}")


if __name__ == "__main__":
    main()
