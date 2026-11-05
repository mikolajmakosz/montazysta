"""Styl „Rozmowa”: gdzie postawić kartę pod twarzą mówiącego, policzone z Vision, nie na oko.

Bierze 3 klatki klipu (początek, środek, koniec fragmentu), znajduje największą twarz i podaje brodę
(dół ramki twarzy) w kadrze filmu 1080×1920. Mediana z trzech klatek, bo mówiący się rusza.

  python3 pod_twarza.py klip.MOV 12.4 15.0                 → const broda_y = 830;
  python3 pod_twarza.py klip.MOV 12.4 15.0 --obrazy a.jpg b.png
                                                          → do tego const proporcje = [1.6, 0.77];
                                                                   const ogniska = [[0.42, 0.3], [0.5, 0.35]];
Ogniska = środek największej twarzy na obrazie (ułamki szerokości i wysokości). Karty kilku zdjęć są pionowe
i przycięte, więc szablon ustawia kadr tak, żeby twarz była na środku (5.11: bez tego ucinało zawodników).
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


def ogniska(obrazy):
    """Środek największej twarzy na każdym obrazie; bez twarzy (flaga, wynik meczu) środek obrazu."""
    with tempfile.TemporaryDirectory() as tmp:
        pliki = []
        for i, o in enumerate(obrazy):   # Vision nie czyta każdego formatu (webp), więc najpierw do PNG
            p = os.path.join(tmp, f"o{i}.png")
            with Image.open(o) as im:
                im.convert("RGB").save(p)
            pliki.append(p)
        dane = {d["plik"]: d for d in json.loads(subprocess.run([TWARZ, *pliki], capture_output=True,
                                                                text=True).stdout or "[]")}
    wynik = []
    for o, p in zip(obrazy, pliki):
        d = dane.get(p) or {}
        t = (d.get("twarze") or [None])[0]
        if len(d.get("twarze") or []) > 1:
            # 5.11 (UCL): na radości Nowaka największa była twarz obrońcy Arsenalu, bohater miał głowę w górze
            print(f"⚠ {os.path.basename(o)}: {len(d['twarze'])} twarze, ognisko = największa. Sprawdź, czy to "
                  "bohater; jeśli nie, wpisz jego środek ręcznie (ułamki szerokości i wysokości obrazu)")
        if t:
            wynik.append([round((t["x"] + t["w"] / 2) / d["w"], 3), round((t["y"] + t["h"] / 2) / d["h"], 3)])
        else:
            wynik.append([0.5, 0.5])
    return wynik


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
        print(f"const ogniska = {json.dumps(ogniska(a.obrazy))};")
