"""Kontrola zdjęć w przebitkach filmu — twarde zasady Mikołaja, sprawdzane po każdym montażu.

  python3 kontrola_przebitek.py <folder projektu>      → lista błędów, kod 1 gdy są

Zasady (1.11, film o Nowaku: na cały film dwa zdjęcia, wycinanka z prostymi cięciami,
zdjęcie Nowaka pod animacją obserwowania; Mikołaj: „to jest jakiś dramat”):
  1. Każda przebitka ma INNE zdjęcia. To samo zdjęcie (także przycięte, wycięte z tła, przerobione)
     nie może wrócić w innej przebitce. Rozpoznaję je po treści (punkty SIFT), nie po nazwie pliku.
  2. W jednej przebitce każde miejsce na zdjęcie = inne zdjęcie; Instax/tablica mają minimum zdjęć.
  3. Wycinanka PNG nie może być ucięta krawędzią zdjęcia z lewej, prawej ani u góry
     (prosta krawędź sylwetki = postać ucięta, z białą obwódką wygląda jak schodek).
  4. Fragment z animacją obserwowania (plan.obserwuj) to sama animacja — bez przebitki pod nią.
  5. Miniaturka filmu to nie materiał do przebitek.
  7. Na wycinance PNG jest JEDNA osoba — bohater (1.11: „widać trzech piłkarzy, a miał być sam Nowak”).
  8. Wycinanka to sama postać, bez obcych kawałków obok (3.11, JESUS: przy Jesusie zostały nogi
     trzech innych piłkarzy, bez twarzy, więc zasada 7 ich nie złapała). Osobna plama ≥ 2 % postaci = błąd.
  6. Każdy fragment B-roll/Division, któremu Mikołaj dał styl, ma przebitkę w TYM stylu. Nie wolno
     „naprawiać” braku zdjęć usuwaniem przebitek albo zmianą stylu (1.11: Claude wyrzucił tablicę,
     Instax i Gazetę, żeby kontrola przeszła). Brak zdjęć → raport i prośba o zdjęcia do Mikołaja.
  10. Mała karta pod brodą (10.11, KRAKÓW): rogi ≥ 4,5 % krótszego boku (jak w przykładach), góra karty
     ≥ 40 px pod brodą — za wysokie zdjęcie przycinamy na wysokość (object-fit: cover), szerokość zostaje.
"""
import json
import os
import re
import subprocess
import sys

import cv2
import numpy as np

# assets/zrzuty/ (8.11, BAŃKA AI): zrzuty artykułów i tabel z zrzut_artykulu.py to nie zdjęcia. Dwie tabele wyników
# (Google, Amazon) i jasny artykuł mają podobne punkty SIFT, a ten sam zrzut ma prawo wrócić (Mikołaj: „przekreślenie
# na tych dwóch Financial Statements”). Claude przez godzinę przerabiał zrzuty pod fałszywy alarm zasady 1.
POMIN = ("assets/style/", "assets/gora/", "assets/test/", "assets/zrzuty/")
MINIMUM = {"instax": 6, "tablica": 2, "migawki": 7}   # migawki 5.11 (Ronaldo): 4 zdjęcia + posąg na 13 s w kółko   # tablica: szablon bierze 2–5 zdjęć, resztę kartek wypełnia sam   # różnych zdjęć w jednej przebitce


def zdjecia_przebitki(html):
    html = re.sub(r"<!--.*?-->", "", html, flags=re.S)          # opis pól w szablonie ma przykładowe ścieżki
    html = re.sub(r"(?m)^\s*//.*$", "", html)
    sciezki = re.findall(r"assets/[^\"'()\s]+?\.(?:jpe?g|png|webp)", html, re.I)
    return list(dict.fromkeys(s for s in sciezki if not s.startswith(POMIN)))


def rodzaj(html, nazwa):
    for k in ("instax", "migawki", "tablica", "paper", "gazeta"):
        if k in nazwa.lower() or f'class="{k}' in html:
            return k
    return ""


def wczytaj(plik):
    im = cv2.imread(plik, cv2.IMREAD_UNCHANGED)
    if im is None:
        return None, None
    alfa = None
    if im.ndim == 3 and im.shape[2] == 4:
        alfa = im[..., 3]
        rgb = im[..., :3].astype(np.float32)
        a = (alfa[..., None] / 255.0)
        im = (rgb * a + 128 * (1 - a)).astype(np.uint8)
    elif im.ndim == 2:
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
    s = 900 / max(im.shape[:2])
    if s < 1:
        im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), alfa


def to_samo(c1, c2, bf):
    (k1, d1), (k2, d2) = c1, c2
    if d1 is None or d2 is None or len(k1) < 8 or len(k2) < 8:
        return False
    dobre = [a for a, b in (m for m in bf.knnMatch(d1, d2, k=2) if len(m) == 2) if a.distance < 0.7 * b.distance]
    if len(dobre) < 20:
        return False
    _, inl = cv2.findHomography(np.float32([k1[m.queryIdx].pt for m in dobre]),
                                np.float32([k2[m.trainIdx].pt for m in dobre]), cv2.RANSAC, 4.0)
    if inl is None or int(inl.sum()) < 20:
        return False
    # 5.11 (UCL): dwa terminarze (Rumunia–Polska, Polska–Szwecja) i dwie tablice wyników wychodziły jako
    # „to samo zdjęcie”: wspólna flaga, napis „Polska” i układ dawały ≥ 20 dopasowań. To samo zdjęcie (też
    # przycięte albo wycięte) ma dopasowania rozsiane po całym obrazie; wspólny element skupia je w kawałku.
    w = [m for m, ok in zip(dobre, inl.ravel()) if ok]

    def pokrycie(kp, idx):
        pts, wsz = np.float32([kp[i].pt for i in idx]), np.float32([k.pt for k in kp])
        return cv2.contourArea(cv2.convexHull(pts)) / max(cv2.contourArea(cv2.convexHull(wsz)), 1.0)
    return max(pokrycie(k1, [m.queryIdx for m in w]), pokrycie(k2, [m.trainIdx for m in w])) >= 0.25


def uciete(alfa):
    """Boki wycinanki, na których sylwetka kończy się prostą linią (kadr zdjęcia)."""
    ys, xs = np.where(alfa > 40)
    if not len(xs):
        return []
    # skrajny 1 px w pełni kryjący: naturalny brzeg (ręka, bark) jest wygładzony i dotyka ramki punktowo,
    # cięcie kadrem to prosty, twardy odcinek
    a = alfa[ys.min():ys.max() + 1, xs.min():xs.max() + 1] > 200
    boki = {"lewo": a[:, :1], "prawo": a[:, -1:], "góra": a[:1, :].T}
    zle = []
    for n, pas in boki.items():
        kol = pas.any(1)
        # najdłuższy ciągły odcinek prostej krawędzi, w proporcji do długości boku
        najd = cur = 0
        for v in kol:
            cur = cur + 1 if v else 0
            najd = max(najd, cur)
        if najd > 0.08 * len(kol):
            zle.append(n)
    return zle


OBCY_KAWALEK = 0.02   # osobna plama na wycince, w proporcji do postaci (włosy i drobinki są dużo mniejsze)


def obce_kawalki(alfa):
    """Liczba osobnych plam obok głównej postaci, każda co najmniej OBCY_KAWALEK jej powierzchni."""
    n, _, staty, _ = cv2.connectedComponentsWithStats((alfa > 40).astype(np.uint8), connectivity=8)
    pola = sorted((staty[i, cv2.CC_STAT_AREA] for i in range(1, n)), reverse=True)
    return sum(1 for p in pola[1:] if p >= OBCY_KAWALEK * pola[0]) if pola else 0


def px(css, nazwa):
    m = re.search(rf"(?<![-\w]){nazwa}\s*:\s*([\d.]+)px", css)
    return float(m.group(1)) if m else None


def male_karty(hf, plan, przebitki):
    """10.11 (KRAKÓW): karta ze zdjęciem pod brodą — Mikołaj: „rogi są za mało zaokrąglone, zobacz na przykładach”
    (w przykładach ok. 4,5 % krótszego boku, nasze miały 3 %) i „zdjęcie nachodzi na twarz — przytnij je, niech
    zajmuje szerokość, ale nie wysokość”. Karta = przebitka z #card i jednym <img>. Liczę jej wymiary z CSS
    (width/height albo max-width/max-height i rozmiar pliku), rogi z border-radius, a brodę z Vision na klatce
    nagrania pod przebitką. Góra karty ma być ≥ 40 px pod brodą (kadr bywa przybliżony do 1,1×)."""
    bledy = []
    bin_ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "presety", "migawki", "twarz_zdjecie")
    import tempfile
    tmp = tempfile.mkdtemp()
    for p in przebitki:
        h = open(os.path.join(hf, "przebitki", p["nazwa"]), encoding="utf-8").read()
        karta = re.search(r"#card\s*\{([^}]*)\}", h)
        img = re.search(r"#card img\s*\{([^}]*)\}", h)
        if not karta or not img or len(p["zdjecia"]) != 1:
            continue
        css, ccss = img.group(1), karta.group(1)
        im = cv2.imread(os.path.join(hf, p["zdjecia"][0]))
        if im is None:
            continue
        nh, nw = im.shape[:2]
        w, hh = px(css, "width"), px(css, "height")
        if not (w and hh):
            s = min((px(css, "max-width") or nw) / nw, (px(css, "max-height") or nh) / nh)
            w, hh = w or nw * s, hh or nh * s
        r = px(css, "border-radius") or 0
        if r < 0.045 * min(w, hh) - 0.5:
            bledy.append(f"{p['nazwa']}: rogi {r:.0f} px przy karcie {w:.0f}×{hh:.0f} — za mało zaokrąglone. W przykładach "
                         f"róg to ok. 4,5 % krótszego boku: daj border-radius ≥ {0.045 * min(w, hh):.0f} px")
        dol = px(ccss, "bottom")
        if dol is None or p["od"] is None:
            continue
        gora = 1920 - dol - hh
        t = (p["od"] + p["do"]) / 2
        sg = next((s for s in plan.get("segmenty", []) if s["od"] <= t <= s["do"]), None)
        if not sg:
            continue
        plik = os.path.normpath(os.path.join(hf, sg.get("zrodlo", plan.get("zrodlo", ""))))
        klatka = os.path.join(tmp, f"{len(bledy)}_{p['nazwa']}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t - sg.get('przesuniecie', 0):.3f}", "-i", plik,
                        "-frames:v", "1", "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
                        klatka], capture_output=True)
        try:
            d = json.loads(subprocess.run([bin_, klatka], capture_output=True, text=True).stdout or "[]")[0]
            tw = (d.get("twarze") or [])[0]
        except (IndexError, json.JSONDecodeError, KeyError):
            continue
        broda = tw["y"] + tw["h"]
        if gora < broda + 40:
            bledy.append(f"{p['nazwa']}: karta zaczyna się {gora:.0f} px od góry, a broda jest na {broda:.0f} px — "
                         f"zdjęcie wchodzi na twarz. Zostaw szerokość, a obniż wysokość (width + height w px, "
                         f"object-fit: cover, object-position na najważniejszy fragment) do ≤ {1920 - dol - broda - 40:.0f} px")
    return bledy


def main(folder):
    hf = os.path.join(folder, "MONTAZ_HF")
    plan = json.load(open(os.path.join(hf, "plan.json"), encoding="utf-8"))
    przebitki = []
    for pb in plan.get("przebitki", []):
        sc = os.path.join(hf, pb.get("html") or pb.get("plik") or "")
        if os.path.isfile(sc):
            html = open(sc, encoding="utf-8").read()
            przebitki.append({"nazwa": os.path.basename(sc), "od": pb.get("od"), "do": pb.get("do"),
                              "zdjecia": zdjecia_przebitki(html), "rodzaj": rodzaj(html, sc),
                              "zdarzenie": bool(re.search(r'const temat = "zdarzenie"', html))})
    bledy = []
    # 5. miniaturka jako materiał (1.11: oba „zdjęcia” Nowaka były wycinkami z miniaturki filmu)
    for p in przebitki:
        for z in p["zdjecia"]:
            if "miniaturka" in os.path.basename(z).lower():
                bledy.append(f"{p['nazwa']}: używa miniaturki filmu ({os.path.basename(z)}) jako zdjęcia")
    miniaturki = [os.path.join(folder, n) for n in os.listdir(folder) if n.lower().startswith("miniaturka") and n.lower().endswith(".png")]
    # 1–2. to samo zdjęcie po treści
    pliki = sorted({z for p in przebitki for z in p["zdjecia"]})
    sift, bf = cv2.SIFT_create(1500), cv2.BFMatcher()
    cechy, alfy = {}, {}
    for z in pliki:
        g, a = wczytaj(os.path.join(hf, z))
        if g is None:
            bledy.append(f"brak pliku {z}")
            continue
        maska = None
        if a is not None:
            maska = cv2.resize((a > 40).astype(np.uint8) * 255, (g.shape[1], g.shape[0]))
            alfy[z] = a
        cechy[z] = sift.detectAndCompute(g, maska)
    grupa = {z: z for z in cechy}

    def korzen(z):
        while grupa[z] != z:
            z = grupa[z]
        return z
    lista = list(cechy)
    for i, a in enumerate(lista):
        for b in lista[i + 1:]:
            if korzen(a) != korzen(b) and to_samo(cechy[a], cechy[b], bf):
                grupa[korzen(b)] = korzen(a)
    cm = [c for c in (sift.detectAndCompute(g, None) for g, _ in (wczytaj(m) for m in miniaturki[:3]) if g is not None)]
    z_miniaturki = [z for z in cechy if any(to_samo(cechy[z], c, bf) for c in cm)]
    if z_miniaturki:
        bledy.append(f"{', '.join(os.path.basename(z) for z in z_miniaturki)}: to wycinki z miniaturki filmu, nie prawdziwe "
                     "zdjęcia — znajdź prawdziwe zdjęcia w internecie")
    zrodla = {}
    for z in cechy:
        zrodla.setdefault(korzen(z), []).append(z)
    for r, wersje in zrodla.items():
        gdzie = [p["nazwa"] for p in przebitki if any(z in wersje for z in p["zdjecia"])]
        if len(gdzie) > 1:
            bledy.append(f"to samo zdjęcie ({', '.join(os.path.basename(w) for w in wersje)}) jest w {len(gdzie)} "
                         f"przebitkach: {', '.join(gdzie)}. Każda przebitka musi mieć INNE zdjęcia — znajdź nowe")
    for p in przebitki:
        rozne = {korzen(z) for z in p["zdjecia"] if z in cechy}
        if len(rozne) < len([z for z in p["zdjecia"] if z in cechy]):
            bledy.append(f"{p['nazwa']}: dwa pliki to to samo zdjęcie (np. oryginał i wycinka) — każde miejsce = inne zdjęcie")
        mn = MINIMUM.get(p["rodzaj"])
        if mn and len(rozne) < mn:
            bledy.append(f"{p['nazwa']} ({p['rodzaj']}): tylko {len(rozne)} różnych zdjęć, potrzeba min. {mn} "
                         "(za mało, wtedy te same twarze wracają w kółko)")
    # 3. ucięte wycinanki
    for z, a in alfy.items():
        boki = uciete(a)
        if boki:
            uzyte = [p["nazwa"] for p in przebitki if z in p["zdjecia"]]
            bledy.append(f"wycinka {os.path.basename(z)} ({', '.join(uzyte)}) jest ucięta krawędzią zdjęcia: "
                         f"{', '.join(boki)}. Ucięta postać nie wchodzi do filmu — weź zdjęcie z całą postacią w kadrze")
    # 8. obce kawałki (nogi, ręce innych piłkarzy) obok postaci
    for z, a in alfy.items():
        ile = obce_kawalki(a)
        if ile:
            uzyte = [p["nazwa"] for p in przebitki if z in p["zdjecia"]]
            bledy.append(f"wycinka {os.path.basename(z)} ({', '.join(uzyte)}) ma {ile} obce kawałki obok postaci "
                         "(np. nogi innych piłkarzy). Weź zdjęcie, na którym bohater stoi sam, i wytnij je od nowa. "
                         "Nie wymazuj kawałków prostokątami")
    # 7. jedna osoba na wycince (Vision: liczba twarzy)
    if alfy:
        import subprocess, tempfile
        bin_ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "presety", "migawki", "twarz_zdjecie")
        tmp = tempfile.mkdtemp()
        sciezki = {}
        for z in alfy:
            im = cv2.imread(os.path.join(hf, z), cv2.IMREAD_UNCHANGED)
            a = im[..., 3:4] / 255.0
            t = os.path.join(tmp, f"{len(sciezki)}.png")
            cv2.imwrite(t, (im[..., :3] * a + 255 * (1 - a)).astype(np.uint8))
            sciezki[t] = z
        try:
            wyj = json.loads(subprocess.run([bin_, *sciezki], capture_output=True, text=True).stdout or "[]")
        except json.JSONDecodeError:
            wyj = []
        for d in wyj:
            n = len(d.get("twarze") or [])
            if n > 1:
                z = sciezki[d["plik"]]
                uzyte = [p["nazwa"] for p in przebitki if z in p["zdjecia"]]
                bledy.append(f"wycinka {os.path.basename(z)} ({', '.join(uzyte)}) ma {n} osoby/twarze — na wycince ma być "
                             "SAM bohater. Weź zdjęcie, na którym jest tylko on (zbierz_zdjecia.py: „twarze: 1”)")
    # 9. tablica / Instax: bohater na kartkach (1.11: pierwsza kartka, na którą najeżdża kamera, to był stadion)
    bin_t = os.path.join(os.path.dirname(os.path.abspath(__file__)), "presety", "migawki", "twarz_zdjecie")
    for p in przebitki:
        if p["rodzaj"] not in ("tablica", "instax") or not p["zdjecia"]:
            continue
        try:
            dane = {d["plik"]: d for d in json.loads(subprocess.run([bin_t, *[os.path.join(hf, z) for z in p["zdjecia"]]],
                                                                     capture_output=True, text=True).stdout or "[]")}
        except json.JSONDecodeError:
            continue
        if p["zdarzenie"]:
            # scena o wydarzeniu: twarzy nie wymagamy, ale portrety to błąd (4.11 PZPN: żołnierze zamiast wojny)
            portrety = [os.path.basename(z) for z in p["zdjecia"]
                        if any(t["w"] >= 0.12 * (dane.get(os.path.join(hf, z)) or {}).get("w", 1)
                               for t in (dane.get(os.path.join(hf, z)) or {}).get("twarze") or [])]
            if len(portrety) * 2 > len(p["zdjecia"]):
                bledy.append(f"{p['nazwa']}: scena o wydarzeniu (temat „zdarzenie”), a na kartkach są portrety "
                             f"({', '.join(portrety)}) — pokaż samo zdarzenie (czołgi, wybuchy, zniszczenia, tłum), nie twarze")
            continue
        def ma_twarz(z):
            d = dane.get(os.path.join(hf, z)) or {}
            return any(t["w"] >= 0.035 * d.get("w", 1) for t in d.get("twarze") or [])
        if not ma_twarz(p["zdjecia"][0]):
            bledy.append(f"{p['nazwa']}: na pierwszej kartce (kamera na nią najeżdża) nie widać twarzy — ma tam być bohater, "
                         "nie stadion ani kibice")
        bez = [os.path.basename(z) for z in p["zdjecia"] if not ma_twarz(z)]
        if len(bez) * 2 > len(p["zdjecia"]):
            bledy.append(f"{p['nazwa']}: większość kartek bez twarzy ({', '.join(bez)}) — na kartkach ma być bohater")
    # 8. Gazeta: kółko markera na twarzy (presety/gazeta/twarz.py liczy z Vision; 1.11 kółko leżało obok twarzy)
    import subprocess as sp
    gt = os.path.join(os.path.dirname(os.path.abspath(__file__)), "presety", "gazeta", "twarz.py")
    for p in przebitki:
        if p["rodzaj"] != "gazeta":
            continue
        h = open(os.path.join(hf, "przebitki", p["nazwa"]), encoding="utf-8").read()
        z, k, t = (re.search(r'const zdjecie = "([^"]+)"', h), re.search(r'const kadr = "([^"]+)"', h),
                   re.search(r"const twarz = (\{[^}]+\})", h))
        if z and k and t:
            r = sp.run([sys.executable, gt, os.path.join(hf, z.group(1)), "--sprawdz", t.group(1), "--kadr", k.group(1)],
                       capture_output=True, text=True)
            if r.returncode:
                bledy.append(f"{p['nazwa']}: {(r.stdout or r.stderr).strip()[:300]} — wstaw wynik presety/gazeta/twarz.py")
    # 10. mała karta ze zdjęciem pod brodą (styl dialogowy): rogi jak w przykładach i nic na twarzy
    bledy += male_karty(hf, plan, przebitki)
    # 4. animacja obserwowania bez przebitki
    ob = plan.get("obserwuj")
    if ob and ob.get("od") is not None:
        for p in przebitki:
            if p["od"] is not None and p["od"] - 0.5 <= ob["od"] <= p["do"] + 0.5:
                bledy.append(f"{p['nazwa']}: przebitka w tym samym miejscu co animacja obserwowania. Gdy Mikołaj "
                             "prosi o swoją animację, jest TYLKO animacja — usuń przebitkę z planu")
    # 6. każdy oznaczony fragment ma swoją przebitkę w wybranym stylu
    zl_plik = os.path.join(folder, ".montaz", "zlecenie.json")
    if os.path.exists(zl_plik):
        zl = json.load(open(zl_plik, encoding="utf-8"))
        pj = os.path.join(folder, ".montaz", "projekt.json")
        reczne = json.load(open(pj, encoding="utf-8")).get("wyciete_recznie", []) if os.path.exists(pj) else []
        styl_na_rodzaj = {"tablica": "tablica", "instax": "instax", "gazeta": "gazeta", "paper": "paper", "migawki": "migawki"}
        for sg in zl.get("segmenty", []):
            if sg.get("typ") not in ("broll", "division"):
                continue
            n = int(re.sub(r"\D", "", sg.get("klip", "k1")) or 1)
            od, do = (n - 1) * 1000 + sg["od"], (n - 1) * 1000 + sg["do"]
            if ob and ob.get("od") is not None and od - 0.5 <= ob["od"] <= do + 0.5:
                continue   # fragment z animacją Mikołaja
            # fragment wycięty ręcznie albo nieobecny w montażu nie potrzebuje przebitki (1.11: kontrola
            # wymusiła przebitkę w wyciętym k7 i Claude przywrócił powtórzone zdanie)
            w_planie = sum(max(0, min(do, s_["do"]) - max(od, s_["od"])) for s_ in plan.get("segmenty", []))
            wyciete = sum(max(0, min(sg["do"], w["do"]) - max(sg["od"], w["od"])) for w in reczne if w.get("klip") == sg.get("klip"))
            if wyciete > 0.5 * (sg["do"] - sg["od"]) or (plan.get("segmenty") and w_planie < 0.3 * (do - od)):
                continue
            pokryte = [p for p in przebitki if p["od"] is not None and min(do, p["do"]) - max(od, p["od"]) > 0.5 * (do - od)]
            nazwa_stylu = ((sg.get("preset") or {}).get("nazwa") or "").lower()
            chciany = next((v for k, v in styl_na_rodzaj.items() if k in nazwa_stylu), None)
            opis = f"fragment {sg.get('klip')} „{(sg.get('tekst') or '')[:40]}…” ({sg['typ']}" + (f", styl {sg['preset']['nazwa']})" if chciany else ")")
            if not pokryte:
                bledy.append(f"{opis} nie ma przebitki. Nie usuwaj przebitek, żeby obejść brak zdjęć — napisz w raporcie, "
                             "ilu zdjęć brakuje, i poproś Mikołaja o zdjęcia")
            elif chciany and not any(p["rodzaj"] == chciany for p in pokryte):
                bledy.append(f"{opis} ma przebitkę w innym stylu ({', '.join(p['nazwa'] for p in pokryte)}). Styl wybrał Mikołaj — nie zmieniaj go")
    print(f"Przebitek: {len(przebitki)}, różnych zdjęć: {len(zrodla)} (plików: {len(cechy)})")
    if bledy:
        print("BŁĘDY:\n" + "\n".join(f"- {b}" for b in bledy))
        return 1
    print("OK: każda przebitka ma inne zdjęcia, wycinanki całe")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
