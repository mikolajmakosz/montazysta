"""Ławka testowa stylu: renderuje wypełniony szablon i porównuje go ze wzorem klatka w klatkę.

  python3 lawka.py --styl <folder stylu> --test <plik przebitki> --dlugosc 3.2 [--uklad division]

<plik przebitki> to kopia szablon.html z wypełnionymi USTAWIENIAMI, gdzie czasy to sekundy od startu
efektu: {{t:0}} … {{t:3.2}} (jak w filmie, tylko start = 0). Zdjęcia testowe: assets/test/zdjecia/01–08.jpg
(piłkarz, różne kadry), klatka z Mikołajem: assets/test/ja.jpg. Wspólne pliki stylów: assets/style/.

Wynik w <folder stylu>/_test/:
  render.mp4                 sam efekt, 30 kl/s (pod spodem Mikołaj, na wierzchu przykładowy napis jak w filmie)
  porownanie.mp4             wzór | render obok siebie, zsynchronizowane od początku efektu, dźwięk z renderu
  porownanie_klatki.jpg      pary wzór|render co 0,1 s
  pomiar.txt                 jasność i cięcia wzoru i renderu w tych samych chwilach
  duze/para_1–5.jpg          wzór | render w pełnej wielkości w 5 chwilach, duze/zblizenie_1–5.jpg środek ×2
  wyglad.txt                 cechy wyglądu (ostrość w pasach, wielkość liter/szczegółu, kontrast, kolor…)
  ruch_porownanie.txt/.png   z --obszar: ruch, skala, obrót i perspektywa wzoru vs renderu (ruch.py)
  ZGODNOSC.txt               zbiorczy werdykt — to czyta też krytyk (serwer), więc nie ma „na oko”
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys

from PIL import Image, ImageChops, ImageDraw, ImageStat

TU = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(TU)
HF = ["npx", "--yes", "hyperframes@0.8.193"]
ZAPAS = 0.3      # wzor.mp4 zaczyna się 0,3 s przed efektem (wzor.py)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--styl", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--dlugosc", type=float, required=True)
    ap.add_argument("--uklad", choices=["broll", "division"], default="broll")
    ap.add_argument("--obszar", help="x0,y0,x1,y1 (%% kadru wzoru): płaska rzecz, której ruch porównać (ruch.py)")
    ap.add_argument("--obszar2", help="ten sam obszar na renderze, jeśli leży gdzie indziej")
    x = ap.parse_args()
    D = x.dlugosc
    proj = os.path.join(x.styl, "_test")
    shutil.rmtree(os.path.join(proj, "compositions"), ignore_errors=True)
    os.makedirs(os.path.join(proj, "compositions"), exist_ok=True)
    for n in ("hyperframes.json", "package.json"):
        shutil.copy(os.path.join(TU, "szkielet", n), proj)
    open(os.path.join(proj, "meta.json"), "w").write('{"id":"lawka","name":"lawka"}')
    # zasoby: wspólne pliki stylów + zdjęcia testowe + pliki w folderze stylu, które szablon wskazuje przez assets/…
    for zr, cel in ((os.path.join(APP, "presety", "_wspolne"), "assets/style"), (os.path.join(TU, "zasoby"), "assets/test")):
        shutil.rmtree(os.path.join(proj, cel), ignore_errors=True)
        shutil.copytree(zr, os.path.join(proj, cel))
    html = open(x.test, encoding="utf-8").read()
    if "{{t:START}}" in html or "{{t:KONIEC}}" in html:
        sys.exit("✗ w pliku testowym zostały {{t:START}}/{{t:KONIEC}}: wpisz liczby, np. {{t:0}} i {{t:%.2f}}" % D)
    html = re.sub(r"\{\{t:([\d.]+)\}\}", lambda m: m.group(1), html).replace("{{id}}", "przebitka-1")
    open(os.path.join(proj, "compositions", "przebitka-1.html"), "w", encoding="utf-8").write(html)
    division = x.uklad == "division"
    # tło: klatka z Mikołajem (w Division widać ją w dolnej połówce), na wierzchu napis jak w filmie (warstwa 3)
    open(os.path.join(proj, "index.html"), "w", encoding="utf-8").write(f"""<!doctype html>
<html lang="pl"><head><meta charset="UTF-8" /><meta name="viewport" content="width=1080, height=1920" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<style>* {{ margin:0; padding:0; box-sizing:border-box; }} html, body {{ width:1080px; height:1920px; overflow:hidden; background:#000; }}
#root {{ width:100%; height:100%; }}
#ja {{ position:absolute; left:0; top:{960 if division else 0}px; width:1080px; height:{960 if division else 1920}px; object-fit:cover; object-position:50% 30%; }}
#napis {{ position:absolute; left:0; right:0; top:{960 - 60}px; text-align:center; color:#fff; font:400 120px "League Gothic", sans-serif;
  letter-spacing:.01em; text-shadow:0 0 18px rgba(0,0,0,.55); z-index:9; }}</style></head>
<body><div id="root" data-composition-id="main" data-start="0" data-duration="{D}" data-width="1080" data-height="1920">
<img id="ja" src="assets/test/ja.jpg" alt="" />
<div id="przebitka-1" data-composition-id="przebitka-1" data-composition-src="compositions/przebitka-1.html"
 data-start="0" data-duration="{D}" data-track-index="5" data-track-kind="graphics" data-width="1080" data-height="1920" style="z-index: 4"></div>
<div id="napis">PRZYKŁAD</div>
</div><script>const tl = gsap.timeline({{ paused: true }}); window.__timelines["main"] = tl; tl.seek(0);</script></body></html>""")
    render = os.path.join(proj, "render.mp4")
    r = subprocess.run([*HF, "render", proj, "-q", "standard", "-f", "30", "-o", render], capture_output=True, text=True)
    if r.returncode or not os.path.exists(render):
        sys.exit("✗ render: " + (r.stderr + r.stdout)[-2500:])
    wzor = os.path.join(x.styl, "wzor", "wzor.mp4")
    if not os.path.exists(wzor):
        print(f"✓ {render} (bez porównania: brak {wzor})")
        return
    por = os.path.join(proj, "porownanie.mp4")
    ma_dzwiek = "audio" in subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0",
                                           render], capture_output=True, text=True).stdout
    fc = (f"[0:v]trim=start={ZAPAS}:duration={D},setpts=PTS-STARTPTS,fps=30,scale=540:960:force_original_aspect_ratio=decrease,"
          f"pad=540:960:(ow-iw)/2:(oh-ih)/2[l];[1:v]trim=0:{D},setpts=PTS-STARTPTS,scale=540:960[r];[l][r]hstack=inputs=2[v]")
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", wzor, "-i", render, "-filter_complex", fc, "-map", "[v]"]
    cmd += (["-map", "1:a"] if ma_dzwiek else []) + ["-t", f"{D}", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", por]
    subprocess.run(cmd, check=True)
    # klatki co 0,1 s z obu stron + pomiar
    tmp = os.path.join(proj, "_klatki")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", por, "-vf", "fps=10,scale=360:320", os.path.join(tmp, "%03d.png")], check=True)
    pary = sorted(glob.glob(os.path.join(tmp, "*.png")))
    kol = 8
    ark = Image.new("RGB", (kol * 360, ((len(pary) + kol - 1) // kol) * 340), "white")
    rys = ImageDraw.Draw(ark)
    pomiar, pw = [], None
    for i, f in enumerate(pary):
        im = Image.open(f).convert("RGB")
        ark.paste(im, ((i % kol) * 360, (i // kol) * 340 + 20))
        rys.text(((i % kol) * 360 + 4, (i // kol) * 340 + 4), f"{i / 10:.1f}s  wzór | render", fill="black")
        l, p = im.crop((0, 0, 180, 320)).convert("L"), im.crop((180, 0, 360, 320)).convert("L")
        jl, jp = ImageStat.Stat(l).mean[0], ImageStat.Stat(p).mean[0]
        pomiar.append(f"{i / 10:4.1f}s  jasność wzór {jl:6.1f}  render {jp:6.1f}  różnica {jp - jl:+6.1f}")
    ark.save(os.path.join(proj, "porownanie_klatki.jpg"), quality=82)
    shutil.rmtree(tmp)
    open(os.path.join(proj, "pomiar.txt"), "w", encoding="utf-8").write("\n".join(pomiar) + "\n")
    # wygląd i ruch: liczby, których nie da się „przegadać”
    werdykty = []
    r = subprocess.run([sys.executable, os.path.join(TU, "wyglad.py"), "--wzor", wzor, "--render", render,
                        "--dlugosc", str(D), "--cel", proj], capture_output=True, text=True)
    werdykty.append(next((l for l in r.stdout.splitlines() if l.startswith("WYNIK")), "WYNIK wyglądu: błąd " + r.stderr[-300:]))
    if x.obszar and not division:
        cmd = [sys.executable, os.path.join(TU, "ruch.py"), "--wideo", wzor, "--obszar", x.obszar, "--do", str(D),
               "--co", "2", "--porownaj", render] + (["--obszar2", x.obszar2] if x.obszar2 else [])
        r = subprocess.run(cmd, capture_output=True, text=True)
        werdykty.append(next((l for l in r.stdout.splitlines() if l.startswith("WYNIK")), "WYNIK ruchu: błąd " + r.stderr[-300:]))
    elif not division:
        werdykty.append("RUCH NIEZMIERZONY: podaj --obszar (płaska rzecz z wzoru), jeśli we wzorze coś się rusza")
    open(os.path.join(proj, "ZGODNOSC.txt"), "w", encoding="utf-8").write(
        f"Ławka {x.uklad}, długość {D} s\n" + "\n".join(werdykty) + "\n\nSzczegóły: wyglad.txt, ruch_porownanie.txt, duze/*.jpg\n")
    print(f"✓ render {render}\n  porównanie {por}\n  arkusz {os.path.join(proj, 'porownanie_klatki.jpg')}\n"
          f"  pary w pełnej wielkości {proj}/duze/ (OBEJRZYJ WSZYSTKIE)\n  " + "\n  ".join(werdykty))


if __name__ == "__main__":
    main()
