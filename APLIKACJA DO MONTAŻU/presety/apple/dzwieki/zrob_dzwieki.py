"""Efekty dźwiękowe w stylu Apple (5.11.2026, Mikołaj: „dodaj efekty dźwiękowe … w stylu Apple”).

Syntezowane od zera (numpy), więc bez licencji i zawsze takie same: krótkie, ciche, „szklane”, bez basu
i bez trzasków, jak dźwięki interfejsu iOS (stuknięcie, pop wiadomości, szklane tony, cichy szelest).

  python3 zrob_dzwieki.py        → pliki .wav obok skryptu + probka.wav (wszystkie po kolei)

Pliki i do czego (opis też w STYL_APPLE.md §8):
  pop.wav        wejście karty / ikony / zdjęcia (bąbelek w górę)
  dotyk.wav      wciśnięcie, zmiana ostrości (głębia), mała rzecz
  ton_1..4.wav   kilka rzeczy po kolei (ikony jedna po drugiej): każdy następny wyżej
  sukces.wav     ptaszek, „za darmo”, „udało się” (dwa szklane tony w górę)
  dzwonek.wav    powiadomienie (pastylka z wyspy, spada z góry)
  szum.wav       zmiana sceny, wyjazd, rozmycie (krótki, miękki szelest)
  przelot.wav    przelot kamery (dłuższy szelest z narastaniem)
  wysyp.wav      „nagle wszystko” (wiele ikon naraz): miękkie tąpnięcie + szklany błysk
"""
import os
import wave

import numpy as np
from scipy.signal import butter, sosfilt

SR = 48000
TU = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(7)


def t(d):
    return np.arange(int(SR * d)) / SR


def obwiednia(x, atak=0.003, zanik=0.1):
    tt = np.arange(len(x)) / SR
    return x * np.minimum(tt / atak, 1) * np.exp(-tt / zanik)


def szklo(f, d=0.9, zanik=0.25, jasnosc=0.35):
    """Szklany ton: podstawa + niecałkowite alikwoty (jak dzwonek/marimba), wyższe gasną szybciej."""
    tt = t(d)
    x = np.zeros_like(tt)
    for mn, g, z in ((1, 1, 1), (2.0, .18, .5), (2.76, jasnosc, .35), (5.4, jasnosc * .4, .18)):
        x += g * np.sin(2 * np.pi * f * mn * tt) * np.exp(-tt / (zanik * z))
    return obwiednia(x, 0.002, 10)


def filtr_pasmowy(x, f0, q=1.2):
    """Prosty filtr pasmowy (biquad) ze zmienną częstotliwością f0 (tablica)."""
    y = np.zeros_like(x)
    x1 = x2 = y1 = y2 = 0.0
    for i in range(len(x)):
        w = 2 * np.pi * f0[i] / SR
        al = np.sin(w) / (2 * q)
        b0, b2, a0, a1, a2 = al, -al, 1 + al, -2 * np.cos(w), 1 - al
        v = (b0 * x[i] + b2 * x2 - a1 * y1 - a2 * y2) / a0
        x2, x1, y2, y1 = x1, x[i], y1, v
        y[i] = v
    return y


def szelest(d, f_od, f_do, szczyt=0.45, q=0.9):
    n = int(SR * d)
    tt = np.arange(n) / SR
    szum = rng.standard_normal(n)
    szum = np.cumsum(szum) * 0.02 + szum * 0.3          # cieplejszy (mniej syku)
    f0 = f_od * (f_do / f_od) ** (tt / d)
    y = filtr_pasmowy(szum, f0, q)
    # bez syku i dudnienia: tylko pasmo 150 Hz – 5 kHz (5.11: widmo pokazało szum aż do 20 kHz)
    y = sosfilt(butter(4, [150, 5000], btype="band", fs=SR, output="sos"), y)
    env = np.where(tt < szczyt * d, (tt / (szczyt * d)) ** 2, ((d - tt) / ((1 - szczyt) * d)) ** 1.6)
    return y * env


def zapisz(nazwa, x, szczyt_db=-3.0, wygas=0.25):
    x = x - np.mean(x)
    x = x / (np.max(np.abs(x)) + 1e-9) * 10 ** (szczyt_db / 20)
    # bez trzasku na końcu: łagodne wygaszenie ostatnich 25% (5.11: dzwonki urywały się słyszalnym klikiem)
    ogon = max(int(len(x) * wygas), int(SR * 0.004))
    x[-ogon:] *= np.cos(np.linspace(0, np.pi / 2, ogon)) ** 2
    with wave.open(os.path.join(TU, nazwa), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    return x


def main():
    pliki = {}
    # pop: bąbelek, wysokość w górę 420→820 Hz, ~90 ms
    tt = t(0.16)
    f = 420 + 400 * (1 - np.exp(-tt / 0.025))
    faza = 2 * np.pi * np.cumsum(f) / SR
    pliki["pop.wav"] = zapisz("pop.wav", obwiednia(np.sin(faza) + 0.15 * np.sin(2 * faza), 0.002, 0.045), -4)
    # dotyk: suche stuknięcie (krótki klik + ciało 1,1 kHz)
    tt = t(0.07)
    klik = rng.standard_normal(len(tt)) * np.exp(-tt / 0.0015)
    cialo = np.sin(2 * np.pi * 1100 * tt) * np.exp(-tt / 0.012)
    pliki["dotyk.wav"] = zapisz("dotyk.wav", 0.5 * klik + cialo, -8)
    # tony kolejne: C6 D6 E6 G6
    for i, nuta in enumerate((1046.5, 1174.7, 1318.5, 1568.0), 1):
        pliki[f"ton_{i}.wav"] = zapisz(f"ton_{i}.wav", szklo(nuta, 0.5, 0.09, 0.3), -7)
    # sukces: E6 → B6 (jak potwierdzenie płatności, ale krócej i ciszej)
    a, b = szklo(1318.5, 0.9, 0.22), szklo(1975.5, 0.9, 0.3)
    x = np.zeros(int(SR * 1.05)); x[:len(a)] += a; s = int(SR * 0.11); x[s:s + len(b)] += 0.9 * b
    pliki["sukces.wav"] = zapisz("sukces.wav", x, -5)
    # dzwonek: G5 C6 E6 szybkie arpeggio
    x = np.zeros(int(SR * 1.2))
    for k, nuta in enumerate((783.99, 1046.5, 1318.5)):
        z = szklo(nuta, 1.0, 0.28, 0.3); s = int(SR * 0.075 * k); x[s:s + len(z)] += (1 - 0.15 * k) * z
    pliki["dzwonek.wav"] = zapisz("dzwonek.wav", x, -5)
    # szum: miękki szelest 0,32 s, 700→2600 Hz
    pliki["szum.wav"] = zapisz("szum.wav", szelest(0.32, 700, 2600, 0.4), -9)
    # przelot: 0,7 s, 250→1800 Hz, szczyt w środku lotu kamery
    pliki["przelot.wav"] = zapisz("przelot.wav", szelest(0.7, 250, 1800, 0.45, 0.7), -8)
    # wysyp: miękkie tąpnięcie (150→70 Hz) + szklany błysk G6
    tt = t(0.6)
    f = 70 + 80 * np.exp(-tt / 0.04)
    tap = obwiednia(np.sin(2 * np.pi * np.cumsum(f) / SR), 0.004, 0.12)
    bl = szklo(1568.0, 0.6, 0.15, 0.4)
    pliki["wysyp.wav"] = zapisz("wysyp.wav", tap + 0.45 * bl, -4)
    # próbka do odsłuchu: wszystkie po kolei z przerwą
    cisza = np.zeros(int(SR * 0.45))
    zapisz("probka.wav", np.concatenate([np.concatenate([x, cisza]) for x in pliki.values()]), -3, wygas=0)
    print("✓", ", ".join(pliki), "+ probka.wav")


if __name__ == "__main__":
    main()
