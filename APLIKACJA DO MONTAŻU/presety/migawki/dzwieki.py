"""Robi dźwięki stylu MIGAWKI do presety/_wspolne (przepis jak montaz_tiki.wav w KANE VS LEWY,
który Mikołaj zaakceptował 27.10): tik co 4 klatki (1/6 s) w trzech wysokościach, whoosh na błysku."""
import io, os, subprocess, wave
import numpy as np

SFX = os.path.expanduser("~/.claude/skills/media-use/audio/assets/sfx"); SR = 44100; F = 1 / 24
CEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "_wspolne")

def wczytaj(nazwa, od=0.0, do=None):
    w = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(SFX, nazwa), "-ac", "1", "-ar", str(SR), "-f", "wav", "-"],
                       capture_output=True).stdout
    wf = wave.open(io.BytesIO(w))
    a = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    return a[int(od * SR): int(do * SR) if do else len(a)]

def wysokosc(a, k):
    n = max(1, int(len(a) / k))
    return np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)

def zanik(a, s=0.012):
    n = int(s * SR); a = a.copy(); a[:n] *= np.linspace(0, 1, n); a[-n:] *= np.linspace(1, 0, n); return a

def dodaj(b, a, t, g=1.0):
    p = int(t * SR); n = min(len(a), len(b) - p)
    if n > 0: b[p:p + n] += a[:n] * g

def zapisz(a, nazwa, szczyt=0.95):
    a = a / max(abs(a).max(), 1e-6) * szczyt
    with wave.open(os.path.join(CEL, nazwa), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((a * 32767).astype(np.int16).tobytes())
    print(nazwa, f"{len(a) / SR:.2f} s")

klik = zanik(wczytaj("click.mp3", 0.03, 0.115))   # tylko pierwsze uderzenie (plik ma drugie, „puszczenie”, 90 ms później)
whoosh = zanik(wczytaj("whoosh-short.mp3", 0.06, 0.45))
rng = np.random.default_rng(7)
for nazwa, blysk in (("migawki_tiki_blysk.wav", True), ("migawki_tiki.wav", False)):
    b = np.zeros(int(12 * SR), dtype=np.float32)
    czasy = ([2 * F] + [5 * F + 4 * F * i for i in range(70)]) if blysk else [4 * F * i for i in range(72)]
    for i, t in enumerate(czasy):
        dodaj(b, wysokosc(klik, [0.94, 1.0, 1.08][i % 3]), t, 0.78 + 0.22 * rng.random())
    if blysk:
        dodaj(b, whoosh, 0, 0.55)
    zapisz(b, nazwa)
gl = np.zeros(int(0.6 * SR), dtype=np.float32)
dodaj(gl, whoosh, 0, 0.70)
dodaj(gl, wysokosc(klik, 0.94), 0, 0.9)
zapisz(gl, "migawki_glowne.wav")
