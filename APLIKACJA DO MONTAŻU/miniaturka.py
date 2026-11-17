"""Miniaturka filmu w stylu Mikołaja (THUMBNAIL DESIGN/INSTRUCTIONS), dla przycisku w Montażyście.

Dwa kroki, między którymi Claude wybiera klatkę i zdjęcie bohatera:

  python3 miniaturka.py kandydaci --projekt <folder projektu>
      Klatki z Mikołajem z klipów projektu (twarz duża i ostra), arkusz z numerami:
      <projekt>/.montaz/miniaturka/kandydaci.jpg, klatki kandydaci/NN.png.

  python3 miniaturka.py przebuduj --projekt <folder>
      Poprawki: składa od nowa z obecnego warsztatu (uklad.json, wyciecia/) jako nowy plik.

  python3 miniaturka.py zloz --projekt <folder> --tytul "STRACILIŚMY GWIAZDĘ" \
      --bohater zdjecie.jpg [--klatka 3 | --bez-mnie] [--kolor zolty]
      Wycina tło (hyperframes remove-background), sprawdza, czy postać nie jest ucięta,
      składa miniaturkę (buduj_miniaturke_wiele.py) i zapisuje ją w trzech miejscach:
      folder projektu, THUMBNAIL DESIGN/<nazwa filmu>/ i Short format thumbnails/EXAMPLES.

Tytuł: dwie linie, druga w kolorze akcentu. Podział wymusza „/” („STRACILIŚMY / GWIAZDĘ”),
inaczej skrypt dzieli po słowach tak, żeby linie były jak najrówniejsze.
Kolor drugiej linii: --kolor (gdy Mikołaj go opisał), inaczej następny z rotacji.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

APP = os.path.dirname(os.path.abspath(__file__))
ANIM = os.path.dirname(APP)
TD = os.path.join(os.path.dirname(ANIM), "THUMBNAIL DESIGN")
BUDUJ = os.path.join(TD, "INSTRUCTIONS", "buduj_miniaturke_wiele.py")
ARCHIWUM = os.path.join(TD, "Short format thumbnails", "EXAMPLES")
TWARZ = os.path.join(APP, "presety", "migawki", "twarz_zdjecie")
SYLWETKA = os.path.join(APP, "sylwetka")   # maska człowieka z Apple Vision (sylwetka.swift)
HF = ["npx", "--yes", "hyperframes@0.8.193"]


def projekt(folder):
    with open(os.path.join(folder, ".montaz", "projekt.json"), encoding="utf-8") as f:
        return json.load(f)


def robocze(folder):
    d = os.path.join(folder, ".montaz", "miniaturka")
    os.makedirs(d, exist_ok=True)
    return d


def twarze(sciezki):
    if not os.path.exists(TWARZ):
        subprocess.run(["swiftc", "-O", TWARZ + ".swift", "-o", TWARZ], check=True)
    wyj = subprocess.run([TWARZ, *sciezki], capture_output=True, text=True, check=True).stdout
    return {d["plik"]: d for d in json.loads(wyj)}


def ostrosc(sciezka, ramka):
    """Wariancja różnic sąsiednich pikseli w obrębie twarzy (rozmazana klatka = mała)."""
    im = Image.open(sciezka).convert("L").crop(ramka)
    px = list(im.getdata())
    w = im.width
    roz = [abs(px[i] - px[i + 1]) for i in range(len(px) - 1) if (i + 1) % w]
    sr = sum(roz) / max(len(roz), 1)
    return sum((r - sr) ** 2 for r in roz) / max(len(roz), 1)


def kandydaci(folder, ile=12, na_klip=8):
    p = projekt(folder)
    kat = os.path.join(robocze(folder), "kandydaci")
    shutil.rmtree(kat, ignore_errors=True)
    os.makedirs(kat)
    probki = []
    for k in p["klipy"]:
        zrodlo = os.path.join(folder, k["plik"])
        if not os.path.exists(zrodlo) or not k.get("dlugosc"):
            continue
        dl = k["dlugosc"]
        for n in range(na_klip):
            t = round(0.6 + (dl - 1.2) * (n + 0.5) / na_klip, 2)
            cel = os.path.join(kat, f"_{k['id']}_{t}.jpg")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", zrodlo, "-frames:v", "1",
                            "-vf", "scale=540:-2", cel], check=False)
            if os.path.exists(cel):
                probki.append((cel, zrodlo, t))
    if not probki:
        sys.exit("✗ brak klipów do przejrzenia")
    tw = twarze([c for c, _, _ in probki])
    oceny = []
    for c, zr, t in probki:
        d = tw.get(c, {})
        if not d.get("twarze"):
            continue
        f = d["twarze"][0]
        ramka = (int(f["x"]), int(f["y"]), int(f["x"] + f["w"]), int(f["y"] + f["h"]))
        oceny.append((f["w"] / d["w"] * ostrosc(c, ramka) ** 0.5, c, zr, t))
    oceny.sort(reverse=True)
    wybrane = []
    for o in oceny:                                   # nie dwie klatki sprzed pół sekundy z tego samego klipu
        if all(o[2] != w[2] or abs(o[3] - w[3]) > 1.0 for w in wybrane):
            wybrane.append(o)
        if len(wybrane) == ile:
            break
    lista = []
    for n, (_, c, zr, t) in enumerate(wybrane, 1):
        pelna = os.path.join(kat, f"{n:02d}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", zr, "-frames:v", "1", pelna], check=True)
        lista.append({"nr": n, "plik": pelna, "klip": os.path.basename(zr), "czas": t})
    for c, _, _ in probki:
        os.remove(c)
    # arkusz z numerami do obejrzenia
    miniatury = [Image.open(x["plik"]).convert("RGB") for x in lista]
    for m in miniatury:
        m.thumbnail((300, 534))
    kol = 6
    arkusz = Image.new("RGB", (kol * 300, ((len(miniatury) + kol - 1) // kol) * 560), "white")
    r = ImageDraw.Draw(arkusz)
    for i, m in enumerate(miniatury):
        x, y = (i % kol) * 300, (i // kol) * 560
        arkusz.paste(m, (x, y + 26))
        r.text((x + 6, y + 4), f"{i + 1}  {lista[i]['klip']} @ {lista[i]['czas']}s", fill="black")
    arkusz.save(os.path.join(robocze(folder), "kandydaci.jpg"), quality=85)
    json.dump(lista, open(os.path.join(kat, "lista.json"), "w"), ensure_ascii=False, indent=1)
    print(f"✓ {len(lista)} klatek: {os.path.join(robocze(folder), 'kandydaci.jpg')}")


def podziel(tytul):
    """Dwie linie: góra biała, dół w kolorze akcentu."""
    tytul = " ".join(tytul.upper().split())
    if "/" in tytul:
        a, b = [x.strip() for x in tytul.split("/", 1)]
        return a, b
    slowa = tytul.split()
    if len(slowa) < 2:
        sys.exit("✗ tytuł potrzebuje min. dwóch słów (dwie linie) albo „/” w miejscu podziału")
    return min(((" ".join(slowa[:i]), " ".join(slowa[i:])) for i in range(1, len(slowa))),
               key=lambda ab: max(len(ab[0]), len(ab[1])))


def dopracuj_wlosy(zrodlo, wyc, granica_y, pas=60, t0=14, t1=48):
    """1.11 („jestem źle wycięty, spójrz na moje włosy”): remove-background zostawia wokół włosów
    kawałek ściany („kask”). W strefie włosów (nad linią czoła) piksel, który ma kolor tła tuż obok,
    traci krycie, a z półprzezroczystych pasm zdejmujemy domieszkę koloru tła. Tylko przy jednolitym
    tle (ściana) i tylko nad czołem: niżej skóra uszu/szyi ma kolor zbliżony do jasnej ściany."""
    src = np.asarray(Image.open(zrodlo).convert("RGB")).astype(np.float32)
    im = np.asarray(wyc.convert("RGBA")).astype(np.float32)
    a = im[..., 3] / 255
    tlo = (a < 0.02).astype(np.uint8)
    pierscien = (tlo * (cv2.distanceTransform(tlo, cv2.DIST_L2, 5) < 90)).astype(np.float32)
    w = cv2.GaussianBlur(pierscien, (0, 0), 25)
    kol = np.stack([cv2.GaussianBlur(src[..., c] * pierscien, (0, 0), 25) for c in range(3)], -1) / np.maximum(w, 1e-4)[..., None]
    kw = np.stack([cv2.GaussianBlur(src[..., c] ** 2 * pierscien, (0, 0), 25) for c in range(3)], -1) / np.maximum(w, 1e-4)[..., None]
    jednolite = (w > 0.02) & (np.sqrt(np.maximum(kw - kol ** 2, 0)).mean(-1) < 22)
    wnetrze = (a > 0.02).astype(np.uint8)
    odl = cv2.distanceTransform(wnetrze, cv2.DIST_L2, 5)
    yy = np.arange(a.shape[0], dtype=np.float32)[:, None]
    strefa = np.clip((granica_y - yy) / 40, 0, 1) * np.ones_like(a)        # 1 nad czołem, 0 niżej
    d = np.linalg.norm(src - kol, axis=-1)
    k = np.clip((d - t0) / (t1 - t0), 0, 1)
    k = k * k * (3 - 2 * k)
    gdzie = (wnetrze > 0) & (odl < pas) & jednolite
    nowa = a.copy()
    nowa[gdzie] = np.minimum(a[gdzie], k[gdzie])
    nowa = cv2.GaussianBlur(nowa, (0, 0), 0.8)
    nowa = np.where(gdzie | (cv2.dilate(gdzie.astype(np.uint8), np.ones((3, 3))) > 0), nowa, a)
    nowa = a + (nowa - a) * strefa
    aa = np.clip(nowa, 0.05, 1)[..., None]
    odkaz = (nowa > 0.02) & (nowa < 0.98) & jednolite & (strefa > 0)
    rgb = np.where(odkaz[..., None], np.clip((src - (1 - aa) * kol) / aa, 0, 255), im[..., :3])
    return Image.fromarray(np.dstack([rgb, nowa * 255]).astype(np.uint8), "RGBA")


def wytnij(wej, wyj):
    subprocess.run([*HF, "remove-background", wej, "-o", wyj], check=True, capture_output=True)
    im = Image.open(wyj).convert("RGBA")
    t = twarze([wej])[wej].get("twarze") or []
    if t and im.size == Image.open(wej).size:
        f = max(t, key=lambda r: r["w"])
        im = dopracuj_wlosy(wej, im, f["y"] + 0.2 * f["h"])
        im.save(wyj)
    ramka = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    if not ramka:
        sys.exit(f"✗ {os.path.basename(wej)}: po wycięciu tła nic nie zostało")
    return im


def uciete(im, boki):
    """Zasada Mikołaja (28.10): postać nie może być ucięta krawędzią zdjęcia u góry ani po bokach.
    Zwraca listę krawędzi, przy których >3% paska 4 px jest nieprzezroczyste."""
    a = im.getchannel("A").point(lambda v: 255 if v > 24 else 0)
    w, h = a.size
    paski = {"góra": (0, 0, w, 4), "lewo": (0, 0, 4, h), "prawo": (w - 4, 0, w, h)}
    zle = []
    for nazwa in boki:
        pas = a.crop(paski[nazwa])
        if sum(1 for v in pas.get_flattened_data() if v) / (pas.width * pas.height) > 0.03:
            zle.append(nazwa)
    return zle


def nie_czlowiek(im, robocze_dir):
    """Jaka część wycięcia nie jest człowiekiem (maska Vision, poszerzona o 15 px na włosy i brzegi).
    2.11: remove-background zostawił za Diomande herb Realu ze zdjęcia. Pomiar na 15 wycięciach:
    herb 11,7%, Lewandowski z pucharem 2,3%, reszta 0%."""
    if not os.path.exists(SYLWETKA):
        subprocess.run(["swiftc", "-O", SYLWETKA + ".swift", "-o", SYLWETKA], check=True, capture_output=True)
    wej, maska = os.path.join(robocze_dir, "_sylwetka.png"), os.path.join(robocze_dir, "_sylwetka_maska.png")
    tlo = Image.new("RGB", im.size, (128, 128, 128))
    tlo.paste(im, mask=im.getchannel("A"))
    tlo.save(wej)
    subprocess.run([SYLWETKA, wej, maska], check=True, capture_output=True)
    czlowiek = np.array(Image.open(maska).convert("L").resize(im.size).point(lambda v: 255 if v > 100 else 0)
                        .filter(ImageFilter.MaxFilter(31))) > 0
    for f in (wej, maska):
        os.remove(f)
    wyc = np.array(im.getchannel("A")) > 128
    return (wyc & ~czlowiek).sum() / max(1, wyc.sum())


def twarz_w_wycieciu(im, robocze_dir):
    """Prostokąt twarzy [x, y, w, h] w px wycięcia przyciętego do sylwetki (tak liczy buduj_miniaturke_wiele)
    i szerokość twarzy / wysokość sylwetki. Dobre miniaturki: 0,25–0,31 (od klatki piersiowej w górę);
    ponad 0,38 to samo zbliżenie głowy."""
    sub = im.crop(im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())
    tmp = os.path.join(robocze_dir, "_skala.png")
    sub.convert("RGB").save(tmp)
    d = twarze([tmp])[tmp]
    os.remove(tmp)
    if not d.get("twarze"):
        return None, None
    f = max(d["twarze"], key=lambda r: r["w"])
    return [round(f["x"]), round(f["y"]), round(f["w"]), round(f["h"])], f["w"] / sub.height


def slug(t):
    t = unicodedata.normalize("NFKD", t.lower().replace("ł", "l")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:40] or "miniaturka"


def zloz(folder, tytul, bohater, klatka, bez_mnie, test=False, kolor="nastepny"):
    p = projekt(folder)
    gora, akcent = podziel(tytul)
    for linia in (gora, akcent):
        if len(linia) > 8:
            print(f"⚠ „{linia}” ma {len(linia)} znaków (styl: max 8), litery wyjdą mniejsze")
    ws = os.path.join(TD, re.sub(r'[/:\\]', "-", p["nazwa"]).strip() or "FILM")
    for d in ("zrodla", "wyciecia"):
        os.makedirs(os.path.join(ws, d), exist_ok=True)
    postacie = []

    zr_b = os.path.join(ws, "zrodla", "bohater" + os.path.splitext(bohater)[1].lower())
    if os.path.abspath(bohater) != os.path.abspath(zr_b):
        shutil.copy(bohater, zr_b)
    norm = os.path.join(ws, "zrodla", "bohater_wej.png")
    ImageOps.exif_transpose(Image.open(zr_b)).convert("RGB").save(norm)
    wyc_b = os.path.join(ws, "wyciecia", "bohater.png")
    im_b = wytnij(norm, wyc_b)
    zle = uciete(im_b, ["góra", "lewo", "prawo"])
    if zle:
        sys.exit(f"✗ bohater jest ucięty krawędzią zdjęcia ({', '.join(zle)}). Zasada Mikołaja: uciętej "
                 "postaci nie wstawiamy. Weź inne zdjęcie (cała głowa i ramiona w kadrze, puste tło wokół).")

    obce = nie_czlowiek(im_b, robocze(folder))
    if obce > 0.06:
        sys.exit(f"✗ za bohaterem zostało tło, które nie jest człowiekiem ({obce:.0%} wycięcia): herb, logo, napis "
                 "albo grafika ze zdjęcia. Mikołaj nie chce niczego za postacią. Weź zdjęcie na gładkim tle.")
    tw_b, sk_b = twarz_w_wycieciu(im_b, robocze(folder))
    if sk_b is None:
        sys.exit("✗ na wycięciu bohatera nie widać twarzy. Weź inne zdjęcie.")
    if sk_b > 0.38:
        sys.exit(f"✗ zdjęcie bohatera to samo zbliżenie głowy (twarz = {sk_b:.0%} wysokości postaci, max 38%). "
                 "Na miniaturce wyszłaby gigantyczna głowa. Weź zdjęcie od klatki piersiowej w górę.")

    if bez_mnie:
        postacie.append({"nazwa": "bohater", "plik": "wyciecia/bohater.png", "wysokosc": 1.0,
                         "proporcja": 0.8, "twarz_x": 0.5})
    else:
        lista = json.load(open(os.path.join(robocze(folder), "kandydaci", "lista.json")))
        k = next((x for x in lista if x["nr"] == klatka), None)
        if not k:
            sys.exit(f"✗ nie ma klatki nr {klatka} (najpierw: miniaturka.py kandydaci)")
        zr_m = os.path.join(ws, "zrodla", f"mikolaj_{os.path.splitext(k['klip'])[0]}_{k['czas']}.png")
        shutil.copy(k["plik"], zr_m)
        im_m = wytnij(zr_m, os.path.join(ws, "wyciecia", "mikolaj.png"))
        if uciete(im_m, ["góra"]):
            sys.exit("✗ na tej klatce masz uciętą głowę u góry kadru. Wybierz inną klatkę.")
        tw_m, sk_m = twarz_w_wycieciu(im_m, robocze(folder))
        if sk_m and sk_b > 1.3 * sk_m:
            sys.exit(f"✗ bohater w dużo bliższym kadrze niż Mikołaj (twarz {sk_b:.0%} vs {sk_m:.0%} wysokości postaci): "
                     "jego głowa wyszłaby o wiele większa. Weź zdjęcie bohatera z dalszego planu (od klatki piersiowej w górę).")
        # układ jak w ESSAM (31.10): bohater po lewej, Mikołaj po prawej. 1.11 (Nowak): głowy w proporcji —
        # twarz bohatera = twarz Mikołaja (max 35% szerokości kadru, żeby obie głowy zmieściły się całe), na tej samej wysokości, bohater bardziej w lewo.
        # Wcześniej obie sylwetki miały tę samą wysokość, więc bohater w całej postaci miał malutką głowę.
        # bez „proporcja” (obcinania boków): przy postaciach ustawianych po twarzy ucinało koszulkę tuż obok
        # głowy i zostawiało prostą „linię” w kadrze (1.11); ucięte brzegi klatki chowa/wtapia buduj_miniaturke_wiele
        postacie += [{"nazwa": "bohater", "plik": "wyciecia/bohater.png", "wysokosc": 1.0, "twarz_x": 0.24,
                      "twarz": tw_b, "twarz_jak": "mikolaj" if tw_m else None, "twarz_razy": 1.0},
                     {"nazwa": "mikolaj", "plik": "wyciecia/mikolaj.png", "wysokosc": 1.0, "twarz_x": 0.75,
                      "twarz": tw_m, "twarz_max": 0.40}]   # 3.11: przy 0,35 sylwetka z bliskiego kadru za krótka

    uklad = {"gora": gora, "akcent": akcent, "kolor": kolor, "postacie": postacie}
    json.dump(uklad, open(os.path.join(ws, "uklad.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    zapisz_miniaturke(folder, ws, gora, akcent, not bez_mnie, test)


def warsztat(folder):
    p = projekt(folder)
    return os.path.join(TD, re.sub(r'[/:\\]', "-", p["nazwa"]).strip() or "FILM")


def przebuduj(folder, test=False):
    """Poprawki miniaturki (17.11): składa od nowa z obecnego warsztatu (uklad.json i wyciecia/ po ręcznych
    zmianach Claude'a), zapisuje jako NOWY plik i ustawia go jako aktualną miniaturkę."""
    ws = warsztat(folder)
    sciezka = os.path.join(ws, "uklad.json")
    if not os.path.exists(sciezka):
        sys.exit("✗ brak uklad.json w warsztacie: najpierw miniaturka.py zloz")
    uklad = json.load(open(sciezka, encoding="utf-8"))
    ja = any(p.get("nazwa") == "mikolaj" for p in uklad.get("postacie", []))
    zapisz_miniaturke(folder, ws, uklad["gora"], uklad["akcent"], ja, test)


def zapisz_miniaturke(folder, ws, gora, akcent, ja, test):
    zrodla = os.path.join(robocze(folder), "zrodla.txt")
    if os.path.exists(zrodla):
        shutil.copy(zrodla, os.path.join(ws, "ŹRÓDŁA.md"))
    # nigdy nie nadpisuj istniejącej miniaturki (31.10 nadpisała dobrą w archiwum EXAMPLES): kolejny numer
    rdzen = f"miniaturka_{datetime.date.today():%Y-%m-%d}_{slug(gora + ' ' + akcent)}"
    nazwa, n = rdzen + ".png", 2
    while any(os.path.exists(os.path.join(d, nazwa)) for d in (ws, folder, ARCHIWUM)):
        nazwa, n = f"{rdzen}-{n}.png", n + 1
    wynik = os.path.join(ws, nazwa)
    r = subprocess.run([sys.executable, BUDUJ, "uklad.json", nazwa], cwd=ws, capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode or not os.path.exists(wynik):
        sys.exit("✗ składanie miniaturki: " + (r.stderr.strip()[-600:] or "brak pliku"))
    # kolor z rotacji zapisany na stałe: „przebuduj” przy poprawkach ma dać ten sam kolor, nie następny
    sciezka_ukladu = os.path.join(ws, "uklad.json")
    uklad = json.load(open(sciezka_ukladu, encoding="utf-8"))
    ostatni = os.path.join(TD, "INSTRUCTIONS", "ostatni-kolor.txt")
    if uklad.get("kolor", "nastepny") == "nastepny" and os.path.exists(ostatni):
        uklad["kolor"] = open(ostatni, encoding="utf-8").read().strip()
        json.dump(uklad, open(sciezka_ukladu, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    kopie = [os.path.join(folder, nazwa)]
    if os.path.isdir(ARCHIWUM) and not test:
        kopie.append(os.path.join(ARCHIWUM, nazwa))
    for c in kopie:
        shutil.copy(wynik, c)
    json.dump({"plik": kopie[0], "warsztat": wynik, "tytul": f"{gora} / {akcent}", "ja": ja,
               "czas": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")},
              open(os.path.join(robocze(folder), "wynik.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"✓ miniaturka: {kopie[0]}")
    print(f"  warsztat: {ws} (zrodla/, wyciecia/, uklad.json); archiwum: {kopie[-1] if len(kopie) > 1 else 'brak'}")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = a.add_subparsers(dest="krok", required=True)
    k = sub.add_parser("kandydaci")
    k.add_argument("--projekt", required=True)
    z = sub.add_parser("zloz")
    z.add_argument("--projekt", required=True)
    z.add_argument("--tytul", required=True)
    z.add_argument("--bohater", required=True)
    z.add_argument("--klatka", type=int)
    z.add_argument("--bez-mnie", action="store_true")
    z.add_argument("--kolor", default="nastepny",
                   choices=["zolty", "czerwony", "niebieski", "zielony", "cyjan", "bialy", "nastepny"])
    z.add_argument("--test", action="store_true", help=argparse.SUPPRESS)   # bez kopii do archiwum EXAMPLES
    pb = sub.add_parser("przebuduj", help="złóż od nowa z obecnego warsztatu (po poprawkach), jako nowy plik")
    pb.add_argument("--projekt", required=True)
    pb.add_argument("--test", action="store_true", help=argparse.SUPPRESS)
    x = a.parse_args()
    if x.krok == "kandydaci":
        kandydaci(os.path.abspath(x.projekt))
    elif x.krok == "przebuduj":
        przebuduj(os.path.abspath(x.projekt), x.test)
    else:
        if not x.bez_mnie and not x.klatka:
            sys.exit("✗ podaj --klatka N (z arkusza kandydatów) albo --bez-mnie")
        zloz(os.path.abspath(x.projekt), x.tytul, x.bohater, x.klatka, x.bez_mnie, x.test, x.kolor)


if __name__ == "__main__":
    main()
