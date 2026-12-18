# -*- coding: utf-8 -*-
"""Telefon: sparowanie telefonu z komputerem, tokeny urządzeń i tunel Cloudflare.

Komputer robi całą ciężką pracę (Claude Code, HyperFrames, ffmpeg, transkrypcja),
a telefon jest pilotem i nadajnikiem: wrzuca klipy, zaznacza tekst, zleca montaż
i ogląda podgląd. Telefon łączy się z serwerem na komputerze:

  * w tej samej sieci Wi-Fi: http://<ip-komputera>:8765/m
  * z internetu: tunel Cloudflare (cloudflared) → https://<losowy>.trycloudflare.com/m
    albo stały adres z nazwanego tunelu (token + url w dane/ustawienia.json)

Każde żądanie spoza komputera (także przez tunel, który przychodzi z 127.0.0.1,
ale ma nagłówki Cloudflare) musi mieć token sparowanego urządzenia. Token dostaje
telefon przy skanowaniu kodu QR (jednorazowy kod ważny 10 minut) i trzyma go
w localStorage oraz ciasteczku. Lista urządzeń jest w dane/telefon.json — można
je unieważnić pojedynczo z okna na komputerze.
"""

import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request

KOD_ZNANE = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # bez I, O, 0, 1 — łatwo przepisać z ekranu
KOD_WAZNOSC = 600                                # s
DODATKOWE_SCIEZKI = ["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"]


def _sha(tekst):
    return hashlib.sha256(tekst.encode()).hexdigest()


def _czytaj(sciezka, domyslnie):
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


def _gdzie(binarka):
    sciezki = os.pathsep.join([os.environ.get("PATH", "")] + DODATKOWE_SCIEZKI)
    return shutil.which(binarka, path=sciezki)


class Telefon:
    def __init__(self, dane_dir, port_fn, ustawienia_fn):
        self.plik = os.path.join(dane_dir, "telefon.json")
        self.port_fn = port_fn              # funkcja → numer portu serwera
        self.ustawienia_fn = ustawienia_fn
        self._lock = threading.Lock()
        self.tunel = {"wlaczony": False, "stan": "wylaczony", "url": None, "blad": None}
        self._tunel_proc = None
        self._tunel_stop = threading.Event()
        self._tunel_watek = None
        self._kod_pokazany = None           # ostatni kod tylko w pamięci: żeby UI mogło pokazać QR

    # ------------------------------------------------------------ stan/kody

    def _stan_plik(self):
        d = _czytaj(self.plik, {})
        d.setdefault("urzadzenia", [])
        d.setdefault("kody", [])
        return d

    def _zapisz_stan(self, d):
        _zapisz(self.plik, d)

    def nowy_kod(self):
        """Jednorazowy kod parowania (ważny 10 min) + adresy, pod którymi telefon może się połączyć."""
        with self._lock:
            d = self._stan_plik()
            teraz = time.time()
            d["kody"] = [k for k in d["kody"] if k.get("wygasa", 0) > teraz]
            kod = "".join(secrets.choice(KOD_ZNANE) for _ in range(6))
            d["kody"].append({"hash": _sha(kod), "wygasa": teraz + KOD_WAZNOSC})
            d["kody"] = d["kody"][-5:]
            self._zapisz_stan(d)
            self._kod_pokazany = {"kod": kod, "wygasa": teraz + KOD_WAZNOSC}
        return {"kod": kod, "wygasa": teraz + KOD_WAZNOSC, "waznosc": KOD_WAZNOSC,
                "adresy": self.adresy(kod)}

    def adresy(self, kod=""):
        port = self.port_fn()
        wynik = []
        for ip in adresy_lan():
            wynik.append({"etykieta": "Ta sieć Wi-Fi", "url": f"http://{ip}:{port}/m?paruj={kod}"})
        turla = self.tunel.get("url")
        if self.tunel.get("wlaczony") and turla:
            wynik.append({"etykieta": "Internet (dowolna sieć)", "url": f"{turla}/m?paruj={kod}"})
        return wynik

    def paruj(self, kod, nazwa):
        """Zamienia jednorazowy kod na trwały token urządzenia."""
        kod = re.sub(r"[^A-Za-z0-9]", "", (kod or "")).upper()
        nazwa = (nazwa or "").strip()[:40] or "Telefon"
        if len(kod) != 6:
            raise ValueError("Nieprawidłowy kod parowania")
        with self._lock:
            d = self._stan_plik()
            teraz = time.time()
            h = _sha(kod)
            if not any(k.get("hash") == h and k.get("wygasa", 0) > teraz for k in d["kody"]):
                raise ValueError("Kod parowania jest zły albo wygasł. Wygeneruj nowy kod na komputerze.")
            d["kody"] = [k for k in d["kody"] if k.get("hash") != h]
            token = secrets.token_urlsafe(32)
            urz = {"id": secrets.token_hex(4), "nazwa": nazwa, "token": _sha(token),
                   "utworzono": teraz, "ostatnio": teraz}
            d["urzadzenia"].append(urz)
            self._zapisz_stan(d)
        return {"token": token, "id": urz["id"], "nazwa": nazwa}

    def wazny_token(self, token):
        if not token:
            return False
        h = _sha(token)
        with self._lock:
            d = self._stan_plik()
            urz = next((u for u in d["urzadzenia"] if u.get("token") == h), None)
            if not urz:
                return False
            # nie zapisujemy czasu przy każdym żądaniu (co 2 s przy podglądzie) — raz na minutę
            if time.time() - urz.get("ostatnio", 0) > 60:
                urz["ostatnio"] = time.time()
                self._zapisz_stan(d)
            return True

    def urzadzenie(self, token):
        if not token:
            return None
        h = _sha(token)
        d = self._stan_plik()
        u = next((u for u in d["urzadzenia"] if u.get("token") == h), None)
        if not u:
            return None
        return {"id": u["id"], "nazwa": u["nazwa"], "utworzono": u["utworzono"], "ostatnio": u["ostatnio"]}

    def usun_urzadzenie(self, uid):
        with self._lock:
            d = self._stan_plik()
            d["urzadzenia"] = [u for u in d["urzadzenia"] if u.get("id") != uid]
            self._zapisz_stan(d)
        return {"ok": True}

    def stan(self):
        d = self._stan_plik()
        urz = [{k: u.get(k) for k in ("id", "nazwa", "utworzono", "ostatnio")} for u in d["urzadzenia"]]
        kod = self._kod_pokazany
        if kod and kod["wygasa"] > time.time():
            kod = {"kod": kod["kod"], "wygasa": kod["wygasa"], "adresy": self.adresy(kod["kod"])}
        else:
            kod = None
        with self._lock:
            wl = self._stan_plik().get("tunel_wlaczony", False)
        return {"tunel": dict(self.tunel), "tunel_wlaczony": wl, "cloudflared": bool(_gdzie("cloudflared")),
                "adresy_lan": [f"http://{ip}:{self.port_fn()}" for ip in adresy_lan()],
                "urzadzenia": urz, "kod": kod}

    # ------------------------------------------------------------ tunel Cloudflare

    def tunel_wlacz(self):
        with self._lock:
            d = self._stan_plik()
            d["tunel_wlaczony"] = True
            self._zapisz_stan(d)
            self.tunel.update(wlaczony=True)
        self._start_tunelu()
        return self.stan()

    def tunel_wylacz(self):
        with self._lock:
            d = self._stan_plik()
            d["tunel_wlaczony"] = False
            self._zapisz_stan(d)
            self.tunel.update(wlaczony=False)
        self._stop_tunelu()
        return self.stan()

    def przy_starcie(self):
        """Po uruchomieniu serwera: wznów tunel, jeśli był włączony."""
        if self._stan_plik().get("tunel_wlaczony"):
            self.tunel.update(wlaczony=True)
            self._start_tunelu()

    def sprzataj(self):
        with self._lock:
            self.tunel["wlaczony"] = False
        self._stop_tunelu()

    def _start_tunelu(self):
        if self._tunel_watek and self._tunel_watek.is_alive():
            return
        self._tunel_stop.clear()
        self._tunel_watek = threading.Thread(target=self._petla_tunelu, daemon=True)
        self._tunel_watek.start()

    def _stop_tunelu(self):
        self._tunel_stop.set()
        p = self._tunel_proc
        if p and p.poll() is None:
            try:
                p.terminate()
            except OSError:
                pass
        self.tunel.update(stan="wylaczony", url=None, blad=None)

    def _adres_odpowiada(self, url, proby=3):
        """Czy publiczny adres tunelu naprawdę otwiera aplikację (strona /m bez tokenu zwraca 200)."""
        for i in range(proby):
            if self._tunel_stop.is_set():
                return False
            try:
                r = urllib.request.urlopen(url.rstrip("/") + "/m", timeout=5)
                if r.status == 200:
                    return True
            except (urllib.error.URLError, OSError, ValueError):
                pass
            time.sleep(2 + i)
        return False

    def _petla_tunelu(self):
        proby = 0
        while not self._tunel_stop.is_set():
            if not self.tunel.get("wlaczony"):
                break
            binarka = _gdzie("cloudflared")
            if not binarka:
                self.tunel.update(stan="blad", blad="Brak cloudflared. Zainstaluj: brew install cloudflared")
                break
            ust = self.ustawienia_fn() or {}
            token, staly_url = (ust.get("tunel_token") or "").strip(), (ust.get("tunel_url") or "").strip()
            if token and staly_url:
                polecenie = [binarka, "tunnel", "--no-autoupdate", "run", "--token", token]
                url = staly_url.rstrip("/")
                self.tunel.update(stan="laczy", url=url, blad=None)
            else:
                polecenie = [binarka, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{self.port_fn()}"]
                url = None
                self.tunel.update(stan="laczy", url=None, blad=None)
            try:
                p = subprocess.Popen(polecenie, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                     bufsize=1)
                self._tunel_proc = p
            except OSError as e:
                self.tunel.update(stan="blad", blad=str(e))
                break
            znalezione = bool(url)
            zarejestrowany = bool(token and staly_url)   # nazwany tunel: adres jest znany z ustawień
            ostatnia = ""
            for linia in p.stdout:
                if self._tunel_stop.is_set():
                    break
                if linia.strip():
                    ostatnia = linia.strip()[-220:]
                if not znalezione:
                    m = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", linia)
                    if m:
                        url = m.group(0)
                        znalezione = True
                if "Registered tunnel connection" in linia:
                    zarejestrowany = True
                if znalezione and zarejestrowany and self.tunel.get("stan") == "laczy":
                    # cloudflared wypisuje adres, zanim bramka Cloudflare zdąży go obsłużyć (czasem
                    # wcale — np. przy zerwanej rejestracji DNS). Sprawdzamy, czy adres naprawdę odpowiada.
                    url = (url or "").rstrip("/")
                    if self._adres_odpowiada(url):
                        self.tunel.update(stan="dziala", url=url, blad=None)
                    else:
                        self.tunel.update(stan="blad", url=url, blad=(
                            "Tunel Cloudflare nie odpowiada pod przydzielonym adresem. "
                            "Spróbuj wyłączyć i włączyć tunel albo ustaw stały adres (nazwany tunel)."))
                        p.terminate()
            p.wait()
            if self._tunel_stop.is_set() or not self.tunel.get("wlaczony") or self.tunel.get("stan") == "blad":
                break
            proby += 1
            if proby > 20:
                self.tunel.update(stan="blad", blad="Tunel Cloudflare nie zdołał wystartować (sprawdź internet)")
                break
            self.tunel.update(stan="laczy", url=None,
                              blad=(f"Tunel się rozłączył, ponawiam ({proby}): {ostatnia[:160]}" if proby > 1 else None))
            time.sleep(min(3 * proby, 15))
        if self.tunel.get("stan") != "blad":
            self.tunel.update(stan="wylaczony", url=None)


def adresy_lan():
    """Adresy IP tego komputera w sieci lokalnej (najpierw ten, którym wychodzi do internetu)."""
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.3)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127."):
            ips.append(ip)
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in ips and not ip.startswith("127.") and not ip.startswith("169.254."):
                ips.append(ip)
    except OSError:
        pass
    return ips
