# -*- coding: utf-8 -*-
"""
Moduł edytorski generatora: napisy jako małe kompozycje typograficzne
(baza: inspiracja 4 — „create culture not content") oraz animacja
obserwowania jak na TikToku (awatar z plusem, który zmienia się w tik).

Fraza edytorska w plan.json → "frazy_edytorskie":
    {"y": 230,                         górna krawędź kompozycji w px
     "linie": [
        {"s": "m", "x": 150, "slowa": [["jeżeli", 28.29], ["nie", 28.48]]},
        {"s": "k", "x": 110, "dy": -18, "slowa": [["claude’a", 29.68]]},
        {"s": "p", "x": 110, "tekst": "krok 1/4", "od": 42.12}
     ]}
Style linii (m, s, k, ki, kk, kp, p) i kroje są w styl.json → "edytorski".
Słowo może mieć trzeci element "akcent" — wtedy dostaje kolor akcentu.
Czasy jak wszędzie w planie: sekundy nagrania źródłowego.
"""

import os
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _pil(kroj, instr, px):
    sciezka, idx = kroj["pil"]
    if not os.path.isabs(sciezka):
        sciezka = os.path.join(instr, sciezka)
    f = ImageFont.truetype(sciezka, max(int(px), 1), index=idx)
    if "waga" in kroj:
        try:
            f.set_variation_by_axes([kroj["waga"]])
        except Exception:
            pass
    return f


def _szerokosc(tekst, kroj, instr, px, ls):
    f = _pil(kroj, instr, 200)
    bb = f.getbbox(tekst)
    return (bb[2] - bb[0]) * px / 200 + ls * px * len(tekst)


def font_face(ed, instr, proj):
    """@font-face dla wszystkich krojów stylu; pliki kopiuje do assets/fonts."""
    reguly = []
    for nazwa, k in ed["kroje"].items():
        if "local" in k:
            src = f'local("{k["local"]}")'
        else:
            plik = os.path.basename(k["plik"])
            shutil.copy(os.path.join(instr, k["plik"]), os.path.join(proj, "assets/fonts", plik))
            src = f'url("assets/fonts/{plik}") format("truetype")'
        reguly.append(f'    @font-face {{ font-family: "ed-{nazwa}"; src: {src}; }}')
    return "\n".join(reguly)


def scena_napisow_edytorska(frazy, os_czasu, styl, instr, proj):
    sz, wy = styl["kadr"]["szer"], styl["kadr"]["wys"]
    ed = styl["edytorski"]
    marg = ed["margines_px"]
    html, dane = [], []

    for i, fr in enumerate(frazy, 1):
        y = fr["y"]
        kolor = ed["kolor_jasny"] if fr.get("kolor") == "jasny" else ed["kolor"]
        linie_html, elementy = [], []
        for li, ln in enumerate(fr["linie"], 1):
            st = ed["style"][ln["s"]]
            kroj = ed["kroje"][st["krój"]]
            px = ln.get("px", st["px"])
            y += ln.get("dy", 0)
            x = ln.get("x", marg)
            lid = f"e{i}_{li}"

            if ln["s"] == "p":
                t = os_czasu(ln["od"], luz=0.05)
                linie_html.append(
                    f'<div id="{lid}" class="pig" style="left:{x}px;top:{y:.0f}px;font-size:{px}px;'
                    f'font-family:\'ed-{st["krój"]}\';letter-spacing:{st["ls"]}em">{esc(ln["tekst"].upper())}</div>')
                elementy.append((lid, t, "pig"))
                y += px * 2.2 + 14
                continue

            tekst = " ".join(s[0] for s in ln["slowa"])
            # za szeroka linia dostaje mniejszy krój — kompozycja nie wychodzi za kadr
            srodek = x == "srodek"
            if srodek:
                x = marg
            szer = _szerokosc(tekst, kroj, instr, px, st["ls"])
            if x + szer > sz - marg:
                px = px * (sz - marg - x) / szer
                szer = sz - marg - x
            if srodek:
                x = round((sz - szer) / 2)
            spany = []
            for si, s in enumerate(ln["slowa"], 1):
                t = os_czasu(s[1], luz=0.05)
                if t is None:
                    print(f"  ⚠ słowo '{s[0]}' ({s[1]} s) poza segmentami — pomijam")
                    continue
                wid = f"{lid}_{si}"
                kl = " akcent" if len(s) > 2 and s[2] == "akcent" else ""
                spany.append(f'<span id="{wid}" class="sl{kl}">{esc(s[0])}</span>')
                elementy.append((wid, t, "sl"))
            linie_html.append(
                f'<div class="ln" style="left:{x}px;top:{y:.0f}px;font-size:{px:.1f}px;'
                f'font-family:\'ed-{st["krój"]}\';letter-spacing:{st["ls"]}em;line-height:{st["lh"]}">'
                + " ".join(spany) + "</div>")
            y += px * st["lh"]

        if not elementy:
            continue
        start = min(t for _, t, _ in elementy)
        kl = " jasny" if fr.get("kolor") == "jasny" else ""
        html.append(f'    <div id="ef{i}" class="fraza{kl}" style="color:{kolor}">\n      '
                    + "\n      ".join(linie_html) + "\n    </div>")
        # "do" (czas nagrania): fraza znika wcześniej, np. pod przebitką
        koniec = os_czasu(fr["do"], luz=0.05) if "do" in fr else None
        dane.append((f"ef{i}", start, elementy, koniec))

    wej, uni, wyp = ed["wejscie_slowa_s"], ed["uniesienie_slowa_px"], ed["wyprzedzenie_slowa_s"]
    js = []
    for k, (fid, on, el, koniec) in enumerate(dane):
        on = max(on - wyp, 0)
        off = max(dane[k + 1][1] - wyp, 0) if k + 1 < len(dane) else None
        if koniec is not None:
            off = koniec if off is None else min(off, koniec)
        js.append(f'    tl.set("#{fid}", {{ opacity: 1 }}, {on:.3f});')
        if off is not None:
            js.append(f'    tl.set("#{fid}", {{ opacity: 0 }}, {off:.3f});')
        for eid, t, rodzaj in el:
            t = max(t - wyp, 0)
            if rodzaj == "pig":
                js.append(f'    tl.fromTo("#{eid}", {{ opacity: 0, scale: 0.9 }}, '
                          f'{{ opacity: 1, scale: 1, duration: 0.22, ease: "power2.out" }}, {t:.3f});')
            else:
                js.append(f'    tl.fromTo("#{eid}", {{ opacity: 0, y: {uni} }}, '
                          f'{{ opacity: 1, y: 0, duration: {wej}, ease: "power2.out" }}, {t:.3f});')

    return f"""<template>
  <style>
{font_face(ed, instr, proj)}
    #root {{ position: absolute; inset: 0; }}
    /* fraza stoi od pierwszego elementu do pierwszego elementu następnej;
       widocznością steruje oś czasu (LEKCJE §5) */
    .fraza {{ position: absolute; inset: 0; opacity: 0; }}
    .ln {{ position: absolute; white-space: nowrap; }}
    .sl {{ display: inline-block; opacity: 0; }}
    /* jasne napisy lecą po ciemnej bluzie z jasnym nadrukiem — poświata trzyma czytelność */
    .fraza.jasny .sl, .fraza.jasny .pig {{ text-shadow: 0 2px 10px rgba(12,12,24,.62),
      0 0 30px rgba(12,12,24,.5); }}
    .sl.akcent {{ color: {ed['akcent']}; }}
    /* na jasnym tle sam kontur ma kontrast ~1,9:1 — pigułka wypełniona, tekst ciemny (~5,7:1) */
    .pig {{ position: absolute; opacity: 0; color: {ed['kolor']}; background: {ed['akcent']};
           border-radius: 999px; padding: 0.46em 1.1em 0.4em; line-height: 1; transform-origin: 0% 50%; }}
  </style>
  <div id="root" data-composition-id="napisy" data-width="{sz}" data-height="{wy}"
       data-layout-allow-overflow data-layout-allow-overlap>
{chr(10).join(html)}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js)}
    window.__timelines["napisy"] = tl;
  </script>
</template>
"""


# --------------------------------------------------------------------------
# obserwowanie jak na TikToku
# --------------------------------------------------------------------------

def wytnij_awatar(zrodlo, cel, rozmiar):
    """Z grafiki profilu wycina okrąg z awatarem: szuka obszaru różnego od
    tła w rogach, kadruje do kwadratu i nakłada okrągłą maskę."""
    im = Image.open(zrodlo).convert("RGB")
    a = np.asarray(im).astype(int)
    rog = np.concatenate([a[:20, :20].reshape(-1, 3), a[-20:, -20:].reshape(-1, 3)]).mean(0)
    maska = np.abs(a - rog).sum(axis=2) > 40
    ys, xs = np.nonzero(maska)
    cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
    r = min(xs.max() - xs.min(), ys.max() - ys.min()) / 2
    kw = im.crop((int(cx - r), int(cy - r), int(cx + r), int(cy + r))).resize((rozmiar * 2, rozmiar * 2), Image.LANCZOS)
    m = Image.new("L", kw.size, 0)
    ImageDraw.Draw(m).ellipse([0, 0, kw.width - 1, kw.height - 1], fill=255)
    kw.putalpha(m)
    kw.save(cel)


def scena_obserwuj(cfg, os_czasu, styl, proj, sciezka_awatara, division=True):
    sz, wy = styl["kadr"]["szer"], styl["kadr"]["wys"]
    D = cfg.get("srednica_px", 280)
    cy = cfg.get("srodek_y_px", 1470)
    # 20.11 (Nowy selekcjoner, dialog TFF): „nie chcę, żeby była na tym kremowym tle. Moja animacja ma być
    # przezroczysta, tak samo jak na przykładach tych filmów dialogowych”. Kremowy papier należy tylko do
    # układu Division (górna połówka). Bez Division: samo kółko nad nagraniem, na klatce piersiowej pod
    # brodą (jak w EXAMPLES), nigdy w górnej połowie, bo tam jest twarz.
    # 5.12 (GETAFE Siłownia 2: „chciałbym, żeby ta animacja była nad jego głową, nie pod jego głową”):
    # "nad_glowa": true = Mikołaj wprost chce kółko nad głową; wtedy srodek_y_px/srodek_x_px biorę dosłownie.
    if not division and cy < wy / 2 and not cfg.get("nad_glowa"):
        cy = 1470
    odznaka = round(D * 0.36)
    # 5.11 (UCL): na nagraniu napis zasłaniał dół kółka i odznakę „+”. Awatar na nagraniu (poniżej połowy kadru)
    # kończy się razem z odznaką co najmniej 30 px nad górą napisu.
    try:
        n = styl["napis"]
        gora_napisu = n["srodek_pierwszej_linii_px"] - styl["font"]["wysokosc_wersalika_px"] / styl["_wersalik_em"] \
            * n["interlinia"] / 2
        if cy > wy / 2:
            cy = min(cy, round(gora_napisu - 30 - D / 2 - odznaka / 2))
    except KeyError:
        pass
    czerw = cfg.get("kolor", "#FE2C55")
    on = os_czasu(cfg["od"], luz=0.05)
    klik = os_czasu(cfg["klik"], luz=0.05)
    os.makedirs(os.path.join(proj, "assets/img"), exist_ok=True)
    wytnij_awatar(sciezka_awatara, os.path.join(proj, "assets/img/awatar.png"), D)
    lewo, gora = cfg.get("srodek_x_px", sz / 2) - D / 2, cy - D / 2
    z = styl["zdjecie"]
    # 1.11 (Mikołaj): animacja obserwowania stoi na tym samym kremowym papierze co wycinanki Paper PNG,
    # nie na czerni. Awatar w górnej połówce (Division) → papier tylko na górze, nagranie zostaje pod spodem;
    # awatar niżej (na nagraniu) → bez papieru.
    papier_h = wy // 2 if (division and cy < wy / 2) else 0
    papier = (f"""<div id="ob-papier" class="clip" data-start="{on:.3f}" data-duration="{os_czasu.dlugosc - on:.3f}" data-track-index="1">
      <svg width="0" height="0" style="position:absolute"><defs>
        <filter id="ob-ziarno" x="0" y="0" width="100%" height="100%">
          <feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="11" />
          <feColorMatrix values="0 0 0 0 .55  0 0 0 0 .53  0 0 0 0 .49  0 0 0 -1.05 1.02" />
        </filter></defs></svg>
      <svg class="ziarno" width="100%" height="100%"><rect width="100%" height="100%" filter="url(#ob-ziarno)" /></svg>
      <div class="winieta"></div><div class="szew"></div>
    </div>""" if papier_h else "")
    return f"""<template>
  <style>
    #root {{ position: absolute; inset: 0; }}
    #ob-papier {{ position: absolute; left: 0; top: 0; width: {sz}px; height: {papier_h}px; overflow: hidden; background: #e8e1d3; }}
    #ob-papier .ziarno {{ position: absolute; inset: 0; opacity: .5; mix-blend-mode: multiply; }}
    #ob-papier .winieta {{ position: absolute; inset: 0;
      background: radial-gradient(ellipse 75% 62% at 50% 44%, rgba(0,0,0,0) 55%, rgba(40,28,14,.32) 100%); }}
    #ob-papier .szew {{ position: absolute; left: 0; right: 0; bottom: 0; height: 170px;
      background: linear-gradient(rgba(20,14,8,0), rgba(20,14,8,.40)); }}
    #ob {{ position: absolute; left: {lewo:.0f}px; top: {gora:.0f}px; width: {D}px; height: {D}px; opacity: 0; }}
    #ob-wn {{ position: absolute; inset: 0; }}
    #ob-awatar {{ position: absolute; inset: 0; border-radius: 50%; border: {max(D // 60, 3)}px solid #fff;
                 box-shadow: 0 10px 34px rgba(0,0,0,0.35); overflow: hidden; }}
    #ob-awatar img {{ width: 100%; height: 100%; display: block; }}
    /* odznaka jak na TikToku: kółko na dolnej krawędzi awatara */
    #ob-odznaka {{ position: absolute; left: {(D - odznaka) / 2:.0f}px; top: {D - odznaka / 2:.0f}px;
                  width: {odznaka}px; height: {odznaka}px; border-radius: 50%; background: {czerw};
                  box-shadow: 0 4px 14px rgba(0,0,0,0.3); }}
    #ob-odznaka svg {{ position: absolute; inset: 0; width: 100%; height: 100%; }}
  </style>
  <div id="root" data-composition-id="obserwuj" data-width="{sz}" data-height="{wy}">
    {papier}
    <div id="ob">
      <div id="ob-wn" data-layout-allow-overflow>
        <div id="ob-awatar"><img id="ob-obraz" class="clip" src="assets/img/awatar.png"
             data-start="{on:.3f}" data-duration="{os_czasu.dlugosc - on:.3f}" data-track-index="0" alt="" /></div>
        <div id="ob-odznaka">
          <svg viewBox="0 0 100 100">
            <g id="ob-plus" style="transform-origin: 50px 50px">
              <line x1="50" y1="28" x2="50" y2="72" stroke="#fff" stroke-width="9" stroke-linecap="round" />
              <line x1="28" y1="50" x2="72" y2="50" stroke="#fff" stroke-width="9" stroke-linecap="round" />
            </g>
            <polyline id="ob-tik" points="29,52 44,66 72,36" fill="none" stroke="{czerw}" stroke-width="10"
                      stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="70" stroke-dashoffset="70" />
          </svg>
        </div>
      </div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    // wejście jak zdjęcia: zoom z rozmyciem
    tl.set("#ob", {{ opacity: 1 }}, {on:.3f});
    tl.fromTo("#ob-wn", {{ scale: {z['skala_startowa']}, filter: "blur({z['rozmycie_startowe_px']}px)" }},
      {{ scale: 1, filter: "blur(0px)", duration: {z['wejscie_s'] + 0.06}, ease: "power2.out" }}, {on:.3f});
    // „kliknięcie": wciśnięcie odznaki, plus obraca się i znika,
    // odznaka bieleje, tik rysuje się na czerwono, sprężyste odbicie
    tl.to("#ob-odznaka", {{ scale: 0.8, duration: 0.08, ease: "power2.in" }}, {klik:.3f});
    tl.to("#ob-wn", {{ scale: 0.97, duration: 0.08, ease: "power2.in" }}, {klik:.3f});
    tl.to("#ob-plus", {{ rotation: 90, opacity: 0, scale: 0.5, duration: 0.16, ease: "power2.in" }}, {klik + 0.04:.3f});
    tl.to("#ob-odznaka", {{ backgroundColor: "#ffffff", duration: 0.14, ease: "none" }}, {klik + 0.08:.3f});
    tl.to("#ob-odznaka", {{ scale: 1, duration: 0.35, ease: "back.out(3)" }}, {klik + 0.08:.3f});
    tl.to("#ob-wn", {{ scale: 1, duration: 0.3, ease: "back.out(2)" }}, {klik + 0.08:.3f});
    tl.to("#ob-tik", {{ strokeDashoffset: 0, duration: 0.24, ease: "power2.out" }}, {klik + 0.14:.3f});
    window.__timelines["obserwuj"] = tl;
  </script>
</template>
"""
