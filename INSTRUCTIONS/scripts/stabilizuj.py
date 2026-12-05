# Stabilizacja nagrania z ręki (OpenCV, lokalnie). 5.12 (GETAFE Siłownia 2: „zależy mi, żebyś ustabilizował
# klipy”). ffmpeg ma tu tylko „deshake” (bez vidstab), który słabo radzi sobie z 4K z ręki.
# Jak działa: punkty obrazu śledzone między klatkami (LK) → ruch kamery (przesunięcie + obrót + skala),
# trajektoria wygładzona średnią ruchomą, każda klatka przesunięta o różnicę, lekkie przybliżenie
# chowa czarne brzegi. Dźwięk przepisany bez zmian (czasy klatek i dźwięku zostają jak w oryginale,
# więc plan montażu i mapy mowy dalej pasują).
#
# Użycie: python3 stabilizuj.py WEJ.mp4 WYJ.mp4 [--promien 12] [--zoom 1.06]
import argparse
import subprocess
import sys

import cv2
import numpy as np

a = argparse.ArgumentParser()
a.add_argument("wej")
a.add_argument("wyj")
a.add_argument("--promien", type=int, default=12, help="wygładzanie w klatkach (więcej = spokojniej, ale zjada zamierzone ruchy)")
a.add_argument("--zoom", type=float, default=1.06)
arg = a.parse_args()

cap = cv2.VideoCapture(arg.wej)
fps = cap.get(cv2.CAP_PROP_FPS)
W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
sk = 960 / W

# 1. ruch kamery między klatkami (na zmniejszonym obrazie)
ruchy, poprz = [], None
while True:
    ok, kl = cap.read()
    if not ok:
        break
    g = cv2.cvtColor(cv2.resize(kl, None, fx=sk, fy=sk, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    if poprz is None:
        poprz = g
        continue
    p0 = cv2.goodFeaturesToTrack(poprz, maxCorners=300, qualityLevel=0.01, minDistance=20, blockSize=3)
    m = None
    if p0 is not None and len(p0) >= 10:
        p1, st, _ = cv2.calcOpticalFlowPyrLK(poprz, g, p0, None)
        ok_ = st.reshape(-1) == 1
        if ok_.sum() >= 10:
            m, _ = cv2.estimateAffinePartial2D(p0[ok_], p1[ok_], method=cv2.RANSAC, ransacReprojThreshold=2)
    if m is None:
        ruchy.append((0.0, 0.0, 0.0))
    else:
        ruchy.append((m[0, 2] / sk, m[1, 2] / sk, float(np.arctan2(m[1, 0], m[0, 0]))))
    poprz = g
cap.release()
n = len(ruchy) + 1
if n < 3:
    sys.exit("✗ za mało klatek")
ruchy = np.array(ruchy)
# szarpnięcie > 60 px między klatkami (obrót kamery, odłożenie) to ruch zamierzony: trajektoria jest
# wygładzana osobno po obu jego stronach, inaczej korekta „ciągnęłaby” obraz o setki pikseli
skok = np.where(np.abs(ruchy[:, :2]).max(axis=1) > 60)[0] + 1
traj = np.vstack([[0, 0, 0], np.cumsum(ruchy, axis=0)])
r = arg.promien
popr = np.zeros_like(traj)
granice = [0] + list(skok) + [n]
for a0, a1 in zip(granice, granice[1:]):
    kaw = traj[a0:a1]
    if len(kaw) < 3:
        continue
    rr = min(r, len(kaw) - 1)
    pad = np.pad(kaw, ((rr, rr), (0, 0)), mode="reflect")
    jadro = np.ones(2 * rr + 1) / (2 * rr + 1)
    gladka = np.column_stack([np.convolve(pad[:, i], jadro, mode="valid") for i in range(3)])
    popr[a0:a1] = gladka - kaw
# korekta nie większa niż zapas z przybliżenia (bez odbitych brzegów w kadrze)
mx, my = (arg.zoom - 1) / 2 * W, (arg.zoom - 1) / 2 * H
popr[:, 0] = np.clip(popr[:, 0], -mx, mx)
popr[:, 1] = np.clip(popr[:, 1], -my, my)
popr[:, 2] = np.clip(popr[:, 2], -0.02, 0.02)
print(f"  drgania kamery: średnio {np.abs(popr[:, :2]).mean():.1f} px, max {np.abs(popr[:, :2]).max():.0f} px "
      f"(klatka {W}×{H}, {n} klatek)", file=sys.stderr)

# 3. zapis: klatki przesunięte + przybliżenie wokół środka, dźwięk z oryginału.
# Klatki idą jako YUV 4:4:4 (każda płaszczyzna przesuwana osobno), bez przeliczania na RGB: przez RGB
# obraz po stabilizacji wychodził o 3–5 poziomów ciemniejszy (macierz/zakres kolorów), tu kolor zostaje 1:1.
dek = subprocess.Popen(["ffmpeg", "-v", "error", "-i", arg.wej, "-an", "-f", "rawvideo", "-pix_fmt", "yuv444p", "-"],
                       stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv444p", "-s", f"{W}x{H}",
                        "-r", f"{fps}", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                        "-color_range", "tv", "-i", "-", "-i", arg.wej, "-map", "0:v", "-map", "1:a?", "-c:a", "copy",
                        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
                        "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", arg.wyj],
                       stdin=subprocess.PIPE)
cx, cy = W / 2, H / 2
rozm = W * H * 3
for i in range(n):
    buf = dek.stdout.read(rozm)
    if len(buf) < rozm:
        break
    pl = np.frombuffer(buf, np.uint8).reshape(3, H, W)
    dx, dy, da = popr[i]
    c, s = np.cos(da) * arg.zoom, np.sin(da) * arg.zoom
    # obrót+skala wokół środka, potem przesunięcie korekty
    M = np.array([[c, -s, (1 - c) * cx + s * cy + dx * arg.zoom],
                  [s, c, (1 - c) * cy - s * cx + dy * arg.zoom]])
    for p in pl:
        enc.stdin.write(cv2.warpAffine(p, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).tobytes())
dek.stdout.close()
dek.wait()
enc.stdin.close()
sys.exit(enc.wait())
