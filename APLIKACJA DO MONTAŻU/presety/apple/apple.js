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
     Apple.slowa(tl, el, t, opcje)            → tekst słowo po słowie z rozmycia
     Apple.licznik(tl, el, t, od, do, opcje)  → liczba dolicza się (format 12 480)
     Apple.linia(tl, path, t, opcje)          → linia wykresu się rysuje
     Apple.kamera(tl, scena, t, cel, opcje)   → przelot kamery z rozmyciem ruchu i miękkim hamowaniem
     Apple.glebia(tl, els, ostry, t, opcje)   → głębia ostrości: wszystko poza `ostry` rozmyte i przygaszone
     Apple.morf(tl, el, t, ksztalt, opcje)    → płynna zmiana kształtu (pastylka → kwadrat → karta), jak Dynamic Island
     Apple.karuzela(tl, karty, kroki, opcje)  → karuzela zdjęć 3D (cover flow) z przejściami na sprężynie
     Apple.dryf(tl, el, od, do, opcje)        → powolny dryf/zbliżenie: w Apple nic nie stoi martwo
     Apple.wcisniecie(tl, el, t)              → „kliknięcie” przycisku: 0,94 i z powrotem na sprężynie
     Apple.zdjecie(src, opcje)                → <div class="a-karta a-zdjecie"> z kadrem na twarz/ognisko
   Klasy CSS: a-scena, a-karta, a-szklo, a-ciemna, a-pastylka, a-ikona, a-tytul, a-podtytul, a-maly,
   a-liczba, a-plakietka (zielona/czerwona/niebieska), a-tlo (pełne tło Apple, tylko gdy przebitka ma
   zasłonić kadr). */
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
  .a-tytul { font-family: var(--a-font); font-weight: 700; letter-spacing: -0.025em; line-height: 1.05; color: var(--a-tekst); }
  .a-podtytul { font-family: var(--a-font); font-weight: 500; letter-spacing: -0.01em; color: var(--a-tekst2); }
  .a-maly { font-family: var(--a-font); font-weight: 600; font-size: 26px; letter-spacing: .01em; color: var(--a-tekst2); }
  .a-liczba { font-family: var(--a-font); font-weight: 700; letter-spacing: -0.035em;
    font-variant-numeric: tabular-nums; color: var(--a-tekst); }
  .a-plakietka { display: inline-flex; align-items: center; gap: 10px; padding: 10px 20px; border-radius: 999px;
    font: 600 26px var(--a-font); letter-spacing: -0.005em; }
  .a-plakietka.zielona { background: #e8f8ec; color: #1f9d48; }
  .a-plakietka.czerwona { background: #ffecea; color: #d9342b; }
  .a-plakietka.niebieska { background: #e6f1fd; color: #0062c4; }
  .a-slowo { display: inline-block; white-space: pre; will-change: transform, filter, opacity; }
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
  function slowa(tl, el, t, o = {}) {
    el = el$(el);
    const tekst = el.textContent;
    el.textContent = "";
    const czesci = tekst.split(/(\s+)/);
    const spany = [];
    czesci.forEach((c) => {
      if (/^\s+$/.test(c)) { el.appendChild(document.createTextNode(c)); return; }
      const s = document.createElement("span"); s.className = "a-slowo"; s.textContent = c;
      el.appendChild(s); spany.push(s);
    });
    spany.forEach((s, i) => wejscie(tl, s, t + i * (o.co ?? 0.06),
      { od: "dol", dystans: o.dystans ?? 24, rozmycie: o.rozmycie ?? 12, sprezyna: o.sprezyna || "gladka", skala: 1 }));
    return t + spany.length * (o.co ?? 0.06) + 0.5;
  }

  // ---------- liczby i wykresy ----------
  function format(n, o) {
    const s = (o.miejsca ? n.toFixed(o.miejsca) : String(Math.round(n))).replace(".", ",");
    const [c, u] = s.split(",");
    return (o.przed || "") + c.replace(/\B(?=(\d{3})+(?!\d))/g, "\u00a0") + (u ? "," + u : "") + (o.po || "");
  }
  function licznik(tl, el, t, od, do_, o = {}) {
    el = el$(el);
    // setter zamiast onUpdate: render przewija oś czasu (seek), a wtedy GSAP nie woła callbacków
    let v = od;
    const p = { get v() { return v; }, set v(x) { v = x; el.textContent = format(x, o); } };
    p.v = od;
    tl.to(p, { v: do_, duration: o.czas ?? 1.4, ease: KRZYWE.arkusz }, t);
    return t + (o.czas ?? 1.4);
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

  window.Apple = { sprezyna, bezier, KRZYWE, wejscie, wyjscie, kolejno, slowa, licznik, linia, kamera, glebia,
    morf, wcisniecie, dryf, karuzela, zdjecie, format };
})();
