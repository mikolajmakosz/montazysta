"""Zbieranie wielu prawdziwych zdjęć do filmu z artykułów (i Wikimedia Commons), z arkuszem do wyboru.

Wyszukiwarki grafik (Bing, DuckDuckGo, Google) blokują pobieranie z tła, więc 1.11 Claude zebrał na film
o Nowaku tylko kilka zdjęć i fragmenty z tablicą, Instaxem i Gazetą zostały puste. Artykuły (portale
sportowe, strona klubu, ligi) zdjęcia oddają: WebSearch → adresy artykułów → ten skrypt.

  python3 zbierz_zdjecia.py --cel MONTAZ_HF/assets/materialy/_kandydaci \
      --strony https://… https://… [--commons "Bartosz Nowak"] [--min 600]

W <cel>/: pobrane zdjęcia (k_NNN.jpg), arkusz.jpg (numery, wymiary, LICZBA TWARZY), lista.json
(plik, strona źródłowa, wymiary, twarze). Duplikaty (to samo zdjęcie w innym rozmiarze) są pomijane.
Potem: Read arkusza, wybierz zdjęcia bohatera (sprawdź twarz/numer/koszulkę), skopiuj wybrane obok.
Do wycinanek tylko zdjęcia z JEDNĄ twarzą (sam bohater); do tablicy/Instaxu/Gazety mogą być sceny.
"""
import argparse
import html as H
import json
import os
import re
import subprocess
import sys
import urllib.parse

import cv2
import numpy as np
from PIL import Image, ImageDraw

TU = os.path.dirname(os.path.abspath(__file__))
TWARZ = os.path.join(TU, "presety", "migawki", "twarz_zdjecie")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
POMIN = re.compile(r"logo|icon|avatar|sprite|banner|reklam|advert|placeholder|emoji|\.svg|\.gif", re.I)


def curl(url, plik=None, czas=30):
    cmd = ["curl", "-sfL", "-m", str(czas), "-A", UA, "-H", "Accept-Language: pl,en;q=0.8"]
    r = subprocess.run(cmd + (["-o", plik] if plik else []) + [url], capture_output=True)
    return r.returncode == 0 and (r.stdout if not plik else True)


def adresy_zdjec(strona):
    tresc = curl(strona)
    if not tresc:
        print(f"  ✗ nie pobrałem strony: {strona}")
        return []
    t = tresc.decode("utf-8", "ignore")
    znalezione = []
    for m in re.finditer(r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)(?::src)?["\'][^>]*>', t, re.I):
        c = re.search(r'content=["\']([^"\']+)', m.group(0))
        if c:
            znalezione.append(c.group(1))
    for m in re.finditer(r"<img\b[^>]*>", t, re.I):
        tag = m.group(0)
        src = None
        ss = re.search(r'(?:data-)?srcset=["\']([^"\']+)', tag)
        if ss:   # największy wariant z srcset
            kand = [(int(w or 0), u) for u, w in re.findall(r"(\S+)\s+(\d+)w", ss.group(1))]
            if kand:
                src = max(kand)[1]
        if not src:
            s = re.search(r'(?:data-src|data-lazy-src|data-original|src)=["\']([^"\']+)', tag)
            src = s.group(1) if s else None
        if src and not src.startswith("data:"):
            znalezione.append(src)
    wynik = []
    for u in znalezione:
        u = urllib.parse.urljoin(strona, H.unescape(u.strip()))
        if u.startswith("http") and not POMIN.search(u) and u not in wynik:
            wynik.append(u)
    return wynik


def twarze(pliki):
    if not pliki:
        return {}
    if not os.path.exists(TWARZ):
        subprocess.run(["swiftc", "-O", TWARZ + ".swift", "-o", TWARZ], check=True)
    out = subprocess.run([TWARZ, *pliki], capture_output=True, text=True).stdout
    try:
        return {d["plik"]: len(d.get("twarze") or []) for d in json.loads(out)}
    except json.JSONDecodeError:
        return {}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cel", required=True)
    ap.add_argument("--strony", nargs="*", default=[])
    ap.add_argument("--commons", help="hasło do Wikimedia Commons (budowa_stylu/szukaj_zdjec.py)")
    ap.add_argument("--min", type=int, default=600, help="minimalny krótszy bok w px")
    x = ap.parse_args()
    os.makedirs(x.cel, exist_ok=True)
    lista_p = os.path.join(x.cel, "lista.json")
    lista = json.load(open(lista_p)) if os.path.exists(lista_p) else []
    sift, bf = cv2.SIFT_create(800), cv2.BFMatcher()
    znane = []
    for z in lista:
        g = cv2.imread(os.path.join(x.cel, z["plik"]), cv2.IMREAD_GRAYSCALE)
        if g is not None:
            znane.append(sift.detectAndCompute(cv2.resize(g, (400, int(400 * g.shape[0] / g.shape[1]))), None))
    zrodla = [(s, u) for s in x.strony for u in adresy_zdjec(s)]
    if x.commons:
        r = subprocess.run([sys.executable, os.path.join(TU, "budowa_stylu", "szukaj_zdjec.py"), "--szukaj", x.commons,
                            "--cel", os.path.join(x.cel, "_commons"), "--ile", "30"], capture_output=True, text=True)
        lp = [os.path.join(x.cel, "_commons", f) for f in os.listdir(os.path.join(x.cel, "_commons"))
              if f.startswith("lista_")] if os.path.isdir(os.path.join(x.cel, "_commons")) else []
        for f in lp:
            zrodla += [(z["strona"], z["url"]) for z in json.load(open(f))]
    nowe = 0
    for strona, u in zrodla:
        nr = len(lista)
        plik = f"k_{nr:03d}" + (".png" if u.lower().split("?")[0].endswith(".png") else ".jpg")
        sc = os.path.join(x.cel, plik)
        if not curl(u, sc, 40):
            continue
        try:
            im = Image.open(sc)
            im.load()
            if min(im.size) < x.min:
                raise ValueError("za małe")
            im.convert("RGB").save(sc if plik.endswith(".jpg") else sc, quality=92)
        except Exception:
            os.remove(sc) if os.path.exists(sc) else None
            continue
        g = cv2.imread(sc, cv2.IMREAD_GRAYSCALE)
        c = sift.detectAndCompute(cv2.resize(g, (400, int(400 * g.shape[0] / g.shape[1]))), None)
        dup = False
        for k in znane:
            if c[1] is None or k[1] is None or len(c[0]) < 10 or len(k[0]) < 10:
                continue
            dobre = [a for a, b in (m for m in bf.knnMatch(c[1], k[1], k=2) if len(m) == 2) if a.distance < 0.7 * b.distance]
            if len(dobre) >= 25:
                dup = True
                break
        if dup:
            os.remove(sc)
            continue
        znane.append(c)
        lista.append({"plik": plik, "strona": strona, "url": u, "wymiary": list(im.size)})
        nowe += 1
    t = twarze([os.path.join(x.cel, z["plik"]) for z in lista])
    for z in lista:
        z["twarze"] = t.get(os.path.join(x.cel, z["plik"]), z.get("twarze", 0))
    json.dump(lista, open(lista_p, "w"), ensure_ascii=False, indent=1)
    # arkusz
    kol, w, h = 6, 300, 330
    ark = Image.new("RGB", (kol * w, max(1, (len(lista) + kol - 1) // kol) * h), "white")
    r = ImageDraw.Draw(ark)
    for i, z in enumerate(lista):
        try:
            im = Image.open(os.path.join(x.cel, z["plik"])).convert("RGB")
            im.thumbnail((w - 8, h - 36))
            ark.paste(im, ((i % kol) * w + 4, (i // kol) * h + 30))
        except Exception:
            pass
        r.text(((i % kol) * w + 4, (i // kol) * h + 4), f"{z['plik']}  {z['wymiary'][0]}x{z['wymiary'][1]}", fill="black")
        r.text(((i % kol) * w + 4, (i // kol) * h + 16), f"twarze: {z['twarze']}", fill="red" if z["twarze"] != 1 else "green")
    ark.save(os.path.join(x.cel, "arkusz.jpg"), quality=85)
    print(f"✓ nowych zdjęć: {nowe}, razem: {len(lista)}; arkusz: {os.path.join(x.cel, 'arkusz.jpg')} (Read), lista: {lista_p}")
    if len(lista) < 15:
        print("  Mało. Daj więcej stron: różne mecze, relacje, galerie klubu, wywiady (WebSearch z różnymi hasłami).")


if __name__ == "__main__":
    main()
