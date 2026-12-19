# -*- coding: utf-8 -*-
"""Miniaturka AI: szkic z Canvy -> gotowa miniaturka w stylu kanału (OpenRouter, Nano Banana Pro).

Przebieg:
  1. model wizyjny czyta szkic z Canvy i pisze prompt do edycji w stylu Mikołaja
     (INSTRUKCJA_PROMPTU.md; ten sam schemat co prompty do Higgsfielda),
  2. model obrazowy (domyślnie google/gemini-3-pro-image = Nano Banana Pro) dostaje
     referencje stylu + prompt + szkic i zwraca obraz 1536x2752 (9:16, 2K),
  3. wynik ląduje w folderze projektu (miniaturka_<data>_<nazwa>_ai.png)
     i w .montaz/miniaturka_ai/ (szkic, prompt, wynik.json).

Poprawki („Popraw wg uwag”): do poprzedniego promptu dopisuje się uwagi Mikołaja
i generuje nową wersję z tego samego szkicu (stara zostaje w archiwum).
"""
import base64
import datetime
import io
import json
import os
import re
import shutil
import ssl
import subprocess
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request

from PIL import Image

APP = os.path.dirname(os.path.abspath(__file__))
BAZA = os.path.join(APP, "miniaturki_ai")
REFERENCJE = os.path.join(BAZA, "referencje")
INSTRUKCJA = os.path.join(BAZA, "INSTRUKCJA_PROMPTU.md")
DOMYSLNY_MODEL = "google/gemini-3-pro-image"
DOMYSLNY_MODEL_PROMPTU = "google/gemini-3.1-flash-lite"
OPENROUTER = "https://openrouter.ai/api/v1/chat/completions"
ROZSZERZENIA = (".jpg", ".jpeg", ".png", ".webp")


def _ctx():
    try:
        return ssl.create_default_context(cafile="/etc/ssl/cert.pem")
    except Exception:
        return ssl.create_default_context()


def _post(key, payload, timeout=420):
    dane = json.dumps(payload).encode()
    ostatni = None
    for proba in range(3):
        req = urllib.request.Request(
            OPENROUTER, data=dane, method="POST",
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json",
                     "HTTP-Referer": "https://github.com/mikolajmakosz/montazysta", "X-Title": "Montazysta"})
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=_ctx()) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "ignore")
            try:
                msg = (json.loads(body).get("error") or {}).get("message") or body
            except Exception:
                msg = body
            ostatni = f"OpenRouter HTTP {e.code}: {str(msg)[:500]}"
            if e.code in (429, 500, 502, 503, 504, 520, 522, 524) and proba < 2:
                time.sleep(4 + 5 * proba)
                continue
            raise RuntimeError(ostatni)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            ostatni = f"Połączenie z OpenRouter: {e}"
            if proba < 2:
                time.sleep(4 + 5 * proba)
                continue
            raise RuntimeError(ostatni)
    raise RuntimeError(ostatni or "Błąd OpenRouter")


def _otworz_rgb(sciezka):
    """Otwiera obraz (także HEIC/AVIF przez sips na macOS) i zwraca RGB."""
    try:
        im = Image.open(sciezka)
        im.load()
    except Exception:
        tmp = tempfile.mktemp(suffix=".jpg")
        try:
            subprocess.run(["sips", "-s", "format", "jpeg", sciezka, "--out", tmp], capture_output=True, check=True)
            im = Image.open(tmp)
            im.load()
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        tlo = Image.new("RGB", im.size, (255, 255, 255))
        tlo.paste(im, mask=im.split()[-1])
        return tlo
    return im.convert("RGB")


def _jpeg_uri(sciezka, max_side=1400, q=88):
    im = _otworz_rgb(sciezka)
    im.thumbnail((max_side, max_side), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=q)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


def referencje_pliki(folder=REFERENCJE):
    if not os.path.isdir(folder):
        return []
    return sorted(os.path.join(folder, f) for f in os.listdir(folder)
                  if f.lower().endswith(ROZSZERZENIA) and not f.startswith("."))


def _czytaj(sciezka, domyslnie=None):
    try:
        with open(sciezka, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return domyslnie


def _zapisz(sciezka, dane):
    os.makedirs(os.path.dirname(sciezka), exist_ok=True)
    tmp = sciezka + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dane, f, ensure_ascii=False, indent=1)
    os.replace(tmp, sciezka)


def _slug(tekst):
    t = unicodedata.normalize("NFKD", tekst).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9]+", "-", t).strip("-").lower() or "miniaturka"


def zbuduj_prompt(draft_path, key, model_prompt=DOMYSLNY_MODEL_PROMPTU, uwagi=""):
    """Model wizyjny czyta szkic i pisze prompt do edycji (jak Claude dla Higgsfielda)."""
    instrukcja = open(INSTRUKCJA, encoding="utf-8").read() if os.path.exists(INSTRUKCJA) else ""
    user = [{"type": "text", "text": "Przeanalizuj załączony szkic miniaturki z Canvy i napisz finalny prompt do edycji "
                                     "obrazu w stylu Mikołaja. Zwróć TYLKO prompt po angielsku — bez komentarza i bez markdown."}]
    if (uwagi or "").strip():
        user.append({"type": "text", "text": "Dodatkowe uwagi Mikołaja (uwzględnij je w prompcie): " + uwagi.strip()})
    user.append({"type": "image_url", "image_url": {"url": _jpeg_uri(draft_path, 1400)}})
    resp = _post(key, {"model": model_prompt, "messages": [{"role": "system", "content": instrukcja},
                                                            {"role": "user", "content": user}],
                       "max_tokens": 3000}, timeout=180)
    txt = ((resp.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    txt = re.sub(r"^```[a-zA-Z]*\s*", "", txt.strip())
    txt = re.sub(r"\s*```$", "", txt).strip()
    if not txt:
        raise RuntimeError("Model nie napisał promptu miniaturki")
    return txt, (resp.get("usage") or {}).get("cost")


def edytuj(draft_path, prompt, key, referencje, model=DOMYSLNY_MODEL, rozmiar="2K"):
    """Nano Banana Pro (OpenRouter): referencje stylu + prompt + szkic -> obraz 9:16 2K."""
    content = [{"type": "text", "text": "REFERENCE STYLE THUMBNAILS (match this premium style, lighting and finish). "
                                        "The LAST attached image is my rough Canva draft to edit — keep its composition, "
                                        "wording, identity and graphic elements."}]
    for r in referencje:
        content.append({"type": "image_url", "image_url": {"url": _jpeg_uri(r, 1000, 86)}})
    content.append({"type": "text", "text": prompt})
    content.append({"type": "image_url", "image_url": {"url": _jpeg_uri(draft_path, 1600, 90)}})
    payload = {"model": model, "messages": [{"role": "user", "content": content}],
               "modalities": ["image", "text"], "image_config": {"aspect_ratio": "9:16", "image_size": rozmiar}}
    resp = _post(key, payload, timeout=420)
    msg = (resp.get("choices") or [{}])[0].get("message") or {}
    imgs = msg.get("images") or []
    if not imgs:
        raise RuntimeError("Model nie zwrócił obrazu: " + str(msg.get("content"))[:400])
    url = (imgs[0].get("image_url") or {}).get("url") or ""
    if url.startswith("data:"):
        data = base64.b64decode(url.split(",", 1)[1])
    else:
        r = subprocess.run(["curl", "-sL", "-m", "120", "-A", "Montazysta/1.0", "-o", "-", url], capture_output=True)
        if r.returncode or not r.stdout:
            raise RuntimeError("Nie udało się pobrać obrazu z wyniku modelu")
        data = r.stdout
    im = Image.open(io.BytesIO(data))
    im.load()
    return im.convert("RGB"), (resp.get("usage") or {}).get("cost"), resp.get("model") or model


def _archiwum():
    """Folder THUMBNAIL DESIGN/Short format thumbnails/AI, jeśli THUMBNAIL DESIGN istnieje obok ANIMATIONS."""
    td = os.path.join(os.path.dirname(os.path.dirname(APP)), "THUMBNAIL DESIGN")
    if os.path.isdir(os.path.join(td, "Short format thumbnails")):
        cel = os.path.join(td, "Short format thumbnails", "AI")
        os.makedirs(cel, exist_ok=True)
        return cel
    return None


def zrob(folder, key, uwagi="", poprawki=None, model=DOMYSLNY_MODEL, model_prompt=DOMYSLNY_MODEL_PROMPTU,
         rozmiar="2K", referencje_dir=REFERENCJE, pisz=print, postep=None):
    rob = os.path.join(folder, ".montaz", "miniaturka_ai")
    os.makedirs(rob, exist_ok=True)
    drafty = sorted([f for f in os.listdir(rob) if f.startswith("draft.") and not f.endswith(".json")],
                    key=lambda f: os.path.getmtime(os.path.join(rob, f)), reverse=True)
    if not drafty:
        raise RuntimeError("Najpierw wrzuć szkic miniaturki z Canvy")
    draft = os.path.join(rob, drafty[0])
    prompt_path = os.path.join(rob, "prompt.txt")

    def krok(proc, etap=None):
        if etap:
            pisz(etap)
        if postep:
            postep(proc, etap)

    krok(8, "Analizuję szkic i piszę prompt…")
    poprzedni = open(prompt_path, encoding="utf-8").read().strip() if os.path.exists(prompt_path) else ""
    if poprawki and poprzedni:
        prompt = (poprzedni + "\n\nADDITIONAL USER FEEDBACK / CORRECTIONS FROM MIKOŁAJ (apply these while keeping "
                  "everything else — composition, wording, identity and colours — exactly the same):\n" + poprawki.strip())
        krok(35, "Poprawiam miniaturkę według uwag…")
    else:
        prompt, koszt_p = zbuduj_prompt(draft, key, model_prompt, uwagi)
        if koszt_p:
            pisz(f"Prompt wygenerowany (${koszt_p:.4f}, {len(prompt)} znaków)")
    with open(prompt_path, "w", encoding="utf-8") as f:
        f.write(prompt)
    pisz("— Prompt (początek): " + " ".join(prompt.split())[:280] + "…")
    refs = referencje_pliki(referencje_dir)
    pisz(f"Referencje stylu: {len(refs)} zdjęć; model: {model}, rozmiar: {rozmiar}")
    krok(45, f"Generuję miniaturkę ({model}, {rozmiar})…")
    t0 = time.time()
    im, koszt, uzyty = edytuj(draft, prompt, key, refs, model=model, rozmiar=rozmiar)
    krok(92, "Zapisuję miniaturkę…")
    if im.width < 1536 or im.height < 2752:
        if im.width / im.height < 9 / 16:
            cel = (int(round(2752 * im.width / im.height)), 2752)
        else:
            cel = (1536, int(round(1536 * im.height / im.width)))
        if cel[0] < 1536:
            cel = (1536, int(round(1536 * cel[1] / cel[0])))
        im = im.resize(cel, Image.LANCZOS)
        pisz(f"Powiększono wynik z modelu do {cel[0]}x{cel[1]}")
    plik_rob = os.path.join(rob, "miniaturka_ai.png")
    im.save(plik_rob)
    p = _czytaj(os.path.join(folder, ".montaz", "projekt.json"), {}) or {}
    nazwa = p.get("nazwa") or os.path.basename(folder)
    dzis = datetime.date.today().isoformat()
    plik_proj = os.path.join(folder, f"miniaturka_{dzis}_{_slug(nazwa)}_ai.png")
    im.save(plik_proj)
    arch = None
    ad = _archiwum()
    if ad:
        arch = os.path.join(ad, os.path.basename(plik_proj))
        shutil.copyfile(plik_proj, arch)
    wynik = {"plik": plik_rob, "plik_w_projekcie": plik_proj, "archiwum": arch, "draft": draft,
             "prompt": prompt, "model": uzyty, "rozmiar": f"{im.width}x{im.height}",
             "referencje": [os.path.basename(r) for r in refs], "koszt": koszt,
             "czas": time.strftime("%Y-%m-%d %H:%M"), "czas_s": round(time.time() - t0, 1)}
    _zapisz(os.path.join(rob, "wynik.json"), wynik)
    pisz(f"✓ Miniaturka gotowa: {im.width}x{im.height}, ${(koszt or 0):.4f}, {wynik['czas_s']} s")
    return wynik


def popraw_prompt(draft_path, key, poprzedni, uwagi, model_prompt=DOMYSLNY_MODEL_PROMPTU):
    """Pisze poprawioną wersję promptu według uwag Mikołaja (widzi szkic i poprzedni prompt)."""
    instrukcja = open(INSTRUKCJA, encoding="utf-8").read() if os.path.exists(INSTRUKCJA) else ""
    user = [{"type": "text", "text": "Poniżej masz swój poprzedni prompt do edycji tego szkicu z Canvy. Popraw go według "
                                     "uwag Mikołaja i zwróć PEŁNY poprawiony prompt po angielsku (tylko prompt — bez "
                                     "komentarza i bez markdown). Zachowaj strukturę i wszystkie elementy, zmień tylko to, "
                                     "o co prosi.\n\nPOPRZEDNI PROMPT:\n" + poprzedni + "\n\nUWAGI MIKOŁAJA:\n" + uwagi.strip()},
            {"type": "image_url", "image_url": {"url": _jpeg_uri(draft_path, 1400)}}]
    resp = _post(key, {"model": model_prompt, "messages": [{"role": "system", "content": instrukcja},
                                                            {"role": "user", "content": user}],
                       "max_tokens": 3000}, timeout=180)
    txt = ((resp.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    txt = re.sub(r"^```[a-zA-Z]*\s*", "", txt.strip())
    txt = re.sub(r"\s*```$", "", txt).strip()
    if not txt:
        raise RuntimeError("Model nie napisał poprawionego promptu")
    return txt, (resp.get("usage") or {}).get("cost")


def zrob_prompt(folder, key, uwagi="", poprawki=None, model_prompt=DOMYSLNY_MODEL_PROMPTU, pisz=print):
    """Prompt maker: szkic z Canvy -> gotowy prompt do Higgsfielda (bez generowania obrazu)."""
    rob = os.path.join(folder, ".montaz", "miniaturka_ai")
    os.makedirs(rob, exist_ok=True)
    drafty = sorted([f for f in os.listdir(rob) if f.startswith("draft.") and not f.endswith(".json")],
                    key=lambda f: os.path.getmtime(os.path.join(rob, f)), reverse=True)
    if not drafty:
        raise RuntimeError("Najpierw wrzuć szkic miniaturki z Canvy")
    draft = os.path.join(rob, drafty[0])
    prompt_path = os.path.join(rob, "prompt.txt")
    poprzedni = open(prompt_path, encoding="utf-8").read().strip() if os.path.exists(prompt_path) else ""
    t0 = time.time()
    if poprawki and poprzedni:
        prompt, koszt = popraw_prompt(draft, key, poprzedni, poprawki, model_prompt)
    else:
        prompt, koszt = zbuduj_prompt(draft, key, model_prompt, uwagi)
    with open(prompt_path, "w", encoding="utf-8") as f:
        f.write(prompt)
    p = _czytaj(os.path.join(folder, ".montaz", "projekt.json"), {}) or {}
    wynik = {"prompt": prompt, "draft": draft, "koszt": koszt, "model_prompt": model_prompt,
             "czas": time.strftime("%Y-%m-%d %H:%M"), "czas_s": round(time.time() - t0, 1),
             "nazwa": p.get("nazwa") or os.path.basename(folder)}
    _zapisz(os.path.join(rob, "prompt_wynik.json"), wynik)
    if pisz:
        pisz(f"Prompt gotowy ({len(prompt)} znaków, ${(koszt or 0):.4f}, {wynik['czas_s']} s)")
    return wynik
