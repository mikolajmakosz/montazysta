"""Gazeta: kadr zdjęcia i punkt kamery (twarz bohatera) policzone z Vision, nie na oko. Od 4.11 bez kółka markera.

  python3 twarz.py zdjecie.jpg            → gotowe linie `const kadr = …;` i `const twarz = …;`
  python3 twarz.py zdjecie.jpg --sprawdz '{"x":0.52,"y":0.28,"r":0.13}' --kadr "70% 18%"
                                          → OK albo błąd, gdy kółko nie leży na twarzy

1.11 (Nowak, gala): kółko wpisane na oko leżało obok twarzy, na tle — „haniebne”. Ramka zdjęcia w szablonie
ma 720×840 px (object-fit: cover); twarz ustawiamy na ~50% szerokości i ~36% wysokości ramki.
Przy kilku twarzach bierzemy największą (bohater); gdy największa nie jest wyraźnie największa, ostrzeżenie.

3.11 (JESUS): na zdjęciu zderzenia Jesus leżał twarzą w dół, więc największą twarzą był cieszący się rywal.
Kadr pojechał w lewo, leżący Jesus wypadł z ramki, a kółko trafiło na obcego. Dlatego najpierw szukamy
GŁÓWNEJ POSTACI: największej sylwetki z Apple Vision (../../sylwetka), zwykle najbliżej obiektywu.
Kółko idzie tylko na twarz leżącą na niej, a kadr musi pokazać co najmniej 85 % tej postaci.
Gdy jej twarzy nie widać (leży, odwrócona), podaj głowę ręcznie:
  python3 twarz.py zdjecie.jpg --glowa 0.54,0.84      (ułamki szerokości i wysokości ZDJĘCIA)
  python3 twarz.py zdjecie.jpg --podglad kadr.jpg     → zdjęcie z zaznaczonym kadrem i kółkiem: Read go
"""
import argparse
import json
import os
import subprocess
import sys

import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageOps

RW, RH = 720, 840
CEL_X, CEL_Y = 0.50, 0.36
BIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "migawki", "twarz_zdjecie")
SYLWETKA = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "sylwetka")
MIN_POSTAC = 0.015      # sylwetka mniejsza niż tyle zdjęcia to tło (kibice), nie główna postać
MIN_WIDAC = 0.85        # tyle głównej postaci musi być w ramce


def twarze(plik):
    if not os.path.exists(BIN):
        subprocess.run(["swiftc", "-O", BIN + ".swift", "-o", BIN], check=True)
    d = json.loads(subprocess.run([BIN, plik], capture_output=True, text=True, check=True).stdout)[0]
    return d, sorted(d.get("twarze") or [], key=lambda t: -t["w"])


def glowna_postac(plik):
    """Maska największej sylwetki (bool, rozmiar zdjęcia) albo None."""
    if not os.path.exists(SYLWETKA):
        return None
    from scipy import ndimage
    with tempfile.TemporaryDirectory() as tmp:
        wy = os.path.join(tmp, "m.png")
        if subprocess.run([SYLWETKA, plik, wy], capture_output=True).returncode:
            return None
        m = np.array(Image.open(wy).convert("L")) > 128
    lab, n = ndimage.label(m)
    if not n:
        return None
    pola = ndimage.sum(m, lab, range(1, n + 1))
    i = int(np.argmax(pola))
    return lab == i + 1 if pola[i] >= MIN_POSTAC * m.size else None


def widac(postac, s, ox, oy):
    """Ułamek głównej postaci w ramce przy skali s i przesunięciu (ox, oy) w px ramki."""
    x0, y0 = int(-ox / s), int(-oy / s)
    return postac[y0:y0 + int(RH / s) + 1, x0:x0 + int(RW / s) + 1].sum() / max(postac.sum(), 1)


def policz(plik, glowa=None):
    d, t = twarze(plik)
    W, H = d["w"], d["h"]
    postac = glowna_postac(plik)
    uwagi = []
    if postac is not None:
        ys, xs = np.nonzero(postac)
        bx0, bx1, by0, by1 = xs.min(), xs.max(), ys.min(), ys.max()
        mx, my = 0.1 * (bx1 - bx0), 0.1 * (by1 - by0)
        na = [f for f in t if bx0 - mx <= f["x"] + f["w"] / 2 <= bx1 + mx and by0 - my <= f["y"] + f["h"] / 2 <= by1 + my]
        if t and not na:
            uwagi.append("największa twarz nie należy do głównej postaci zdjęcia (np. bohater leży twarzą w dół) — "
                         "kółko nie idzie na obcego")
        t = na
    if t:
        f = t[0]
        punkt, promien = (f["x"] + f["w"] / 2, f["y"] + f["h"] / 2), f["w"] / 2
    elif glowa:
        bw = (bx1 - bx0) if postac is not None else 0.2 * W
        bh = (by1 - by0) if postac is not None else 0.2 * H
        punkt, promien = (glowa[0] * W, glowa[1] * H), 0.17 * min(bw, bh)
    elif postac is not None:
        punkt, promien = ((bx0 + bx1) / 2, (by0 + by1) / 2), None
        uwagi.append("✗ nie widać twarzy głównej postaci: obejrzyj --podglad i podaj głowę --glowa x,y (ułamki zdjęcia)")
    else:
        sys.exit(f"✗ {os.path.basename(plik)}: nie widać twarzy — do Gazety weź zdjęcie z wyraźną twarzą bohatera")
    s = max(RW / W, RH / H)
    dw, dh = W * s, H * s
    fx, fy = punkt[0] * s, punkt[1] * s
    # przesunięcie obrazu w ramce (object-position): offset = (ramka − obraz) × p
    ox = min(0, max(RW - dw, CEL_X * RW - fx))
    oy = min(0, max(RH - dh, CEL_Y * RH - fy))
    if postac is not None and widac(postac, s, ox, oy) < MIN_WIDAC:
        # najmniejsze przesunięcie, przy którym widać postać, a głowa zostaje w ramce
        kand = []
        for kx in np.linspace(RW - dw, 0, 41) if dw - RW >= 1 else [0.0]:
            for ky in np.linspace(RH - dh, 0, 41) if dh - RH >= 1 else [0.0]:
                if 0.12 < (fx + kx) / RW < 0.88 and 0.1 < (fy + ky) / RH < 0.85:
                    kand.append((-round(widac(postac, s, kx, ky), 3), abs(kx - ox) + abs(ky - oy), kx, ky))
        if kand:
            _, _, ox, oy = min(kand)
    px = 50.0 if dw - RW < 1 else ox / (RW - dw) * 100
    py = 50.0 if dh - RH < 1 else oy / (RH - dh) * 100
    twarz = None if promien is None else {"x": round((fx + ox) / RW, 3), "y": round((fy + oy) / RH, 3),
                                          "r": round(promien * s / RW, 3)}
    if postac is not None and widac(postac, s, ox, oy) < MIN_WIDAC:
        uwagi.append(f"✗ ramka pokazuje tylko {widac(postac, s, ox, oy):.0%} głównej postaci — weź inne zdjęcie")
    if twarz is None:
        return f"{px:.0f}% {py:.0f}%", None, uwagi
    if len(t) > 1 and t[1]["w"] > 0.75 * t[0]["w"]:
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
    ap.add_argument("--glowa", help="głowa bohatera, gdy twarzy nie widać: x,y w ułamkach zdjęcia")
    ap.add_argument("--podglad", help="zapisz zdjęcie z zaznaczoną ramką i kółkiem (do obejrzenia)")
    x = ap.parse_args()
    norm = x.zdjecie
    im = Image.open(x.zdjecie)
    if (ImageOps.exif_transpose(im).size != im.size):
        norm = os.path.splitext(x.zdjecie)[0] + "_obrot.png"
        ImageOps.exif_transpose(im).save(norm)
    glowa = tuple(float(v) for v in x.glowa.split(",")) if x.glowa else None
    kadr, twarz, uwagi = policz(norm, glowa)
    if x.sprawdz:
        dana = json.loads(x.sprawdz.replace("x:", '"x":').replace("y:", '"y":').replace("r:", '"r":'))
        if twarz is None:
            # twarzy bohatera nie widać, głowę podano ręcznie: sprawdzamy, że ramka pokazuje postać,
            # a kółko leży na niej
            postac = glowna_postac(norm)
            W, H = Image.open(norm).size
            s = max(RW / W, RH / H)
            pxs, pys = (float(v.rstrip("%")) for v in (x.kadr or kadr).split())
            ox, oy = (RW - W * s) * pxs / 100, (RH - H * s) * pys / 100
            wid = widac(postac, s, ox, oy)
            cx, cy = int((dana["x"] * RW - ox) / s), int((dana["y"] * RH - oy) / s)
            okno = postac[max(cy - 25, 0):cy + 25, max(cx - 25, 0):cx + 25]
            zle = wid < MIN_WIDAC or not okno.any()
            print(("✗ " if zle else "OK: ") + f"ramka pokazuje {wid:.0%} głównej postaci, kółko "
                  f"{'leży' if okno.any() else 'NIE leży'} na niej (kadr {x.kadr}, twarz {dana})")
            sys.exit(1 if zle else 0)
        zle = abs(dana["x"] - twarz["x"]) > 0.06 or abs(dana["y"] - twarz["y"]) > 0.06 or not (0.6 < dana["r"] / max(twarz["r"], 1e-3) < 1.6)
        if x.kadr and x.kadr.replace(" ", "") != kadr.replace(" ", ""):
            zle = zle or True
        bledy = [u for u in uwagi if u.startswith("✗")]
        print(("✗ kółko nie leży na twarzy bohatera" if zle else "OK") + f": w przebitce kadr {x.kadr} twarz {dana}, "
              f"powinno być kadr \"{kadr}\" twarz {twarz}" + "".join("; " + b for b in bledy))
        sys.exit(1 if zle or bledy else 0)
    if twarz:
        print(f'const kadr = "{kadr}";\nconst twarz = {{ x: {twarz["x"]}, y: {twarz["y"]}, r: {twarz["r"]} }};')
    else:
        print(f'const kadr = "{kadr}";')
    for u in uwagi:
        print(u if u.startswith("✗") else "⚠ " + u)
    if x.podglad:
        im = ImageOps.exif_transpose(Image.open(norm)).convert("RGB")
        W, H = im.size
        s = max(RW / W, RH / H)
        pxs, pys = (float(v.rstrip("%")) for v in kadr.split())
        ox, oy = (RW - W * s) * pxs / 100, (RH - H * s) * pys / 100
        dr = ImageDraw.Draw(im)
        dr.rectangle([-ox / s, -oy / s, (RW - ox) / s, (RH - oy) / s], outline=(255, 40, 40), width=5)
        if twarz:
            cx, cy, rr = (twarz["x"] * RW - ox) / s, (twarz["y"] * RH - oy) / s, twarz["r"] * RW / s * 1.5
            dr.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(255, 220, 0), width=5)
        im.save(x.podglad)
        print(f"podgląd: {x.podglad} (czerwona ramka = to, co widać w gazecie; żółte kółko = marker)")
    if any(u.startswith("✗") for u in uwagi):
        sys.exit(1)


if __name__ == "__main__":
    main()
