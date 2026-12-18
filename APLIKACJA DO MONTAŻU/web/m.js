// Montażysta na telefon: pilot do aplikacji na komputerze.
// Telefon wrzuca klipy, zaznacza tekst (stuknięcie pierwszego i ostatniego słowa), zleca montaż,
// ogląda podgląd i gotowy film. Cała praca (Claude, HyperFrames, ffmpeg) dzieje się na komputerze.
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const enc = encodeURIComponent;
const TYPY = { ja: "Ja", division: "Division", broll: "B-roll", wytnij: "Wytnij" };
const STANY_KLIPU = { czeka: "czeka w kolejce", proxy: "przygotowuję podgląd…", transkrypcja: "transkrybuję…",
  gotowe: "gotowy", blad: "błąd przygotowania" };

const st = {
  token: "", stan: null, widok: "start", parujKod: "",
  folder: null, p: null, zadania: [], tab: "klipy",
  sel: null, sig: "", sigZad: "", timer: null,
  wysylanie: false, postep: null, filmCzasy: {},
};

// ---------------------------------------------------------------- narzędzia

function el(tag, atrybuty = {}, ...dzieci) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(atrybuty)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "class") e.className = v;
    else if (k === "style") e.style.cssText = v;
    else if (v !== false && v != null) e.setAttribute(k, v === true ? "" : v);
  }
  const plaskie = (lista) => lista.flat(Infinity).filter((d) => d != null && d !== false)
    .map((d) => (d.nodeType ? d : document.createTextNode(d)));
  e.append(...plaskie(dzieci));
  return e;
}

let toastTimer;
function komunikat(tekst, zly = false) {
  const t = $("#toast");
  t.textContent = tekst;
  t.classList.toggle("zle", zly);
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.hidden = true), zly ? 5000 : 2800);
}

function zapamietajToken(t) {
  st.token = t || "";
  if (t) localStorage.setItem("mtoken", t); else localStorage.removeItem("mtoken");
}

async function api(sciezka, dane) {
  const naglowki = {};
  if (st.token) naglowki["X-Montazysta-Token"] = st.token;
  let cialo;
  if (dane !== undefined) { naglowki["Content-Type"] = "application/json"; cialo = JSON.stringify(dane); }
  const r = await fetch(sciezka, { method: dane === undefined ? "GET" : "POST", headers: naglowki, body: cialo, cache: "no-store" });
  const j = await r.json().catch(() => ({ blad: "HTTP " + r.status }));
  if (!r.ok || j.blad) {
    const e = new Error(j.blad || "HTTP " + r.status);
    e.status = r.status;
    if (r.status === 401 && sciezka !== "/api/telefon/paruj") { zapamietajToken(""); rysujBrak(); }
    throw e;
  }
  return j;
}

function czas(s) {
  s = Math.max(0, Number(s) || 0);
  const m = Math.floor(s / 60), r = Math.floor(s % 60);
  return `${m}:${String(r).padStart(2, "0")}`;
}
const nazwaPliku = (p) => String(p || "").split("/").pop();
const czasLokalny = () => { const d = new Date(), z = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())} ${z(d.getHours())}:${z(d.getMinutes())}`; };

const urlPlik = (sciezka, v) => "/plik?p=" + enc(sciezka) + (v ? "&v=" + v : "") +
  (st.token ? "&t=" + enc(st.token) : "");
const abs = (wzgled) => st.folder + "/" + wzgled;

// ---------------------------------------------------------------- sparowanie / brak dostępu

function ekran(tytul, ...dzieci) {
  const app = $("#app");
  app.replaceChildren(
    el("header", { class: "gora" }, el("h1", {}, tytul)),
    el("main", { class: "tresc" }, ...dzieci));
}

function rysujParowanie() {
  const domyslna = /iPhone/i.test(navigator.userAgent) ? "iPhone" : /iPad/i.test(navigator.userAgent) ? "iPad" : "Telefon";
  const pole = el("input", { value: domyslna, maxlength: 40, autocomplete: "off", "aria-label": "Nazwa telefonu" });
  const blad = el("p", { class: "blad-tekst", hidden: true });
  const przycisk = el("button", { class: "glowny", type: "submit" }, "Połącz z komputerem");
  const form = el("form", { class: "karta kol", onsubmit: async (e) => {
    e.preventDefault();
    przycisk.disabled = true; blad.hidden = true;
    try {
      const j = await api("/api/telefon/paruj", { kod: st.parujKod, nazwa: pole.value.trim() || domyslna });
      zapamietajToken(j.token);
      st.parujKod = "";
      history.replaceState(null, "", "/m");
      await zaladujStart();
      komunikat(`Połączono: ${j.nazwa}`);
    } catch (err) {
      blad.textContent = err.message; blad.hidden = false;
      przycisk.disabled = false;
    }
  } }, el("h2", {}, "Parowanie z komputerem"),
    el("p", { class: "przyp" }, "Zostaw otwartego Montażystę na komputerze i ten ekran na telefonie. Połączą się automatycznie."),
    el("label", {}, "Nazwa tego telefonu", pole), blad, przycisk);
  $("#app").replaceChildren(el("div", { class: "srodek-ekranu" }, form));
}

function rysujBrak() {
  const kod = el("input", { class: "kod-pole", maxlength: 6, placeholder: "KOD123", autocomplete: "off",
    autocapitalize: "characters", "aria-label": "Kod parowania" });
  const blad = el("p", { class: "blad-tekst", hidden: true });
  const pokazKod = () => formKod.hidden = false;
  const formKod = el("form", { class: "kol", hidden: true, onsubmit: async (e) => {
    e.preventDefault();
    const k = kod.value.replace(/[^A-Za-z0-9]/g, "").toUpperCase();
    if (k.length !== 6) { blad.textContent = "Kod ma 6 znaków"; blad.hidden = false; return; }
    st.parujKod = k; rysujParowanie();
  } }, el("label", {}, "Kod z komputera", kod), el("button", { class: "glowny", type: "submit" }, "Połącz"));
  $("#app").replaceChildren(el("div", { class: "srodek-ekranu" },
    el("div", { class: "karta kol" },
      el("div", { class: "wiersz" }, el("span", { class: "logo-kropka" }),
        el("div", {}, el("h2", {}, "Montażysta na telefon"), el("p", { class: "przyp" }, "Pilot do aplikacji na Twoim komputerze"))),
      el("p", {}, "Ten telefon nie jest jeszcze połączony z komputerem."),
      el("p", { class: "przyp" }, "Na komputerze otwórz Montażystę, znajdź sekcję „Telefon” i zeskanuj kod QR aparatem. " +
        "Albo wpisz kod parowania tutaj:"),
      el("button", { class: "glowny", onclick: pokazKod }, "Wpisz kod parowania"),
      formKod,
      el("button", { class: "drugi", onclick: () => location.reload() }, "Odśwież"))));
}

// ---------------------------------------------------------------- start / projekty

async function zaladujStart() {
  stopPolling();
  st.folder = null; st.p = null; st.sel = null;
  try {
    st.stan = await api("/api/stan");
    st.widok = "projekty";
    rysujProjekty();
  } catch (e) {
    if (e.status !== 401) ekran("Montażysta", el("div", { class: "karta" }, el("p", { class: "blad-tekst" }, e.message)));
  }
}

function rysujProjekty() {
  const stan = st.stan || {};
  const lista = (stan.ostatnie || []).length ? el("ul", { class: "lista-proj" },
    stan.ostatnie.map((o) => el("li", {}, el("button", { onclick: () => otworzProjekt(o.folder) },
      el("strong", {}, o.nazwa), el("small", {}, o.folder)))))
    : el("p", { class: "przyp" }, "Jeszcze nie ma projektów. Utwórz pierwszy poniżej.");
  const nazwa = el("input", { placeholder: "np. KANE VS LEWY", autocomplete: "off", "aria-label": "Nazwa filmu" });
  const notatka = el("textarea", { rows: 3, placeholder: "O czym jest film, ton, odbiorca…", "aria-label": "Notatka o filmie" });
  const przycisk = el("button", { class: "glowny", type: "submit" }, "Utwórz projekt");
  const form = el("form", { class: "karta kol", onsubmit: async (e) => {
    e.preventDefault();
    if (!nazwa.value.trim()) return komunikat("Podaj nazwę filmu", true);
    przycisk.disabled = true;
    try {
      const r = await api("/api/telefon/projekt", { nazwa: nazwa.value.trim(), notatka: notatka.value.trim() });
      await otworzProjekt(r.folder);
    } catch (err) { komunikat(err.message, true); przycisk.disabled = false; }
  } }, el("h2", {}, "Nowy projekt"), el("label", {}, "Nazwa filmu", nazwa),
    el("label", {}, "O czym jest film (notatka dla Claude'a)", notatka), przycisk);

  $("#app").replaceChildren(
    el("header", { class: "gora" },
      el("h1", {}, "Montażysta"),
      el("button", { class: "ikona jasna", title: "Odśwież", "aria-label": "Odśwież",
        onclick: () => zaladujStart() }, "↻")),
    el("main", { class: "tresc" },
      el("section", { class: "karta" },
        el("h2", {}, "Projekty", el("span", { class: "przyp" }, "na komputerze")), lista),
      form,
      el("p", { class: "przyp", style: "text-align:center; padding: 4px 12px" },
        "Montaż robi komputer (Claude Code + HyperFrames). Telefon wrzuca nagrania, zaznacza tekst i odbiera gotowy film.")));
}

// ---------------------------------------------------------------- projekt

async function otworzProjekt(folder) {
  try {
    const [p, zadania] = await Promise.all([
      api("/api/projekt?folder=" + enc(folder)),
      api("/api/zadania?folder=" + enc(folder)).catch(() => []),
    ]);
    st.folder = folder; st.p = p; st.zadania = zadania || [];
    st.tab = "klipy"; st.sel = null; st.sig = sygnaturaProjektu(p);
    st.sigZad = JSON.stringify(st.zadania.map((z) => [z.id, z.status]));
    st.filmCzasy = {};
    st.widok = "projekt";
    rysujProjekt();
    startPolling();
  } catch (e) { komunikat(e.message, true); }
}

function sygnaturaProjektu(p) {
  if (!p) return "";
  return JSON.stringify([
    p.nazwa, p.notatka, p.napisy, p.domyslne, p.segmenty, p.wyrownaj_glosnosc, p.odszumianie,
    (p.klipy || []).map((k) => [k.id, k.plik, k.stan, k.dlugosc, (k.slowa || []).length]),
    p.podglad && p.podglad.czas, p.film && p.film.czas, p.montaz && p.montaz.czas,
    p.zadania, p.opis_montazu, p.raport, p.miniaturka,
  ]);
}

function rysujProjekt() {
  const p = st.p;
  const nav = el("nav", { class: "nawigacja" },
    el("button", { class: st.tab === "klipy" ? "aktywna" : "", onclick: () => przelacz("klipy") },
      "Klipy", el("span", { id: "nav-klipy-ile", class: "przyp", style: "color:inherit;opacity:.6" },
        p.klipy?.length ? ` ${p.klipy.length}` : "")),
    el("button", { class: st.tab === "tekst" ? "aktywna" : "", onclick: () => przelacz("tekst") }, "Tekst"),
    el("button", { class: st.tab === "film" ? "aktywna" : "", onclick: () => przelacz("film") },
      "Film", el("span", { id: "kropka-zad", hidden: true }, el("span", { class: "kropka" }))));
  $("#app").replaceChildren(
    el("header", { class: "gora" },
      el("button", { class: "ikona", title: "Projekty", "aria-label": "Projekty", onclick: () => zaladujStart() }, "‹"),
      el("h1", {}, p.nazwa),
      el("button", { class: "ikona jasna", title: "Odśwież", "aria-label": "Odśwież", onclick: () => odswiez(false) }, "↻")),
    el("main", { class: "tresc", id: "tresc" }),
    nav);
  rysujTresc();
  aktualizujKropkeZad();
}

function przelacz(tab) {
  st.tab = tab; st.sel = null;
  $$(".nawigacja button").forEach((b, i) => b.classList.toggle("aktywna", ["klipy", "tekst", "film"][i] === tab));
  rysujTresc();
  window.scrollTo(0, 0);
}
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

function rysujTresc() {
  const t = $("#tresc");
  if (!t || !st.p) return;
  const widok = st.tab === "klipy" ? widokKlipy() : st.tab === "tekst" ? widokTekst() : widokFilm();
  t.replaceChildren(...widok);
}

const zajete = () => (st.zadania || []).some((z) => z.status === "trwa" || z.status === "czeka");
const zadanieTrwa = (rodzaj) => (st.zadania || []).some((z) => z.rodzaj === rodzaj && ["trwa", "czeka"].includes(z.status));

async function zapisz() {
  const p = st.p;
  if (!p) return;
  const pola = {
    nazwa: p.nazwa, notatka: p.notatka || "", domyslne: p.domyslne, segmenty: p.segmenty || [],
    napisy: p.napisy || "tff", opis_montazu: p.opis_montazu || "", opis_czasy: p.opis_czasy || "nagranie",
    do_wyciecia: p.do_wyciecia || [], opis_miniaturki: p.opis_miniaturki || "",
    komentarze: p.komentarze || [], komentarze_miniaturki: p.komentarze_miniaturki || [],
  };
  try {
    if (!st.stan?.wersja_strony) st.stan = await api("/api/stan");
    await api("/api/projekt/zapisz", { folder: st.folder, projekt: pola, wersja: st.stan.wersja_strony });
  } catch (e) {
    if (/nową wersję/i.test(e.message)) {
      komunikat("Aplikacja na komputerze ma nową wersję — odświeżam", true);
      setTimeout(() => location.reload(), 1200);
      return;
    }
    throw e;
  }
}

// ---------------------------------------------------------------- zakładka: klipy

function widokKlipy() {
  const p = st.p;
  const input = el("input", { type: "file", accept: "video/*,audio/*,image/*", multiple: true,
    onchange: () => { const pliki = [...input.files]; input.value = ""; wyslijKlipy(pliki); } });
  const upload = el("section", { class: "karta upload" },
    el("h2", {}, "Klipy", el("span", { class: "przyp" }, "kolejność = kolejność w filmie")),
    el("label", { class: "duzy" }, "＋ Dodaj klipy z telefonu", input),
    el("p", { class: "przyp" }, "Z galerii, z plików albo nagraj od razu aparatem. Zdjęcia trafiają do biblioteki materiałów."),
    el("div", { id: "postep-box", class: "postep", hidden: true }, el("div"), el("span")));

  const lista = (p.klipy || []).length ? el("ul", { class: "klipy" }, p.klipy.map((k, i) =>
    el("li", { class: "klip" },
      el("span", { class: "nr" }, String(i + 1)),
      el("div", { style: "min-width:0" },
        el("div", { class: "nazwa-k" }, nazwaPliku(k.plik)),
        el("div", { class: "meta" },
          el("span", { class: "pigulka " + (k.stan === "gotowe" ? "gotowe" : k.stan === "blad" ? "blad" : "") },
            STANY_KLIPU[k.stan] || k.stan || "czeka"),
          k.dlugosc ? el("span", { class: "przyp" }, czas(k.dlugosc)) : null)),
      k.stan === "blad" ? el("button", { class: "drugi maly", onclick: async () => {
        try { await api("/api/klipy/ponow", { folder: st.folder, id: k.id }); komunikat("Przygotowuję jeszcze raz…"); }
        catch (e) { komunikat(e.message, true); }
      } }, "↻") : el("span"))))
    : el("p", { class: "przyp" }, "Nie ma jeszcze klipów. Wrzuć pierwsze nagranie z telefonu.");

  const notatka = el("textarea", { rows: 3, placeholder: "O czym jest film, ton, odbiorca…", "aria-label": "Notatka o filmie" });
  notatka.value = p.notatka || "";
  const zapiszNotatke = async () => {
    if ((p.notatka || "") === notatka.value) return;
    p.notatka = notatka.value;
    try { await zapisz(); komunikat("Notatka zapisana"); } catch (e) { komunikat(e.message, true); }
  };
  notatka.addEventListener("blur", zapiszNotatke);

  const select = el("select", { "aria-label": "Styl napisów", onchange: async () => {
    p.napisy = select.value;
    try { await zapisz(); komunikat("Styl napisów: " + select.options[select.selectedIndex].text); }
    catch (e) { komunikat(e.message, true); }
  } },
    el("option", { value: "tff" }, "1 · TFF (biel + fiolet)"),
    el("option", { value: "division" }, "2 · Division (Bebas Neue)"),
    el("option", { value: "edytorski" }, "3 · Edytorski (Time for Marketing)"));
  select.value = p.napisy || "tff";

  const przelacznik = (etykieta, wlaczony, zmien, tytul) =>
    el("label", { class: "przelacznik", title: tytul || "" },
      el("input", { type: "checkbox", checked: !!wlaczony, onchange: async (e) => {
        try { await zmien(e.target.checked); await odswiez(false); }
        catch (er) { komunikat(er.message, true); }
      } }), etykieta);
  const glosnosc = przelacznik("Wyrównaj głośność klipów", p.wyrownaj_glosnosc,
    (w) => api("/api/glosnosc", { folder: st.folder, wlacz: w }),
    "Każdy klip do tej samej głośności (−16 LUFS)");
  const odszum = przelacznik("Usuń szumy tła", p.odszumianie,
    (w) => api("/api/odszumianie", { folder: st.folder, wlacz: w }), "DeepFilterNet, lokalnie na komputerze");

  return [upload,
    el("section", { class: "karta kol" }, el("h2", {}, "Klipy", el("span", { class: "przyp" }, `${p.klipy?.length || 0} szt.`)), lista),
    el("section", { class: "karta kol" },
      el("h2", {}, "Ustawienia filmu"),
      el("label", {}, "Notatka o filmie (dla Claude'a)", notatka),
      el("label", {}, "Styl napisów (cały film)", select),
      glosnosc, odszum)];
}

async function wyslijKlipy(pliki) {
  if (!pliki.length || st.wysylanie) return;
  st.wysylanie = true;
  const box = $("#postep-box");
  const pokazPostep = (tekst, procent) => {
    if (!box) return;
    box.hidden = !tekst;
    if (tekst) { $("span", box).textContent = tekst; $("div", box).style.width = Math.round((procent || 0) * 100) + "%"; }
  };
  try {
    for (let i = 0; i < pliki.length; i++) {
      const f = pliki[i];
      const gdzie = /^image\//.test(f.type) || /\.(png|jpe?g|webp|gif|heic)$/i.test(f.name) ? "media" : "klip";
      await wyslijPlik(f, { gdzie, folder: st.folder }, (fr) =>
        pokazPostep(`Wysyłam ${i + 1}/${pliki.length}: ${f.name} — ${Math.round(fr * 100)}%`, fr));
    }
    komunikat(pliki.length === 1 ? "Plik wysłany — komputer go przygotowuje" : `Wysłano ${pliki.length} plików`);
  } catch (e) { komunikat(e.message, true); }
  finally {
    st.wysylanie = false;
    pokazPostep("", 0);
    await odswiez(false);
  }
}

function wyslijPlik(plik, parametry, naPostep) {
  return new Promise((ok, zle) => {
    const x = new XMLHttpRequest();
    x.open("POST", "/api/upload?" + new URLSearchParams({ ...parametry, nazwa: plik.name }));
    if (st.token) x.setRequestHeader("X-Montazysta-Token", st.token);
    x.upload.onprogress = (e) => e.lengthComputable && naPostep && naPostep(e.loaded / e.total);
    x.upload.ontimeout = () => zle(new Error("Koniec czasu wysyłania"));
    x.onload = () => {
      let j = {};
      try { j = JSON.parse(x.responseText || "{}"); } catch (e) { /* nie JSON */ }
      if (x.status === 200 && !j.blad) ok(j);
      else zle(new Error(j.blad || "Błąd wysyłania (" + x.status + ")"));
    };
    x.onerror = () => zle(new Error("Przerwane połączenie — spróbuj wysłać jeszcze raz"));
    x.ontimeout = () => zle(new Error("Koniec czasu wysyłania"));
    x.send(plik);
  });
}

// ---------------------------------------------------------------- zakładka: tekst (transkrypcja)

function naSlowach(klip) {
  return (klip.slowa || []);
}

function typySlow(klip) {
  return (st.p.segmenty || []).filter((s) => s.klip === klip.id);
}

function widokTekst() {
  const p = st.p;
  const klipy = (p.klipy || []).filter((k) => (k.slowa || []).length);
  const czekaja = (p.klipy || []).filter((k) => !["gotowe", "blad"].includes(k.stan));
  const bledy = (p.klipy || []).filter((k) => k.stan === "blad");
  const bezMowy = (p.klipy || []).filter((k) => k.stan === "gotowe" && !(k.slowa || []).length);
  const widoki = [];
  if (!klipy.length) {
    const opis = czekaja.length
      ? "Komputer przygotowuje klipy i transkrybuje mowę (Parakeet, lokalnie). Wróć tu za chwilę."
      : bezMowy.length
        ? "W nagraniach nie znaleziono mowy (transkrypcja jest pusta). Sprawdź, czy mikrofon był podłączony."
        : bledy.length
          ? "Nie udało się przygotować: " + bledy.map((k) => nazwaPliku(k.plik)).join(", ") +
            ". W zakładce „Klipy” możesz ponowić próbę."
          : "Brak klipów. Wrzuć nagrania w zakładce „Klipy”.";
    widoki.push(el("section", { class: "karta" }, el("h2", {}, "Transkrypcja"), el("p", { class: "przyp" }, opis)));
  } else {
    widoki.push(el("section", { class: "karta kol" },
      el("h2", {}, "Zaznacz tekst"),
      el("p", { class: "przyp" }, "Stuknij pierwsze słowo, potem ostatnie. Wybierz typ: Ja, Division, B-roll albo Wytnij."),
      el("div", { class: "legenda" },
        el("span", {}, el("i", { style: "background:#16a34a" }), "Ja"),
        el("span", {}, el("i", { style: "background:#2563eb" }), "Division"),
        el("span", {}, el("i", { style: "background:#d97706" }), "B-roll"),
        el("span", {}, el("i", { style: "background:#dc2626" }), "Wytnij")),
      czekaja.length ? el("p", { class: "przyp" }, "Jeszcze transkrybuję: " + czekaja.map((k) => nazwaPliku(k.plik)).join(", ")) : null,
      bledy.length ? el("p", { class: "blad-tekst" }, "Nie przygotowano: " + bledy.map((k) => nazwaPliku(k.plik)).join(", ")) : null));
    for (const k of klipy) {
      const slowa = k.slowa;
      const segs = typySlow(k);
      const typDla = (i) => { const s = segs.find((sg) => i >= sg.w0 && i <= sg.w1); return s ? s.typ : null; };
      const linie = [];
      let biezaca = null, linia = [];
      slowa.forEach((w, i) => {
        const f = w.f != null ? w.f : Math.floor(i / 9);
        if (biezaca !== null && f !== biezaca) { linie.push(linia); linia = []; }
        biezaca = f; linia.push(i);
      });
      if (linia.length) linie.push(linia);
      const zazn = st.sel && st.sel.klip === k.id ? st.sel : null;
      const dzieci = linie.map((indeksy) => el("div", { class: "linia" }, indeksy.map((i) => {
        const w = slowa[i];
        const typ = typDla(i);
        const wybrany = zazn && i >= zazn.a && i <= zazn.b;
        return el("span", {
          class: `w ${typ ? "typ-" + typ : ""} ${wybrany ? "sel" : ""}`.trim(),
          onclick: () => klikSlowo(k.id, i),
        }, w.t, " ");
      })));
      widoki.push(el("section", { class: "karta kol" },
        el("div", { class: "klip-naglowek" }, `${nazwaPliku(k.plik)} · ${czas(k.dlugosc)}`),
        ...dzieci));
    }
  }
  if (st.sel) widoki.push(pasekZaznaczenia());
  return widoki;
}

function klikSlowo(klipId, i) {
  if (!st.sel || st.sel.klip !== klipId) st.sel = { klip: klipId, a: i, b: i };
  else if (st.sel.a === i && st.sel.b === i) st.sel = null;
  else if (i < st.sel.a) st.sel = { klip: klipId, a: i, b: st.sel.a };
  else st.sel = { klip: klipId, a: st.sel.a, b: i };
  rysujTresc();
}

function pasekZaznaczenia() {
  const { klip: kid, a, b } = st.sel;
  const k = (st.p.klipy || []).find((x) => x.id === kid);
  if (!k) return el("span");
  const slowa = k.slowa || [];
  const tekst = slowa.slice(a, b + 1).map((w) => w.t).join(" ");
  const seg = (st.p.segmenty || []).find((s) => s.klip === kid && s.w0 === a && s.w1 === b);
  return el("div", { class: "zaznaczenie" },
    el("div", { class: "cytat" }, tekst.length > 140 ? tekst.slice(0, 137) + "…" : tekst),
    el("div", { class: "typy" }, Object.entries(TYPY).map(([typ, nazwa]) =>
      el("button", { "data-typ": typ, onclick: () => nadajTyp(typ) }, nazwa))),
    el("div", { class: "inne" },
      seg ? el("button", { class: "niebezp", onclick: () => usunSegment(seg.id) }, "Usuń oznaczenie") : null,
      el("button", { onclick: () => { st.sel = null; rysujTresc(); } }, "Anuluj")));
}

function nowyId() { return "s" + Date.now().toString(36) + Math.random().toString(36).slice(2, 5); }
function uzupelnij(s) {
  const k = st.p.klipy.find((x) => x.id === s.klip);
  s.od = k.slowa[s.w0].s; s.do = k.slowa[s.w1].e;
  s.tekst = k.slowa.slice(s.w0, s.w1 + 1).map((w) => w.t).join(" ");
  return s;
}

async function nadajTyp(typ) {
  const { klip, a, b } = st.sel;
  const d = st.p.domyslne || {};
  const zostaja = [];
  for (const s of st.p.segmenty || []) {
    if (s.klip !== klip || s.w1 < a || s.w0 > b) { zostaja.push(s); continue; }
    if (s.w0 < a) zostaja.push(uzupelnij({ ...s, w1: a - 1 }));
    if (s.w1 > b) zostaja.push(uzupelnij({ ...structuredClone(s), id: nowyId(), w0: b + 1 }));
  }
  const nowy = uzupelnij({ id: nowyId(), klip, w0: a, w1: b, typ, notatka: "",
    preset: d.preset || null, grafiki: d.grafiki || "moje_i_szukaj", png: d.png || "png",
    referencje: [], media: [] });
  st.p.segmenty = [...zostaja, nowy];
  st.sel = null;
  try { await zapisz(); komunikat(`Oznaczono: ${TYPY[typ]}`); rysujTresc(); }
  catch (e) { komunikat(e.message, true); await odswiez(false); }
}

async function usunSegment(id) {
  st.p.segmenty = (st.p.segmenty || []).filter((s) => s.id !== id);
  st.sel = null;
  try { await zapisz(); komunikat("Oznaczenie usunięte"); rysujTresc(); }
  catch (e) { komunikat(e.message, true); await odswiez(false); }
}

// ---------------------------------------------------------------- zakładka: film

function zadaniaHtml() {
  const zs = st.zadania || [];
  const aktywne = zs.filter((z) => z.status === "trwa" || z.status === "czeka");
  const ostatnie = zs.filter((z) => !aktywne.includes(z)).slice(-2).reverse();
  const widoczne = [...aktywne, ...ostatnie];
  if (!widoczne.length) return null;
  return el("section", { class: "karta kol", id: "zadania-box" },
    el("h2", {}, "Generowanie", aktywne.length ? el("span", { class: "pigulka akcent" }, "trwa") : null),
    widoczne.map((z) => {
      const trwa = z.status === "trwa" || z.status === "czeka";
      const procent = Math.max(0, Math.min(100, z.postep || (z.status === "gotowe" ? 100 : 0)));
      const klasy = { gotowe: "gotowe", blad: "blad", zatrzymane: "blad" }[z.status] || "";
      const stanTekst = trwa ? (z.status === "trwa" ? `${procent}%` : "w kolejce")
        : ({ gotowe: "gotowe", blad: "błąd", zatrzymane: "zatrzymane" }[z.status] || z.status);
      return el("div", { class: "zadanie" },
        el("div", { class: "wiersz miedzy" },
          el("strong", { style: "font-size:13.5px" }, z.opis || z.rodzaj),
          el("span", { class: "pigulka " + klasy }, stanTekst)),
        trwa ? el("div", {},
          el("div", { class: "pasek" }, el("div", { style: `width:${procent}%` })),
          el("div", { class: "przyp", style: "margin-top:5px" }, z.etap || (z.status === "czeka" ? "czeka w kolejce…" : "pracuję…"))) : null,
        trwa ? el("div", { class: "wiersz miedzy" },
          el("span", { class: "przyp" }, "Możesz zablokować telefon — komputer pracuje dalej."),
          el("button", { class: "niebezp maly", onclick: async () => {
            try { await api("/api/zatrzymaj", { id: z.id }); await odswiez(false); }
            catch (e) { komunikat(e.message, true); }
          } }, "Zatrzymaj")) : null,
        z.podsumowanie ? el("p", { class: "przyp" }, String(z.podsumowanie).slice(0, 400)) : null,
        (z.log && z.log.length) ? el("details", { class: "raport" },
          el("summary", {}, trwa ? "Co robi Claude (log)" : "Log"),
          el("pre", { class: "log" }, (z.log || []).slice(-40).join("\n"))) : null);
    }));
}

async function uruchomGenerowanie(tryb, uwagi = "") {
  try {
    await zapisz();
    await api("/api/generuj", { folder: st.folder, tryb, uwagi });
    komunikat("Zlecono — komputer montuje");
    await odswiez(true);
    window.scrollTo({ top: 0, behavior: "smooth" });
  } catch (e) { komunikat(e.message, true); }
}

async function wyslijFeedback() {
  const pole = $("#feedback");
  const tekst = (pole?.value || "").trim();
  if (!tekst) return komunikat("Napisz, co poprawić", true);
  st.p.opis_montazu = $("#opis")?.value ?? st.p.opis_montazu;
  try {
    await zapisz();
    await api("/api/generuj", { folder: st.folder, tryb: "poprawki",
      uwagi: `Feedback do obecnego filmu (z telefonu):\n${tekst}` });
    komunikat("Feedback wysłany — Claude poprawia");
    await odswiez(true);
    window.scrollTo({ top: 0, behavior: "smooth" });
  } catch (e) { komunikat(e.message, true); }
}

async function montujZOpisu() {
  const opis = ($("#opis")?.value || "").trim();
  st.p.opis_montazu = opis;
  const jestMontaz = !!(st.p.claude_sesja && (st.p.podglad || st.p.montaz));
  if (jestMontaz && !confirm("Jest już montaż. Claude wprowadzi opis jako poprawkę do obecnego filmu. Kontynuować?")) return;
  const uwagi = opis
    ? "Zmontuj film według opisu montażu (cały film) z polecenia. Sam podziel go na fragmenty i dobierz typy, style i efekty."
    : "Zmontuj ten film z nagrań: podziel na fragmenty, dobierz typy i styl.";
  await uruchomGenerowanie(jestMontaz ? "poprawki" : "podglad", uwagi);
}

function widokFilm() {
  const p = st.p;
  const zaj = zajete();
  const czesci = [zadaniaHtml()].filter(Boolean);

  // podgląd
  const podglad = el("section", { class: "karta kol", id: "sekcja-podglad", "data-czas": p.podglad?.czas || "" },
    el("h2", {}, "Podgląd montażu", p.podglad ? el("span", { class: "pigulka gotowe" }, "gotowy") : null),
    p.podglad
      ? el("video", { class: "probka", controls: true, playsinline: true, preload: "metadata", src: urlPlik(p.podglad.sciezka, p.podglad.czas) })
      : el("p", { class: "przyp" }, p.podglad_w_toku || zadanieTrwa("podglad")
        ? "Renderuję podgląd na komputerze…"
        : "Brak podglądu. Wrzuć klipy w zakładce „Klipy”, potem kliknij „Generuj podgląd”."));
  czesci.push(podglad);

  // akcje
  czesci.push(el("section", { class: "karta kol" },
    el("h2", {}, "Montaż"),
    el("p", { class: "przyp" }, p.klipy?.length
      ? `Klipy gotowe: ${p.klipy.filter((k) => k.stan === "gotowe").length}/${p.klipy.length}. Claude montuje na Twojej subskrypcji (na komputerze).`
      : "Najpierw wrzuć klipy."),
    el("div", { class: "akcje-film" },
      el("button", { class: "glowny pelny", disabled: zaj || !p.klipy?.length, onclick: () => {
        if (p.claude_sesja && p.podglad && !confirm("Jest już podgląd. Zrobić montaż od nowa?")) return;
        uruchomGenerowanie("podglad");
      } }, p.claude_sesja && p.podglad ? "Montaż od nowa" : "Generuj podgląd"),
      el("button", { class: "drugi", disabled: zaj || !p.podglad, onclick: async () => {
        try { await api("/api/render", { folder: st.folder }); komunikat("Render finalny zlecony"); await odswiez(true); }
        catch (e) { komunikat(e.message, true); }
      } }, "Render finalny"),
      el("button", { class: "drugi", disabled: zaj || !(p.montaz || p.podglad), onclick: async () => {
        try { await api("/api/przebuduj-podglad", { folder: st.folder }); komunikat("Przebudowuję podgląd z cięć"); await odswiez(true); }
        catch (e) { komunikat(e.message, true); }
      } }, "Odśwież podgląd"))));

  // opis montażu
  const opis = el("textarea", { id: "opis", rows: 5, placeholder:
    "np. 0:04 zdjęcie Kuleszy w gazecie. 0:24–0:30 grafika grupy Ligi Narodów. Końcówka bez przebitek, sam ja." });
  opis.value = p.opis_montazu || "";
  opis.addEventListener("blur", async () => {
    if ((p.opis_montazu || "") === opis.value) return;
    p.opis_montazu = opis.value;
    try { await zapisz(); } catch (e) { komunikat(e.message, true); }
  });
  czesci.push(el("section", { class: "karta kol", id: "sekcja-opis" },
    el("h2", {}, "Opis montażu", el("span", { class: "przyp" }, "cały film")),
    el("p", { class: "przyp" }, "Napisz, co ma się dziać w filmie — Claude sam podzieli go na fragmenty i dobierze styl."),
    opis,
    el("button", { class: "glowny", disabled: zaj, onclick: montujZOpisu }, "Montuj według opisu")));

  // feedback
  if (p.podglad || p.claude_sesja) {
    const fb = el("textarea", { id: "feedback", rows: 4, placeholder:
      "Co poprawić w obecnym filmie? np. „Ikony za małe, za dużo bieli nad głową. Napisy czarne, bez cienia.”" });
    czesci.push(el("section", { class: "karta kol" },
      el("h2", {}, "Feedback do filmu", el("span", { class: "przyp" }, "do obecnego podglądu")),
      el("p", { class: "przyp" }, "Claude poprawi ten sam montaż i odpowie punkt po punkcie w raporcie."),
      fb,
      el("button", { class: "glowny", disabled: zaj, onclick: wyslijFeedback }, "Wyślij feedback i popraw")));
  }

  // gotowy film
  if (p.film) {
    czesci.push(el("section", { class: "karta kol", id: "sekcja-film", "data-czas": p.film.czas },
      el("h2", {}, "Gotowy film", el("span", { class: "pigulka gotowe" }, "1080×1920 · 60 kl/s")),
      el("video", { class: "probka", controls: true, playsinline: true, preload: "metadata", src: urlPlik(p.film.sciezka, p.film.czas) }),
      el("a", { class: "pobierz", href: urlPlik(p.film.sciezka, p.film.czas), download: nazwaPliku(p.film.sciezka) }, "Pobierz / zapisz film"),
      el("p", { class: "przyp" }, "Film leży też w folderze projektu na komputerze: " + nazwaPliku(p.film.sciezka))));
  }

  if (p.raport) {
    czesci.push(el("details", { class: "raport karta" }, el("summary", {}, "Raport Claude'a"), el("pre", {}, p.raport)));
  }
  return czesci;
}

// ---------------------------------------------------------------- odświeżanie w tle

function aktualizujKropkeZad() {
  const k = $("#kropka-zad");
  if (k) k.hidden = !zajete();
}

function aktualizujZadaniaUI() {
  const box = $("#zadania-box");
  const nowy = zadaniaHtml();
  if (box && nowy) box.replaceWith(nowy);
  else if (box && !nowy) box.remove();
  else if (!box && nowy && st.tab === "film") {
    const t = $("#tresc");
    if (t) t.prepend(nowy);
  }
  aktualizujKropkeZad();
}

function aktualizujFilm() {
  const p = st.p;
  const pod = $("#sekcja-podglad"), film = $("#sekcja-film");
  // przebudowujemy zakładkę tylko wtedy, gdy zmienił się podgląd albo gotowy film
  // (pasek postępu i log zadań aktualizują się osobno i nie przerywają odtwarzania)
  if ((pod?.dataset.czas || "") !== String(p.podglad?.czas || "")) { rysujTresc(); return; }
  if ((film?.dataset.czas || "") !== String(p.film?.czas || "")) rysujTresc();
}

function wpisuje() {
  const a = document.activeElement;
  return a && (a.tagName === "TEXTAREA" || (a.tagName === "INPUT" && !["checkbox", "file"].includes(a.type)));
}

async function odswiez(glosno = false) {
  if (!st.folder || st.widok !== "projekt") return;
  try {
    const zadania = await api("/api/zadania?folder=" + enc(st.folder));
    st.zadania = zadania || [];
    const sigZad = JSON.stringify(st.zadania.map((z) => [z.id, z.status, z.postep, z.etap]));
    const zmianaZad = sigZad !== st.sigZad;
    const projekt = await api("/api/projekt?folder=" + enc(st.folder));
    const sig = sygnaturaProjektu(projekt);
    const zmianaProj = sig !== st.sig;
    st.p = projekt; st.sig = sig; st.sigZad = sigZad;
    if (glosno) st.stan = await api("/api/stan").catch(() => st.stan);
    const ile = $("#nav-klipy-ile");
    if (ile) ile.textContent = st.p.klipy?.length ? ` ${st.p.klipy.length}` : "";
    if (zmianaProj && !st.wysylanie) {
      if (st.tab === "klipy") { if (!wpisuje()) rysujTresc(); }
      else if (st.tab === "tekst") { if (!st.sel && !wpisuje()) rysujTresc(); }
      else if (st.tab === "film") { aktualizujFilm(); }
    }
    if (zmianaZad || glosno) aktualizujZadaniaUI();
    aktualizujKropkeZad();
  } catch (e) {
    if (e.status === 401) stopPolling();
  }
}

function startPolling() {
  stopPolling();
  st.timer = setInterval(() => { if (!document.hidden && !st.wysylanie) odswiez(); }, 2000);
}
function stopPolling() { clearInterval(st.timer); st.timer = null; }

document.addEventListener("visibilitychange", () => {
  if (!document.hidden && st.widok === "projekt" && st.folder) odswiez();
});

// ---------------------------------------------------------------- start aplikacji

(function start() {
  st.token = localStorage.getItem("mtoken") || "";
  const q = new URLSearchParams(location.search);
  if (q.get("paruj")) { st.parujKod = q.get("paruj").toUpperCase(); rysujParowanie(); return; }
  if (!st.token) { rysujBrak(); return; }
  zaladujStart();
})();
