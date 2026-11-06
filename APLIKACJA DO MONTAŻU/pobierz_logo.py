"""Prawdziwe logo / ikona aplikacji po nazwie — zamiast rysowania własnych (6.11.2026).

  python3 pobierz_logo.py "Claude" <folder docelowy>              → <folder>/logo-claude.svg + kandydaci
  python3 pobierz_logo.py "Adobe Photoshop" <folder> --commons     → tylko Wikimedia Commons

Mikołaj dwa dni z rzędu: „znowu nie dałeś prawdziwych ikon” (Artcraft 5.11: rysowane kafle; Claude 6.11:
narysowana „iskra” zamiast logo Claude). Kolejność źródeł:
  1. simpleicons.org (logo marek w kolorze marki, SVG; slug = nazwa małymi literami bez spacji),
  2. Wikimedia Commons (wyszukiwanie „<nazwa> logo”, pliki .svg/.png; pobiera do 4 kandydatów).
Strona producenta (ikony aplikacji, np. getartcraft.com/images/apps/<app>/icon.webp) jest jeszcze lepsza,
gdy istnieje: sprawdź ją curl-em sam. Obejrzyj pobrane pliki (Read) i wybierz właściwy; źródło zapisuje się
w ZRODLA.txt obok.
"""
import json
import os
import re
import subprocess
import sys
import urllib.parse

UA = "Montazysta/1.0 (local video editor; logo lookup)"


def curl(url, cel=None):
    cmd = ["curl", "-sL", "-A", UA, "--max-time", "40", "-w", "%{http_code}", url]
    if cel:
        cmd[1:1] = ["-o", cel]
    r = subprocess.run(cmd, capture_output=True)
    kod = r.stdout[-3:].decode() if r.stdout else "000"
    return kod, (r.stdout[:-3] if not cel else None)


def slug(n):
    return re.sub(r"[^a-z0-9]", "", n.lower().replace("+", "plus").replace(".", "dot"))


def zapisz_zrodlo(folder, plik, skad):
    with open(os.path.join(folder, "ZRODLA.txt"), "a", encoding="utf-8") as f:
        f.write(f"{os.path.basename(plik)}: {skad}\n")


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    nazwa, folder = sys.argv[1], sys.argv[2]
    tylko_commons = "--commons" in sys.argv
    os.makedirs(folder, exist_ok=True)
    nazwa_pliku = "logo-" + re.sub(r"[^a-z0-9]+", "-", nazwa.lower()).strip("-")
    wyniki = []
    if not tylko_commons:
        for s in dict.fromkeys([slug(nazwa), slug(nazwa.split()[-1]), slug(nazwa.split()[0])]):
            cel = os.path.join(folder, nazwa_pliku + ".svg")
            kod, _ = curl(f"https://cdn.simpleicons.org/{s}", cel)
            if kod == "200" and open(cel, encoding="utf-8", errors="ignore").read(5).startswith("<svg"):
                zapisz_zrodlo(folder, cel, f"simpleicons.org/{s}")
                wyniki.append(cel)
                break
            if os.path.exists(cel):
                os.remove(cel)
    q = urllib.parse.urlencode({"action": "query", "list": "search", "srnamespace": 6, "format": "json",
                                "srsearch": f"{nazwa} logo", "srlimit": 12})
    kod, dane = curl("https://commons.wikimedia.org/w/api.php?" + q)
    tytuly = []
    if kod == "200":
        tytuly = [x["title"] for x in json.loads(dane)["query"]["search"]
                  if re.search(r"\.(svg|png)$", x["title"], re.I)]
    # najpierw pliki, których nazwa zawiera słowa z nazwy (np. „Claude AI symbol.svg”)
    slowa = [w.lower() for w in nazwa.split()]
    tytuly.sort(key=lambda t: -sum(w in t.lower() for w in slowa))
    for n, t in enumerate(tytuly[:4], 1):
        plik = t.split(":", 1)[1]
        ext = os.path.splitext(plik)[1].lower()
        cel = os.path.join(folder, f"{nazwa_pliku}-commons{n}{ext}")
        # ?width= zamienia SVG na PNG (plik .svg z PNG w środku) — szerokość tylko dla rastrów
        kod, _ = curl("https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(plik)
                      + ("" if ext == ".svg" else "?width=1024"), cel)
        if kod == "200":
            zapisz_zrodlo(folder, cel, f"Wikimedia Commons: {t}")
            wyniki.append(cel)
    if not wyniki:
        print(f"✗ nie znalazłem logo „{nazwa}” — sprawdź stronę producenta (curl) albo poproś Mikołaja o plik")
        return 1
    print("✓ pobrane (obejrzyj każde narzędziem Read i wybierz właściwe):")
    for w in wyniki:
        print("  " + w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
