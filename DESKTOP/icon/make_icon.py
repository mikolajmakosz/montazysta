#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generuje ikonę aplikacji (AppIcon.icns dla macOS i ikona-192/512.png dla telefonu).

Uruchom: python3 DESKTOP/icon/make_icon.py   (wymaga Pillow; raz, wynik jest w repo)
"""
import os
import shutil
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont

TUTAJ = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(TUTAJ))
FONT = os.path.join(REPO, "INSTRUCTIONS", "fonts", "Anton-Regular.ttf")
WEB = os.path.join(REPO, "APLIKACJA DO MONTAŻU", "web")


def rysuj(rozmiar=1024):
    """Ciemny squircle (jak macOS), białe M z Anton i żółty pasek osi czasu pod spodem."""
    skala = 4   # rysujemy w 4096 i zmniejszamy — gładkie krawędzie
    S = rozmiar * skala
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    # tło: pionowy gradient #26262e → #111114 w zaokrąglonym kwadracie
    tlo = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    grad = Image.new("RGBA", (1, S))
    for y in range(S):
        t = y / (S - 1)
        r = int(38 + (17 - 38) * t)
        g = int(38 + (17 - 38) * t)
        b = int(48 + (20 - 48) * t)
        grad.putpixel((0, y), (r, g, b, 255))
    grad = grad.resize((S, S))
    maska = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(maska)
    margines = int(S * 0.095)
    promien = int(S * 0.225)
    d.rounded_rectangle([margines, margines, S - margines, S - margines], radius=promien, fill=255)
    tlo.paste(grad, (0, 0), maska)
    img = Image.alpha_composite(img, tlo)

    # delikatny błysk u góry
    blysk = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    db = ImageDraw.Draw(blysk)
    db.ellipse([-S * 0.2, -S * 0.62, S * 1.2, S * 0.42], fill=(255, 255, 255, 16))
    blysk.putalpha(Image.composite(blysk.getchannel("A"), Image.new("L", (S, S), 0), maska))
    img = Image.alpha_composite(img, blysk)

    # cień pod literą i paskiem
    cien = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    dc = ImageDraw.Draw(cien)

    font = ImageFont.truetype(FONT, int(S * 0.56))
    litera = "M"
    ramka = dc.textbbox((0, 0), litera, font=font)
    lw, lh = ramka[2] - ramka[0], ramka[3] - ramka[1]
    lx = (S - lw) / 2 - ramka[0]
    ly = S * 0.47 - lh / 2 - ramka[1] - S * 0.045
    dc.text((lx, ly + S * 0.012), litera, font=font, fill=(0, 0, 0, 110))
    pasek_y = S * 0.685
    pasek_h = S * 0.075
    pasek_x1, pasek_x2 = S * 0.27, S * 0.73
    dc.rounded_rectangle([pasek_x1, pasek_y + S * 0.012, pasek_x2, pasek_y + pasek_h + S * 0.012],
                         radius=pasek_h / 2, fill=(0, 0, 0, 90))
    cien = cien.filter(ImageFilter.GaussianBlur(S * 0.02))
    img = Image.alpha_composite(img, cien)

    warstwa = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    dw = ImageDraw.Draw(warstwa)
    dw.text((lx, ly), litera, font=font, fill=(255, 255, 255, 255))
    # żółty pasek „osi czasu” z czarnym grotem play
    dw.rounded_rectangle([pasek_x1, pasek_y, pasek_x2, pasek_y + pasek_h], radius=pasek_h / 2, fill=(232, 228, 90, 255))
    img = Image.alpha_composite(img, warstwa)

    return img.resize((rozmiar, rozmiar), Image.LANCZOS)


def main():
    duzy = rysuj(1024)
    duzy.save(os.path.join(TUTAJ, "ikona-1024.png"))

    # .icns przez iconutil
    iconset = tempfile.mkdtemp(suffix=".iconset")
    for r in (16, 32, 128, 256, 512):
        duzy.resize((r, r), Image.LANCZOS).save(os.path.join(iconset, f"icon_{r}x{r}.png"))
        duzy.resize((r * 2, r * 2), Image.LANCZOS).save(os.path.join(iconset, f"icon_{r}x{r}@2x.png"))
    cel = os.path.join(TUTAJ, "AppIcon.icns")
    subprocess.run(["iconutil", "-c", "icns", iconset, "-o", cel], check=True)
    shutil.rmtree(iconset, ignore_errors=True)

    # ikony PWA dla telefonu
    os.makedirs(WEB, exist_ok=True)
    duzy.resize((192, 192), Image.LANCZOS).save(os.path.join(WEB, "ikona-192.png"))
    duzy.resize((512, 512), Image.LANCZOS).save(os.path.join(WEB, "ikona-512.png"))
    print("OK:", cel)


if __name__ == "__main__":
    main()
