# Percepcja: oczy i uszy montażu

Wszystko liczy się lokalnie na Macu, za 0 zł. Powstało 1.12.2026 po serii poprawek „Zasad Getafe”, gdzie każdy błąd
cięcia wziął się z decyzji podjętej na samym tekście transkrypcji.

| Narzędzie | Uruchom | Co daje |
|---|---|---|
| `wyrownaj_slowa.py` | `~/.cache/montazysta-percepcja/venv/bin/python wyrownaj_slowa.py NAGRANIE --napis "tekst" [--od S --do S] --tekst [--sprawdz]` | Czasy słów z modelu akustycznego MMS (~20–40 ms). `--sprawdz`: mowa, której nie pokrywa żadne słowo (eee, powtórzenie, strzęp głoski, oddech). |
| `dzwiek.py` | `python3 dzwiek.py NAGRANIE [--od --do] [--slowa X.slowa.json] --tekst` | Pauzy, oddechy, bezpieczne punkty cięcia, przeciągnięte samogłoski, głośność/dynamika słów. |
| `obraz.py` | `python3 obraz.py WIDEO [--od --do] --tekst --arkusz arkusz.jpg` | Ujęcia z etykietą (akcja / wywiad / pusty / nieostre), ruch kamery i akcji, ostrość, twarz, kadr 9:16 ustawiony na akcję, arkusz do obejrzenia. |
| `../../APLIKACJA DO MONTAŻU/odsluch_ciec.py` | `python3 odsluch_ciec.py <projekt> [--bez-whispera]` | Odsłuch gotowego podglądu: ucięte głoski, urwane słowa, przerwy, mowa zjedzona przez odszumianie, dźwięki spoza tekstu, tekst z zaznaczonymi cięciami. Aplikacja uruchamia go po każdym podglądzie. |

## Środowisko

- `dzwiek.py`, `obraz.py`, `odsluch_ciec.py` → systemowy `python3` (numpy, OpenCV 5; twarze przez Apple Vision, `twarze.swift`
  kompiluje się sam).
- `wyrownaj_slowa.py` → osobny venv, żeby nie ruszać Pythona aplikacji:
  `python3.14 -m venv ~/.cache/montazysta-percepcja/venv && ~/.cache/montazysta-percepcja/venv/bin/pip install ctc-forced-aligner unidecode`
  (torch też jest w venvie, ale aligner go nie potrzebuje). Model MMS (1,2 GB) leży w `~/.cache/montazysta-percepcja/mms_aligner.onnx`.

## Czego świadomie nie ma

- **Gemini oglądający proxy**: każde wywołanie kosztuje, a arkusz klatek z `obraz.py` Claude czyta sam (Read) za darmo.
  Transkrypcja Gemini jest już w skillu `transkrypcja`, gdyby kiedyś była potrzebna.
- **Bity muzyki (librosa)**: rolki TFF nie tną pod muzykę. Gdy pojawi się format z muzyką, dopisz `--muzyka` do `dzwiek.py`.
- **Silero VAD**: obwiednia co 10 ms z `dzwiek.py` + wyrównanie MMS dają dokładniejsze granice niż VAD (ramki 30 ms).

## Pułapki, które już kosztowały poprawki

- Whisper dokleja „eee” do sąsiedniego słowa i scala powtórzenia („nie ma… nie ma cię” → „nie ma cię”): sprawdzaj `--sprawdz`.
- Aligner też się myli (~0,2 s przy „myślisz, że” zlanym w „myśliszże”): przy rozbieżności Whisper vs aligner
  przesłuchaj kawałek Whisperem na wycinku 0,5–1 s.
- `ctc_forced_aligner` zaokrągla krok w górę (patch w `wyrownaj_slowa.py`).
