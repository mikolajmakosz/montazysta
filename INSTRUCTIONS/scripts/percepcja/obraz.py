"""Oczy montażu: co jest w każdym ujęciu filmu (b-roll, zwiastun, nagranie), lokalnie w OpenCV, koszt 0 zł.

  python3 obraz.py WIDEO [--od S --do S] [--fps 6] [--json wynik.json] [--arkusz arkusz.jpg] [--tekst]

1.12.2026 (ZASADY GETAFE): b-roll treningu miał „momenty wywiadów”, a kadr 9:16 ze środka pokazywał pustą
murawę i siatkę bramki zamiast piłkarzy. Ten skrypt dla każdego ujęcia mierzy:

  • granice ujęcia (cięcia w materiale, z różnicy histogramów kolorów),
  • czarne pasy (letterbox) — przycinaj je, zanim zrobisz 9:16,
  • ostrość (wariancja Laplasjanu; „nieostre”, gdy wyraźnie poniżej mediany materiału),
  • ruch (optical flow Farnebäcka): ruch_kamery (przesunięcie całego obrazu) i ruch_akcji (to, co rusza się
    względem kamery, czyli ludzie/piłka),
  • twarz: największa twarz w kadrze (udział w kadrze) — duża, nieruchoma twarz = WYWIAD / gadająca głowa,
  • srodek_akcji_x: gdzie w poziomie dzieje się ruch (0–1) → kadr_9x16_x: lewy brzeg wycinka 9:16 w pikselach
    źródła (po obcięciu pasów), osobno dla początku i końca ujęcia, gdy akcja jedzie w bok,
  • etykieta: akcja / wywiad / pusty kadr / spokojne / nieostre — do wyboru b-rolli.
Arkusz (--arkusz): środkowa klatka każdego ujęcia z numerem, czasem, etykietą i ramką 9:16 — obejrzyj go
(Read), zanim weźmiesz ujęcie do filmu.
"""
import argparse
import json
import os
import subprocess
import tempfile

import cv2
import numpy as np


def klatki(wideo, od, do, fps, szer=320):
    """Klatki z ffmpeg (szybki seek), skala do szer px, BGR."""
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                         "stream=width,height:format=duration", "-of", "json", wideo], capture_output=True, text=True)
    info = json.loads(pr.stdout)
    W, H = info["streams"][0]["width"], info["streams"][0]["height"]
    dl = float(info["format"]["duration"])
    od = od or 0.0
    do = min(do or dl, dl)
    h = int(round(H * szer / W / 2)) * 2
    pol = ["ffmpeg", "-v", "error", "-ss", f"{od:.3f}", "-t", f"{do - od:.3f}", "-i", wideo,
           "-vf", f"fps={fps},scale={szer}:{h}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    surowe = subprocess.run(pol, capture_output=True).stdout
    n = len(surowe) // (szer * h * 3)
    ramki = np.frombuffer(surowe[:n * szer * h * 3], dtype=np.uint8).reshape(n, h, szer, 3)
    czasy = [od + k / fps for k in range(n)]
    return ramki, czasy, (W, H), od, do


def pasy(ramki):
    """Czarne pasy góra/dół (letterbox) jako ułamki wysokości."""
    szare = ramki.mean(axis=(0, 3))                     # średnia jasność wiersz × kolumna przez cały materiał
    wiersze = szare.mean(axis=1)
    ciemne = wiersze < 18
    g = 0
    while g < len(ciemne) and ciemne[g]:
        g += 1
    d = len(ciemne)
    while d > g and ciemne[d - 1]:
        d -= 1
    return g / len(wiersze), d / len(wiersze)


def ciecia(ramki):
    """Granice ujęć: skok różnicy klatek (≥ 2,5× mediany sąsiedztwa i ≥ 30) albo spadek korelacji
    histogramów HSV poniżej 0,5. Skalibrowane na zwiastunie Getafe (wszystkie cięcia trafione, 0 fałszywych)."""
    roz, kor, prev, hp = [0.0], [1.0], None, None
    for r in ramki:
        g = cv2.resize(cv2.cvtColor(r, cv2.COLOR_BGR2GRAY), (64, 36)).astype(float)
        hsv = cv2.cvtColor(r, cv2.COLOR_BGR2HSV)
        h = cv2.calcHist([hsv], [0, 1], None, [32, 16], [0, 180, 0, 256])
        h = cv2.normalize(h, h).flatten()
        if prev is not None:
            roz.append(float(np.abs(g - prev).mean()))
            kor.append(float(cv2.compareHist(hp, h, cv2.HISTCMP_CORREL)))
        prev, hp = g, h
    granice = [0]
    for k in range(1, len(ramki)):
        sas = roz[max(1, k - 6):k] + roz[k + 1:k + 7]
        med = float(np.median(sas)) if sas else 0.0
        if ((roz[k] >= 30 and roz[k] >= 2.5 * med) or kor[k] < 0.5) and k - granice[-1] >= 2:
            granice.append(k)
    granice.append(len(ramki))
    return list(zip(granice[:-1], granice[1:]))


TU = os.path.dirname(os.path.abspath(__file__))


def twarze(obrazy):
    """Największa twarz na każdej klatce (Apple Vision; OpenCV 5 nie ma już kaskad Haara)."""
    bin_ = os.path.join(TU, "twarze")
    if not os.path.exists(bin_) or os.path.getmtime(bin_) < os.path.getmtime(bin_ + ".swift"):
        subprocess.run(["swiftc", "-O", bin_ + ".swift", "-o", bin_], check=True, capture_output=True)
    with tempfile.TemporaryDirectory() as kat:
        pliki = []
        for k, o in enumerate(obrazy):
            p = os.path.join(kat, f"{k}.png")
            cv2.imwrite(p, o)
            pliki.append(p)
        r = subprocess.run([bin_] + pliki, capture_output=True, text=True)
    try:
        return [d["twarz"] for d in json.loads(r.stdout)]
    except ValueError:
        return [0.0] * len(obrazy)


def ujecie(ramki, g0, g1):
    szare = [cv2.cvtColor(r, cv2.COLOR_BGR2GRAY) for r in ramki[g0:g1]]
    ostr = float(np.median([cv2.Laplacian(s, cv2.CV_64F).var() for s in szare]))
    kam, akc, xs = [], [], []
    for a, b in zip(szare[:-1], szare[1:]):
        fl = cv2.calcOpticalFlowFarneback(a, b, None, 0.5, 3, 15, 3, 5, 1.2, 0)
        med = np.median(fl.reshape(-1, 2), axis=0)
        kam.append(float(np.hypot(*med)))
        wzgl = np.hypot(fl[..., 0] - med[0], fl[..., 1] - med[1])
        akc.append(float(np.percentile(wzgl, 90)))
        kol = wzgl.sum(axis=0)
        if kol.sum() > 1e-6:
            xs.append(float((kol * np.arange(len(kol))).sum() / kol.sum() / len(kol)))
    probki = ramki[g0:g1][:: max(1, (g1 - g0) // 3)][:3]
    twarz = float(max(twarze(list(probki)) or [0.0]))
    pol = max(1, len(xs) // 3)
    return {"ostrosc": round(ostr, 1), "ruch_kamery": round(float(np.median(kam)) if kam else 0, 2),
            "ruch_akcji": round(float(np.median(akc)) if akc else 0, 2), "twarz": round(twarz, 3),
            "srodek_akcji_x": [round(float(np.median(xs[:pol])), 3), round(float(np.median(xs[-pol:])), 3)]
            if xs else [0.5, 0.5]}


def analiza(wideo, od=None, do=None, fps=12):
    ramki, czasy, (W, H), od, do = klatki(wideo, od, do, fps)
    if not len(ramki):
        raise SystemExit("✗ nie odczytałem klatek")
    g, d = pasy(ramki)
    y0, y1 = int(g * H), int(d * H)
    aktywne_h = y1 - y0
    szer_916 = aktywne_h * 9 / 16
    ujecia = []
    bez_pasow = ramki[:, int(g * ramki.shape[1]):max(int(d * ramki.shape[1]), int(g * ramki.shape[1]) + 2)]
    for k, (a, b) in enumerate(ciecia(bez_pasow)):
        m = ujecie(bez_pasow, a, b) \
            if b - a >= 2 else {"ostrosc": 0, "ruch_kamery": 0, "ruch_akcji": 0, "twarz": 0, "srodek_akcji_x": [.5, .5]}
        m.update({"nr": k + 1, "od": round(czasy[a], 2), "do": round(czasy[b - 1] + 1 / fps, 2)})
        m["kadr_9x16_x"] = [int(min(max(x * W - szer_916 / 2, 0), W - szer_916)) for x in m["srodek_akcji_x"]]
        ujecia.append(m)
    ostr_med = float(np.median([u["ostrosc"] for u in ujecia])) or 1.0
    akc = [u["ruch_akcji"] for u in ujecia]
    akc_med = float(np.median(akc)) if akc else 0
    for u in ujecia:
        if u["do"] - u["od"] < 0.25:
            u["etykieta"] = "błysk (za krótkie)"
        elif u["ostrosc"] < ostr_med * 0.35:
            u["etykieta"] = "nieostre"
        elif u["twarz"] >= 0.025 or (u["twarz"] >= 0.02 and u["ruch_akcji"] < max(akc_med, 1.0)):
            # duża twarz = ktoś mówi do kamery albo zbliżenie na twarz; gestykulacja daje „ruch”, ale to nie gra
            u["etykieta"] = "wywiad / gadająca głowa"
        elif u["ruch_akcji"] >= max(akc_med * 1.2, 1.5):
            u["etykieta"] = "akcja"
        elif u["ruch_akcji"] < akc_med * 0.5 and u["twarz"] < 0.005:
            u["etykieta"] = "pusty / statyczny kadr"
        else:
            u["etykieta"] = "spokojne"
    return {"plik": wideo, "od": od, "do": round(do, 2), "rozmiar": [W, H], "pasy_px": [y0, H - y1],
            "aktywny_kadr": {"y": y0, "h": aktywne_h, "szer_9x16": int(szer_916)},
            "ffmpeg_crop_9x16": f"crop={int(szer_916)}:{aktywne_h}:X:{y0}", "ujecia": ujecia}


def arkusz(wideo, w, sciezka, szer=360):
    """Środkowa klatka każdego ujęcia z opisem i ramką 9:16."""
    W, H = w["rozmiar"]
    kafle = []
    for u in w["ujecia"]:
        t = (u["od"] + u["do"]) / 2
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", wideo, "-frames:v", "1",
                            "-vf", f"scale={szer}:-2", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True)
        h = int(round(H * szer / W / 2)) * 2
        if len(r.stdout) < szer * h * 3:
            continue
        img = np.frombuffer(r.stdout[:szer * h * 3], dtype=np.uint8).reshape(h, szer, 3).copy()
        s = szer / W
        y0, ah = int(w["aktywny_kadr"]["y"] * s), int(w["aktywny_kadr"]["h"] * s)
        x = int(np.mean(u["kadr_9x16_x"]) * s)
        cv2.rectangle(img, (x, y0), (x + int(w["aktywny_kadr"]["szer_9x16"] * s), y0 + ah), (0, 255, 255), 2)
        kol = (0, 0, 255) if u["etykieta"].startswith(("wywiad", "pusty", "nieostre", "błysk")) else (0, 200, 0)
        cv2.rectangle(img, (0, 0), (szer, 34), (0, 0, 0), -1)
        cv2.putText(img, f"#{u['nr']} {u['od']:.2f}-{u['do']:.2f}", (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42,
                    (255, 255, 255), 1)
        cv2.putText(img, f"{u['etykieta']} ruch {u['ruch_akcji']}", (4, 29), cv2.FONT_HERSHEY_SIMPLEX, 0.42, kol, 1)
        kafle.append(img)
    if not kafle:
        return
    h = max(k.shape[0] for k in kafle)
    kafle = [cv2.copyMakeBorder(k, 0, h - k.shape[0], 0, 0, cv2.BORDER_CONSTANT) for k in kafle]
    kol = 5
    while len(kafle) % kol:
        kafle.append(np.zeros_like(kafle[0]))
    wiersze = [np.hstack(kafle[i:i + kol]) for i in range(0, len(kafle), kol)]
    cv2.imwrite(sciezka, np.vstack(wiersze), [cv2.IMWRITE_JPEG_QUALITY, 80])


def tekst(w):
    out = [f"{w['plik']}: {w['rozmiar'][0]}×{w['rozmiar'][1]}, pasy {w['pasy_px']} px, "
           f"9:16 = {w['ffmpeg_crop_9x16']}"]
    for u in w["ujecia"]:
        out.append(f"#{u['nr']:>2} {u['od']:7.2f}–{u['do']:7.2f}  {u['etykieta']:<24} ruch akcji {u['ruch_akcji']:>5} "
                   f"kamery {u['ruch_kamery']:>5}  twarz {u['twarz']:.3f}  ostrość {u['ostrosc']:>7}  "
                   f"kadr 9:16 x {u['kadr_9x16_x'][0]}→{u['kadr_9x16_x'][1]}")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="Oczy montażu: ujęcia, ruch, ostrość, twarze, kadr 9:16")
    ap.add_argument("wideo")
    ap.add_argument("--od", type=float)
    ap.add_argument("--do", type=float)
    ap.add_argument("--fps", type=float, default=12)
    ap.add_argument("--json")
    ap.add_argument("--arkusz", help="zapisz JPG z klatką każdego ujęcia, etykietą i ramką 9:16")
    ap.add_argument("--tekst", action="store_true")
    a = ap.parse_args()
    w = analiza(a.wideo, a.od, a.do, a.fps)
    if a.json:
        json.dump(w, open(a.json, "w"), ensure_ascii=False, indent=1)
    if a.arkusz:
        arkusz(a.wideo, w, a.arkusz)
    print(tekst(w) if a.tekst else json.dumps(w, ensure_ascii=False))


if __name__ == "__main__":
    main()
