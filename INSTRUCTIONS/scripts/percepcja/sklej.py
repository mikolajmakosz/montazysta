"""Sklejka próbna dźwięku: kawałki nagrania → jeden WAV, z przenikaniem, do odsłuchu (Whisper + wyrownaj --sprawdz),
zanim cięcie trafi do planu.

  python3 sklej.py WYNIK.wav NAGRANIE od-do [od-do …] [--przenik 0.02] [--sr 16000]
  (kawałek z innego pliku: ŚCIEŻKA@od-do)

1.12.2026: ręczne łańcuchy ffmpeg z wieloma wejściami pomyliły długości (4,05 s zamiast 2,43 s) — tu każdy kawałek
jest liczony w próbkach, więc sklejka ma dokładnie tyle, ile suma kawałków minus przenikania.
"""
import argparse
import subprocess
import sys

import numpy as np


def kawalek(plik, od, do, sr):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{od:.3f}", "-t", f"{do - od:.3f}", "-i", plik, "-vn",
                        "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, dtype=np.int16).astype(np.float64)


def sklej(kawalki, przenik, sr):
    n = int(przenik * sr)
    wynik = np.zeros(0)
    for k in kawalki:
        if not len(wynik):
            wynik = k.copy()
            continue
        if n and len(wynik) > n and len(k) > n:
            w = np.sin(np.linspace(0, np.pi / 2, n)) ** 2          # przenikanie o stałej mocy
            srodek = wynik[-n:] * w[::-1] + k[:n] * w
            wynik = np.concatenate([wynik[:-n], srodek, k[n:]])
        else:
            wynik = np.concatenate([wynik, k])
    f = min(int(0.008 * sr), len(wynik) // 2)
    wynik[:f] *= np.linspace(0, 1, f)
    wynik[-f:] *= np.linspace(1, 0, f)
    return wynik


def main():
    ap = argparse.ArgumentParser(description="Sklejka próbna kawałków nagrania (do odsłuchu)")
    ap.add_argument("wynik")
    ap.add_argument("nagranie")
    ap.add_argument("zakresy", nargs="+", help="od-do w sekundach, albo ŚCIEŻKA@od-do")
    ap.add_argument("--przenik", type=float, default=0.02)
    ap.add_argument("--sr", type=int, default=16000)
    a = ap.parse_args()
    kawalki = []
    for z in a.zakresy:
        plik, zakres = (z.rsplit("@", 1) if "@" in z else (a.nagranie, z))
        od, do = (float(x) for x in zakres.split("-"))
        kawalki.append(kawalek(plik, od, do, a.sr))
    w = sklej(kawalki, a.przenik, a.sr)
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(a.sr), "-ac", "1", "-i", "-", a.wynik],
                       input=np.clip(w, -32768, 32767).astype(np.int16).tobytes())
    if p.returncode:
        sys.exit("✗ nie zapisałem sklejki")
    print(f"{a.wynik}: {len(w) / a.sr:.3f} s")


if __name__ == "__main__":
    main()
