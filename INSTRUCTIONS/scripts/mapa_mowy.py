#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Mapa mowy: słowa z dokładnymi czasami + fragmenty mowy i ciszy.

Łączy dwa źródła, bo żadne nie wystarcza samo:
  * Parakeet (przez HyperFrames) daje dobry tekst i kolejność słów, ale jego
    znaczniki leżą na siatce 80 ms i startują 0,1–0,35 s za wcześnie;
  * obwiednia głośności co 10 ms (z ffmpeg) zna dokładne granice mowy, ale nie
    wie, jakie słowa w nich padły.

Dla każdego fragmentu mowy wykrytego z obwiedni skrypt mapuje liniowo czasy
słów Parakeeta tak, by pierwsze słowo zaczynało się na początku fragmentu, a
ostatnie kończyło na jego końcu. Potem każdy start słowa dociąga do lokalnego
dołka głośności (granicy sylab), jeśli taki jest w promieniu 60 ms.

Uruchomienie:
    python3 mapa_mowy.py NAGRANIE.MOV [--wynik mapa.json] [--prog -52]
Wynik (JSON):
    {"fragmenty": [{"start","koniec","slowa":[{"tekst","start","koniec"}]}],
     "cisze": [[start, koniec], ...]}
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np

KROK = 0.01            # s — rozdzielczość obwiedni
MIN_CISZA = 0.12       # s — krótsza przerwa nie dzieli fragmentu
MIN_MOWA = 0.10        # s — krótszy „fragment" to trzask, nie mowa


def wav16k(zrodlo, katalog):
    cel = os.path.join(katalog, "glos.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", zrodlo, "-vn",
                    "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", cel],
                   check=True)
    return cel


def obwiednia(sciezka):
    w = wave.open(sciezka)
    sr = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32768
    hop = int(KROK * sr)
    n = len(x) // hop
    ramki = x[:n * hop].reshape(n, hop)
    return 20 * np.log10(np.maximum(np.sqrt((ramki ** 2).mean(axis=1)), 1e-6))


def fragmenty_mowy(env, prog):
    mowa = env > prog
    wynik, start = [], None
    for i, m in enumerate(mowa):
        if m and start is None:
            start = i
        if not m and start is not None:
            wynik.append([start, i])
            start = None
    if start is not None:
        wynik.append([start, len(mowa)])
    # sklej przerwy krótsze niż MIN_CISZA, wyrzuć trzaski krótsze niż MIN_MOWA
    sklejone = []
    for a, b in wynik:
        if sklejone and (a - sklejone[-1][1]) * KROK < MIN_CISZA:
            sklejone[-1][1] = b
        else:
            sklejone.append([a, b])
    return [(a * KROK, b * KROK) for a, b in sklejone if (b - a) * KROK >= MIN_MOWA]


def slowa_parakeet(sciezka):
    """Uruchamia Parakeet przez HyperFrames i zbiera strumień słów."""
    p = subprocess.run(["npx", "--yes", "hyperframes", "transcribe", sciezka,
                        "--engine", "parakeet", "--json"],
                       capture_output=True, text=True)
    slowa, silnik = [], None
    for strumien in (p.stdout, p.stderr):
        for linia in (strumien or "").splitlines():
            linia = linia.strip()
            if not linia.startswith("{"):
                continue
            try:
                d = json.loads(linia)
            except json.JSONDecodeError:
                continue
            if d.get("type") == "words":
                slowa += d.get("words", [])
            if d.get("ok"):
                silnik = d.get("engine")
    if silnik != "parakeet":
        # HyperFrames potrafi po cichu wrócić do Whispera (np. przy --language),
        # a jego czasy w 7-sekundowych paczkach są bezużyteczne do cięcia
        sys.exit(f"✗ transkrypcja poszła przez '{silnik}', nie przez Parakeet. "
                 "Zainstaluj: npx hyperframes models install parakeet")
    return [{"tekst": s["text"], "start": float(s["start"]), "koniec": float(s["end"])}
            for s in slowa]


def mikropauzy(env, fs, fk, prog):
    """Krótkie pauzy wewnątrz fragmentu (oddech, przerwa między frazami).
    Liczone wyższym progiem niż fragmenty, żeby złapać przerwy, w których
    głośność spada, ale nie do szumu tła. Dołki między sylabami są za krótkie
    (< 60 ms) i tu nie wchodzą — wcześniejsza wersja się na nich wykładała."""
    a, b = int(fs / KROK), int(fk / KROK)
    cicho = env[a:b] < prog
    wynik, start = [], None
    for i, c in enumerate(cicho):
        if c and start is None:
            start = i
        if not c and start is not None:
            if (i - start) * KROK >= 0.06:
                wynik.append(((a + start) * KROK, (a + i) * KROK))
            start = None
    return wynik


def przypisz(slowa, fragmenty):
    """Każde słowo do najbliższego fragmentu. Parakeet startuje za wcześnie,
    więc środek słowa przesuwamy o typowe +0,15 s przed porównaniem."""
    grupy = [[] for _ in fragmenty]
    for s in slowa:
        m = (s["start"] + s["koniec"]) / 2 + 0.15
        odl = [0 if fs <= m <= fk else min(abs(m - fs), abs(m - fk)) for fs, fk in fragmenty]
        grupy[int(np.argmin(odl))].append(s)
    return grupy


def dociagnij(slowa, fragmenty, env, prog_pauzy):
    """Poprawia czasy Parakeeta tylko tam, gdzie wiadomo, że się myli.

    Porównanie z obwiednią pokazało, że wewnątrz zdania surowe starty
    Parakeeta trafiają z dokładnością ±0,1 s. Myli się w trzech miejscach:
      1. pierwsze słowo po ciszy startuje nawet 0,35 s za wcześnie
         → start = początek fragmentu z obwiedni;
      2. słowo po wyraźnej pauzie startuje w pauzie albo tuż przed nią
         → start = koniec pauzy;
      3. ostatnie słowo przed ciszą ma przeciągnięty koniec
         → koniec = koniec fragmentu."""
    wynik = []
    for (fs, fk), w in zip(fragmenty, przypisz(slowa, fragmenty)):
        if not w:
            continue
        pauzy = mikropauzy(env, fs, fk, prog_pauzy)
        starty = [fs] + [s["start"] for s in w[1:]]
        for i in range(1, len(w)):
            for ps, pk in pauzy:
                if ps - 0.2 <= starty[i] <= pk + 0.15:
                    starty[i] = pk
                    break
        # starty muszą rosnąć i mieścić się we fragmencie
        for i in range(1, len(starty)):
            starty[i] = min(max(starty[i], starty[i - 1] + 0.05), fk - 0.05 * (len(starty) - i))
        mapowane = []
        for i, s in enumerate(w):
            kon = starty[i + 1] if i + 1 < len(w) else fk
            mapowane.append({"tekst": s["tekst"], "start": round(starty[i], 3),
                             "koniec": round(kon, 3)})
        wynik.append({"start": round(fs, 3), "koniec": round(fk, 3), "slowa": mapowane})
    return wynik


def wykres(env, mapa, prog, cel, px_na_s=160):
    """Obwiednia z naniesionymi startami słów — kontrola wzrokowa cięć."""
    from PIL import Image, ImageDraw
    W, H = int(len(env) * KROK * px_na_s) + 40, 300
    im = Image.new("RGB", (W, H), (18, 18, 22))
    d = ImageDraw.Draw(im)
    y = lambda db: int(H - 40 - (max(db, -75) + 75) / 75 * (H - 70))
    d.line([(20, y(prog)), (W - 20, y(prog))], fill=(90, 60, 60))
    pkt = [(20 + i * KROK * px_na_s, y(v)) for i, v in enumerate(env)]
    d.line(pkt, fill=(120, 190, 255), width=1)
    for s in range(int(len(env) * KROK) + 1):
        x = 20 + s * px_na_s
        d.line([(x, H - 36), (x, H - 30)], fill=(150, 150, 150))
        d.text((x - 4, H - 26), str(s), fill=(150, 150, 150))
    for f in mapa:
        x0, x1 = 20 + f["start"] * px_na_s, 20 + f["koniec"] * px_na_s
        d.rectangle([x0, 8, x1, 14], fill=(80, 200, 120))
        for n, s in enumerate(f["slowa"]):
            x = 20 + s["start"] * px_na_s
            d.line([(x, 18), (x, H - 40)], fill=(239, 129, 250))
            d.text((x + 2, 20 + (n % 4) * 12), s["tekst"], fill=(255, 255, 255))
    im.save(cel)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nagranie")
    ap.add_argument("--wynik", default=None)
    ap.add_argument("--wykres", default=None, help="PNG z obwiednią i startami słów")
    ap.add_argument("--prog", type=float, default=None,
                    help="próg mowy w dB; domyślnie szum tła + 15 dB")
    a = ap.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        wav = wav16k(a.nagranie, tmp)
        env = obwiednia(wav)
        prog = a.prog if a.prog is not None else float(np.percentile(env, 10)) + 15
        frag = fragmenty_mowy(env, prog)
        slowa = slowa_parakeet(wav)

    # pauzy między słowami: wyższy próg niż cisza między fragmentami
    prog_pauzy = float(np.percentile(env, 10)) + 28
    mapa = dociagnij(slowa, frag, env, prog_pauzy)
    cisze, poprz = [], 0.0
    for f in frag:
        if f[0] - poprz > 0:
            cisze.append([round(poprz, 3), round(f[0], 3)])
        poprz = f[1]
    wynik = {"zrodlo": os.path.abspath(a.nagranie), "prog_db": round(prog, 1),
             "fragmenty": mapa, "cisze": cisze}

    cel = a.wynik or os.path.splitext(a.nagranie)[0] + ".mapa.json"
    with open(cel, "w", encoding="utf-8") as f:
        json.dump(wynik, f, ensure_ascii=False, indent=1)
    if a.wykres:
        wykres(env, mapa, prog, a.wykres)

    print(f"próg mowy {prog:.1f} dB, {len(mapa)} fragmentów → {cel}")
    for f in mapa:
        print(f"\n[{f['start']:6.2f}–{f['koniec']:6.2f}]")
        print("   " + "  ".join(f"{s['tekst']}@{s['start']:.2f}" for s in f["slowa"]))


if __name__ == "__main__":
    main()
