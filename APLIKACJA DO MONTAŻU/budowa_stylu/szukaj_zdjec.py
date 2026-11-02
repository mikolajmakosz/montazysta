"""Prawdziwe zdjęcia na wolnej licencji (Wikimedia Commons) do stylu: przedmioty, tła, faktury.

Gdy we wzorze jest sfotografowana rzecz (telewizor, gazeta, papier, pokój), styl buduje się na
PRAWDZIWYM zdjęciu, a nie na rysunku z CSS (31.10: rysowany telewizor = „tania podróbka”).

  python3 szukaj_zdjec.py --szukaj "crt television" --cel <folder stylu>/_zdjecia [--ile 30]
      → <cel>/arkusz_<hasło>.jpg (ponumerowane miniatury z licencją i wymiarami), <cel>/lista_<hasło>.json
  python3 szukaj_zdjec.py --pobierz 7 --lista <cel>/lista_<hasło>.json --jako <plik.jpg> [--szer 3000]
      → pełne zdjęcie + wpis w LICENCJA.txt obok

Tylko licencje bez opłat i zgody: domena publiczna, CC0, CC BY, CC BY-SA (BY = podpis autora w opisie
filmu; zapisuje się w LICENCJA.txt). Szukaj po angielsku, kilka haseł (np. „crt television”, „old tv
set”, „television 1990s”, „vcr”), oglądaj arkusze i wybierz zdjęcie o takim samym kącie, świetle i kadrze
jak we wzorze. Kadr obiektu z wzoru nie może być ucięty na zdjęciu.
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys
import urllib.parse

from PIL import Image, ImageDraw

UA = {"User-Agent": "Montazysta/1.0 (local style builder; mmakosz)"}
API = "https://commons.wikimedia.org/w/api.php"
DOBRE = re.compile(r"^(cc0|pd|public domain|cc by(-sa)? ?[1-4]\.0|cc by(-sa)?)", re.I)


def get(url, timeout=40):
    # curl, bo Python z python.org nie ma certyfikatów systemu (SSL: CERTIFICATE_VERIFY_FAILED)
    r = subprocess.run(["curl", "-sfL", "-m", str(timeout), "-A", UA["User-Agent"], url], capture_output=True)
    if r.returncode:
        raise RuntimeError(f"curl {r.returncode}: {url}")
    return r.stdout


def szukaj(haslo, ile):
    q = {"action": "query", "format": "json", "generator": "search", "gsrsearch": f"{haslo} filetype:bitmap",
         "gsrnamespace": 6, "gsrlimit": min(ile * 2, 100), "prop": "imageinfo",
         "iiprop": "url|size|extmetadata", "iiurlwidth": 480}
    d = json.loads(get(API + "?" + urllib.parse.urlencode(q)))
    wyniki = []
    for p in sorted(d.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0)):
        ii = (p.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata", {})
        lic = meta.get("LicenseShortName", {}).get("value", "")
        if not DOBRE.match(lic.strip()) or ii.get("width", 0) < 1000:
            continue
        autor = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "")).strip()
        wyniki.append({"tytul": p["title"], "strona": ii.get("descriptionurl"), "url": ii.get("url"),
                       "miniatura": ii.get("thumburl"), "szer": ii.get("width"), "wys": ii.get("height"),
                       "licencja": lic, "autor": autor[:120]})
        if len(wyniki) >= ile:
            break
    return wyniki


def arkusz(wyniki, plik):
    kol, w, h = 6, 300, 300
    rz = (len(wyniki) + kol - 1) // kol
    ark = Image.new("RGB", (kol * w, rz * (h + 34)), "white")
    r = ImageDraw.Draw(ark)
    for i, x in enumerate(wyniki):
        try:
            im = Image.open(io.BytesIO(get(x["miniatura"]))).convert("RGB")
            im.thumbnail((w - 6, h - 6))
            ark.paste(im, ((i % kol) * w + (w - im.width) // 2, (i // kol) * (h + 34) + 30 + (h - im.height) // 2))
        except Exception:
            pass
        r.text(((i % kol) * w + 4, (i // kol) * (h + 34) + 2), f"#{i}  {x["szer"]}x{x["wys"]}", fill="black")
        r.text(((i % kol) * w + 4, (i // kol) * (h + 34) + 15), x["licencja"][:40], fill="#555")
    ark.save(plik, quality=85)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--szukaj")
    ap.add_argument("--cel")
    ap.add_argument("--ile", type=int, default=30)
    ap.add_argument("--pobierz", type=int)
    ap.add_argument("--lista")
    ap.add_argument("--jako")
    ap.add_argument("--szer", type=int, default=3000)
    x = ap.parse_args()
    if x.szukaj:
        if not x.cel:
            sys.exit("✗ podaj --cel")
        os.makedirs(x.cel, exist_ok=True)
        wyniki = szukaj(x.szukaj, x.ile)
        if not wyniki:
            sys.exit(f"✗ nic na wolnej licencji dla „{x.szukaj}” — spróbuj innego hasła po angielsku")
        nazwa = re.sub(r"[^a-z0-9]+", "-", x.szukaj.lower()).strip("-")
        json.dump(wyniki, open(os.path.join(x.cel, f"lista_{nazwa}.json"), "w"), ensure_ascii=False, indent=1)
        arkusz(wyniki, os.path.join(x.cel, f"arkusz_{nazwa}.jpg"))
        print(f"✓ {len(wyniki)} zdjęć: {os.path.join(x.cel, f'arkusz_{nazwa}.jpg')} (obejrzyj Read), "
              f"lista: lista_{nazwa}.json")
    elif x.pobierz is not None:
        if not (x.lista and x.jako):
            sys.exit("✗ podaj --lista i --jako")
        z = json.load(open(x.lista))[x.pobierz]
        url = z["url"]
        if z["szer"] > x.szer:   # skalowana wersja z serwera Commons, żeby nie ściągać 50 MB
            url = re.sub(r"/commons/", "/commons/thumb/", url, 1) + f"/{x.szer}px-" + url.rsplit("/", 1)[1]
        dane = get(url, 120)
        Image.open(io.BytesIO(dane)).verify()
        os.makedirs(os.path.dirname(os.path.abspath(x.jako)), exist_ok=True)
        open(x.jako, "wb").write(dane)
        with open(os.path.join(os.path.dirname(os.path.abspath(x.jako)), "LICENCJA.txt"), "a", encoding="utf-8") as f:
            f.write(f"{os.path.basename(x.jako)}: {z['tytul']} — {z['autor'] or 'autor nieznany'}, {z['licencja']}, {z['strona']}\n")
        im = Image.open(x.jako)
        print(f"✓ {x.jako} {im.width}×{im.height}, {z['licencja']} (wpisane do LICENCJA.txt)")
    else:
        sys.exit("✗ --szukaj albo --pobierz")


if __name__ == "__main__":
    main()
