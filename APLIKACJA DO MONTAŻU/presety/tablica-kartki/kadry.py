"""Kadr zdjęć na kartkach (styl Tablica korkowa + kartki): twarz na środku kartki.

Kamera zbliża się do środka kartki, więc człowiek musi być właśnie tam. Wcześniej kadr był
wpisywany na oko („50% 30%”) i twarz wypadała przy krawędzi albo pod sąsiednią kartką (ESSAM, 31.10).

Użycie: python3 kadry.py zdj1.jpg zdj2.jpg …   (ścieżki jak w szablonie, od MONTAZ_HF albo bezwzględne)
Wypisuje linię `const kadry = [...]` do bloku USTAWIENIA i ostrzeżenia o zdjęciach do wymiany.
"""
import json
import os
import subprocess
import sys

from PIL import Image, ImageOps

TU = os.path.dirname(os.path.abspath(__file__))
TWARZ = os.path.join(TU, "..", "migawki", "twarz_zdjecie")
BW, BH = 900 - 68, 1270 - 68        # obszar zdjęcia na pionowej kartce (kartka minus marginesy 34 px)
CEL_X, CEL_Y = 0.50, 0.42           # gdzie na kartce ma wypaść środek twarzy

sciezki = sys.argv[1:]
if not sciezki:
    sys.exit(__doc__)
dane = {d["plik"]: d for d in json.loads(subprocess.run([TWARZ, *sciezki], capture_output=True, text=True, check=True).stdout)}
kadry, uwagi = [], []
for p in sciezki:
    d, nazwa = dane[p], os.path.basename(p)
    iw, ih = ImageOps.exif_transpose(Image.open(p)).size
    if not d.get("twarze"):
        kadry.append("50% 35%")
        uwagi.append(f"{nazwa}: nie widać twarzy, kamera pokaże środek zdjęcia — wymień, jeśli to zdjęcie osoby")
        continue
    t = d["twarze"][0]
    fx, fy = t["x"] + t["w"] / 2, t["y"] + t["h"] / 2
    c = max(BW / iw, BH / ih)                       # object-fit: cover
    sw, sh = iw * c, ih * c
    def proc(box, skal, f, cel):
        if abs(box - skal) < 1:
            return 0.5
        return min(max((box * cel - f * c) / (box - skal), 0.0), 1.0)
    px, py = proc(BW, sw, fx, CEL_X), proc(BH, sh, fy, CEL_Y)
    kadry.append(f"{px:.0%} {py:.0%}")
    # gdzie twarz naprawdę wypadnie po przycięciu
    gx = ((BW - sw) * px + fx * c) / BW
    gy = ((BH - sh) * py + fy * c) / BH
    # przy zbliżeniu kamera widzi ok. 80% szerokości i prawie całą wysokość kartki: twarz musi być w środku tego
    if not (0.22 <= gx <= 0.78 and 0.12 <= gy <= 0.75):
        uwagi.append(f"{nazwa}: twarz wypada przy krawędzi kartki ({gx:.0%} szer., {gy:.0%} wys.), "
                     "kamera jej nie pokaże dobrze — wymień zdjęcie")
    if t["w"] * c < 110:
        uwagi.append(f"{nazwa}: twarz bardzo mała na kartce ({t['w'] * c:.0f} px) — lepiej zdjęcie bliżej")
    if len(d["twarze"]) > 1 and d["twarze"][1]["w"] > 0.6 * t["w"]:
        uwagi.append(f"{nazwa}: kilka podobnych twarzy — sprawdź snapshotem, czy kadr trafił w dobrą osobę")
print("      const kadry = [" + ", ".join(f'"{k}"' for k in kadry) + "];")
for u in uwagi:
    print("⚠ " + u)
