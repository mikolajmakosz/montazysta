# Telefon: architektura dostępu z telefonu

Telefon nie renderuje filmów i nie woła Claude'a. **Cała ciężka praca zostaje na Macu**
(Claude Code na subskrypcji claude.ai, HyperFrames + ffmpeg, lokalny model Parakeet). Telefon jest
**pilotem i nadajnikiem**: wrzuca klipy z galerii, zaznacza tekst, zleca montaż, poprawki i render,
ogląda podgląd i gotowy film.

Dlaczego tak: render 1080×1920/60 kl./s i transkrypcja lokalna są za ciężkie na telefon, a montaż
korzysta z subskrypcji Claude Code zalogowanej na Macu (bez płatnego API i bez kosztów chmury).
Gdyby montaż miał działać przy wyłączonym Macu, trzeba by przenieść cały silnik do chmury
(płatne API Anthropic, serwer GPU do renderu, kolejka zadań) — to osobny etap opisany na końcu.

## Schemat

```
  iPhone (Safari / PWA „Dodaj do ekranu początkowego”)
        │  HTTPS (internet)  ──►  tunel Cloudflare (cloudflared)  ──┐
        │  HTTP  (ta sama Wi-Fi) ───────────────────────────────────┤
        ▼                                                           ▼
  serwer.py na Macu  ◄── żądania z telefonu (token urządzenia + allowlista tras)
        │
        ├─ /m, /web/m.*        mobilny interfejs PWA (web/m.html, m.css, m.js)
        ├─ /api/upload         strumieniowy upload klipów z telefonu (XHR z postępem)
        ├─ /api/projekt…       zaznaczenia, typy, styl, opis, feedback
        ├─ /api/generuj, /api/render, /api/zadania   zlecenia i postęp w czasie rzeczywistym
        ├─ /plik               podgląd.mp4 i gotowy film (Range) — tylko pliki projektów
        └─ telefon.py          sparowanie, tokeny urządzeń, tunel Cloudflare
```

## Bezpieczeństwo

- Serwer słucha na `0.0.0.0`, ale **żądanie z zewnątrz** (inne IP niż pętla zwrotna, inny `Host`
  niż `127.0.0.1`/`localhost`, albo obecne nagłówki Cloudflare `Cf-Connecting-Ip`,
  `X-Forwarded-For`, `Cf-Ray`) **musi mieć token sparowanego urządzenia**.
  To ważne, bo tunel `cloudflared` łączy się z serwerem z `127.0.0.1` — sam adres nie wystarcza,
  dlatego `Obsluga.jest_zdalne()` sprawdza też nagłówki Cloudflare i `Host`.
- Sparowanie: na komputerze **Telefon → Pokaż kod QR**. Kod ma 6 znaków, ważność 10 minut, jest
  jednorazowy; do serwera trafia tylko jego hash SHA-256. Telefon wymienia kod na własny token
  (32 znaki, losowy), zapisuje go w `localStorage` i ciasteczku `HttpOnly`; serwer trzyma hash
  tokenu w `dane/telefon.json`. Urządzenie można unieważnić pojedynczo (przycisk **Usuń**).
- Token telefonu **nie daje pełnego dostępu**: działa tylko na allowliście tras
  (`ZDALNE_TRASY` / `zdalne_dopuszczone()` w `serwer.py`). Zablokowane są m.in. ustawienia
  (e-mail do iMessage, tokeny), wybór folderów na dysku, pokazywanie w Finderze, style, scenariusze,
  kod aplikacji i pliki spoza projektów. `/api/stan` dla telefonu nie zwraca ustawień prywatnych.
- Telefon może otwierać i zmieniać tylko projekty z listy ostatnich lub z katalogu projektów
  (`MONTAZYSTA_PROJEKTY`, domyślnie `~/Movies/Montażysta`); nowe projekty z telefonu powstają
  wyłącznie w tym katalogu (`/api/telefon/projekt`). `/plik` z telefonu serwuje tylko pliki
  projektów (nagrania, podglądy, materiały), nigdy kodu ani presetów.
- HTTP w sieci lokalnej jest bez TLS (zaufana domowa Wi-Fi). Przez internet zawsze idzie HTTPS
  tunelu Cloudflare. Na stały adres zalecany jest nazwany tunel Cloudflare (własna domena).

## Jak telefon łączy się z komputerem

| Sposób | Kiedy działa | Konfiguracja |
| --- | --- | --- |
| **Ta sieć Wi-Fi** | telefon i Mac w tej samej sieci | nic — adres `http://<ip-Maca>:<port>/m` jest w panelu Telefon |
| **Szybki tunel Cloudflare** (`cloudflared tunnel --url …`) | dowolna sieć telefonu, dopóki Mac działa i ma internet | jedno kliknięcie „Dostęp z internetu” |
| **Stały adres (nazwany tunel Cloudflare)** | jak wyżej + adres nie zmienia się po restarcie | token tunelu + `https://…` w „Stały adres z internetu” |
| **Tailscale Funnel** (opcjonalnie) | jak wyżej, bez własnej domeny | zainstaluj Tailscale na Macu i telefonie, włącz Funnel na porcie serwera i wpisz adres `https://<mac>.<tailnet>.ts.net` jako stały adres |

Szybki tunel Cloudflare bywa kapryśny: `cloudflared` potrafi wypisać adres, zanim Cloudflare
przydzieli mu DNS (objawia się to błędem 530 / NXDOMAIN). Dlatego `telefon.py` po zarejestrowaniu
tunelu sprawdza, czy publiczny adres naprawdę otwiera `/m` — dopiero wtedy pokazuje „internet działa”,
a w przeciwnym razie „błąd tunelu”. Szybki tunel ma też nowy adres po każdym restarcie (trzeba
zeskanować nowy QR). Do codziennego użytku poza domem lepszy jest stały adres.

### Stały adres (nazwany tunel Cloudflare) — kroki

1. W Cloudflare Zero Trust → **Networks → Tunnels → Create a tunnel** (typ: Cloudflared).
2. Skopiuj **token** tunelu.
3. W zakładce **Public Hostname** dodaj np. `montaz.twojadomena.pl` → Service: `HTTP` →
   `localhost:8765` (aplikacja desktopowa domyślnie używa portu 8765; jeśli jest zajęty, wybiera
   kolejny wolny — wtedy w Cloudflare wpisz port widoczny w panelu Telefon przy adresie Wi-Fi).
4. W Montażyście: **Telefon → Stały adres z internetu** → wklej token i `https://montaz.twojadomena.pl`
   → **Zapisz stały adres**, potem włącz **Dostęp z internetu**.
5. Zeskanuj kod QR — telefon dostaje token i od tej pory ten sam adres działa po restarcie Maca.

## Co telefon umie (web/m.html, m.css, m.js)

- **Projekty:** lista ostatnich, nowy projekt (nazwa + notatka) w katalogu projektów.
- **Klipy:** upload z galerii / plików / aparatu (`<input type=file multiple accept="video/*,audio/*,image/*">`),
  XHR z paskiem postępu, zdjęcia idą do biblioteki materiałów; lista z postępem przygotowania
  (proxy → transkrypcja), ponów po błędzie; notatka o filmie, styl napisów, wyrównanie głośności,
  usuwanie szumów.
- **Tekst:** transkrypcja z kolorami typów; stuknięcie pierwszego i ostatniego słowa zaznacza zakres,
  dolny pasek wybiera **Ja / Division / B-roll / Wytnij** (albo usuwa oznaczenie). Zapis idzie
  tym samym `/api/projekt/zapisz` co z komputera (z wersją strony, żeby stara karta nie nadpisała
  nowszych danych).
- **Film:** postęp i log zadania na żywo (co 2 s, także po zablokowaniu telefonu), zatrzymanie
  zadania, podgląd `podglad.mp4`, gotowy film + pobieranie, **Opis montażu → Montuj według opisu**,
  **Feedback → Wyślij feedback i popraw** (ta sama rozmowa Claude'a co „Popraw” na komputerze),
  **Generuj podgląd / Montaż od nowa / Render finalny / Odśwież podgląd**.
- **PWA:** manifest + ikony (`Dodaj do ekranu początkowego`), ciemny pasek nawigacji na dole,
  bezpieczne marginesy iPhone'a. Bez service workera (interfejs wymaga połączenia z Maciem).
- **Powiadomienia:** po zakończeniu montażu/renderu serwer wysyła iMessage na numer z ustawień
  (dotychczasowa funkcja `powiadom_o_koncu`) — więc telefon dostaje powiadomienie nawet przy
  zablokowanym ekranie, bez dodatkowych usług.

Czego telefon **nie** robi (świadomie, w tej wersji): komentarze na osi czasu, prostokąty na
miniaturce, budowa stylów z filmu-wzoru, wybór pojedynczych presetów i grafik do fragmentu
(nowy fragment dostaje domyślny preset/grafiki z projektu; można je zmienić na komputerze),
zaznaczanie przez wiele klipów naraz jako jedna „scena”, scenariusze.

## Nowe/zmienione trasy

| Trasa | Kto | Co |
| --- | --- | --- |
| `GET /m` | każdy | mobilny interfejs PWA (bez tokenu pokazuje ekran parowania) |
| `POST /api/telefon/paruj` | każdy z ważnym kodem | `{kod, nazwa}` → token urządzenia + ciasteczko |
| `GET /api/telefon/ja` | sparowany telefon | informacje o urządzeniu |
| `POST /api/telefon/projekt` | sparowany telefon | nowy projekt w katalogu projektów |
| `GET /api/telefon` | tylko komputer | stan tunelu, adresy LAN, sparowane urządzenia, aktualny kod QR |
| `POST /api/telefon/kod` | tylko komputer | nowy jednorazowy kod (10 min) + adresy z kodem |
| `POST /api/telefon/tunel` | tylko komputer | `{wlacz}` — włącz/wyłącz tunel Cloudflare |
| `POST /api/telefon/urzadzenie/usun` | tylko komputer | unieważnij token telefonu |
| `POST /api/telefon/staly` | tylko komputer | zapisz token + adres nazwanego tunelu (`dane/ustawienia.json`) |

Pliki danych telefonu: `dane/telefon.json` (urządzenia z hashami tokenów, kody, `tunel_wlaczony`).
Po zmianie `MONTAZYSTA_PROJEKTY` projekty spoza katalogu nadal działają, jeśli są na liście
ostatnich. Serwer uruchomiony bez zmiennych środowiskowych działa jak dotąd (projekty w `ANIM`).

## Ograniczenia i następny krok (chmura, gdyby Mac był wyłączony)

Obecnie telefon działa tylko wtedy, gdy Mac jest włączony i ma internet (bo tam jest silnik).
Jeśli kiedyś montaż ma startować z telefonu przy wyłączonym Macu:

1. **Kolejka w chmurze:** Cloudflare Worker + R2 (lub Supabase/S3) — telefon wrzuca klipy i
   zlecenie do „skrzynki”, a aplikacja na Macu (ten sam `serwer.py` z dodatkowym wątkiem
   `kolejka.py`, łączącym się outbound WebSocketem) odbiera je, gdy się włączy. Telefon widzi
   status „czeka na komputer”. Koszt: 0 zł w darmowych progach R2/Workers, bez własnego serwera.
2. **Montaż w chmurze:** wymaga klucza API Anthropic (płatne tokeny) zamiast subskrypcji Claude
   Code, serwera z ffmpeg/HyperFrames (VPS/Cloud Run) i miejsca na nagrania — istotnie droższe
   i zmienia model rozliczeń. Sensowne tylko, gdyby montaż miał działać bez żadnego Maca.
