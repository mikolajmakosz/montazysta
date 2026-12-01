"""Dokładne granice słów: wymuszone wyrównanie tekstu do dźwięku (model akustyczny MMS, lokalnie, ONNX).

  ~/.cache/montazysta-percepcja/venv/bin/python wyrownaj_slowa.py NAGRANIE --slowa X.slowa.json [--od S --do S]
        [--json wynik.json] [--tekst]
  (albo --napis "jeżeli myślisz, że możesz zawalić egzamin" zamiast --slowa)

1.12.2026 (ZASADY GETAFE): Whisper zgaduje czasy słów z uwagi modelu tekstowego — przy przeciągniętej samogłosce
(„żeee… możesz”) przesunął „możesz” o 0,5 s w miejsce pauzy, a cięcia stawiane na takich czasach ucinały głoski.
Model akustyczny wie, jak brzmi każda litera, więc kładzie znany tekst na dźwięk z dokładnością ~20 ms.
Tekst bierzemy z transkrypcji (Whisper dobrze rozpoznaje SŁOWA, źle ich CZASY) i tylko przesuwamy czasy.

Środowisko (raz): python3.14 -m venv ~/.cache/montazysta-percepcja/venv &&
  ~/.cache/montazysta-percepcja/venv/bin/pip install ctc-forced-aligner
Model (~1,2 GB) pobiera się sam przy pierwszym użyciu do ~/.cache/montazysta-percepcja/mms_aligner.onnx.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

KAT = os.path.expanduser("~/.cache/montazysta-percepcja")
MODEL = os.path.join(KAT, "mms_aligner.onnx")
VENV_PY = os.path.join(KAT, "venv", "bin", "python")

try:
    import ctc_forced_aligner  # noqa: F401
except ImportError:
    # uruchomione zwykłym python3 (np. przez Claude'a w aplikacji, który ma tylko python3): przejdź do venv
    if os.path.exists(VENV_PY) and os.path.realpath(sys.executable) != os.path.realpath(VENV_PY):
        os.execv(VENV_PY, [VENV_PY, os.path.abspath(__file__)] + sys.argv[1:])
    sys.exit("✗ brak środowiska alignera — instrukcja w README.md obok")


def wyrownaj(nagranie, tekst_slowa, od=0.0, do=None):
    import onnxruntime  # noqa: F401  (błąd tu = brak środowiska, patrz docstring)
    import ctc_forced_aligner as cfa
    cfa.ensure_onnx_model(MODEL, cfa.MODEL_URL)
    sesja = onnxruntime.InferenceSession(MODEL)
    tok = cfa.Tokenizer()
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "a.wav")
        pol = ["ffmpeg", "-v", "error", "-ss", f"{od:.3f}"] + (["-t", f"{do - od:.3f}"] if do else []) + \
              ["-i", nagranie, "-vn", "-ac", "1", "-ar", "16000", wav]
        subprocess.run(pol, check=True)
        fala = cfa.load_audio(wav)
    emisje, _ = cfa.generate_emissions(sesja, fala, batch_size=4)
    # biblioteka zaokrągla krok W GÓRĘ (20,02 ms → 21 ms): każde kolejne słowo dryfuje, po 6 s o pół sekundy
    krok = len(fala) * 1000 / emisje.shape[0] / 16000
    tekst = " ".join(tekst_slowa)
    tokeny, tekst_gw = cfa.preprocess_text(tekst, romanize=True, language="pol")
    segmenty, wyniki, blank = cfa.get_alignments(emisje, tokeny, tok)
    zakresy = cfa.get_spans(tokeny, segmenty, blank)
    slowa = cfa.postprocess_results(tekst_gw, zakresy, krok, wyniki)
    if len(slowa) != len(tekst_slowa):
        print(f"⚠ wyrównałem {len(slowa)} słów z {len(tekst_slowa)}", file=sys.stderr)
    return [{"tekst": oryg, "start": round(od + s["start"], 3), "koniec": round(od + s["end"], 3),
             "pewnosc": round(float(s["score"]), 2)} for oryg, s in zip(tekst_slowa, slowa)]


def nadmiarowe(nagranie, slowa, min_s=0.15):
    """Dźwięk mowy, któremu nie odpowiada żadne słowo tekstu: „eee”, przeciągnięta samogłoska, strzęp
    głoski z sąsiedniego słowa, oddech przed słowem. Tak brzmi każdy „dziwny dźwięk”, który zgłasza Mikołaj
    (1.12: „że… eee możesz” — Whisper dokleił „e” do „że” i nikt tego nie widział w transkrypcji)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import numpy as np
    import dzwiek
    a = dzwiek.wczytaj(nagranie)
    db, hf, _ = dzwiek.cechy(a)
    glosne = db[db > np.percentile(db, 10) + 15]
    mowa_poz = float(np.percentile(glosne if len(glosne) > 20 else db, 75))   # krótki plik bez ciszy
    glos = db >= mowa_poz - 20
    pokryte = np.zeros(len(db), bool)
    for w in slowa:
        pokryte[max(0, int((w["start"] - 0.05) / 0.01)):int((w["koniec"] + 0.15) / 0.01)] = True
    zle, i = [], 0
    while i < len(glos):
        if glos[i] and not pokryte[i]:
            j = i
            while j < len(glos) and glos[j] and not pokryte[j]:
                j += 1
            if (j - i) * 0.01 >= min_s:
                zle.append({"od": round(i * 0.01, 2), "do": round(j * 0.01, 2),
                            "szum": bool(hf[i:j].mean() > 0.45)})
            i = j
        else:
            i += 1
    return zle


def main():
    ap = argparse.ArgumentParser(description="Dokładne granice słów (wymuszone wyrównanie, MMS)")
    ap.add_argument("nagranie")
    ap.add_argument("--slowa", help="transkrypcja *.slowa.json — bierze słowa z zakresu --od/--do")
    ap.add_argument("--napis", help="tekst do wyrównania zamiast --slowa")
    ap.add_argument("--od", type=float, default=0.0)
    ap.add_argument("--do", type=float)
    ap.add_argument("--json")
    ap.add_argument("--tekst", action="store_true")
    ap.add_argument("--sprawdz", action="store_true",
                    help="wypisz dźwięki mowy, których nie pokrywa żadne słowo tekstu (eee, strzępy, przeciągnięcia)")
    a = ap.parse_args()
    if a.napis:
        slowa = a.napis.split()
    elif a.slowa:
        dane = json.load(open(a.slowa))
        dane = dane["slowa"] if isinstance(dane, dict) else dane
        slowa = [w["tekst"] for w in dane if w["start"] >= a.od - 0.05 and (a.do is None or w["start"] < a.do)]
    else:
        sys.exit("✗ podaj --slowa albo --napis")
    wynik = wyrownaj(a.nagranie, slowa, a.od, a.do)
    dane = {"plik": a.nagranie, "slowa": wynik}
    if a.sprawdz:
        dane["poza_tekstem"] = nadmiarowe(a.nagranie, wynik) if not a.od and not a.do else []
    if a.json:
        json.dump(dane, open(a.json, "w"), ensure_ascii=False, indent=1)
    if a.sprawdz:
        for z in dane["poza_tekstem"]:
            print(f"DŹWIĘK SPOZA TEKSTU {z['od']:.2f}–{z['do']:.2f} s"
                  + (" (szum: oddech/strzęp głoski)" if z["szum"] else " (dźwięczny: eee / przeciągnięta samogłoska)"))
    if a.tekst:
        print(" ".join(f"{w['tekst']}[{w['start']:.2f}-{w['koniec']:.2f}]" for w in wynik))
    else:
        if not a.sprawdz:
            print(json.dumps(dane, ensure_ascii=False))


if __name__ == "__main__":
    main()
