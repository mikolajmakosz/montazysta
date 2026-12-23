#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Aplikacja do montażu: lokalny serwer (tylko biblioteka standardowa Pythona).

Przeglądarka pokazuje transkrypcję klipów, Mikołaj zaznacza fragmenty i wybiera
typ (ja / division / b-roll / wytnij), styl i materiały. Serwer:
  * przygotowuje klipy: lekka kopia do podglądu (proxy) + mapa mowy (mapa_mowy.py);
  * pobiera inspiracje z linków (yt-dlp → arkusz klatek, albo og:image ze strony);
  * składa zlecenie i uruchamia Claude Code bez okna (`claude -p`) na subskrypcji
    z claude.ai: zmienne ANTHROPIC_API_KEY / _AUTH_TOKEN / _BASE_URL są usuwane,
    więc nic nie idzie przez płatne API. Claude dostaje tylko listę poleceń
    potrzebnych do montażu (UPRAWNIENIA), resztę Claude Code odrzuca;
  * render finalny robi sam, bez Claude'a (zbuduj_rolke.py + kontrola.py).

Uruchomienie:
    python3 serwer.py [--port 8765] [--bez-przegladarki]
"""

import argparse
import collections
import datetime
import glob
import hashlib
import html
import json
import math
import mimetypes
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
import uuid
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import autociecie   # obok serwer.py: wcześniejsze podejścia → „Wytnij” zaraz po transkrypcji
import telefon      # dostęp z telefonu: parowanie, tokeny urządzeń, tunel Cloudflare
import miniaturka_ai   # miniaturka z Canvy przez AI (OpenRouter: Nano Banana Pro)

APP = os.path.dirname(os.path.abspath(__file__))
ANIM = os.path.dirname(APP)
# W aplikacji desktopowej projekty leżą poza folderem aplikacji (domyślnie ~/Movies/Montażysta).
# Bez tej zmiennej środowiskowej wszystko działa jak dotąd: projekty w ANIM.
PROJEKTY = os.path.abspath(os.path.expanduser(os.environ.get("MONTAZYSTA_PROJEKTY") or ANIM))
INSTR = os.path.join(ANIM, "INSTRUCTIONS")
SKRYPTY = os.path.join(INSTR, "scripts")
WEB = os.path.join(APP, "web")
PRESETY = os.path.join(APP, "presety")
DANE = os.path.join(APP, "dane")
USTAWIENIA = os.path.join(DANE, "ustawienia.json")

WIDEO = {".mov", ".mp4", ".m4v", ".mkv", ".webm", ".avi"}
AUDIO = {".m4a", ".mp3", ".wav", ".aac"}
OBRAZY = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".heic"}
TYPY = {"ja", "division", "broll", "wytnij"}
DOMYSLNE = {"model": "auto", "ostatnie": [], "silnik": "claude", "openrouter_model": "deepseek/deepseek-v4.1-flash-1214"}

# Co Claude może robić w tle. Bez ogólnego dostępu do terminala: tylko narzędzia
# montażu, a polecenia spoza listy Claude Code odrzuca (tryb -p nie pyta).
# Claude w tle czyta globalny CLAUDE.md Mikołaja (powiadomienia na telefon) i 3.11 po scenariuszu wysłał push:
# jego ostatnia wiadomość zastąpiła wynik z blokami. Powiadomienia wysyła aplikacja, nie Claude w tle.
ZAKAZANE = ["--disallowedTools", "PushNotification"]
UPRAWNIENIA = ["Read", "Write", "Edit", "Glob", "Grep", "WebSearch", "WebFetch", "Skill", "TodoWrite",
               "Bash(python3:*)", "Bash(ffmpeg:*)", "Bash(ffprobe:*)", "Bash(curl:*)",
               "Bash(npx hyperframes:*)", "Bash(npx --yes hyperframes:*)",
               "Bash(npx hyperframes@0.8.193:*)", "Bash(npx --yes hyperframes@0.8.193:*)",
               "Bash(mkdir:*)", "Bash(ls:*)", "Bash(cp:*)", "Bash(cd:*)"]
HF = ["npx", "--yes", "hyperframes@0.8.193"]   # ta sama wersja co w zbuduj_rolke.py

blokady = collections.defaultdict(threading.Lock)   # jedna na projekt.json
przygotowanie = threading.Semaphore(1)               # Parakeet naraz tylko raz
PORT_SERWERA = 8765
TELEFON = telefon.Telefon(DANE, lambda: PORT_SERWERA, lambda: ustawienia())
# Trasy, które telefon może wywołać (tylko po sparowaniu). Reszta — ustawienia, foldery
# na dysku, style, scenariusze — jest wyłącznie dla okna na komputerze.
ZDALNE_TRASY = {"upload", "projekt_otworz", "projekt_zapisz", "generuj", "render", "zatrzymaj",
                "wytnij", "cofnij_ciecie", "glosnosc", "odszumianie", "jasnosc", "popraw_slowo",
                "przebuduj_podglad", "klipy_kolejnosc", "klipy_usun", "klipy_skanuj", "klipy_ponow",
                "media_usun", "telefon_paruj", "telefon_projekt"}


# --------------------------------------------------------------------------
# pliki i ustawienia
# --------------------------------------------------------------------------

def czytaj_json(sciezka, domyslnie=None):
    try:
        with open(sciezka, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return domyslnie


def zapisz_json(sciezka, dane):
    os.makedirs(os.path.dirname(sciezka), exist_ok=True)
    tmp = sciezka + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dane, f, ensure_ascii=False, indent=1)
    os.replace(tmp, sciezka)


def ustawienia():
    return {**DOMYSLNE, **(czytaj_json(USTAWIENIA, {}) or {})}


def zapisz_ustawienia(zmiany):
    u = {**ustawienia(), **zmiany}
    zapisz_json(USTAWIENIA, u)
    return u


def zapamietaj_projekt(folder):
    ost = [f for f in ustawienia()["ostatnie"] if f != folder]
    zapisz_ustawienia({"ostatnie": [folder] + ost[:19]})


def bezpieczna_nazwa(nazwa):
    nazwa = os.path.basename(unicodedata.normalize("NFC", nazwa)).strip()
    nazwa = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", nazwa)
    return nazwa or "plik"


def slug(tekst):
    t = unicodedata.normalize("NFKD", tekst).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9]+", "-", t).strip("-").lower() or uuid.uuid4().hex[:6]


def wolna_sciezka(katalog, nazwa):
    os.makedirs(katalog, exist_ok=True)
    rdzen, ext = os.path.splitext(nazwa)
    cel, n = os.path.join(katalog, nazwa), 2
    while os.path.exists(cel):
        cel = os.path.join(katalog, f"{rdzen}_{n}{ext}")
        n += 1
    return cel


def dozwolona(sciezka):
    """Serwer oddaje tylko pliki z ANIMATIONS, aplikacji i znanych projektów."""
    p = os.path.realpath(sciezka)
    korzenie = [ANIM, APP, PROJEKTY] + ustawienia()["ostatnie"]
    return any(p == os.path.realpath(k) or p.startswith(os.path.realpath(k) + os.sep) for k in korzenie)


def dozwolona_zdalnie(sciezka):
    """Z telefonu tylko pliki projektów (nagrania, podglądy, materiały) — nigdy kodu, stylów ani ustawień."""
    p = os.path.realpath(sciezka)
    korzenie = [PROJEKTY] + ustawienia()["ostatnie"]
    return any(p.startswith(os.path.realpath(k) + os.sep) and
               os.path.realpath(k) not in (os.path.realpath(APP), os.path.realpath(ANIM)) for k in korzenie)


def folder_dozwolony(folder):
    """Czy telefon może dotknąć projektu w tym folderze (folder w katalogu projektów albo na liście ostatnich)."""
    if not folder:
        return False
    p = os.path.realpath(os.path.abspath(os.path.expanduser(folder)))
    for k in [PROJEKTY] + ustawienia()["ostatnie"]:
        rk = os.path.realpath(k)
        if p == rk or (p.startswith(rk + os.sep) and rk not in (os.path.realpath(APP), os.path.realpath(ANIM))):
            return True
    return False


def ffprobe_dlugosc(sciezka):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", sciezka], capture_output=True, text=True)
    try:
        return round(float(r.stdout.strip()), 3)
    except ValueError:
        return None


# --------------------------------------------------------------------------
# projekt: <folder>/.montaz/projekt.json
# --------------------------------------------------------------------------
# Pola, które zmienia przeglądarka (reszta należy do serwera i zadań w tle,
# więc zapis z przeglądarki ich nie nadpisze).
POLA_UI = ("nazwa", "notatka", "domyslne", "segmenty", "napisy", "foldery_materialow", "opis_montazu", "opis_czasy",
           "do_wyciecia", "opis_miniaturki", "komentarze",
           "komentarze_miniaturki")   # komentarze: dwuklik w odtwarzacz (13.11)

# style napisów do wyboru w projekcie (opisy stylów: INSTRUCTIONS/STYLE/README.md)
STYLE_NAPISOW = {
    "tff": {"nazwa": "TFF", "silnik": "frazy",
            "opis": "1:1 jak u montażysty Mikołaja (4.11): Staatliches, biel + fiolet #FE90FF (klasa lawenda), "
                    "ciemny zaokrąglony obrys, słowo po słowie. styl.json BEZ ZMIAN: nie ustawiaj styl.font ani "
                    "styl.napis (wtedy znika obrys). ZIELENI NIE MA: nie używaj klasy zielony. Fiolet: jedno "
                    "słowo-klucz na frazę (czasem dwa albo żadne), nazwy i liczby. Frazy 1–2 linie, 2–4 słowa "
                    "w linii, do ~18 znaków. Opis: INSTRUCTIONS/STYL.md sekcja Napisy, klatki wzoru "
                    "INSTRUCTIONS/STYLE/TFF/wzor_*.jpg (obejrzyj je narzędziem Read)",
            "wzory": [os.path.join(INSTR, "STYLE", "TFF", n) for n in
                      ("wzor_dwie_linie.jpg", "wzor_fiolet.jpg", "wzor_fiolet_druga_linia.jpg")]},
    "division": {"nazwa": "Division (Bebas Neue)", "silnik": "frazy",
                 "opis": "białe wersaliki Bebas Neue, jak w ZŁOTA PIŁKA LEWY EWA i KANE VS LEWY: "
                         "styl.font i styl.napis z INSTRUCTIONS/STYLE/DIVISION/STYL.md (sekcja Napisy). "
                         "Pozycja według typu fragmentu: division i broll na środku (srodek_y_px 960), "
                         "ja na dole; tabela w INSTRUKCJA_DLA_CLAUDE.md. Oryginalna poświata (0 0 3px rgba(0,0,0,.95), 0 2px 8px rgba(0,0,0,.8), 0 5px 24px rgba(0,0,0,.6)), "
                         "na Division miękki #cien nad szwem jak w KANE VS LEWY, ale BEZ długiego płaskiego szarego pasa "
                         "w poprzek kadru (STYLE ANIMACJI/ZASADY.md). "
                         "Sam krój napisów, NIE ustawiaj styl.uklad dla całego "
                         "filmu: układ ekranu wynika z typów fragmentów",
                 "wzory": [os.path.join(ANIM, "ZŁOTA PIŁKA LEWY EWA", "MONTAZ_HF", "plan.json"),
                           os.path.join(ANIM, "KANE VS LEWY", "MONTAZ_HF", "plan.json")]},
    "edytorski": {"nazwa": "Edytorski (Time for Marketing)", "silnik": "frazy_edytorskie",
                  "opis": "mieszana typografia (Helvetica + Garamond + Pinyon), jedno duże słowo-klucz, "
                          "jak w rolkach Time for Marketing: STYL.md, sekcja „Styl edytorski”, i "
                          "szablony/plan_edytorski_przyklad.json",
                  "wzory": [os.path.join(ANIM, "timeformarkting.tv", "CLAUDE 4 KROKI _2", "MONTAZ_HF", "plan.json"),
                            os.path.join(ANIM, "CLAUDE W 4 KROKACH", "MONTAZ_HF", "plan.json")]},
}


def sciezka_projektu(folder):
    return os.path.join(folder, ".montaz", "projekt.json")


def nowy_projekt(nazwa, folder, notatka):
    return {"wersja": 1, "nazwa": nazwa, "folder": folder, "notatka": notatka,
            "utworzono": time.strftime("%Y-%m-%d %H:%M"),
            "klipy": [], "segmenty": [], "referencje": [], "media": [], "generacje": [],
            "domyslne": {"typ": "ja", "preset": None, "grafiki": "moje_i_szukaj", "png": "png"},
            "claude_sesja": None, "napisy": "tff"}


def wczytaj(folder):
    return czytaj_json(sciezka_projektu(folder))


def zmien(folder, funkcja):
    """Bezpieczna zmiana projektu z dowolnego wątku."""
    with blokady[folder]:
        p = wczytaj(folder)
        if p is None:
            raise FileNotFoundError(folder)
        wynik = funkcja(p)
        zapisz_json(sciezka_projektu(folder), p)
        return wynik


def nastepne_id(lista, prefiks):
    n = max([int(x["id"][len(prefiks):]) for x in lista
             if str(x.get("id", "")).startswith(prefiks) and x["id"][len(prefiks):].isdigit()] + [0])
    return f"{prefiks}{n + 1}"


def dopisz(lista, prefiks, pola):
    """Dodaje element z kolejnym id i zwraca to id."""
    i = nastepne_id(lista, prefiks)
    lista.append({"id": i, **pola})
    return i


def slowa_klipu(folder, klip):
    """Mapa mowy spłaszczona do listy słów: {t, s, e, f} (f = numer fragmentu)."""
    mapa = czytaj_json(os.path.join(folder, klip["mapa"])) if klip.get("mapa") else None
    if not mapa:
        return []
    slowa = []
    for nf, fr in enumerate(mapa["fragmenty"]):
        for s in fr["slowa"]:
            slowa.append({"t": s["tekst"], "s": s["start"], "e": s["koniec"], "f": nf})
    return slowa


def gotowy_film(folder):
    plan = czytaj_json(os.path.join(folder, "MONTAZ_HF", "plan.json"))
    if not plan or "wynik" not in plan:
        return None
    return os.path.normpath(os.path.join(folder, "MONTAZ_HF", plan["wynik"]))


def projekt_dla_przegladarki(folder):
    p = wczytaj(folder)
    if p is None:
        return None
    for k in p["klipy"]:
        k["slowa"] = slowa_klipu(folder, k)
    podglad = os.path.join(folder, "MONTAZ_HF", "out", "podglad.mp4")
    p["podglad"] = ({"sciezka": podglad, "czas": os.path.getmtime(podglad)}
                    if os.path.exists(podglad) else None)
    raport = os.path.join(folder, ".montaz", "raport.md")
    p["raport"] = open(raport, encoding="utf-8").read() if os.path.exists(raport) else None
    wynik = gotowy_film(folder)
    p["film"] = ({"sciezka": wynik, "czas": os.path.getmtime(wynik)}
                 if wynik and os.path.exists(wynik) else None)
    p["montaz"] = montaz_projektu(folder, p)
    p["podglad_w_toku"] = trwa(folder, "podglad")
    p["miniaturka"] = wynik_miniaturki(folder)
    p["miniaturka_ai"] = wynik_miniaturki_ai(folder)
    p["miniaturka_prompt"] = czytaj_json(os.path.join(folder, ".montaz", "miniaturka_ai", "prompt_wynik.json"))
    p["jasnosc_planu"] = jasnosc_planu(sciezka_planu(folder))
    # instrukcja dla Claude'a zmieniona od ostatniej tury: „Zaktualizuj film” liczy to jako zmianę
    ostatnia = next((g for g in reversed(p["generacje"]) if g.get("sesja")), None)
    p["nowe_zasady"] = bool(ostatnia) and ostatnia.get("instrukcja") != odcisk_instrukcji()
    return p


def sciezka_planu(folder):
    return os.path.join(folder, "MONTAZ_HF", "plan.json")


def montaz_projektu(folder, p):
    """Transkrypcja po montażu: słowa, które zostały w segmentach planu, z czasem
    w gotowym filmie ("wy") i w swoim klipie ("ks"). Czasy planu = czas klipu + przesunięcie."""
    plan = czytaj_json(sciezka_planu(folder))
    if not plan or not plan.get("segmenty"):
        return None
    po_pliku = {os.path.basename(k["plik"]): k for k in p["klipy"]}
    segmenty, slowa, t = [], [], 0.0
    for n, s in enumerate(sorted(plan["segmenty"], key=lambda s: s["od"])):
        k = po_pliku.get(os.path.basename(s.get("zrodlo", plan.get("zrodlo", ""))))
        prz = s.get("przesuniecie", 0)
        segmenty.append({"od": s["od"], "do": s["do"], "wy": round(t, 3), "klip": k["id"] if k else None,
                         "ks": round(s["od"] - prz, 3), "kd": round(s["do"] - prz, 3)})
        for w in (k or {}).get("slowa", []):
            a, b = w["s"] + prz, w["e"] + prz
            if s["od"] <= (a + b) / 2 <= s["do"]:
                slowa.append({"t": w["t"], "s": round(a, 3), "e": round(b, 3), "n": n, "klip": k["id"],
                              "ks": w["s"], "wy": round(t + max(a - s["od"], 0), 3)})
        t += s["do"] - s["od"]
    return {"segmenty": segmenty, "slowa": slowa, "dlugosc": round(t, 3),
            "czas": os.path.getmtime(sciezka_planu(folder)), "cofnij": len(p.get("historia_ciec", []))}


# --------------------------------------------------------------------------
# zadania w tle
# --------------------------------------------------------------------------

class Zadanie:
    def __init__(self, folder, rodzaj, opis, cel=None):
        self.id = uuid.uuid4().hex[:10]
        self.folder, self.rodzaj, self.opis, self.cel = folder, rodzaj, opis, cel
        self.status = "czeka"
        self.log = collections.deque(maxlen=600)
        self.proc = None
        self.start = time.time()
        self.koniec = None
        self.podsumowanie = None
        # licznik procentowy (5.11, Mikołaj: „żeby było widać, ile procent jest już zrobione”)
        self.postep, self.etap = 0.0, ""
        self._kroki, self.przyblizony = 0, False
        self._render = None   # (od kiedy, procent na starcie renderu, ile procent zajmuje render)

    def pisz(self, linia):
        linia = linia.rstrip()
        if linia:
            self.log.append(linia)
            try:
                postep_z_linii(self, linia)
            except Exception:
                pass   # licznik nigdy nie może zepsuć pracy

    def ustaw_postep(self, procent, etap=None):
        if procent >= self.postep:
            self.postep = procent
            if etap:
                self.etap = etap

    def postep_teraz(self):
        """Procent na teraz: w czasie renderu z ostatniej linii @hf-progress w out/render.log."""
        if self.status == "gotowe":
            return 100
        p = self.postep
        if self._render and self.status == "trwa":
            od, baza, zakres = self._render
            log = os.path.join(self.folder or "", "MONTAZ_HF", "out", "render.log")
            try:
                if os.path.getmtime(log) >= od - 1:
                    with open(log, "rb") as f:
                        f.seek(max(os.path.getsize(log) - 6000, 0))
                        ogon = f.read().decode("utf-8", "ignore")
                    pct = [float(x) for x in re.findall(r'@hf-progress \{[^}]*"pct":\s*([\d.]+)', ogon)]
                    if pct:
                        p = max(p, baza + zakres * min(pct[-1], 100) / 100)
            except OSError:
                pass
        return int(min(p, 99))

    def jako_dict(self):
        return {"id": self.id, "rodzaj": self.rodzaj, "opis": self.opis, "cel": self.cel,
                "status": self.status, "start": self.start, "koniec": self.koniec,
                "podsumowanie": self.podsumowanie, "log": list(self.log)[-120:],
                "postep": self.postep_teraz(), "etap": self.etap, "przyblizony": self.przyblizony}


def postep_z_linii(z, linia):
    """Linia logu → procent i etap. Claude nie mówi, ile mu zostało, a plan i animacje często zapisuje skryptem
    (sprawdzone na logach UCL i Ronaldo 5.11), więc część Claude'a to przybliżenie z liczby wykonanych kroków
    (szybko na początku, wolniej pod koniec, nigdy wstecz), a render to dokładny procent z HyperFrames."""
    r, l = z.rodzaj, linia
    if l.startswith("$ ") and "zbuduj_rolke.py" in l:
        baza, zakres = {"claude": (80, 19), "podglad": (10, 88), "render": (3, 92)}.get(r, (0, 0))
        if zakres:
            z.przyblizony = False
            z.ustaw_postep(baza, "Render filmu" if r == "render" else "Render podglądu")
            z._render = (time.time(), baza, zakres)
        return
    if r == "render" and l.startswith("— kontrola gotowego pliku"):
        z._render = None
        z.ustaw_postep(96, "Kontrola gotowego filmu")
        return
    if r == "podglad" and not z.postep:
        z.ustaw_postep(3, "Cięcia i dźwięk")
        return
    if r not in ("claude", "miniaturka"):
        return
    if l.startswith("$ claude"):
        z.przyblizony = True
        z.ustaw_postep(2, "Claude czyta zlecenie")
        return
    if r == "claude" and (l.startswith("  ⇥") or l.startswith("  ✂") or l.startswith("— render podglądu")):
        z.przyblizony = False
        z.ustaw_postep(78, "Cięcia i dźwięk")
        return
    if not l.startswith("▸ "):
        return
    z._kroki += 1
    skala, gora = (40, 73) if r == "claude" else (12, 88)
    z.ustaw_postep(3 + gora * (1 - math.exp(-z._kroki / skala)))
    z.etap = etap_z_narzedzia(l, r)


def etap_z_narzedzia(l, rodzaj):
    """Co Claude robi w tej chwili, po polsku, z linii narzędzia."""
    m = l.lower()
    if "snapshot" in m or "/artifacts/snapshots" in m or "kontrola_przebitek" in m:
        return "Sprawdza klatki"
    if "zbuduj_rolke" in m:
        return "Buduje film"
    if "websearch" in m or "webfetch" in m or "curl " in m or "zbierz_zdjecia" in m or "_kand" in m:
        return "Szuka zdjęć"
    if rodzaj == "miniaturka":
        if " kandydaci" in m:
            return "Wybiera Twoją klatkę"
        if " zloz" in m:
            return "Składa miniaturkę"
        return "Szuka bohatera"
    if "raport.md" in m and ("write:" in m or "edit:" in m):
        return "Pisze raport"
    if "/przebitki/" in m or "/presety/" in m or "migawki" in m or "pod_twarza" in m:
        return "Buduje animacje"
    if "plan.json" in m or "build_plan" in m or "/mapy/" in m:
        return "Układa plan montażu"
    if "instrukcja" in m or "zlecenie.json" in m or "skill.md" in m or "styl.md" in m:
        return "Czyta zlecenie i zasady"
    return "Pracuje nad montażem"


ZADANIA = {}


def uruchom_zadanie(z, funkcja):
    ZADANIA[z.id] = z

    def bieg():
        z.status = "trwa"
        try:
            funkcja(z)
            if z.status == "trwa":
                z.status = "gotowe"
        except Exception as e:   # błąd zadania ma trafić do przeglądarki, nie zabić serwera
            if z.status != "zatrzymane":
                z.status = "blad"
                z.pisz(f"✗ {e}")
        z.koniec = time.time()
        # 18.11: Mikołaj chce wiadomość także o gotowej miniaturce (nowej i po poprawkach)
        if z.rodzaj in ("claude", "render", "styl", "scenariusz", "miniaturka", "miniaturka_ai") and z.status in ("gotowe", "blad"):
            powiadom_o_koncu(z)
    threading.Thread(target=bieg, daemon=True).start()
    return z


# Mikołaj odchodzi od komputera na czas montażu (15–30 min), więc koniec pracy Claude'a
# i renderu idzie iMessage'em na jego własny adres (ustawienia.json → "imessage").
WYSLIJ_IMESSAGE = '''on run argv
    tell application "Messages"
        set konto to 1st account whose service type = iMessage
        send (item 2 of argv) to participant (item 1 of argv) of konto
    end tell
end run'''


def wyslij_imessage(tekst):
    adres = ustawienia().get("imessage")
    if not adres:
        return "brak adresu imessage w dane/ustawienia.json"
    r = subprocess.run(["osascript", "-e", WYSLIJ_IMESSAGE, adres, tekst],
                       capture_output=True, text=True, timeout=30)
    return r.stderr.strip() or None


def powiadom_o_koncu(z):
    projekt = ((wczytaj(z.folder) or {}).get("nazwa") or os.path.basename(z.folder)) if z.folder else z.opis
    co = {"claude": "montaż Claude'a", "render": "render finalny", "styl": "budowa stylu",
          "scenariusz": "scenariusz", "miniaturka": "miniaturka", "miniaturka_ai": "miniaturka AI"}[z.rodzaj]
    zenski = z.rodzaj in ("miniaturka", "miniaturka_ai", "styl")   # „miniaturka gotowa”, „budowa stylu gotowa”
    if z.status == "blad":
        tekst = f"Montażysta · {projekt}: {co} {'przerwana' if zenski else 'przerwany'} błędem. {(z.log[-1] if z.log else '')[:200]}"
    else:
        streszczenie = ""
        for zdanie in re.split(r"(?<=[.!?])\s+", " ".join((z.podsumowanie or "").replace("**", "").split())):
            if streszczenie and len(streszczenie) + len(zdanie) > 220:
                break
            streszczenie = f"{streszczenie} {zdanie}".strip()
        tekst = f"Montażysta · {projekt}: {co} {'gotowa' if zenski else 'gotowy'}. {streszczenie}".strip()
    try:
        blad = wyslij_imessage(tekst)
    except (OSError, subprocess.TimeoutExpired) as e:
        blad = str(e)
    if blad:
        z.pisz(f"  (powiadomienie iMessage nie poszło: {blad[:200]})")


# 3.11 (JESUS) poprawki padły w połowie: „API Error: The socket connection was closed unexpectedly”.
# Taki błąd sieci nie jest winą zadania, więc ta sama rozmowa Claude'a wznawia się sama po przerwie.
BLAD_SIECI = re.compile(r"API Error.*(socket|connection|ECONNRESET|overloaded|\b5\d\d\b|timed? ?out|fetch failed|network)"
                        r"|Request timed out|Connection error", re.I)
PRZERWY_PONOWIEN = (30, 90, 180)
KONTYNUUJ = ("Połączenie z API zerwało się w trakcie Twojej pracy (błąd sieci, nie Twój). Kontynuuj dokładnie od "
             "miejsca przerwania: sprawdź, co już jest zrobione w projekcie, i dokończ zadanie z poprzedniego "
             "polecenia. Nie zaczynaj od nowa i nie powtarzaj gotowych kroków.")


# 9.11 (BLOKOWANIE GIER): Claude w trybie -p puścił budowę w tle („czekam na zakończenie”) i skończył turę.
# Koniec tury kończy sesję i zabija zadania w tle, więc nie obejrzał klatek i nie napisał raportu.
DOKONCZ = ("Twoja poprzednia odpowiedź zakończyła sesję, a polecenia, które zostawiłeś w tle (budowa, czekanie na "
           "nią), zostały przez to przerwane: w tym trybie nikt nie dostarcza powiadomień z tła. Sprawdź, co już jest "
           "zrobione w projekcie, i dokończ całe zadanie z poprzedniego polecenia (budowa, klatki, kontrole, raport). "
           "Długie polecenia uruchamiaj NA PIERWSZYM PLANIE (bez run_in_background, timeout do 600000 ms) i zakończ "
           "odpowiedź dopiero, gdy cała praca jest zrobiona.")


BLAD_LOGOWANIA = re.compile(r"Failed to authenticate|OAuth|Please run /login|Not logged in", re.I)


def czytelny_blad(blad):
    if BLAD_LOGOWANIA.search(blad or ""):
        return ("Claude Code jest wylogowany z subskrypcji. Otwórz Terminal, wpisz: claude auth login, "
                f"zaloguj się i puść zlecenie jeszcze raz. ({blad})")
    return blad


def z_ponowieniem(z, uruchom, sesja):
    """uruchom(wznow) odpala Claude'a (wznow = id sesji albo None) i zwraca tekst błędu albo None.
    sesja() daje id rozmowy. Przy błędzie sieci czeka i wznawia tę samą rozmowę, najwyżej 3 razy.
    Gdy Claude skończył turę, zostawiając zadania w tle (zginęły razem z sesją), wznawia rozmowę z
    poleceniem dokończenia, najwyżej 2 razy. Tekst wznowienia: z.tekst_wznowienia."""
    wznow, proby_sieci, dokonczenia = None, list(PRZERWY_PONOWIEN), 0
    while True:
        z.zabite_w_tle = 0
        try:
            blad = uruchom(wznow)
        except RuntimeError as e:
            blad = str(e)
        if not blad:
            if z.zabite_w_tle and dokonczenia < 2 and sesja() and z.status != "zatrzymane":
                dokonczenia += 1
                z.pisz("⚠ Claude skończył turę, a jego praca w tle (budowa) została przerwana. "
                       "Wznawiam tę samą rozmowę, żeby ją dokończył…")
                z.tekst_wznowienia, wznow = DOKONCZ, sesja()
                continue
            return
        siec = BLAD_SIECI.search(blad) or BLAD_SIECI.search(z.podsumowanie or "")
        if not proby_sieci or not siec or not sesja() or z.status == "zatrzymane" or blad == "zatrzymane":
            raise RuntimeError(czytelny_blad(z.podsumowanie)
                               if BLAD_LOGOWANIA.search(z.podsumowanie or "") else blad)
        przerwa = proby_sieci.pop(0)
        z.pisz(f"⚠ Zerwane połączenie z API. Za {przerwa} s wznawiam tę samą rozmowę Claude'a od miejsca przerwania…")
        for _ in range(przerwa):
            if z.status == "zatrzymane":
                raise RuntimeError("zatrzymane")
            time.sleep(1)
        z.tekst_wznowienia, wznow = KONTYNUUJ, sesja()


def zadanie_w_tle_zabite(z, d):
    """Linia stream-json o zadaniu w tle zabitym przy końcu sesji (patrz DOKONCZ)."""
    if d.get("type") == "system" and d.get("subtype") == "task_updated" and \
            (d.get("patch") or {}).get("status") == "killed":
        z.zabite_w_tle = getattr(z, "zabite_w_tle", 0) + 1


def proces(z, polecenie, cwd=None, env=None, linia_cb=None):
    """Uruchamia proces i przepisuje jego wyjście do logu zadania."""
    z.pisz("$ " + " ".join([os.path.basename(polecenie[0])] + [str(c) for c in polecenie[1:]])[:300])
    z.proc = subprocess.Popen(polecenie, cwd=cwd, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, bufsize=1)
    for linia in z.proc.stdout:
        (linia_cb or z.pisz)(linia)
    z.proc.wait()
    if z.status == "zatrzymane":
        raise RuntimeError("zatrzymane")
    if z.proc.returncode != 0:
        raise RuntimeError(f"{os.path.basename(polecenie[0])} zakończył się kodem {z.proc.returncode}")


def trwa(folder, rodzaj):
    return any(z.folder == folder and z.rodzaj == rodzaj and z.status in ("czeka", "trwa")
               for z in ZADANIA.values())


# ---- przygotowanie klipu: proxy + mapa mowy --------------------------------

def przygotuj_klip(folder, klip_id):
    klip = next(k for k in wczytaj(folder)["klipy"] if k["id"] == klip_id)
    z = Zadanie(folder, "klip", f"Przygotowanie {klip['plik']}", klip_id)

    def ustaw(**pola):
        def f(pr):
            for k in pr["klipy"]:
                if k["id"] == klip_id:
                    k.update(pola)
        zmien(folder, f)

    def proxy(z, zrodlo, cel):
        # lekka kopia do odtwarzacza: H.264 540 px (Chrome nie odtwarza HEVC z iPhone'a)
        wspolne = ["ffmpeg", "-y", "-loglevel", "error", "-i", zrodlo, "-vf", "scale=540:-2", "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart"]
        try:
            proces(z, wspolne + ["-c:v", "h264_videotoolbox", "-b:v", "2M", cel])
        except RuntimeError:
            z.pisz("  sprzętowy enkoder niedostępny → libx264")
            proces(z, wspolne + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "26", cel])

    def praca(z):
        zrodlo = os.path.join(folder, klip["plik"])
        try:
            ustaw(stan="czeka")
            with przygotowanie:
                ustaw(stan="proxy", dlugosc=ffprobe_dlugosc(zrodlo))
                wzgl = os.path.join(".montaz", "proxy", f"{klip_id}.mp4")
                os.makedirs(os.path.join(folder, ".montaz", "proxy"), exist_ok=True)
                proxy(z, zrodlo, os.path.join(folder, wzgl))
                ustaw(proxy=wzgl, stan="transkrypcja")
                mapa = os.path.join(".montaz", "mapy", f"{klip_id}.json")
                os.makedirs(os.path.join(folder, ".montaz", "mapy"), exist_ok=True)
                proces(z, [sys.executable, os.path.join(SKRYPTY, "mapa_mowy.py"), zrodlo,
                           "--wynik", os.path.join(folder, mapa)])
                ustaw(mapa=mapa, stan="gotowe")
            auto_wytnij(folder, klip_id, z)
            auto_wytnij_klipy(folder, z)
        except Exception:
            ustaw(stan="blad")
            raise
    return uruchom_zadanie(z, praca)


def auto_wytnij(folder, klip_id, z=None):
    """Zaraz po transkrypcji: wcześniejsze podejścia do tego samego zdania i zająknięcia → „Wytnij”
    (autociecie.py). Mikołaj 31.10: „jak wgrywam klipy, od razu je tnij”. Tylko w klipie, w którym
    nic jeszcze nie jest zaznaczone, żeby nie nadpisać jego decyzji."""
    def f(p):
        klip = next(k for k in p["klipy"] if k["id"] == klip_id)
        if any(sg.get("klip") == klip_id for sg in p["segmenty"]):
            return 0
        slowa = slowa_klipu(folder, klip)
        d = p.get("domyslne", {})
        zakresy = autociecie.ciecia([{"t": w["t"], "s": w["s"], "e": w["e"]} for w in slowa])
        for w0, w1 in zakresy:
            p["segmenty"].append({"id": f"auto{klip_id}_{w0}", "klip": klip_id, "w0": w0, "w1": w1, "typ": "wytnij",
                                  "auto": True, "notatka": "", "preset": None, "grafiki": d.get("grafiki", "moje_i_szukaj"),
                                  "png": d.get("png", "png"), "referencje": [], "media": [],
                                  "od": slowa[w0]["s"], "do": slowa[w1]["e"],
                                  "tekst": " ".join(w["t"] for w in slowa[w0:w1 + 1])})
        return len(zakresy)
    n = zmien(folder, f)
    if z and n:
        z.pisz(f"✂ automatycznie oznaczone do wycięcia: {n} (wcześniejsze podejścia i zająknięcia)")


def auto_wytnij_klipy(folder, z=None):
    """Gdy wszystkie klipy mają transkrypcję: klip, który jest wcześniejszym podejściem do późniejszego
    nagrania, cały → „Wytnij” (autociecie.powtorzone_klipy, 4.11 FOCUS). Ostatni take = nagrany najpóźniej,
    czyli wyższy numer pliku, niezależnie od kolejności klipów w filmie. Klipy z zaznaczeniami Mikołaja
    zostają nietknięte."""
    def f(p):
        if not p["klipy"] or any(k.get("stan") != "gotowe" for k in p["klipy"]):
            return []
        zaznaczone = {sg.get("klip") for sg in p["segmenty"] if not sg.get("auto")}
        juz = set(p.get("auto_klipy", []))   # raz oznaczony klip: gdy Mikołaj zdejmie „Wytnij”, nie wraca
        kolejne = sorted(p["klipy"], key=lambda k: [int(c) if c.isdigit() else c.lower()
                                                     for c in re.split(r"(\d+)", k["plik"])])
        slowa = {k["id"]: slowa_klipu(folder, k) for k in kolejne}
        d = p.get("domyslne", {})
        nowe = []
        for kid in autociecie.powtorzone_klipy([(k["id"], slowa[k["id"]]) for k in kolejne]):
            sl = slowa[kid]
            if kid in zaznaczone or not sl or kid in juz:
                continue
            p.setdefault("auto_klipy", []).append(kid)
            p["segmenty"] = [sg for sg in p["segmenty"] if sg.get("klip") != kid]   # zamiast cięć w środku klipu
            p["segmenty"].append({"id": f"autoklip{kid}", "klip": kid, "w0": 0, "w1": len(sl) - 1, "typ": "wytnij",
                                  "auto": True, "notatka": "wcześniejsze podejście, ostatni take jest w późniejszym klipie",
                                  "preset": None, "grafiki": d.get("grafiki", "moje_i_szukaj"), "png": d.get("png", "png"),
                                  "referencje": [], "media": [], "od": sl[0]["s"], "do": sl[-1]["e"],
                                  "tekst": " ".join(w["t"] for w in sl)})
            nowe.append(next(k["plik"] for k in kolejne if k["id"] == kid))
        return nowe
    nowe = zmien(folder, f)
    if z and nowe:
        z.pisz(f"✂ całe klipy oznaczone do wycięcia (wcześniejsze podejścia): {', '.join(nowe)}")
    return nowe


def pliki_klipow(folder):
    """Nagrania leżące bezpośrednio w folderze, bez kopii roboczych aplikacji."""
    if not os.path.isdir(folder):
        return []
    return [f for f in sorted(os.listdir(folder))
            if os.path.splitext(f)[1].lower() in WIDEO | AUDIO and not f.startswith(".")
            and "_9x16" not in f and "podglad" not in f.lower()]


def dodaj_klip(folder, sciezka_wzgl):
    if os.path.splitext(sciezka_wzgl)[1].lower() in OBRAZY:
        return None   # obraz nie jest nagraniem (patrz upload: idzie do materiałów)

    def f(p):
        if any(k["plik"] == sciezka_wzgl for k in p["klipy"]):
            return None
        return dopisz(p["klipy"], "k", {"plik": sciezka_wzgl, "stan": "czeka"})
    kid = zmien(folder, f)
    if kid:
        przygotuj_klip(folder, kid)
    return kid


# ---- inspiracje z linków ---------------------------------------------------

def arkusz_klatek(z, wideo, cel):
    dl = ffprobe_dlugosc(wideo) or 10
    proces(z, ["ffmpeg", "-y", "-loglevel", "error", "-i", wideo, "-vf",
               f"fps=9/{dl:.3f},scale=360:-2,tile=3x3:padding=6:color=white",
               "-frames:v", "1", "-q:v", "3", cel])


def pobierz_og_image(z, url, katalog, rdzen):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh) AppleWebKit/605 Safari/605"})
    strona = urllib.request.urlopen(req, timeout=20).read(3_000_000).decode("utf-8", "ignore")
    m = (re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', strona)
         or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image', strona))
    if not m:
        raise RuntimeError("strona nie podaje obrazka (og:image), wrzuć zrzut ekranu")
    adres = html.unescape(m.group(1))
    ext = os.path.splitext(urllib.parse.urlparse(adres).path)[1].lower()
    cel = os.path.join(katalog, rdzen + (ext if ext in OBRAZY else ".jpg"))
    req = urllib.request.Request(adres, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r, open(cel, "wb") as f:
        shutil.copyfileobj(r, f)
    z.pisz(f"  obrazek ze strony → {os.path.basename(cel)}")
    return cel


def pobierz_link(z, url, katalog, rdzen):
    """Wideo (TikTok, YouTube, Instagram, Pinterest…) → plik + arkusz 3×3 klatek;
    gdy to nie wideo albo yt-dlp nie daje rady → obrazek og:image ze strony."""
    os.makedirs(katalog, exist_ok=True)
    plik = None
    if shutil.which("yt-dlp"):
        try:
            # ciasteczka z przeglądarki Mikołaja tylko, gdy sam je włączył (ustawienia.json: "ciasteczka_ytdlp":
            # "chrome"); Reddit, Instagram i X bez zalogowania odmawiają pobrania (6.11)
            ciastka = ustawienia().get("ciasteczka_ytdlp")
            proces(z, ["yt-dlp", "--no-playlist", "--max-filesize", "300M",
                       *(["--cookies-from-browser", ciastka] if ciastka else []),
                       "-f", "bv*[height<=1080]+ba/b[height<=1080]/bv*+ba/b",
                       "-o", os.path.join(katalog, rdzen + ".%(ext)s"), url])
            pliki = [f for f in os.listdir(katalog) if f.startswith(rdzen + ".") and not f.endswith(".part")]
            plik = os.path.join(katalog, pliki[0]) if pliki else None
        except RuntimeError as e:
            z.pisz(f"  yt-dlp: {e}, próbuję obrazek ze strony")
    if plik and os.path.splitext(plik)[1].lower() in OBRAZY:
        return plik, None
    if plik:
        klatki = os.path.join(katalog, rdzen + "_klatki.jpg")
        arkusz_klatek(z, plik, klatki)
        return plik, klatki
    if serwis_wideo(url):
        raise RuntimeError("serwis nie dał pobrać wideo (często wymaga zalogowania)")
    return pobierz_og_image(z, url, katalog, rdzen), None


SERWISY_WIDEO = ("reddit.com", "redd.it", "youtube.com", "youtu.be", "tiktok.com", "instagram.com", "x.com",
                 "twitter.com", "vimeo.com", "facebook.com", "fb.watch", "streamable.com", "twitch.tv")


def serwis_wideo(url):
    host = urllib.parse.urlparse(url).netloc.lower()
    return any(host == d or host.endswith("." + d) for d in SERWISY_WIDEO)


def linki_z_opisu(z, folder, p, uwagi=""):
    """6.11 (HAIKU/OPUS/FABLE): Mikołaj dał w opisie link do filmu z Reddita, Claude w tle nie umiał go pobrać
    (403) i po 20 minutach oddał montaż z pustymi kartami zamiast gry. Linki z opisu, notatki i uwag pobieram
    PRZED Claude'em do MATERIAŁY/z_linku (z arkuszem klatek). Gdy wideo z serwisu się nie pobierze, a Mikołaj
    nie wrzucił pliku sam, montaż w ogóle nie startuje i mówi, co zrobić. Zwraca tekst do polecenia."""
    tekst = " ".join([p.get("opis_montazu") or "", p.get("notatka") or "", uwagi or ""])
    adresy = list(dict.fromkeys(re.findall(r"https?://[^\s<>\"')\]]+", tekst)))
    if not adresy:
        return ""
    katalog = os.path.join(folder, "MATERIAŁY", "z_linku")
    pamiec_sc = os.path.join(folder, ".montaz", "linki.json")
    pamiec = czytaj_json(pamiec_sc, {})
    linie, braki = [], []
    for url in adresy:
        stare = pamiec.get(url) or {}
        if stare.get("plik") and os.path.exists(stare["plik"]):
            wynik = stare
        else:
            z.pisz(f"— pobieram link z opisu: {url}")
            try:
                plik, klatki = pobierz_link(z, url, katalog, "link_" + hashlib.md5(url.encode()).hexdigest()[:8])
                wynik = {"plik": plik, "klatki": klatki}
            except Exception as e:
                wynik = {"blad": str(e)[:300]}
            pamiec[url] = wynik
            zapisz_json(pamiec_sc, pamiec)
        if wynik.get("plik"):
            dl = ffprobe_dlugosc(wynik["plik"]) if rodzaj_pliku(wynik["plik"]) == "wideo" else None
            linie.append(f"- {url} → {wynik['plik']}" + (f" (wideo {dl:.1f} s, klatki: {wynik['klatki']})" if dl else ""))
        elif serwis_wideo(url):
            braki.append(url)
    if braki:
        # plik wrzucony ręcznie do folderu projektu (nie klip z mową) = zastępstwo za link
        klipy = {os.path.realpath(os.path.join(folder, k["plik"])) for k in p["klipy"]}
        reczne = [os.path.join(k, n) for k, d, pl in os.walk(folder) for n in pl
                  if rodzaj_pliku(n) == "wideo" and os.path.realpath(os.path.join(k, n)) not in klipy
                  and not any(x in k for x in (".montaz", "MONTAZ_HF", "z_linku"))]
        if not reczne:
            raise RuntimeError(
                "Nie mogę pobrać wideo z linku w opisie: " + ", ".join(braki) + ". Serwis nie wpuszcza programu bez "
                "zalogowania. Pobierz ten film sam (np. w przeglądarce) i wrzuć plik do folderu projektu, potem kliknij "
                "Montuj jeszcze raz. Bez tego Claude wstawiłby puste karty zamiast filmu.")
        linie += [f"- {u} → nie dało się pobrać; Mikołaj wrzucił sam: {', '.join(reczne)}" for u in braki]
    return ("\n\nWIDEO I STRONY Z LINKÓW W OPISIE (pobrane przez aplikację, obowiązkowo użyj, gdy opis o nie prosi; "
            "wideo tnij ffmpegiem na kawałki we właściwych momentach, obejrzyj arkusz klatek, żeby wiedzieć, co jest "
            "kiedy):\n" + "\n".join(linie))


# ---- film-wzór (26.11) ------------------------------------------------------
# Mikołaj: „nagrywam dokładnie drugą część (…) chciałbym zmontować taki sam film, ale już nie mam presetów”.
# W projekcie wpisuje plik, link (Dysk Google, YouTube, TikTok…) albo opis („film z piłkarzem Lecha z siłowni”).
# Aplikacja znajduje ten film (komputer, Dysk Google, internet), rozkłada go na klatki, cięcia i tekst, a jeśli
# to był film z Montażysty, daje Claude'owi jego plan i przebitki. Montaż ma odtworzyć format 1:1.
KORZENIE_PROJEKTOW = [PROJEKTY, os.path.join(ANIM, "timeforfootball"), os.path.join(ANIM, "timeformarkting.tv")]
WIDEO_WZORU = (".mp4", ".mov", ".m4v", ".webm", ".mkv")


def katalog_wzoru(folder):
    return os.path.join(folder, ".montaz", "wzor")


def id_dysku(tekst):
    m = re.search(r"drive\.google\.com/(?:file/d/|open\?id=|uc\?(?:[^ ]*&)?id=)([\w-]{20,})", tekst or "")
    return m.group(1) if m else None


def pobierz_z_dysku(z, fid, katalog):
    """Plik z Dysku Google bez logowania: działa, gdy jest udostępniony linkiem („każdy, kto ma link”)."""
    os.makedirs(katalog, exist_ok=True)
    cel = os.path.join(katalog, f"dysk_{fid}.mp4")
    if os.path.exists(cel) and os.path.getsize(cel) > 100_000:
        return cel
    z.pisz(f"— pobieram z Dysku Google ({fid})")
    tmp = cel + ".part"
    r = subprocess.run(["curl", "-sSL", "--fail", "-o", tmp, "-w", "%{content_type}",
                        f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"],
                       capture_output=True, text=True)
    if r.returncode != 0 or "html" in (r.stdout or "") or not os.path.exists(tmp):
        if os.path.exists(tmp):
            os.remove(tmp)
        raise RuntimeError(
            "Ten plik na Dysku Google nie jest udostępniony linkiem, więc aplikacja nie może go pobrać sama. "
            f"Otwórz https://drive.google.com/file/d/{fid}/view, pobierz go (strzałka w prawym górnym rogu) i kliknij "
            "„Znajdź” jeszcze raz: znajdę go w Pobranych. Albo na Dysku daj „Udostępnij → każdy, kto ma link”.")
    os.replace(tmp, cel)
    return cel


def projekt_montazysty(plik):
    """Folder projektu Montażysty, z którego pochodzi ten film (gotowy film, podgląd albo plik w folderze), albo None."""
    real = os.path.realpath(plik)
    d = os.path.dirname(real)
    while d and d != os.path.dirname(d):
        if os.path.exists(os.path.join(d, ".montaz", "projekt.json")) or os.path.exists(os.path.join(d, "MONTAZ_HF", "plan.json")):
            return d
        d = os.path.dirname(d)
    for korzen in KORZENIE_PROJEKTOW:
        for plan in glob.glob(os.path.join(korzen, "*", "MONTAZ_HF", "plan.json")) + \
                glob.glob(os.path.join(korzen, "*", "*", "MONTAZ_HF", "plan.json")):
            wynik = (czytaj_json(plan) or {}).get("wynik")
            if wynik and os.path.realpath(os.path.join(os.path.dirname(plan), wynik)) == real:
                return os.path.dirname(os.path.dirname(plan))
    return None


def analizuj_wzor(z, folder, plik):
    """Wzór rozłożony dla Claude'a: arkusze klatek (2 kl/s, 30 s na arkusz), czasy cięć, tekst ze słowami."""
    kat = katalog_wzoru(folder)
    os.makedirs(kat, exist_ok=True)
    for stary in glob.glob(os.path.join(kat, "arkusz_*.jpg")):
        os.remove(stary)
    dl = ffprobe_dlugosc(plik) or 0
    z.ustaw_postep(55, "klatki wzoru")
    proces(z, ["ffmpeg", "-y", "-loglevel", "error", "-i", plik, "-vf",
               "fps=2,scale=180:-2,tile=10x6:padding=4:color=white",
               "-q:v", "4", os.path.join(kat, "arkusz_%02d.jpg")])
    arkusze = sorted(glob.glob(os.path.join(kat, "arkusz_*.jpg")))
    z.ustaw_postep(70, "cięcia wzoru")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", plik, "-vf", "select='gt(scene,0.3)',showinfo",
                        "-an", "-f", "null", "-"], capture_output=True, text=True)
    ciecia = [round(float(t), 2) for t in re.findall(r"pts_time:([\d.]+)", r.stderr)]
    mowa = os.path.join(kat, "mowa.json")
    z.ustaw_postep(80, "tekst wzoru")
    try:
        proces(z, [sys.executable, os.path.join(SKRYPTY, "mapa_mowy.py"), plik, "--wynik", mowa])
    except RuntimeError as e:
        z.pisz(f"  transkrypcja wzoru nie wyszła ({e}); zostają klatki i cięcia")
        mowa = None
    return {"dlugosc": dl, "arkusze": arkusze, "arkusz_opis": "każdy arkusz = 30 s filmu, 2 klatki na sekundę, "
            "10 w rzędzie, czytaj od lewej do prawej i z góry na dół (klatka n = sekunda n/2 od początku arkusza)",
            "ciecia": ciecia, "mowa": mowa if mowa and os.path.exists(mowa) else None}


def prosba_o_wzor(folder, zapytanie):
    p = wczytaj(folder) or {}
    projekty = []
    for korzen in KORZENIE_PROJEKTOW:
        for pj in sorted(glob.glob(os.path.join(korzen, "*", ".montaz", "projekt.json"))):
            d = czytaj_json(pj) or {}
            f = os.path.dirname(os.path.dirname(pj))
            if os.path.realpath(f) != os.path.realpath(folder):
                projekty.append(f"- {f} | {d.get('nazwa', '')} | {(d.get('notatka') or '')[:120]}")
    return (
        "Mikołaj chce zmontować nowy film DOKŁADNIE w formacie starego filmu (ten sam układ, przejścia, animacje, "
        "napisy, rytm). Twoje zadanie: znajdź ten stary film. Nic nie montuj i nie zmieniaj żadnych plików.\n\n"
        f"Co napisał o filmie-wzorze:\n<<<WZOR>>>\n{zapytanie}\n<<<KONIEC>>>\n\n"
        f"Nowy projekt: {folder} („{p.get('nazwa', '')}”, notatka: {(p.get('notatka') or '')[:300]}).\n\n"
        "Gdzie szukać, w tej kolejności:\n"
        "1. Projekty Montażysty (każdy ma .montaz/projekt.json, tekst nagrań z czasami w .montaz/mapy/*.json, gotowy "
        "film w MONTAZ_HF/plan.json → \"wynik\" albo MONTAZ_HF/out/podglad.mp4):\n" + "\n".join(projekty[:200]) + "\n"
        "2. Komputer: Spotlight, np. `mdfind -onlyin ~ \"kMDItemContentTypeTree == 'public.movie' && kMDItemFSName == "
        "'*lech*'c\"` (różne słowa: klub, nazwisko, temat, po polsku i angielsku). Sprawdź też "
        f"{os.path.dirname(ANIM)}/PROJECTS_TFF, ~/Downloads, ~/Movies, ~/Desktop.\n"
        "3. Dysk Google (narzędzia mcp Google Drive, search_files): np. `mimeType contains 'video/' and (title "
        "contains 'lech' or title contains 'siłownia')`. Nie pobieraj treści przez narzędzie Dysku (pliki mają setki "
        "MB); oddaj id pliku, aplikacja pobierze go sama.\n"
        "4. Internet (WebSearch) tylko gdy Mikołaj o tym pisze albo nic nie ma na komputerze i na Dysku; oddaj adres "
        "filmu (YouTube, TikTok, Instagram).\n\n"
        "Sprawdzaj, nie zgaduj. Kandydata z komputera obejrzyj: `ffmpeg -y -loglevel error -i PLIK -vf "
        "\"fps=1/3,scale=200:-2,tile=6x3\" -frames:v 1 /tmp/kandydat_N.jpg` i Read tego obrazka (czy to ten "
        "człowiek, miejsce, temat). Gdy w opisie jest cytat albo konkretne słowa, szukaj ich w tekście nagrań "
        "(.montaz/mapy) albo przepisz kawałek: `python3 "
        f"{os.path.join(SKRYPTY, 'mapa_mowy.py')} PLIK --wynik /tmp/m.json`. Plik z Dysku możesz sprawdzić, "
        "pobierając go: `curl -sL -o /tmp/k.mp4 \"https://drive.usercontent.google.com/download?id=ID&export=download&confirm=t\"`. "
        "Gotowy, zmontowany film jest lepszy niż surowe nagranie. Kilka części (np. 1, 2, 3) to kilku kandydatów. "
        "Jeśli obok wzoru leży jego scenariusz (dokument w tym samym folderze), przeczytaj go i streść w polu "
        "\"scenariusz\". Pliki robocze (klatki, pobrane kandydaty) zapisuj TYLKO w /tmp, nie w folderze projektu. "
        "Nie wysyłaj powiadomień, aplikacja zrobi to sama.\n\n"
        "Na końcu odpowiedz blokiem, każde pole w osobnej linii (bez JSON-a, bez cudzysłowów wokół wartości):\n"
        "<<<WYNIK>>>\nplik: /pełna/ścieżka.mp4 albo -\ndysk_id: id pliku z Dysku albo -\nurl: adres w internecie albo -\n"
        "pewnosc: 1-10\nopis: krótko po polsku, co to za film i po czym poznałeś, że to ten (jedna linia)\n"
        "scenariusz: streszczenie scenariusza wzoru w jednej linii albo -\n"
        "kandydat: plik=/ścieżka albo dysk_id=ID albo url=adres | krótki opis\n<<<KONIEC>>>\n"
        "Linii „kandydat:” daj do 4 (inne podobne filmy, bez wybranego). Gdy nic nie pasuje: plik, dysk_id i url "
        "to -, a w „opis” napisz, gdzie szukałeś.")


def wzor_gotowy(z, folder, plik, skad, zapytanie, opis="", pewnosc=None, kandydaci=(), url=None, scenariusz=None):
    z.pisz(f"✓ film-wzór: {plik}")
    analiza = analizuj_wzor(z, folder, plik)
    pw = projekt_montazysty(plik)
    if pw and os.path.realpath(pw) == os.path.realpath(folder):
        pw = None
    wz = {"zapytanie": zapytanie, "stan": "gotowe", "plik": plik, "skad": skad, "url": url, "opis": opis,
          "pewnosc": pewnosc, "kandydaci": list(kandydaci)[:4], "projekt": pw, "scenariusz": scenariusz, "czas": time.strftime("%Y-%m-%d %H:%M"),
          **analiza}
    zmien(folder, lambda p: p.update(wzor=wz))
    z.podsumowanie = (f"Film-wzór: {os.path.basename(plik)} ({skad}, {analiza['dlugosc']:.0f} s"
                      + (f", projekt Montażysty „{os.path.basename(pw)}”: Claude dostanie jego plan i przebitki" if pw else "")
                      + ")." + (f"\n{opis}" if opis else ""))


def wynik_szukania(tekst):
    """Blok <<<WYNIK>>> → dict. 26.11: Claude wstawił w "opis" cudzysłów „SIŁOWNIA" (prosty na końcu) i JSON
    się nie wczytał, choć film był znaleziony; wtedy pola wyciągam wprost."""
    # format liniowy („pole: wartość”), od 26.11 wieczór — JSON psuły cudzysłowy w opisach
    if re.search(r"^\s*(plik|dysk_id|url)\s*:", tekst, re.M) and "{" not in tekst.split("\n", 3)[0]:
        w, kand = {}, []
        for linia in tekst.splitlines():
            m = re.match(r"\s*(plik|dysk_id|url|pewnosc|opis|scenariusz|kandydat)\s*:\s*(.*)$", linia)
            if not m:
                continue
            k, v = m.group(1), m.group(2).strip().strip("„”\"'`")
            if k == "kandydat":
                cz, _, op = v.partition("|")
                kk, _, vv = cz.strip().partition("=")
                if kk.strip() in ("plik", "dysk_id", "url") and vv.strip():
                    kand.append({kk.strip(): vv.strip(), "opis": op.strip()})
            else:
                w[k] = None if v in ("-", "null", "brak", "") else v
        try:
            w["pewnosc"] = int(re.sub(r"\D", "", w.get("pewnosc") or "") or 0) or None
        except ValueError:
            w["pewnosc"] = None
        w["kandydaci"] = kand
        return w
    t = tekst[tekst.find("{"):tekst.rfind("}") + 1]
    try:
        return json.loads(t)
    except ValueError:
        pass
    pole = lambda k, src: (re.search(rf'"{k}"\s*:\s*"([^"]+)"', src) or [None, None])[1]
    glowna = t.split('"kandydaci"')[0]
    w = {k: pole(k, glowna) for k in ("plik", "dysk_id", "url")}
    if not any(w.values()):
        return None
    m = re.search(r'"opis"\s*:\s*"(.*?)"\s*,\s*"(?:pewnosc|kandydaci|scenariusz)', glowna + '"kandydaci"', re.S)
    w["opis"] = m.group(1) if m else ""
    w["kandydaci"] = [{k: v} for k, v in re.findall(r'"(plik|dysk_id|url)"\s*:\s*"([^"]+)"',
                                                       t.split('"kandydaci"', 1)[1] if '"kandydaci"' in t else "")]
    return w


def szukaj_wzoru(folder, zapytanie, wybor=None):
    """wybor: kandydat kliknięty przez Mikołaja ({plik|dysk_id|url, opis}) — bez szukania."""
    zapytanie = (zapytanie or "").strip()
    if not zapytanie and not wybor:
        raise RuntimeError("Wpisz plik, link albo opis filmu-wzoru")
    if trwa(folder, "wzor"):
        raise RuntimeError("Już szukam filmu-wzoru")
    z = Zadanie(folder, "wzor", "Film-wzór: " + (zapytanie or (wybor or {}).get("opis", ""))[:60])
    zmien(folder, lambda p: p.update(wzor={**(p.get("wzor") or {}), "zapytanie": zapytanie, "stan": "szukam"}))

    def z_wyniku(w, opis="", pewnosc=None, kandydaci=()):
        kat = katalog_wzoru(folder)
        sc = w.get("scenariusz") or None
        if w.get("plik") and os.path.exists(os.path.expanduser(w["plik"])):
            return wzor_gotowy(z, folder, os.path.expanduser(w["plik"]), "komputer", zapytanie, opis, pewnosc, kandydaci,
                               scenariusz=sc)
        if w.get("dysk_id"):
            return wzor_gotowy(z, folder, pobierz_z_dysku(z, w["dysk_id"], kat), "Dysk Google", zapytanie, opis,
                               pewnosc, kandydaci, f"https://drive.google.com/file/d/{w['dysk_id']}/view", sc)
        if w.get("url"):
            fid = id_dysku(w["url"])
            if fid:
                return z_wyniku({"dysk_id": fid, "scenariusz": sc}, opis, pewnosc, kandydaci)
            plik, _ = pobierz_link(z, w["url"], kat, "link_" + hashlib.md5(w["url"].encode()).hexdigest()[:8])
            if rodzaj_pliku(plik) != "wideo":
                raise RuntimeError("Pod tym linkiem nie ma filmu, który da się pobrać. Pobierz go sam i wpisz ścieżkę.")
            return wzor_gotowy(z, folder, plik, "internet", zapytanie, opis, pewnosc, kandydaci, w["url"], sc)
        return False

    def praca(z):
        try:
            if wybor:
                if z_wyniku(wybor, wybor.get("opis", "")) is False:
                    raise RuntimeError("Tego kandydata nie da się otworzyć")
                return
            sciezka = os.path.expanduser(zapytanie.strip().strip("'\""))
            if os.path.isfile(sciezka):
                return wzor_gotowy(z, folder, sciezka, "komputer", zapytanie)
            adres = re.search(r"https?://\S+", zapytanie)
            if adres:
                return z_wyniku({"url": adres.group(0).rstrip(").,")})
            z.ustaw_postep(5, "szukam filmu")
            claude_w_tle(z, prosba_o_wzor(folder, zapytanie), cwd=folder,
                         katalogi=(os.path.expanduser("~"),),
                         uprawnienia=["Read", "Glob", "Grep", "WebSearch", "mcp__claude_ai_Google_Drive",
                                      "Bash(mdfind:*)", "Bash(ls:*)", "Bash(find:*)", "Bash(ffmpeg:*)",
                                      "Bash(ffprobe:*)", "Bash(python3:*)", "Bash(curl:*)"],
                         effort="medium", poziom="srednie")
            w = wynik_szukania(wytnij_blok(odpowiedz_claude(z, "WYNIK"), "WYNIK") or "")
            if w is None:
                raise RuntimeError("Claude nie oddał wyniku szukania. Spróbuj dopisać więcej szczegółów albo wklej ścieżkę.")
            if z_wyniku(w, w.get("opis", ""), w.get("pewnosc"), w.get("kandydaci") or []) is False:
                zmien(folder, lambda p: p.update(wzor={"zapytanie": zapytanie, "stan": "nie_znaleziono",
                                                      "opis": w.get("opis", ""), "kandydaci": (w.get("kandydaci") or [])[:4]}))
                z.podsumowanie = "Nie znalazłem filmu-wzoru. " + w.get("opis", "")
        except Exception as e:
            zmien(folder, lambda p: p.update(wzor={**(p.get("wzor") or {}), "zapytanie": zapytanie, "stan": "blad",
                                                  "blad": str(e)[:500]}))
            raise
    return uruchom_zadanie(z, praca)


def wzor_do_polecenia(folder, p):
    """Tekst do polecenia montażu i dodatkowe katalogi (--add-dir) dla filmu-wzoru."""
    wz = p.get("wzor") or {}
    if wz.get("stan") != "gotowe" or not wz.get("plik"):
        return "", []
    katalogi = [katalog_wzoru(folder)]
    linie = [f"- plik wzoru: {wz['plik']} ({wz.get('dlugosc') or 0:.1f} s; skąd: {wz.get('skad')}; {wz.get('opis') or ''})",
             f"- arkusze klatek ({wz.get('arkusz_opis')}): " + ", ".join(wz.get("arkusze") or []),
             f"- cięcia (zmiany obrazu, sekundy): {wz.get('ciecia')}"]
    if wz.get("mowa"):
        linie.append(f"- tekst wzoru ze słowami i czasami: {wz['mowa']}")
    if wz.get("scenariusz"):
        linie.append(f"- scenariusz wzoru (streszczenie): {wz['scenariusz']}")
    if wz.get("projekt"):
        katalogi.append(wz["projekt"])
        hf = os.path.join(wz["projekt"], "MONTAZ_HF")
        linie.append(f"- TO FILM Z MONTAŻYSTY: projekt {wz['projekt']}. Read {hf}/plan.json, każdą przebitkę z "
                     f"{hf}/przebitki/ i raport {wz['projekt']}/.montaz/raport.md. Kopiuj jego rozwiązania: te same "
                     "typy i pliki przebitek (skopiuj HTML i podmień treść, zdjęcia, teksty, czasy), ten sam styl "
                     "napisów, układ, efekty, dźwięki, animację końcową. Zmieniasz treść, nie formę.")
    elif os.path.dirname(os.path.realpath(wz["plik"])) not in [os.path.realpath(k) for k in katalogi]:
        katalogi.append(os.path.dirname(wz["plik"]))
    return ("\n\nFILM-WZÓR (Mikołaj: „taki sam film 1:1, tylko z nową treścią”). Ten film zmontuj W TYM SAMYM FORMACIE "
            "co wzór: ten sam układ ekranu, rodzaj i miejsce grafik, przejścia, animacje, styl i miejsce napisów, "
            "rytm cięć, długość ujęć, początek i koniec. Zanim zaczniesz: Read WSZYSTKICH arkuszy klatek i tekstu wzoru, "
            "wypisz w raporcie „Wzór → ten film”: każdą część wzoru (czas, co jest na ekranie) i jej odpowiednik w nowym "
            "nagraniu. Gdy wzór i opis montażu się różnią, wygrywa opis montażu (konkretna prośba Mikołaja).\n"
            + "\n".join(linie)), katalogi


# ---- materiały z folderu ---------------------------------------------------
# Mikołaj nie musi wrzucać plików do aplikacji: zdjęcia, wideo i dźwięki leżące
# w folderze projektu (i folder wyżej, np. RONALDO 1000 nad RONALDO 100) idą do
# zlecenia ze spisem i podglądami, a Claude dobiera je do fragmentów według notatek.

DO_KONWERSJI = {".jxl", ".heic", ".heif", ".avif", ".tif", ".tiff", ".bmp"}   # Chrome / Read ich nie czytają
POMIJANE = {".montaz", "MONTAZ_HF", "node_modules", "pobrane", "INSTRUCTIONS", "APLIKACJA DO MONTAŻU"}


def foldery_materialow(folder, p):
    """Folder projektu, folder nad nim (gdy to wciąż coś w ANIMATIONS) i foldery dodane ręcznie."""
    wynik = [folder]
    rodzic = os.path.dirname(folder)
    if os.path.realpath(rodzic).startswith(os.path.realpath(ANIM) + os.sep):
        wynik.append(rodzic)
    for f in p.get("foldery_materialow") or []:
        if os.path.isdir(f) and f not in wynik:
            wynik.append(f)
    return wynik


def rodzaj_pliku(nazwa):
    ext = os.path.splitext(nazwa)[1].lower()
    return ("zdjecie" if ext in OBRAZY | DO_KONWERSJI else
            "wideo" if ext in WIDEO else "audio" if ext in AUDIO else None)


def pliki_materialow(folder, p, limit=300):
    """Zdjęcia, wideo i dźwięki z folderów materiałów, bez klipów z mową, gotowych filmów,
    biblioteki mediów (ta ma własne pole) i innych projektów (folder z .montaz). Do 3 poziomów w głąb."""
    klipy = {os.path.realpath(os.path.join(folder, k["plik"])) for k in p["klipy"]}
    kopie_klipow = {(os.path.basename(sc), os.path.getsize(sc)) for sc in klipy if os.path.exists(sc)}
    widziane = {os.path.realpath(os.path.join(folder, m["plik"])) for m in p["media"]}
    wynik = []
    for korzen in foldery_materialow(folder, p):
        for kat, podkat, pliki in os.walk(korzen):
            glebokosc = 0 if kat == korzen else os.path.relpath(kat, korzen).count(os.sep) + 1
            podkat[:] = sorted(d for d in podkat if glebokosc < 3 and not d.startswith(".") and d not in POMIJANE
                               and not os.path.exists(os.path.join(kat, d, ".montaz")))
            for n in sorted(pliki):
                sc = os.path.join(kat, n)
                rodzaj, prawdziwa = rodzaj_pliku(n), os.path.realpath(sc)
                if n.startswith(".") or not rodzaj or prawdziwa in widziane or prawdziwa in klipy:
                    continue
                if n.lower().startswith("miniaturka"):
                    continue   # miniaturka filmu to nie materiał (1.11: Claude pociął ją na „zdjęcia” Nowaka)
                rozmiar = os.path.getsize(sc)
                if (n, rozmiar) in kopie_klipow or n.endswith("_9x16.mp4"):
                    continue   # oryginał klipu z mową albo gotowy film
                widziane.add(prawdziwa)
                wynik.append({"plik": sc, "nazwa": os.path.relpath(sc, os.path.dirname(korzen)),
                              "rodzaj": rodzaj, "rozmiar": rozmiar, "zmieniono": os.path.getmtime(sc)})
                if len(wynik) >= limit:
                    return wynik
    return wynik


def _obrazek(wej, wyj, format_, bok=None):
    """sips (macOS) czyta też JPEG XL i HEIC; ffmpeg jako zapas."""
    polecenie = ["sips", "-s", "format", format_] + (["-Z", str(bok)] if bok else []) + [wej, "--out", wyj]
    if subprocess.run(polecenie, capture_output=True).returncode != 0 or not os.path.exists(wyj):
        skala = ["-vf", f"scale='min({bok},iw)':-2"] if bok else []
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wej, *skala, "-frames:v", "1", wyj],
                       capture_output=True)
    return wyj if os.path.exists(wyj) else None


def szczegoly_materialu(folder, m):
    """Wymiary, długość i podgląd (miniatura zdjęcia albo arkusz 9 klatek wideo), a dla formatów,
    których nie czyta przeglądarka ani Claude (JPEG XL, HEIC…), pełna kopia PNG do użycia.
    Pliki w .montaz/materialy; liczone raz na wersję pliku."""
    kat = os.path.join(folder, ".montaz", "materialy")
    klucz = hashlib.sha1(f"{m['plik']}|{m['rozmiar']}|{m['zmieniono']}".encode()).hexdigest()[:12]
    sciezka = os.path.join(kat, klucz + ".json")
    zapis = czytaj_json(sciezka)
    if zapis is not None:
        return zapis
    os.makedirs(kat, exist_ok=True)
    zapis = {}
    if m["rodzaj"] == "zdjecie":
        if os.path.splitext(m["plik"])[1].lower() in DO_KONWERSJI:
            zapis["uzyj"] = _obrazek(m["plik"], os.path.join(kat, klucz + ".png"), "png")
        zapis["podglad"] = _obrazek(zapis.get("uzyj") or m["plik"], os.path.join(kat, klucz + "_podglad.jpg"), "jpeg", 768)
        r = subprocess.run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", zapis.get("uzyj") or m["plik"]],
                           capture_output=True, text=True)
        wym = dict(re.findall(r"pixel(Width|Height): (\d+)", r.stdout))
        if len(wym) == 2:
            zapis["wymiary"] = f"{wym['Width']}×{wym['Height']}"
    else:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height:format=duration", "-of", "json", m["plik"]],
                           capture_output=True, text=True)
        info = json.loads(r.stdout or "{}")
        dl = float(info.get("format", {}).get("duration") or 0)
        zapis["dlugosc"] = round(dl, 2) if dl else None
        st = (info.get("streams") or [{}])[0]
        if m["rodzaj"] == "wideo" and st.get("width"):
            zapis["wymiary"] = f"{st['width']}×{st['height']}"
            # 9 klatek z równych odstępów; czasy podajemy, żeby Claude wiedział, gdzie co jest
            czasy = [round(dl * (i + 0.5) / 9, 2) for i in range(9)]
            wej, filtr = [], []
            for i, t in enumerate(czasy):
                wej += ["-ss", f"{t:.2f}", "-i", m["plik"]]
                filtr.append(f"[{i}:v:0]trim=end_frame=1,setpts=PTS-STARTPTS,scale=360:-2,setsar=1[k{i}]")
            filtr.append("".join(f"[k{i}]" for i in range(9)) + "concat=n=9:v=1:a=0,tile=3x3:padding=6:color=white")
            cel = os.path.join(kat, klucz + "_klatki.jpg")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *wej, "-filter_complex", ";".join(filtr),
                            "-frames:v", "1", "-q:v", "3", cel], capture_output=True)
            if os.path.exists(cel):
                zapis["podglad"], zapis["klatki_czasy"] = cel, czasy
    zapisz_json(sciezka, zapis)
    return zapis


def materialy_projektu(folder, p=None):
    p = p or wczytaj(folder)
    with blokady["materialy:" + folder]:
        pliki = [{**m, **szczegoly_materialu(folder, m)} for m in pliki_materialow(folder, p)]
    # miejsce kopii w MONTAZ_HF/assets/materialy: prosta nazwa (bez emoji i apostrofów w HTML-u)
    zajete = set()
    for m in pliki:
        rdzen, ext = os.path.splitext(os.path.basename(m.get("uzyj") or m["plik"]))
        nazwa = slug(os.path.splitext(os.path.basename(m["plik"]))[0])[:60] + ext.lower()
        if nazwa in zajete:
            nazwa = f"{os.path.splitext(nazwa)[0]}-{len(zajete)}{ext.lower()}"
        zajete.add(nazwa)
        m["kopia"] = os.path.join(folder, "MONTAZ_HF", "assets", "materialy", nazwa)
    return {"foldery": foldery_materialow(folder, p), "pliki": pliki}


def skopiuj_materialy(z, materialy):
    """Kopie materiałów w projekcie, bo Claude w tle nie może kopiować spoza niego (filtr ścieżek
    odrzuca cp). Klon APFS (cp -c) nie zajmuje miejsca na dysku, a zmiana kopii nie rusza oryginału.
    Bez klonu (inny dysk) kopiujemy tylko małe pliki: na dysku jest mało miejsca."""
    for m in materialy["pliki"]:
        zrodlo, cel = m.get("uzyj") or m["plik"], m["kopia"]
        if os.path.exists(cel) and os.path.getsize(cel) == os.path.getsize(zrodlo) \
                and int(os.path.getmtime(cel)) == int(os.path.getmtime(zrodlo)):
            continue
        os.makedirs(os.path.dirname(cel), exist_ok=True)
        if os.path.exists(cel):
            os.remove(cel)
        if subprocess.run(["cp", "-c", "-p", zrodlo, cel], capture_output=True).returncode != 0:
            if os.path.getsize(zrodlo) > 200_000_000:
                z.pisz(f"  ⚠ {m['nazwa']}: za duży na zwykłą kopię, Claude użyje oryginału")
                m.pop("kopia")
                continue
            shutil.copy2(zrodlo, cel)
    z.pisz(f"Materiały z folderu: {len(materialy['pliki'])} plików w MONTAZ_HF/assets/materialy")


def plik_presetu(slug_):
    return os.path.join(PRESETY, bezpieczna_nazwa(slug_), "preset.json")


def zmien_preset(slug_, funkcja):
    with blokady["preset:" + slug_]:
        pr = czytaj_json(plik_presetu(slug_))
        if pr is None:
            raise FileNotFoundError(f"nie ma stylu {slug_}")
        wynik = funkcja(pr)
        zapisz_json(plik_presetu(slug_), pr)
        return wynik


def dodaj_link(folder, url, preset=None):
    """Link do inspiracji dla projektu albo dla presetu stylu."""
    pola = {"rodzaj": "link", "url": url, "stan": "pobieranie"}
    if preset:
        katalog = os.path.dirname(plik_presetu(preset))
        rid = zmien_preset(preset, lambda pr: dopisz(pr["referencje"], "r", pola))
    else:
        katalog = os.path.join(folder, ".montaz", "referencje")
        rid = zmien(folder, lambda p: dopisz(p["referencje"], "r", pola))

    def ustaw(**zmiany):
        def f(d):
            for r in d["referencje"]:
                if r["id"] == rid:
                    r.update(zmiany)
        zmien_preset(preset, f) if preset else zmien(folder, f)

    def praca(z):
        try:
            plik, klatki = pobierz_link(z, url, katalog, f"link_{rid}")
        except Exception as e:
            ustaw(stan="blad", blad=str(e)[:300])
            raise
        ustaw(stan="gotowe", plik=plik, klatki=klatki, podglad=klatki or plik)
    uruchom_zadanie(Zadanie(folder or "", "link", f"Inspiracja: {url[:60]}", rid), praca)
    return rid


# ---- Claude ---------------------------------------------------------------

DOMYSLNY_STYL = "apple"   # 8.11: Mikołaj 5.11 „od tej pory wszystko w stylu Apple” (było paper-png); w menu „Apple (domyślny)”


def lista_presetow():
    wynik = []
    if os.path.isdir(PRESETY):
        for d in sorted(os.listdir(PRESETY)):
            pr = czytaj_json(os.path.join(PRESETY, d, "preset.json"))
            if pr:
                pr["slug"] = d
                wynik.append(pr)
    return wynik


def zlecenie(folder, tryb, uwagi):
    """Samowystarczalny opis montażu dla Claude'a, ze ścieżkami bezwzględnymi."""
    p = wczytaj(folder)
    refs = {r["id"]: r for r in p["referencje"]}
    media = {m["id"]: m for m in p["media"]}
    presety = {pr["slug"]: pr for pr in lista_presetow()}
    kolejnosc = [k["id"] for k in p["klipy"]]
    materialy = materialy_projektu(folder, p)

    def inspiracja(r):
        return {k: v for k, v in r.items() if k in ("rodzaj", "url", "plik", "klatki", "stan", "blad")}

    klipy = [{"id": k["id"], "kolejnosc": n + 1, "zrodlo": os.path.join(folder, k["plik"]),
              "mapa": os.path.join(folder, k["mapa"]) if k.get("mapa") else None,
              "dlugosc": k.get("dlugosc"), "przesuniecie": n * 1000}
             for n, k in enumerate(p["klipy"])]

    # cały film po kolei: ciągłe kawałki tekstu o tym samym segmencie (None = niezaznaczone)
    segs = {s["id"]: s for s in p["segmenty"]}
    przebieg = []
    for k in p["klipy"]:
        slowa = slowa_klipu(folder, k)
        przypisanie = [None] * len(slowa)
        for s in p["segmenty"]:
            if s["klip"] == k["id"]:
                for i in range(s["w0"], min(s["w1"], len(slowa) - 1) + 1):
                    przypisanie[i] = s["id"]
        i = 0
        while i < len(slowa):
            j = i
            while j + 1 < len(slowa) and przypisanie[j + 1] == przypisanie[i]:
                j += 1
            sid = przypisanie[i]
            przebieg.append({"klip": k["id"], "od": slowa[i]["s"], "do": slowa[j]["e"],
                             "typ": segs[sid]["typ"] if sid else "ja", "segment": sid,
                             **({"scena": segs[sid]["scena"]} if sid and segs[sid].get("scena") else {}),
                             "tekst": " ".join(w["t"] for w in slowa[i:j + 1])})
            i = j + 1

    segmenty = []
    for s in sorted(p["segmenty"], key=lambda s: (kolejnosc.index(s["klip"]) if s["klip"] in kolejnosc else 99, s["od"])):
        # Division i B-roll bez wybranego stylu dostają styl domyślny (od 8.11 Apple, wcześniej Paper PNG)
        pr = presety.get(s.get("preset") or (DOMYSLNY_STYL if s["typ"] in ("division", "broll") else ""))
        segmenty.append({
            "id": s["id"], "klip": s["klip"], "od": s["od"], "do": s["do"], "typ": s["typ"],
            **({"scena": s["scena"]} if s.get("scena") else {}),
            "tekst": s.get("tekst", ""), "notatka": s.get("notatka", ""),
            "grafiki": s.get("grafiki", "moje_i_szukaj"), "png": s.get("png", "png"),
            "preset": ({"nazwa": pr["nazwa"], "opis": pr.get("opis", ""),
                        # styl-układ ekranu (presety/karta-z-glowa: "karta") robi sam generator z planu
                        **({"uklad": pr["uklad"]} if pr.get("uklad") else {}),
                        # styl Apple: zasady, biblioteka ruchu i przykłady (presety/apple)
                        **{k: pr[k] for k in ("zasady", "biblioteka", "przyklady") if pr.get(k)},
                        # gotowa animacja stylu (presety/<slug>/szablon.html): Claude tylko ją wypełnia
                        "szablon": (lambda sc: sc if os.path.exists(sc) else None)(
                            os.path.join(PRESETY, pr["slug"], "szablon.html")),
                        "inspiracje": [inspiracja(r) for r in pr["referencje"]]} if pr else None),
            "inspiracje": [inspiracja(refs[r]) for r in s.get("referencje", []) if r in refs],
            "media": [os.path.join(folder, media[m]["plik"]) for m in s.get("media", []) if m in media],
        })
    # kilka linii zaznaczonych naraz = jedna scena (jedna przebitka przez cięcia i granice klipów)
    przes = {k["id"]: k["przesuniecie"] for k in klipy}
    sceny = {}
    for s in segmenty:
        if s.get("scena") and s["klip"] in przes:
            sceny.setdefault(s["scena"], []).append(s)
    sceny = [{"scena": sc, "typ": cz[0]["typ"], "segmenty": [c["id"] for c in cz],
              "od_planu": round(przes[cz[0]["klip"]] + cz[0]["od"], 3),
              "do_planu": round(przes[cz[-1]["klip"]] + cz[-1]["do"], 3),
              "tekst": " … ".join(c["tekst"] for c in cz)}
             for sc, cz in sceny.items() if len(cz) > 1 and cz[0]["typ"] != "wytnij"]
    # co się zmieniło od ostatniej tury Claude'a: w poprawkach Claude sam porównywał zlecenia
    # i przeoczył zmianę stylu animacji (patrzył tylko na notatki)
    zmiany = []
    if p.get("zastosowane"):
        pola = ("typ", "preset", "grafiki", "png", "notatka", "referencje", "media", "scena")
        klucz = lambda s: (s["klip"], s["w0"], s["w1"])
        stare = {klucz(s): s for s in p["zastosowane"]["segmenty"]}
        for s in p["segmenty"]:
            st_ = stare.pop(klucz(s), None)
            co = ["nowy fragment"] if st_ is None else [f"{k}: {st_.get(k)!r} → {s.get(k)!r}" for k in pola
                                                         if (st_.get(k) or None) != (s.get(k) or None)]
            if co:
                zmiany.append({"segment": s["id"], "tekst": s.get("tekst", "")[:80], "co": co})
        zmiany += [{"segment": s["id"], "tekst": s.get("tekst", "")[:80], "co": ["fragment usunięty"]}
                   for s in stare.values()]
        # styl mógł zostać „zastosowany” bez odtworzenia wzoru (tak było 31.10), więc sprawdzenie zawsze
        juz = {z_["segment"] for z_ in zmiany}
        zmiany += [{"segment": s["id"], "tekst": s.get("tekst", "")[:80],
                    "co": [f"preset {s['preset']!r}: sprawdź, czy przebitka naprawdę odtwarza wzór (krok 3); "
                           f"jeśli nie, zbuduj ją od nowa"]}
                   for s in p["segmenty"] if s.get("preset") and s["id"] not in juz]
        if (p["zastosowane"].get("napisy") or "tff") != (p.get("napisy") or "tff"):
            zmiany.append({"co": [f"styl napisów → {p.get('napisy')}"]})
        if (p["zastosowane"].get("opis_montazu") or "") != (p.get("opis_montazu") or "").strip() and p.get("opis_montazu"):
            zmiany.append({"co": ["opis montażu (cały film) jest nowy albo zmieniony: wprowadź go w całości"]})
    ostatnia = next((g for g in reversed(p["generacje"]) if g.get("sesja")), None)
    if ostatnia and ostatnia.get("instrukcja") != odcisk_instrukcji():
        zmiany.append({"co": ["INSTRUKCJA_DLA_CLAUDE.md się zmieniła: nowe zasady obowiązują w całym filmie"]})

    return {"tryb": tryb, "uwagi": uwagi, "nazwa": p["nazwa"], "folder": folder,
            "opis_montazu": opis_montazu(folder, p),
            "zmiany_od_ostatniej_tury": zmiany,
            "notatka": p.get("notatka", ""), "format": "9:16, 1080×1920",
            "napisy": {"styl": p.get("napisy") or "tff",
                       **{k: v for k, v in STYLE_NAPISOW[p.get("napisy") or "tff"].items()
                          if k != "wzory"},
                       "wzory": [w for w in STYLE_NAPISOW[p.get("napisy") or "tff"]["wzory"] if os.path.exists(w)]},
            "niezaznaczony_tekst": "ja",
            "biblioteka_mediow": [os.path.join(folder, m["plik"]) for m in p["media"]],
            "materialy_folderu": {
                "foldery": materialy["foldery"],
                "pliki": [{k: m[k] for k in ("plik", "kopia", "nazwa", "rodzaj", "wymiary", "dlugosc", "podglad",
                                             "klatki_czasy") if m.get(k) is not None}
                          for m in materialy["pliki"]]},
            "klipy": klipy, "przebieg": przebieg, "segmenty": segmenty, "sceny": sceny,
            "wyciete_recznie": p.get("wyciete_recznie", [])}


def opis_montazu(folder, p):
    """Jeden opis całego filmu wpisany przez Mikołaja pod podglądem (4.11: zamiast zaznaczać fragment po
    fragmencie, patrzy na tekst filmu i pisze, co ma się dziać). Czasy w opisie są z widoku, który miał
    otwarty: „film” = czas w podglądzie po montażu, „nagranie” = czas w surówce (czas planu)."""
    tekst = (p.get("opis_montazu") or "").strip()
    if not tekst:
        return None
    m = projekt_dla_przegladarki(folder)["montaz"]   # z czasami słów (wczytaj ich nie ma)
    czasy = "film" if p.get("opis_czasy") == "film" and m else "nagranie"
    wynik = {"tekst": tekst, "czasy": czasy}
    if m:   # tekst filmu po montażu z czasami: z niego przeliczasz czas z opisu na czas planu
        linie = {}
        for w in m["slowa"]:
            linie.setdefault(w["n"], []).append(w)
        wynik["film_po_montazu"] = [{"film": f"{czas_mmss(ws[0]['wy'])}–{czas_mmss(ws[-1]['wy'] + ws[-1]['e'] - ws[-1]['s'])}",
                                     "film_od_s": ws[0]["wy"], "plan_od": ws[0]["s"], "plan_do": ws[-1]["e"],
                                     "tekst": " ".join(w["t"] for w in ws)} for _, ws in sorted(linie.items())]
    return wynik


def czas_mmss(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def klucz_z_opencode():
    """Klucz OpenRouter zapisany w OpenCode (~/.local/share/opencode/opencode.db, tabela credential)."""
    baza = os.path.expanduser("~/.local/share/opencode/opencode.db")
    if os.path.exists(baza):
        try:
            con = sqlite3.connect("file:" + urllib.parse.quote(baza) + "?mode=ro", uri=True, timeout=2)
            try:
                wiersz = con.execute("select value from credential where integration_id='openrouter' and active=1").fetchone()
            finally:
                con.close()
            if wiersz:
                d = json.loads(wiersz[0])
                k = (d.get("key") or d.get("apiKey") or "").strip()
                if k:
                    return k
        except Exception:
            pass
    try:
        d = json.load(open(os.path.expanduser("~/.local/share/opencode/auth.json"), encoding="utf-8"))
        k = ((d.get("openrouter") or {}).get("key") or "").strip()
        if k:
            return k
    except Exception:
        pass
    return ""


def klucz_openrouter(zapisz=False):
    """Klucz OpenRouter: zmienna środowiskowa, potem dane/ustawienia.json, potem OpenCode."""
    k = (os.environ.get("OPENROUTER_API_KEY") or "").strip()
    if not k:
        k = (ustawienia().get("openrouter_klucz") or "").strip()
    if not k:
        k = klucz_z_opencode()
        if k and zapisz:
            zapisz_ustawienia({"openrouter_klucz": k})
    return k


def przygotuj_silnik():
    """Przy starcie: domyślny model OpenRouter i import klucza z OpenCode, jeśli nie ma go w ustawieniach."""
    ust = ustawienia()
    zmiany = {}
    if not ust.get("openrouter_model"):
        zmiany["openrouter_model"] = "deepseek/deepseek-v4.1-flash-1214"
    k = (ust.get("openrouter_klucz") or "").strip()
    if not k and not os.environ.get("OPENROUTER_API_KEY"):
        k = klucz_z_opencode()
        if k:
            zmiany["openrouter_klucz"] = k
    if not (ust.get("silnik") or "").strip():
        zmiany["silnik"] = "openrouter" if (k or os.environ.get("OPENROUTER_API_KEY")) else "claude"
    if zmiany:
        zapisz_ustawienia(zmiany)


def tryb_silnika():
    """'openrouter' (DeepSeek itd. przez OpenRouter) albo 'claude' (Claude Code z subskrypcji claude.ai)."""
    t = (ustawienia().get("silnik") or "").strip().lower()
    if t in ("openrouter", "claude"):
        return t
    return "openrouter" if klucz_openrouter() else "claude"


# 23.12, Mikołaj: „przełączaj na tani model, gdy robi trywialne zadania, i zwiększaj do maksymalnie Opusa 5.6,
# gdy jest coś trudniejszego”. Pełne nazwy, bo skrót „opus” w starszym Claude Code oznaczał Opusa 4.8.
MODELE = {"latwe": "claude-haiku-5-5", "srednie": "claude-sonnet-5-6", "trudne": "claude-opus-5-6"}
NAZWY_MODELI = {"claude-haiku-5-5": "Haiku 5.5", "claude-sonnet-5-6": "Sonnet 5.6", "claude-opus-5-6": "Opus 5.6"}
NAZWY_POZIOMOW = {"latwe": "łatwe", "srednie": "średnie", "trudne": "trudne"}
MAKS_KONTEKST_TANIEGO = 150_000   # dłuższej rozmowy tańszy model nie wznawia, tylko zaczyna nową z plików


def model_silnika(poziom="trudne"):
    """Model do zadania o danej trudności. "model": "auto" = dobór z MODELE, inna wartość = zawsze ten model."""
    ust = ustawienia()
    if tryb_silnika() == "openrouter":
        return (ust.get("openrouter_model") or "deepseek/deepseek-v4.1-flash-1214").strip()
    staly = (ust.get("model") or "auto").strip()
    return MODELE[poziom] if staly == "auto" else staly


def opis_modelu(poziom):
    m = model_silnika(poziom)
    return f"— Model: {NAZWY_MODELI.get(m, m)} (zadanie {NAZWY_POZIOMOW[poziom]})"


def dobor_modelu():
    """Czy aplikacja sama dobiera model (subskrypcja i "model": "auto")."""
    return tryb_silnika() == "claude" and (ustawienia().get("model") or "auto").strip() == "auto"


def ocen_poprawki(uwagi, zmienione=0, nowa_instrukcja=False):
    """Trudność poprawek ocenia najtańszy model jednym krótkim pytaniem. Gdy nie odpowie jasno: „trudne”,
    żeby słabszy model nie psuł filmu. Nowe zasady albo dużo zmienionych fragmentów = co najmniej „średnie”."""
    if not dobor_modelu():
        return "trudne"
    pytanie = (
        "Oceń trudność poprawek do zmontowanej rolki wideo. Nie wykonuj ich. Odpowiedz jednym słowem.\n"
        "LATWE: drobna, dokładnie wskazana zmiana (słowo w napisie, kolor, rozmiar, głośność, przesunięcie, "
        "usunięcie elementu, skrócenie ujęcia).\n"
        "SREDNIE: kilka drobnych zmian naraz, wymiana zdjęcia albo nagrania, zmiana tekstu w istniejącej grafice.\n"
        "TRUDNE: nowa animacja albo grafika, zmiana stylu, rytmu lub układu, przebudowa sceny, uwaga ogólna "
        "(„nudne”, „zrób lepiej”), cokolwiek niejasnego.\n"
        f"Fragmenty ze zmienionym oznaczeniem: {zmienione}.\n<<<UWAGI>>>\n{_sam_feedback(uwagi)[:6000]}\n<<<KONIEC>>>")
    env = env_subskrypcji()
    try:
        w = subprocess.run([shutil.which("claude", path=env["PATH"]), "-p", pytanie, "--output-format", "json",
                            "--model", MODELE["latwe"], "--tools", ""],
                           cwd=DANE, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        d = json.loads(w.stdout)
        slowa = set() if d.get("is_error") else set(re.findall(r"LATWE|SREDNIE|TRUDNE", d.get("result") or ""))
    except (OSError, TypeError, ValueError, AttributeError, subprocess.SubprocessError):
        slowa = set()
    if len(slowa) != 1:
        return "trudne"
    poziom = slowa.pop().lower()
    return "srednie" if poziom == "latwe" and (nowa_instrukcja or zmienione > 2) else poziom


def stan_sesji(folder, sesja):
    """(silnik, rozmiar rozmowy w tokenach) ostatniej rozmowy montażu, z logów projektu. (None, 0) = nieznane."""
    katalog = os.path.join(folder, ".montaz", "logi")
    for n in sorted(os.listdir(katalog) if os.path.isdir(katalog) else [], reverse=True):
        if not n.startswith("claude_") or not n.endswith(".jsonl"):
            continue
        model, kontekst, ta = None, 0, False
        with open(os.path.join(katalog, n), encoding="utf-8", errors="replace") as f:
            for l in f:
                if '"init"' not in l and '"usage"' not in l:
                    continue
                try:
                    d = json.loads(l)
                except json.JSONDecodeError:
                    continue
                if d.get("subtype") == "init":
                    ta = ta or d.get("session_id") == sesja
                    model = d.get("model") or model
                elif d.get("type") == "assistant":
                    u = (d.get("message") or {}).get("usage") or {}
                    kontekst = max(kontekst, sum(u.get(k) or 0 for k in (
                        "input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")))
        if ta:
            return ("openrouter" if "/" in (model or "") else "claude"), kontekst
    return None, 0


NOWA_ROZMOWA = ("To nowa rozmowa: nie pamiętasz wcześniejszych tur. Stan filmu jest w plikach projektu "
                "(MONTAZ_HF/plan.json, MONTAZ_HF/przebitki/, .montaz/zlecenie.json, .montaz/raport.md). "
                "Najpierw je przeczytaj i zmieniaj tylko to, o co prosi polecenie.\n\n")


def etykieta_silnika():
    if tryb_silnika() == "openrouter":
        m = model_silnika().split("/")[-1]
        znane = {"deepseek-v4.1-flash-1214": "DeepSeek V4.1 Flash"}
        return f"{znane.get(m, m)} (OpenRouter)"
    return ("Claude (Haiku 5.5, Sonnet 5.6 albo Opus 5.6, zależnie od trudności)" if dobor_modelu()
            else f"Claude ({NAZWY_MODELI.get(model_silnika(), model_silnika())})") + ", Twoja subskrypcja"


def etykieta_asystenta():
    return "DeepSeek" if tryb_silnika() == "openrouter" else "Claude"


def env_subskrypcji():
    """Środowisko dla Claude Code. Domyślnie Claude Code łączy się z OpenRouterem (klucz z ustawień
    albo zaimportowany z OpenCode) i używa modelu z ustawień (np. deepseek/deepseek-v4.1-flash-1214).
    W trybie 'claude' klucze API są usuwane, więc działa logowanie claude.ai (subskrypcja)."""
    env = dict(os.environ)
    for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "ANTHROPIC_MODEL",
              "ANTHROPIC_SMALL_FAST_MODEL", "ANTHROPIC_DEFAULT_HAIKU_MODEL",
              "ANTHROPIC_DEFAULT_SONNET_MODEL", "ANTHROPIC_DEFAULT_OPUS_MODEL"):
        env.pop(k, None)
    env["PATH"] = env.get("PATH", "") + ":/opt/homebrew/bin:/usr/local/bin"
    if tryb_silnika() == "openrouter":
        klucz = klucz_openrouter()
        if klucz:
            model = model_silnika()
            env["ANTHROPIC_BASE_URL"] = "https://openrouter.ai/api"
            env["ANTHROPIC_AUTH_TOKEN"] = klucz
            for k in ("ANTHROPIC_MODEL", "ANTHROPIC_SMALL_FAST_MODEL", "ANTHROPIC_DEFAULT_HAIKU_MODEL",
                      "ANTHROPIC_DEFAULT_SONNET_MODEL", "ANTHROPIC_DEFAULT_OPUS_MODEL"):
                env[k] = model
            env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] = "1"
    return env


def przygotuj_hyperframes(z, folder):
    """Szkielet MONTAZ_HF zakłada aplikacja, nie Claude: init wymaga pustego katalogu
    i nie powinien zależeć od uprawnień Claude'a w tle."""
    if os.path.exists(os.path.join(folder, "MONTAZ_HF")):
        return
    env = {**env_subskrypcji(), "HYPERFRAMES_SKIP_SKILLS": "1"}
    proces(z, HF + ["init", "MONTAZ_HF", "--non-interactive", "--example", "blank",
                    "--resolution", "portrait"], cwd=folder, env=env)


def glosnosc_do_planu(folder, plan):
    """Przełącznik „Wyrównaj głośność klipów” z projektu → "wyrownaj_klipy" w planie (Claude pisze plan od nowa
    i może go zgubić). Zmiana dotyka plan.json, więc następny render tnie segmenty od nowa z nowym wzmocnieniem."""
    p, pl = wczytaj(folder) or {}, czytaj_json(plan)
    if pl is not None and bool(pl.get("wyrownaj_klipy")) != bool(p.get("wyrownaj_glosnosc")):
        pl["wyrownaj_klipy"] = bool(p.get("wyrownaj_glosnosc"))
        zapisz_json(plan, pl)


def odszumianie_do_planu(folder, plan):
    """Przełącznik „Usuń szumy tła” (27.11) z projektu → "odszumianie" w planie (DeepFilterNet przy cięciu)."""
    p, pl = wczytaj(folder) or {}, czytaj_json(plan)
    if pl is not None and bool(pl.get("odszumianie")) != bool(p.get("odszumianie")):
        pl["odszumianie"] = bool(p.get("odszumianie"))
        zapisz_json(plan, pl)


def jasnosc_planu(plan):
    pl = czytaj_json(plan) or {}
    return (pl.get("styl") or {}).get("jasnosc")


def jasnosc_do_planu(folder, plan):
    """Suwak „Jasność klipów” (19.11, Mikołaj: „żebym mógł sam dostosować jasność”) → "jasnosc" w stylu planu,
    czyli mnożnik jak suwak w programie do montażu (krzywa_jasnosci w zbuduj_rolke.py). Wartość z suwaka wygrywa
    z tym, co ustawił Claude; rozjaśnianie gammą (eq=gamma/brightness) wtedy wypada, bo dawało wyblakły obraz."""
    wartosc = (wczytaj(folder) or {}).get("jasnosc")
    pl = czytaj_json(plan)
    if wartosc is None or pl is None:
        return
    styl = pl.setdefault("styl", {})
    zmiana = styl.get("jasnosc") != wartosc
    styl["jasnosc"] = wartosc
    k = styl.get("korekta_obrazu") or ""
    if k.startswith("eq=") and ("gamma" in k or "brightness" in k):
        styl.pop("korekta_obrazu")
        zmiana = True
    if zmiana:
        zapisz_json(plan, pl)


def render_podgladu(z, folder):
    """Po pracy Claude'a: szybki render, jeśli Claude go nie zrobił albo zmienił plan później."""
    hf = os.path.join(folder, "MONTAZ_HF")
    plan, out = os.path.join(hf, "plan.json"), os.path.join(hf, "out", "podglad.mp4")
    if not os.path.exists(plan):
        z.pisz("⚠ Claude nie zapisał planu montażu (MONTAZ_HF/plan.json), więc nie ma czego renderować")
        return
    glosnosc_do_planu(folder, plan)
    odszumianie_do_planu(folder, plan)
    jasnosc_do_planu(folder, plan)
    # polskie znaki w napisach z transkrypcji (6.11): także przy podglądzie bez Claude'a
    n = subprocess.run([sys.executable, os.path.join(APP, "kontrola_napisow.py"), folder, "--napraw"],
                       capture_output=True, text=True)
    if n.stdout.strip():
        z.pisz("— Kontrola napisów: " + n.stdout.strip().splitlines()[0])
    dopelnij_konce(z, folder)
    wytnij_pauzy(z, folder)
    przebitki = os.path.join(hf, "przebitki")
    zrodla = [plan] + ([os.path.join(przebitki, f) for f in os.listdir(przebitki)] if os.path.isdir(przebitki) else [])
    if os.path.exists(out) and os.path.getmtime(out) > max(map(os.path.getmtime, zrodla)):
        return
    z.pisz("— render podglądu (aplikacja) —")
    polecenie = [sys.executable, os.path.join(SKRYPTY, "zbuduj_rolke.py"), plan, "--podglad"]
    wideo = os.path.join(hf, "assets", "wideo")
    pliki = [os.path.join(wideo, f) for f in os.listdir(wideo)] if os.path.isdir(wideo) else []
    if pliki and min(map(os.path.getmtime, pliki)) > os.path.getmtime(plan):
        polecenie.append("--bez-ciecia")
    proces(z, polecenie, cwd=hf, env=env_subskrypcji())
    odsluch_podgladu(z, folder)


def odsluch_podgladu(z, folder):
    """1.12 (Zasady Getafe): „Znajdź jakiś sposób, żebyś po prostu lepiej słuchał”. Po każdym podglądzie
    odsłuch cięć liczbami (ucięte głoski, urwane słowa, przerwy, mowa zjedzona przez odszumianie);
    raport w MONTAZ_HF/out/odsluch.txt, problemy w logu zadania."""
    r = subprocess.run([sys.executable, os.path.join(APP, "odsluch_ciec.py"), folder, "--bez-whispera"],
                       capture_output=True, text=True)
    linie = [l for l in r.stdout.splitlines() if l.startswith(" - ")]
    if r.returncode == 1:
        z.pisz("— ⚠ Odsłuch cięć: " + str(sum(1 for l in r.stdout.split("Do przesłuchania")[0].splitlines()
                                                 if l.startswith(" - "))) + " problemów (MONTAZ_HF/out/odsluch.txt)")
        for l in linie[:8]:
            z.pisz(l)
    elif r.returncode == 0:
        z.pisz("— Odsłuch cięć: bez problemów")


def opis_narzedzia(blok):
    wej = blok.get("input", {})
    for klucz in ("command", "file_path", "pattern", "url", "query", "description"):
        if klucz in wej:
            return f"▸ {blok.get('name')}: {str(wej[klucz]).strip().splitlines()[0][:160]}"
    return f"▸ {blok.get('name')}"


def wersja_strony():
    """Odcisk kodu strony: karta przeglądarki pamięta go z chwili otwarcia."""
    h = hashlib.sha1()
    for n in ("app.js", "index.html"):
        with open(os.path.join(WEB, n), "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:12]


def odcisk_instrukcji():
    with open(os.path.join(APP, "INSTRUKCJA_DLA_CLAUDE.md"), "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()[:12]


# 9.12 (UNITED CZY UNITED): 5 kliknięć „Montuj według opisu” w tej samej sekundzie → 5 montaży naraz.
# Sprawdzenie „czy coś trwa” i zapisanie zadania dzieli kilkaset ms (zlecenie, polecenie), więc każde
# żądanie przechodziło test; 4 padły na „Directory already exists: MONTAZ_HF” (czerwona kropka).
# Blokada: start montażu w danej chwili tylko jeden, drugi widzi już zapisane zadanie.
blokada_generowania = threading.Lock()


def generuj(folder, tryb, uwagi):
    with blokada_generowania:
        return _generuj(folder, tryb, uwagi)


def _generuj(folder, tryb, uwagi):
    if trwa(folder, "claude") or trwa(folder, "render") or trwa(folder, "podglad"):
        raise RuntimeError("Coś już się generuje w tym projekcie")
    claude = shutil.which("claude", path=env_subskrypcji()["PATH"])
    if not claude:
        raise RuntimeError("Nie znalazłem polecenia 'claude' (Claude Code)")
    if tryb_silnika() == "openrouter" and not klucz_openrouter():
        raise RuntimeError("Brak klucza OpenRouter. Dodaj „openrouter_klucz” w dane/ustawienia.json "
                           "albo zaloguj OpenRouter w OpenCode.")
    p = wczytaj(folder)
    if not p["klipy"] or any(k.get("stan") != "gotowe" for k in p["klipy"]):
        raise RuntimeError("Poczekaj, aż wszystkie klipy będą przygotowane (transkrypcja)")
    # 8.11 (BAŃKA AI): 8 nagrań bez głosu (sam szum, −61 dB), a Claude i tak ruszył, nic nie zbudował,
    # a kontrola zdjęć wołała go w kółko. Bez mowy w żadnym klipie montaż nie startuje.
    if not any(slowa_klipu(folder, k) for k in p["klipy"]):
        raise RuntimeError("W nagraniach nie słychać głosu (transkrypcja jest pusta, w ścieżce dźwięku jest sam szum). "
                           "Sprawdź, czy mikrofon był podłączony do aparatu. Jeśli mikrofon nagrywał sam, wrzuć jego "
                           "pliki dźwiękowe do folderu projektu, a potem zacznij montaż jeszcze raz.")
    if tryb == "poprawki" and not p.get("claude_sesja"):
        tryb = "podglad"
    sciezka_zl = os.path.join(folder, ".montaz", "zlecenie.json")
    zl = zlecenie(folder, tryb, uwagi)
    zapisz_json(sciezka_zl, zl)
    # Gotowe szablony stylów wprost w poleceniu: 31.10 Claude w poprawkach polegał na pamięci
    # instrukcji sprzed dodania szablonów i zbudował animacje po swojemu, mimo pola w zleceniu.
    szablony = [s for s in zl["segmenty"] if (s.get("preset") or {}).get("szablon")]
    czesci = {sc["scena"]: sc["segmenty"] for sc in zl["sceny"]}
    szablony = [s for n, s in enumerate(szablony)      # scena = jedna pozycja (jedna przebitka)
                if not s.get("scena") or s["scena"] not in {x.get("scena") for x in szablony[:n]}]
    nazwa_seg = lambda s: (f"scena {s['scena']} (części {', '.join(czesci[s['scena']])}, JEDNA przebitka)"
                           if s.get("scena") in czesci else s["id"])
    nakaz_szablonow = ("\n\nGOTOWE SZABLONY ANIMACJI (obowiązkowe). Te segmenty mają styl z gotową animacją:\n"
        + "\n".join(f"- {nazwa_seg(s)} ({s['typ']}, „{s['tekst'][:50]}”): styl „{s['preset']['nazwa']}”, "
                     f"szablon {s['preset']['szablon']}" for s in szablony)
        + f"\nNajpierw przeczytaj zasady Mikołaja: {os.path.join(APP, 'STYLE ANIMACJI', 'ZASADY.md')} "
          "(m.in. zdjęcia kolorowe i bez znaków wodnych, napisy bez ciemnych pasów, w Instaxie napisy jak wszędzie, ale bez tekstu na tablicy, "
          "na Gazecie napisy niżej: srodek_y_px 1480, w Paper PNG bez lassa i wycinki przycięte przytnij.py). "
          "Styl „Rozmowa” (presety/rozmowa) to NAKŁADKA: mówiący zostaje na pełnym kadrze (segment bez uklad division, "
          "nagranie widoczne pod kartą), karta pod jego brodą od START fragmentu; broda_y i proporcje TYLKO z "
          "presety/rozmowa/pod_twarza.py (czasy klipu), wyjscie=false, gdy karta trwa do cięcia. "
          "WYJĄTEK: styl „Migawki” (presety/migawki) buduje skrypt presety/migawki/zbuduj.py (instrukcja §3), "
          "nie kopiuj go ręcznie i daj mu oryginalne zdjęcia, bez własnych przeróbek (rozmyte tło, kadrowanie). "
          "Tablica korkowa: kadry zdjęć tylko z presety/tablica-kartki/kadry.py, twarz na każdej kartce w całości widoczna. "
          "Gazeta: kadr i punkt kamery tylko z presety/gazeta/twarz.py, BEZ czerwonego markera, kółka i lassa (twarz bohatera, nie obok; gdy twarzy bohatera nie widać, bo leży albo jest odwrócony, podaj --glowa x,y), a potem --podglad i Read: bohater cały w ramce. "
          "Tablica i Instax: gdy scena jest o osobie, na każdej kartce bohater filmu z widoczną twarzą, nie stadion ani kibice; "
          "gdy o wydarzeniu (wojna, mecz, katastrofa), const temat = \"zdarzenie\" i samo zdarzenie (czołgi, wybuchy, zniszczenia), nie portrety. "
          "Każdą twarz osoby z nazwiska sprawdź na arkuszu ze zdjęciem wzorcowym (4.11: Skorża zamiast Kuleszy)."
        + "\nDla każdego: Read szablonu, Write do MONTAZ_HF/przebitki/<nazwa>.html i zmiana TYLKO bloku "
          "USTAWIENIA (opis pól na górze szablonu, zasady w instrukcji §3 „Gdy segment.preset.szablon istnieje”). "
          "Nie buduj tych animacji sam i nie zmieniaj ich ruchu ani wyglądu. Przebitka z szablonu ma w planie "
          "\"z\": 2. Jeśli obecna przebitka tego segmentu nie ma bloku USTAWIENIA, zastąp ją szablonem. "
          "W raporcie wypisz przy każdym z tych segmentów, którego szablonu użyłeś.") if szablony else ""
    # style-układy (5.11: „Karta z głową”): nie przebitka, tylko "uklad" segmentu planu; generator robi resztę
    uklady = [s for s in zl["segmenty"] if (s.get("preset") or {}).get("uklad")]
    if uklady:
        nakaz_szablonow += ("\n\nSTYL-UKŁAD EKRANU (obowiązkowe). Te fragmenty mają styl, który jest układem ekranu:\n"
            + "\n".join(f"- {s['id']} ({s['typ']}, „{s['tekst'][:50]}”): styl „{s['preset']['nazwa']}” → "
                        + ("B-roll: pełny kadr BEZ układu karta, grafika na całym ekranie (tło a-tlo)"
                           if s["typ"] == "broll" else
                           f"w KAŻDYM segmencie planu z tego fragmentu \"uklad\": \"{s['preset']['uklad']}\"")
                        for s in uklady)
            + "\nNie buduj tego układu w przebitce: kartę, wycięcie głowy z tła, kadr twarzy i pozycję napisów "
              "robi zbuduj_rolke.py. Nie dawaj tym frazom srodek_y_px. Grafika do fragmentu (wg notatki i typu) to "
              "przebitka \"z\": 2 z PRZEZROCZYSTYM tłem i treścią tylko w pasie y 40–560, żeby nie zasłonić napisu "
              "i głowy (instrukcja §3 „Karta z głową”). Grafika ma WYPEŁNIAĆ ten pas: ikony i kafle 240–320 px, "
              "zdjęcia i zrzuty 400–960 px szerokości (Mikołaj 5.11: „ikony za małe, za dużo bieli nad głową”). "
              "Po podglądzie obejrzyj klatkę z każdego takiego fragmentu.")
    apple = next((s["preset"] for s in uklady if s["preset"].get("zasady")), None)
    # 8.11 (BAŃKA AI): Mikołaj 5.11 „od tej pory wszystko w stylu Apple”, a montaż bez zaznaczonych fragmentów
    # („sam podziel”) nie dostawał ani słowa o Apple i szedł po staremu. Apple = styl bazowy CAŁEGO filmu;
    # styl wybrany przy fragmencie wygrywa tylko w tym fragmencie.
    if not apple:
        apple = next((pr for pr in lista_presetow() if pr["slug"] == DOMYSLNY_STYL and pr.get("zasady")), None)
        if apple:
            nakaz_szablonow += ("\n\nSTYL CAŁEGO FILMU: APPLE (obowiązkowe, Mikołaj 5.11: „od tej pory wszystko w stylu "
                "Apple”). Fragmenty bez innego wybranego stylu robisz w stylu Apple: gdy Mikołaj mówi do kamery, "
                "KAŻDY taki segment planu ma \"uklad\": \"karta\" (karta z głową; generator robi kartę, wycięcie głowy i "
                "pozycję napisów, frazy bez srodek_y_px), a grafika to przebitka \"z\": 2 z przezroczystym tłem w pasie "
                "y 40–560, który ma WYPEŁNIAĆ (ikony i loga 240–320 px, zdjęcia i zrzuty 400–960 px). B-roll: pełny "
                "kadr bez karty, grafika Apple na całym ekranie (tło a-tlo), napisy czarne (fraza {\"kolor\": "
                "\"#000000\"}). Nie używaj Paper PNG, wycinek ani lassa, chyba że fragment ma ten styl wybrany.")
    if apple:
        nakaz_szablonow += (f"\n\nSTYL APPLE: najpierw przeczytaj w całości {apple['zasady']} i przykłady w "
            f"{apple['przyklady']} (Read każdego). Każdą grafikę tych fragmentów buduj z biblioteki "
            f"{apple['biblioteka']}: w przebitce <script>{{{{apple}}}}</script> przed jej skryptem, ruch tylko "
            "funkcjami Apple.* (sprężyny, wejście z rozmycia, kamera, morf, słupki, wykres, karuzela, dryf), rogi "
            "a-karta/a-szklo. Zacznij od najbliższego przykładu (tabela „Z opisu Mikołaja na komponenty”) i "
            "zmień treść na to, co Mikołaj opisał albo przypiął. BEZ TEKSTU: jedyny tekst filmu to napisy Mikołaja, "
            "w grafice żadnych słów, liczb ani etykiet (ikony, kształty, zdjęcia, wykresy, belki a-belka); "
            "generator zatrzyma budowę, gdy znajdzie tekst. WYJĄTEK WAŻNIEJSZY NIŻ TA ZASADA: napis, o który Mikołaj "
            "wprost prosi w opisie/notatce/uwagach (np. „nad wideo napis Sonnet 4.5”, „nazwy wjeżdżają jedna po drugiej”), "
            "MA być — wstaw go przez Apple.napis(\"…\", x, y) (6.11: Claude pominął o to prośby przez zasadę „bez "
            "tekstu” i Mikołaj był zły). PRAWDZIWE ikony i logo: najpierw python3 "
            f"\"{os.path.join(APP, 'pobierz_logo.py')}\" \"<nazwa>\" <folder projektu>/MATERIAŁY/logo (simpleicons, "
            "Wikimedia) albo strona producenta, potem Apple.aplikacja; NIGDY rysowany zamiennik (6.11: narysowana "
            "„iskra” zamiast logo Claude'a); osoba z nazwiska = jej prawdziwe zdjęcie "
            "z sieci, nie zaślepka. Dźwięki: każde ważne wejście dostaje cichy efekt z "
            f"{os.path.join(os.path.dirname(apple['zasady']), 'dzwieki')} w plan.dzwieki (STYL_APPLE.md §8). "
            "W raporcie wypisz, z którego przykładu wyszła każda grafika i skąd jest każda ikona.")
    # 6.11 (HAIKU/OPUS/FABLE): napisy bez polskich znaków (Claude pisał pliki przez powłokę), pominięte prośby z opisu
    nakaz_szablonow += ("\n\nZAWSZE: (1) każda konkretna prośba z opisu montażu, notatek i uwag Mikołaja jest ważniejsza "
        "niż ogólne zasady stylu; jeśli jakiejś naprawdę nie da się zrobić, napisz to NA POCZĄTKU raportu. (2) plan.json "
        "i przebitki zapisuj narzędziami Write/Edit, nie przez powłokę (python -c, echo, heredoc): w powłoce giną polskie "
        "znaki. (3) Napisy = dokładnie słowa Mikołaja z transkrypcji (.montaz/mapy), z polskimi znakami i czasami z "
        "transkrypcji; poprawiasz tylko pisownię nazw (Opust 48 → Opus 4.8). Aplikacja sprawdza to po montażu "
        "(kontrola_napisow.py). (4) Z powtórzonych kwestii zostaje OSTATNIE podejście. (5) Napisy są PEŁNE: każde "
        "słowo, które słychać, ma napis, także nazwy modeli, marek i liczby. Uwaga typu „usuń napisy podpisujące "
        "model/markę” dotyczy tekstu w GRAFICE (Apple.napis, etykiety), NIGDY napisów jego mowy (6.11: Claude "
        "wyciął z napisów „Opus 4”, „Sonnet 4.5”… i Mikołaj: „captions mają być pełne”). (6) Logo i nazwa, o które "
        "prosi (np. przedstawienie modeli), to prawdziwe logo + podpis (Apple.napis), nie kolorowe kafle z gwiazdką. "
        "(7) PRAWDZIWE MEDIA Z SIECI (8.11, BAŃKA AI: zamiast artykułów, screena NASDAQ, wyników wyborów i Financial "
        "Statements były schematy Apple, a Mikołaj: „nie użyłeś prawdziwych zdjęć z artykułów, tylko animacji”): gdy "
        "opis prosi o screen, artykuł, tytuł, wykres, wyniki, sprawozdanie, zdjęcie albo film z internetu, w grafice "
        "MA być prawdziwy plik z sieci. Zrzut strony: WebSearch → adres artykułu → python3 "
        f"\"{os.path.join(APP, 'zrzut_artykulu.py')}\" \"<adres>\" --cel MONTAZ_HF/assets/zrzuty/<nazwa>.png "
        "--zaznacz \"<zdanie do podkreślenia, w języku strony>\" (zwraca prostokąty zdania w pikselach zrzutu: na nich "
        "rysuj żółty zakreślacz/podkreślenie; Read zrzutu, czy widać artykuł, a nie paywall albo okno cookies — wtedy "
        "inny artykuł). Zdjęcia z artykułów: zbierz_zdjecia.py. Nagrania: Wikimedia Commons (API, plik webm → ffmpeg "
        "do mp4 i przytnij); YouTube blokuje pobieranie — nie obchodź tego. Gdy nagrania wydarzenia nie ma, daj "
        "PRAWDZIWE zdjęcie prasowe tego wydarzenia z artykułu (powolny ruch kamery), nie rysunek. Do grafiki "
        "Apple prawdziwy plik wchodzi w a-karta (jabłkowe rogi, cień), animacje i zaznaczenia nakładasz NA niego. "
        "Pliki, które Mikołaj sam wrzucił (materialy_folderu, biblioteka mediów), mają PIERWSZEŃSTWO przed siecią — "
        "nie podmieniaj ich; w zrodla.json \"zrodlo\": \"materiały Mikołaja\" (9.11, KRAKÓW: jego screen Legii i "
        "zdjęcie szalików zostały podmienione na pliki z sieci). "
        "Schemat, makieta, „karta artykułu” z samym logo albo narysowana serwerownia zamiast prawdziwego pliku = "
        "błąd. Każdy taki plik wpisz do MONTAZ_HF/zrodla.json: [{\"prosba\": zdanie z opisu, \"plik\": ścieżka "
        "względem MONTAZ_HF, \"zrodlo\": adres strony, \"przebitka\": \"przebitki/….html\"}]; aplikacja sprawdza to "
        "po montażu (kontrola_zrodel.py). (8) Pracujesz w trybie bez okna: NIE uruchamiaj poleceń w tle "
        "(run_in_background) i nie kończ odpowiedzi słowami „czekam na zakończenie” — koniec odpowiedzi kończy sesję i "
        "zabija wszystko, co zostało w tle (9.11, BLOKOWANIE GIER: budowa przerwana, bez sprawdzenia klatek i raportu). "
        "Budowę i render uruchamiaj na pierwszym planie z timeout 600000 ms.")
    if tryb == "poprawki":
        # 6.11: Claude w czacie poprawił film ręcznie, a wznowiona sesja aplikacji tego nie wiedziała i przy
        # następnym feedbacku wróciła do swoich starych przebitek (kafle z „iskrą”, pierwsze podejście Haiku).
        nakaz_szablonow += ("\n\nPLIKI MOGŁY ZMIENIĆ SIĘ OD TWOJEJ POPRZEDNIEJ TURY (poprawki ręczne poza tą sesją). "
            "Zanim cokolwiek zmienisz, Read aktualnego MONTAZ_HF/plan.json i KAŻDEJ przebitki z planu. Zmieniaj tylko "
            "to, czego dotyczy feedback; resztę zostaw dokładnie tak, jak jest teraz w plikach (nie wracaj do swoich "
            "wcześniejszych wersji).")
    # oznaczenia, które Claude dostał; przeglądarka porównuje z nimi bieżące, żeby pokazać niezastosowane zmiany
    zastosowane = {"segmenty": p["segmenty"], "napisy": p.get("napisy") or "tff",
                   "opis_montazu": (p.get("opis_montazu") or "").strip(),
                   "wzor": ((p.get("wzor") or {}).get("plik") if (p.get("wzor") or {}).get("stan") == "gotowe" else None)}
    # 26.11: film-wzór (ten sam format 1:1); w poprawkach pełny opis tylko, gdy wzór jest nowy
    tekst_wzoru, katalogi_wzoru = wzor_do_polecenia(folder, p)
    if tekst_wzoru and tryb == "poprawki" and (p.get("zastosowane") or {}).get("wzor") == zastosowane["wzor"]:
        tekst_wzoru = (f"\n\nFilm-wzór bez zmian ({zastosowane['wzor']}): trzymaj się jego formatu, nie przerabiaj "
                       "tego, co już z niego wziąłeś, chyba że uwagi o to proszą.")
    # opis całego filmu wprost w poleceniu: to główne polecenie Mikołaja, nie jedno z pól zlecenia
    opis = (f"\n\nOPIS MONTAŻU OD MIKOŁAJA (cały film, najważniejsze polecenie tej tury, zasady w instrukcji "
            f"„Opis montażu”). Czasy w opisie: {'czas w podglądzie po montażu (przelicz przez opis_montazu.film_po_montazu)' if zl['opis_montazu']['czasy'] == 'film' else 'czas w nagraniu (czas planu)'}.\n"
            f"<<<OPIS>>>\n{zl['opis_montazu']['tekst']}\n<<<KONIEC>>>") if zl.get("opis_montazu") else ""
    # w poprawkach ten sam opis drugi raz nie jest nowym poleceniem (inaczej Claude przerabiałby go w każdej turze)
    if opis and tryb == "poprawki" and (p.get("zastosowane") or {}).get("opis_montazu") == zastosowane["opis_montazu"]:
        opis = ("\n\nOpis montażu (cały film) jest bez zmian i już go wprowadziłeś. Nie przerabiaj go, "
                "chyba że uwagi niżej o to proszą.")
    instrukcja = odcisk_instrukcji()   # wersja zasad, którą dostał Claude w tej turze
    poziom, wznow_sesje = "trudne", None   # pierwszy montaż zawsze na najmocniejszym modelu
    if tryb == "podglad":
        tekst = (f"Przeczytaj {os.path.join(APP, 'INSTRUKCJA_DLA_CLAUDE.md')} i wykonaj ją dla zlecenia "
                 f"{sciezka_zl}. INSTRUCTIONS = {INSTR}. Projekt = {folder}. Tryb: podglad.{opis}{tekst_wzoru}{nakaz_szablonow}"
                 + (f"\n\nUwagi Mikołaja:\n{uwagi}" if uwagi.strip() else ""))
    else:
        # W trybie poprawek Claude pamięta instrukcję z poprzedniej tury i jej nie czytał drugi raz,
        # więc nowe zasady Mikołaja (pozycja napisów, „ja” bez zdjęć) nie wchodziły do filmu.
        poprzednia = next((g.get("instrukcja") for g in reversed(p["generacje"]) if g.get("instrukcja")), None)
        nowa_instrukcja = (f"\n\nWAŻNE: instrukcja zmieniła się od Twojej poprzedniej tury. Nowe zasady obowiązują "
                           f"w CAŁYM filmie, także we fragmentach, których zlecenie nie zmienia. Sprawdź każdy "
                           f"segment planu i każdą przebitkę i popraw to, co jest niezgodne. W raporcie wypisz, "
                           f"co zmieniłeś z tego powodu.") if poprzednia != odcisk_instrukcji() else ""
        stare = {s["id"]: s for s in (p.get("zastosowane") or {}).get("segmenty", [])}
        zmienione = sum(1 for s in p["segmenty"] if stare.get(s["id"]) != s) + len(set(stare) - {s["id"] for s in p["segmenty"]})
        nowy_opis = (p.get("zastosowane") or {}).get("opis_montazu", "") != zastosowane["opis_montazu"]
        nowy_wzor = (p.get("zastosowane") or {}).get("wzor") != zastosowane["wzor"]
        poziom = "trudne" if nowy_opis or nowy_wzor else ocen_poprawki(uwagi, zmienione, bool(nowa_instrukcja))
        # rozmowy z innego silnika (DeepSeek) Claude nie wznawia; bardzo długiej nie wznawia tańszy model
        silnik_s, kontekst = stan_sesji(folder, p["claude_sesja"])
        if silnik_s in (None, tryb_silnika()) and not (
                dobor_modelu() and poziom != "trudne" and kontekst > MAKS_KONTEKST_TANIEGO):
            wznow_sesje = p["claude_sesja"]
        tekst = ("" if wznow_sesje else NOWA_ROZMOWA) + (f"Poprawki do podglądu. Najpierw użyj narzędzia Read na CAŁEJ instrukcji "
                 f"{os.path.join(APP, 'INSTRUKCJA_DLA_CLAUDE.md')} i na zleceniu {sciezka_zl}, także jeśli "
                 f"wydaje Ci się, że je znasz: wersja w Twojej pamięci z poprzednich tur może być nieaktualna."
                 f"{nowa_instrukcja}{opis}{tekst_wzoru}{nakaz_szablonow}\n\n"
                 f"Uwagi Mikołaja:\n{uwagi}\n\nWprowadź je, przebuduj projekt i zaktualizuj raport. "
                 f"Podgląd wyrenderuje aplikacja, gdy skończysz.")
    # foldery materiałów spoza projektu (np. folder wyżej): bez tego Claude nie przeczyta ich plików
    dodatkowe = [a for f in foldery_materialow(folder, p) + katalogi_wzoru if f != folder for a in ("--add-dir", f)]
    polecenie = [claude, "-p", tekst, "--output-format", "stream-json", "--verbose", *ZAKAZANE,
                 "--model", model_silnika(poziom),
                 "--allowedTools", *UPRAWNIENIA, "--add-dir", INSTR, "--add-dir", APP, *dodatkowe]
    if wznow_sesje:
        polecenie += ["--resume", wznow_sesje]
    # kontrole po montażu: pierwsza próba tańszym modelem w nowej, krótkiej rozmowie (wznowienie kazałoby mu
    # czytać całą rozmowę montażu, nawet 600 tys. tokenów), druga najmocniejszym w rozmowie montażu
    def wstep_kontroli(runda):
        return (NOWA_ROZMOWA + f"Zasady: {os.path.join(APP, 'INSTRUKCJA_DLA_CLAUDE.md')}. Projekt = {folder}. "
                f"INSTRUCTIONS = {INSTR}.\n\n") if runda == 1 and dobor_modelu() else ""

    def sesja_kontroli(runda, sid):
        return None if runda == 1 and dobor_modelu() else sid

    z = Zadanie(folder, "claude", etykieta_asystenta() + ": " + ("pierwszy podgląd" if tryb == "podglad" else "poprawki"))
    log_plik = os.path.join(folder, ".montaz", "logi", time.strftime("claude_%Y%m%d_%H%M%S.jsonl"))
    os.makedirs(os.path.dirname(log_plik), exist_ok=True)

    def praca(z):
        sesja = {"id": None, "blad": None}
        z.pisz(opis_modelu(poziom))
        # linki z opisu/uwag pobrane przed Claude'em; brak wideo = stop z instrukcją dla Mikołaja (6.11)
        polecenie[2] += linki_z_opisu(z, folder, p, uwagi)
        wyczysc_historie_ciec(folder)
        przygotuj_hyperframes(z, folder)
        skopiuj_materialy(z, materialy_projektu(folder))   # te same ścieżki `kopia` co w zleceniu
        # wspólne pliki stylów (np. prawdziwe zdjęcie korka) pod ścieżką, której używają szablony
        wspolne = os.path.join(PRESETY, "_wspolne")
        if os.path.isdir(wspolne):
            cel = os.path.join(folder, "MONTAZ_HF", "assets", "style")
            os.makedirs(cel, exist_ok=True)
            # zawsze nadpisuj (klon APFS, tanio) i kopiuj też foldery: wcześniej `cp` bez -R pomijał
            # foldery (telewizor/, gazeta-slowo/), a stary projekt zostawał przy starych plikach stylu
            for n in os.listdir(wspolne):
                zr = os.path.join(wspolne, n)
                if os.path.isdir(zr):
                    os.makedirs(os.path.join(cel, n), exist_ok=True)
                    subprocess.run(["cp", "-R", "-c", "-p", zr + "/.", os.path.join(cel, n)], capture_output=True)
                else:
                    subprocess.run(["cp", "-c", "-p", zr, os.path.join(cel, n)], capture_output=True)
        with open(log_plik, "w", encoding="utf-8") as lf:
            def linia(l):
                lf.write(l)
                try:
                    d = json.loads(l)
                except json.JSONDecodeError:
                    z.pisz(l)
                    return
                if d.get("session_id") and d["session_id"] != sesja["id"]:   # po wznowieniu: najnowsza rozmowa
                    sesja["id"] = d["session_id"]
                    zmien(folder, lambda pr: pr.update(claude_sesja=d["session_id"]))
                zadanie_w_tle_zabite(z, d)
                if d.get("type") == "assistant":
                    for b in d.get("message", {}).get("content", []):
                        if b.get("type") == "text" and b.get("text", "").strip():
                            for w in b["text"].strip().splitlines():
                                z.pisz(etykieta_asystenta() + ": " + w)
                        elif b.get("type") == "tool_use":
                            z.pisz(opis_narzedzia(b))
                elif d.get("type") == "result":
                    z.podsumowanie = d.get("result")
                    for odm in d.get("permission_denials", []):
                        z.pisz(f"  ⚠ odrzucone (poza listą uprawnień): {opis_narzedzia({'name': odm.get('tool_name'), 'input': odm.get('tool_input', {})})}")
                    if d.get("usage"):
                        u = d["usage"]
                        z.pisz(f"— tokeny: wejście {u.get('input_tokens', 0)}, wyjście {u.get('output_tokens', 0)}, "
                               f"cache {u.get('cache_read_input_tokens', 0)}")
                    if d.get("is_error"):
                        sesja["blad"] = d.get("result") or f"{etykieta_asystenta()} zakończył się błędem"
            def uruchom(po_bledzie):
                sesja["blad"] = z.podsumowanie = None
                reszta = polecenie[3:-2] if "--resume" in polecenie[-2:] else polecenie[3:]
                cmd = [polecenie[0], "-p", getattr(z, "tekst_wznowienia", KONTYNUUJ), *reszta, "--resume", po_bledzie] if po_bledzie else polecenie
                proces(z, cmd, cwd=folder, env=env_subskrypcji(), linia_cb=linia)
                return sesja["blad"]
            z_ponowieniem(z, uruchom, lambda: sesja["id"])
        # twarde zasady zdjęć (kontrola_przebitek.py): inne zdjęcia w każdej przebitce, całe wycinanki,
        # sama animacja obserwowania, nic z miniaturki. Błędy wracają do Claude'a (ta sama rozmowa), max 2 razy.
        podsumowanie = z.podsumowanie
        for runda in (1, 2, 3):
            k = subprocess.run([sys.executable, os.path.join(APP, "kontrola_przebitek.py"), folder],
                               capture_output=True, text=True)
            wynik_k = (k.stdout.strip() or k.stderr.strip()[-800:])
            z.pisz("— Kontrola zdjęć: " + ("OK" if k.returncode == 0 else f"błędy (runda {runda})"))
            for l in wynik_k.splitlines()[1:]:
                z.pisz("  " + l)
            if k.returncode == 0 or runda == 3 or not sesja["id"]:
                break
            if not os.path.exists(os.path.join(folder, "MONTAZ_HF", "plan.json")):
                z.pisz("  (brak planu montażu: nie ma czego poprawiać, kontrola pominięta)")
                break
            claude_w_tle(z, wstep_kontroli(runda) + "Automatyczna kontrola zdjęć w przebitkach znalazła błędy (twarde zasady Mikołaja, "
                            f"INSTRUKCJA §„Zdjęcia w przebitkach”):\n{wynik_k}\n\nPopraw WSZYSTKIE: znajdź nowe, prawdziwe "
                            "zdjęcia w internecie (inne dla każdej przebitki), wymień ucięte wycinanki, usuń przebitkę spod "
                            "animacji obserwowania. Potem sam uruchom: python3 "
                            f"\"{os.path.join(APP, 'kontrola_przebitek.py')}\" \"{folder}\" i powtarzaj, aż wypisze OK. "
                            "Zaktualizuj raport. Na koniec 1–2 zdania, co wymieniłeś.",
                         cwd=folder, katalogi=(INSTR, APP, *[f for f in foldery_materialow(folder, p) if f != folder]),
                         wznow=sesja_kontroli(runda, sesja["id"]),
                         poziom="srednie" if runda == 1 else "trudne")
        if k.returncode:
            z.podsumowanie = (podsumowanie or "") + "\n\n⚠ Kontrola zdjęć nadal ma błędy:\n" + wynik_k
        else:
            z.podsumowanie = podsumowanie

        # prawdziwe media z sieci (8.11, BAŃKA AI: schematy zamiast artykułów, screenów i nagrań, o które prosił)
        for runda in (1, 2, 3):
            kz = subprocess.run([sys.executable, os.path.join(APP, "kontrola_zrodel.py"), folder],
                               capture_output=True, text=True)
            wynik_r = (kz.stdout.strip() or kz.stderr.strip()[-800:])
            z.pisz("— Kontrola prawdziwych mediów: " + (wynik_r.splitlines()[0] if wynik_r else "brak wyniku"))
            for l in wynik_r.splitlines()[1:]:
                z.pisz("  " + l)
            if kz.returncode == 0 or runda == 3 or not sesja["id"]:
                break
            if not os.path.exists(os.path.join(folder, "MONTAZ_HF", "plan.json")):
                break
            claude_w_tle(z, wstep_kontroli(runda) + "Automatyczna kontrola prawdziwych mediów znalazła błędy:\n"
                            f"{wynik_r}\n\nMikołaj prosił o PRAWDZIWE screeny, artykuły, zdjęcia i nagrania z internetu, "
                            "a schemat albo makieta w stylu Apple się nie liczy (8.11: „nie użyłeś prawdziwych zdjęć z "
                            "artykułów, tylko animacji”). Dla każdej prośby z listy: znajdź stronę (WebSearch), zrób zrzut "
                            f"python3 \"{os.path.join(APP, 'zrzut_artykulu.py')}\" \"<adres>\" --cel MONTAZ_HF/assets/zrzuty/"
                            "<nazwa>.png --zaznacz \"<zdanie>\" albo weź zdjęcie (zbierz_zdjecia.py) / nagranie (Wikimedia "
                            "Commons), Read wyniku, czy to naprawdę ten artykuł, i wstaw plik do przebitki zamiast atrapy "
                            "(zaznaczenia na prostokątach ze zrzutu). Wpisz każdy do MONTAZ_HF/zrodla.json, przebuduj, sam "
                            f"uruchom python3 \"{os.path.join(APP, 'kontrola_zrodel.py')}\" \"{folder}\" i powtarzaj do OK. "
                            "Zaktualizuj raport (źródła z adresami). Na koniec 1–2 zdania, co wstawiłeś.",
                         cwd=folder, katalogi=(INSTR, APP, *[f for f in foldery_materialow(folder, p) if f != folder]),
                         wznow=sesja_kontroli(runda, sesja["id"]),
                         poziom="srednie" if runda == 1 else "trudne")
        if kz.returncode:
            z.podsumowanie = (z.podsumowanie or "") + "\n\n⚠ Kontrola prawdziwych mediów nadal ma błędy:\n" + wynik_r

        # napisy kontra transkrypcja (6.11, HAIKU/OPUS/FABLE: cały plan bez polskich znaków, napisy „w złych
        # momentach”): polskie znaki poprawia skrypt sam, reszta wraca do Claude'a (ta sama rozmowa), max 2 razy
        for runda in (1, 2, 3):
            n = subprocess.run([sys.executable, os.path.join(APP, "kontrola_napisow.py"), folder, "--napraw"],
                               capture_output=True, text=True)
            wynik_n = (n.stdout.strip() or n.stderr.strip()[-800:])
            z.pisz("— Kontrola napisów: " + wynik_n.splitlines()[0] if wynik_n else "— Kontrola napisów: brak wyniku")
            for l in wynik_n.splitlines()[1:]:
                z.pisz("  " + l)
            if n.returncode == 0 or runda == 3 or not sesja["id"]:
                break
            claude_w_tle(z, wstep_kontroli(runda) + "Automatyczna kontrola napisów (porównanie planu z transkrypcją nagrania) znalazła błędy:\n"
                            f"{wynik_n}\n\nNapisy mają pokazywać DOKŁADNIE słowa, które Mikołaj mówi w tym miejscu, po polsku, "
                            "z polskimi znakami, z czasami z transkrypcji (mapy w .montaz/mapy). Popraw plan.json narzędziem "
                            "Edit (nie przez powłokę), potem sam uruchom: python3 "
                            f"\"{os.path.join(APP, 'kontrola_napisow.py')}\" \"{folder}\" --napraw i powtarzaj, aż wypisze OK. "
                            "Na koniec 1–2 zdania, co poprawiłeś.",
                         cwd=folder, katalogi=(INSTR, APP), wznow=sesja_kontroli(runda, sesja["id"]),
                         poziom="latwe" if runda == 1 else "trudne")
        if n.returncode:
            z.podsumowanie = (z.podsumowanie or "") + "\n\n⚠ Kontrola napisów nadal ma błędy:\n" + wynik_n

        # tura Claude'a zapisana przed renderem: 3.11 render podglądu padł po skończonej pracy Claude'a
        # i aplikacja dalej pokazywała jego zmiany jako niezastosowane
        def koniec(pr):
            pr["generacje"].append({"czas": time.strftime("%Y-%m-%d %H:%M"), "tryb": tryb, "uwagi": uwagi,
                                    "sesja": sesja["id"], "podsumowanie": z.podsumowanie,
                                    "instrukcja": instrukcja})
            pr["zastosowane"] = zastosowane
        zmien(folder, koniec)
        # 17.11, Mikołaj: „za każdym razem, gdy daję Ci feedback, masz aktualizować swoją wiedzę”
        if tryb == "poprawki" and uwagi.strip():
            nauka_z_feedbacku(folder, "film", uwagi, z.podsumowanie)
        render_podgladu(z, folder)
    return uruchom_zadanie(z, praca)


# ---- nauka z każdego feedbacku (17.11) -------------------------------------
# Po każdych poprawkach filmu i miniaturki Claude w tle wypisuje lekcje na przyszłość, a serwer dopisuje je
# z cytatem Mikołaja: filmy → INSTRUCTIONS/LEKCJE.md (czyta je każdy montaż), miniaturki →
# THUMBNAIL DESIGN/INSTRUCTIONS/LEKCJE-MINIATUREK.md (czyta je każda miniaturka i każda poprawka miniaturki).

LEKCJE_FILMOW = os.path.join(INSTR, "LEKCJE.md")


def lekcje_miniaturek():
    return os.path.join(THUMB, "INSTRUCTIONS", "LEKCJE-MINIATUREK.md")


def _sam_feedback(uwagi):
    """Z uwag owiniętych przez panel feedbacku zostaje to, co napisał Mikołaj (bez poleceń dla Claude'a)."""
    m = re.search(r"<<<FEEDBACK>>>\s*(.*?)\s*<<<KONIEC>>>", uwagi or "", re.S)
    return (m.group(1) if m else uwagi or "").strip()


def nauka_z_feedbacku(folder, rodzaj, uwagi, co_zrobil):
    film = rodzaj == "film"
    plik = LEKCJE_FILMOW if film else lekcje_miniaturek()
    feedback = _sam_feedback(uwagi)
    if not feedback:
        return None
    nazwa = (wczytaj(folder) or {}).get("nazwa") or os.path.basename(folder)
    z = Zadanie(folder, "nauka", f"Nauka z feedbacku ({'film' if film else 'miniaturka'}): {nazwa}")
    prosba = (
        f"Mikołaj dał feedback do {'filmu' if film else 'miniaturki'} „{nazwa}”. Z każdego jego feedbacku masz się "
        "uczyć, żeby następnym razem nie powtarzać tych samych błędów (17.11: „zawsze masz stawać się mądrzejszy”).\n"
        f"Read najpierw cały plik lekcji {plik}, żeby nie dopisywać tego, co już tam jest.\n\n"
        f"Feedback Mikołaja:\n<<<UWAGI>>>\n{feedback}\n<<<KONIEC>>>\n\n"
        f"Co Claude zrobił po tym feedbacku (jego raport):\n<<<RAPORT>>>\n{(co_zrobil or '(brak)')[:6000]}\n<<<KONIEC>>>\n\n"
        "Wypisz lekcje na PRZYSZŁE " + ("filmy" if film else "miniaturki") + ": co mu się nie podobało, czego chce "
        "zamiast tego i jak tego pilnować od początku, zanim on to zauważy. Uogólniaj (np. „postać bohatera musi "
        "sięgać dolnej krawędzi miniaturki”), a szczegół tego projektu podaj tylko jako przykład. Gdy uwaga "
        "powtarza lekcję, która już jest w pliku, napisz jednym zdaniem, że to powtórka i której lekcji dotyczy "
        "(powtórki pokazują, czego pilnować najmocniej). Pomiń uwagi jednorazowe, które nie uczą niczego na "
        "przyszłość (np. „wytnij to jedno słowo”). Bez myślników jako separatorów zdań.\n"
        "Nie zapisuj plików. Odpowiedz tylko blokiem:\n<<<WNIOSKI>>>\n1. **Krótka lekcja.** Co powiedział (krótki "
        "cytat). **Od teraz:** co robisz inaczej.\n<<<KONIEC>>>\n"
        "Jeśli nic z tego nie uczy na przyszłość, oddaj pusty blok.")

    def praca(z):
        claude_w_tle(z, prosba, cwd=folder, katalogi=(os.path.dirname(plik),), uprawnienia=["Read"], effort="low",
                     poziom="latwe")
        wnioski = wytnij_blok(odpowiedz_claude(z, "WNIOSKI"), "WNIOSKI")
        if not wnioski:
            z.podsumowanie = "Feedback jednorazowy, bez nowych lekcji na przyszłość."
            return
        cytat = "> Mikołaj: „" + " ".join(feedback.split())[:700] + "”"
        dzis = time.strftime("%d.%m.%Y")
        with blokady["lekcje:" + plik]:
            tresc = open(plik, encoding="utf-8").read() if os.path.exists(plik) else (
                "# Lekcje z feedbacku Mikołaja do miniaturek\n\nKażda miniaturka i każda poprawka miniaturki czyta "
                "ten plik na początku. Wpisy dopisuje aplikacja po każdym feedbacku.\n")
            if film:
                nr = max([int(n) for n in re.findall(r"^## (\d+)\.", tresc, re.M)] or [0]) + 1
                wpis = f"\n## {nr}. Feedback z aplikacji: {nazwa} ({dzis})\n{cytat}\n\n{wnioski}\n"
            else:
                wpis = f"\n### {dzis}: miniaturka „{nazwa}”\n{cytat}\n\n{wnioski}\n"
            with open(plik, "w", encoding="utf-8") as f:
                f.write(tresc.rstrip() + "\n" + wpis)
        z.podsumowanie = f"Lekcje dopisane do {os.path.basename(plik)}:\n{wnioski}"
    return uruchom_zadanie(z, praca)


# ---- render finalny (bez Claude'a) ----------------------------------------

def render_finalny(folder):
    if trwa(folder, "claude") or trwa(folder, "render") or trwa(folder, "podglad"):
        raise RuntimeError("Coś już się generuje w tym projekcie (poczekaj na podgląd po cięciu)")
    plan = os.path.join(folder, "MONTAZ_HF", "plan.json")
    if not os.path.exists(plan):
        raise RuntimeError("Najpierw wygeneruj podgląd. Nie ma jeszcze planu montażu")
    z = Zadanie(folder, "render", "Render finalny 1080×1920 / 60 kl/s")

    def praca(z):
        glosnosc_do_planu(folder, plan)
        odszumianie_do_planu(folder, plan)
        jasnosc_do_planu(folder, plan)
        polecenie = [sys.executable, os.path.join(SKRYPTY, "zbuduj_rolke.py"), plan, "--render"]
        # segmenty wycięte po ostatniej zmianie planu → nie tnij drugi raz
        wideo = os.path.join(folder, "MONTAZ_HF", "assets", "wideo")
        pliki = [os.path.join(wideo, f) for f in os.listdir(wideo)] if os.path.isdir(wideo) else []
        if pliki and min(map(os.path.getmtime, pliki)) > os.path.getmtime(plan):
            polecenie.append("--bez-ciecia")
        proces(z, polecenie, cwd=os.path.dirname(plan))
        z.pisz("— kontrola gotowego pliku —")
        try:
            proces(z, [sys.executable, os.path.join(SKRYPTY, "kontrola.py"), plan], cwd=os.path.dirname(plan))
            z.podsumowanie = f"Gotowe: {gotowy_film(folder)}. Kontrola przeszła."
        except RuntimeError:
            z.podsumowanie = (f"Film zapisany ({gotowy_film(folder)}), ale kontrola zgłosiła problemy. "
                              "Zobacz log.")
    return uruchom_zadanie(z, praca)


# ---- miniaturka (Claude ustala bohatera i zdjęcie, składa skrypt w stylu Mikołaja) ----------

MINIATURKA = os.path.join(APP, "miniaturka.py")
THUMB = os.path.join(os.path.dirname(ANIM), "THUMBNAIL DESIGN")


def wynik_miniaturki(folder):
    return czytaj_json(os.path.join(folder, ".montaz", "miniaturka", "wynik.json"))


def wynik_miniaturki_ai(folder):
    return czytaj_json(os.path.join(folder, ".montaz", "miniaturka_ai", "wynik.json"))


def miniaturka(folder, tytul, ja, opis=""):
    tytul = " ".join((tytul or "").split())
    if not tytul:
        raise RuntimeError("Wpisz tytuł miniaturki")
    if trwa(folder, "miniaturka"):
        raise RuntimeError("Miniaturka już się robi")
    claude = shutil.which("claude", path=env_subskrypcji()["PATH"])
    if not claude:
        raise RuntimeError("Nie znalazłem polecenia 'claude' (Claude Code)")
    p = wczytaj(folder)
    if ja and not any(k.get("dlugosc") for k in p["klipy"]):
        raise RuntimeError("Żeby być na miniaturce, wrzuć najpierw klipy z nagraniem")
    rob = os.path.join(folder, ".montaz", "miniaturka")
    os.makedirs(rob, exist_ok=True)
    with open(os.path.join(rob, "transkrypcja.txt"), "w", encoding="utf-8") as f:
        f.write("\n\n".join(f"[{k['plik']}] " + " ".join(w["t"] for w in slowa_klipu(folder, k)) for k in p["klipy"]))
    zdjecia = [m["plik"] for m in pliki_materialow(folder, p, limit=60) if m["rodzaj"] == "obraz"
               and not os.path.basename(m["plik"]).startswith("miniaturka_")]
    _w = wynik_miniaturki(folder) or {}
    poprzedni = (_w.get("czas"), _w.get("plik"))
    tytul_cli = tytul.replace('"', "")
    opis = (opis or "").strip()
    # opis od Mikołaja wygrywa z domyślnymi krokami (jak notatka fragmentu w montażu)
    blok_opisu = (
        "OPIS MINIATURKI OD MIKOŁAJA (najważniejsze: to, co tu jest, ma pierwszeństwo przed krokami 1–5 i przed "
        "Twoim wyborem bohatera, zdjęcia, klatki, koloru i układu):\n"
        f"<<<OPIS>>>\n{opis}\n<<<KONIEC>>>\n"
        "Jak go użyć: bohater i zdjęcie dokładnie takie, jak opisał (konkretny mecz, koszulka, gest, plik z folderu); "
        "Twoja klatka z miną, którą opisał; kolor drugiej linii przez --kolor (zolty, czerwony, niebieski, zielony, "
        "cyjan, bialy). Układ jest stały: bohater po lewej, Mikołaj po prawej (zamiana stron psuje kadr, 5.11). Wymagań jakości z kroku 2 (nic uciętego, gładkie tło, bez "
        "znaków wodnych) to nie zmienia. Czego nie da się zrobić tym skryptem albo nie udało się znaleźć, NIE "
        "zastępuj po cichu czymś innym: napisz to na samym początku podsumowania.\n\n") if opis else ""
    krok_ja = (f'3. python3 "{MINIATURKA}" kandydaci --projekt "{folder}", potem Read {rob}/kandydaci.jpg i wybierz numer '
               "klatki: Mikołaj patrzy w kamerę, oczy otwarte, ostro, wyrazista mina pasująca do tytułu, usta nie w pół słowa.\n"
               if ja else "3. (Mikołaja nie ma na miniaturce, pomiń.)\n")
    tekst = (
        f"Zrób miniaturkę do filmu „{p['nazwa']}” w stylu Mikołaja. Nie montuj filmu i nie zmieniaj nic w MONTAZ_HF.\n"
        f"Notatka o filmie: {p.get('notatka') or '(brak)'}\n"
        f"Transkrypcja nagrań: {rob}/transkrypcja.txt\n"
        f"Tytuł (wpisał Mikołaj, nie zmieniaj): {tytul}\n"
        f"Mikołaj na miniaturce: {'TAK' if ja else 'NIE, tylko bohater'}\n\n"
        + blok_opisu + _krok_lekcji_miniaturek() +
        "1. Z notatki i transkrypcji ustal bohatera filmu: osobę (zwykle piłkarza), o której jest film. Nie Mikołaja.\n"
        "2. Zdjęcie bohatera. Najpierw obejrzyj (Read) zdjęcia z folderu projektu"
        + (": " + "; ".join(zdjecia[:30]) if zdjecia else " (nie ma żadnych)") + ". "
        "Jeśli żadne nie pasuje, znajdź w internecie (WebSearch, strona przez WebFetch, plik przez curl -L -o). "
        "Wymagania: tylko ta osoba (bez innych ludzi przy krawędziach), kadr od klatki piersiowej albo od pasa w górę "
        "(NIE samo zbliżenie twarzy: na miniaturce wychodzi z tego gigantyczna głowa), cała głowa i ramiona w kadrze z wolnym tłem "
        "nad głową i po bokach (tło wycinamy, a uciętej postaci nie wolno użyć), twarz dobrze widoczna, kolorowe, "
        "bez znaków wodnych i logo agencji (pomiń Getty, Alamy, Shutterstock, Imago), najlepiej min. 1000 px wysokości, "
        "tło za postacią gładkie: bez herbu, logo, napisów i grafik (wycinanie tła ich nie usuwa, a Mikołaj nie chce "
        "niczego za postacią; odpadają m.in. zdjęcia prezentacyjne klubu na tle herbu), "
        f"wygląd i klub pasujące do filmu. Zapisz do {rob}/bohater.<rozszerzenie>, URL strony źródła dopisz do {rob}/zrodla.txt.\n"
        + krok_ja +
        f'4. python3 "{MINIATURKA}" zloz --projekt "{folder}" --tytul "{tytul_cli}" --bohater <plik> '
        + ("--klatka <nr>" if ja else "--bez-mnie") +
        " [--kolor <nazwa>] (tylko, gdy kolor jest w opisie; bez --kolor idzie z rotacji)"
        ". Gdy skrypt zgłosi ucięcie, weź inne zdjęcie (albo inną klatkę) i powtórz.\n"
        "5. Read gotowej miniaturki (ścieżka z wyjścia skryptu) i sprawdź: właściwa osoba, nikt nie jest ucięty u góry "
        "ani z boku, brak odprysków tła przy sylwetce, za postaciami nie ma żadnego logo, herbu ani napisu. Jeśli coś jest źle, popraw i złóż ponownie (najwyżej 3 próby).\n"
        "Na koniec 1–2 zdania po polsku: kto jest bohaterem, skąd zdjęcie, gdzie zapisana miniaturka.")
    z = Zadanie(folder, "miniaturka", "Miniaturka: " + tytul)
    return _uruchom_claude_miniaturki(z, folder, tekst, poprzedni)


def _krok_lekcji_miniaturek():
    plik = lekcje_miniaturek()
    if not os.path.exists(plik):
        return ""
    return (f"0. Read całego {plik}: lekcje z wcześniejszego feedbacku Mikołaja do miniaturek. Stosuj każdą od "
            "początku, zanim on coś zauważy; przy sprawdzaniu gotowej miniaturki przejdź je wszystkie po kolei.\n")


def miniaturka_poprawki(folder, uwagi, tekst=""):
    """Feedback do gotowej miniaturki (17.11): Mikołaj zaznacza prostokąty na obrazie i pisze, co w nich jest źle.
    Serwer rysuje numerowane ramki na kopii miniaturki, Claude poprawia w warsztacie i składa nową wersję
    (stara zostaje), a po wszystkim nauka_z_feedbacku dopisuje lekcje do LEKCJE-MINIATUREK.md."""
    if trwa(folder, "miniaturka"):
        raise RuntimeError("Miniaturka już się robi")
    w = wynik_miniaturki(folder)
    if not w or not os.path.exists(w.get("plik", "")):
        raise RuntimeError("Najpierw wygeneruj miniaturkę")
    uwagi = [u for u in (uwagi or []) if (u.get("tekst") or "").strip()]
    tekst = (tekst or "").strip()
    if not uwagi and not tekst:
        raise RuntimeError("Zaznacz na miniaturce, co poprawić, albo wpisz uwagę")
    from PIL import Image, ImageDraw, ImageFont
    rob = os.path.join(folder, ".montaz", "miniaturka")
    im = Image.open(w["plik"]).convert("RGB")
    W, H = im.size
    rys = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", max(28, W // 22))
    except OSError:
        font = ImageFont.load_default()
    linie = []
    for i, u in enumerate(uwagi, 1):
        x0, y0 = round(u["x"] * W), round(u["y"] * H)
        x1, y1 = round((u["x"] + u["w"]) * W), round((u["y"] + u["h"]) * H)
        rys.rectangle([x0, y0, x1, y1], outline=(255, 230, 0), width=max(6, W // 180))
        r = max(26, W // 30)
        rys.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], fill=(17, 17, 20), outline=(255, 230, 0), width=4)
        rys.text((x0, y0), str(i), fill=(255, 230, 0), font=font, anchor="mm")
        linie.append(f"{i}. ramka x {x0}–{x1} px, y {y0}–{y1} px ({u['x']:.0%}–{u['x'] + u['w']:.0%} szerokości, "
                     f"{u['y']:.0%}–{u['y'] + u['h']:.0%} wysokości): {u['tekst'].strip()}")
    zaznaczona = os.path.join(rob, time.strftime("feedback_%Y%m%d_%H%M%S.jpg"))
    im.save(zaznaczona, quality=90)
    feedback = ("\n".join(linie) + (f"\nOgólnie: {tekst}" if tekst else "")).strip()
    ws = os.path.dirname(w.get("warsztat") or w["plik"])
    p = wczytaj(folder)
    prosba = (
        f"Poprawki miniaturki do filmu „{p['nazwa']}”. Nie montuj filmu i nie zmieniaj nic w MONTAZ_HF.\n"
        + _krok_lekcji_miniaturek() +
        f"1. Read obecnej miniaturki {w['plik']} ({W}×{H} px) i tej samej z numerowanymi żółtymi ramkami, które "
        f"zaznaczył Mikołaj: {zaznaczona}.\n"
        f"2. Feedback Mikołaja (każdy punkt dotyczy miejsca w swojej ramce):\n<<<FEEDBACK>>>\n{feedback}\n<<<KONIEC>>>\n"
        f"3. Warsztat tej miniaturki: {ws} (uklad.json = tytuł, kolor, postacie; wyciecia/ = postacie bez tła; "
        f"zrodla/ = oryginalne zdjęcia). Robocze pliki projektu: {rob} (kandydaci.jpg, kandydaci/, zrodla.txt).\n"
        "Narzędzia:\n"
        f'- inne zdjęcie bohatera, Twoja inna klatka, inny tytuł albo kolor: python3 "{MINIATURKA}" zloz --projekt '
        f'"{folder}" --tytul "{w.get("tytul", "").replace(chr(34), "")}" --bohater <plik> (--klatka <nr> | --bez-mnie) '
        "[--kolor <nazwa>] (nowe zdjęcie z sieci: zasady jak przy tworzeniu miniaturki, źródło dopisz do zrodla.txt);\n"
        f'- drobna zmiana w warsztacie (uklad.json, poprawiona maska w wyciecia/): python3 "{MINIATURKA}" przebuduj '
        f'--projekt "{folder}" składa od nowa z obecnego warsztatu.\n'
        "Oba zapisują NOWY plik (stary zostaje) i ustawiają go jako aktualną miniaturkę w aplikacji.\n"
        "4. Read nowej miniaturki i sprawdź każdy punkt feedbacku po kolei, w tym samym miejscu, plus lekcje z kroku 0. "
        "Jeśli coś dalej jest źle, popraw i złóż ponownie (najwyżej 3 próby).\n"
        "Na koniec po polsku, punkt po punkcie (numery ramek): co zmieniłeś, a czego nie dało się zrobić i dlaczego. "
        "Gdy czegoś nie zrobiłeś, napisz to na samym początku.")
    z = Zadanie(folder, "miniaturka", f"Poprawki miniaturki ({len(uwagi) + bool(tekst)})")
    z.po_koncu = lambda z: nauka_z_feedbacku(folder, "miniaturka", feedback, z.podsumowanie)
    return _uruchom_claude_miniaturki(z, folder, prosba, (w.get("czas"), w.get("plik")))


def _uruchom_claude_miniaturki(z, folder, tekst, poprzedni):
    claude = shutil.which("claude", path=env_subskrypcji()["PATH"])
    if not claude:
        raise RuntimeError("Nie znalazłem polecenia 'claude' (Claude Code)")

    def praca(z):
        blad = {"tekst": None}

        def linia(l):
            try:
                d = json.loads(l)
            except json.JSONDecodeError:
                return z.pisz(l)
            if d.get("type") == "assistant":
                for b in d.get("message", {}).get("content", []):
                    if b.get("type") == "text" and b.get("text", "").strip():
                        for w in b["text"].strip().splitlines():
                            z.pisz(etykieta_asystenta() + ": " + w)
                    elif b.get("type") == "tool_use":
                        z.pisz(opis_narzedzia(b))
            elif d.get("type") == "result":
                z.podsumowanie = d.get("result")
                if d.get("is_error"):
                    blad["tekst"] = d.get("result") or f"{etykieta_asystenta()} zakończył się błędem"
        polecenie = [claude, "-p", tekst, "--output-format", "stream-json", "--verbose", *ZAKAZANE,
                     "--model", model_silnika("srednie"),
                     "--allowedTools", *UPRAWNIENIA, "WebFetch",
                     "--add-dir", APP, "--add-dir", THUMB]
        z.pisz(opis_modelu("srednie"))
        proces(z, polecenie, cwd=folder, env=env_subskrypcji(), linia_cb=linia)
        if blad["tekst"]:
            raise RuntimeError(czytelny_blad(blad["tekst"]))
        w = wynik_miniaturki(folder)
        if not w or (w.get("czas"), w.get("plik")) == poprzedni:
            raise RuntimeError("Claude skończył, ale miniaturka nie została złożona. Zobacz log.")
        if getattr(z, "po_koncu", None):
            z.po_koncu(z)
    return uruchom_zadanie(z, praca)


# ---- budowa własnego stylu z filmu-wzoru (budowa_stylu/METODA.md) -------------------------
# Mikołaj wkleja link + zakres efektu + co mu się podoba; Claude rozkłada wzór na klatki, buduje
# szablon, sprawdza go renderem obok wzoru (porownanie.mp4). Mikołaj ogląda, pisze poprawki
# (ta sama rozmowa z Claude'em) albo akceptuje.

BUDOWA = os.path.join(APP, "budowa_stylu")


def claude_w_tle(z, tekst, cwd, katalogi=(), narzedzia=(), wznow=None, uprawnienia=None, effort=None,
                 poziom="trudne"):
    """Claude Code na subskrypcji, wyjście do logu zadania. Zwraca id sesji (do poprawek)."""
    claude = shutil.which("claude", path=env_subskrypcji()["PATH"])
    if not claude:
        raise RuntimeError("Nie znalazłem polecenia 'claude' (Claude Code)")
    wynik = {"sesja": None, "blad": None}
    z.pisz(opis_modelu(poziom))
    z.teksty = []   # wszystkie wiadomości Claude'a z tego uruchomienia; bloki <<<…>>> mogą nie być w ostatniej

    def linia(l):
        try:
            d = json.loads(l)
        except json.JSONDecodeError:
            return z.pisz(l)
        if d.get("session_id") and d["session_id"] != wynik["sesja"]:
            wynik["sesja"] = d["session_id"]
        zadanie_w_tle_zabite(z, d)
        if d.get("type") == "assistant":
            for b in d.get("message", {}).get("content", []):
                if b.get("type") == "text" and b.get("text", "").strip():
                    z.teksty.append(b["text"])
                    for w in b["text"].strip().splitlines():
                        z.pisz(etykieta_asystenta() + ": " + w)
                elif b.get("type") == "tool_use":
                    z.pisz(opis_narzedzia(b))
        elif d.get("type") == "result":
            z.podsumowanie = d.get("result")
            if d.get("is_error"):
                wynik["blad"] = d.get("result") or f"{etykieta_asystenta()} zakończył się błędem"
    def uruchom(po_bledzie):
        wynik["blad"] = z.podsumowanie = None
        polecenie = [claude, "-p", getattr(z, "tekst_wznowienia", KONTYNUUJ) if po_bledzie else tekst, "--output-format", "stream-json", "--verbose",
                     *ZAKAZANE, "--model", model_silnika(poziom),
                     "--allowedTools", *(UPRAWNIENIA if uprawnienia is None else uprawnienia), *narzedzia]
        if effort:
            polecenie += ["--effort", effort]
        for k in katalogi:
            polecenie += ["--add-dir", k]
        if po_bledzie or wznow:
            polecenie += ["--resume", po_bledzie or wznow]
        proces(z, polecenie, cwd=cwd, env=env_subskrypcji(), linia_cb=linia)
        return wynik["blad"]
    z_ponowieniem(z, uruchom, lambda: wynik["sesja"] or wznow)
    return wynik["sesja"]


def czas_w_sekundach(t):
    """„2.5”, „2,5”, „0:02.5”, „1:05” → sekundy."""
    t = str(t).strip().replace(",", ".")
    if not t:
        raise ValueError("Podaj od–do (sekundy, np. 2.5 albo 0:02.5)")
    sek = 0.0
    for czesc in t.split(":"):
        sek = sek * 60 + float(czesc)
    return sek


PROG_KRYTYKA = 8        # ocena 1–10; poniżej wraca do budującego
RUNDY_KRYTYKA = 3


def krytyk(z, katalog, pr, runda):
    """Niezależny Claude ocenia render obok wzoru (budowa_stylu/KRYTYK.md). Zwraca {ocena, roznice}."""
    b = pr["budowa"]
    poprawki = "\n".join(f"- {p['uwagi']}" for p in b.get("poprawki", []) if p.get("uwagi"))
    tekst = (f"Read {os.path.join(BUDOWA, 'KRYTYK.md')} i wykonaj. Folder stylu: {katalog}\n"
             f"Styl: {pr['nazwa']}. Opis Mikołaja, co ma być odwzorowane:\n{b.get('opis') or '(brak)'}\n"
             + (f"Wcześniejsze uwagi Mikołaja (muszą być spełnione):\n{poprawki}\n" if poprawki else ""))
    z.pisz(f"— Krytyk, runda {runda}: ogląda render obok wzoru…")
    przed = z.podsumowanie
    claude_w_tle(z, tekst, cwd=katalog, katalogi=(APP,), uprawnienia=["Read", "Glob", "Grep", "Bash(ffmpeg:*)", "Bash(mkdir:*)"])
    odp, z.podsumowanie = z.podsumowanie or "", przed
    bloki = re.findall(r"\{[\s\S]*\}", odp)
    for blok in reversed(bloki):
        try:
            w = json.loads(blok)
            if isinstance(w.get("ocena"), (int, float)):
                w["runda"] = runda
                open(os.path.join(katalog, "_test", f"krytyk_{runda}.json"), "w", encoding="utf-8").write(
                    json.dumps(w, ensure_ascii=False, indent=1))
                z.pisz(f"— Krytyk: {w['ocena']}/10, różnic: {len(w.get('roznice', []))}")
                return w
        except (json.JSONDecodeError, AttributeError):
            continue
    z.pisz("— Krytyk nie oddał oceny w JSON; traktuję jak 0/10")
    return {"ocena": 0, "roznice": [{"waga": "duża", "co": "krytyk nie oddał oceny", "gdzie": "", "jak_naprawic": ""}],
            "runda": runda}


def lista_roznic(w):
    return "\n".join(f"{i}. [{r.get('waga', '?')}] {r.get('co', '')} — gdzie: {r.get('gdzie', '')} — jak: {r.get('jak_naprawic', '')}"
                     for i, r in enumerate(w.get("roznice", []), 1))


def buduj_styl(slug_, uwagi=None, od_nowa=False):
    katalog = os.path.dirname(plik_presetu(slug_))
    pr = czytaj_json(plik_presetu(slug_))
    b = (pr or {}).get("budowa")
    if not b:
        raise RuntimeError("Ten styl nie jest budowany z filmu")
    if any(z.rodzaj == "styl" and z.cel == slug_ and z.status in ("czeka", "trwa") for z in ZADANIA.values()):
        raise RuntimeError("Ten styl już się buduje")
    metoda, wytyczne = os.path.join(BUDOWA, "METODA.md"), os.path.join(BUDOWA, "WYTYCZNE.md")
    poprzednie = [p["uwagi"] for p in b.get("poprawki", []) if p.get("uwagi")]
    if uwagi is None:
        tekst = (f"Zbuduj nowy styl animacji dla Montażysty. Najpierw Read całego {wytyczne}, potem całego {metoda} "
                 f"i wykonaj metodę. Cel: 1:1 ze wzorem, nie „w podobnym klimacie”.\n"
                 f"<APLIKACJA> = {APP}\nFolder stylu: {katalog}\nNazwa stylu: {pr['nazwa']}\n"
                 f"Wzór: {b['zrodlo']}\nZakres efektu we wzorze: od {b['od']} s do {b['do']} s\n"
                 f"Układ: {b['uklad']}\nCo Mikołajowi się podoba (najważniejsze):\n{b['opis'] or '(nie opisał)'}\n\n")
        if b.get("zgoda_autora"):
            tekst += ("Mikołaj ma zgodę autora wzoru na użycie jego materiału (WYTYCZNE B1): bierz tło, przedmioty i "
                      "faktury prosto z wzor/zrodlo.*, usuń z nich treść autora (napisy, obraz na ekranie, twarze) "
                      "i wstaw treść Mikołaja w to samo miejsce.\n")
        if od_nowa:
            tekst += ("To jest BUDOWA OD NOWA. Poprzednią wersję Mikołaj odrzucił jako „tanią, podrobioną wersję” wzoru "
                      "(leży w _poprzednie/, nie kopiuj jej podejścia). Wzór jest już rozłożony w wzor/ — możesz nie "
                      "pobierać go ponownie, ale obejrzyj wszystkie arkusze sam.\n")
        if poprzednie:
            tekst += "Uwagi Mikołaja do poprzedniej wersji — każda to twarda zasada:\n" + "\n".join(f"- {u}" for u in poprzednie) + "\n"
        tekst += "\nNa koniec 2–4 zdania po polsku: co zbudowałeś, co jeszcze różni się od wzoru, czego nie dało się zrobić."
    else:
        tekst = (f"Poprawki od Mikołaja do stylu „{pr['nazwa']}” (obejrzał porownanie.mp4). Najpierw Read {wytyczne} "
                 f"i {metoda} (punkt 6), potem wprowadź:\n{uwagi}\n\nPrzepuść ławkę jeszcze raz, podmień porownanie.mp4, "
                 "uzupełnij RAPORT_BUDOWY.md. Na koniec 2–3 zdania po polsku, co zmieniłeś i co jeszcze się różni.")

    def ustaw(**pola):
        zmien_preset(slug_, lambda p: p["budowa"].update(pola))
    rodzaj = "Poprawki stylu: " if uwagi is not None else ("Budowa od nowa: " if od_nowa else "Budowa stylu: ")
    z = Zadanie("", "styl", rodzaj + pr["nazwa"], slug_)

    def praca(z):
        ustaw(stan="trwa", blad=None)
        if uwagi:   # od razu, żeby krytyk znał też tę uwagę
            ustaw(poprawki=b.get("poprawki", []) + [{"czas": time.strftime("%Y-%m-%d %H:%M"), "uwagi": uwagi}])
        oceny = []
        try:
            sesja = claude_w_tle(z, tekst, cwd=katalog, katalogi=(APP, ANIM), narzedzia=("WebFetch", "Bash(yt-dlp:*)"),
                                 wznow=b.get("sesja") if uwagi is not None else None, effort="high")
            podsumowanie = z.podsumowanie
            # niezależny krytyk; poniżej progu lista różnic wraca do budującego (ta sama rozmowa)
            for runda in range(1, RUNDY_KRYTYKA + 1):
                if not os.path.exists(os.path.join(katalog, "_test", "duze")):
                    z.pisz("— Brak _test/duze (ławka nie przeszła), krytyk pominięty")
                    break
                w = krytyk(z, katalog, czytaj_json(plik_presetu(slug_)), runda)
                oceny.append({"runda": runda, "ocena": w["ocena"], "roznice": w.get("roznice", [])})
                ustaw(krytyk=oceny)
                if w["ocena"] >= PROG_KRYTYKA or runda == RUNDY_KRYTYKA or not sesja:
                    break
                z.pisz(f"— Ocena {w['ocena']}/10 < {PROG_KRYTYKA}: poprawki według krytyka")
                sesja = claude_w_tle(
                    z, f"Niezależny krytyk ocenił render obok wzoru na {w['ocena']}/10 (próg {PROG_KRYTYKA}). Różnice:\n"
                       f"{lista_roznic(w)}\n\nPopraw każdą (WYTYCZNE.md), przepuść ławkę, podmień porownanie.mp4, "
                       "dopisz do RAPORT_BUDOWY.md „Runda krytyka N”. Na koniec 2–3 zdania po polsku: co zmieniłeś, "
                       "co jeszcze się różni.",
                    cwd=katalog, katalogi=(APP, ANIM), narzedzia=("WebFetch", "Bash(yt-dlp:*)"), wznow=sesja,
                    effort="high") or sesja
                podsumowanie = z.podsumowanie
            if oceny:
                z.podsumowanie = f"{podsumowanie or ''}\n\nKrytyk: {oceny[-1]['ocena']}/10 (rund: {len(oceny)})."
        except Exception as e:
            ustaw(stan="blad", blad=str(e)[:300])
            raise
        por = os.path.join(katalog, "porownanie.mp4")
        ustaw(stan="do_oceny", sesja=sesja or b.get("sesja"),
              porownanie=por if os.path.exists(por) else None)
        if not os.path.exists(os.path.join(katalog, "szablon.html")):
            ustaw(stan="blad", blad="Claude skończył bez szablon.html")
            raise RuntimeError("Claude skończył, ale nie ma szablon.html. Zobacz log.")
    return uruchom_zadanie(z, praca)


def odloz_poprzednia_wersje(slug_):
    """Budowa od nowa: stara wersja do _poprzednie/<czas>/ (nic nie kasujemy), wzór zostaje."""
    katalog = os.path.dirname(plik_presetu(slug_))
    cel = os.path.join(katalog, "_poprzednie", time.strftime("%Y%m%d-%H%M%S"))
    for n in ("szablon.html", "_test.html", "_test", "porownanie.mp4", "RAPORT_BUDOWY.md", "_zdjecia"):
        if os.path.exists(os.path.join(katalog, n)):
            os.makedirs(cel, exist_ok=True)
            shutil.move(os.path.join(katalog, n), os.path.join(cel, n))
    return cel


# ---- scenariusze z tematu albo artykułu ------------------------------------
# Przed nagraniem: Mikołaj podaje temat albo link i wybiera scenkę (dialog dwóch postaci) albo news
# (monolog). Claude pisze na wzór jego scenariuszy z bazy „Social media scripts” i według ZASADY-…md.
# Claude w tle NIE zapisuje plików (Write w tym drzewie czeka na ręczną zgodę, gazeta 1.11 tak stanęła):
# oddaje tekst w znacznikach, a zapisuje serwer. Do bazy trafia tylko scenariusz zatwierdzony (reguła 10).

SCEN = os.path.join(APP, "scenariusze")                 # przewodniki stylu, korpus.json, szkice/
BAZA_SKRYPTOW = os.path.join(os.path.dirname(ANIM), "Social media scripts")
MD_SKRYPTY = os.path.join(BAZA_SKRYPTOW, "MD SCRIPTS ")  # tak, ze spacją na końcu
DOCX_SKRYPTY = os.path.join(BAZA_SKRYPTOW, "docx SCRIPTS")
INFO_SKRYPTY = os.path.join(BAZA_SKRYPTOW, "INFORMACJE DO FILMÓW")
ZASADY_SKRYPTOW = os.path.join(MD_SKRYPTY, "ZASADY-SCENARIUSZE-MIKOLAJ.md")
STYLE_SKRYPTOW = {"scenka": "scenka (dialog dwóch postaci)", "news": "news (monolog newsowy)"}
NARZEDZIA_SKRYPTU = ["Read", "Glob", "Grep", "WebSearch", "WebFetch"]
# Reguła 14 (3.11): fakty tylko najnowsze. Scenariusz o biletach na mundial powstał 2.11.2026, już po mundialu,
# a ten o Yamalu z artykułów z maja 2025. Claude wpisuje datę publikacji przed każdym źródłem, a serwer
# sprawdza najnowszą: starsza niż tyle dni albo brak dat = jeszcze jedno szukanie, potem ostrzeżenie w uwagach.
SWIEZOSC_DNI = 14
MIESIACE = ("stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września",
            "października", "listopada", "grudnia")
MIESIACE_EN = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
               "November", "December")


def dzis_slownie():
    d = datetime.date.today()
    return f"{d.day} {MIESIACE[d.month - 1]} {d.year} ({d.isoformat()})"


def najnowsze_zrodlo(zrodla):
    """Najnowsza data publikacji z bloku ZRODLA (data na początku linii). Daty z przyszłości to fakty, nie źródła."""
    dzis = datetime.date.today()
    daty = []
    for m in re.finditer(r"^\W*(20\d\d)-(\d\d)-(\d\d)", zrodla or "", re.M):
        try:
            d = datetime.date(*map(int, m.groups()))
        except ValueError:
            continue
        if d <= dzis:
            daty.append(d)
    return max(daty) if daty else None


def problem_swiezosci(zrodla):
    d = najnowsze_zrodlo(zrodla)
    if d is None:
        return "przy źródłach nie ma dat publikacji"
    dni = (datetime.date.today() - d).days
    return f"najnowsze źródło jest z {d.isoformat()}, czyli sprzed {dni} dni" if dni > SWIEZOSC_DNI else None


def szkic_skryptu(sid):
    if not re.fullmatch(r"[0-9a-f]{10}", sid or ""):
        raise ValueError("zły identyfikator scenariusza")
    return os.path.join(SCEN, "szkice", sid, "scenariusz.json")


def zmien_skrypt(sid, funkcja):
    with blokady["skrypt:" + sid]:
        s = czytaj_json(szkic_skryptu(sid))
        funkcja(s)
        zapisz_json(szkic_skryptu(sid), s)
        return s


def lista_skryptow():
    katalog = os.path.join(SCEN, "szkice")
    wynik = []
    for sid in os.listdir(katalog) if os.path.isdir(katalog) else []:
        s = czytaj_json(os.path.join(katalog, sid, "scenariusz.json"))
        if s:
            wynik.append({k: s.get(k) for k in ("id", "tytul", "temat", "styl", "stan", "utworzono", "zatwierdzono")})
    return sorted(wynik, key=lambda s: s["utworzono"] or "", reverse=True)


def _slowa(t):
    t = unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()
    return {w for w in re.findall(r"[a-z0-9]{4,}", t)}


def dobierz_wzory(styl, temat, ile=6):
    """Wzory stylu z korpusu: zatwierdzone i najbliższe tematem; reszta dla różnorodności."""
    korpus = [k for k in czytaj_json(os.path.join(SCEN, "korpus.json"), []) or []
              if k.get("kategoria") == styl and os.path.exists(k["plik"])]
    if not korpus:
        raise RuntimeError(f"Brak wzorów stylu {styl} w scenariusze/korpus.json")
    tw = _slowa(temat)

    def wynik(k):
        return (len(tw & _slowa(k.get("tytul", ""))) * 3 + (5 if k.get("zatwierdzony") else 0)
                + (2 if k.get("wzor") else 0))
    korpus.sort(key=wynik, reverse=True)
    return [k["plik"] for k in korpus[:ile]]


def wytnij_blok(tekst, nazwa):
    m = re.findall(rf"<<<{nazwa}>>>\s*(.*?)\s*<<<KONIEC>>>", tekst or "", re.S)
    return m[-1].strip() if m else None


FORMAT_ZRODEL = ("jedno źródło w linii, zawsze zaczynając od daty publikacji: RRRR-MM-DD | link | najważniejsze fakty "
                 "z niego; najnowsze na górze")


def prosba_o_skrypt(s):
    przewodnik = os.path.join(SCEN, f"PRZEWODNIK_{s['styl'].upper()}.md")
    wzory = dobierz_wzory(s["styl"], s["temat"])
    linki = re.findall(r"https?://\S+", s["temat"])
    d = datetime.date.today()
    miesiac = f"{MIESIACE[d.month - 1]} {d.year}"
    zrodlo = ("Artykuł(y) od Mikołaja do przeczytania przez WebFetch (cały tekst, to podstawa scenariusza):\n"
              + "\n".join(f"   {l}" for l in linki) + "\n"
              "   Sprawdź datę każdego artykułu i poszukaj, co w tej sprawie wydarzyło się później."
              if linki else "Temat podał Mikołaj bez artykułu: zbierz fakty przez WebSearch (kilka źródeł).")
    return (
        f"Napisz scenariusz krótkiego pionowego filmu (TikTok/Reels/Shorts) na kanał Mikołaja „Time for Football”.\n"
        f"Styl: {STYLE_SKRYPTOW[s['styl']]}.\n"
        f"Temat od Mikołaja: {s['temat']}\n"
        + (f"Jego uwagi: {s['uwagi']}\n" if s.get("uwagi") else "") +
        f"\nKolejno:\n"
        f"1. Read całego {ZASADY_SKRYPTOW}. To źródło prawdy: każda reguła i każda lekcja z „Czego uczę się z poprawek” "
        f"obowiązuje (bez myślników w tekście mówionym, mocny hook i końcówka, Mikołaj tnie wszystko, co nie jest "
        f"twardym faktem albo puentą).\n"
        f"2. Read całego {przewodnik} (charakter tego stylu, zebrany z jego scenariuszy).\n"
        f"3. Read tych jego scenariuszy, to wzory długości, rytmu, języka i komentarzy //:\n"
        + "\n".join(f"   - {w}" for w in wzory) + "\n"
        f"4. TYLKO NAJNOWSZE INFORMACJE, to obowiązek i priorytet (reguła 14). Dziś jest {dzis_slownie()}. "
        f"To, co pamiętasz, jest stare: z pamięci nie bierz żadnego faktu, każdy sprawdź w sieci na dziś.\n"
        f"   {zrodlo}\n"
        f"   a) Szukaj kilka razy, po polsku i po angielsku, z miesiącem w zapytaniu (np. „… {miesiac}”, "
        f"„… {MIESIACE_EN[d.month - 1]} {d.year}”). Otwieraj artykuły przez WebFetch i przy każdym sprawdź datę "
        f"publikacji.\n"
        f"   b) Podstawą są najnowsze źródła, z ostatnich dni. Starsze tylko jako tło i tylko wtedy, gdy nic nowszego "
        f"im nie przeczy. Gdy źródła się różnią, wygrywa nowsze.\n"
        f"   c) Sprawdź, czy temat jest dalej aktualny: czy wydarzenie już się odbyło, transfer doszedł do skutku albo "
        f"upadł, liczby (gole, mecze, kontrakt, ceny, tabela, powołania) się zmieniły. Jeśli temat się zestarzał, pisz "
        f"o tym, jak jest dziś, i powiedz o tym w UWAGACH.\n"
        f"   d) Fakty sprawdzaj (reguła 7). Liczby i daty tylko potwierdzone na dziś. Niepewne oznacz w tekście "
        f"[DO POTWIERDZENIA].\n"
        f"5. Napisz scenariusz w formacie jego bazy: kwestia mówiona = jeden akapit, komentarz montażowy `// …` zaraz "
        f"pod kwestią, której dotyczy (co pokazać: zdjęcie, klip, lasso itp., jak w jego wzorach). "
        + ("Scenka zostaje dialogiem dwóch postaci (reguła 6), kwestie na zmianę, bez imion przed kwestiami, jak we wzorach. "
           if s["styl"] == "scenka" else "News to monolog Mikołaja. ") +
        f"Źródeł nie wpisuj do scenariusza (lekcja 5), tylko do bloku ZRODLA.\n"
        f"6. Zanim oddasz, przeczytaj tekst jeszcze raz i popraw: żadnych myślników w kwestiach; żadnych słów z reguły 9 "
        f"(„naprawdę”, „po prostu”, „wprost”) ani powtórzeń; wytnij każde zdanie, które nie jest faktem ani puentą"
        + ("; kwestie dwóch postaci idą na zmianę, nigdy dwie kwestie tej samej osoby pod rząd" if s["styl"] == "scenka" else "")
        + ".\n\n"
        f"Nie zapisuj żadnych plików, aplikacja zapisze sama. Odpowiedz WYŁĄCZNIE tymi blokami:\n"
        f"<<<TYTUL>>>\nkrótki tytuł filmu, bez cudzysłowów\n<<<KONIEC>>>\n"
        f"<<<SCENARIUSZ>>>\n# Scenariusz: „…”\n\n…cały scenariusz…\n<<<KONIEC>>>\n"
        f"<<<ZRODLA>>>\n{FORMAT_ZRODEL}\n<<<KONIEC>>>\n"
        f"<<<UWAGI>>>\n1–3 zdania dla Mikołaja. Pierwsze: z jakiego dnia jest najnowsze źródło. Potem co jest niepewne "
        f"albo do decyzji. Bez myślników.\n<<<KONIEC>>>"
    )


def odpowiedz_claude(z, blok):
    """Odpowiedź z blokiem <<<blok>>>. Gdy ostatnia wiadomość go nie ma (bloki wcześniej, na końcu coś innego),
    cały tekst Claude'a z tego uruchomienia."""
    odp = z.podsumowanie or ""
    return odp if f"<<<{blok}>>>" in odp else "\n".join(getattr(z, "teksty", []))


def _wynik_skryptu(z, sid, zrodlo):
    odp = odpowiedz_claude(z, "SCENARIUSZ")
    tekst = wytnij_blok(odp, "SCENARIUSZ")
    if not tekst:
        raise RuntimeError("Claude nie oddał scenariusza w znacznikach <<<SCENARIUSZ>>>. Zobacz log.")

    def f(s):
        s["tekst"] = tekst
        s["tytul"] = wytnij_blok(odp, "TYTUL") or s.get("tytul") or s["temat"][:60]
        s["zrodla"] = wytnij_blok(odp, "ZRODLA") or s.get("zrodla", "")
        s["uwagi_claude"] = wytnij_blok(odp, "UWAGI") or ""
        s["wersje"].append({"czas": time.strftime("%Y-%m-%d %H:%M"), "kto": zrodlo, "tekst": tekst})
        s["stan"] = "gotowy"
        s["blad"] = None
    zmien_skrypt(sid, f)
    z.podsumowanie = f"Scenariusz gotowy: {czytaj_json(szkic_skryptu(sid))['tytul']}"


def skrypt_z_kontrola(z, sid, prosba, sesja=None):
    """Claude pisze (albo poprawia), potem serwer sprawdza daty źródeł. Stare albo bez dat: jedno dodatkowe
    szukanie w tej samej rozmowie; gdy dalej stare, ostrzeżenie trafia na początek uwag dla Mikołaja."""
    sesja = claude_w_tle(z, prosba, cwd=os.path.dirname(szkic_skryptu(sid)), katalogi=(SCEN, BAZA_SKRYPTOW),
                         uprawnienia=NARZEDZIA_SKRYPTU, wznow=sesja) or sesja
    zmien_skrypt(sid, lambda x: x.update(sesja=sesja))
    _wynik_skryptu(z, sid, "claude")
    problem = problem_swiezosci(czytaj_json(szkic_skryptu(sid)).get("zrodla"))
    if problem and sesja:
        z.pisz(f"Kontrola świeżości: {problem}. Claude szuka jeszcze raz najnowszych informacji.")
        claude_w_tle(z, f"Kontrola aplikacji: {problem}. Dziś jest {dzis_slownie()}. Reguła 14: tylko najnowsze "
                        f"informacje. Poszukaj jeszcze raz (WebSearch z bieżącym miesiącem, WebFetch, daty publikacji), "
                        f"co jest w tym temacie najnowsze, i popraw scenariusz, jeśli coś się zmieniło. Jeśli nowszych "
                        f"źródeł naprawdę nie ma, zostaw tekst i napisz to w UWAGACH. ZRODLA: {FORMAT_ZRODEL}. "
                        "Nie zapisuj plików. Odpowiedz tymi samymi blokami: TYTUL, SCENARIUSZ, ZRODLA, UWAGI.",
                     cwd=os.path.dirname(szkic_skryptu(sid)), katalogi=(SCEN, BAZA_SKRYPTOW),
                     uprawnienia=NARZEDZIA_SKRYPTU, wznow=sesja)
        _wynik_skryptu(z, sid, "claude")
        problem = problem_swiezosci(czytaj_json(szkic_skryptu(sid)).get("zrodla"))
    najnowsze = najnowsze_zrodlo(czytaj_json(szkic_skryptu(sid)).get("zrodla"))

    def f(x):
        x["najnowsze_zrodlo"] = najnowsze.isoformat() if najnowsze else None
        if problem:
            x["uwagi_claude"] = (f"⚠ Kontrola aplikacji: {problem}. Sprawdź, czy nie ma nowszych informacji. "
                                 + x.get("uwagi_claude", "")).strip()
    zmien_skrypt(sid, f)
    z.pisz(f"Kontrola świeżości: {'⚠ ' + problem if problem else 'najnowsze źródło z ' + najnowsze.isoformat()}")


def napisz_skrypt(temat, styl, uwagi=""):
    if styl not in STYLE_SKRYPTOW:
        raise ValueError("Wybierz scenkę albo news")
    if not temat.strip():
        raise ValueError("Podaj temat albo link do artykułu")
    sid = uuid.uuid4().hex[:10]
    s = {"id": sid, "temat": temat.strip(), "styl": styl, "uwagi": uwagi.strip(), "stan": "trwa", "tytul": None,
         "tekst": "", "zrodla": "", "uwagi_claude": "", "wersje": [], "sesja": None, "blad": None,
         "utworzono": time.strftime("%Y-%m-%d %H:%M"), "zatwierdzono": None}
    os.makedirs(os.path.dirname(szkic_skryptu(sid)), exist_ok=True)
    zapisz_json(szkic_skryptu(sid), s)
    z = Zadanie("", "scenariusz", f"Scenariusz ({styl}): {temat.strip()[:60]}", sid)

    def praca(z):
        try:
            skrypt_z_kontrola(z, sid, prosba_o_skrypt(s))
        except Exception as e:
            zmien_skrypt(sid, lambda x: x.update(stan="blad", blad=str(e)[:300]))
            raise
    uruchom_zadanie(z, praca)
    return sid


def zapisz_tekst_skryptu(sid, tekst):
    """Ręczne zmiany Mikołaja w oknie: osobna wersja, żeby przy zatwierdzeniu było z czym porównać."""
    def f(s):
        if tekst != s["tekst"]:
            s["tekst"] = tekst
            s["wersje"].append({"czas": time.strftime("%Y-%m-%d %H:%M"), "kto": "mikolaj", "tekst": tekst})
    return zmien_skrypt(sid, f)


def popraw_skrypt(sid, uwagi, tekst=None):
    s = czytaj_json(szkic_skryptu(sid))
    if s["stan"] == "trwa":
        raise RuntimeError("Claude jeszcze pisze ten scenariusz")
    if tekst is not None:
        s = zapisz_tekst_skryptu(sid, tekst)
    zmien_skrypt(sid, lambda x: x.update(stan="trwa", blad=None))
    przed_claude = next((w["tekst"] for w in reversed(s["wersje"]) if w["kto"] == "claude"), s["tekst"])
    z = Zadanie("", "scenariusz", f"Poprawki scenariusza: {s.get('tytul') or s['temat'][:60]}", sid)
    prosba = (f"Uwagi Mikołaja do scenariusza:\n{uwagi}\n\nObecna wersja (mógł ją zmienić ręcznie; jego zmiany "
              f"zostaw, chyba że uwagi mówią inaczej):\n<<<OBECNY>>>\n{s['tekst']}\n<<<KONIEC>>>\n\n"
              f"Popraw zgodnie z uwagami i z {ZASADY_SKRYPTOW} (popraw tylko to, o co prosi; reguła 4). "
              f"Dziś jest {dzis_slownie()}, scenariusz powstał {s['utworzono'][:10]}. Reguła 14: tylko najnowsze "
              "informacje. Każdy fakt, który dopisujesz albo zmieniasz, sprawdź w sieci na dziś. Jeśli od napisania "
              "minął co najmniej dzień, sprawdź też, czy fakty w tekście są dalej aktualne, i powiedz w UWAGACH, co się "
              f"zmieniło. ZRODLA: {FORMAT_ZRODEL}. "
              "Nie zapisuj plików. Odpowiedz tymi samymi blokami co wcześniej: TYTUL, SCENARIUSZ, ZRODLA, UWAGI.")

    def praca(z):
        try:
            if s.get("sesja"):
                skrypt_z_kontrola(z, sid, prosba, sesja=s["sesja"])
            else:   # bez rozmowy (np. błąd przy pierwszym pisaniu): od nowa z uwagami
                skrypt_z_kontrola(z, sid, prosba_o_skrypt({**s, "uwagi": (s.get("uwagi", "") + "\n" + uwagi).strip()}))
            zmien_skrypt(sid, lambda x: x.update(poprawki=x.get("poprawki", []) + [uwagi]))
            po = czytaj_json(szkic_skryptu(sid))
            wnioski_z_poprawek(po, przed_claude, po["tekst"], uwagi=uwagi,
                               reczne=s["tekst"] if s["tekst"].strip() != przed_claude.strip() else None)
        except Exception as e:
            zmien_skrypt(sid, lambda x: x.update(stan="gotowy" if x.get("tekst") else "blad", blad=str(e)[:300]))
            raise
    uruchom_zadanie(z, praca)
    return sid


def _nazwa_pliku_skryptu(tytul):
    t = unicodedata.normalize("NFKD", tytul.replace("ł", "l").replace("Ł", "L")).encode("ascii", "ignore").decode()
    t = re.sub(r'[\\/:*?"<>|„”“]', "", t).strip(" .")
    return f"Scenariusz - {t[:90] or 'bez tytulu'}"


def _docx_z_tekstu(tekst, cel):
    """docx przez textutil (macOS): kwestie zwykłym tekstem, komentarze // kursywą na niebiesko (#8170FF)."""
    akapity = []
    for linia in tekst.splitlines():
        if not linia.strip():
            continue
        if linia.startswith("# "):
            akapity.append(f"<h1>{html.escape(linia[2:])}</h1>")
        elif linia.lstrip().startswith("//"):
            akapity.append(f'<p><i style="color:#8170FF;font-style:italic">{html.escape(linia.strip())}</i></p>')
        else:
            akapity.append(f"<p>{html.escape(linia)}</p>")
    tmp = cel + ".html"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write('<html><head><meta charset="utf-8"></head><body style="font-family:Arial;font-size:12px">'
                + "\n".join(akapity) + "</body></html>")
    try:
        subprocess.run(["textutil", "-convert", "docx", "-output", cel, tmp], check=True, capture_output=True)
    finally:
        os.remove(tmp)
    # textutil przelicza kolor przez profil barw (#8170FF → #6D53FF): przywróć dokładny kolor z ZASAD
    with zipfile.ZipFile(cel) as z:
        pliki = {n: z.read(n) for n in z.namelist()}
    pliki["word/document.xml"] = pliki["word/document.xml"].replace(b'w:val="6D53FF"', b'w:val="8170FF"')
    with zipfile.ZipFile(cel, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in pliki.items():
            z.writestr(n, d)


def zatwierdz_skrypt(sid, tekst):
    """Reguły 10–12: nagłówek ✅, .md do MD SCRIPTS, .docx do docx SCRIPTS, źródła do INFORMACJE DO FILMÓW.
    Reguła 13: gdy Mikołaj zmieniał tekst Claude'a, Claude w tle wypisuje lekcje do ZASADY."""
    s = zapisz_tekst_skryptu(sid, tekst)
    if s["stan"] == "trwa":
        raise RuntimeError("Claude jeszcze pisze ten scenariusz")
    dzis = time.strftime("%Y-%m-%d")
    if s.get("pliki"):     # zatwierdzony drugi raz (po zmianach): nadpisz te same pliki, bez kopii _2
        md = s["pliki"]["md"]
    else:
        md = wolna_sciezka(MD_SKRYPTY, _nazwa_pliku_skryptu(s.get("tytul") or s["temat"]) + ".md")
    nazwa = os.path.splitext(os.path.basename(md))[0]           # ta sama nazwa w obu folderach (reguła 11)
    tresc = f"# ✅ ZATWIERDZONE przez Mikołaja ({dzis})\n\n{tekst.strip()}\n"
    with open(md, "w", encoding="utf-8") as f:
        f.write(tresc)
    docx = os.path.join(DOCX_SKRYPTY, nazwa + ".docx")
    _docx_z_tekstu(tresc, docx)
    info = None
    if s.get("zrodla"):
        os.makedirs(INFO_SKRYPTY, exist_ok=True)
        info = (s.get("pliki") or {}).get("informacje") or wolna_sciezka(INFO_SKRYPTY, f"INFORMACJE - {(s.get('tytul') or s['temat'])[:80]}.docx".replace("/", "-"))
        _docx_z_tekstu(f"# Informacje: {s.get('tytul') or s['temat']}\n\nTemat: {s['temat']}\n\n{s['zrodla']}", info)
    korpus_p = os.path.join(SCEN, "korpus.json")
    korpus = [k for k in czytaj_json(korpus_p, []) or [] if k.get("plik") != md]
    korpus.append({"plik": md, "zrodlo": "aplikacja", "tytul": s.get("tytul"), "kategoria": s["styl"],
                   "forma": "dialog" if s["styl"] == "scenka" else "monolog", "wzor": True, "zatwierdzony": True,
                   "slowa": len(tekst.split())})
    zapisz_json(korpus_p, korpus)
    zmien_skrypt(sid, lambda x: x.update(stan="zatwierdzony", zatwierdzono=time.strftime("%Y-%m-%d %H:%M"),
                                         pliki={"md": md, "docx": docx, "informacje": info}))
    ostatni_claude = next((w["tekst"] for w in reversed(s["wersje"]) if w["kto"] == "claude"), None)
    if ostatni_claude and ostatni_claude.strip() != tekst.strip():
        wnioski_z_poprawek(s, ostatni_claude, tekst)
    return {"md": md, "docx": docx, "informacje": info}


def wnioski_z_poprawek(s, przed, po, uwagi=None, reczne=None):
    """Reguła 13: każda poprawka Mikołaja uczy. Po „Popraw” (uwagi słowami) i przy zatwierdzeniu po ręcznych
    zmianach Claude w tle wypisuje lekcje na przyszłe scenariusze, a serwer dopisuje je razem z jego słowami
    do „Czego uczę się z poprawek” w ZASADY. prosba_o_skrypt czyta ten plik przed każdym nowym scenariuszem."""
    tytul = s.get("tytul") or s["temat"][:60]
    z = Zadanie("", "wnioski", f"Nauka z poprawek: {tytul}", s["id"])
    co = []
    if uwagi:
        co.append(f"Uwagi Mikołaja słowami (to najważniejsze):\n<<<UWAGI>>>\n{uwagi}\n<<<KONIEC>>>")
    co.append(f"Wersja Claude'a przed poprawką:\n<<<PRZED>>>\n{przed}\n<<<KONIEC>>>")
    if reczne:
        co.append(f"Wersja po ręcznych zmianach Mikołaja w tekście:\n<<<RECZNE>>>\n{reczne}\n<<<KONIEC>>>")
    co.append(f"{'Nowa wersja po poprawce' if uwagi else 'Wersja zatwierdzona przez Mikołaja'}:\n"
              f"<<<PO>>>\n{po}\n<<<KONIEC>>>")
    prosba = (f"Mikołaj poprawił scenariusz „{tytul}” (styl {s['styl']}). Reguła 13 w {ZASADY_SKRYPTOW}: z każdej "
              "jego poprawki uczysz się pisać lepiej. Read najpierw cały ten plik, zwłaszcza reguły i sekcję „Czego "
              "uczę się z poprawek Mikołaja”, żeby nie powtarzać lekcji, które już tam są.\n\n"
              + "\n\n".join(co) +
              "\n\nWypisz lekcje na PRZYSZŁE scenariusze: co mu się nie podobało, czego chce zamiast tego i jak "
              "tego unikać następnym razem. Uogólniaj (np. „końcówka ma być krótka, jedna puenta”), a szczegół "
              "tematu podaj tylko jako przykład. Gdy uwaga powtarza lekcję albo regułę, która już jest, napisz to "
              "jednym zdaniem i dodaj, że to powtórka (powtórki pokazują, czego pilnować najmocniej). Bez myślników.\n"
              "Nie zapisuj plików. Odpowiedz tylko blokiem:\n<<<WNIOSKI>>>\n1. **Krótka lekcja.** Co zmienił albo "
              "powiedział (krótki cytat). **Wniosek:** jak pisać od teraz.\n<<<KONIEC>>>\n"
              "Jeśli zmiany są tylko kosmetyczne i nie uczą niczego nowego, oddaj pusty blok.")

    def praca(z):
        claude_w_tle(z, prosba, cwd=os.path.dirname(szkic_skryptu(s["id"])), katalogi=(BAZA_SKRYPTOW,),
                     uprawnienia=["Read"], poziom="latwe")
        wnioski = wytnij_blok(odpowiedz_claude(z, "WNIOSKI"), "WNIOSKI")
        if not wnioski and not uwagi:
            z.podsumowanie = "Poprawki kosmetyczne, bez nowych wniosków."
            return
        cytat = ("> Uwagi Mikołaja: „" + " ".join(uwagi.split()) + "”\n\n") if uwagi else ""
        wpis = (f"### {time.strftime('%Y-%m-%d')} — scenariusz „{tytul}” (z aplikacji, "
                f"{'poprawka' if uwagi else 'zmiany przed zatwierdzeniem'})\n\n{cytat}"
                f"{wnioski or 'Bez nowych lekcji (poprawka kosmetyczna).'}\n\n")
        with blokady["zasady-skryptow"]:
            zasady = open(ZASADY_SKRYPTOW, encoding="utf-8").read()
            znak = "## Format zapisu scenariuszy"
            zasady = zasady.replace(znak, wpis + znak, 1) if znak in zasady else zasady.rstrip() + "\n\n" + wpis
            with open(ZASADY_SKRYPTOW, "w", encoding="utf-8") as f:
                f.write(zasady)
        zmien_skrypt(s["id"], lambda x: x.update(nauczone=x.get("nauczone", 0) + 1))
        z.podsumowanie = ("Wnioski z poprawek dopisane do ZASADY-SCENARIUSZE-MIKOLAJ.md:\n" + wnioski if wnioski
                          else "Uwagi zapisane w ZASADY-SCENARIUSZE-MIKOLAJ.md, bez nowych lekcji.")
    uruchom_zadanie(z, praca)


def skrypt_dla_przegladarki(sid):
    s = czytaj_json(szkic_skryptu(sid))
    zad = [z for z in ZADANIA.values() if z.rodzaj == "scenariusz" and z.cel == sid]
    z = max(zad, key=lambda z: z.start) if zad else None
    s["zadanie"] = z.jako_dict() if z else None
    nauka = [z for z in ZADANIA.values() if z.rodzaj == "wnioski" and z.cel == sid]
    s["nauka"] = max(nauka, key=lambda z: z.start).status if nauka else None
    return s


# ---- ręczne cięcia po montażu (bez Claude'a) -------------------------------
# Mikołaj zaznacza słowa w transkrypcji po montażu, a aplikacja sama wycina je z planu
# i przebudowuje podgląd. Claude nie jest do tego potrzebny, więc jest od razu.

def _usun_slowa_z_frazy(fraza, x, y):
    """Fraza = lista [słowo, czas, (kolor)], "/" (nowa linia) i ustawień (dict)."""
    zostaje = [e for e in fraza if not (isinstance(e, list) and x <= e[1] < y)]
    wynik = []
    for e in zostaje:
        if e == "/" and (not wynik or wynik[-1] == "/" or not any(isinstance(w, list) for w in wynik)):
            continue
        wynik.append(e)
    while wynik and wynik[-1] == "/":
        wynik.pop()
    return wynik if any(isinstance(e, list) for e in wynik) else None


def wytnij_z_planu(plan, x, y, przez_przebitki=False):
    """Usuwa z planu przedział [x, y) czasu planu: segmenty są przycinane albo dzielone,
    słowa znikają z napisów, a zdjęcia i dźwięki z tego miejsca przesuwają się za cięcie.
    przez_przebitki: krótka cisza bez słów (wytnij_pauzy) może leżeć pod animacją; jej znaczniki
    {{t:…}} z wyciętej ciszy zbuduj_rolke.py przesuwa na cięcie."""
    for i, pb in enumerate(plan.get("przebitki", []), 1):
        if pb["od"] < y and pb["do"] > x:
            if not przez_przebitki:
                raise RuntimeError("W tym miejscu leci animacja B-roll. Takie cięcie zrób przez „Popraw” "
                                   "(Claude dopasuje animację)")
            if x <= pb["od"] < y:
                pb["od"] = round(y, 3)
            if x < pb["do"] <= y:
                pb["do"] = round(x, 3)
    segmenty = []
    for s in plan["segmenty"]:
        if s["do"] <= x or s["od"] >= y:
            segmenty.append(s)
            continue
        kadry = sorted(s.get("kadry") or [[s["od"], 1.0]])
        if x - s["od"] >= 0.12:
            segmenty.append({**s, "do": round(x, 3), "kadry": [k for k in kadry if k[0] < x] or kadry[:1]})
        if s["do"] - y >= 0.12:
            przed = [k for k in kadry if k[0] <= y]
            po = ([[round(y, 3), przed[-1][1]]] if przed else []) + [k for k in kadry if k[0] > y]
            segmenty.append({**s, "od": round(y, 3), "kadry": po or [[round(y, 3), 1.0]]})
    if not segmenty:
        raise RuntimeError("Po tym cięciu nie zostałoby nic z filmu")
    plan["segmenty"] = sorted(segmenty, key=lambda s: s["od"])
    if "frazy" in plan:
        plan["frazy"] = [f for f in (_usun_slowa_z_frazy(f, x, y) for f in plan["frazy"]) if f]
    for fr in plan.get("frazy_edytorskie", []):
        for ln in fr.get("linie", []):
            if "slowa" in ln:
                ln["slowa"] = [w for w in ln["slowa"] if not x <= w[1] < y]
            if "od" in ln and x <= ln["od"] < y:
                ln["od"] = round(y, 3)
        fr["linie"] = [ln for ln in fr.get("linie", []) if ln.get("slowa") or ln.get("tekst")]
    if "frazy_edytorskie" in plan:
        plan["frazy_edytorskie"] = [fr for fr in plan["frazy_edytorskie"] if fr["linie"]]
    for d in plan.get("zdjecia", []):
        if x <= d["od"] < y:
            d["od"] = round(y, 3)
        if x < d["do"] <= y:
            d["do"] = round(x, 3)
    plan["zdjecia"] = [d for d in plan.get("zdjecia", []) if d["do"] > d["od"]]
    for d in plan.get("dzwieki", []):
        if x <= d["od"] < y:
            d["od"] = round(y, 3)
    ob = plan.get("obserwuj")
    if ob:
        for k in ("od", "klik"):
            if k in ob and x <= ob[k] < y:
                ob[k] = round(y, 3)


# 3.11 (JESUS): „po »dzisiaj nie żyje« strasznie długa pauza”. Instrukcja każe Claude'owi wycinać pauzy
# > 0,35 s (SKILL.md §3), ale nic tego nie pilnowało: w filmie zostało 9 takich pauz (0,39–0,70 s).
# Teraz aplikacja wycina je sama przed każdym renderem podglądu, w ciszy zmierzonej w dźwięku klipu,
# i zostawia ~0,07 s (pamięć: „zamuła” to cisza między kwestiami).
PAUZA_MAX = 0.30      # tyle ciszy w DŹWIĘKU (transkrypcja zaniża przerwy: końce słów są za późno)
PRZERWA_SLOW = 0.15   # przerwa między słowami, od której mierzymy dźwięk
# 4.11 (FOCUS, po angielsku): „bardzo często ucinałeś końcówki”. Ciche końcówki słów (s, t, wydech) liczyły się
# jako cisza i cięcie wypadało 0,04 s po nich. Teraz zostaje 0,10 s po dźwięku i nigdy mniej niż 0,08 s
# po końcu słowa z transkrypcji, czyli razem ~0,15 s pauzy zamiast ~0,07 s.
ZOSTAW_PO, ZOSTAW_PRZED = 0.10, 0.05
PO_SLOWIE = 0.08
KONIEC_ZAPAS = 0.15   # tyle po ostatnim słowie ujęcia, zanim przyjdzie cięcie (dopelnij_konce)
POCZATEK_ZAPAS = 0.07 # tyle przed pierwszym słowem: dźwięk rusza 0,02–0,04 s przed czasem z transkrypcji
                      # (4.11 PZPN: „I powiem”, „Ale jedno” zaczynały się od uciętego pierwszego dźwięku)
# Rozmowa dwóch osób (scenka, styl „Rozmowa”): 5.11 UCL, „przerwy pomiędzy klipami są za długie, to ma być
# bardziej dynamicznie montowane”. Przy zapasach jak wyżej na każdej zmianie mówiącego było 0,25–0,31 s ciszy.
# Tu: 0,05 s po końcu dźwięku i 0,03 s przed pierwszym słowem (~0,1 s), i końce są też SKRACANE do dźwięku.
ROZMOWA_PO, ROZMOWA_PRZED = 0.05, 0.03


def tempo_rozmowy(plan, hf):
    """Film-rozmowa: plan ma "tempo": "rozmowa" albo którakolwiek przebitka jest w stylu „Rozmowa”."""
    if plan.get("tempo") == "rozmowa":
        return True
    for pb in plan.get("przebitki", []):
        try:
            with open(os.path.join(hf, pb["html"]), encoding="utf-8") as f:
                if "STYL „ROZMOWA”" in f.read(400):
                    return True
        except OSError:
            pass
    return False


def cisza_miedzy(plik, a, b):
    """Najdłuższa cisza w [a, b] (czas pliku) według głośności w oknach 10 ms → (od, do) albo None."""
    import numpy as np
    # z zapasem 0,3 s na słowa obok: próg liczony od głośności mowy, nie samej ciszy (3.11: oddech
    # 30 dB pod mową rozbijał ciszę na kawałki i zostawało 0,38 s pauzy)
    t0 = max(a - 0.3, 0)
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t0:.3f}", "-t", f"{b - t0 + 0.3:.3f}",
                        "-i", plik, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True)
    x = np.frombuffer(r.stdout, np.int16).astype(np.float64)
    okno = 160
    if len(x) < okno * 5:
        return None
    db = 20 * np.log10(np.sqrt(np.mean(x[:len(x) // okno * okno].reshape(-1, okno) ** 2, axis=1)) + 1e-9)
    prog = max(np.percentile(db, 10) + 8, np.percentile(db, 95) - 28)
    cicho = db < prog
    # przerwy w ciszy krótsze niż 40 ms (trzask, oddech) nie dzielą jej
    i0, i1 = int((a - 0.05 - t0) / 0.01), int((b + 0.05 - t0) / 0.01)
    for i in range(max(i0, 1), min(i1, len(cicho) - 4)):
        if not cicho[i] and cicho[i - 1] and cicho[i + 1:i + 5].any():
            j = i + 1 + int(np.argmax(cicho[i + 1:i + 5]))
            cicho[i:j] = True
    najd, start = None, None
    for i in range(max(i0, 0), min(i1, len(cicho)) + 1):
        if i < min(i1, len(cicho)) and cicho[i]:
            start = i if start is None else start
        elif start is not None:
            if najd is None or i - start > najd[1] - najd[0]:
                najd = (start, i)
            start = None
    return None if najd is None else (round(t0 + najd[0] * 0.01, 3), round(t0 + najd[1] * 0.01, 3))


def wytnij_pauzy(z, folder):
    """Pauzy między słowami dłuższe niż PAUZA_MAX → cięcie w planie. Zwraca liczbę cięć."""
    with blokady[folder]:
        p = wczytaj(folder)
        for k in p["klipy"]:
            k["slowa"] = slowa_klipu(folder, k)
        montaz = montaz_projektu(folder, p)
        sciezka = sciezka_planu(folder)
        plan = czytaj_json(sciezka)
        if not montaz or not plan:
            return 0
        seg = sorted(plan["segmenty"], key=lambda s: s["od"])
        hf = os.path.dirname(sciezka)
        ciecia = []
        sl = montaz["slowa"]
        for w1, w2 in zip(sl, sl[1:]):
            if w1["n"] != w2["n"] or w2["s"] - w1["e"] <= PRZERWA_SLOW:
                continue
            s = seg[w1["n"]]
            # 5.12 (GETAFE Siłownia 2: „jak skoczę na boks, widać, że jest coś pocięte… chcę, żeby skok był
            # płynny”): cisza w ujęciu z ćwiczeniem to akcja, nie pauza. Segment z "bez_ciecia_pauz" zostaje cały.
            if s.get("bez_ciecia_pauz"):
                continue
            prz = s.get("przesuniecie", 0)
            plik = os.path.normpath(os.path.join(hf, s.get("zrodlo", plan.get("zrodlo", ""))))
            c = cisza_miedzy(plik, w1["e"] - prz, w2["s"] - prz)
            if not c:
                continue
            x = round(max(c[0] + prz + ZOSTAW_PO, w1["e"] + PO_SLOWIE), 3)
            y = round(c[1] + prz - ZOSTAW_PRZED, 3)
            if c[1] - c[0] > PAUZA_MAX and y - x >= 0.1:
                ciecia.append((x, y, w1["t"], w2["t"], w2["s"] - w1["e"]))
        if not ciecia:
            return 0
        for x, y, *_ in sorted(ciecia, reverse=True):
            wytnij_z_planu(plan, x, y, przez_przebitki=True)
        zapisz_json(sciezka, plan)
    for x, y, a, b, d in ciecia:
        z.pisz(f"  ✂ pauza {d:.2f} s między „{a}” a „{b}”: wycięte {y - x:.2f} s")
    return len(ciecia)


def koniec_mowy(plik, t, do_max=0.8, zapas=0.12, od_slowa=None):
    """Gdzie naprawdę cichnie mowa po czasie t (czas pliku). 4.11 (FOCUS, „what a fantastic student”):
    transkrypcja przesunęła słowa, „student” brzmiał w 3,6–4,1 s, a wg czasów słów zdanie kończyło się
    na 3,6 s, więc cięcie wypadło w środku słowa. Jeśli w t jest jeszcze mowa, zwraca chwilę, w której
    głośność spada do ciszy (próg jak w cisza_miedzy) na 200 ms, plus 0,12 s."""
    import numpy as np
    t0 = max(t - 1.5, 0)
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t0:.3f}", "-t", f"{t - t0 + do_max:.3f}", "-i", plik,
                        "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True)
    x = np.frombuffer(r.stdout, np.int16).astype(np.float64)
    okno = 160
    if len(x) < okno * 20:
        return t
    db = 20 * np.log10(np.sqrt(np.mean(x[:len(x) // okno * okno].reshape(-1, okno) ** 2, axis=1)) + 1e-9)
    prog = max(np.percentile(db, 10) + 8, np.percentile(db, 95) - 28)
    # cisza = co najmniej 200 ms pod progiem; krótsze dołki to zwarcie przed spółgłoską („s|tudent”).
    # Koniec = początek PIERWSZEJ takiej ciszy + 0,12 s: dalej może być już cudzy głos (4.11 FOCUS:
    # po „access to my screen again” krzyk w tle, a sprawdzanie od starego końca ujęcia wciągnęło go).
    # 200 ms, bo ciche „s” razem ze zwarciem przed „t” trwało w „student” 170 ms
    # szukamy od 0,15 s przed końcem słowa: cisza po „again” zaczęła się wcześniej, niż mówi transkrypcja
    i0 = int((t - t0) / 0.01)
    start = max(i0 - 15, 0)
    for i in range(start, len(db) - 20):
        if (db[i:i + 20] < prog).all():
            if i == start and od_slowa is not None:
                # 10.11 (KRAKÓW, „po pierwszej kwestii jest jakaś taka duża przerwa”): transkrypcja dała
                # „zachować” do 37,9 s, a mowa cichła w 37,46 s, więc zostawało pół sekundy ciszy. Gdy cisza
                # trwa już na początku szukania, cofamy się do prawdziwego końca słowa (nie przed jego start),
                # potem do wybrzmienia (podłoga szumu + 8 dB) i dajemy zapas, najmniej 0,12 s (końcówek nie ucinać).
                lo = max(int((od_slowa + 0.1 - t0) / 0.01), 0)
                j = i
                while j > lo and db[j - 1] < prog:
                    j -= 1
                podloga = np.percentile(db, 10) + 8
                k = j
                while k < i0 and db[k] >= podloga:
                    k += 1
                return round(min(t + min(0.08, zapas), t0 + k * 0.01 + max(zapas, 0.12)), 3)
            return round(t + min(0.08, zapas), 3) if i <= i0 + 1 else round(t0 + i * 0.01 + zapas, 3)
    return round(t + do_max, 3)


def glosnosc_pliku(plik, od, do):
    """Głośność w dB co 10 ms w [od, do] czasu pliku i próg mowy (jak w koniec_mowy). Zwraca (t0, db, prog)."""
    import numpy as np
    t0 = max(od - 1.0, 0)
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t0:.3f}", "-t", f"{do - t0 + 1.0:.3f}", "-i", plik,
                        "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True)
    x = np.frombuffer(r.stdout, np.int16).astype(np.float64)
    okno = 160
    if len(x) < okno * 10:
        return None
    db = 20 * np.log10(np.sqrt(np.mean(x[:len(x) // okno * okno].reshape(-1, okno) ** 2, axis=1)) + 1e-9)
    return t0, db, max(np.percentile(db, 10) + 8, np.percentile(db, 95) - 24)


def dopasuj_ciecia_do_dzwieku(plan, seg, po_pliku, pierwsze, ostatnie, katalog):
    """9.11 (BLOKOWANIE GIER, „ucinasz słowa”): transkrypcja dała „gier” 0,05 s (185,61–185,66), a słowo
    brzmiało do 185,81, więc cięcie wypadło w środku słowa; „Bo” zaczynało się przed początkiem ujęcia.
    Rusza TYLKO cięcie, które wypada w głośnym miejscu. Kierunek z dźwięku: jeśli między ostatnim słowem
    ujęcia a cięciem jest już dołek (≥ 30 ms ciszy), głośne miejsce to NASTĘPNE słowo → cięcie wraca do
    dołka; jeśli nie ma, to wciąż NASZE słowo → cięcie idzie naprzód do pierwszego dołka (najwyżej 0,35 s).
    Początek ujęcia tak samo, w lustrze. Nigdy na sąsiednie ujęcie planu. Zwraca liczbę zmian."""
    zmiany = 0
    for n, s in enumerate(seg):
        k = po_pliku.get(os.path.basename(s.get("zrodlo", plan.get("zrodlo", ""))))
        plik = os.path.normpath(os.path.join(katalog, s.get("zrodlo", plan.get("zrodlo", ""))))
        if not k or not os.path.exists(plik) or s.get("reczne_granice"):
            continue
        prz = s.get("przesuniecie", 0)
        for koniec in (True, False):
            w = ostatnie.get(n) if koniec else pierwsze.get(n)
            if not w:
                continue
            c = (s["do"] if koniec else s["od"]) - prz
            g = glosnosc_pliku(plik, c - 0.5, c + 0.5)
            if not g:
                continue
            t0, db, prog = g
            ix = lambda t: int(round((t - t0) / 0.01))
            cisza = lambda i: 0 <= i and i + 3 <= len(db) and (db[i:i + 3] < prog).all()
            ic = ix(c)
            if ic >= len(db) or not (db[max(ic - 1, 0):ic + 2] >= prog).any():
                continue                                   # cięcie w ciszy: dobrze
            if koniec:
                slowo = ix(w["s"] - prz + 0.05)            # dołek między startem ostatniego słowa a cięciem?
                przed = [i for i in range(max(slowo, ic - 35), ic - 2) if cisza(i)]
                if przed:
                    nowy = t0 + (przed[-1] + 2) * 0.01     # koniec tego dołka, tuż przed następnym słowem
                else:
                    # naprzód do najcichszego miejsca w 0,25 s (dołek między słowami bywa płytki, nie do progu)
                    okno = list(range(ic + 1, min(ic + 26, len(db))))
                    if not okno:
                        continue
                    i_min = min(okno, key=lambda i: db[i])
                    if db[i_min] > db[ic] - 8:
                        continue
                    nowy = t0 + i_min * 0.01               # w najcichszym miejscu po naszym słowie
            else:
                slowo = ix(w["s"] - prz - 0.03)            # dołek między cięciem a startem pierwszego słowa?
                za = [i for i in range(ic + 1, min(slowo, ic + 35)) if cisza(i)]
                if za:
                    nowy = t0 + (za[0] + 1) * 0.01         # w dołku, przed naszym słowem
                else:
                    okno = list(range(max(ic - 12, 0), ic))   # 0,12 s: dalej bywa dołek W poprzednim słowie
                    if not okno:
                        continue
                    i_min = min(okno, key=lambda i: db[i])
                    if db[i_min] > db[ic] - 8:
                        continue
                    nowy = t0 + i_min * 0.01               # w najcichszym miejscu przed naszym słowem
            cel = round(nowy + prz, 3)
            if koniec and n + 1 < len(seg):
                cel = min(cel, seg[n + 1]["od"] - 0.01)
            if not koniec:
                cel = max(cel, prz, seg[n - 1]["do"] + 0.01 if n else prz)
            stare = s["do"] if koniec else s["od"]
            if abs(cel - stare) > 0.015:
                pole = "do" if koniec else "od"
                for pb in plan.get("przebitki", []):
                    if abs(pb[pole] - stare) < 0.02:
                        pb[pole] = cel
                s[pole] = cel
                zmiany += 1
    return zmiany


def dopelnij_konce(z, folder):
    """Ujęcie kończy się co najmniej KONIEC_ZAPAS po swoim ostatnim słowie (4.11, FOCUS: 63 ze 147 ujęć
    kończyło się mniej niż 0,06 s po słowie, część nawet przed jego końcem). Wydłużamy tylko koniec, nigdy
    do następnego słowa tego klipu i nigdy na następne ujęcie planu."""
    with blokady[folder]:
        p = wczytaj(folder)
        for k in p["klipy"]:
            k["slowa"] = slowa_klipu(folder, k)
        montaz = montaz_projektu(folder, p)
        sciezka = sciezka_planu(folder)
        plan = czytaj_json(sciezka)
        if not montaz or not plan:
            return 0
        seg = sorted(plan["segmenty"], key=lambda s: s["od"])
        po_pliku = {os.path.basename(k["plik"]): k for k in p["klipy"]}
        ostatnie, pierwsze = {}, {}
        for w in montaz["slowa"]:
            ostatnie[w["n"]] = w
            pierwsze.setdefault(w["n"], w)
        n_zmian, dodane = 0, 0.0
        rozmowa = tempo_rozmowy(plan, os.path.dirname(sciezka))
        zapas_przed = ROZMOWA_PRZED if rozmowa else POCZATEK_ZAPAS
        # początki: ujęcie startuje POCZATEK_ZAPAS przed pierwszym słowem, nigdy na poprzednim słowie
        # tego klipu ani na poprzednim ujęciu planu; przebitka, która startowała z ujęciem, startuje razem z nim
        for n, s in enumerate(seg):
            w = pierwsze.get(n)
            k = po_pliku.get(os.path.basename(s.get("zrodlo", plan.get("zrodlo", ""))))
            # 1.12 (ZASADY GETAFE): granice zmierzone ręcznie w dźwięku („zasada|myślę” bez ciszy między słowami)
            if not w or not k or s.get("reczne_granice"):
                continue
            prz = s.get("przesuniecie", 0)
            cel = w["s"] - zapas_przed
            wczesniej = [x["e"] + prz for x in k["slowa"] if x["e"] + prz < w["s"] - 0.01]
            if wczesniej:
                cel = max(cel, max(wczesniej) + 0.06)
            cel = max(cel, prz)
            if n:
                cel = max(cel, seg[n - 1]["do"] + 0.01)
            if cel < s["od"] - 0.01:
                stare = s["od"]
                for pb in plan.get("przebitki", []):
                    if 0 <= pb["od"] - stare < 0.25:
                        pb["od"] = round(cel, 3)
                dodane += stare - cel
                s["od"] = round(cel, 3)
                n_zmian += 1
            elif rozmowa and cel > s["od"] + 0.01:
                # rozmowa: za długi wstęp przed pierwszym słowem też skracamy; przebitka startuje z ujęciem
                stare = s["od"]
                for pb in plan.get("przebitki", []):
                    if stare - 0.01 <= pb["od"] < cel:
                        pb["od"] = round(cel, 3)
                dodane -= cel - stare
                s["od"] = round(cel, 3)
                n_zmian += 1
        for n, s in enumerate(seg):
            w = ostatnie.get(n)
            k = po_pliku.get(os.path.basename(s.get("zrodlo", plan.get("zrodlo", ""))))
            if not w or not k or s.get("reczne_granice"):
                continue
            prz = s.get("przesuniecie", 0)
            cel = w["e"] + KONIEC_ZAPAS
            plik = os.path.normpath(os.path.join(os.path.dirname(sciezka), s.get("zrodlo", plan.get("zrodlo", ""))))
            if os.path.exists(plik):
                # koniec z dźwięku, liczony od końca ostatniego słowa: zdanie wybrzmiewa do pierwszej ciszy
                # (też gdy transkrypcja przesunęła słowa), ale nic po niej nie wchodzi
                km = koniec_mowy(plik, w["e"] - prz, zapas=ROZMOWA_PO if rozmowa else 0.12, od_slowa=w["s"] - prz) + prz
                # km wcześniej niż koniec słowa z transkrypcji = dźwięk pokazał, że słowo skończyło się wcześniej
                # (10.11 KRAKÓW); wtedy wierzymy dźwiękowi, nie transkrypcji
                cel = km if km < w["e"] - 0.05 else max(w["e"] + 0.04, km)
            nast = [x["s"] + prz for x in k["slowa"] if x["s"] + prz > w["e"] + 0.01]
            if nast:
                cel = min(cel, min(nast) - 0.06)
            if k.get("dlugosc"):
                cel = min(cel, k["dlugosc"] + prz - 0.02)
            if n + 1 < len(seg):
                cel = min(cel, seg[n + 1]["od"] - 0.01)
            if rozmowa:
                # 3.12 (SECRET BALL, puenta-grafika bez głosu): cisza po ostatnim słowie była zostawiona
                # POD przebitkę, która w niej startuje. Przycięcie do ROZMOWA_PO wyrzucało przebitkę poza
                # film („przebitka 6 poza wyciętymi segmentami”) i podgląd się nie budował.
                for pb in plan.get("przebitki", []):
                    if cel - 0.01 <= pb["od"] < s["do"] - 0.01:
                        cel = max(cel, min(pb["do"], s["do"]))
            if cel > s["do"] + 0.01:
                dodane += cel - s["do"]
                s["do"] = round(cel, 3)
                n_zmian += 1
            elif rozmowa and cel < s["do"] - 0.01:
                # rozmowa: cisza po ostatnim słowie skrócona do ROZMOWA_PO; przebitka kończy się z ujęciem
                for pb in plan.get("przebitki", []):
                    if pb["od"] < cel < pb["do"] <= s["do"] + 0.01:
                        pb["do"] = round(cel, 3)
                dodane -= s["do"] - cel
                s["do"] = round(cel, 3)
                n_zmian += 1
        # 9.11 (BLOKOWANIE GIER, „ucinasz słowa”): na koniec każde cięcie do prawdziwej ciszy w dźwięku
        n_dzwiek = dopasuj_ciecia_do_dzwieku(plan, seg, po_pliku, pierwsze, ostatnie, os.path.dirname(sciezka))
        n_zmian += n_dzwiek
        # 4.11 (PZPN): animacja kończyła się w starym końcu ujęcia, więc przez 0,15 s migała twarz,
        # a w Division na końcu filmu góra była czarna. Przebitka, która kończy się mniej niż 0,25 s
        # przed końcem swojego ujęcia, trwa do jego końca (krótszy błysk twarzy nigdy nie jest zamierzony).
        n_przeb = 0
        for pb in plan.get("przebitki", []):
            s = next((x for x in seg if x["od"] < pb["do"] <= x["do"]), None)
            if s and 0.005 < s["do"] - pb["do"] < 0.25:
                pb["do"] = s["do"]
                n_przeb += 1
        if n_zmian or n_przeb:
            zapisz_json(sciezka, plan)
    if n_zmian:
        z.pisz(f"  ⇥ zapas przed pierwszym i po ostatnim słowie{' (tempo rozmowy)' if rozmowa else ''}: "
               f"{n_zmian} zmian (razem {dodane:+.2f} s)")
    if n_przeb:
        z.pisz(f"  ⇥ animacje do końca ujęcia: {n_przeb} (bez błysku twarzy po animacji)")
    return n_zmian + n_przeb


def granice_ciecia(montaz, a, b):
    """Zaznaczone słowa a..b (indeksy w transkrypcji po montażu) → przedział czasu planu.
    Tniemy w ciszy między słowami: 0,08 s po poprzednim słowie i 0,06 s przed następnym
    (jak w SKILL.md §3), a gdy przerwa jest krótsza, w jej środku."""
    sl, seg = montaz["slowa"], montaz["segmenty"]
    pierwsze, ostatnie = sl[a], sl[b]
    przed = sl[a - 1] if a > 0 and sl[a - 1]["n"] == pierwsze["n"] else None
    po = sl[b + 1] if b + 1 < len(sl) and sl[b + 1]["n"] == ostatnie["n"] else None
    x = (przed["e"] + min(0.08, max(pierwsze["s"] - przed["e"], 0) / 2)) if przed else seg[pierwsze["n"]]["od"]
    y = (po["s"] - min(0.06, max(po["s"] - ostatnie["e"], 0) / 2)) if po else seg[ostatnie["n"]]["do"]
    return round(x, 3), round(max(y, x + 0.01), 3)


PODGLAD_PO_CIECIU = {}      # folder → trwające zadanie renderu po cięciu
PONOWNIE = set()            # foldery, w których podczas renderu doszło kolejne cięcie
blokada_podgladu = threading.Lock()


def podglad_po_cieciu(folder):
    """Jeden render na raz; cięcia zrobione w trakcie renderu łapie jeden kolejny render."""
    with blokada_podgladu:
        if folder in PODGLAD_PO_CIECIU:
            PONOWNIE.add(folder)
            return
        z = Zadanie(folder, "podglad", "Podgląd po cięciu")
        PODGLAD_PO_CIECIU[folder] = z

    def praca(z):
        try:
            while True:
                with blokada_podgladu:
                    PONOWNIE.discard(folder)
                render_podgladu(z, folder)
                with blokada_podgladu:
                    if folder not in PONOWNIE:
                        PODGLAD_PO_CIECIU.pop(folder, None)
                        break
                z.pisz("— w trakcie renderu doszło kolejne cięcie, renderuję jeszcze raz —")
            z.podsumowanie = "Podgląd zaktualizowany."
        finally:
            with blokada_podgladu:
                if PODGLAD_PO_CIECIU.get(folder) is z:
                    PODGLAD_PO_CIECIU.pop(folder)
    uruchom_zadanie(z, praca)


def wytnij_recznie(folder, zakresy, render=True):
    """Cięcia z gotowego montażu. zakresy = [(klip, ks pierwszego słowa, ks ostatniego słowa)]: czasy słów
    w klipie się nie zmieniają, więc przekreślenia zebrane w przeglądarce trafiają we właściwe słowa także
    po innych cięciach. 4.11: Mikołaj przekreśla kilka kwestii i tnie je naraz, jednym renderem
    (render=False, gdy zaraz po cięciach rusza Claude i on wyrenderuje podgląd)."""
    if trwa(folder, "claude") or trwa(folder, "render"):
        raise RuntimeError("Poczekaj, aż Claude albo render finalny skończy pracę")
    with blokady[folder]:
        p = wczytaj(folder)
        for k in p["klipy"]:
            k["slowa"] = slowa_klipu(folder, k)
        montaz = montaz_projektu(folder, p)
        if not montaz:
            raise RuntimeError("Nie ma jeszcze montażu. Najpierw „Generuj podgląd”")
        sl = montaz["slowa"]
        indeks = {(w["klip"], round(w["ks"], 3)): i for i, w in enumerate(sl)}
        pary = []
        for klip, ks_a, ks_b in zakresy:
            a, b = indeks.get((klip, round(float(ks_a), 3))), indeks.get((klip, round(float(ks_b), 3)))
            if a is None or b is None:
                raise ValueError("Transkrypcja się zmieniła. Odśwież stronę")
            pary.append(tuple(sorted((a, b))))
        # stykające się kawałki tniemy jako jeden (granica między nimi nie zostawia okruchu ciszy)
        laczone = []
        for a, b in sorted(pary):
            if laczone and a <= laczone[-1][1] + 1:
                laczone[-1][1] = max(laczone[-1][1], b)
            else:
                laczone.append([a, b])
        if not laczone:
            raise ValueError("Nic nie jest zaznaczone do wycięcia")
        sciezka = sciezka_planu(folder)
        plan = czytaj_json(sciezka)
        kopia = json.loads(json.dumps(plan))
        granice = [granice_ciecia(montaz, a, b) for a, b in laczone]   # z montażu sprzed cięć
        for x, y in granice:
            wytnij_z_planu(plan, x, y)
        katalog = os.path.join(folder, ".montaz", "historia_ciec")
        os.makedirs(katalog, exist_ok=True)
        plik_kopii = os.path.join(katalog, time.strftime("plan_%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:4] + ".json")
        zapisz_json(plik_kopii, kopia)
        zapisz_json(sciezka, plan)
        wpisy = [{"klip": sl[a]["klip"], "od": sl[a]["ks"], "do": sl[b]["ks"] + (sl[b]["e"] - sl[b]["s"]),
                  "tekst": " ".join(w["t"] for w in sl[a:b + 1])} for a, b in laczone]
        # jedno „Cofnij cięcie” cofa całą paczkę
        p.setdefault("historia_ciec", []).append({"kopia": os.path.relpath(plik_kopii, folder), **wpisy[0],
                                                  "wpisy": wpisy})
        p.setdefault("wyciete_recznie", []).extend(wpisy)
        for k in p["klipy"]:
            k.pop("slowa", None)
        zapisz_json(sciezka_projektu(folder), p)
    if render:
        podglad_po_cieciu(folder)
    return projekt_dla_przegladarki(folder)["montaz"]


def popraw_slowo(folder, klip_id, ks, tekst):
    """Poprawka słowa źle rozpoznanego przez transkrypcję („Barz Nowak” → „Bartosz”), bez Claude'a (1.11).
    Zmienia słowo w mapie klipu (transkrypcja, przyszłe montaże) i w napisach planu (frazy), a podgląd
    renderuje się w tle. Interpunkcja starego słowa zostaje, jeśli nowe jej nie ma."""
    tekst = (tekst or "").strip()
    if not tekst:
        raise ValueError("Wpisz słowo")
    if trwa(folder, "claude") or trwa(folder, "render"):
        raise RuntimeError("Poczekaj, aż Claude albo render finalny skończy pracę")
    ks = float(ks)
    with blokady[folder]:
        p = wczytaj(folder)
        k = next((x for x in p["klipy"] if x["id"] == klip_id), None)
        if not k or not k.get("mapa"):
            raise RuntimeError("Nie ma transkrypcji tego klipu")
        sc_mapy = os.path.join(folder, k["mapa"])
        mapa = czytaj_json(sc_mapy)
        cel = min((sl for fr in mapa["fragmenty"] for sl in fr["slowa"]), key=lambda sl: abs(sl["start"] - ks), default=None)
        if not cel or abs(cel["start"] - ks) > 0.05:
            raise ValueError("Transkrypcja się zmieniła. Odśwież stronę")
        stare = cel["tekst"]
        znaki = re.search(r"[.,!?:;…]+$", stare)
        nowe = tekst + (znaki.group(0) if znaki and not re.search(r"[.,!?:;…]$", tekst) else "")
        cel["tekst"] = nowe
        zapisz_json(sc_mapy, mapa)
        # napisy w gotowym planie: to samo słowo po czasie planu (czas klipu + przesunięcie)
        zmienione = 0
        for kk in p["klipy"]:
            kk["slowa"] = slowa_klipu(folder, kk)
        montaz = montaz_projektu(folder, p)
        sciezka = sciezka_planu(folder)
        plan = czytaj_json(sciezka) if montaz else None
        if plan:
            czasy = [w["s"] for w in montaz["slowa"] if w["klip"] == klip_id and abs(w["ks"] - cel["start"]) < 0.01]
            def zamien(lista):
                n = 0
                for e in lista:
                    if isinstance(e, list) and len(e) >= 2 and isinstance(e[1], (int, float)) \
                            and any(abs(e[1] - t) < 0.02 for t in czasy):
                        e[0] = nowe
                        n += 1
                return n
            for fr in plan.get("frazy", []):
                zmienione += zamien(fr)
            for fr in plan.get("frazy_edytorskie", []):
                for ln in fr.get("linie", []):
                    zmienione += zamien(ln.get("slowa", []))
            if zmienione:
                zapisz_json(sciezka, plan)
        for kk in p["klipy"]:
            kk.pop("slowa", None)
        p.setdefault("poprawione_slowa", []).append({"klip": klip_id, "czas": cel["start"], "bylo": stare, "jest": nowe})
        zapisz_json(sciezka_projektu(folder), p)
    if zmienione:
        podglad_po_cieciu(folder)
    wynik = projekt_dla_przegladarki(folder)
    return {"klipy": wynik["klipy"], "montaz": wynik["montaz"], "w_napisach": zmienione}


def cofnij_ciecie(folder):
    if trwa(folder, "claude") or trwa(folder, "render"):
        raise RuntimeError("Poczekaj, aż Claude albo render finalny skończy pracę")
    with blokady[folder]:
        p = wczytaj(folder)
        if not p.get("historia_ciec"):
            raise RuntimeError("Nie ma czego cofnąć")
        wpis = p["historia_ciec"].pop()
        kopia = os.path.join(folder, wpis["kopia"])
        zapisz_json(sciezka_planu(folder), czytaj_json(kopia))
        os.remove(kopia)
        wyc = p.get("wyciete_recznie", [])
        for w in wpis.get("wpisy") or [wpis]:
            for i in range(len(wyc) - 1, -1, -1):
                if wyc[i]["tekst"] == w["tekst"] and wyc[i]["od"] == w["od"]:
                    del wyc[i]
                    break
        zapisz_json(sciezka_projektu(folder), p)
    podglad_po_cieciu(folder)
    return projekt_dla_przegladarki(folder)["montaz"]


def wyczysc_historie_ciec(folder):
    """Claude przebudowuje plan, więc stare kopie planu nie nadają się już do cofania."""
    def f(p):
        for w in p.get("historia_ciec", []):
            try:
                os.remove(os.path.join(folder, w["kopia"]))
            except OSError:
                pass
        p["historia_ciec"] = []
    zmien(folder, f)


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------

class Obsluga(BaseHTTPRequestHandler):
    server_version = "Montaz/1.0"

    def log_message(self, fmt, *args):
        pass

    def json(self, dane, kod=200):
        tresc = json.dumps(dane, ensure_ascii=False).encode()
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(tresc)))
        self.send_header("Cache-Control", "no-store")
        for k, v in getattr(self, "_naglowki", ()):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(tresc)

    def blad(self, tekst, kod=400):
        self.json({"blad": tekst}, kod)

    # ------------------------------------------------------------ telefon: kto pyta i czy może

    def jest_zdalne(self):
        """Czy żądanie przyszło z telefonu (sieć lokalna albo tunel Cloudflare)?
        Tunel cloudflared wchodzi z 127.0.0.1, dlatego sam adres nie wystarcza — patrzymy na
        nagłówki Cloudflare i Host. Z komputera: 127.0.0.1/localhost bez tych nagłówków."""
        h = self.headers
        if h.get("Cf-Connecting-Ip") or h.get("X-Forwarded-For") or h.get("Cf-Ray") or h.get("X-Forwarded-Host"):
            return True
        if self.client_address[0] not in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
            return True
        host = (h.get("Host") or "").strip().lower().split(":")[0].strip("[]")
        return bool(host) and host not in ("127.0.0.1", "localhost", "::1")

    def token_telefonu(self, q=None):
        t = self.headers.get("X-Montazysta-Token")
        if not t:
            m = re.search(r"(?:^|;\s*)mtoken=([A-Za-z0-9_\-]+)", self.headers.get("Cookie") or "")
            if m:
                t = m.group(1)
        if not t and q:
            t = q.get("t")
        return t or ""

    def zdalne_dopuszczone(self, u, q):
        """Strona parowania i pliki interfejsu są jawne; reszta z telefonu wymaga tokenu i jest z allowlisty."""
        if u.path in ("/m", "/telefon", "/favicon.ico") or u.path.startswith("/web/"):
            return True
        if u.path == "/api/telefon/paruj" and self.command == "POST":
            return True
        if not TELEFON.wazny_token(self.token_telefonu(q)):
            return False
        if self.command == "GET":
            return u.path in ("/api/stan", "/api/projekt", "/api/zadania", "/api/materialy",
                              "/plik", "/api/telefon/ja")
        if self.command == "POST":
            trasa = u.path[len("/api/"):].replace("/", "_").replace("-", "_") if u.path.startswith("/api/") else ""
            return trasa in ZDALNE_TRASY
        return False

    def plik(self, sciezka):
        """Plik z obsługą Range: bez niej odtwarzacz wideo nie przewija."""
        if not os.path.isfile(sciezka):
            return self.blad("nie ma pliku", 404)
        rozmiar = os.path.getsize(sciezka)
        typ = mimetypes.guess_type(sciezka)[0] or "application/octet-stream"
        start, koniec = 0, rozmiar - 1
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                koniec = int(m.group(2)) if m.group(2) else rozmiar - 1
            else:
                start = max(rozmiar - int(m.group(2)), 0)
            koniec = min(koniec, rozmiar - 1)
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{koniec}/{rozmiar}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", typ)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(koniec - start + 1))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            with open(sciezka, "rb") as f:
                f.seek(start)
                zostalo = koniec - start + 1
                while zostalo > 0:
                    kawalek = f.read(min(1 << 20, zostalo))
                    if not kawalek:
                        break
                    self.wfile.write(kawalek)
                    zostalo -= len(kawalek)
        except (BrokenPipeError, ConnectionResetError):
            pass   # odtwarzacz przerwał pobieranie przy przewijaniu

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        self.zdalne = self.jest_zdalne()
        try:
            if self.zdalne and not self.zdalne_dopuszczone(u, q):
                return self.blad("Potrzebne sparowanie telefonu z komputerem", 401)
            if u.path == "/":
                return self.plik(os.path.join(WEB, "m.html" if self.zdalne else "index.html"))
            if u.path in ("/m", "/telefon"):
                return self.plik(os.path.join(WEB, "m.html"))
            if u.path.startswith("/web/"):
                sc = os.path.normpath(os.path.join(APP, urllib.parse.unquote(u.path).lstrip("/")))
                return self.plik(sc) if sc.startswith(WEB + os.sep) else self.blad("zabronione", 403)
            if u.path == "/plik":
                sc = q.get("p", "")
                ok = dozwolona_zdalnie(sc) if self.zdalne else dozwolona(sc)
                return self.plik(sc) if ok else self.blad("zabronione", 403)
            if u.path == "/api/stan":
                ust = ustawienia()
                ostatnie = [{"folder": f, "nazwa": (wczytaj(f) or {}).get("nazwa", os.path.basename(f))}
                            for f in ust["ostatnie"] if os.path.exists(sciezka_projektu(f))]
                silnik = {"tryb": tryb_silnika(), "model": model_silnika(), "etykieta": etykieta_silnika(),
                          "klucz": bool(klucz_openrouter())}
                if self.zdalne:
                    # telefon nie potrzebuje adresu e-mail ani ciasteczek yt-dlp
                    return self.json({"ustawienia": {"model": ust.get("model")}, "ostatnie": ostatnie,
                                      "presety": lista_presetow(), "animations": PROJEKTY,
                                      "wersja_strony": wersja_strony(), "zdalne": True,
                                      "silnik": {"tryb": silnik["tryb"], "etykieta": silnik["etykieta"]}})
                return self.json({"ustawienia": ust, "ostatnie": ostatnie, "presety": lista_presetow(),
                                  "animations": PROJEKTY, "wersja_strony": wersja_strony(), "silnik": silnik})
            if u.path == "/api/telefon":
                if self.zdalne:
                    return self.blad("zabronione", 403)
                return self.json(TELEFON.stan())
            if u.path == "/api/telefon/ja":
                if not self.zdalne:
                    return self.json({"id": "komputer", "nazwa": "Komputer"})
                return self.json(TELEFON.urzadzenie(self.token_telefonu(q)) or {})
            if u.path == "/api/projekt":
                if self.zdalne and not folder_dozwolony(q.get("folder")):
                    return self.blad("zabronione", 403)
                p = projekt_dla_przegladarki(q["folder"])
                return self.json(p) if p else self.blad("nie ma projektu w tym folderze", 404)
            if u.path == "/api/scenariusze":
                if self.zdalne:
                    return self.blad("zabronione", 403)
                return self.json(lista_skryptow())
            if u.path == "/api/scenariusz":
                if self.zdalne:
                    return self.blad("zabronione", 403)
                return self.json(skrypt_dla_przegladarki(q.get("id")))
            if u.path == "/api/zadania":
                if self.zdalne and (not q.get("folder") or not folder_dozwolony(q.get("folder"))):
                    return self.blad("zabronione", 403)
                return self.json([z.jako_dict() for z in sorted(ZADANIA.values(), key=lambda z: z.start)
                                  if z.folder == q.get("folder") or (not z.folder and not self.zdalne)])
            return self.blad("nieznany adres", 404)
        except Exception as e:
            return self.blad(str(e), 500)

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        self.zdalne = self.jest_zdalne()
        self._naglowki = []
        try:
            if self.zdalne and not self.zdalne_dopuszczone(u, q):
                return self.blad("Potrzebne sparowanie telefonu z komputerem", 401)
            if u.path == "/api/upload":
                if self.zdalne and (q.get("gdzie") not in ("klip", "media", "feedback")
                                    or not folder_dozwolony(q.get("folder", ""))):
                    return self.blad("zabronione", 403)
                return self.upload(q)
            trasa = getattr(self, "api_" + u.path[len("/api/"):].replace("/", "_").replace("-", "_"), None)
            if not u.path.startswith("/api/") or trasa is None:
                return self.blad("nieznany adres", 404)
            n = int(self.headers.get("Content-Length") or 0)
            dane = json.loads(self.rfile.read(n) or b"{}") if n else {}
            if self.zdalne and isinstance(dane, dict):
                # telefon może działać tylko na projektach (nowy projekt powstaje po stronie serwera)
                if u.path not in ("/api/telefon/paruj", "/api/telefon/projekt"):
                    folder = dane.get("folder")
                    if folder and not folder_dozwolony(folder):
                        return self.blad("zabronione", 403)
                    if u.path == "/api/projekt/otworz" and not folder_dozwolony(folder):
                        return self.blad("zabronione", 403)
            return self.json(trasa(dane))
        except PermissionError as e:
            return self.blad(str(e) or "zabronione", 403)
        except (RuntimeError, FileNotFoundError, KeyError, ValueError, StopIteration) as e:
            return self.blad(str(e) or type(e).__name__)
        except Exception as e:
            return self.blad(f"{type(e).__name__}: {e}", 500)

    def upload(self, q):
        """Plik w ciele żądania, strumieniowo (klipy mają po kilkaset MB)."""
        gdzie, nazwa, folder = q["gdzie"], bezpieczna_nazwa(q["nazwa"]), q.get("folder")
        katalogi = {"klip": folder, "media": os.path.join(folder or "", "MATERIAŁY"),
                    "referencja": os.path.join(folder or "", ".montaz", "referencje"),
                    # 5.11: zrzuty do planszy „Feedback do filmu” (Claude czyta je z tej ścieżki)
                    "feedback": os.path.join(folder or "", ".montaz", "feedback"),
                    # szkic miniaturki z Canvy do przerobienia przez AI (miniaturka_ai.py)
                    "miniaturka_ai": os.path.join(folder or "", ".montaz", "miniaturka_ai")}
        katalog = os.path.dirname(plik_presetu(q["preset"])) if gdzie == "preset" else katalogi.get(gdzie)
        if not katalog:
            return self.blad("nieznany cel")
        os.makedirs(katalog, exist_ok=True)
        if gdzie == "miniaturka_ai":
            ext = os.path.splitext(nazwa)[1].lower() or ".png"
            if ext not in OBRAZY:
                raise ValueError("Wgraj obraz szkicu (PNG, JPG albo WEBP)")
            for f in os.listdir(katalog):
                if f.startswith("draft.") and not f.endswith(".json"):
                    try:
                        os.remove(os.path.join(katalog, f))
                    except OSError:
                        pass
            cel = os.path.join(katalog, "draft" + ext)
            n = int(self.headers["Content-Length"])
            with open(cel + ".czesc", "wb") as f:
                while n > 0:
                    kawalek = self.rfile.read(min(1 << 22, n))
                    if not kawalek:
                        break
                    f.write(kawalek)
                    n -= len(kawalek)
            if n > 0:
                os.remove(cel + ".czesc")
                return self.blad("przesyłanie przerwane")
            os.replace(cel + ".czesc", cel)
            # nowy szkic = poprzedni prompt nie pasuje już do niego — czyścimy prompt, żeby nie pokazać starego
            for f in ("prompt.txt", "prompt_wynik.json"):
                fp = os.path.join(katalog, f)
                if os.path.exists(fp):
                    try:
                        os.remove(fp)
                    except OSError:
                        pass
            return self.json({"plik": cel, "id": None})
        n = int(self.headers["Content-Length"])
        istniejacy = os.path.join(katalog, nazwa)
        if os.path.exists(istniejacy) and os.path.getsize(istniejacy) == n:
            # ten sam plik już leży w folderze, np. klip wrzucony drugi raz
            cel = istniejacy
            while n > 0:
                n -= len(self.rfile.read(min(1 << 22, n)) or b"x" * n)
        else:
            cel = wolna_sciezka(katalog, nazwa)
            with open(cel + ".czesc", "wb") as f:
                while n > 0:
                    kawalek = self.rfile.read(min(1 << 22, n))
                    if not kawalek:
                        break
                    f.write(kawalek)
                    n -= len(kawalek)
            if n > 0:
                os.remove(cel + ".czesc")
                return self.blad("przesyłanie przerwane")
            os.replace(cel + ".czesc", cel)
        if gdzie == "klip" and os.path.splitext(cel)[1].lower() in OBRAZY:
            # 5.11 (Ronaldo): screenshot wrzucony do klipów stał się „klipem” bez dźwięku, transkrypcja padła,
            # a „Montuj według opisu” czekało na nią bez końca. Obraz to materiał, nie nagranie.
            mat = os.path.join(folder, "MATERIAŁY")
            os.makedirs(mat, exist_ok=True)
            nowy = wolna_sciezka(mat, os.path.basename(cel))
            shutil.move(cel, nowy)
            cel, gdzie = nowy, "media"
        obraz = {"rodzaj": "obraz", "plik": cel, "podglad": cel, "stan": "gotowe"}
        if gdzie == "klip":
            wynik = dodaj_klip(folder, os.path.relpath(cel, folder))
        elif gdzie == "media":
            wzgl = os.path.relpath(cel, folder)
            wynik = zmien(folder, lambda p: next((m["id"] for m in p["media"] if m["plik"] == wzgl), None)
                          or dopisz(p["media"], "m", {"plik": wzgl}))
        elif gdzie == "feedback":
            wynik = None
        elif gdzie == "referencja":
            wynik = zmien(folder, lambda p: dopisz(p["referencje"], "r", obraz))
        else:
            wynik = zmien_preset(q["preset"], lambda pr: dopisz(pr["referencje"], "r", obraz))
        return self.json({"plik": cel, "id": wynik})

    # -- trasy API: POST /api/<nazwa> → api_<nazwa>
    def api_projekt_nowy(self, d):
        folder = os.path.abspath(os.path.expanduser(d["folder"].strip()))
        nazwa = d.get("nazwa", "").strip() or os.path.basename(folder)
        if not os.path.exists(sciezka_projektu(folder)):
            os.makedirs(folder, exist_ok=True)
            zapisz_json(sciezka_projektu(folder), nowy_projekt(nazwa, folder, d.get("notatka", "")))
        # Nagrania leżące już w wybranym folderze od razu trafiają na listę klipów
        dodane = [f for f in pliki_klipow(folder) if dodaj_klip(folder, f)]
        zapamietaj_projekt(folder)
        return {"folder": folder, "dodane": dodane}

    def api_projekt_otworz(self, d):
        folder = os.path.abspath(os.path.expanduser(d["folder"]))
        if not os.path.exists(sciezka_projektu(folder)):
            raise FileNotFoundError("W tym folderze nie ma projektu. Utwórz nowy")
        zapamietaj_projekt(folder)
        return {"folder": folder}

    def api_projekt_zapisz(self, d):
        # karta otwarta przed aktualizacją aplikacji nie zna nowych pól (3.11: zgubiła „scena”) i nadpisałaby
        # nimi nowsze dane z serwera, więc zapis przyjmujemy tylko z karty z obecną wersją strony
        if d.get("wersja") != wersja_strony():
            raise RuntimeError("Aplikacja ma nową wersję. Odśwież stronę (Cmd+R), a potem powtórz zmianę. "
                               "Ta karta nic nie zapisała, żeby nie nadpisać nowszych danych.")
        nowe = d["projekt"]
        for s in nowe.get("segmenty", []):
            if s.get("typ") not in TYPY:
                raise ValueError(f"nieznany typ: {s.get('typ')}")
        zmien(d["folder"], lambda p: p.update({k: nowe[k] for k in POLA_UI if k in nowe}))
        return {"ok": True}

    def api_glosnosc(self, d):
        """Przełącznik wyrównania głośności: zapis w projekcie i nowy podgląd, jeśli jest już montaż."""
        folder = d["folder"]
        zmien(folder, lambda p: p.update(wyrownaj_glosnosc=bool(d.get("wlacz"))))
        plan = os.path.join(folder, "MONTAZ_HF", "plan.json")
        if not os.path.exists(plan) or trwa(folder, "claude") or trwa(folder, "render"):
            return {"podglad": False}
        podglad_po_cieciu(folder)
        return {"podglad": True}

    def api_odszumianie(self, d):
        """Przełącznik „Usuń szumy tła”: zapis w projekcie i nowy podgląd (bez Claude'a), jeśli jest już montaż."""
        folder = d["folder"]
        zmien(folder, lambda p: p.update(odszumianie=bool(d.get("wlacz"))))
        plan = os.path.join(folder, "MONTAZ_HF", "plan.json")
        if not os.path.exists(plan) or trwa(folder, "claude") or trwa(folder, "render"):
            return {"podglad": False}
        odszumianie_do_planu(folder, plan)
        os.utime(plan)
        podglad_po_cieciu(folder)
        return {"podglad": True}

    def api_jasnosc(self, d):
        """Suwak jasności klipów: zapis w projekcie i nowy podgląd (bez Claude'a). wartosc None = jak ustawi Claude."""
        folder = d["folder"]
        w = d.get("wartosc")
        w = None if w is None else round(min(max(float(w), 0.5), 3.0), 2)
        zmien(folder, lambda p: p.update(jasnosc=w))
        plan = os.path.join(folder, "MONTAZ_HF", "plan.json")
        if not os.path.exists(plan) or trwa(folder, "claude") or trwa(folder, "render"):
            return {"podglad": False, "jasnosc": w}
        jasnosc_do_planu(folder, plan)
        os.utime(plan)   # render_podgladu pomija render, gdy podgląd jest nowszy niż plan
        podglad_po_cieciu(folder)
        return {"podglad": True, "jasnosc": w}

    def api_klipy_kolejnosc(self, d):
        def f(p):
            po_id = {k["id"]: k for k in p["klipy"]}
            p["klipy"] = [po_id[i] for i in d["kolejnosc"] if i in po_id] + \
                         [k for k in p["klipy"] if k["id"] not in d["kolejnosc"]]
        zmien(d["folder"], f)
        return {"ok": True}

    def api_klipy_usun(self, d):
        """Usuwa klip z projektu. Plik zostaje na dysku."""
        def f(p):
            p["klipy"] = [k for k in p["klipy"] if k["id"] != d["id"]]
            p["segmenty"] = [s for s in p["segmenty"] if s["klip"] != d["id"]]
        zmien(d["folder"], f)
        return {"ok": True}

    def api_klipy_skanuj(self, d):
        return {"dodane": [f for f in pliki_klipow(d["folder"]) if dodaj_klip(d["folder"], f)]}

    def api_klipy_ponow(self, d):
        przygotuj_klip(d["folder"], d["id"])
        return {"ok": True}

    def api_media_usun(self, d):
        """Usuwa media z projektu. Plik zostaje w MATERIAŁY."""
        def f(p):
            p["media"] = [m for m in p["media"] if m["id"] != d["id"]]
            for s in p["segmenty"]:
                s["media"] = [m for m in s.get("media", []) if m != d["id"]]
        zmien(d["folder"], f)
        return {"ok": True}

    def api_referencja_link(self, d):
        url = d["url"].strip()
        if not re.match(r"https?://", url):
            raise ValueError("Link musi zaczynać się od http:// albo https://")
        return {"id": dodaj_link(d.get("folder"), url, d.get("preset"))}

    def api_referencja_usun(self, d):
        if d.get("preset"):
            zmien_preset(d["preset"], lambda pr: pr.update(
                referencje=[r for r in pr["referencje"] if r["id"] != d["id"]]))
        else:
            def f(p):
                p["referencje"] = [r for r in p["referencje"] if r["id"] != d["id"]]
                for s in p["segmenty"]:
                    s["referencje"] = [r for r in s.get("referencje", []) if r != d["id"]]
            zmien(d["folder"], f)
        return {"ok": True}

    def api_preset_nowy(self, d):
        nazwa = d["nazwa"].strip()
        if not nazwa:
            raise ValueError("Podaj nazwę stylu")
        s = slug(nazwa)
        while os.path.exists(os.path.join(PRESETY, s)):
            s += "-2"
        zapisz_json(plik_presetu(s), {"nazwa": nazwa, "opis": d.get("opis", ""), "referencje": []})
        return {"slug": s}

    def api_styl_zbuduj(self, d):
        """Nowy styl z filmu: nazwa + link (albo plik wgrany już do folderu stylu) + od/do + opis."""
        od, do = czas_w_sekundach(d.get("od")), czas_w_sekundach(d.get("do"))
        if do <= od:
            raise ValueError("„Do” musi być później niż „od”")
        zrodlo = (d.get("url") or "").strip() or d.get("plik")
        if not zrodlo:
            raise ValueError("Wklej link albo wgraj plik wideo")
        if d.get("url") and not re.match(r"https?://", zrodlo):
            raise ValueError("Link musi zaczynać się od http:// albo https://")
        s = d.get("slug")
        if not s:
            nazwa = (d.get("nazwa") or "").strip()
            if not nazwa:
                raise ValueError("Podaj nazwę stylu")
            s = slug(nazwa)
            while os.path.exists(os.path.join(PRESETY, s)):
                s += "-2"
            zapisz_json(plik_presetu(s), {"nazwa": nazwa, "opis": "", "referencje": []})
        budowa = {"zrodlo": zrodlo, "od": od, "do": do, "opis": (d.get("opis") or "").strip(),
                  "uklad": d.get("uklad") or "B-roll i Division", "stan": "czeka", "sesja": None, "poprawki": [],
                  "zgoda_autora": bool(d.get("zgoda_autora"))}

        def f(pr):
            pr["budowa"] = budowa
            pr["opis"] = pr.get("opis") or "W budowie: Claude odtwarza efekt z filmu-wzoru."
            if d.get("url"):
                pr["referencje"].append({"id": nastepne_id(pr["referencje"], "r"), "rodzaj": "link",
                                         "url": f"{zrodlo} ({od:g}–{do:g} s)", "stan": "gotowe"})
        zmien_preset(s, f)
        buduj_styl(s)
        return {"slug": s}

    def api_styl_popraw(self, d):
        uwagi = (d.get("uwagi") or "").strip()
        if not uwagi:
            raise ValueError("Napisz, co poprawić")
        return buduj_styl(d["slug"], uwagi).jako_dict()

    def api_styl_od_nowa(self, d):
        """Przebudowa od zera według aktualnych WYTYCZNE.md; poprzednie uwagi Mikołaja idą do polecenia."""
        if any(z.rodzaj == "styl" and z.cel == d["slug"] and z.status in ("czeka", "trwa") for z in ZADANIA.values()):
            raise RuntimeError("Ten styl już się buduje")
        odloz_poprzednia_wersje(d["slug"])
        zmien_preset(d["slug"], lambda pr: pr["budowa"].update(stan="czeka", sesja=None, porownanie=None, krytyk=[]))
        return buduj_styl(d["slug"], od_nowa=True).jako_dict()

    def api_styl_akceptuj(self, d):
        zmien_preset(d["slug"], lambda pr: pr["budowa"].update(stan="gotowy"))
        return {"ok": True}

    def api_preset_zapisz(self, d):
        zmien_preset(d["slug"], lambda pr: pr.update({k: d[k] for k in ("nazwa", "opis") if k in d}))
        return {"ok": True}

    def api_preset_usun(self, d):
        # do kosza aplikacji, nie na stałe: styl mógł mieć cenne inspiracje
        katalog = os.path.dirname(plik_presetu(d["slug"]))
        shutil.move(katalog, wolna_sciezka(os.path.join(DANE, "usuniete_presety"), os.path.basename(katalog)))
        return {"ok": True}

    def api_wzor_szukaj(self, d):
        return szukaj_wzoru(d["folder"], d.get("zapytanie", ""), d.get("wybor")).jako_dict()

    def api_wzor_usun(self, d):
        zmien(d["folder"], lambda p: p.pop("wzor", None))
        return {"ok": True}

    def api_generuj(self, d):
        return generuj(d["folder"], d.get("tryb", "podglad"), d.get("uwagi", "")).jako_dict()

    def api_render(self, d):
        return render_finalny(d["folder"]).jako_dict()

    def api_miniaturka(self, d):
        return miniaturka(d["folder"], d.get("tytul", ""), bool(d.get("ja", True)), d.get("opis", "")).jako_dict()

    def api_miniaturka_poprawki(self, d):
        return miniaturka_poprawki(d["folder"], d.get("uwagi", []), d.get("tekst", "")).jako_dict()

    # -- miniaturka z Canvy przez AI (OpenRouter: Nano Banana Pro) --
    def api_miniaturka_ai(self, d):
        folder = d["folder"]
        if trwa(folder, "miniaturka_ai"):
            raise RuntimeError("Miniaturka AI już się robi")
        klucz = klucz_openrouter()
        if not klucz:
            raise RuntimeError("Miniaturka AI potrzebuje klucza OpenRouter — dodaj „openrouter_klucz” w dane/ustawienia.json "
                               "albo zaloguj OpenRouter w OpenCode")
        ust = ustawienia()
        model = (ust.get("miniaturka_ai_model") or miniaturka_ai.DOMYSLNY_MODEL).strip()
        model_prompt = (ust.get("miniaturka_ai_model_prompt") or miniaturka_ai.DOMYSLNY_MODEL_PROMPTU).strip()
        rozmiar = (ust.get("miniaturka_ai_rozmiar") or "2K").strip()
        poprawki = (d.get("poprawki") or "").strip() or None
        uwagi = (d.get("uwagi") or "").strip()
        p = wczytaj(folder) or {}
        z = Zadanie(folder, "miniaturka_ai", "Miniaturka AI: " + (p.get("nazwa") or ""))
        def praca(z):
            wynik = miniaturka_ai.zrob(folder, klucz, uwagi=uwagi, poprawki=poprawki,
                                       model=model, model_prompt=model_prompt, rozmiar=rozmiar,
                                       pisz=z.pisz, postep=z.ustaw_postep)
            z.podsumowanie = f"Miniaturka AI gotowa ({wynik['rozmiar']}): {os.path.basename(wynik['plik_w_projekcie'])}"
            z.ustaw_postep(100, "Gotowe")
        return uruchom_zadanie(z, praca).jako_dict()

    def api_miniaturka_ai_poprawki(self, d):
        uwagi = (d.get("uwagi") or "").strip()
        if not uwagi:
            raise ValueError("Napisz w polu „Uwagi do AI”, co poprawić")
        return self.api_miniaturka_ai({**d, "poprawki": uwagi})

    # -- miniaturka z Canvy: sam PROMPT dla Higgsfielda (bez generowania obrazu) --
    def api_miniaturka_prompt(self, d):
        folder = d["folder"]
        klucz = klucz_openrouter()
        if not klucz:
            raise RuntimeError("Brak klucza OpenRouter — prompt miniaturki potrzebuje klucza OpenRouter w ustawieniach "
                               "albo zalogowanego OpenCode")
        ust = ustawienia()
        model_prompt = (ust.get("miniaturka_ai_model_prompt") or miniaturka_ai.DOMYSLNY_MODEL_PROMPTU).strip()
        return miniaturka_ai.zrob_prompt(folder, klucz, uwagi=(d.get("uwagi") or "").strip(),
                                         poprawki=(d.get("poprawki") or "").strip() or None,
                                         model_prompt=model_prompt, pisz=None)

    def api_miniaturka_prompt_poprawki(self, d):
        uwagi = (d.get("uwagi") or "").strip()
        if not uwagi:
            raise ValueError("Napisz w polu „Uwagi do promptu”, co poprawić")
        return self.api_miniaturka_prompt({**d, "poprawki": uwagi})

    def api_miniaturka_ai_referencje(self, d):
        ust = ustawienia()
        return {"folder": miniaturka_ai.REFERENCJE,
                "pliki": [os.path.basename(f) for f in miniaturka_ai.referencje_pliki()],
                "model": (ust.get("miniaturka_ai_model") or miniaturka_ai.DOMYSLNY_MODEL),
                "model_prompt": (ust.get("miniaturka_ai_model_prompt") or miniaturka_ai.DOMYSLNY_MODEL_PROMPTU),
                "rozmiar": (ust.get("miniaturka_ai_rozmiar") or "2K")}

    def api_wytnij(self, d):
        return {"montaz": wytnij_recznie(d["folder"], d["zakresy"], d.get("render", True))}

    def api_popraw_slowo(self, d):
        return popraw_slowo(d["folder"], d["klip"], d["ks"], d.get("tekst", ""))

    def api_przebuduj_podglad(self, d):
        """Podgląd od nowa bez Claude'a, np. po ręcznej poprawce przebitki albo zmianie skryptów montażu."""
        if trwa(d["folder"], "claude") or trwa(d["folder"], "render"):
            raise RuntimeError("Poczekaj, aż Claude albo render finalny skończy pracę")
        os.utime(sciezka_planu(d["folder"]))   # render_podgladu pomija render, gdy podgląd jest nowszy niż plan
        podglad_po_cieciu(d["folder"])
        return {"ok": True}

    def api_cofnij_ciecie(self, d):
        return {"montaz": cofnij_ciecie(d["folder"])}

    def api_zatrzymaj(self, d):
        z = ZADANIA.get(d["id"])
        if z and z.status in ("czeka", "trwa"):
            z.status = "zatrzymane"
            if z.proc and z.proc.poll() is None:
                z.proc.terminate()
        return {"ok": True}

    def api_materialy(self, d):
        return materialy_projektu(d["folder"])

    def api_scenariusz_nowy(self, d):
        return {"id": napisz_skrypt(d.get("temat", ""), d.get("styl"), d.get("uwagi", ""))}

    def api_scenariusz_zapisz(self, d):
        zapisz_tekst_skryptu(d["id"], d["tekst"])
        return {"ok": True}

    def api_scenariusz_popraw(self, d):
        if not d.get("uwagi", "").strip():
            raise ValueError("Napisz, co poprawić")
        return {"id": popraw_skrypt(d["id"], d["uwagi"].strip(), d.get("tekst"))}

    def api_scenariusz_zatwierdz(self, d):
        return zatwierdz_skrypt(d["id"], d["tekst"])

    def api_test_powiadomienia(self, d):
        """Wysyłka z procesu serwera: macOS pyta o zgodę na sterowanie Wiadomościami osobno
        dla każdej aplikacji, więc lepiej, żeby zapytał teraz, a nie po montażu bez Mikołaja."""
        blad = wyslij_imessage("Montażysta: test powiadomień z aplikacji. Działa!")
        if blad:
            raise RuntimeError(f"iMessage nie poszedł: {blad}")
        return {"ok": True}

    def api_ustawienia(self, d):
        return zapisz_ustawienia({k: d[k] for k in ("model", "imessage", "silnik", "openrouter_model",
                                                    "openrouter_klucz", "miniaturka_ai_model",
                                                    "miniaturka_ai_model_prompt", "miniaturka_ai_rozmiar") if k in d})

    def api_wybierz_folder(self, d):
        """Systemowe okno wyboru folderu macOS."""
        tytul = d.get("tytul", "Wybierz folder").replace('"', "")
        r = subprocess.run(["osascript", "-e", f'POSIX path of (choose folder with prompt "{tytul}" '
                            f'default location POSIX file "{PROJEKTY}")'], capture_output=True, text=True)
        folder = r.stdout.strip().rstrip("/") or None
        return {"folder": folder, "klipy": len(pliki_klipow(folder)) if folder else 0,
                "projekt": bool(folder) and os.path.exists(sciezka_projektu(folder))}

    def api_pokaz_w_finderze(self, d):
        if dozwolona(d["sciezka"]):
            subprocess.run(["open", "-R", d["sciezka"]])
        return {"ok": True}

    # -- telefon: trasy dla okna na komputerze (tylko loopback) i dla telefonu (po tokenie)
    def api_telefon_kod(self, d):
        if self.zdalne:
            raise PermissionError("tylko z komputera")
        return TELEFON.nowy_kod()

    def api_telefon_tunel(self, d):
        if self.zdalne:
            raise PermissionError("tylko z komputera")
        return TELEFON.tunel_wlacz() if d.get("wlacz") else TELEFON.tunel_wylacz()

    def api_telefon_urzadzenie_usun(self, d):
        if self.zdalne:
            raise PermissionError("tylko z komputera")
        return TELEFON.usun_urzadzenie(d.get("id", ""))

    def api_telefon_staly(self, d):
        if self.zdalne:
            raise PermissionError("tylko z komputera")
        zapisz_ustawienia({"tunel_token": (d.get("token") or "").strip(),
                           "tunel_url": (d.get("url") or "").strip()})
        if TELEFON.tunel.get("wlaczony"):
            TELEFON.tunel_wylacz()
            TELEFON.tunel_wlacz()
        return TELEFON.stan()

    def api_telefon_paruj(self, d):
        wynik = TELEFON.paruj(d.get("kod", ""), d.get("nazwa", ""))
        https = (self.headers.get("X-Forwarded-Proto") or "").lower() == "https"
        ciasteczko = f"mtoken={wynik['token']}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax"
        if https:
            ciasteczko += "; Secure"
        self._naglowki = [("Set-Cookie", ciasteczko)]
        return wynik

    def api_telefon_projekt(self, d):
        nazwa = (d.get("nazwa") or "").strip()
        if not nazwa:
            raise ValueError("Podaj nazwę filmu")
        os.makedirs(PROJEKTY, exist_ok=True)
        folder = wolna_sciezka(PROJEKTY, bezpieczna_nazwa(nazwa))
        os.makedirs(folder, exist_ok=True)
        zapisz_json(sciezka_projektu(folder), nowy_projekt(nazwa, folder, (d.get("notatka") or "").strip()))
        zapamietaj_projekt(folder)
        return {"folder": folder, "nazwa": nazwa}


def samoczynny_restart():
    """Po zmianie serwer.py serwer sam uruchamia się od nowa w tym samym oknie Terminala, ale
    tylko gdy nic nie trwa (zadanie w tle zginęłoby razem z procesem). Bez tego poprawki szły
    starym kodem, dopóki Mikołaj ręcznie nie zrestartował aplikacji."""
    znana = os.path.getmtime(__file__)
    while True:
        time.sleep(2)
        try:
            teraz = os.path.getmtime(__file__)
            if teraz == znana or any(z.status in ("czeka", "trwa") for z in ZADANIA.values()):
                continue
            znana = teraz
            subprocess.run([sys.executable, "-m", "py_compile", __file__], check=True, capture_output=True)
        except (OSError, subprocess.CalledProcessError):
            continue   # plik w trakcie zapisu albo z błędem: zostaje stary kod do następnej zmiany
        print("Nowa wersja aplikacji, uruchamiam serwer od nowa…", flush=True)
        TELEFON.sprzataj()
        os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), *sys.argv[1:], "--bez-przegladarki"])


def zbuduj_serwery(host, port):
    """Serwer na komputerze (127.0.0.1) i — gdy host to 0.0.0.0 — osobne gniazdo na adresie
    sieci lokalnej. Dzięki temu działają i tunel (celuje w 127.0.0.1), i telefon w Wi-Fi,
    a zajęty port przez inną aplikację na IPv6 (np. stary http.server) nie przewraca startu."""
    if host in ("0.0.0.0", "::", "", "*"):
        serwery = [ThreadingHTTPServer(("127.0.0.1", port), Obsluga)]
        for ip in telefon.adresy_lan():
            try:
                serwery.append(ThreadingHTTPServer((ip, port), Obsluga))
            except OSError:
                pass   # adres chwilowo niedostępny — lokalny serwer i tak działa
        return serwery
    return [ThreadingHTTPServer((host, port), Obsluga)]


def main():
    global PORT_SERWERA
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("MONTAZYSTA_PORT", 8765)))
    ap.add_argument("--host", default=os.environ.get("MONTAZYSTA_HOST", "0.0.0.0"))
    ap.add_argument("--bez-przegladarki", action="store_true")
    a = ap.parse_args()
    PORT_SERWERA = a.port
    os.makedirs(PRESETY, exist_ok=True)
    os.makedirs(PROJEKTY, exist_ok=True)
    przygotuj_silnik()
    serwery = zbuduj_serwery(a.host, a.port)
    adres = f"http://127.0.0.1:{a.port}"
    print(f"Aplikacja do montażu działa: {adres}  (Ctrl+C kończy)")
    print(f"  Model montażu: {etykieta_silnika()}")
    for ip in telefon.adresy_lan():
        if any(s.server_address[0] == ip for s in serwery):
            print(f"  Telefon w tej samej sieci Wi-Fi: http://{ip}:{a.port}/m")
    TELEFON.przy_starcie()
    if not a.bez_przegladarki:
        threading.Timer(0.6, lambda: webbrowser.open(adres)).start()
    threading.Thread(target=samoczynny_restart, daemon=True).start()
    for s in serwery[1:]:
        threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        serwery[0].serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        TELEFON.sprzataj()


if __name__ == "__main__":
    main()
