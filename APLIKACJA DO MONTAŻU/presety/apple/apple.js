/* APPLE: biblioteka wyglądu i ruchu w stylu Apple dla przebitek HyperFrames (5.11.2026).
   Zasady stylu: presety/apple/STYL_APPLE.md. Wstawianie: w przebitce osobny tag script z samym znacznikiem
   apple w podwójnych klamrach, PRZED skryptem przebitki; zbuduj_rolke.py podmienia go na ten plik.
   (W tym pliku nie pisz zamykającego tagu skryptu ani znaczników w klamrach: przeglądarka albo generator
   wzięłyby je dosłownie.)

   Wszystko działa na osi czasu GSAP przebitki (tl) i w czasie przebitki (sekundy od jej startu, czyli to,
   co daje znacznik czasu planu), więc render klatka po klatce zawsze wygląda tak samo.

   Najważniejsze:
     Apple.sprezyna("zwinna")                 → {ease, czas}  sprężyna jak w iOS (gladka / zwinna / sprezysta)
     Apple.wejscie(tl, el, t, opcje)          → wejście z rozmycia, z dołu albo ze skali, na sprężynie
     Apple.wyjscie(tl, el, t, opcje)          → wyjście: rozmycie + lekkie zmniejszenie, 0,3 s
     Apple.kolejno(tl, els, t, opcje)         → kilka elementów po kolei (co 0,07 s)
     Apple.linia(tl, path, t, opcje)          → linia wykresu się rysuje
     Apple.rosnij(tl, els, t, opcje)          → słupki rosną od dołu po kolei
     Apple.kamera(tl, scena, t, cel, opcje)   → przelot kamery z rozmyciem ruchu i miękkim hamowaniem
     Apple.glebia(tl, els, ostry, t, opcje)   → głębia ostrości: wszystko poza `ostry` rozmyte i przygaszone
     Apple.morf(tl, el, t, ksztalt, opcje)    → płynna zmiana kształtu (pastylka → kwadrat → karta), jak Dynamic Island
     Apple.karuzela(tl, karty, kroki, opcje)  → karuzela zdjęć 3D (cover flow) z przejściami na sprężynie
     Apple.dryf(tl, el, od, do, opcje)        → powolny dryf/zbliżenie: w Apple nic nie stoi martwo
     Apple.wcisniecie(tl, el, t)              → „kliknięcie” przycisku: 0,94 i z powrotem na sprężynie
     Apple.zdjecie(src, opcje)                → <div class="a-karta a-zdjecie"> z kadrem na twarz/ognisko
     Apple.aplikacja(src, bok, opcje)         → PRAWDZIWA ikona aplikacji (plik od producenta), z cieniem Apple
     Apple.orbita(tl, els, od, do, opcje)     → elementy krążą po elipsie wokół środka (przód nad, tył pod nim)
     Apple.napis(tekst, x, y, opcje)          → napis, o który Mikołaj WPROST prosi (np. nazwa modelu nad wideo)
   Klasy CSS: a-scena, a-karta, a-szklo, a-ciemna, a-pastylka, a-ikona, a-belka (szara belka zamiast
   linijki tekstu; .jasna, w a-ciemna jasna), a-tlo (pełne tło Apple, tylko gdy przebitka ma zasłonić kadr).

   BEZ TEKSTU (Mikołaj 5.11.2026): jedyny tekst w filmie to jego napisy. W grafice żadnych słów, liczb,
   etykiet ani podpisów — znaczenie niosą kształty, ikony (SVG), zdjęcia, wykresy i belki-szkielety.
   WYJĄTEK (6.11): napis, o który Mikołaj wprost prosi w opisie/notatce/feedbacku → tylko Apple.napis(). */
(function () {
  if (window.Apple) return;

  // ---------- wygląd ----------
  const CSS = `
  :root { --a-tlo: #f8f8f6; --a-tekst: #1d1d1f; --a-tekst2: #6e6e73; --a-niebieski: #0071e3;
    --a-zielony: #34c759; --a-czerwony: #ff3b30; --a-pomaranczowy: #ff9500; --a-zolty: #ffcc00;
    --a-cien: 0 1px 2px rgba(0,0,0,.04), 0 8px 24px rgba(0,0,0,.07), 0 28px 60px rgba(0,0,0,.09);
    --a-cien-maly: 0 1px 2px rgba(0,0,0,.05), 0 6px 16px rgba(0,0,0,.08);
    --a-font: "Helvetica Neue", Helvetica, Arial, sans-serif; }
  .a-scena { position: absolute; inset: 0; transform-origin: 50% 50%; will-change: transform, filter; }
  .a-tlo { position: absolute; inset: 0; background: var(--a-tlo); }
  .a-karta { position: absolute; background: #fff; border-radius: 56px; corner-shape: superellipse(1.6);
    box-shadow: var(--a-cien); overflow: hidden; font-family: var(--a-font); color: var(--a-tekst); }
  .a-karta.a-ciemna { background: #1d1d1f; color: #f5f5f7; }
  .a-szklo { position: absolute; border-radius: 56px; corner-shape: superellipse(1.6); overflow: hidden;
    background: rgba(255,255,255,.42); backdrop-filter: blur(28px) saturate(180%);
    box-shadow: inset 0 1.5px 0 rgba(255,255,255,.85), inset 0 -1px 0 rgba(255,255,255,.25), var(--a-cien);
    font-family: var(--a-font); color: var(--a-tekst); }
  .a-pastylka { border-radius: 999px !important; corner-shape: round !important; }
  .a-zdjecie img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
  .a-ikona { display: inline-flex; align-items: center; justify-content: center; border-radius: 30%;
    corner-shape: superellipse(1.6); }
  .a-app { position: absolute; filter: drop-shadow(0 14px 30px rgba(0,0,0,.18)) drop-shadow(0 2px 4px rgba(0,0,0,.08)); }
  .a-app img { display: block; width: 100%; height: 100%; object-fit: contain; }
  .a-app.na-karcie { background: #fff; border-radius: 30%; corner-shape: superellipse(1.6); filter: none;
    box-shadow: var(--a-cien); display: flex; align-items: center; justify-content: center; }
  .a-app.na-karcie img { width: 62%; height: 62%; }
  .a-orbita { position: absolute; left: 0; top: 0; }
  .a-napis { position: absolute; font-family: var(--a-font); font-weight: 600; font-size: 64px; line-height: 1.05;
    letter-spacing: -0.015em; color: var(--a-tekst); white-space: nowrap; }
  .a-belka { display: block; height: 18px; border-radius: 999px; background: #e6e6eb; flex: none; }
  .a-belka.jasna { background: #f0f0f3; }
  .a-ciemna .a-belka { background: rgba(255,255,255,.28); }
  .a-ciemna .a-belka.jasna { background: rgba(255,255,255,.14); }
  `;
  const styl = document.createElement("style");
  styl.textContent = CSS;
  document.head.appendChild(styl);

  // ---------- krzywe ----------
  // sprężyna Apple: spring(duration, bounce) ze SwiftUI. ω = 2π / czas, tłumienie ζ = 1 − bounce.
  function sprezynaFn(czas, bounce) {
    const w = 2 * Math.PI / czas, z = 1 - bounce;
    const x = z < 1
      ? (t) => { const wd = w * Math.sqrt(1 - z * z);
          return 1 - Math.exp(-z * w * t) * (Math.cos(wd * t) + (z * w / wd) * Math.sin(wd * t)); }
      : (t) => 1 - Math.exp(-w * t) * (1 + w * t);
    // czas do uspokojenia (<0,1% odchylenia na stałe)
    let koniec = czas;
    for (let t = 0; t < 6; t += 0.005) if (Math.abs(1 - x(t)) > 0.001) koniec = t + 0.005;
    return { ease: (p) => (p >= 1 ? 1 : x(p * koniec)), czas: koniec };
  }
  const SPREZYNY = {
    gladka: [0.55, 0],       // SwiftUI .smooth: bez odbicia (duże ruchy, kamera, karty)
    zwinna: [0.5, 0.15],     // .snappy: ledwo widoczne odbicie (domyślna dla wejść)
    sprezysta: [0.55, 0.3],  // .bouncy: wyraźne odbicie (ikony, plakietki, „ptaszek”)
  };
  const pamiec = {};
  function sprezyna(nazwa = "zwinna") {
    if (typeof nazwa === "object") return sprezynaFn(nazwa.czas, nazwa.bounce);
    return pamiec[nazwa] || (pamiec[nazwa] = sprezynaFn(...SPREZYNY[nazwa]));
  }
  // cubic-bezier (krzywe Apple: standard 0.25,0.1,0.25,1; arkusz iOS 0.32,0.72,0,1)
  function bezier(x1, y1, x2, y2) {
    const A = (a, b) => 1 - 3 * b + 3 * a, B = (a, b) => 3 * b - 6 * a, C = (a) => 3 * a;
    const f = (t, a, b) => ((A(a, b) * t + B(a, b)) * t + C(a)) * t;
    const d = (t, a, b) => 3 * A(a, b) * t * t + 2 * B(a, b) * t + C(a);
    return (x) => {
      if (x <= 0) return 0; if (x >= 1) return 1;
      let t = x;
      for (let i = 0; i < 8; i++) { const s = d(t, x1, x2); if (Math.abs(s) < 1e-6) break; t -= (f(t, x1, x2) - x) / s; }
      return f(Math.min(Math.max(t, 0), 1), y1, y2);
    };
  }
  const KRZYWE = {
    standard: bezier(0.25, 0.1, 0.25, 1),
    arkusz: bezier(0.32, 0.72, 0, 1),      // długie, miękkie hamowanie
    wyjscie: bezier(0.4, 0, 1, 1),
    przelot: bezier(0.7, 0, 0.12, 1),      // zmierzone we wzorze: szybki start, ~0,3 s lotu, długie hamowanie
  };

  const el$ = (e) => (typeof e === "string" ? document.querySelector(e) : e);
  const lista = (e) => (typeof e === "string" ? [...document.querySelectorAll(e)] : [...e]);

  // ---------- wejścia i wyjścia ----------
  function wejscie(tl, el, t, o = {}) {
    el = el$(el);
    const sp = sprezyna(o.sprezyna || "zwinna");
    const od = o.od || "dol";                 // "dol" | "gora" | "lewo" | "prawo" | "skala"
    const dist = o.dystans ?? 60;
    const start = { opacity: 0, filter: `blur(${o.rozmycie ?? 14}px)` };
    const cel = { opacity: 1, filter: "blur(0px)" };
    const ruch = { x: 0, y: 0, scale: 1 };
    const zr = { x: 0, y: 0, scale: od === "skala" ? (o.skala ?? 0.82) : (o.skala ?? 0.96) };
    if (od === "dol") zr.y = dist; else if (od === "gora") zr.y = -dist;
    else if (od === "lewo") zr.x = -dist; else if (od === "prawo") zr.x = dist;
    gsap.set(el, { ...start, ...zr });
    tl.to(el, { ...cel, duration: o.zanik ?? 0.32, ease: KRZYWE.standard }, t);
    tl.to(el, { ...ruch, duration: sp.czas, ease: sp.ease }, t);
    return t + sp.czas;
  }
  function wyjscie(tl, el, t, o = {}) {
    el = el$(el);
    const czas = o.czas ?? 0.3;
    tl.to(el, { opacity: 0, filter: `blur(${o.rozmycie ?? 12}px)`, scale: o.skala ?? 0.94,
      y: o.y ?? 0, duration: czas, ease: KRZYWE.wyjscie }, t);
    return t + czas;
  }
  function kolejno(tl, els, t, o = {}) {
    let k = t;
    lista(els).forEach((e, i) => { k = wejscie(tl, e, t + i * (o.co ?? 0.07), o); });
    return k;
  }

  // ---------- wykresy ----------
  function rosnij(tl, els, t, o = {}) {
    const sp = sprezyna(o.sprezyna || "zwinna");
    lista(els).forEach((e, i) => {
      gsap.set(e, { scaleY: 0, transformOrigin: "50% 100%" });
      tl.to(e, { scaleY: 1, duration: sp.czas, ease: sp.ease }, t + i * (o.co ?? 0.06));
    });
    return t + lista(els).length * (o.co ?? 0.06) + sp.czas;
  }
  function linia(tl, path, t, o = {}) {
    path = el$(path);
    const L = path.getTotalLength();
    gsap.set(path, { strokeDasharray: L, strokeDashoffset: L });
    tl.to(path, { strokeDashoffset: 0, duration: o.czas ?? 1.2, ease: KRZYWE.arkusz }, t);
    if (o.wypelnienie) {
      const w = el$(o.wypelnienie);
      gsap.set(w, { opacity: 0 });
      tl.to(w, { opacity: 1, duration: (o.czas ?? 1.2) * 0.8, ease: KRZYWE.standard }, t + 0.25);
    }
    return t + (o.czas ?? 1.2);
  }

  // ---------- kamera, głębia, kształt ----------
  // scena = kontener z całą grafiką (klasa a-scena). cel = {x, y, skala}: przesunięcie i skala sceny.
  function kamera(tl, scena, t, cel, o = {}) {
    scena = el$(scena);
    const czas = o.czas ?? 0.75;
    tl.to(scena, { x: cel.x ?? 0, y: cel.y ?? 0, scale: cel.skala ?? 1, duration: czas, ease: KRZYWE.przelot }, t);
    if (o.rozmycie !== false) {
      // rozmycie ruchu tylko w najszybszym fragmencie lotu (wzór: ~0,15–0,35 s po starcie)
      tl.to(scena, { filter: `blur(${o.rozmycie ?? 10}px)`, duration: czas * 0.3, ease: "sine.in" }, t + czas * 0.08);
      tl.to(scena, { filter: "blur(0px)", duration: czas * 0.45, ease: "sine.out" }, t + czas * 0.38);
    }
    return t + czas;
  }
  function glebia(tl, els, ostry, t, o = {}) {
    const czas = o.czas ?? 0.6;
    lista(els).forEach((e) => {
      const on = e === el$(ostry);
      tl.to(e, { filter: on ? "blur(0px)" : `blur(${o.rozmycie ?? 8}px)`, opacity: on ? 1 : (o.krycie ?? 0.55),
        duration: czas, ease: KRZYWE.arkusz }, t);
    });
    return t + czas;
  }
  // ksztalt = {szer, wys, promien, x, y}: płynne przejście na sprężynie (gladka), jak Dynamic Island
  function morf(tl, el, t, ksztalt, o = {}) {
    el = el$(el);
    const sp = sprezyna(o.sprezyna || "gladka");
    const v = {};
    if (ksztalt.szer != null) v.width = ksztalt.szer;
    if (ksztalt.wys != null) v.height = ksztalt.wys;
    if (ksztalt.promien != null) v.borderRadius = ksztalt.promien;
    if (ksztalt.x != null) v.left = ksztalt.x;
    if (ksztalt.y != null) v.top = ksztalt.y;
    tl.to(el, { ...v, duration: sp.czas, ease: sp.ease }, t);
    if (o.rozmycie) {   // wzór: w szybkiej zmianie kształtu treść na chwilę się rozmywa
      tl.to(el, { filter: `blur(${o.rozmycie}px)`, duration: 0.12, ease: "sine.in" }, t);
      tl.to(el, { filter: "blur(0px)", duration: 0.3, ease: "sine.out" }, t + 0.12);
    }
    return t + sp.czas;
  }
  function wcisniecie(tl, el, t) {
    el = el$(el);
    tl.to(el, { scale: 0.94, duration: 0.12, ease: KRZYWE.standard }, t);
    const sp = sprezyna("sprezysta");
    tl.to(el, { scale: 1, duration: sp.czas, ease: sp.ease }, t + 0.12);
    return t + 0.12 + sp.czas;
  }
  function dryf(tl, el, od, do_, o = {}) {
    el = el$(el);
    tl.fromTo(el, { scale: o.z ?? 1, y: 0 }, { scale: o.do ?? 1.04, y: o.y ?? -10, duration: Math.max(do_ - od, 0.1),
      ease: "none" }, od);
  }

  // ---------- karuzela (cover flow) ----------
  // karty: elementy a-karta w kontenerze z perspektywą; kroki: [[czas, indeks środka], …]
  function karuzela(tl, karty, kroki, o = {}) {
    karty = lista(karty);
    const szer = o.odstep ?? 360, kat = o.kat ?? 36, skala = o.skala ?? 0.2;
    let v = kroki[0][1];
    const uloz = () => karty.forEach((k, i) => {
      const d = i - v, a = Math.abs(d);
      gsap.set(k, { x: Math.sign(d) * szer * (a <= 1 ? a : 1 + (a - 1) * 0.55), rotationY: -Math.max(-1, Math.min(1, d)) * kat,
        z: -a * 120, scale: 1 - Math.min(a, 2) * skala, zIndex: 100 - Math.round(a * 10),
        filter: `blur(${Math.max(a - 0.6, 0) * 4}px)`, opacity: a > 2.6 ? 0 : 1 });
    });
    const p = { get v() { return v; }, set v(x) { v = x; uloz(); } };   // setter: działa też przy seek
    uloz();
    const sp = sprezyna(o.sprezyna || "gladka");
    kroki.slice(1).forEach(([t, i]) => tl.to(p, { v: i, duration: sp.czas, ease: sp.ease }, t));
  }

  // ---------- budowanie elementów ----------
  // zdjęcie na karcie; ognisko = [x, y] 0–1 (twarz), żeby kadr jej nie uciął
  function zdjecie(src, o = {}) {
    const d = document.createElement("div");
    d.className = "a-karta a-zdjecie";
    const [fx, fy] = o.ognisko || [0.5, 0.4];
    d.innerHTML = `<img src="${src}" alt="" style="object-position:${fx * 100}% ${fy * 100}%">`;
    return d;
  }

  // PRAWDZIWA ikona aplikacji (5.11, ARTCRAFT: „nie wziąłeś faktycznie ikon Artcrafta, tylko dałeś mi jakieś
  // defaultowe”): plik ikony ze strony producenta/Wikimedia, nigdy rysowany zamiennik. bok = px.
  // na_karcie: true dla logo bez własnego tła (np. Excel, GitHub) — biały kafel z jabłkowymi rogami.
  function aplikacja(src, bok, o = {}) {
    const d = document.createElement("div");
    d.className = "a-app" + (o.na_karcie ? " na-karcie" : "");
    d.style.width = d.style.height = bok + "px";
    d.innerHTML = `<img src="${src}" alt="">`;
    return d;
  }

  // ---------- orbita (5.11, ARTCRAFT: „żeby kręciły się wokół jego zdjęcia”) ----------
  // els krążą po elipsie wokół srodek [x, y] (px kadru): z przodu (dół elipsy) większe i NAD środkiem,
  // z tyłu mniejsze, lekko rozmyte i POD nim (z-index środka: 10). Każdy element dostaje opakowanie
  // .a-orbita (to ono krąży), więc wejscie/wyjscie na samym elemencie dalej działają.
  // okrazenia = ile pełnych obrotów od „od” do „do_” (spokojnie: 0,3–0,6). Setter: działa przy seek.
  function orbita(tl, els, od, do_, o = {}) {
    els = lista(els);
    const [cx, cy] = o.srodek || [540, 300], rx = o.rx ?? 380, ry = o.ry ?? 110;
    const opak = els.map((e) => { const w = document.createElement("div"); w.className = "a-orbita";
      e.parentNode.insertBefore(w, e); w.appendChild(e); gsap.set(e, { left: 0, top: 0, xPercent: -50, yPercent: -50 }); return w; });
    let k = 0;
    const uloz = () => opak.forEach((w, i) => {
      const a = (k + i / opak.length) * 2 * Math.PI + (o.faza ?? Math.PI / 2);
      const przod = (Math.sin(a) + 1) / 2;   // 1 = najbliżej widza
      gsap.set(w, { x: cx + rx * Math.cos(a), y: cy + ry * Math.sin(a), scale: 0.7 + 0.3 * przod,
        zIndex: przod > 0.5 ? 20 : 1, filter: `blur(${((1 - przod) * 2.5).toFixed(2)}px)` });
    });
    const p = { get k() { return k; }, set k(x) { k = x; uloz(); } };
    uloz();
    tl.to(p, { k: o.okrazenia ?? 0.45, duration: Math.max(do_ - od, 0.1), ease: o.ease || "sine.inOut" }, od);
    return opak;
  }

  // NAPIS, O KTÓRY MIKOŁAJ WPROST PROSI w opisie/notatce/feedbacku (6.11: „nad tym wideo był napis Sonet 4.5”).
  // Jedyny wyjątek od zasady „bez tekstu”; generator wypisuje każdy taki napis w logu. Środek w x, y = góra.
  function napis(tekst, x, y, o = {}) {
    const d = document.createElement("div");
    d.className = "a-napis";
    d.dataset.napisMikolaja = "";
    d.textContent = tekst;
    if (o.rozmiar) d.style.fontSize = o.rozmiar + "px";
    gsap.set(d, { left: x, top: y, xPercent: -50 });
    return d;
  }

  window.Apple = { sprezyna, bezier, KRZYWE, wejscie, wyjscie, kolejno, linia, rosnij, kamera, glebia,
    morf, wcisniecie, dryf, karuzela, zdjecie, aplikacja, orbita, napis };
})();
