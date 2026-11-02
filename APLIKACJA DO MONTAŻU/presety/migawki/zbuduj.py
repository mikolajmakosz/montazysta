"""Buduje przebitkę w stylu MIGAWKI: kadruje zdjęcia pod twarz i zapisuje gotowy plik przebitki.

Każde zdjęcie dostaje twarz w tym samym miejscu i tej samej wielkości (jak we wzorze: środek twarzy
na 50% szerokości, szerokość twarzy 22,5% wysokości kadru), dlatego przeskoki wyglądają jak jedna postać,
a nie losowe zdjęcia. Twarz znajduje Apple Vision. Wysokość twarzy jest wspólna dla serii: 52% jak we wzorze,
a gdy zdjęcia nie pozwalają, wyżej/większa — ale zawsze jednakowo dla całej serii i zawsze na środku
szerokości. Brakujące kawałki kadru (twarz przy krawędzi, mało miejsca nad głową) dobudowuje gładkim
przedłużeniem tła. Nametag stoi nad najwyższą głową serii (maska sylwetki Apple Vision).
NIE przerabiaj zdjęć przed skryptem (żadnych własnych kadrów z rozmytym tłem): skrypt wyrówna je po
twarzy, ale ostry prostokąt zdjęcia wyląduje krzywo na tle (ESSAM, 31.10).
Zdjęcia, których nie da się tak ustawić (poziome, twarz przy krawędzi, za mała rozdzielczość), są pomijane.

Użycie (z folderu projektu, czasy w czasie NAGRANIA jak w plan.json):
  python3 zbuduj.py --projekt MONTAZ_HF --nazwa wstep_lewy --uklad broll --podpis "Lewy" \
      --start 12.30 --koniec 15.60 [--glowne-od 14.27] [--bez-blysku] [--bez-dzwieku] [--wyglad czysty] \
      --glowne assets/materialy/lewy_puchar.jpg assets/materialy/lewy1.jpg assets/materialy/lewy2.jpg ...

  --glowne       zdjęcie, na którym montaż się zatrzymuje (najazd + jazda w bok)
  pozostałe      zdjęcia do przeskoków, w tej kolejności (zapętlają się, gdy jest ich mniej niż miejsc)
  --glowne-od    kiedy wchodzi główne zdjęcie; domyślnie 1,33 s przed końcem jak we wzorze.
                 Skrypt przesuwa je do najbliższego przeskoku (rytm co 4 klatki).
Wypisuje wpis do "przebitki" w plan.json i ostrzeżenia o zdjęciach, które trzeba wymienić.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageFilter, ImageOps

TU = os.path.dirname(os.path.abspath(__file__))
F = 1 / 24
DOBUDOWA = {"gora": 0.30, "dol": 0.10, "bok": 0.25}   # ile kadru wolno dobudować gładkim przedłużeniem tła
MAX_POWIEKSZENIE = 3.0
FACE_X, FACE_W = 0.50, 0.225      # pomiar wzoru (10 klatek): środek twarzy 50% szer. i 52% wys., szerokość 22,5% wys.


def twarze(sciezki):
    binarka = os.path.join(TU, "twarz_zdjecie")
    if not os.path.exists(binarka):
        subprocess.run(["swiftc", "-O", os.path.join(TU, "twarz_zdjecie.swift"), "-o", binarka], check=True)
    wyj = subprocess.run([binarka, *sciezki], capture_output=True, text=True, check=True).stdout
    return {d["plik"]: d for d in json.loads(wyj)}


def os_czasu(plan_sciezka):
    """Czas nagrania → czas filmu po cięciach (jak klasa Os w zbuduj_rolke.py)."""
    if not os.path.exists(plan_sciezka):
        return lambda t: t
    seg, w = [], 0.0
    for s in json.load(open(plan_sciezka, encoding="utf-8"))["segmenty"]:
        seg.append((s["od"], s["do"], w))
        w += s["do"] - s["od"]

    def f(t):
        for od, do, ww in seg:
            if od - 0.05 <= t <= do + 0.05:
                return ww + min(max(t, od), do) - od
        sys.exit(f"✗ czas {t} jest poza segmentami planu")
    return f


def z_powrotem(t_film, plan_sciezka, wzor):
    """Czas filmu → czas nagrania w tym samym segmencie co `wzor` (do zapisania {{t:…}})."""
    if not os.path.exists(plan_sciezka):
        return t_film
    w = 0.0
    for s in json.load(open(plan_sciezka, encoding="utf-8"))["segmenty"]:
        d = s["do"] - s["od"]
        if w - 1e-6 <= t_film <= w + d + 1e-6:
            return s["od"] + t_film - w
        w += d
    return wzor


def twarz(d):
    """Środek, szerokość największej twarzy i czubek głowy (w szerokościach twarzy nad środkiem)."""
    t = d["twarze"][0]
    fx, fy, fw = t["x"] + t["w"] / 2, t["y"] + t["h"] / 2, t["w"]
    return fx, fy, fw, ((fy - t["glowa"]) / fw if "glowa" in t else 1.2)


def braki(d, fw_t, y_t, W, H):
    """Skala i ile kadru W×H trzeba dobudować (góra, dół, lewo, prawo, w px), żeby twarz miała
    szerokość fw_t i środek dokładnie w (W/2, y_t)."""
    fx, fy, fw, _ = twarz(d)
    s = fw_t / fw
    ox, oy = W / 2 - fx * s, y_t - fy * s
    return s, max(oy, 0), max(H - (oy + d["h"] * s), 0), max(ox, 0), max(W - (ox + d["w"] * s), 0)


def czemu_nie(d, fw_t, y_t, W, H, limit):
    """Powód, dla którego zdjęcie nie pasuje do serii (None = pasuje)."""
    s, g, dl, l, p = braki(d, fw_t, y_t, W, H)
    if s > MAX_POWIEKSZENIE:
        return f"za mała rozdzielczość (powiększenie ×{s:.1f})"
    if l > DOBUDOWA["bok"] * W or p > DOBUDOWA["bok"] * W:
        return f"twarz przy krawędzi zdjęcia: do środka brakuje {max(l, p) / W:.0%} szerokości kadru"
    if g > DOBUDOWA["gora"] * H:
        return f"za mało miejsca nad głową (brakuje {g / H:.0%} kadru)"
    if dl > DOBUDOWA["dol"] * H:
        return f"zdjęcie urywa się pod twarzą (brakuje {dl / H:.0%} kadru na dole)"
    if y_t - twarz(d)[3] * fw_t < limit:
        return "głowa za wysoko, wchodziłaby na nametag"
    return None


def wybierz_serie(dane, W, H, z_tagiem):
    """Jedna wielkość i wysokość twarzy dla całej serii (tak nic nie skacze) + miejsce nametagu.
    Twarz zawsze na środku szerokości. Wielkość od wzoru (22,5% wysokości kadru) do 42%, wysokość
    od 52% (wzór) w górę. Wygrywa ustawienie, przy którym pasuje najwięcej zdjęć, przy remisie
    bliższe wzoru. Główne zdjęcie (dane[0]) musi pasować zawsze. Zwraca (fw, y, dol_tagu, indeksy) albo None."""
    u = round(H / 160)
    limit = 0.025 * H + 11 * u + 0.045 * H if z_tagiem else 0.0   # najwyższy dopuszczalny czubek głowy
    najlepsza = None
    for krok in range(9):
        fw_t = FACE_W * (1 + 0.1 * krok) * H
        for proc in range(52, 21, -1):
            y = proc / 100 * H
            ok = [i for i, d in enumerate(dane) if czemu_nie(d, fw_t, y, W, H, limit) is None]
            if not ok or ok[0] != 0:
                continue
            if najlepsza is None or len(ok) > len(najlepsza[3]):
                dol = (min(y - twarz(dane[i])[3] * fw_t for i in ok) - 0.045 * H) / H
                najlepsza = (fw_t, y, dol, ok)
    return najlepsza, limit


def wypelnij(ostre, ox, oy, CW, CH):
    """Kładzie zdjęcie na płótnie CW×CH w (ox, oy). Brakujące kawałki płótna dobudowuje gładkim
    przedłużeniem kolorów z krawędzi zdjęcia (mocno rozmytym, dalej od zdjęcia coraz bardziej w średni
    kolor), a przy krawędzi zdjęcie miękko w nie przechodzi. Bez ostrych prostokątów i bez odbić."""
    ox, oy = round(ox), round(oy)
    w, h = ostre.size
    x0, y0 = max(-ox, 0), max(-oy, 0)
    x1, y1 = min(w, CW - ox), min(h, CH - oy)
    a = np.asarray(ostre.crop((x0, y0, x1, y1)), dtype=np.float32)
    L, T = ox + x0, oy + y0
    R, B = CW - (L + a.shape[1]), CH - (T + a.shape[0])
    if L == T == R == B == 0:
        return Image.fromarray(a.astype(np.uint8))
    pad = np.pad(a, ((T, B), (L, R), (0, 0)), mode="edge")
    rozm = np.asarray(Image.fromarray(pad.astype(np.uint8)).filter(ImageFilter.GaussianBlur(45)), dtype=np.float32)
    yy, xx = np.arange(CH)[:, None], np.arange(CW)[None, :]
    na_zew = np.maximum(np.maximum(np.maximum(T - yy, yy - (CH - B - 1)), 0),
                        np.maximum(np.maximum(L - xx, xx - (CW - R - 1)), 0))      # odległość od zdjęcia
    sredni = a.reshape(-1, 3).mean(0)
    alfa = np.clip(na_zew / 600, 0, 0.75)[..., None]
    zew = rozm * (1 - alfa) + sredni * alfa
    # szew: 120 px w głąb zdjęcia od każdej dobudowanej strony
    w_glab = np.full((CH, CW), 1e9, dtype=np.float32)
    if T: w_glab = np.minimum(w_glab, np.broadcast_to(yy - T, (CH, CW)))
    if B: w_glab = np.minimum(w_glab, np.broadcast_to((CH - B - 1) - yy, (CH, CW)))
    if L: w_glab = np.minimum(w_glab, np.broadcast_to(xx - L, (CH, CW)))
    if R: w_glab = np.minimum(w_glab, np.broadcast_to((CW - R - 1) - xx, (CH, CW)))
    m = np.clip(w_glab / 120, 0, 1)[..., None]
    wew = pad * m + rozm * (1 - m)
    wynik = np.where((na_zew > 0)[..., None], zew, wew)
    return Image.fromarray(np.clip(wynik, 0, 255).astype(np.uint8))


def kadruj(zrodlo, d, fw_t, y_t, W, H, cel, margines=1.0):
    """Kadr W×H (× margines dookoła): twarz szerokości fw_t, środek dokładnie w (50%, y_t)."""
    im = ImageOps.exif_transpose(Image.open(zrodlo)).convert("RGB")
    fx, fy, fw, _ = twarz(d)
    s = fw_t / fw
    CW, CH = round(W * margines), round(H * margines)
    dx, dy = (CW - W) / 2, (CH - H) / 2                          # kadr filmu w środku płótna
    ox, oy = dx + W / 2 - fx * s, dy + y_t - fy * s
    ostre = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    wypelnij(ostre, ox, oy, CW, CH).save(cel, quality=92)
    uwagi = []
    _, g, dl, l, p = braki(d, fw_t, y_t, W, H)
    boki = [f"{n} {v:.0%}" for n, v in (("góra", g / H), ("dół", dl / H), ("lewo", l / W), ("prawo", p / W)) if v > 0.02]
    if boki:
        uwagi.append("dobudowane tło (gładkie przedłużenie): " + ", ".join(boki))
    if s > 1.8:
        uwagi.append(f"powiększenie ×{s:.1f}, będzie trochę miękko")
    return uwagi


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--projekt", required=True, help="folder MONTAZ_HF")
    a.add_argument("--nazwa", required=True)
    a.add_argument("--uklad", choices=["broll", "division"], default="broll")
    a.add_argument("--podpis", default="")
    a.add_argument("--start", type=float, required=True)
    a.add_argument("--koniec", type=float, required=True)
    a.add_argument("--glowne", required=True)
    a.add_argument("--glowne-od", type=float)
    a.add_argument("--bez-blysku", action="store_true")
    a.add_argument("--bez-dzwieku", action="store_true")
    a.add_argument("--wyglad", choices=["analog", "czysty"], default="analog")
    a.add_argument("zdjecia", nargs="+")
    x = a.parse_args()

    proj = os.path.abspath(x.projekt)
    abs_ = lambda p: p if os.path.isabs(p) else os.path.join(proj, p)
    W, H = 1080, (960 if x.uklad == "division" else 1920)
    folder = os.path.join(proj, "assets", "migawki", x.nazwa)
    os.makedirs(folder, exist_ok=True)
    for n in os.listdir(folder):            # zdjęcia z poprzedniego budowania tej przebitki
        if n.endswith(".jpg"):
            os.remove(os.path.join(folder, n))

    wszystkie = [abs_(p) for p in [x.glowne, *x.zdjecia]]
    for p in wszystkie:
        if not os.path.exists(p):
            sys.exit(f"✗ brak pliku {p}")
    tw = twarze(wszystkie)
    zle, kand = [], []                     # kand: (indeks, ścieżka, dane Vision)
    for i, p in enumerate(wszystkie):
        d, nazwa = tw[p], os.path.basename(p)
        if not d.get("twarze"):
            if i == 0:
                sys.exit(f"✗ główne zdjęcie {nazwa}: nie widać twarzy, wybierz inne")
            zle.append(f"{nazwa}: nie widać twarzy → POMINIĘTE")
            continue
        if len(d["twarze"]) > 1 and d["twarze"][1]["w"] > 0.6 * d["twarze"][0]["w"]:
            zle.append(f"{nazwa}: dwie podobne twarze, sprawdź, czy kadr trafił w dobrą osobę")
        kand.append((i, p, d))
    wyb, limit = wybierz_serie([k[2] for k in kand], W, H, bool(x.podpis))
    if wyb is None:
        fw0, y0 = FACE_W * H, 0.52 * H
        sys.exit(f"✗ główne zdjęcie ({os.path.basename(kand[0][1])}) się nie nadaje: "
                 f"{czemu_nie(kand[0][2], fw0, y0, W, H, limit)}. Wybierz inne (twarz dobrze widoczna, miejsce nad głową).")
    fw_t, y_t, tag_dol, wybrane = wyb
    twarz_y = y_t / H
    sciezki = []
    for j, (i, p, d) in enumerate(kand):
        nazwa = os.path.basename(p)
        if j not in wybrane:
            zle.append(f"{nazwa}: {czemu_nie(d, fw_t, y_t, W, H, limit)} → POMINIĘTE")
            continue
        cel = os.path.join(folder, "glowne.jpg" if i == 0 else f"{len(sciezki) + 1:02d}.jpg")
        for u in kadruj(p, d, fw_t, y_t, W, H, cel, margines=1.4 if i == 0 else 1.0):
            zle.append(f"{nazwa}: {u}")
        if i == 0:
            gl_rel = os.path.relpath(cel, proj)
        else:
            sciezki.append(os.path.relpath(cel, proj))
    if len(sciezki) < 3:
        sys.exit("✗ za mało zdjęć do przeskoków (" + str(len(sciezki)) + ", potrzeba min. 3, najlepiej 6–8):\n  " +
                 "\n  ".join(zle) + "\n  Dobierz inne zdjęcia (jedna osoba, twarz dobrze widoczna). Nie przerabiaj zdjęć sam.")

    # moment głównego zdjęcia: w rytmie przeskoków (jak w szablonie), domyślnie 32 klatki przed końcem
    plan = os.path.join(proj, "plan.json")
    t = os_czasu(plan)
    T0, T1 = t(x.start), t(x.koniec)
    D = T1 - T0
    s1 = (2 * F if not x.bez_blysku else 0) + (3 if not x.bez_blysku else 4) * F
    chce = (t(x.glowne_od) - T0) if x.glowne_od is not None else D - 32 * F
    k = max(round((min(chce - F, D - 3 * F) - s1) / (4 * F)), 0)
    G = s1 + 4 * F * k
    if D - (G + F) < 0.6:
        zle.append(f"główne zdjęcie stoi tylko {D - G - F:.2f} s — wydłuż przebitkę albo wcześniej --glowne-od")
    glowne_od = round(z_powrotem(T0 + G + F, plan, x.koniec), 3)

    # dźwięki wspólne → assets/style (serwer też je tam kopiuje)
    styl = os.path.join(proj, "assets", "style")
    os.makedirs(styl, exist_ok=True)
    for n in ("migawki_tiki_blysk.wav", "migawki_tiki.wav", "migawki_glowne.wav"):
        zr = os.path.join(TU, "..", "_wspolne", n)
        if os.path.exists(zr):
            shutil.copy(zr, os.path.join(styl, n))

    html = open(os.path.join(TU, "szablon.html"), encoding="utf-8").read()
    js = lambda v: json.dumps(v, ensure_ascii=False)
    zam = [
        ("{{t:START}}", f"{{{{t:{x.start}}}}}"), ("{{t:KONIEC}}", f"{{{{t:{x.koniec}}}}}"),
        ("{{t:GLOWNE}}", f"{{{{t:{glowne_od}}}}}"),
        ('const uklad = "broll";', f"const uklad = {js(x.uklad)};"),
        ('const podpis = "Lewy";', f"const podpis = {js(x.podpis)};"),
        ('        "assets/migawki/PRZYKLAD/01.jpg",\n', "".join(f"        {js(s)},\n" for s in sciezki)),
        ('const glowne = "assets/migawki/PRZYKLAD/glowne.jpg";', f"const glowne = {js(gl_rel)};"),
        ("const blysk_na_starcie = true;", f"const blysk_na_starcie = {'false' if x.bez_blysku else 'true'};"),
        ('const wyglad = "analog";', f"const wyglad = {js(x.wyglad)};"),
        ("const tag_dol = 0.281;", f"const tag_dol = {tag_dol:.3f};"),
    ]
    for stare, nowe in zam:
        if stare not in html:
            sys.exit(f"✗ szablon zmieniony, nie ma: {stare}")
        html = html.replace(stare, nowe)
    if x.bez_blysku:
        html = html.replace("migawki_tiki_blysk.wav", "migawki_tiki.wav")
    if x.bez_dzwieku:
        html = "\n".join(l for l in html.split("\n") if "<audio " not in l)
    os.makedirs(os.path.join(proj, "przebitki"), exist_ok=True)
    wyj = os.path.join(proj, "przebitki", f"{x.nazwa}.html")
    open(wyj, "w", encoding="utf-8").write(html)

    petla = " (zdjęcia się zapętlają)" if len(sciezki) < k + 1 else ""
    print(f"✓ {os.path.relpath(wyj, proj)}: {k + 1} zdjęć w przeskokach co 1/6 s z {len(sciezki)} plików{petla}")
    print(f"  twarz: środek na 50% szerokości i {twarz_y:.0%} wysokości, szerokość {fw_t / H:.1%} wysokości kadru "
          f"(wzór: 52% i 22,5%) — tak samo na każdym zdjęciu")
    print(f"  główne zdjęcie od {glowne_od} (czas nagrania), stoi {D - G - F:.2f} s")
    print("  wpis do plan.json → przebitki:")
    print("  " + js({"od": x.start, "do": x.koniec, "html": f"przebitki/{x.nazwa}.html", "z": 2}))
    if zle:
        print("⚠ do sprawdzenia / wymiany:")
        for z in zle:
            print("  - " + z)


if __name__ == "__main__":
    main()
