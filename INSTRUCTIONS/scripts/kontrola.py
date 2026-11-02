#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Kontrola gotowej rolki — lista z SKILL.md §7 w jednej komendzie.

Sprawdza GOTOWY plik (nie podgląd):
  1. format: 1080x1920, fps z planu, SDR, jest audio, długość jak w planie;
  2. dźwięk: głośność w zakresie dla social, brak ciszy dłuższej niż 0,6 s;
  3. zgodność napisów z mową: dla pierwszego słowa każdej frazy, która
     zaczyna się po ciszy, mierzy początek głosu w gotowym audio i porównuje
     z chwilą wejścia napisu (tolerancja ±0,08 s);
  4. arkusz klatek co 0,8 s do obejrzenia.

Uruchomienie:
    python3 kontrola.py ŚCIEŻKA/plan.json
Kod wyjścia 1, jeśli którykolwiek punkt nie przeszedł.
"""

import json
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np

from zbuduj_rolke import INSTR, Os, scal


def ffprobe(plik, *pola):
    r = subprocess.run(["ffprobe", "-v", "error", *pola, "-of", "json", plik],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def obwiednia(plik, tmp):
    wav = os.path.join(tmp, "a.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", plik, "-vn", "-ac", "1",
                    "-ar", "16000", "-c:a", "pcm_s16le", wav], check=True)
    w = wave.open(wav)
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32768
    hop = 160
    n = len(x) // hop
    return 20 * np.log10(np.maximum(np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1)), 1e-6))


def poczatek_glosu(env, t, szum, okno=0.18, lewo=None, prawo=None):
    """Początek słowa: pierwszy wzrost o >= 5 dB po dołku przed t.

    Wcześniejsza wersja szukała skoku o 15 dB i łapała dopiero samogłoskę —
    słowa na miękką spółgłoskę („jak", „że", „w") wychodziły wtedy 0,12–0,14 s
    za późno i kontrola zgłaszała fałszywe rozjechanie. Warunek „powyżej szumu
    + 15 dB" chroni przed wahaniami w samej ciszy."""
    # okno nie może sięgać do sąsiednich słów — inaczej „mierzy" start
    # poprzedniego słowa (np. „nie" dostawało start „jeżeli" sprzed 0,14 s)
    t0 = t - okno if lewo is None else max(t - okno, lewo + 0.04)
    t1 = t + okno if prawo is None else min(t + okno, prawo - 0.02)
    a, b = max(int(t0 * 100), 0), int(t1 * 100)
    seg = env[a:b]
    if len(seg) < 6:
        return None
    i0 = int(np.argmin(seg[:max(int((t - t0) * 100) + 3, 2)]))
    # bez prawdziwej pauzy przed słowem (np. „się z", szumiąca bez przerwy)
    # nie da się zmierzyć startu — inaczej detektor łapie następną samogłoskę
    if seg[i0] > szum + 20:
        return None
    for i in range(i0 + 1, len(seg)):
        # +12 dB nad szumem łapie też krótki wybuch zwartej (k/t/p) po ciszy
        if seg[i] >= seg[i0] + 5 and seg[i] >= szum + 12:
            return (a + i) / 100
    return None


def main():
    plan_sciezka = os.path.abspath(sys.argv[1])
    proj = os.path.dirname(plan_sciezka)
    plan = json.load(open(plan_sciezka, encoding="utf-8"))
    styl = scal(json.load(open(os.path.join(INSTR, "styl.json"), encoding="utf-8")), plan.get("styl"))
    fps = plan.get("fps", styl["kadr"]["fps"])
    plik = os.path.normpath(os.path.join(proj, plan["wynik"]))
    os_czasu = Os(sorted(plan["segmenty"], key=lambda s: s["od"]))
    bledy = []

    # 1. format
    d = ffprobe(plik, "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,color_transfer",
                "-show_entries", "format=duration")
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    ma_audio = any(s["codec_type"] == "audio" for s in d["streams"])
    dl = float(d["format"]["duration"])
    num, den = map(int, v["r_frame_rate"].split("/"))
    print(f"format: {v['codec_name']} {v['width']}x{v['height']} {num / den:g} kl/s, "
          f"{v.get('color_transfer', '?')}, {dl:.2f} s, audio: {'tak' if ma_audio else 'NIE'}")
    if (v["width"], v["height"]) != (styl["kadr"]["szer"], styl["kadr"]["wys"]):
        bledy.append("zła rozdzielczość")
    if abs(num / den - fps) > 0.5:
        bledy.append(f"klatkaż {num / den:g} zamiast {fps}")
    if v.get("color_transfer") in ("arib-std-b67", "smpte2084"):
        bledy.append("plik jest w HDR — render bez --sdr (LEKCJE §12)")
    if not ma_audio:
        bledy.append("brak ścieżki dźwiękowej")
    if abs(dl - os_czasu.dlugosc) > 0.1:
        bledy.append(f"długość {dl:.2f} s zamiast {os_czasu.dlugosc:.2f} s z planu")

    with tempfile.TemporaryDirectory() as tmp:
        env = obwiednia(plik, tmp)

        # 2. dźwięk
        szum = np.percentile(env, 10)
        mowa = np.percentile(env, 90)
        cisza, najdl, start = env < max(szum + 6, -60), 0, None
        for i, c in enumerate(cisza):
            if c and start is None:
                start = i
            if (not c or i == len(cisza) - 1) and start is not None:
                # cisza na samym końcu (wygaszenie) nie jest błędem
                if i < len(cisza) - 30:
                    najdl = max(najdl, (i - start) / 100)
                start = None
        r = subprocess.run(["ffmpeg", "-hide_banner", "-i", plik, "-af", "ebur128", "-f", "null", "-"],
                           capture_output=True, text=True)
        lufs = None
        for linia in r.stderr.splitlines()[::-1]:
            if linia.strip().startswith("I:"):
                lufs = float(linia.split()[1])
                break
        print(f"dźwięk: {lufs} LUFS, mowa ~{mowa:.0f} dB, najdłuższa cisza w środku {najdl:.2f} s")
        if lufs is None or not -18.5 <= lufs <= -13:
            bledy.append(f"głośność {lufs} LUFS poza zakresem −18…−13")
        if najdl > 0.6:
            bledy.append(f"cisza {najdl:.2f} s w środku filmu — zgubiony dźwięk albo niewycięta pauza")

        # 3. zgodność napisów z mową
        n = styl["napis"]
        print("zgodność napisów (każde słowo, które ma pauzę przed sobą):")
        # każde słowo, nie tylko pierwsze we frazie; słowa bez pauzy przed
        # sobą detektor sam pominie (brak wyraźnego startu)
        if "frazy_edytorskie" in plan:
            pierwsze = [s for fr in plan["frazy_edytorskie"] for l in fr["linie"]
                        if "slowa" in l for s in l["slowa"]]
            n = dict(n, wyprzedzenie_slowa_s=styl["edytorski"]["wyprzedzenie_slowa_s"])
        else:
            pierwsze = [s for fraza in plan["frazy"] for s in fraza if isinstance(s, list)]
        czasy = [os_czasu(s[1], luz=0.05) for s in pierwsze]
        for k, slowo in enumerate(pierwsze):
            t = czasy[k]
            if t is None:
                continue
            napis = max(t - n["wyprzedzenie_slowa_s"], 0)
            lewo = czasy[k - 1] if k > 0 else None
            prawo = czasy[k + 1] if k + 1 < len(czasy) else None
            glos = poczatek_glosu(env, t, szum, lewo=lewo, prawo=prawo)
            if glos is None:
                continue
            roz = napis - glos
            znak = "✓" if abs(roz) <= 0.08 else "✗"
            print(f"  {znak} {slowo[0].upper():12s} napis {napis:5.2f} s   głos {glos:5.2f} s   {roz:+.2f} s")
            if abs(roz) > 0.08:
                bledy.append(f"'{slowo[0]}' rozjechane o {roz:+.2f} s")

    # 4. arkusz klatek
    arkusz = os.path.join(proj, "out", "kontrola_klatki.jpg")
    os.makedirs(os.path.dirname(arkusz), exist_ok=True)
    n_klatek = max(int(dl / 0.8), 1)
    kol = min(n_klatek, 7)
    wiersze = (n_klatek + kol - 1) // kol
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", plik, "-vf",
                    f"fps=1/0.8,scale=240:-1,tile={kol}x{wiersze}:padding=4:color=0x222222",
                    "-frames:v", "1", arkusz], check=True)
    print(f"arkusz klatek: {arkusz}")

    if bledy:
        print("\n✗ " + "\n✗ ".join(bledy))
        sys.exit(1)
    print("\n✓ kontrola przeszła")


if __name__ == "__main__":
    main()
