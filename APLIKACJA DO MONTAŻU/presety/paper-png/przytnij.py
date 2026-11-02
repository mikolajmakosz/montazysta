"""Przycina wycinkę PNG do samej postaci (nieprzezroczyste piksele), żeby szablon
Paper PNG mógł ją wyśrodkować i powiększyć. Bez tego puste, przezroczyste marginesy
przesuwają zawodnika w bok i zmniejszają go (Essam, 31.10).

Użycie: python3 przytnij.py WEJŚCIE.png WYJŚCIE.png
"""
import sys

from PIL import Image

wej, wyj = sys.argv[1], sys.argv[2]
im = Image.open(wej).convert("RGBA")
# próg 8/255: pojedyncze, prawie przezroczyste piksele po usuwaniu tła nie liczą się do postaci
alfa = im.getchannel("A").point(lambda a: 255 if a > 8 else 0)
ramka = alfa.getbbox()
if not ramka:
    sys.exit(f"{wej}: brak nieprzezroczystych pikseli")
im.crop(ramka).save(wyj)
print(f"{wyj}: {ramka[2] - ramka[0]}×{ramka[3] - ramka[1]} px (z {im.width}×{im.height})")
