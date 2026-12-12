#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generator rolki: plan.json → gotowy projekt HyperFrames (+ opcjonalnie render).

Plan opisuje CO ma się stać (cięcia, frazy ze startami słów, kolory, zdjęcia,
przybliżenia) w czasie NAGRANIA ŹRÓDŁOWEGO. Generator robi resztę:
  1. wycina segmenty ffmpegiem (rotacja z metadanych stosowana automatycznie,
     bez transpose), wyrównuje głośność jednym wzmocnieniem dla całości
     (z "wyrownaj_klipy": true w planie osobno dla każdego nagrania, żeby
     ciche i głośne klipy brzmiały tak samo);
  2. przelicza każdy czas źródła na czas filmu po cięciach;
  3. pisze kompozycje: ujecie-N.html, zdjecia.html, napisy.html, index.html;
  4. z --render: sprawdza projekt i renderuje do pliku z planu;
     z --podglad: szybki render (draft, 30 kl/s) do out/podglad.mp4.

Styl (krój, kolory, poświata, pozycje, czasy animacji) czyta z ../styl.json;
plan może nadpisać dowolną wartość kluczem "styl". Układ Division można włączyć
dla całego filmu ("styl": {"uklad": "division"}) albo dla jednego segmentu
("uklad": "division" w segmencie; "pelny" wyłącza go w segmencie).

Uruchomienie:
    python3 zbuduj_rolke.py ŚCIEŻKA/plan.json [--render | --podglad]
"""

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageFont

TU = os.path.dirname(os.path.abspath(__file__))
INSTR = os.path.dirname(TU)
HF = ["npx", "--yes", "hyperframes@0.8.193"]
# układ Division, gdy plan nie podaje własnych wartości (STYLE/DIVISION/STYL.md)
DIVISION = {"panel_y": 960, "panel_h": 960, "zrodlo_y0": 260}
# układ „karta” (5.11.2026, wzór youtube.com/shorts/UEO8euMleTk, Mikołaj: „jestem wycięty po części, ale widać
# część mojego tła”): jasne tło, nagranie w karcie z zaokrąglonymi rogami od y 1200 do dołu kadru, głowa wycięta
# z tła wystaje nad kartę, u góry grafika, napis między nimi. Wszystko zmierzone na wzorze (1080×1920):
# karta x 119–961, rogi 54 px, cień ~15% przy krawędzi zanikający w ~40 px; twarz (prostokąt Vision) ~520 px,
# jej środek (560, 1530) → czubek głowy ~110 px nad kartą; napis na ~945 px. Wejście i wyjście twardym cięciem.
APPLE_JS = os.path.join(os.path.dirname(INSTR), "APLIKACJA DO MONTAŻU", "presety", "apple", "apple.js")
# rogi „jak Apple” (5.11, styl Apple): superelipsa zamiast wycinka koła; 70 px superelipsy ≈ 54 px łuku ze wzoru
# 5.11 wieczór (ARTCRAFT): Mikołaj: „jestem za nisko, napisy na TikToku czy Instagramie będą zasłaniały mi twarz”
# → cały układ 280 px wyżej: twarz 1530→1250 (kończy się ~1490, nad opisem posta w aplikacjach), karta 1200→920,
# napis 945→680 (zmierzone: TFF 584–695 px, dwie linie do ~771, włosy od ~830); grafika w pasie y 40–560 i ma go WYPEŁNIAĆ. Napisy w karcie czarne, bez cienia („na tym tle
# napisy mogą być kompletnie czarne”).
KARTA = {"lewo": 119, "szer": 842, "gora": 920, "promien": 70, "ksztalt_rogow": "superellipse(1.6)", "tlo": "#f8f8f6",
         "cien": "0 0 38px 2px rgba(0, 0, 0, .16)",
         "twarz_px": 520, "twarz_x": 540, "twarz_y": 1250, "skala_max": 2.4, "napis_y": 680,
         "czubek_nad_karta": 110, "twarz_y_max": 1330, "napis_kolor": "#000000"}


# --------------------------------------------------------------------------
# narzędzia
# --------------------------------------------------------------------------

def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, args)], check=True)


def scal(baza, nadpis):
    wynik = dict(baza)
    for k, v in (nadpis or {}).items():
        wynik[k] = scal(baza[k], v) if isinstance(v, dict) and isinstance(baza.get(k), dict) else v
    return wynik


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Os:
    """Przelicza czas źródła na czas filmu po cięciach."""

    def __init__(self, segmenty):
        self.seg, t = [], 0.0
        for s in segmenty:
            self.seg.append((s["od"], s["do"], t))
            t += s["do"] - s["od"]
        self.dlugosc = round(t, 3)

    def __call__(self, t, luz=0.0):
        for od, do, w in self.seg:
            if od - luz <= t <= do + luz:
                return round(w + min(max(t, od), do) - od, 3)
        return None

    def koniec_segmentu(self, t, luz=0.05):
        """Czas filmu, w którym kończy się segment z czasem źródła t (None, gdy t poza segmentami)."""
        for od, do, w in self.seg:
            if od - luz <= t <= do + luz:
                return round(w + do - od, 3)
        return None

    def na_ciecie(self, t, max_s=1.5):
        """Czas z wyciętej przerwy (do max_s od cięcia) → miejsce cięcia w filmie, inaczej None.
        Aplikacja wycina pauzy także pod animacjami (3.11), więc znacznik {{t:…}} może w nią wpaść."""
        for (od1, do1, w1), (od2, _, w2) in zip(self.seg, self.seg[1:]):
            if do1 < t < od2 and min(t - do1, od2 - t) <= max_s:
                return round(w2, 3)
        return None


# --------------------------------------------------------------------------
# 1. segmenty
# --------------------------------------------------------------------------

def zmierz_lufs(segmenty, tmp):
    czesci = []
    for i, s in enumerate(segmenty):
        p = os.path.join(tmp, f"a{i}.wav")
        ffmpeg("-ss", s["_od"], "-i", s["_zrodlo"], "-t", s["do"] - s["od"],
               "-vn", "-ac", "2", "-ar", "48000", p)
        czesci.append(p)
    lista = os.path.join(tmp, "lista.txt")
    with open(lista, "w") as f:
        f.writelines(f"file '{p}'\n" for p in czesci)
    calosc = os.path.join(tmp, "calosc.wav")
    ffmpeg("-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", calosc)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", calosc, "-af",
                        "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    blok = r.stderr[r.stderr.rfind("{"):r.stderr.rfind("}") + 1]
    return float(json.loads(blok)["input_i"])


def szum_tla(plik):
    """Tło nagrania w dBFS: 5. percentyl głośności okien po 50 ms w CAŁYM pliku (ma przerwy, których
    w pociętych segmentach już nie ma), bez okien zupełnej ciszy."""
    import numpy as np
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", plik, "-vn", "-ac", "1", "-ar", "48000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(pcm, np.float32)
    n = len(x) // 2400
    rms = np.sqrt((x[:n * 2400].reshape(n, 2400).astype(np.float64) ** 2).mean(axis=1))
    rms = rms[rms > 1e-6]
    return float(20 * np.log10(np.percentile(rms, 5))) if len(rms) else -120.0


def jest_hdr(plik):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=color_transfer", "-of", "csv=p=0", plik],
                       capture_output=True, text=True)
    # csv potrafi dokleić pustą kolumnę danych bocznych: "arib-std-b67,"
    return r.stdout.strip().split(",")[0] in ("arib-std-b67", "smpte2084")


def sdr_apple(zrodlo, cel, od, dl, fps):
    """Wycinek HDR → SDR mapowaniem tonów Apple, z zachowaniem klatkażu
    (LEKCJE §15). Kompiluje narzędzie przy pierwszym użyciu."""
    bin_ = os.path.join(TU, "sdr_apple")
    if not os.path.exists(bin_):
        subprocess.run(["swiftc", "-O", os.path.join(TU, "sdr_apple.swift"), "-o", bin_],
                       check=True, capture_output=True)
    subprocess.run([bin_, zrodlo, cel, f"{od:.4f}", f"{dl:.4f}", str(fps)],
                   check=True, capture_output=True)


def kadr_twarzy(wideo, panel_h, wys):
    """zrodlo_y0 dla Division: środek twarzy (mediana z 8 klatek) na ~52% wysokości
    dolnej połówki. Mikołaj: „twarz mniej więcej w centrum, ucinasz trochę górę”.
    None, gdy Vision nie znajdzie twarzy (wtedy zostaje wartość ze stylu)."""
    bin_ = os.path.join(TU, "twarz")
    if not os.path.exists(bin_):
        subprocess.run(["swiftc", "-O", os.path.join(TU, "twarz.swift"), "-o", bin_],
                       check=True, capture_output=True)
    r = subprocess.run([bin_, wideo, "8"], capture_output=True, text=True)
    try:
        twarze = json.loads(r.stdout)
    except ValueError:
        return None
    if not twarze:
        return None
    srodki = sorted(t["y"] + t["h"] / 2 for t in twarze)
    srodek = srodki[len(srodki) // 2]
    return int(min(max(srodek - 0.52 * panel_h, 0), wys - panel_h))


def wymiary(wideo):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate", "-of", "csv=p=0", wideo],
                       capture_output=True, text=True, check=True)
    w, h, fps = r.stdout.strip().split("\n")[0].split(",")
    return int(w), int(h), fps


def krzywa_jasnosci(mnoznik, kolano=0.78):
    """Filtr ffmpeg jak suwak „Jasność” w programie do montażu: każdy kanał razy mnożnik (czerń zostaje czarna,
    kolor się nie spiera), a powyżej kolana światła hamują łagodnie zamiast się przepalać. 1,0 = bez zmian."""
    pkt = []
    for x in (0, .05, .1, .15, .2, .25, .3, .35, .4, .45, .5, .55, .6, .7, .8, .9, 1):
        y = x * float(mnoznik)
        if y > kolano:
            y = kolano + (1 - kolano) * (1 - math.exp(-(y - kolano) / (1 - kolano)))
        pkt.append(f"{x:.2f}/{min(y, 1):.3f}")
    return "curves=master='" + " ".join(pkt) + "'"


def kadr_karty(wideo, karta, reczny=None):
    """Układ „karta”: skala i położenie nagrania tak, żeby twarz miała wielkość i miejsce jak we wzorze
    (mediana z 8 klatek). Pilnuje, żeby nagranie wypełniało całą kartę. Zwraca dict z lewo, gora,
    skala (px kadru) i pas = ile górnych wierszy źródła trzeba wyciąć z tła (głowa nad kartą)."""
    W, H, _ = wymiary(wideo)
    bin_ = os.path.join(TU, "twarz")
    if not os.path.exists(bin_):
        subprocess.run(["swiftc", "-O", os.path.join(TU, "twarz.swift"), "-o", bin_],
                       check=True, capture_output=True)
    r = subprocess.run([bin_, wideo, "8"], capture_output=True, text=True)
    try:
        twarze = json.loads(r.stdout) or []
    except ValueError:
        twarze = []
    if twarze:
        med = lambda xs: sorted(xs)[len(xs) // 2]
        cx = med([t["x"] + t["w"] / 2 for t in twarze])
        cy = med([t["y"] + t["h"] / 2 for t in twarze])
        s = min(max(karta["twarz_px"] / med([t["h"] for t in twarze]), 0.8), karta["skala_max"])
    else:
        cx, cy, s = W / 2, H * 0.4, 1.3
    # czubek głowy (maska Vision): 5.11 test na nagraniu Mikołaja — przy samym dopasowaniu twarzy jego wyższe
    # włosy wystawały 260 px nad kartę (we wzorze 110) i wchodziły pod napis. Czubek stoi najwyżej
    # czubek_nad_karta nad kartą; twarz schodzi wtedy niżej, do twarz_y_max, a dalej maleje skala.
    bin_g = os.path.join(TU, "glowa_wideo")
    if not os.path.exists(bin_g) or os.path.getmtime(bin_g) < os.path.getmtime(bin_g + ".swift"):
        subprocess.run(["swiftc", "-O", bin_g + ".swift", "-o", bin_g], check=True, capture_output=True)
    r = subprocess.run([bin_g, wideo, "czubek"], capture_output=True, text=True)
    try:
        czubki = json.loads(r.stdout) or []
    except ValueError:
        czubki = []
    twarz_y = karta["twarz_y"]
    hy = sorted(czubki)[len(czubki) // 4] if czubki else None   # wyżej niż mediana: włosy w ruchu
    if hy is not None and twarze and cy > hy:
        cel = karta["gora"] - karta["czubek_nad_karta"]
        if twarz_y - (cy - hy) * s < cel:
            twarz_y = cel + (cy - hy) * s
            if twarz_y > karta["twarz_y_max"]:
                s = (karta["twarz_y_max"] - cel) / (cy - hy)
                twarz_y = karta["twarz_y_max"]
    s = (reczny or {}).get("skala", s)
    # nagranie musi pokryć kartę: z lewej, z prawej i do dołu kadru (inaczej puste tło w karcie)
    s = max(s, karta["szer"] / W)
    lewo = karta["twarz_x"] - cx * s
    lewo = min(max(lewo, karta["lewo"] + karta["szer"] - W * s), karta["lewo"])
    gora = twarz_y - cy * s
    if gora + H * s < 1920:
        gora = 1920 - H * s
    lewo, gora = (reczny or {}).get("lewo", lewo), (reczny or {}).get("gora", gora)
    pas = math.ceil((karta["gora"] + 4 - gora) / s)
    pas = min(max(pas + pas % 2, 0), H - H % 2)
    return {"lewo": round(lewo, 1), "gora": round(gora, 1), "skala": round(s, 4), "pas": pas,
            "W": W, "H": H, "twarz": bool(twarze)}


def glowa_karty(wideo, pas, cel):
    """Górny pas nagrania z wyciętym tłem (WebM VP8 z kanałem alfa) — głowa nad kartą.
    Maska z Apple Vision dla każdej klatki (glowa_wideo.swift), kolor z oryginału."""
    znacznik = cel + ".pas"
    if (os.path.exists(cel) and os.path.getmtime(cel) >= os.path.getmtime(wideo)
            and os.path.exists(znacznik) and open(znacznik).read() == str(pas)):
        return
    bin_ = os.path.join(TU, "glowa_wideo")
    if not os.path.exists(bin_) or os.path.getmtime(bin_) < os.path.getmtime(bin_ + ".swift"):
        subprocess.run(["swiftc", "-O", bin_ + ".swift", "-o", bin_], check=True, capture_output=True)
    W, _, fps = wymiary(wideo)
    # 4.12 (BUTY-AUTA, „przeskok” postaci na cięciu): kawałki nagrania zaczynają się od 0.02 s (jedna klatka
    # przesunięcia). Czytnik Apple dokładał wtedy na początku PUSTĄ klatkę: pierwsza klatka wycinka była
    # przezroczysta (postać znikała na 1 klatkę na każdym cięciu), a maski szły o klatkę za obrazem.
    # Czas od zera = tyle samo masek co klatek, pierwsza pełna.
    start = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=start_time",
                            "-of", "csv=p=0", wideo], capture_output=True, text=True).stdout.strip()
    zerowany = None
    if start and start != "N/A" and float(start) > 0.001:
        zerowany = cel + ".zero.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wideo, "-an", "-vf", "setpts=PTS-STARTPTS",
                        "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", zerowany], check=True)
        wideo = zerowany
    maski = subprocess.Popen([bin_, wideo, str(pas)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wideo,
                        "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{pas}", "-r", fps, "-i", "pipe:0",
                        "-filter_complex", f"[0:v]crop={W}:{pas}:0:0,format=rgba[c];[1:v]format=gray,"
                                           # 1.12: domknięcie maski (dziury przy szyi/dłoniach — prześwitywała cyfra)
                                           "dilation,dilation,dilation,erosion,erosion,erosion[m];"
                                           "[c][m]alphamerge,format=yuva420p",
                        # 4.12 (BUTY-AUTA): VP8, nie VP9. hyperframes check uznaje VP9 za „nieczytelne dla
                        # przeglądarki” i przy KAŻDEJ przebudowie robił z każdego wycinka kopię VP8 (~40 min,
                        # podgląd wyglądał na zawieszony). VP8 z alfą przechodzi bez kopii.
                        "-c:v", "libvpx", "-pix_fmt", "yuva420p", "-auto-alt-ref", "0",
                        "-metadata:s:v:0", "alpha_mode=1", "-deadline", "realtime", "-cpu-used", "16",
                        "-threads", "8", "-crf", "16", "-b:v", "6M", "-an", cel], stdin=maski.stdout)
    maski.stdout.close()
    ok = maski.wait() == 0 and r.returncode == 0
    if zerowany and os.path.exists(zerowany):
        os.remove(zerowany)
    if not ok:
        sys.exit(f"✗ nie udało się wyciąć głowy z {os.path.basename(wideo)}: {maski.stderr.read().decode()[-300:]}")
    with open(znacznik, "w") as f:
        f.write(str(pas))


MIN_POMIAR_S = 1.5   # krótszy materiał z jednego nagrania: pomiar LUFS niepewny, zostaje wspólne wzmocnienie
# Granica podbicia to szum tła, nie sztywna liczba decybeli. JESUS 3.11: IMG_3348–3351 nagrane ~30 dB ciszej
# (stereo, inny mikrofon), ale z czystym tłem −84 dB. Stary limit +15 dB ponad resztę zostawił je o 14 dB za cicho.
SZUM_MAX = -40        # dBFS: tło po podbiciu nie może być głośniejsze (pod mową na −16 LUFS jeszcze go nie słychać)
MAX_WZM_KLIPU = 45    # dB: bezpiecznik na klip prawie bez dźwięku
MAX_KOREKTA_SEG = 6   # dB: kawałek klipu (inne zdanie, inna siła głosu) dociągany do celu najwyżej o tyle


def wzmocnienia(segmenty, cel_lufs, wyrownaj):
    """Wzmocnienie w dB dla każdego segmentu (lista w kolejności segmentów). Domyślnie jedno dla całości
    (naturalne różnice zostają). Z wyrownaj każde nagranie osobno do cel_lufs, a potem każdy jego segment
    dociągnięty do celu o najwyżej MAX_KOREKTA_SEG: Mikołaj 3.11, „niektóre klipy są głośniejsze, a niektóre
    cichsze”. Pół decybela wystarczy, a stałe wzmocnienie pozwala brać niezmienione segmenty z bufora
    po drobnym cięciu (wycięcie kilku słów przesuwa pomiar o setne części dB)."""
    with tempfile.TemporaryDirectory() as tmp:
        lufs = zmierz_lufs(segmenty, tmp)
    wspolne = round((cel_lufs - lufs) * 2) / 2
    print(f"  głośność nagrania {lufs:.1f} LUFS → wzmocnienie {wspolne:+.1f} dB (jedno dla całości)")
    zrodla = list(dict.fromkeys(s["_zrodlo"] for s in segmenty))
    wynik = {z: wspolne for z in zrodla}
    if not wyrownaj:
        # "korekta_db" w segmencie (patrz niżej) działa też bez wyrównania klipów
        return [wspolne + (s.get("korekta_db") or 0) for s in segmenty]
    granice = {}
    print(f"  wyrównanie głośności klipów (cel {cel_lufs} LUFS):")
    for z in zrodla:
        jego = [s for s in segmenty if s["_zrodlo"] == z]
        dl = sum(s["do"] - s["od"] for s in jego)
        if dl < MIN_POMIAR_S:
            print(f"    {os.path.basename(z)}: {dl:.1f} s, za mało do pomiaru → wspólne {wspolne:+.1f} dB")
            continue
        with tempfile.TemporaryDirectory() as tmp:
            l = zmierz_lufs(jego, tmp)
        szum = szum_tla(z)
        w = round((cel_lufs - l) * 2) / 2
        granica = min(MAX_WZM_KLIPU, SZUM_MAX - szum)
        uwaga = ""
        if w > granica:
            w = math.floor(granica * 2) / 2
            uwaga = (f"  ⚠ zostaje {cel_lufs - l - w:.1f} dB za cicho: mocniej podbity szum tła byłby słychać"
                     if granica < MAX_WZM_KLIPU else f"  ⚠ prawie bez dźwięku, podbicie przycięte do {w:+.1f} dB")
        wynik[z] = w
        granice[z] = granica
        print(f"    {os.path.basename(z)}: {l:.1f} LUFS, tło {szum:.0f} dB → {w:+.1f} dB{uwaga}")
    per_seg = []
    for i, s in enumerate(segmenty):
        w = wynik[s["_zrodlo"]]
        if s["do"] - s["od"] >= MIN_POMIAR_S and s["_zrodlo"] in granice:
            with tempfile.TemporaryDirectory() as tmp:
                l = zmierz_lufs([s], tmp)
            korekta = max(-MAX_KOREKTA_SEG, min(MAX_KOREKTA_SEG, cel_lufs - l - w))
            nowe = min(round((w + korekta) * 2) / 2, math.floor(granice[s["_zrodlo"]] * 2) / 2)
            if abs(nowe - w) >= 1:
                print(f"    segment {i + 1}: {l:.1f} LUFS → {nowe:+.1f} dB (klip {w:+.1f})")
            w = nowe
        # 4.12 (BUTY-AUTA): ręczna korekta jednego ujęcia, np. słowo z innego, głośniejszego podejścia
        # („bym” cicho z jednego take'u + „powiedział” z drugiego) → "korekta_db": -5 w segmencie planu
        if s.get("korekta_db"):
            w += s["korekta_db"]
            print(f"    segment {i + 1}: ręczna korekta {s['korekta_db']:+.1f} dB")
        per_seg.append(w)
    return per_seg


DEEP_FILTER = os.path.expanduser("~/.cache/deepfilter/deep-filter")
# 10.12 (UNITED CZY UNITED): głos nagrany z odłożonego mikrofonu miał 200–500 Hz o ~8 dB nad 1–4 kHz (dudni,
# mało wyrazu). Ten łańcuch: obcięcie dudnienia, mniej „pudła”, więcej obecności i powietrza, łagodny kompresor.
# makeup to MNOŻNIK (2 = +6 dB, nie dB). 2 dawało film −18,9 LUFS przy celu −16, 5 dawało −12,1; 2,8 = cel.
FILTR_GLOSU_DALEKI = ("highpass=f=90,equalizer=f=250:t=o:w=1.2:g=-6,equalizer=f=450:t=o:w=1:g=-3,"
                      "equalizer=f=2800:t=o:w=1.5:g=5,highshelf=f=6500:g=3,"
                      "acompressor=threshold=-24dB:ratio=3:attack=5:release=90:makeup=2.8")


def odszumiony_dzwiek(zrodlo, bufor, limit_db=None):
    """27.11 (Reakcje piłkarza Getafe: „tam są szumy tła, dzieci krzyczą, czy jesteś w stanie to wyciąć?”).
    Ścieżka dźwięku całego nagrania przez DeepFilterNet 3 (lokalnie, offline), raz na plik — wynik w buforze.
    W przerwach tło spada z ok. −40 do −70…−80 dB, mowa bez zmian (test: Whisper 115/115 tych samych słów)."""
    # 5.12 (GETAFE Siłownia 2): pełne odszumianie zerowało dźwięk ćwiczenia (−85 dB, znikał nawet stuk
    # lądowania na skrzyni). limit_db = o ile najwyżej ściszyć szum (DeepFilterNet --atten-lim-db), bez post-filtra.
    wersja = "df056-pf" if limit_db is None else f"df056-a{limit_db:g}"
    klucz = hashlib.sha1(json.dumps([zrodlo, os.path.getmtime(zrodlo), wersja]).encode()).hexdigest()[:16]
    cel = os.path.join(bufor, f"odsz_{klucz}.wav")
    if os.path.exists(cel):
        return cel
    if not os.path.exists(DEEP_FILTER):
        sys.exit(f"✗ odszumianie włączone, ale nie ma {DEEP_FILTER} (DeepFilterNet). Wyłącz „Usuń szumy tła” albo pobierz go.")
    tmp = os.path.join(bufor, f"_odsz_{klucz}")
    os.makedirs(tmp, exist_ok=True)
    wej = os.path.join(tmp, "dzwiek.wav")
    ffmpeg("-i", zrodlo, "-vn", "-ar", 48000, "-c:a", "pcm_s16le", wej)
    opcje = ["--pf"] if limit_db is None else ["-a", f"{limit_db:g}"]
    subprocess.run([DEEP_FILTER, "-D", *opcje, "-o", os.path.join(tmp, "out"), wej], check=True, capture_output=True)
    os.replace(os.path.join(tmp, "out", "dzwiek.wav"), cel)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"  odszumione: {os.path.basename(zrodlo)}" + (f" (szum ściszony najwyżej o {limit_db:g} dB)" if limit_db else ""))
    return cel


def wytnij(segmenty, katalog, cel_lufs, styl, wyrownaj=False):
    """Segment ma "_zrodlo" i "_od" (czas w swoim nagraniu) — rolka może
    łączyć kilka nagrań. Czas planu dla drugiego nagrania przesuwa się
    kluczem "przesuniecie", żeby nie mylił się z czasami pierwszego."""
    os.makedirs(katalog, exist_ok=True)
    hdr_cache = {}
    for s in segmenty:
        if s["_zrodlo"] not in hdr_cache:
            hdr_cache[s["_zrodlo"]] = jest_hdr(s["_zrodlo"])
    if any(hdr_cache.values()):
        print("  źródło w HDR → segmenty przez mapowanie tonów Apple (kolor jak w telefonie)")
    wzm_zrodla = wzmocnienia(segmenty, cel_lufs, wyrownaj)
    sz, wy = styl["kadr"]["szer"], styl["kadr"]["wys"]
    # bufor: segment o tych samych parametrach nie jest kodowany drugi raz (aplikacja do
    # montażu przebudowuje projekt po każdym ręcznym cięciu). Poza assets/, żeby nie trafił do renderu.
    bufor = os.path.join(os.path.dirname(os.path.dirname(katalog)), ".bufor_wideo")
    os.makedirs(bufor, exist_ok=True)
    uzyte = set()
    pliki = []
    for i, s in enumerate(segmenty):
        dl = s["do"] - s["od"]
        cel = os.path.join(katalog, f"seg_{i + 1}.mp4")
        hdr = hdr_cache[s["_zrodlo"]]
        wzm = wzm_zrodla[i]
        # 9.11 (KRAKÓW): dwa klipy dialogu o różnej jasności („na jednym jestem przyciemniony”). Segment może
        # mieć własne "korekta_obrazu" (filtr ffmpeg, np. curves), dokładane po korekcie stylu.
        # 19.11 (Nowe koszulki): „jasnosc” = suwak jasności jak w programie do montażu (mnożenie z łagodnym
        # hamowaniem świateł). Gamma podnosiła czerń i dawała mleczny, wyblakły obraz (LEKCJE §94).
        jasn = s.get("jasnosc", styl.get("jasnosc"))
        korekta = ",".join(k for k in (krzywa_jasnosci(jasn) if jasn else None, styl.get("korekta_obrazu"),
                                       s.get("korekta_obrazu")) if k)
        # 1.12 (Zasady Getafe: „po »jeżeli myślisz, że« dalej jest za długa przerwa”): DeepFilterNet potrafi
        # zjeść szumiącą głoskę w środku słowa („mo…żesz” = 0,25 s ciszy). Segment z "odszumianie": false
        # bierze surowy dźwięk (LEKCJE §104).
        # "odszumianie": liczba = łagodne odszumianie, szum ściszony najwyżej o tyle dB (5.12)
        o = s.get("odszumianie", True)
        odsz = (odszumiony_dzwiek(s["_zrodlo"], bufor, o if (type(o) in (int, float) and o is not True) else None)
                if styl.get("odszumianie") and o else None)
        # 1.12 (Zasady Getafe: „»że« jest takie ucięte, ciche”): słowo, które w nagraniu płynie dalej, urwane
        # wyciszeniem 12 ms brzmi jak ucięte. Segment może mieć dłuższe "wygas_s" / "wejscie_s" (LEKCJE §107).
        f_in, f_out = float(s.get("wejscie_s", 0.012)), float(s.get("wygas_s", 0.012))
        # 12.12 (BOX CS: „klip jest przesunięty za bardzo do prawej, wycentruj”): "przytnij": [x, y, szer, wys]
        # w pikselach nagrania (po obrocie z telefonu) — wycinek przed skalowaniem, więc bez utraty ostrości.
        # Proporcje wycinka muszą być takie jak kadru (9:16), inaczej obraz się rozciągnie.
        przyc = s.get("przytnij")
        przyc_f = f"crop={przyc[2]}:{przyc[3]}:{przyc[0]}:{przyc[1]}," if przyc else ""
        klucz = json.dumps([s["_zrodlo"], os.path.getmtime(s["_zrodlo"]), round(s["_od"], 3), round(dl, 3),
                            wzm, sz, wy, korekta or None, styl["kadr"]["fps"], hdr, przyc_f or None]
                           + ([os.path.basename(odsz)] if odsz else [])
                           + ([styl["filtr_glosu"]] if styl.get("filtr_glosu") else [])
                           + ([f_in, f_out] if (f_in, f_out) != (0.012, 0.012) else []))
        z_bufora = os.path.join(bufor, hashlib.sha1(klucz.encode()).hexdigest()[:16] + ".mp4")
        uzyte.add(z_bufora)
        if odsz:
            # bez tego sprzątanie bufora kasowało odszumione nagranie i każdy podgląd odszumiał je od nowa
            uzyte.add(odsz)
        # cel bywa twardym linkiem do pliku w buforze, więc usuwamy go, zamiast nadpisywać w miejscu
        if os.path.exists(cel):
            os.remove(cel)
        if os.path.exists(z_bufora):
            os.link(z_bufora, cel)
            os.utime(cel)
            print(f"  segment {i + 1}: {dl:.2f} s, bez zmian (z bufora)")
            pliki.append(cel)
            continue
        # -ss PRZED -i: znaczniki czasu startują od zera, więc filtry (afade)
        # liczą czas segmentu. Przy -ss po -i filtry widzą cały plik od zera
        # i afade out wycisza wszystko (LEKCJE §13). Przy przekodowaniu
        # cięcie jest i tak dokładne co do klatki.
        # Bez transpose — ffmpeg sam stosuje rotację z metadanych telefonu.
        wejscie, ss = s["_zrodlo"], s["_od"]
        if hdr:
            wejscie = os.path.join(katalog, f"_sdr_{i + 1}.mov")
            # Eksport Apple daje pierwszą klatkę ~30 poziomów jaśniejszą (błysk na każdym
            # cięciu — LEKCJE §30): eksport zaczyna się 2 klatki wcześniej, a te klatki
            # są pomijane przy cięciu.
            zapas = 2 / styl["kadr"]["fps"]
            sdr_apple(s["_zrodlo"], wejscie, max(s["_od"] - zapas, 0), dl + zapas, styl["kadr"]["fps"])
            ss = min(zapas, s["_od"])
        # odszumiony dźwięk to osobne wejście, cięte w tym samym miejscu nagrania co obraz
        dzwiek = ["-ss", s["_od"], "-i", odsz, "-map", "0:v:0", "-map", "1:a:0"] if odsz else []
        ffmpeg("-ss", ss, "-i", wejscie, *dzwiek, "-t", dl,
               "-vf", f"{przyc_f}scale={sz}:{wy}:flags=lanczos,setsar=1" + (f",{korekta}" if korekta else ""),
               "-c:v", "libx264", "-crf", 16, "-preset", "medium", "-pix_fmt", "yuv420p",
               "-g", 30, "-keyint_min", 30,
               "-af", f"volume={wzm}dB," + (f"{styl['filtr_glosu']}," if styl.get("filtr_glosu") else "")
                      + "alimiter=limit=0.841:level=0,"
                      f"afade=t=in:d={f_in:.3f},afade=t=out:st={dl - f_out:.3f}:d={f_out:.3f}",
               "-c:a", "aac", "-b:a", "192k", cel)
        # strażnik: segment bez dźwięku to zawsze błąd cięcia, nie cisza w nagraniu
        r = subprocess.run(["ffmpeg", "-hide_banner", "-i", cel, "-af", "volumedetect",
                            "-vn", "-f", "null", "-"], capture_output=True, text=True)
        m = re.search(r"mean_volume: (-?[0-9.]+) dB", r.stderr)
        sr = float(m.group(1)) if m else -99
        if sr < -60:
            sys.exit(f"✗ segment {i + 1} ma średnio {sr} dB — dźwięk zgubiony przy cięciu")
        print(f"  segment {i + 1}: {dl:.2f} s, dźwięk średnio {sr:.1f} dB")
        if hdr:
            os.remove(wejscie)
            # strażnik: po mapowaniu Apple segment musi być w SDR (LEKCJE §15)
            r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                "stream=color_transfer", "-of", "csv=p=0", cel], capture_output=True, text=True)
            if r.stdout.strip().split(",")[0] in ("arib-std-b67", "smpte2084"):
                sys.exit(f"✗ segment {i + 1} nadal w HDR — mapowanie Apple nie zadziałało")
        os.link(cel, z_bufora)
        pliki.append(cel)
    # nieużywane wpisy bufora: zostaje kilkanaście najnowszych (cofnięcie cięcia), reszta znika
    # (foldery robocze, np. _odsz_* po przerwanym odszumianiu, zostają: os.remove ich nie usunie)
    stare = sorted((os.path.join(bufor, f) for f in os.listdir(bufor)
                    if os.path.join(bufor, f) not in uzyte and os.path.isfile(os.path.join(bufor, f))),
                   key=os.path.getmtime, reverse=True)
    for f in stare[12:]:
        os.remove(f)
    return pliki


# --------------------------------------------------------------------------
# 2. kompozycje
# --------------------------------------------------------------------------

def scena_ujecia(i, dl, kadry, styl, y0=None, uklad=None, srodek=None):
    sz, wy = styl["kadr"]["szer"], styl["kadr"]["wys"]
    # kadr: [t, skala] = twarda zmiana; [t, skala, skala_konca] = twarda zmiana i powolny najazd do następnej
    zestaw = ",\n      ".join("[" + ", ".join(f"{v:.3f}" if j == 0 else f"{v}" for j, v in enumerate(k)) + "]" for k in kadry)
    srodek = srodek or styl["kadr_srodek_przyblizenia"]
    # układ Division: nagranie tylko w dolnej połówce (okno), u góry przebitka;
    # segment może go włączyć albo wyłączyć niezależnie od całego filmu
    uklad = uklad or styl.get("uklad")
    dv = {**DIVISION, **styl.get("division", {})} if uklad == "division" else None
    okno = (f"left: 0; top: {dv['panel_y']}px; width: {sz}px; height: {dv['panel_h']}px;"
            if dv else "inset: 0;")
    # y0 można podać osobno dla segmentu — w Division głowa wędruje między ujęciami
    # i przy jednej wartości albo zostaje pusta ściana, albo obcina włosy
    wideo_y = -(dv["zrodlo_y0"] if y0 is None else y0) if dv else 0
    return f"""<template>
  <style>
    #root {{ position: absolute; inset: 0; overflow: hidden; background: #000; }}
    /* kadr jest nietaktowany, bo elementu .clip nie wolno transformować */
    #okno {{ position: absolute; {okno} overflow: hidden; }}
    #kadr {{ position: absolute; inset: 0; }}
    #kadr video {{ position: absolute; left: 0; top: {wideo_y}px; width: {sz}px; height: {wy}px; object-fit: cover; }}
  </style>
  <div id="root" data-composition-id="ujecie-{i}" data-width="{sz}" data-height="{wy}">
    <div id="okno" data-layout-allow-overflow><div id="kadr" data-layout-allow-overflow>
      <video id="ujecie-{i}-wideo" class="clip" src="assets/wideo/seg_{i}.mp4"
             data-start="0" data-duration="{dl:.3f}" data-track-index="0"
             playsinline data-has-audio="true"></video>
    </div></div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    // twarde zmiany kadru zamiast cięć — tak tną przykłady
    const kadry = [
      {zestaw}
    ];
    // 20.11: jak w przykładach — między skokami kadr powoli najeżdża (trzeci element = skala na końcu)
    kadry.forEach(([t, skala, koniec], j) => {{
      tl.set("#kadr", {{ scale: skala, transformOrigin: "{srodek}" }}, t);
      if (koniec !== undefined && koniec !== skala) {{
        const nast = j + 1 < kadry.length ? kadry[j + 1][0] : {dl:.3f};
        tl.fromTo("#kadr", {{ scale: skala }}, {{ scale: koniec, duration: Math.max(nast - t - 0.001, 0.01),
          ease: "none", immediateRender: false }}, t);
      }}
    }});
    window.__timelines["ujecie-{i}"] = tl;
  </script>
</template>
"""


# 20.11 (Nowy selekcjoner): „za mało przybliżeń i są za mało dynamiczne, nie pojawiają się, kiedy coś
# podkreślam”. Zmierzone w timeforfootball/EXAMPLES: kadr zmienia się co ~0,8–1,5 s, skok szeroko ↔ blisko
# na akcentowanym słowie, a między skokami kadr powoli najeżdża. Plan włącza to kluczem
# "przyblizenia": "dynamiczne" (segmenty zwykłe, nie karta / Division).
PRZYBLIZENIA = {"szeroko": 1.0, "blisko": 1.14, "najazd_na_s": 0.05, "najazd_max": 0.07,
                "min_odstep_s": 0.8, "cisza_max_s": 1.3, "przed_koncem_s": 0.45}


def slowa_planu(frazy):
    """[(czas, akcent, początek_frazy)] ze wszystkich fraz planu; akcent = słowo w kolorze (fiolet)."""
    wynik = []
    for fr in frazy or []:
        pierwsze = True
        for el in fr:
            if isinstance(el, list) and len(el) >= 2 and isinstance(el[1], (int, float)):
                wynik.append((float(el[1]), len(el) > 2 and bool(el[2]), pierwsze))
                pierwsze = False
    return sorted(wynik)


def kadry_dynamiczne(s, nr, slowa, cfg):
    """Kadry segmentu w czasie planu: skok na akcencie (min. odstęp), skok na początku frazy po dłuższym
    spokoju, poziomy na zmianę szeroko/blisko (segmenty też na zmianę), najazd do następnej zmiany."""
    od, do = s["od"], s["do"]
    punkty = [od]
    for t, akcent, poczatek in slowa:
        if not (od + 0.05 < t < do - cfg["przed_koncem_s"]):
            continue
        odstep = t - punkty[-1]
        if (akcent and odstep >= cfg["min_odstep_s"]) or (poczatek and odstep >= cfg["cisza_max_s"]):
            punkty.append(t - 0.03)   # tuż przed słowem, żeby skok padł razem z nim
    poziomy = (cfg["szeroko"], cfg["blisko"])
    kadry = []
    for j, t in enumerate(punkty):
        sk = poziomy[(nr + j) % 2]
        nast = punkty[j + 1] if j + 1 < len(punkty) else do
        kadry.append([round(t, 3), sk, round(sk + min(cfg["najazd_na_s"] * (nast - t), cfg["najazd_max"]), 3)])
    return kadry


def srodek_przyblizenia(wideo, sz, smax, kotwica=None):
    """Środek przybliżenia na twarzy, ale nie wyżej niż trzeba, żeby przy największej skali nie uciąć
    włosów (włosy ≈ pół wysokości twarzy nad ramką Vision). None, gdy nie widać twarzy.
    kotwica="broda" (8.12, POLSKA KADRA: „za często mi te zdjęcia nachodzą na twarz”): przybliżenie
    wokół brody — twarz rośnie w górę, broda stoi w miejscu, więc nie zjeżdża na zdjęcia pod nią."""
    bin_ = os.path.join(TU, "twarz")
    if not os.path.exists(bin_):
        subprocess.run(["swiftc", "-O", os.path.join(TU, "twarz.swift"), "-o", bin_],
                       check=True, capture_output=True)
    r = subprocess.run([bin_, wideo, "6"], capture_output=True, text=True)
    try:
        twarze = json.loads(r.stdout)
    except ValueError:
        return None
    if not twarze:
        return None
    k = sz / wymiary(wideo)[0]
    med = lambda a: sorted(a)[len(a) // 2]
    cx = med([t["x"] + t["w"] / 2 for t in twarze]) * k
    cy = med([t["y"] + t["h"] / 2 for t in twarze]) * k
    wlosy = med([t["y"] - 0.5 * t["h"] for t in twarze]) * k
    oy = min(cy, (wlosy * smax - 12) / (smax - 1)) if smax > 1 else cy
    if kotwica == "broda":
        oy = med([t["y"] + t["h"] for t in twarze]) * k
    return f"{cx:.0f}px {max(oy, 0):.0f}px"


def scena_karty(i, dl, styl, k, z_glowa):
    """Układ „karta” (KARTA): nagranie w zaokrąglonej karcie na jasnym tle, a nad kartą ta sama klatka
    bez tła (glowa_karty), przycięta do linii górnej krawędzi karty — wystaje tylko głowa."""
    sz, wy = styl["kadr"]["szer"], styl["kadr"]["wys"]
    ka = {**KARTA, **styl.get("karta", {})}
    vw, vh = k["W"] * k["skala"], k["H"] * k["skala"]
    glowa = (f"""
    <div id="glowa"><video id="ujecie-{i}-glowa" class="clip" src="assets/wideo/seg_{i}_glowa.webm"
         data-start="0" data-duration="{dl:.3f}" data-track-index="1" muted playsinline
         style="left: {k['lewo']:.1f}px; top: {k['gora']:.1f}px; width: {vw:.1f}px; height: {k['pas'] * k['skala']:.1f}px"></video></div>"""
             if z_glowa else "")
    return f"""<template>
  <style>
    #root {{ position: absolute; inset: 0; overflow: hidden; background: {ka['tlo']}; }}
    /* karta sięga poniżej kadru: widać tylko górne zaokrąglone rogi, jak we wzorze */
    #karta {{ position: absolute; left: {ka['lewo']}px; top: {ka['gora']}px; width: {ka['szer']}px;
      height: {wy - ka['gora'] + ka['promien'] + 20}px; border-radius: {ka['promien']}px; overflow: hidden;
      corner-shape: {ka['ksztalt_rogow']};
      background: #ddd; box-shadow: {ka['cien']}; }}
    #karta video {{ position: absolute; left: {k['lewo'] - ka['lewo']:.1f}px; top: {k['gora'] - ka['gora']:.1f}px;
      width: {vw:.1f}px; height: {vh:.1f}px; }}
    /* głowa bez tła tylko nad kartą; niżej widać nagranie w karcie */
    #glowa {{ position: absolute; left: 0; top: 0; width: {sz}px; height: {ka['gora']}px; overflow: hidden; }}
    #glowa video {{ position: absolute; }}
  </style>
  <div id="root" data-composition-id="ujecie-{i}" data-width="{sz}" data-height="{wy}">
    <div id="karta" data-layout-allow-overflow>
      <video id="ujecie-{i}-wideo" class="clip" src="assets/wideo/seg_{i}.mp4"
             data-start="0" data-duration="{dl:.3f}" data-track-index="0"
             playsinline data-has-audio="true"></video>
    </div>{glowa}
  </div>
  <script>
    window.__timelines["ujecie-{i}"] = gsap.timeline({{ paused: true }});
  </script>
</template>
"""


def scena_zdjec(zdjecia, os_czasu, styl, katalog_img):
    sz, wy = styl["kadr"]["szer"], styl["kadr"]["wys"]
    z = styl["zdjecie"]
    n = styl["napis"]
    font_px = styl["font"]["wysokosc_wersalika_px"] / styl["_wersalik_em"]
    gora_napisu = n["srodek_pierwszej_linii_px"] - font_px * n["interlinia"] / 2
    dol = gora_napisu - z["odstep_nad_napisem_px"]
    srodek_y = z.get("srodek_y_px")   # styl edytorski: zdjęcie na klatce, napisy u góry

    os.makedirs(katalog_img, exist_ok=True)
    elementy, skrypt = [], []
    for i, d in enumerate(zdjecia):
        on, off = os_czasu(d["od"], luz=0.05), os_czasu(d["do"], luz=0.05)
        if on is None or off is None or off <= on:
            print(f"  ⚠ zdjęcie {i + 1} poza wyciętymi segmentami — pomijam")
            continue
        im = Image.open(d["_sciezka"]).convert("RGB")
        w, h = im.size
        skala = min(z["max_szer_px"] / w, z["max_wys_px"] / h)
        W, H = round(w * skala), round(h * skala)
        nazwa = f"z{i + 1}.jpg"
        # zapis w 2x docelowego rozmiaru: ostro także w trakcie wejścia ze skali
        im.resize((min(w, W * 2), min(h, H * 2)), Image.LANCZOS).save(
            os.path.join(katalog_img, nazwa), quality=92)
        lewo = round((sz - W) / 2)
        gora = round(srodek_y - H / 2) if srodek_y else round(dol - H)
        elementy.append(f"""    <div id="z{i + 1}" class="zdjecie" style="left:{lewo}px;top:{gora}px;width:{W}px;height:{H}px">
      <div class="wnetrze" data-layout-allow-overflow>
        <img id="z{i + 1}-obraz" class="clip" src="assets/img/{nazwa}" data-start="{on:.3f}" data-duration="{off - on:.3f}" data-track-index="{i}" alt="" />
      </div>
    </div>""")
        krycie = z.get("krycie_startowe", 1)
        skrypt.append(f"""    tl.set("#z{i + 1}", {{ opacity: 1 }}, {on:.3f});
    tl.fromTo("#z{i + 1} .wnetrze",
      {{ scale: {z['skala_startowa']}, opacity: {krycie}, filter: "blur({z['rozmycie_startowe_px']}px)" }},
      {{ scale: 1, opacity: 1, filter: "blur(0px)", duration: {z['wejscie_s']}, ease: "{z.get('wejscie_ease', 'power2.out')}" }}, {on:.3f});""")
        if z.get("dryf"):
            # powolne powiększanie przez cały czas na ekranie — zdjęcie „żyje"
            skrypt.append(f'    tl.fromTo("#z{i + 1}", {{ scale: 1 }}, {{ scale: {1 + z["dryf"]}, duration: {off - on:.3f}, ease: "none" }}, {on:.3f});')
        wyj = min(z.get("wyjscie_s", 0), (off - on) / 3)
        if wyj > 0:
            # wyjście kończy się dokładnie na „do" (także gdy to cięcie)
            skrypt.append(f'    tl.to("#z{i + 1} .wnetrze", {{ scale: {z.get("skala_wyjscia", z["skala_startowa"])}, opacity: 0, '
                          f'filter: "blur({z["rozmycie_startowe_px"] / 2}px)", duration: {wyj:.3f}, ease: "{z.get("wyjscie_ease", "power2.in")}" }}, {off - wyj:.3f});')
        skrypt.append(f'    tl.set("#z{i + 1}", {{ opacity: 0 }}, {off:.3f});')

    return f"""<template>
  <style>
    #root {{ position: absolute; inset: 0; }}
    /* widocznością steruje oś czasu: render z wideo nie zwija okien klipów
       w podkompozycjach, więc same data-start/duration nie wystarczą */
    .zdjecie {{ position: absolute; opacity: 0; }}
    .wnetrze {{ width: 100%; height: 100%; border-radius: {z['zaokraglenie_px']}px;
               overflow: hidden; box-shadow: {z['cien']}; }}
    .wnetrze img {{ display: block; width: 100%; height: 100%; object-fit: cover; }}
  </style>
  <div id="root" data-composition-id="zdjecia" data-width="{sz}" data-height="{wy}">
{chr(10).join(elementy)}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{chr(10).join(skrypt)}
    window.__timelines["zdjecia"] = tl;
  </script>
</template>
"""


def pierscien(o, poswiata=None, kolor=None, px=None, rozmycie=None):
    """Zaokrąglony obrys z cieni rozłożonych po okręgach (jeden pełny kolor, bez sumowania krycia).
    Z rozmyciem to samo daje miękką poświatę w kształcie obrysu."""
    kolor, px = kolor or o["kolor"], px or o["px"]
    rozm = o.get("rozmycie_px", 0) if rozmycie is None else rozmycie
    warstwy = []
    for r, kier in ((px, 32), (px * 0.6, 16), (px * 0.3, 8)):
        for k in range(kier):
            a = 2 * math.pi * k / kier
            warstwy.append(f"{r * math.cos(a):.2f}px {r * math.sin(a):.2f}px {rozm}px {kolor}")
    return ", ".join(warstwy + ([poswiata] if poswiata else []))


def cien_napisu(n):
    """text-shadow słowa: gruby, zaokrąglony obrys (pierścienie cieni w wielu kierunkach) + miękki cień,
    jak w filmach montażysty (4.11); bez obrysu sama poświata, jak dawniej."""
    o = n.get("obrys")
    if not o:
        return n["poswiata"]
    if n.get("blask"):
        return "none"          # obrys i poświata są warstwami ::after i ::before (scena_napisow)
    return pierscien(o, n.get("poswiata"))


def css_blasku(n):
    """Warstwy słowa (od dołu): ::before czarny obrys, ::after poświata w kolorze słowa (leży NA obrysie),
    na wierzchu samo słowo. --blask i --obrys animuje timeline (wejście), skala na całym słowie."""
    b, o = n.get("blask"), n.get("obrys")
    if not (b and o):
        return ""
    return f"""
    .slowo {{ position: relative; isolation: isolate; transform-origin: 50% 55%; --blask: {b['staly']}; --obrys: 1; }}
    .slowo::before, .slowo::after {{ content: attr(data-t); position: absolute; left: 0; top: 0; z-index: -1;
             white-space: nowrap; pointer-events: none; }}
    .slowo::before {{ color: {o['kolor']}; text-shadow: {pierscien(o, n.get('poswiata'))};
             opacity: calc({o.get('krycie', 1)} * var(--obrys)); }}
    .slowo::after {{ color: inherit; text-shadow: {b['cienie']}; opacity: var(--blask); }}"""


def css_kolorow_fraz(html):
    """Frazy z data-kolor: cały tekst w tym kolorze, bez cienia, obrysu i blasku (także słowa z akcentem)."""
    kolory = sorted({k for h in html for k in re.findall(r'data-kolor="([^"]+)"', h)})
    return "".join(f"""
    .fraza[data-kolor="{k}"] .linia, .fraza[data-kolor="{k}"] .slowo {{ color: {k} !important; text-shadow: none !important; }}
    .fraza[data-kolor="{k}"] .slowo::before, .fraza[data-kolor="{k}"] .slowo::after {{ content: none !important; display: none !important; }}"""
                   for k in kolory)


def scena_napisow(frazy, os_czasu, styl, font_sciezka):
    sz, wy = styl["kadr"]["szer"], styl["kadr"]["wys"]
    n, kol, f = styl["napis"], styl["kolory"], styl["font"]
    font_px = f["wysokosc_wersalika_px"] / styl["_wersalik_em"]
    ls = f["letter_spacing_em"]
    pil = ImageFont.truetype(font_sciezka, 200)

    def szerokosc(tekst, px):
        bb = pil.getbbox(tekst)
        return (bb[2] - bb[0]) * px / 200 + ls * px * len(tekst) + n.get("odstep_slow_em", 0) * px * tekst.count(" ")

    gora = n["srodek_pierwszej_linii_px"] - font_px * n["interlinia"] / 2
    html, dane = [], []
    for i, fraza in enumerate(frazy):
        # opcjonalny pierwszy element {"srodek_y_px": …} — fraza w innym miejscu niż reszta
        # (np. pod zdjęciem na pełnym kadrze, zanim ekran się podzieli)
        opcje = fraza[0] if fraza and isinstance(fraza[0], dict) else {}
        if opcje:
            fraza = fraza[1:]
        linie, biezaca = [], []
        for el in fraza:
            if el == "/":
                linie.append(biezaca); biezaca = []
            else:
                biezaca.append(el)
        linie.append(biezaca)

        # u montażysty bez przecinków i kropek, zostają ? i ! („BOXA?”, „DOWALONE!”)
        znaki = n.get("usun_znaki", "") if n.get("obrys") else ""
        linie = [[[s[0].rstrip(znaki) or s[0], *s[1:]] for s in linia] for linia in linie]
        linie_html, slowa_js = [], []
        # 4.12 (BUTY-AUTA): {"skala": 0.8, "max_szerokosc_px": 560} — mniejsza fraza obok twarzy, nie na niej
        font_frazy = font_px * opcje.get("skala", 1)
        max_szer = opcje.get("max_szerokosc_px", n["max_szerokosc_linii_px"])
        for li, linia in enumerate(linie):
            tekst = " ".join(s[0].upper() for s in linia)
            px = font_frazy
            # za długa linia dostaje mniejszy krój, tak jak w przykładach
            if szerokosc(tekst, px) > max_szer:
                px = font_frazy * max_szer / szerokosc(tekst, px)
            spany = []
            for si, s in enumerate(linia):
                t = os_czasu(s[1], luz=0.05)
                if t is None:
                    print(f"  ⚠ słowo '{s[0]}' ({s[1]} s) poza segmentami — pomijam")
                    continue
                kl = f" {s[2]}" if len(s) > 2 and s[2] else ""
                wid = f"w{i + 1}_{li + 1}_{si + 1}"
                spany.append(f'<span id="{wid}" class="slowo{kl}" data-t="{esc(s[0].upper())}">{esc(s[0].upper())}</span>')
                slowa_js.append((wid, max(t - n["wyprzedzenie_slowa_s"], 0)))
                ostatnie_zrodlo = s[1]
            linie_html.append(f'<div class="linia" style="font-size:{px:.1f}px">{" ".join(spany)}</div>')
        if not slowa_js:
            continue
        styl_frazy = []
        if "srodek_y_px" in opcje:
            styl_frazy.append(f'top:{opcje["srodek_y_px"] - font_frazy * n["interlinia"] / 2:.0f}px')
        # {"srodek_x_px": 330}: fraza wyśrodkowana w tym miejscu zamiast na środku kadru (np. obok postaci)
        if "srodek_x_px" in opcje:
            dx = opcje["srodek_x_px"] - sz / 2
            styl_frazy.append(f"left:{dx:.0f}px;right:{-dx:.0f}px")
        poz = f' style="{";".join(styl_frazy)}"' if styl_frazy else ""
        # {"kolor": …}: jednolity kolor frazy bez obrysu, poświaty i blasku (układ „karta”: czarne na jasnym tle)
        if opcje.get("kolor"):
            poz += f' data-kolor="{esc(opcje["kolor"])}"'
        html.append(f'    <div id="f{i + 1}" class="fraza"{poz}>\n      ' + "\n      ".join(linie_html) + "\n    </div>")
        dane.append([f"f{i + 1}", slowa_js[0][1], slowa_js, os_czasu.koniec_segmentu(ostatnie_zrodlo)])

    js = []
    for k, (fid, on, slowa, koniec_seg) in enumerate(dane):
        off = dane[k + 1][1] if k + 1 < len(dane) else None
        # 4.11 (FOCUS): po frazie szły ujęcia bez mowy (uczeń ogląda mecz) i „SCREENS BLOCKED AS WELL”
        # wisiało nad nimi 5 s, do następnej frazy. Fraza znika najpóźniej 0,4 s po końcu ujęcia
        # z jej ostatnim słowem; przy zwykłym cięciu między zdaniami następna fraza i tak przychodzi wcześniej.
        # 27.11 (Reakcje piłkarza Getafe): 0,4 s zapasu przenosiło napis jednej osoby na ujęcie drugiej
        # („napisy niedopasowane”). Fraza znika razem z ujęciem, do którego należy.
        if koniec_seg is not None and off is not None:
            off = min(off, max(koniec_seg + 0.02, on + 0.5))
        # 12.12 (BOX CS): ostatnia fraza nie miała końca i wisiała na następnych ujęciach bez napisów
        # (przy kodzie MIKOLAJ5 Mikołaj chciał czysty kadr). Ona też znika razem ze swoim ujęciem.
        if off is None and koniec_seg is not None:
            off = max(koniec_seg + 0.02, on + 0.5)
        js.append(f'    tl.set("#{fid}", {{ opacity: 1 }}, {on:.3f});')
        if off is not None:
            js.append(f'    tl.set("#{fid}", {{ opacity: 0 }}, {off:.3f});')
        for wid, t in slowa:
            w = n.get("wejscie") if n.get("blask") else None
            if not w:
                js.append(f'    tl.fromTo("#{wid}", {{ opacity: 0 }}, '
                          f'{{ opacity: 1, duration: {n["wejscie_slowa_s"]}, ease: "none" }}, {t:.3f});')
                continue
            # jak u montażysty (4.11): pojawia się, rośnie do 108% i wraca, rozbłyska poświatą,
            # a obrys dochodzi na końcu wejścia
            b = n["blask"]
            js.append(f'    tl.fromTo("#{wid}", {{ opacity: 0 }}, {{ opacity: 1, duration: {w["jasnosc_s"]}, ease: "none" }}, {t:.3f});')
            js.append(f'    tl.fromTo("#{wid}", {{ scale: 1 }}, {{ scale: {w["skala"]}, duration: {w["narost_s"]}, ease: "power2.out" }}, {t:.3f});')
            js.append(f'    tl.to("#{wid}", {{ scale: 1, duration: {w["powrot_s"]}, ease: "power2.inOut" }}, {t + w["powrot_od_s"]:.3f});')
            js.append(f'    tl.fromTo("#{wid}", {{ "--blask": 0 }}, {{ "--blask": {b["szczyt"]}, duration: {w["blask_szczyt_s"]}, ease: "none" }}, {t:.3f});')
            js.append(f'    tl.to("#{wid}", {{ "--blask": {b["staly"]}, duration: {w["blask_do_stalego_s"]}, ease: "power1.in" }}, {t + w["blask_szczyt_s"]:.3f});')
            js.append(f'    tl.fromTo("#{wid}", {{ "--obrys": 0 }}, {{ "--obrys": 1, duration: {w["obrys_s"]}, ease: "none" }}, {t + w["obrys_od_s"]:.3f});')

    return f"""<template>
  <style>
    @font-face {{
      font-family: "{f['rodzina']}";
      src: url("assets/fonts/{os.path.basename(font_sciezka)}") format("truetype");
    }}
    #root {{ position: absolute; inset: 0; }}
    /* fraza stoi od pierwszego słowa do pierwszego słowa następnej frazy;
       słowa są od razu na swoich docelowych miejscach i tylko się rozjaśniają */
    .fraza {{ position: absolute; left: 0; right: 0; top: {gora:.0f}px;
             text-align: center; opacity: 0; }}
    .linia {{ font-family: "{f['rodzina']}", sans-serif; line-height: {n['interlinia']};
             letter-spacing: {ls}em; word-spacing: {n.get('odstep_slow_em', 0)}em; white-space: nowrap; color: {kol['bialy']}; }}
    .slowo {{ display: inline-block; opacity: 0; text-shadow: {cien_napisu(n)}; }}{css_blasku(n)}
    .slowo.lawenda {{ color: {kol['lawenda']}; }}
    .slowo.zielony {{ color: {kol['zielony']}; }}{css_kolorow_fraz(html)}
  </style>
  <div id="root" data-composition-id="napisy" data-width="{sz}" data-height="{wy}"{' data-layout-allow-overlap' if n.get('obrys') else ''}>
{chr(10).join(html)}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js)}
    window.__timelines["napisy"] = tl;
  </script>
</template>
"""


# 3.11 (JESUS): między przebitkami jedna po drugiej prześwitywał Mikołaj: 0,06 s dziury przed sceną
# i przezroczyste wejście następnej animacji nad samym nagraniem. Przebitka, po której w ciągu
# PRZERWA_SKLEJ s zaczyna się następna, trwa do jej startu, a przed pełnoekranową jeszcze ZAKLADKA s
# pod jej wejściem. Przed Division tylko do startu: dolna połówka to nagranie i ma być widoczne.
PRZERWA_SKLEJ = 0.5
ZAKLADKA = 0.4


def tekst_w_grafice(html):
    """Widoczny tekst w przebitce (styl Apple ma być bez tekstu): napisy w znacznikach poza skryptami i stylami,
    tekst przypisany w skrypcie (textContent, innerText) i tekst między znacznikami w napisach JS (innerHTML).
    Encje i same znaki interpunkcji/kropki się nie liczą."""
    znaki = re.compile(r"[0-9A-Za-zÀ-žĄąĆćĘęŁłŃńÓóŚśŹźŻż]")
    bez = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    skrypty = re.findall(r"<script[^>]*>(.*?)</script>", bez, flags=re.S)
    znacznik = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", bez, flags=re.S)
    znaleziony = [t.strip() for t in re.findall(r">([^<]+)<", znacznik) if znaki.search(re.sub(r"&\w+;|\{\{[^}]*\}\}", "", t))]
    for sk in skrypty:
        if sk.strip() == "{{apple}}":
            continue
        sk = re.sub(r"//[^\n]*", "", sk)
        znaleziony += [m for m in re.findall(r"\.(?:textContent|innerText)\s*=\s*([^;\n]+)", sk)]
        for lit in re.findall(r"`[^`]*`|\"[^\"\n]*\"|'[^'\n]*'", sk):
            lit = re.sub(r"\$\{[^}]*\}", "", lit)      # wstawki ${…} to kod, nie tekst
            for t in re.findall(r">([^<>]*)<", lit):
                if znaki.search(t):
                    znaleziony.append(t.strip())
    return znaleziony


def wycinek_osoby(proj, os_czasu, on, off, wy):
    """30.11/1.12 (ZASADY GETAFE): postać wycięta z tła na czas przebitki [on, off] (czas filmu), z AKTUALNYCH
    segmentów, osobny wycinek dla każdego ujęcia. Jeden sklejony wycinek rozjeżdżał się z nagraniem o klatkę
    na każdym cięciu (podwójny człowiek). Zwraca [(ścieżka, start względem przebitki, długość)]."""
    kat = os.path.join(proj, "assets/wideo")
    wynik = []
    for n, (od, do, w) in enumerate(os_czasu.seg, 1):
        a, b = max(on, w), min(off, w + do - od)
        if b - a <= 0.01:
            continue
        sc = os.path.join(kat, f"seg_{n}.mp4")
        czesc = (sc, os.path.getmtime(sc), round(a - w, 3), round(b - a, 3))
        klucz = hashlib.sha1(json.dumps(czesc).encode()).hexdigest()[:12]
        cel = os.path.join(kat, f"osoba_{klucz}.webm")
        if not os.path.exists(cel):
            tmp = os.path.join(kat, f"_osoba_{klucz}.mp4")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{a - w:.3f}", "-t", f"{b - a:.3f}", "-i", sc,
                            "-an", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", tmp], check=True)
            glowa_karty(tmp, wy, cel)
            os.remove(tmp)
            if os.path.exists(cel + ".pas"):
                os.remove(cel + ".pas")
            print(f"  wycinek postaci (ujęcie {n}) {a:.2f}–{b:.2f} s → {os.path.basename(cel)}")
        wynik.append((os.path.relpath(cel, proj), round(a - on, 3), round(b - a, 3)))
    return wynik


def ruch_osoby(segmenty, os_czasu, on, off, sel):
    """JS dla wycinka postaci: te same przybliżenia (skala, środek, najazd) co ujęcia pod spodem w oknie [on, off],
    czasy względem startu przebitki. Bez tego wycięty człowiek stał w skali 1, a nagranie pod nim się przybliżało."""
    js = []
    for s, (od, do, w) in zip(segmenty, os_czasu.seg):
        kadry = s.get("_kadry_wzgl") or [[0.0, 1.0]]
        dl = do - od
        for j, k in enumerate(kadry):
            a = w + k[0]
            e = w + (kadry[j + 1][0] if j + 1 < len(kadry) else dl)
            if e <= on or a >= off or e <= a:
                continue
            s0 = float(k[1])
            s1 = float(k[2]) if len(k) > 2 else s0
            v = lambda t: s0 + (s1 - s0) * (t - a) / (e - a)
            t0, t1 = max(a, on), min(e, off)
            js.append(f'    tl.set("{sel}", {{ scale: {v(t0):.4f}, transformOrigin: "{s["_srodek"]}" }}, {t0 - on:.3f});')
            if abs(v(t1) - v(t0)) > 1e-4:
                js.append(f'    tl.fromTo("{sel}", {{ scale: {v(t0):.4f} }}, {{ scale: {v(t1):.4f}, duration: {t1 - t0:.3f}, '
                          f'ease: "none", immediateRender: false }}, {t0 - on:.3f});')
    return "\n".join(js)


def przebitki(lista, os_czasu, proj, styl, segmenty=()):
    """Pełnoekranowe animacje (B-roll) nad wszystkim. Plik HTML przebitki pisze się
    w czasie NAGRANIA: {{t:30.29}} zamienia się na czas względem startu przebitki,
    {{id}} na id kompozycji. Mowa leci dalej pod spodem."""
    sz, wy = styl["kadr"]["szer"], styl["kadr"]["wys"]
    hosty = []
    # po czasie: przy tym samym z późniejsza przebitka leży wyżej i przykrywa zakładkę poprzedniej
    lista = sorted(lista, key=lambda p: p["od"])
    czasy = [(os_czasu(p["od"], luz=0.05), os_czasu(p["do"], luz=0.05)) for p in lista]

    def division(p):
        seg = next((s for s in segmenty if s["od"] - 0.05 <= p["od"] <= s["do"] + 0.05), {})
        return (seg.get("uklad") or styl.get("uklad")) in ("division", "karta")

    for i, p in enumerate(lista, 1):
        on, off = czasy[i - 1]
        if on is None or off is None or off <= on:
            sys.exit(f"✗ przebitka {i} poza wyciętymi segmentami")
        nastepne = [(c[0], q) for c, q in zip(czasy, lista) if q is not p and c[0] is not None
                    and -0.01 <= c[0] - off <= PRZERWA_SKLEJ]
        if nastepne:
            start, q = min(nastepne, key=lambda x: x[0])
            nowy = min(start + (0 if division(q) else ZAKLADKA), os_czasu.dlugosc)
            if nowy > off:
                print(f"  przebitka {i} ({p['html']}) trwa {nowy - off:.2f} s dłużej, do wejścia następnej")
                off = nowy
        cid = f"przebitka-{i}"
        with open(os.path.join(proj, p["html"]), encoding="utf-8") as f:
            html = f.read()
        def wzgl(m):
            t = os_czasu(float(m.group(1)), luz=0.05)
            if t is None:
                t = os_czasu.na_ciecie(float(m.group(1)))
            if t is None:
                sys.exit(f"✗ przebitka {i}: czas {m.group(1)} poza segmentami")
            return f"{t - on:.3f}"
        html = re.sub(r"\{\{t:([\d.]+)\}\}", wzgl, html).replace("{{id}}", cid)
        if "{{osoba}}" in html:
            czesci = wycinek_osoby(proj, os_czasu, on, off, wy)
            m = re.search(r'<video\b[^>]*src="\{\{osoba\}\}"[^>]*>\s*</video>', html)
            if not m:
                sys.exit(f"✗ przebitka {i}: {{{{osoba}}}} musi być w src elementu <video>")
            wzor = m.group(0)
            # osobny <video> na każde ujęcie: przełącza się w tej samej chwili co nagranie pod spodem
            filmy = []
            for k, (sc, st, dl) in enumerate(czesci):
                # 1.12: kawałki NIE zachodzą na siebie (zakładka dawała klatkę podwójnego człowieka na cięciu).
                # Wycinek potrzebuje ~0,15 s na pierwszą klatkę: przebitkę z efektem „za osobą” zaczynaj ~0,4 s
                # wcześniej, w poprzednim ujęciu z tą osobą (LEKCJE §101).
                v = re.sub(r'\bid="([^"]*)"', lambda x: f'id="{x.group(1)}-{k}"', wzor, count=1)
                v = re.sub(r'data-start="[^"]*"', f'data-start="{st:.3f}"', v, count=1)
                v = v.replace("{{osoba}}", sc).replace("{{osoba_dl}}", f"{dl:.3f}")
                v = re.sub(r'data-duration="[^"]*"', f'data-duration="{dl:.3f}"', v, count=1)
                filmy.append(v)
            # wycinek w opakowaniu, które dostaje ten sam ruch kadru co nagranie (.clip nie wolno transformować)
            html = html.replace(wzor, '<div class="osoba-kadr" style="position:absolute;inset:0">'
                                + "".join(filmy) + "</div>", 1)
            ruch = ruch_osoby(segmenty, os_czasu, on, off, ".osoba-kadr")
            if ruch and "window.__timelines" in html:
                i_tl = html.rfind("window.__timelines")
                html = html[:i_tl] + "// ruch kadru pod spodem (generator)\n" + ruch + "\n    " + html[i_tl:]
        # styl Apple (presety/apple): <script>{{apple}}</script> = biblioteka ruchu i wyglądu Apple
        if "{{apple}}" in html:
            tekst = tekst_w_grafice(html)
            if tekst:
                sys.exit(f"✗ przebitka {i} ({p['html']}): w stylu Apple grafika jest BEZ TEKSTU (jedyny tekst filmu "
                         f"to napisy Mikołaja, 5.11.2026), a znalazłem: {', '.join(repr(t) for t in tekst[:6])}. "
                         "Zamień słowa i liczby na ikony, kształty, belki a-belka albo usuń je. Napis, o który Mikołaj "
                         "WPROST prosi w opisie (np. nazwa modelu nad wideo), wstaw przez Apple.napis(\"…\", x, y).")
            # 6.11: wyjątek — napisy, o które Mikołaj prosi wprost (Apple.napis), widać w logu do sprawdzenia
            prosby = re.findall(r"Apple\.napis\(\s*([\"'`])(.*?)\1", html)
            if prosby:
                print(f"  przebitka {i}: napisy z prośby Mikołaja: {', '.join(repr(t) for _, t in prosby)}")
            with open(APPLE_JS, encoding="utf-8") as f:
                html = html.replace("{{apple}}", f.read())
        with open(os.path.join(proj, f"compositions/{cid}.html"), "w", encoding="utf-8") as f:
            f.write(html)
        hosty.append(f"""      <div id="{cid}" data-composition-id="{cid}" data-composition-src="compositions/{cid}.html"
        data-start="{on:.3f}" data-duration="{off - on:.3f}" data-track-index="{4 + i}" data-track-kind="graphics"
        data-width="{sz}" data-height="{wy}" style="z-index: {p.get('z', 4)}"></div>""")
    return hosty


def dzwieki(lista, os_czasu, proj):
    """Efekty dźwiękowe: "od" w czasie nagrania + "przesuniecie_s" (np. ujemne,
    żeby szczyt wypadł na obrazie), "glosnosc" (1 = 0 dB). Pliki trafiają do assets/sfx."""
    os.makedirs(os.path.join(proj, "assets/sfx"), exist_ok=True)
    el = []
    for i, d in enumerate(lista, 1):
        t = os_czasu(d["od"], luz=0.05)
        if t is None:
            sys.exit(f"✗ dźwięk {i} ({d['plik']}) poza segmentami")
        t = max(t + d.get("przesuniecie_s", 0), 0)
        zr = os.path.normpath(os.path.join(proj, d["plik"]))
        nazwa = os.path.basename(zr)
        shutil.copy(zr, os.path.join(proj, "assets/sfx", nazwa))
        dl = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", zr],
                                  capture_output=True, text=True).stdout.strip())
        dl = min(dl, os_czasu.dlugosc - t)
        el.append(f'      <audio id="sfx{i}" class="clip" src="assets/sfx/{esc(nazwa)}" data-start="{t:.3f}" '
                  f'data-duration="{dl:.3f}" data-track-index="{20 + i}" data-volume="{d.get("glosnosc", 0.35)}"></audio>')
    return el


def awatar_kanalu(plan, proj):
    """Awatar w animacji obserwowania to ZAWSZE profilowe kanału z INSTRUCTIONS/marka, nigdy kadr z nagrania.
    2.11 (Diomande): Claude wpisał klatkę z filmu (assets/gora/awatar.jpg) i w kółku było pół twarzy
    Mikołaja zamiast grafiki Time for Football TV. Kanał: plan.obserwuj.kanal, inaczej po napisach
    (edytorskie = Time for Marketing, reszta = Time for Football)."""
    ob = plan["obserwuj"]
    kanal = ob.get("kanal") or ("tfm" if "frazy_edytorskie" in plan else "tff")
    marka = os.path.join(INSTR, "marka")
    wzor = next((os.path.join(marka, f) for f in sorted(os.listdir(marka)) if f.startswith(f"awatar_{kanal}.")), None)
    if not wzor:
        sys.exit(f"✗ brak profilowego kanału {kanal} w {marka}")
    podany = os.path.normpath(os.path.join(proj, ob["awatar"])) if ob.get("awatar") else None
    md5 = lambda f: hashlib.md5(open(f, "rb").read()).hexdigest()
    if podany and (not os.path.exists(podany) or md5(podany) != md5(wzor)):
        print(f"  ⚠ awatar z planu ({ob['awatar']}) to nie profilowe kanału, biorę {os.path.relpath(wzor, INSTR)}")
    return wzor


def scena_glowna(segmenty, os_czasu, styl, z_obserwuj=False, hosty_przebitek=(), audio=()):
    sz, wy = styl["kadr"]["szer"], styl["kadr"]["wys"]
    hosty, t = [], 0.0
    for i, s in enumerate(segmenty, 1):
        dl = s["do"] - s["od"]
        hosty.append(f"""      <div id="ujecie-{i}" data-composition-id="ujecie-{i}"
        data-composition-src="compositions/ujecie-{i}.html"
        data-start="{t:.3f}" data-duration="{dl:.3f}" data-track-index="0"
        data-track-kind="graphics" data-width="{sz}" data-height="{wy}" style="z-index: 1"></div>""")
        t += dl
    D = os_czasu.dlugosc
    return f"""<!doctype html>
<html lang="pl">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={sz}, height={wy}" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {sz}px; height: {wy}px; overflow: hidden; background: #000; }}
      #root {{ width: 100%; height: 100%; }}
    </style>
  </head>
  <body>
    <!-- wygenerowane przez INSTRUCTIONS/scripts/zbuduj_rolke.py z plan.json —
         zmieniaj plan i generuj ponownie, nie edytuj tego pliku ręcznie -->
    <div id="root" data-composition-id="main" data-start="0" data-duration="{D:.3f}"
         data-width="{sz}" data-height="{wy}">
{chr(10).join(hosty)}
      <div id="zdjecia" data-composition-id="zdjecia" data-composition-src="compositions/zdjecia.html"
        data-start="0" data-duration="{D:.3f}" data-track-index="1" data-track-kind="graphics"
        data-width="{sz}" data-height="{wy}" style="z-index: 2"></div>
      {('<div id="obserwuj" data-composition-id="obserwuj" data-composition-src="compositions/obserwuj.html" '
        f'data-start="0" data-duration="{D:.3f}" data-track-index="3" data-track-kind="graphics" '
        f'data-width="{sz}" data-height="{wy}" style="z-index: 2"></div>') if z_obserwuj else ""}
      <div id="napisy" data-composition-id="napisy" data-composition-src="compositions/napisy.html"
        data-start="0" data-duration="{D:.3f}" data-track-index="2" data-track-kind="captions"
        data-width="{sz}" data-height="{wy}" style="z-index: 3"></div>
{chr(10).join(hosty_przebitek)}
{chr(10).join(audio)}
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""


# --------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--podglad", action="store_true",
                    help="szybki render (draft, 30 kl/s) do out/podglad.mp4, bez przenoszenia do 'wynik'")
    ap.add_argument("--bez-ciecia", dest="bez_ciecia", action="store_true",
                    help="nie wycinaj segmentów ponownie (szybciej przy zmianach napisów)")
    a = ap.parse_args()

    plan_sciezka = os.path.abspath(a.plan)
    proj = os.path.dirname(plan_sciezka)
    with open(plan_sciezka, encoding="utf-8") as f:
        plan = json.load(f)
    with open(os.path.join(INSTR, "styl.json"), encoding="utf-8") as f:
        baza = json.load(f)
    if "frazy_edytorskie" in plan and "zdjecie" in baza.get("edytorski", {}):
        # styl edytorski ma własne, płynne wejście i wyjście zdjęć; plan może je dalej nadpisać
        baza["zdjecie"] = scal(baza["zdjecie"], baza["edytorski"]["zdjecie"])
    styl = scal(baza, plan.get("styl"))
    # obrys należy do napisów TFF; plan z własnym krojem (Division: Bebas Neue) ma swoją poświatę
    if "font" in (plan.get("styl") or {}) and "obrys" not in ((plan.get("styl") or {}).get("napis") or {}):
        styl["napis"].pop("obrys", None)
    if "fps" in plan:
        styl["kadr"]["fps"] = plan["fps"]
    styl["odszumianie"] = bool(plan.get("odszumianie"))
    # 10.12 (UNITED CZY UNITED, mikrofon odłożony obok: „popraw jeszcze raz dźwięk”): "filtr_glosu" = łańcuch
    # filtrów ffmpeg na głos każdego segmentu (po wzmocnieniu do LUFS, przed limiterem), np. EQ + kompresor.
    # "filtr_glosu": true = FILTR_GLOSU_DALEKI (głos z daleka: mniej dudnienia, więcej wyrazistości).
    fg = plan.get("filtr_glosu")
    styl["filtr_glosu"] = FILTR_GLOSU_DALEKI if fg is True else (fg or None)

    font_zr = os.path.join(INSTR, styl["font"]["plik"])
    pil = ImageFont.truetype(font_zr, 1000)
    bb = pil.getbbox("H")
    styl["_wersalik_em"] = (bb[3] - bb[1]) / 1000

    segmenty = sorted(plan["segmenty"], key=lambda s: s["od"])
    for s in segmenty:
        s["_zrodlo"] = os.path.normpath(os.path.join(proj, s.get("zrodlo", plan["zrodlo"])))
        s["_od"] = s["od"] - s.get("przesuniecie", 0)
    os_czasu = Os(segmenty)
    print(f"▸ {len(segmenty)} segmenty, film {os_czasu.dlugosc:.2f} s")

    for kat in ("assets/wideo", "assets/img", "assets/fonts", "compositions"):
        os.makedirs(os.path.join(proj, kat), exist_ok=True)
    shutil.copy(font_zr, os.path.join(proj, "assets/fonts"))

    if not a.bez_ciecia:
        wytnij(segmenty, os.path.join(proj, "assets/wideo"),
               plan.get("glosnosc_lufs", -16), styl, bool(plan.get("wyrownaj_klipy")))

    # stare sceny z poprzednich generacji: ujecie-N ponad obecną liczbę
    for p in os.listdir(os.path.join(proj, "compositions")):
        m = re.match(r"ujecie-(\d+)\.html$", p)
        if m and int(m.group(1)) > len(segmenty):
            os.remove(os.path.join(proj, "compositions", p))

    for i, s in enumerate(segmenty, 1):
        if (s.get("uklad") or styl.get("uklad")) == "karta":
            ka = {**KARTA, **styl.get("karta", {})}
            wideo = os.path.join(proj, f"assets/wideo/seg_{i}.mp4")
            k = kadr_karty(wideo, ka, s.get("karta"))
            if k["pas"] > 0:
                glowa_karty(wideo, k["pas"], os.path.join(proj, f"assets/wideo/seg_{i}_glowa.webm"))
            print(f"  segment {i} (karta): skala {k['skala']:.2f}, nagranie od ({k['lewo']:.0f}, {k['gora']:.0f})"
                  + ("" if k["twarz"] else " — NIE ZNALAZŁEM TWARZY, kadr domyślny")
                  + (f", głowa nad kartą z {k['pas']} wierszy" if k["pas"] > 0 else ", głowa nie sięga karty"))
            if any(abs(k[1] - 1.0) > 1e-3 for k in s.get("kadry", [])):
                print(f"  ⚠ segment {i} (karta): przybliżenia „kadry” są pomijane (wzór ich nie ma)")
            with open(os.path.join(proj, f"compositions/ujecie-{i}.html"), "w", encoding="utf-8") as f:
                f.write(scena_karty(i, s["do"] - s["od"], styl, k, k["pas"] > 0))
            continue
        srodek = None
        # 30.11 (ZASADY GETAFE: „zrób bardzo mocne przybliżenie na niego”): segment z "kadry_reczne": true zostaje
        # z kadrami z planu i własnym "srodek_przyblizenia" (np. "330px 620px" = twarz tej osoby w kadrze 1080×1920)
        if s.get("kadry_reczne"):
            srodek = s.get("srodek_przyblizenia")
            print(f"  segment {i}: {len(s.get('kadry', []))} przybliżeń (ręczne), środek {srodek or 'ze stylu'}")
        elif plan.get("przyblizenia") == "dynamiczne" and (s.get("uklad") or styl.get("uklad")) != "division":
            cfg = {**PRZYBLIZENIA, **styl.get("przyblizenia", {})}
            s["kadry"] = kadry_dynamiczne(s, i - 1, slowa_planu(plan.get("frazy")), cfg)
            srodek = srodek_przyblizenia(os.path.join(proj, f"assets/wideo/seg_{i}.mp4"), styl["kadr"]["szer"],
                                         cfg["blisko"] + cfg["najazd_max"], plan.get("przyblizenia_kotwica"))
            print(f"  segment {i}: {len(s['kadry'])} przybliżeń (dynamiczne), środek {srodek or 'ze stylu'}")
        kadry = [[round(k[0] - s["od"], 3), *k[1:]] for k in s.get("kadry", [[s["od"], 1.0]])]
        # dla wycinka postaci w przebitkach ({{osoba}}): ten sam ruch kadru co pod spodem
        s["_kadry_wzgl"], s["_srodek"] = kadry, srodek or styl["kadr_srodek_przyblizenia"]
        y0 = s.get("zrodlo_y0")
        # Division: kadr liczony z twarzy w tym ujęciu, chyba że plan ustawia go ręcznie
        # ("kadr_twarzy": false w segmencie). Ręczne zrodlo_y0 bez tego klucza jest pomijane,
        # bo zgadywane wartości zostawiały pustą ścianę nad głową.
        if (s.get("uklad") or styl.get("uklad")) == "division" and s.get("kadr_twarzy", True):
            dv = {**DIVISION, **styl.get("division", {})}
            zmierzone = kadr_twarzy(os.path.join(proj, f"assets/wideo/seg_{i}.mp4"),
                                    dv["panel_h"], styl["kadr"]["wys"])
            if zmierzone is not None:
                y0 = zmierzone
                print(f"  segment {i} (Division): twarz na środku dolnej połówki → zrodlo_y0 = {y0}")
            else:
                print(f"  segment {i} (Division): nie znalazłem twarzy, zrodlo_y0 = {y0 if y0 is not None else dv['zrodlo_y0']}")
        with open(os.path.join(proj, f"compositions/ujecie-{i}.html"), "w", encoding="utf-8") as f:
            f.write(scena_ujecia(i, s["do"] - s["od"], kadry, styl, y0, s.get("uklad"), srodek))

    for d in plan.get("zdjecia", []):
        d["_sciezka"] = os.path.normpath(os.path.join(proj, d["plik"]))
    with open(os.path.join(proj, "compositions/zdjecia.html"), "w", encoding="utf-8") as f:
        f.write(scena_zdjec(plan.get("zdjecia", []), os_czasu, styl, os.path.join(proj, "assets/img")))
    with open(os.path.join(proj, "compositions/napisy.html"), "w", encoding="utf-8") as f:
        if "frazy_edytorskie" in plan:
            import edytorski
            f.write(edytorski.scena_napisow_edytorska(plan["frazy_edytorskie"], os_czasu, styl, INSTR, proj))
        else:
            # układ „karta”: fraza zaczynająca się w takim segmencie stoi nad kartą (napis_y), jak we wzorze,
            # chyba że plan sam podał jej srodek_y_px
            karty = [s for s in segmenty if (s.get("uklad") or styl.get("uklad")) == "karta"]
            frazy = []
            for fr in plan["frazy"]:
                pierwsze = next((el for el in fr if isinstance(el, list)), None)
                if (karty and pierwsze and not (fr and isinstance(fr[0], dict))
                        and any(s["od"] - 0.05 <= pierwsze[1] <= s["do"] + 0.05 for s in karty)):
                    y = {**KARTA, **styl.get("karta", {})}["napis_y"]
                    if "/" in fr:   # dwie linie: druga nie może wejść na włosy nad kartą (test 5.11)
                        # 5.11 wieczór: o pół linii, nie całą — przy całej pierwsza linia wchodziła na grafikę
                        # (pas y 40–560); po podniesieniu układu włosy zaczynają się dopiero ~790 px
                        y -= styl["font"]["wysokosc_wersalika_px"] / styl["_wersalik_em"] * styl["napis"]["interlinia"] / 2
                    fr = [{"srodek_y_px": round(y), "kolor": {**KARTA, **styl.get("karta", {})}["napis_kolor"]}, *fr]
                frazy.append(fr)
            f.write(scena_napisow(frazy, os_czasu, styl, font_zr))
    obserwuj = plan.get("obserwuj")
    if obserwuj:
        import edytorski
        with open(os.path.join(proj, "compositions/obserwuj.html"), "w", encoding="utf-8") as f:
            division = any((s.get("uklad") or styl.get("uklad")) == "division" for s in segmenty)
            f.write(edytorski.scena_obserwuj(obserwuj, os_czasu, styl, proj, awatar_kanalu(plan, proj), division))
    for p in os.listdir(os.path.join(proj, "compositions")):
        if p.startswith("przebitka-"):
            os.remove(os.path.join(proj, "compositions", p))
    hosty_p = przebitki(plan.get("przebitki", []), os_czasu, proj, styl, segmenty)
    audio = dzwieki(plan.get("dzwieki", []), os_czasu, proj)
    with open(os.path.join(proj, "index.html"), "w", encoding="utf-8") as f:
        f.write(scena_glowna(segmenty, os_czasu, styl, bool(obserwuj), hosty_p, audio))
    print("  kompozycje zapisane")

    if a.render or a.podglad:
        r = subprocess.run(HF + ["check"], cwd=proj, capture_output=True, text=True)
        # 3.11 (JESUS): przy obciążonym komputerze check przekroczył swój limit czasu (check_runtime_failure),
        # a drugi raz przeszedł bez błędów. Sam limit czasu to nie błąd planu, więc jeszcze jedna próba.
        for proba in (1, 2):
            if "Check passed" in r.stdout + r.stderr or "check_runtime_failure" not in r.stdout + r.stderr:
                break
            print(f"  hyperframes check przekroczył limit czasu (komputer zajęty?), próba {proba + 1}…")
            r = subprocess.run(HF + ["check"], cwd=proj, capture_output=True, text=True)
        # 8.11 (KORZYSTANIE Z AI): check ogląda film w przeglądarce; nasze kawałki nagrania (1080×1920, 50 kl/s,
        # ~25 Mb/s) przeglądarka podmienia na lżejszą kopię „tylko do podglądu”, a przy zajętym komputerze
        # zrobienie tej kopii kończy się „422 loading assets/wideo/seg_N.mp4”. Hyperframes sam pisze, że render
        # na tym nie cierpi. Gdy to JEDYNE błędy: próba jeszcze raz, a potem idziemy dalej z ostrzeżeniem.
        def tylko_kopia_podgladu(r):
            m = re.search(r"Report: (.+\.json)", r.stdout + r.stderr)
            if "Check passed" in r.stdout + r.stderr or not m or not os.path.exists(m.group(1).strip()):
                return False
            rap = json.load(open(m.group(1).strip(), encoding="utf-8"))
            bledy = [f for sek in rap.values() if isinstance(sek, dict)
                     for f in sek.get("findings", []) if f.get("severity") == "error"]
            return bool(bledy) and all(f.get("code") == "http_error" and "assets/wideo/" in f.get("message", "")
                                       and f.get("message", "").startswith("422") for f in bledy)
        if tylko_kopia_podgladu(r):
            print("  check: przeglądarka nie zrobiła lekkiej kopii nagrania (komputer zajęty?), jeszcze raz…")
            r = subprocess.run(HF + ["check"], cwd=proj, capture_output=True, text=True)
            if tylko_kopia_podgladu(r):
                print("  ⚠ check: jedyny błąd to kopia podglądowa nagrania w przeglądarce (422) — render jej nie "
                      "używa, idę dalej")
                r = subprocess.CompletedProcess(r.args, 0, r.stdout + "\nCheck passed (z ostrzeżeniem 422)", r.stderr)
        if "Check passed" not in r.stdout + r.stderr:
            print(r.stdout[-2500:])
            sys.exit("✗ hyperframes check nie przeszedł — popraw plan, zanim wyrenderujesz")
        out = os.path.join(proj, "out", "podglad.mp4" if a.podglad else "render.mp4")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        # --sdr: telefony nagrywają w HDR (HLG, BT.2020), a przykłady są w SDR.
        # Bez tej flagi HyperFrames sam przełącza wynik na HDR HEVC 10-bit.
        log = os.path.join(proj, "out", "render.log")
        # podgląd: połowa klatek i szybki enkoder — do oceny montażu, nie do publikacji
        fps, jakosc = (30, "draft") if a.podglad else (styl["kadr"]["fps"], "delivery")
        polecenie = HF + ["render", "--fps", str(fps), "--quality", jakosc, "--sdr", "--output", out]
        # Kilka wątków zapisuje każdą klatkę na dysk (~60 MB na sekundę filmu). Przy małej
        # ilości wolnego miejsca jeden wątek przesyła klatki prosto do enkodera (LEKCJE §24).
        wolne = shutil.disk_usage(tempfile.gettempdir()).free
        if wolne < os_czasu.dlugosc * 60e6 * 1.5:
            print(f"  mało miejsca na dysku ({wolne / 1e9:.1f} GB) → render jednym wątkiem, bez klatek na dysku")
            polecenie += ["--workers", "1"]
        # 1.12 (ZASADY GETAFE): w nocy, przy uśpionym ekranie, macOS wstrzymuje grafikę i Chrome z GPU wisiał na
        # każdej klatce (Page.captureScreenshot timed out, 3 renderu po 25–50 min). Najpierw zwykły render z krótszym
        # limitem, a gdy padnie na zawieszeniu przeglądarki — od razu drugi w trybie programowym (SwiftShader).
        with open(log, "w") as lf:
            r = subprocess.run(polecenie + ["--protocol-timeout", "90000"], cwd=proj, stdout=lf, stderr=subprocess.STDOUT)
        if r.returncode != 0 and re.search(r"timed out|Runtime\.evaluate|captureScreenshot", open(log, errors="ignore").read()):
            print("  przeglądarka z GPU się zawiesiła (uśpiony ekran?) → render jeszcze raz bez GPU")
            with open(log, "a") as lf:
                lf.write("\n\n==== drugie podejście: --no-browser-gpu ====\n")
                lf.flush()
                r = subprocess.run(polecenie + ["--no-browser-gpu"], cwd=proj, stdout=lf, stderr=subprocess.STDOUT)
        if r.returncode != 0:
            sys.exit(f"✗ render nie powiódł się — pełny log: {log}")
        if a.podglad:
            print(f"✓ podgląd {out}")
            return
        cel = os.path.normpath(os.path.join(proj, plan["wynik"]))
        shutil.move(out, cel)   # przeniesienie, nie kopia — bez duplikatu na dysku (LEKCJE §24)
        print(f"✓ {cel}")


if __name__ == "__main__":
    main()
