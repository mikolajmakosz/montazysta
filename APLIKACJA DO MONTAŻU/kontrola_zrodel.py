"""Kontrola PRAWDZIWYCH mediów: gdy Mikołaj w opisie prosi o screen, artykuł, zdjęcie, film albo grafikę
„z internetu”, w filmie ma być prawdziwy plik z sieci, nie narysowana atrapa.

  python3 kontrola_zrodel.py <folder projektu>   → lista błędów, kod 1 gdy są

8.11.2026, BAŃKA AI i KORZYSTANIE Z AI. Claude w tle zrobił „kartę artykułu”, schemat wyborów, makietę
cennika ChatGPT i animację serwerowni zamiast prawdziwych zrzutów i nagrań, a w raporcie napisał tylko
„wrzuć pliki, podmienię”. Mikołaj: „nie użyłeś prawdziwych zdjęć z artykułów, tylko animacji. Tam ci
dokładnie wszystko opisałem w instrukcjach”.

Claude zapisuje MONTAZ_HF/zrodla.json:
  [{"prosba": "<zdanie z opisu Mikołaja>", "plik": "assets/zrzuty/google_50mld.png",
    "zrodlo": "https://… (strona, z której jest plik)", "przebitka": "przebitki/google.html"}, …]
  Plik, który Mikołaj sam wrzucił do folderu / biblioteki (ma PIERWSZEŃSTWO przed siecią): "plik":
    "assets/materialy/…", "zrodlo": "materiały Mikołaja". Same liczby bez zrzutu: "liczby": [...] zamiast "plik".
Sprawdzam: każda prośba o prawdziwe media z opisu ma wpis; plik istnieje, jest zdjęciem/wideo
(nie SVG/HTML), ma sensowny rozmiar; źródło to adres http(s); przebitka istnieje, jest w planie
i naprawdę używa tego pliku.
"""
import json
import os
import re
import subprocess
import sys

# zdania z prośbą o prawdziwe media (polski Mikołaja z dyktowania, więc szeroko)
PROSBA = re.compile(r"screen|zrzut|artyku|z internetu|w internecie|faktyczn\w* (screen|grafik|zdj|wynik|film)|"
                    r"prawdziw\w* (zdj|screen|film|grafik|nagran)|financial statement|sprawozdani|"
                    r"(jakiś|jakis|taki) film|filmik|nagranie,? jak|zdjęci\w* (z|budowan|tego|ich)", re.I)
OBRAZ = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif")
WIDEO = (".mp4", ".mov", ".webm", ".m4v")


def zdania(tekst):
    for z in re.split(r"(?<=[.!?])\s+|\n+", tekst or ""):
        if PROSBA.search(z):
            yield z.strip()


def wymiary(sc):
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream=width,height", "-of", "csv=p=0", sc], capture_output=True, text=True).stdout
        w, h = out.strip().splitlines()[0].split(",")[:2]
        return int(w), int(h)
    except Exception:
        return 0, 0


def main():
    folder = os.path.abspath(sys.argv[1])
    hf = os.path.join(folder, "MONTAZ_HF")
    projekt = json.load(open(os.path.join(folder, ".montaz", "projekt.json"), encoding="utf-8"))
    teksty = [projekt.get("opis_montazu") or "", projekt.get("notatka") or ""]
    teksty += [s.get("opis") or "" for s in projekt.get("segmenty", []) if isinstance(s, dict)]
    prosby = list(dict.fromkeys(z for t in teksty for z in zdania(t)))
    if not prosby:
        print("OK: opis nie prosi o prawdziwe media z sieci")
        return 0
    bledy = []
    sc = os.path.join(hf, "zrodla.json")
    wpisy = []
    if not os.path.exists(sc):
        bledy.append("brak MONTAZ_HF/zrodla.json — wpisz każdy prawdziwy plik z sieci: prosba, plik, zrodlo (adres "
                     "strony), przebitka")
    else:
        try:
            wpisy = json.load(open(sc, encoding="utf-8"))
        except Exception as e:
            bledy.append(f"zrodla.json nie jest poprawnym JSON-em: {e}")
    plan_sc = os.path.join(hf, "plan.json")
    plan_txt = open(plan_sc, encoding="utf-8").read() if os.path.exists(plan_sc) else ""
    for w in wpisy if isinstance(wpisy, list) else []:
        plik, zr, prz = w.get("plik", ""), w.get("zrodlo", ""), w.get("przebitka", "")
        # 9.11 (BAŃKA AI): Mikołaj chce przy Financial Statements SAME LICZBY („nie chcę zdjęć z financial
        # statements, tylko same liczby”). Wtedy wpis bez pliku: "liczby": ["…"], "zrodlo": strona z liczbami.
        if not plik and w.get("liczby"):
            nazwa = f"liczby {w['liczby']}"
            if not re.match(r"https?://", zr or ""):
                bledy.append(f"{nazwa}: brak adresu strony, z której są liczby (zrodlo)")
            prz_sc = os.path.join(hf, prz) if prz else ""
            if not prz or not os.path.exists(prz_sc):
                bledy.append(f"{nazwa}: przebitka „{prz}” nie istnieje")
            elif os.path.basename(prz) not in plan_txt:
                bledy.append(f"{nazwa}: przebitki {prz} nie ma w plan.json")
            continue
        nazwa = f"„{plik}”"
        pelna = os.path.join(hf, plik)
        # 9.11 (KRAKÓW): Mikołaj wrzucił screen Legii i zdjęcie szalików do folderu („wrzucę ci po lewej stronie”),
        # a ta kontrola zmusiła Claude'a do podmiany ich na pliki z sieci. Jego materiały mają PIERWSZEŃSTWO:
        # wpis z "zrodlo": "materiały Mikołaja" i plikiem z assets/materialy/ się liczy.
        jego = str(zr).lower().startswith(("materiały mikołaja", "materialy mikolaja")) and \
            plik.replace("\\", "/").startswith("assets/materialy/")
        if not plik or not os.path.exists(pelna):
            bledy.append(f"{nazwa}: plik nie istnieje w MONTAZ_HF")
            continue
        ext = os.path.splitext(plik)[1].lower()
        if ext not in OBRAZ + WIDEO:
            bledy.append(f"{nazwa}: to nie zdjęcie/zrzut/wideo (SVG, HTML i rysunki to atrapy, nie prawdziwe media)")
        else:
            szer, wys = wymiary(pelna)
            if max(szer, wys) < 500 and not jego:
                bledy.append(f"{nazwa}: za mały ({szer}×{wys}) — weź większy zrzut/zdjęcie")
        if not jego and not re.match(r"https?://", zr or ""):
            bledy.append(f"{nazwa}: brak adresu strony źródłowej (zrodlo; plik Mikołaja z folderu: "
                         f"\"zrodlo\": \"materiały Mikołaja\", plik w assets/materialy/)")
        prz_sc = os.path.join(hf, prz) if prz else ""
        if not prz or not os.path.exists(prz_sc):
            bledy.append(f"{nazwa}: przebitka „{prz}” nie istnieje")
        else:
            if os.path.basename(plik) not in open(prz_sc, encoding="utf-8").read():
                bledy.append(f"{nazwa}: przebitka {prz} go nie używa — wstaw prawdziwy plik do grafiki")
            if os.path.basename(prz) not in plan_txt:
                bledy.append(f"{nazwa}: przebitki {prz} nie ma w plan.json")
    if isinstance(wpisy, list) and len(wpisy) < len(prosby):
        bledy.append(f"opis prosi o prawdziwe media {len(prosby)}×, a zrodla.json ma {len(wpisy)} wpisów; każda "
                     "prośba z listy niżej potrzebuje prawdziwego pliku z sieci (zrzut_artykulu.py, "
                     "zbierz_zdjecia.py, wideo z Wikimedia Commons) — schemat/makieta w stylu Apple się NIE liczy; gdy Mikołaj "
                     "chce same liczby z prawdziwego źródła (bez zrzutu), wpis bez \"plik\": \"liczby\": [...], "
                     "\"zrodlo\": strona z liczbami, \"przebitka\"")
    print("OK" if not bledy else f"BŁĘDY: {len(bledy)}")
    for b in bledy:
        print("  ✗ " + b)
    print("Prośby o prawdziwe media w opisie:")
    for p in prosby:
        print("  • " + p[:220])
    return 1 if bledy else 0


if __name__ == "__main__":
    sys.exit(main())
