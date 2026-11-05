"""Styl „Rozmowa”: gdzie postawić kartę pod twarzą mówiącego, policzone z Vision, nie na oko.

Bierze 3 klatki klipu (początek, środek, koniec fragmentu), znajduje największą twarz i podaje brodę
(dół ramki twarzy) w kadrze filmu 1080×1920. Mediana z trzech klatek, bo mówiący się rusza.

  python3 pod_twarza.py klip.MOV 12.4 15.0                 → const broda_y = 830;
  python3 pod_twarza.py klip.MOV 12.4 15.0 --obrazy a.jpg b.png
                                                          → do tego const proporcje = [1.6, 0.77];
Czasy to czasy KLIPU (sekundy w pliku nagrania), nie czas planu.
"""
import argparse
import json
import os
import statistics
import subprocess
import tempfile

from PIL import Image

TU = os.path.dirname(os.path.abspath(__file__))
TWARZ = os.path.join(TU, "..", "migawki", "twarz_zdjecie")


def broda(klip, od, do):
    with tempfile.TemporaryDirectory() as tmp:
        pliki = []
        for i, t in enumerate((od + 0.1, (od + do) / 2, max(do - 0.1, od))):
            p = os.path.join(tmp, f"k{i}.png")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", klip, "-frames:v", "1", p], check=True)
            pliki.append(p)
        dane = json.loads(subprocess.run([TWARZ, *pliki], capture_output=True, text=True).stdout or "[]")
    brody = []
    for d in dane:
        if d.get("twarze"):
            t = d["twarze"][0]                     # największa twarz = mówiący
            brody.append((t["y"] + t["h"]) * 1080 / d["w"])
    if not brody:
        raise SystemExit("✗ nie widać twarzy w tym fragmencie: karta tego stylu stoi pod twarzą, wybierz ujęcie z mówiącym")
    return round(statistics.median(brody))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("klip")
    ap.add_argument("od", type=float)
    ap.add_argument("do", type=float)
    ap.add_argument("--obrazy", nargs="*", default=[])
    a = ap.parse_args()
    b = broda(a.klip, a.od, a.do)
    print(f"const broda_y = {b};")
    if b > 1105:
        print("⚠ broda bardzo nisko: karta wyjdzie mała; lepsze ujęcie z twarzą wyżej")
    if a.obrazy:
        prop = []
        for o in a.obrazy:
            with Image.open(o) as im:
                prop.append(round(im.width / im.height, 3))
        print(f"const proporcje = {json.dumps(prop)};")
