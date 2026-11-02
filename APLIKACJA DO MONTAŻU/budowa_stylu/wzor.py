"""Wzór efektu klatka po klatce: pobiera film, wycina zakres, rozkłada na wszystkie klatki i mierzy.

  python3 wzor.py --zrodlo <link albo plik> --od 2.5 --do 5.7 --cel <folder stylu>

W <cel>/wzor/:
  zrodlo.*            cały pobrany film (yt-dlp; Pinterest, Instagram, YouTube, TikTok)
  wzor.mp4            wycinek od–do z zapasem 0,3 s z każdej strony (efekt zaczyna się w 0,3 s), z dźwiękiem
  klatki/NNNN.jpg     każda klatka wycinka (szer. 360 px), numery od 0
  arkusz_NN.jpg       po 36 klatek na arkusz, podpisane „#nr  czas”
  analiza.txt         na klatkę: jasność, różnica do poprzedniej, znaczniki CIĘCIE / BIEL / CZERŃ / STOP
                      (stop = obraz stoi), plus dźwięk: początki głośnych uderzeń
Czasy w analizie liczą się od początku efektu (od = 0); zapas przed nim ma czasy ujemne.
"""
import argparse
import glob
import io
import json
import os
import shutil
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageStat, ImageChops

ZAPAS = 0.3


def run(*a, **k):
    return subprocess.run(list(a), capture_output=True, text=True, **k)


def pobierz(zrodlo, kat):
    if os.path.exists(zrodlo):
        cel = os.path.join(kat, "zrodlo" + os.path.splitext(zrodlo)[1].lower())
        shutil.copy(zrodlo, cel)
        return cel
    for f in glob.glob(os.path.join(kat, "zrodlo.*")):
        os.remove(f)
    r = run("yt-dlp", "--no-playlist", "--max-filesize", "400M", "-f", "bv*[height<=1920]+ba/b",
            "--merge-output-format", "mp4", "-o", os.path.join(kat, "zrodlo.%(ext)s"), zrodlo)
    pliki = [f for f in glob.glob(os.path.join(kat, "zrodlo.*")) if not f.endswith(".part")]
    if not pliki:
        sys.exit("✗ nie udało się pobrać filmu (yt-dlp): " + (r.stderr.strip()[-500:] or r.stdout[-500:])
                 + "\n  Poproś Mikołaja o plik wideo (nagranie ekranu) zamiast linku.")
    return pliki[0]


def info(plik):
    r = run("ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration",
            "-of", "json", plik)
    d = json.loads(r.stdout)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a, b = v["r_frame_rate"].split("/")
    return {"szer": v["width"], "wys": v["height"], "fps": float(a) / float(b),
            "dzwiek": any(s["codec_type"] == "audio" for s in d["streams"]), "dlugosc": float(d["format"]["duration"])}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zrodlo", required=True)
    ap.add_argument("--od", type=float, required=True)
    ap.add_argument("--do", type=float, required=True)
    ap.add_argument("--cel", required=True)
    x = ap.parse_args()
    if x.do <= x.od:
        sys.exit("✗ „do” musi być później niż „od”")
    kat = os.path.join(x.cel, "wzor")
    os.makedirs(kat, exist_ok=True)
    zr = pobierz(x.zrodlo, kat)
    i0 = info(zr)
    start = max(x.od - ZAPAS, 0)
    zapas_przed = x.od - start
    wzor = os.path.join(kat, "wzor.mp4")
    run("ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", zr, "-t", f"{x.do - start + ZAPAS:.3f}",
        "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", wzor)
    iw = info(wzor)
    fps = i0["fps"]
    klatki = os.path.join(kat, "klatki")
    shutil.rmtree(klatki, ignore_errors=True)
    os.makedirs(klatki)
    run("ffmpeg", "-y", "-v", "error", "-i", wzor, "-vf", "scale=360:-2", "-fps_mode", "passthrough",
        "-start_number", "0", os.path.join(klatki, "%04d.jpg"))
    pliki = sorted(glob.glob(os.path.join(klatki, "*.jpg")))
    # analiza klatek
    wiersze, poprz = [], None
    for n, f in enumerate(pliki):
        im = Image.open(f).convert("L")
        jasn = ImageStat.Stat(im).mean[0]
        roz = ImageStat.Stat(ImageChops.difference(im, poprz)).mean[0] if poprz else 0.0
        t = n / fps - zapas_przed
        znaczniki = []
        if roz > 25:
            znaczniki.append("CIĘCIE/BŁYSK")
        if jasn > 235:
            znaczniki.append("BIEL")
        if jasn < 18:
            znaczniki.append("CZERŃ")
        if poprz and roz < 0.6:
            znaczniki.append("stop")
        wiersze.append(f"#{n:4d}  t={t:+7.3f}s  jasność={jasn:6.1f}  różnica={roz:5.1f}  {' '.join(znaczniki)}")
        poprz = im
    # arkusze po 36 klatek
    for f in glob.glob(os.path.join(kat, "arkusz_*.jpg")):
        os.remove(f)
    w0, h0 = Image.open(pliki[0]).size
    for a in range(0, len(pliki), 36):
        sub = pliki[a:a + 36]
        kol = 9
        rz = (len(sub) + kol - 1) // kol
        ark = Image.new("RGB", (kol * w0, rz * (h0 + 22)), "white")
        r = ImageDraw.Draw(ark)
        for i, f in enumerate(sub):
            n = a + i
            xx, yy = (i % kol) * w0, (i // kol) * (h0 + 22)
            ark.paste(Image.open(f), (xx, yy + 22))
            r.text((xx + 4, yy + 4), f"#{n}  {n / fps - zapas_przed:+.3f}s", fill="black")
        ark.save(os.path.join(kat, f"arkusz_{a // 36 + 1:02d}.jpg"), quality=82)
    # dźwięk: początki uderzeń
    dzwiek = []
    if iw["dzwiek"]:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", wzor, "-ac", "1", "-ar", "22050", "-f", "wav", "-"],
                             capture_output=True).stdout
        if raw:
            wf = wave.open(io.BytesIO(raw))
            s = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(float) / 32768
            k = 220
            env = np.array([np.sqrt((s[i:i + k] ** 2).mean()) + 1e-9 for i in range(0, len(s) - k, k)])
            db = 20 * np.log10(env)
            for i in range(2, len(db)):
                if db[i] > db.max() - 18 and db[i] - db[i - 2] > 9:
                    t = i * k / 22050 - zapas_przed
                    if not dzwiek or t - dzwiek[-1] > 0.06:
                        dzwiek.append(round(t, 3))
    with open(os.path.join(kat, "analiza.txt"), "w", encoding="utf-8") as f:
        f.write(f"Źródło: {x.zrodlo}\nZakres efektu: {x.od}–{x.do} s filmu (tu t=0 to {x.od} s)\n"
                f"Oryginał: {i0['szer']}×{i0['wys']}, {fps:.3f} kl/s, dźwięk: {'tak' if iw['dzwiek'] else 'nie'}\n"
                f"Klatek w wycinku: {len(pliki)} (1 klatka = {1000 / fps:.1f} ms)\n"
                f"Uderzenia dźwięku (t): {dzwiek if dzwiek else 'brak / brak dźwięku'}\n\n")
        f.write("\n".join(wiersze) + "\n")
    print(f"✓ {wzor}\n  {len(pliki)} klatek @ {fps:.2f} kl/s, arkusze: {len(glob.glob(os.path.join(kat, 'arkusz_*.jpg')))}, "
          f"analiza: {os.path.join(kat, 'analiza.txt')}")


if __name__ == "__main__":
    main()
