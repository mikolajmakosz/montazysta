"""Gazeta: kadr zdjęcia i kółko markera policzone z twarzy (Vision), nie na oko.

  python3 twarz.py zdjecie.jpg            → gotowe linie `const kadr = …;` i `const twarz = …;`
  python3 twarz.py zdjecie.jpg --sprawdz '{"x":0.52,"y":0.28,"r":0.13}' --kadr "70% 18%"
                                          → OK albo błąd, gdy kółko nie leży na twarzy

1.11 (Nowak, gala): kółko wpisane na oko leżało obok twarzy, na tle — „haniebne”. Ramka zdjęcia w szablonie
ma 720×840 px (object-fit: cover); twarz ustawiamy na ~50% szerokości i ~36% wysokości ramki.
Przy kilku twarzach bierzemy największą (bohater); gdy największa nie jest wyraźnie największa, ostrzeżenie.
"""
import argparse
import json
import os
import subprocess
import sys

from PIL import Image, ImageOps

RW, RH = 720, 840
CEL_X, CEL_Y = 0.50, 0.36
BIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "migawki", "twarz_zdjecie")


def twarze(plik):
    if not os.path.exists(BIN):
        subprocess.run(["swiftc", "-O", BIN + ".swift", "-o", BIN], check=True)
    d = json.loads(subprocess.run([BIN, plik], capture_output=True, text=True, check=True).stdout)[0]
    return d, sorted(d.get("twarze") or [], key=lambda t: -t["w"])


def policz(plik):
    d, t = twarze(plik)
    if not t:
        sys.exit(f"✗ {os.path.basename(plik)}: nie widać twarzy — do Gazety weź zdjęcie z wyraźną twarzą bohatera")
    f = t[0]
    W, H = d["w"], d["h"]
    s = max(RW / W, RH / H)
    dw, dh = W * s, H * s
    fx, fy = (f["x"] + f["w"] / 2) * s, (f["y"] + f["h"] / 2) * s
    # przesunięcie obrazu w ramce (object-position): offset = (ramka − obraz) × p
    ox = min(0, max(RW - dw, CEL_X * RW - fx))
    oy = min(0, max(RH - dh, CEL_Y * RH - fy))
    px = 50.0 if dw - RW < 1 else ox / (RW - dw) * 100
    py = 50.0 if dh - RH < 1 else oy / (RH - dh) * 100
    twarz = {"x": round((fx + ox) / RW, 3), "y": round((fy + oy) / RH, 3), "r": round(f["w"] * s / 2 / RW, 3)}
    uwagi = []
    if len(t) > 1 and t[1]["w"] > 0.75 * f["w"]:
        uwagi.append(f"na zdjęciu jest {len(t)} twarzy podobnej wielkości — sprawdź, że największa to bohater")
    if not (0.12 < twarz["x"] < 0.88 and 0.1 < twarz["y"] < 0.8):
        uwagi.append("twarz wypada blisko krawędzi ramki — lepiej inne zdjęcie")
    if twarz["r"] < 0.06:
        uwagi.append("twarz bardzo mała w ramce (kółko wyjdzie malutkie) — lepiej zbliżenie")
    return f"{px:.0f}% {py:.0f}%", twarz, uwagi


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("zdjecie")
    ap.add_argument("--sprawdz", help="twarz z przebitki (JSON), porównanie z policzoną")
    ap.add_argument("--kadr", help="kadr z przebitki")
    x = ap.parse_args()
    norm = x.zdjecie
    im = Image.open(x.zdjecie)
    if (ImageOps.exif_transpose(im).size != im.size):
        norm = os.path.splitext(x.zdjecie)[0] + "_obrot.png"
        ImageOps.exif_transpose(im).save(norm)
    kadr, twarz, uwagi = policz(norm)
    if x.sprawdz:
        dana = json.loads(x.sprawdz.replace("x:", '"x":').replace("y:", '"y":').replace("r:", '"r":'))
        zle = abs(dana["x"] - twarz["x"]) > 0.06 or abs(dana["y"] - twarz["y"]) > 0.06 or not (0.6 < dana["r"] / max(twarz["r"], 1e-3) < 1.6)
        if x.kadr and x.kadr.replace(" ", "") != kadr.replace(" ", ""):
            zle = zle or True
        print(("✗ kółko nie leży na twarzy" if zle else "OK") + f": w przebitce kadr {x.kadr} twarz {dana}, "
              f"powinno być kadr \"{kadr}\" twarz {twarz}")
        sys.exit(1 if zle else 0)
    print(f'const kadr = "{kadr}";\nconst twarz = {{ x: {twarz["x"]}, y: {twarz["y"]}, r: {twarz["r"]} }};')
    for u in uwagi:
        print("⚠ " + u)


if __name__ == "__main__":
    main()
