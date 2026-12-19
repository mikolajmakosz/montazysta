// Montażysta: interfejs aplikacji do montażu (bez bibliotek, bez budowania).
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const NAZWY_TYPOW = { ja: "Ja", division: "Division", broll: "B-roll", wytnij: "Wytnij" };
const GRAFIKI = { tylko_moje: "Tylko moje (folder + biblioteka)", moje_i_szukaj: "Moje + szukaj", tylko_szukaj: "Tylko szukaj" };
const OBRAZ = /\.(png|jpe?g|webp|gif)$/i;

const st = {
  stan: null,          // /api/stan: ustawienia, ostatnie, presety
  folder: null,
  p: null,             // projekt
  zadania: [],
  wybrany: null,       // id segmentu w inspektorze
  klip: null,          // id klipu w odtwarzaczu
  widok: "zrodlo",     // zrodlo | podglad
  transkrypcja: "surowka", // surowka | montaz (słowa, które zostały po cięciach)
  odtw: null,          // co gra w odtwarzaczu: klip | mp4 | zywy (cięcia na żywo z kopii klipów)
  zywy: 0,             // segment montażu odtwarzany na żywo
  stylEdytowany: null,
  folderRecznie: false,
  mai: { draft: null, upload: null, ref: null },   // miniaturka AI: szkic z Canvy, postęp wysyłania, referencje
};

// ---------------------------------------------------------------- narzędzia

// kod tej karty z chwili otwarcia: zapis ze starej karty (sprzed aktualizacji aplikacji) serwer odrzuca
let wersjaStrony = null;
async function api(sciezka, dane) {
  const r = await fetch(sciezka, dane === undefined ? {} :
    { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(dane) });
  const j = await r.json().catch(() => ({ blad: `HTTP ${r.status}` }));
  if (!r.ok || j.blad) throw new Error(j.blad || `HTTP ${r.status}`);
  if (sciezka === "/api/stan") wersjaStrony ||= j.wersja_strony;
  return j;
}

let komTimer;
function komunikat(tekst, zly = false) {
  const k = $("#komunikat");
  k.textContent = tekst;
  k.classList.toggle("zle", zly);
  k.hidden = false;
  clearTimeout(komTimer);
  komTimer = setTimeout(() => (k.hidden = true), zly ? 6000 : 3000);
}
const proba = (fn) => async (...a) => { try { return await fn(...a); } catch (e) { komunikat(e.message, true); } };

const url = (sciezka, v) => "/plik?p=" + encodeURIComponent(sciezka) + (v ? "&v=" + v : "");
const abs = (wzgl) => st.folder + "/" + wzgl;
const nazwaPliku = (s) => s.split("/").pop();
function czas(s) {
  s = Math.max(0, s);
  const m = Math.floor(s / 60), r = Math.floor(s % 60);
  return `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}
// „RRRR-MM-DD GG:MM” w czasie Mikołaja (toISOString dawał UTC, godzinę za wcześnie)
const czasLokalny = () => { const d = new Date(), z = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())} ${z(d.getHours())}:${z(d.getMinutes())}`; };
function el(tag, atrybuty = {}, ...dzieci) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(atrybuty)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "class") e.className = v;
    else if (k === "style") e.style.cssText = v;
    else if (v !== false && v != null) e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...plaskie(dzieci));
  return e;
}
// zagnieżdżone tablice i puste pozycje → lista węzłów do append/replaceChildren
const plaskie = (lista) => lista.flat(Infinity).filter((d) => d != null && d !== false)
  .map((d) => (d.nodeType ? d : document.createTextNode(d)));

// wysyłanie pliku z postępem (klipy mają setki MB)
function wyslij(plik, parametry, naPostep) {
  return new Promise((ok, zle) => {
    const x = new XMLHttpRequest();
    x.open("POST", "/api/upload?" + new URLSearchParams({ ...parametry, nazwa: plik.name }));
    x.upload.onprogress = (e) => e.lengthComputable && naPostep && naPostep(e.loaded / e.total);
    x.onload = () => {
      const j = JSON.parse(x.responseText || "{}");
      x.status === 200 && !j.blad ? ok(j) : zle(new Error(j.blad || "Błąd wysyłania"));
    };
    x.onerror = () => zle(new Error("Błąd połączenia z aplikacją"));
    x.send(plik);
  });
}

function strefaUpuszczania(etykieta, naPliki) {
  const input = $("input[type=file]", etykieta);
  input.addEventListener("change", () => { naPliki([...input.files]); input.value = ""; });
  etykieta.addEventListener("dragover", (e) => { e.preventDefault(); etykieta.classList.add("nad"); });
  etykieta.addEventListener("dragleave", () => etykieta.classList.remove("nad"));
  etykieta.addEventListener("drop", (e) => {
    e.preventDefault(); etykieta.classList.remove("nad");
    naPliki([...e.dataTransfer.files]);
  });
}

// ---------------------------------------------------------------- start

async function ekranStartowy() {
  st.folder = null; st.p = null;
  history.replaceState(null, "", "/");
  st.stan = await api("/api/stan");
  const pod = $(".start .pod");
  if (pod && st.stan.silnik) pod.textContent = st.stan.silnik.tryb === "openrouter"
    ? `Wrzucasz klipy, zaznaczasz tekst — montuje ${st.stan.silnik.etykieta}.`
    : "Wrzucasz klipy, zaznaczasz tekst, Claude montuje. Na Twojej subskrypcji.";
  $("#edytor").hidden = true;
  $("#start").hidden = false;
  if (!st.folderRecznie) $("#np-folder").value = st.stan.animations + "/";
  const lista = $("#ostatnie");
  lista.replaceChildren(...(st.stan.ostatnie.length ? st.stan.ostatnie.map((o) =>
    el("li", {}, el("button", { onclick: () => otworzProjekt(o.folder) }, el("strong", {}, o.nazwa), el("small", {}, o.folder))))
    : [el("li", { class: "pusto" }, "Jeszcze nie ma projektów.")]));
  await listaScenariuszy();
  $("#sc-temat").focus();
  uruchomTelefon();
}

// ---------------------------------------------------------------- scenariusz z tematu (przed nagraniem)

const STANY_SC = { trwa: "Claude pisze…", gotowy: "do sprawdzenia", zatwierdzony: "✓ w bazie", blad: "błąd" };
const sc = { styl: "scenka", id: null, timer: null, wczytany: "" };

async function listaScenariuszy() {
  const lista = await api("/api/scenariusze");
  $("#sc-lista").replaceChildren(...lista.slice(0, 6).map((s) =>
    el("li", {}, el("button", { onclick: () => otworzScenariusz(s.id) },
      el("strong", {}, s.tytul || s.temat),
      el("small", {}, el("span", { class: "sc-styl" }, s.styl), ` · ${STANY_SC[s.stan] || s.stan} · ${s.utworzono}`)))));
}

$$("#sc-styl button").forEach((b) => b.addEventListener("click", () => {
  sc.styl = b.dataset.styl;
  $$("#sc-styl button").forEach((x) => x.classList.toggle("aktywna", x === b));
}));
$("#sc-napisz").addEventListener("click", proba(async () => {
  const temat = $("#sc-temat").value.trim();
  if (!temat) throw new Error("Podaj temat albo link do artykułu");
  const r = await api("/api/scenariusz/nowy", { temat, styl: sc.styl, uwagi: $("#sc-uwagi").value });
  $("#sc-temat").value = ""; $("#sc-uwagi").value = "";
  await otworzScenariusz(r.id);
}));

async function otworzScenariusz(id) {
  sc.id = id; sc.wczytany = null;
  $("#scenariusz").showModal();
  await odswiezScenariusz();
}

async function odswiezScenariusz() {
  clearTimeout(sc.timer);
  if (!sc.id || !$("#scenariusz").open) return;
  const s = await api("/api/scenariusz?id=" + sc.id);
  const trwa = s.stan === "trwa", pole = $("#sc-tekst");
  $("#sc-tytul").textContent = s.tytul || s.temat;
  $("#sc-info").textContent = `${s.styl === "scenka" ? "Scenka" : "News"} · ${s.utworzono}` +
    (s.zatwierdzono ? ` · zatwierdzony ${s.zatwierdzono}` : "");
  $("#sc-stan").replaceChildren(
    el("span", { class: "kropka " + (trwa ? "trwa" : s.stan === "blad" ? "blad" : "gotowe") }),
    trwa ? "Claude czyta Twoje scenariusze i pisze (zwykle 2–5 min)…" : s.blad ? "Błąd: " + s.blad : STANY_SC[s.stan] || s.stan);
  const log = s.zadanie ? s.zadanie.log.slice(-8) : [];
  $("#sc-log").hidden = !trwa || !log.length;
  $("#sc-log").replaceChildren(...log.map((l) => el("div", { class: l.startsWith("Claude:") ? "claude" : "narz" }, l)));
  $("#sc-uwagi-claude").hidden = !s.uwagi_claude;
  $("#sc-uwagi-claude").textContent = s.uwagi_claude ? "Uwagi Claude'a: " + s.uwagi_claude : "";
  const nauka = { czeka: "Zapisuję Twoją poprawkę i uczę się z niej…", trwa: "Zapisuję Twoją poprawkę i uczę się z niej…",
    gotowe: "✓ Poprawka zapisana w zasadach scenariuszy. Następne scenariusze będą ją uwzględniać.",
    blad: "Nie udało się zapisać lekcji z poprawki. Zobacz zadania." }[s.nauka];
  $("#sc-nauka").hidden = !nauka;
  $("#sc-nauka").textContent = nauka || "";
  $("#sc-zrodla-blok").hidden = !s.zrodla;
  $("#sc-zrodla-blok summary").textContent = "Źródła i fakty" +
    (s.najnowsze_zrodlo ? `, najnowsze z ${s.najnowsze_zrodlo}` : "") + " (nie idą do scenariusza)";
  $("#sc-zrodla").textContent = s.zrodla || "";
  // nie nadpisuj tekstu, który Mikołaj właśnie zmienia
  if (sc.wczytany === null || pole.value === sc.wczytany) { pole.value = s.tekst || ""; sc.wczytany = pole.value; }
  pole.readOnly = trwa;
  pole.placeholder = trwa ? "Tu pojawi się scenariusz." : "";
  for (const b of ["#sc-popraw", "#sc-zatwierdz", "#sc-kopiuj"]) $(b).disabled = trwa || !s.tekst;
  if (trwa || s.nauka === "trwa" || s.nauka === "czeka") sc.timer = setTimeout(proba(odswiezScenariusz), 2500);
}

async function zapiszTekstScenariusza() {
  const tekst = $("#sc-tekst").value;
  if (!sc.id || tekst === sc.wczytany || $("#sc-tekst").readOnly) return;
  await api("/api/scenariusz/zapisz", { id: sc.id, tekst });
  sc.wczytany = tekst;
}
$("#sc-tekst").addEventListener("blur", proba(zapiszTekstScenariusza));
$("#sc-popraw").addEventListener("click", proba(async () => {
  const uwagi = $("#sc-poprawki").value.trim();
  if (!uwagi) throw new Error("Napisz, co poprawić");
  await api("/api/scenariusz/popraw", { id: sc.id, uwagi, tekst: $("#sc-tekst").value });
  $("#sc-poprawki").value = ""; sc.wczytany = null;
  await odswiezScenariusz();
}));
$("#sc-poprawki").addEventListener("keydown", (e) => { if (e.key === "Enter") $("#sc-popraw").click(); });
$("#sc-kopiuj").addEventListener("click", proba(async () => {
  await navigator.clipboard.writeText($("#sc-tekst").value);
  komunikat("Skopiowane");
}));
$("#sc-zatwierdz").addEventListener("click", proba(async () => {
  if (!confirm("Zapisać ten scenariusz do bazy (Social media scripts: .md i .docx)?")) return;
  const r = await api("/api/scenariusz/zatwierdz", { id: sc.id, tekst: $("#sc-tekst").value });
  sc.wczytany = null;
  komunikat("W bazie: " + nazwaPliku(r.md));
  await odswiezScenariusz();
}));
$("#sc-zamknij").addEventListener("click", () => $("#scenariusz").close());
$("#scenariusz").addEventListener("close", proba(async () => {
  await zapiszTekstScenariusza();
  clearTimeout(sc.timer); sc.id = null;
  await listaScenariuszy();
}));

$("#np-nazwa").addEventListener("input", (e) => {
  if (!st.folderRecznie && st.stan) $("#np-folder").value = st.stan.animations + "/" + e.target.value.trim();
});
$("#np-folder").addEventListener("input", () => (st.folderRecznie = true));
$("#np-wybierz").addEventListener("click", proba(async () => {
  const r = await api("/api/wybierz-folder", { tytul: "Folder z nagraniami do tego filmu" });
  if (r.folder) {
    const nazwa = $("#np-nazwa").value.trim();
    // Folder z nagraniami jest folderem projektu. Podfolder z nazwą filmu tylko dla pustego folderu
    const tutaj = r.klipy > 0 || r.projekt || !nazwa || r.folder.endsWith("/" + nazwa);
    $("#np-folder").value = tutaj ? r.folder : r.folder + "/" + nazwa;
    $("#np-info").textContent = r.projekt ? "W tym folderze jest już projekt. Otworzę go."
      : r.klipy ? `W folderze ${r.klipy === 1 ? "jest 1 nagranie" : [2, 3, 4].includes(r.klipy % 10) && ![12, 13, 14].includes(r.klipy % 100) ? `są ${r.klipy} nagrania` : `jest ${r.klipy} nagrań`}. Wszystkie trafią na listę klipów.`
      : "W tym folderze nie ma nagrań. Dodasz je potem przeciągając.";
    st.folderRecznie = true;
  }
}));
$("#np-utworz").addEventListener("click", proba(async () => {
  const nazwa = $("#np-nazwa").value.trim(), folder = $("#np-folder").value.trim();
  if (!nazwa) throw new Error("Podaj nazwę filmu");
  if (!folder || folder.endsWith("/")) throw new Error("Podaj folder zapisu");
  const r = await api("/api/projekt/nowy", { nazwa, folder, notatka: $("#np-notatka").value });
  await otworzProjekt(r.folder);
  if (r.dodane?.length) komunikat(`Wgrano ${r.dodane.length} z folderu: ${r.dodane.join(", ")}`);
}));
$("#otworz-folder").addEventListener("click", proba(async () => {
  const r = await api("/api/wybierz-folder", { tytul: "Folder z projektem" });
  if (r.folder) {
    await api("/api/projekt/otworz", { folder: r.folder });
    await otworzProjekt(r.folder);
  }
}));

// ---------------------------------------------------------------- projekt

async function otworzProjekt(folder) {
  st.folder = folder;
  st.stan = await api("/api/stan");
  st.p = await api("/api/projekt?folder=" + encodeURIComponent(folder));
  st.wybrany = null;
  st.klip = st.p.klipy[0]?.id || null;
  st.transkrypcja = st.p.montaz ? "montaz" : "surowka";
  history.replaceState(null, "", "/?projekt=" + encodeURIComponent(folder));
  $("#start").hidden = true;
  $("#edytor").hidden = false;
  zatrzymajTelefon();
  $("#p-nazwa").value = st.p.nazwa;
  $("#p-folder").textContent = folder;
  $("#p-notatka").value = st.p.notatka || "";
  $("#p-opis").value = st.p.opis_montazu || "";
  $("#m-opis").value = st.p.opis_miniaturki || "";
  st.mai = { draft: st.p.miniaturka_ai?.draft || null, upload: null, ref: null };
  ostatniaMai = null;
  st.szkicUwag = "";
  st.feedbackZrzuty = [];
  $("#p-feedback").value = "";
  st.materialy = null;
  renderWszystko();
  wczytajRefMiniaturkiAi();
  ustawWideo();
  odpytuj();
  wczytajMaterialy().catch((e) => komunikat(e.message, true));
}

function renderWszystko() {
  renderDomyslne();
  renderKlipy();
  renderMedia();
  renderTranskrypcja();
  renderInspektor();
  renderGenerowanie();
  renderMiniaturka();
  renderMiniaturkaAi();
  renderKomentarze();
  renderWzor();
}

// pola projektu, które zmienia przeglądarka (POLA_UI w serwer.py)
const polaUI = () => {
  const { nazwa, notatka, domyslne, segmenty, napisy, opis_montazu, opis_czasy, do_wyciecia, opis_miniaturki, komentarze, komentarze_miniaturki } = st.p;
  return { nazwa, notatka, domyslne, segmenty, napisy, opis_montazu, opis_czasy, do_wyciecia, opis_miniaturki, komentarze, komentarze_miniaturki };
};

let zapisTimer;
function zapisz() {
  zgrajScene();
  renderAktualizuj();
  clearTimeout(zapisTimer);
  zapisTimer = setTimeout(proba(async () => {
    await api("/api/projekt/zapisz", { folder: st.folder, projekt: polaUI(), wersja: wersjaStrony });
  }), 500);
}

// pola serwera (klipy, media, inspiracje, wyniki) odświeżamy bez ruszania tego, co edytuje przeglądarka
async function odswiezZSerwera() {
  if (!st.folder) return;
  const s = await api("/api/projekt?folder=" + encodeURIComponent(st.folder));
  const stareKlipy = JSON.stringify(st.p.klipy.map((k) => [k.id, k.stan, k.slowa.length]));
  const staryMontaz = kluczMontazu();
  for (const k of ["klipy", "referencje", "media", "generacje", "claude_sesja", "podglad", "podglad_w_toku", "raport", "film", "montaz", "zastosowane", "nowe_zasady", "miniaturka", "miniaturka_ai", "jasnosc", "jasnosc_planu", "wzor"]) st.p[k] = s[k];
  if (!staryMontaz && st.p.montaz) st.transkrypcja = "montaz";   // pierwszy montaż: od razu tekst po cięciach
  if (!st.klip && st.p.klipy[0]) { st.klip = st.p.klipy[0].id; ustawWideo(); }
  renderKlipy();
  renderMedia();
  renderJasnosc();
  renderWzor();
  if (stareKlipy !== JSON.stringify(st.p.klipy.map((k) => [k.id, k.stan, k.slowa.length])) || staryMontaz !== kluczMontazu()) {
    renderTranskrypcja();
    if (st.widok === "zrodlo") ustawWideo(true);
  }
  renderInspektor(true);
  renderGenerowanie();
}

$("#p-nazwa").addEventListener("input", (e) => { st.p.nazwa = e.target.value; zapisz(); });
$("#p-notatka").addEventListener("input", (e) => { st.p.notatka = e.target.value; zapisz(); });
// opis całego filmu: czasy w nim są z widoku otwartego nad tekstem (po montażu = czas w podglądzie)
$("#p-opis").addEventListener("input", (e) => {
  st.p.opis_montazu = e.target.value;
  st.p.opis_czasy = trybMontazu() ? "film" : "nagranie";
  zapisz(); renderOpisStan();
});
// opis miniaturki: Claude traktuje go jako najważniejszą wskazówkę (bohater, zdjęcie, mina, kolor, układ)
$("#m-opis").addEventListener("input", (e) => { st.p.opis_miniaturki = e.target.value; zapisz(); });
$("#p-folder").addEventListener("click", () => api("/api/pokaz-w-finderze", { sciezka: st.folder }));
$("#do-startu").addEventListener("click", proba(ekranStartowy));

// ---------------------------------------------------------------- domyślne

// pusta wartość = domyślny styl Apple (serwer: DOMYSLNY_STYL, od 8.11; wcześniej Paper PNG), więc nie ma go drugi raz na liście
function opcjePresetow(select, wartosc, pusta = "Apple (domyślny)") {
  select.replaceChildren(el("option", { value: "" }, pusta),
    ...st.stan.presety.filter((p) => p.slug !== "apple")
      .map((p) => el("option", { value: p.slug, selected: p.slug === wartosc }, p.nazwa)));
}
function renderDomyslne() {
  $("#p-napisy").value = st.p.napisy || "tff";
  $("#p-glosnosc").checked = !!st.p.wyrownaj_glosnosc;
  $("#p-odszum").checked = !!st.p.odszumianie;
  renderJasnosc();
}

// ---- suwak „Jasność klipów” (19.11): mnożnik jak w programie do montażu; podgląd na żywo filtrem CSS,
// „Zastosuj” zapisuje w projekcie i przebudowuje podgląd (bez Claude'a, nie zużywa limitu)
const jasnoscZastosowana = () => st.p?.jasnosc ?? st.p?.jasnosc_planu ?? 1;
let jasnoscWPliku = null, czasPlikuJasnosci = null, suwakRuszony = false;
const formatJasnosci = (v) => "×" + Number(v).toFixed(2).replace(".", ",");
function renderJasnosc() {
  if (!st.p) return;
  // jasność „wypalona” w obecnym pliku podglądu: zmienia się dopiero, gdy przyjdzie nowy podgląd
  const czas = st.p.podglad?.czas ?? null;
  if (jasnoscWPliku === null || (czas !== czasPlikuJasnosci && !st.p.podglad_w_toku)) {
    jasnoscWPliku = jasnoscZastosowana(); czasPlikuJasnosci = czas;
  }
  const s = $("#p-jasnosc");
  if (!suwakRuszony) s.value = jasnoscZastosowana();
  $("#p-jasnosc-wartosc").textContent = formatJasnosci(s.value);
  const zmieniona = Math.abs(Number(s.value) - jasnoscZastosowana()) > 0.001;
  $("#p-jasnosc-zastosuj").hidden = $("#p-jasnosc-cofnij").hidden = !zmieniona;
  // CSS brightness() też mnoży kanały, więc podgląd na żywo jest bliski temu, co da render
  // w widoku „Klipy” leci surowe nagranie (bez korekty), w podglądzie plik z już wypaloną jasnością
  const k = Number(s.value) / (st.widok === "podglad" ? (jasnoscWPliku || 1) : 1);
  $("#wideo").style.filter = Math.abs(k - 1) > 0.001 ? `brightness(${k.toFixed(3)})` : "";
}
$("#p-jasnosc").addEventListener("input", () => { suwakRuszony = true; renderJasnosc(); });
$("#p-jasnosc-cofnij").addEventListener("click", () => { suwakRuszony = false; renderJasnosc(); });
$("#p-jasnosc-zastosuj").addEventListener("click", proba(async () => {
  const wartosc = Number($("#p-jasnosc").value);
  const r = await api("/api/jasnosc", { folder: st.folder, wartosc });
  st.p.jasnosc = r.jasnosc;
  suwakRuszony = false;
  renderJasnosc();
  komunikat(`Jasność ${formatJasnosci(wartosc)}` + (r.podglad ? ": renderuję nowy podgląd" : st.p.montaz ? ": wejdzie przy następnym renderze" : ": wejdzie przy pierwszym montażu"));
  odpytuj();
}));
$("#p-glosnosc").addEventListener("change", proba(async (e) => {
  st.p.wyrownaj_glosnosc = e.target.checked;
  const r = await api("/api/glosnosc", { folder: st.folder, wlacz: e.target.checked });
  komunikat((e.target.checked ? "Głośność klipów wyrównana" : "Wyrównanie głośności wyłączone") +
    (r.podglad ? ": renderuję nowy podgląd" : st.p.montaz ? ": wejdzie przy następnym renderze" : ": wejdzie przy pierwszym montażu"));
}));
$("#p-odszum").addEventListener("change", proba(async (e) => {
  st.p.odszumianie = e.target.checked;
  const r = await api("/api/odszumianie", { folder: st.folder, wlacz: e.target.checked });
  komunikat((e.target.checked ? "Szumy tła usuwane" : "Usuwanie szumów wyłączone") +
    (r.podglad ? ": renderuję nowy podgląd" : st.p.montaz ? ": wejdzie przy następnym renderze" : ": wejdzie przy pierwszym montażu"));
}));
$("#p-napisy").addEventListener("change", (e) => {
  st.p.napisy = e.target.value;
  zapisz();
  if (st.p.montaz) komunikat("Nowy styl napisów wejdzie po „Popraw” (panel Generowanie): napisy przerabia Claude");
});

// ---------------------------------------------------------------- miniaturka
// Claude ustala bohatera filmu i jego zdjęcie, wybiera Twoją klatkę, skrypt składa w Twoim stylu.

// licznik procentowy pracy w tle (serwer liczy go z etapów i z postępu renderu)
function pasekPostepu(z) {
  if (!z || !["czeka", "trwa"].includes(z.status) || z.postep == null) return null;
  const min = Math.max(0, Math.floor((Date.now() / 1000 - z.start) / 60));
  return el("div", { class: "postep postep-zad", role: "progressbar", "aria-label": "Postęp", "aria-valuemin": 0,
    "aria-valuemax": 100, "aria-valuenow": z.postep },
    el("div", { style: `width:${z.postep}%` }),
    el("span", {}, `${procentZadania(z)}${z.etap ? " · " + z.etap : ""} · ${min} min`));
}
// część Claude'a to przybliżenie (z liczby kroków), render to dokładny procent z HyperFrames
const procentZadania = (z) => z && z.postep != null ? `${z.przyblizony ? "~" : ""}${z.postep}%` : "";

let ostatniaMin = null;
function renderMiniaturka() {
  const z = ostatnie(["miniaturka"]);
  const w = st.p.miniaturka;
  const trwaM = !!zadanieTrwa("miniaturka");
  const klucz = JSON.stringify([z && [z.id, z.status, z.log.length, z.postep, z.etap], w, st.p.komentarze_miniaturki]);
  $("#m-generuj").disabled = trwaM;
  $("#m-generuj").textContent = trwaM ? `Generuję… ${procentZadania(z)}`.trim() : "Generuj";
  if (klucz === ostatniaMin) return;
  ostatniaMin = klucz;
  if (w && !$("#m-tytul").value) { $("#m-tytul").value = w.tytul; $("#m-ja").checked = w.ja !== false; }
  const ostatniaLinia = z ? [...z.log].reverse().find((l) => l.startsWith("Claude: ") || l.startsWith("✗") || l.startsWith("✓")) : null;
  $("#m-stan").replaceChildren(...plaskie([
    pasekPostepu(z),
    z && z.status !== "gotowe" ? el("div", { class: "status" }, el("span", { class: "kropka " + z.status }),
      `${OPIS_STATUSU[z.status]}${ostatniaLinia ? ": " + ostatniaLinia.replace(/^Claude: /, "") : ""}`) : null,
    z && trwaM ? el("button", { class: "niebezp maly", onclick: proba(async () => { await api("/api/zatrzymaj", { id: z.id }); odpytuj(); }) }, "Zatrzymaj") : null,
    w ? el("div", { class: "m-obraz m-obraz-wrap", title: "Kliknij, żeby zaznaczyć, co poprawić", onclick: () => !trwaM && otworzMini() },
      el("img", { src: adresMini(w), alt: "Miniaturka" }), ...ramkiMini(komentarzeMini(), false)) : null,
    w ? el("div", { class: "wiersz miedzy" }, el("span", { class: "info" }, w.czas),
      el("button", { class: "drugi maly", onclick: () => api("/api/pokaz-w-finderze", { sciezka: w.plik }) }, "Pokaż w Finderze")) : null,
    w ? el("button", { class: komentarzeMini().length ? "glowny" : "drugi", disabled: trwaM, onclick: otworzMini },
      komentarzeMini().length ? `Feedback do miniaturki (${komentarzeMini().length})` : "Zaznacz, co poprawić") : null,
  ]));
}
// ---- feedback do miniaturki (17.11): prostokąt myszką na obrazie + dymek z uwagą, potem wysyłka wszystkich naraz
const adresMini = (w) => "/plik?p=" + encodeURIComponent(w.plik) + "&v=" + encodeURIComponent(w.czas);
// uwagi należą do tej wersji miniaturki, którą Mikołaj oglądał; po nowej wersji stare znikają z widoku
const komentarzeMini = () => (st.p?.komentarze_miniaturki || []).filter((k) => !st.p.miniaturka || k.plik === st.p.miniaturka.plik);
function ramkiMini(lista, duze) {
  return lista.map((k, i) => el("div", { class: "mini-ramka", title: duze ? k.tekst : `${i + 1}. ${k.tekst}`,
    style: `left:${k.x * 100}%;top:${k.y * 100}%;width:${k.w * 100}%;height:${k.h * 100}%` },
    el("span", { class: "nr" }, String(i + 1))));
}
let rysMini = null, nowaRamka = null;
function otworzMini() {
  const w = st.p?.miniaturka;
  if (!w) return komunikat("Najpierw wygeneruj miniaturkę", true);
  $("#mini-obraz").src = adresMini(w);
  $("#mini-dymek").hidden = true;
  nowaRamka = null;
  renderMini();
  $("#okno-mini").showModal();
}
function renderMini() {
  const lista = komentarzeMini();
  $("#mini-warstwa").replaceChildren(...ramkiMini(lista, true), ...(nowaRamka ? [el("div", { class: "mini-ramka rysowana",
    style: `left:${nowaRamka.x * 100}%;top:${nowaRamka.y * 100}%;width:${nowaRamka.w * 100}%;height:${nowaRamka.h * 100}%` },
    el("span", { class: "nr" }, String(lista.length + 1)))] : []));
  $("#mini-ile").textContent = lista.length;
  $("#mini-wyczysc").hidden = !lista.length;
  $("#mini-pusto").hidden = !!lista.length;
  $("#mini-lista").replaceChildren(...lista.map((k, i) => el("li", { class: "komentarz" },
    el("span", { class: "pigulka akcent" }, String(i + 1)),
    el("span", { class: "komentarz-tekst" }, k.tekst),
    el("button", { class: "ikona maly", "aria-label": "Usuń uwagę", title: "Usuń uwagę", onclick: () => {
      st.p.komentarze_miniaturki = (st.p.komentarze_miniaturki || []).filter((x) => x.id !== k.id);
      zapisz(); renderMini(); ostatniaMin = null; renderMiniaturka(); } }, "✕"))));
  const ile = lista.length + ($("#mini-ogolne").value.trim() ? 1 : 0);
  $("#mini-wyslij").textContent = ile ? `Popraw miniaturkę (${lista.length ? lista.length + " " + (lista.length === 1 ? "miejsce" : lista.length < 5 ? "miejsca" : "miejsc") : "uwagi ogólne"})` : "Popraw miniaturkę";
}
function punktMini(e) {
  const r = $("#mini-warstwa").getBoundingClientRect();
  return { x: Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)), y: Math.min(1, Math.max(0, (e.clientY - r.top) / r.height)) };
}
$("#mini-warstwa").addEventListener("contextmenu", (e) => e.preventDefault());
$("#mini-warstwa").addEventListener("pointerdown", (e) => {
  if (e.button !== 0 && e.button !== 2) return;
  if (!$("#mini-dymek").hidden) return;
  e.preventDefault();
  try { $("#mini-warstwa").setPointerCapture(e.pointerId); } catch { /* bez przechwycenia też działa */ }
  rysMini = punktMini(e);
  nowaRamka = { x: rysMini.x, y: rysMini.y, w: 0, h: 0 };
  renderMini();
});
$("#mini-warstwa").addEventListener("pointermove", (e) => {
  if (!rysMini) return;
  const p = punktMini(e);
  nowaRamka = { x: Math.min(p.x, rysMini.x), y: Math.min(p.y, rysMini.y), w: Math.abs(p.x - rysMini.x), h: Math.abs(p.y - rysMini.y) };
  renderMini();
});
$("#mini-warstwa").addEventListener("pointerup", (e) => {
  if (!rysMini) return;
  rysMini = null;
  // samo kliknięcie (bez przeciągania): mały kwadrat wokół punktu
  if (nowaRamka.w < 0.02 || nowaRamka.h < 0.012) {
    const r = $("#mini-warstwa").getBoundingClientRect(), bok = 0.12, bokY = bok * r.width / r.height;
    nowaRamka = { x: Math.max(0, Math.min(1 - bok, nowaRamka.x - bok / 2)), y: Math.max(0, Math.min(1 - bokY, nowaRamka.y - bokY / 2)), w: bok, h: bokY };
  }
  renderMini();
  const ekran = $("#mini-ekran").getBoundingClientRect(), d = $("#mini-dymek");
  $("#mini-dymek-nr").textContent = komentarzeMini().length + 1;
  $("#mini-dymek-tekst").value = "";
  d.hidden = false;
  const szer = d.offsetWidth, wys = d.offsetHeight;
  const dolRamki = (nowaRamka.y + nowaRamka.h) * ekran.height, goraRamki = nowaRamka.y * ekran.height;
  const top = dolRamki + 10 + wys < ekran.height ? dolRamki + 10 : Math.max(8, goraRamki - wys - 10);
  d.style.left = Math.max(8, Math.min((nowaRamka.x + nowaRamka.w / 2) * ekran.width - szer / 2, ekran.width - szer - 8)) + "px";
  d.style.top = top + "px";
  $("#mini-dymek-tekst").focus();
});
function zamknijDymekMini() { $("#mini-dymek").hidden = true; nowaRamka = null; renderMini(); }
$("#mini-dymek-anuluj").addEventListener("click", zamknijDymekMini);
$("#mini-dymek-tekst").addEventListener("keydown", (e) => {
  if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); zamknijDymekMini(); }
  else if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("#mini-dymek").requestSubmit(); }
});
$("#okno-mini").addEventListener("cancel", (e) => { if (!$("#mini-dymek").hidden) { e.preventDefault(); zamknijDymekMini(); } });
$("#mini-dymek").addEventListener("submit", (e) => {
  e.preventDefault();
  const tekst = $("#mini-dymek-tekst").value.trim();
  if (!tekst || !nowaRamka) return zamknijDymekMini();
  const r = (v) => Math.round(v * 10000) / 10000;
  st.p.komentarze_miniaturki = [...(st.p.komentarze_miniaturki || []), { id: "m" + Date.now().toString(36),
    plik: st.p.miniaturka.plik, x: r(nowaRamka.x), y: r(nowaRamka.y), w: r(nowaRamka.w), h: r(nowaRamka.h), tekst,
    czas: czasLokalny() }];
  zamknijDymekMini();
  zapisz();
  ostatniaMin = null;
  renderMiniaturka();
});
$("#mini-ogolne").addEventListener("input", () => renderMini());
$("#mini-zamknij").addEventListener("click", () => $("#okno-mini").close());
$("#mini-wyczysc").addEventListener("click", () => {
  if (!confirm("Usunąć wszystkie zaznaczenia na tej miniaturce?")) return;
  const plik = st.p.miniaturka?.plik;
  st.p.komentarze_miniaturki = (st.p.komentarze_miniaturki || []).filter((k) => k.plik !== plik);
  zapisz(); renderMini(); ostatniaMin = null; renderMiniaturka();
});
$("#mini-wyslij").addEventListener("click", proba(async () => {
  const uwagi = komentarzeMini(), tekst = $("#mini-ogolne").value.trim();
  if (!uwagi.length && !tekst) throw new Error("Zaznacz prostokątem, co poprawić, albo wpisz uwagę ogólną");
  clearTimeout(zapisTimer);
  await api("/api/projekt/zapisz", { folder: st.folder, projekt: polaUI(), wersja: wersjaStrony });
  await api("/api/miniaturka/poprawki", { folder: st.folder, uwagi, tekst });
  // wysłane uwagi: z listy znikają, a zostają w logu zadania i w lekcjach
  const plik = st.p.miniaturka?.plik;
  st.p.komentarze_miniaturki = (st.p.komentarze_miniaturki || []).filter((k) => k.plik !== plik);
  $("#mini-ogolne").value = "";
  zapisz();
  $("#okno-mini").close();
  ostatniaMin = null;
  komunikat("Wysłane. Claude poprawia miniaturkę");
  odpytuj();
}));

$("#m-generuj").addEventListener("click", proba(async () => {
  const tytul = $("#m-tytul").value.trim();
  if (!tytul) throw new Error("Wpisz tytuł miniaturki");
  await api("/api/miniaturka", { folder: st.folder, tytul, ja: $("#m-ja").checked, opis: $("#m-opis").value });
  ostatniaMin = null;
  odpytuj();
}));

// ---------------------------------------------------------------- klipy

const OPIS_STANU = { czeka: "w kolejce", proxy: "kopia do podglądu…", transkrypcja: "transkrypcja…", gotowe: "gotowe", blad: "błąd" };

function renderKlipy() {
  const ul = $("#klipy");
  ul.replaceChildren(...st.p.klipy.map((k, i) => el("li", { class: "klip" },
    el("span", { class: "nr" }, i + 1),
    el("div", {},
      el("div", { class: "nazwa-k", title: k.plik }, nazwaPliku(k.plik)),
      el("div", { class: "stan " + (k.stan || "") },
        OPIS_STANU[k.stan] || k.stan, k.dlugosc ? ` · ${czas(k.dlugosc)}` : "")),
    el("div", { class: "przyciski" },
      k.stan === "blad" ? el("button", { title: "Spróbuj ponownie", onclick: proba(async () => {
        await api("/api/klipy/ponow", { folder: st.folder, id: k.id }); odpytuj(); }) }, "↻") : null,
      el("button", { title: "Wyżej", "aria-label": "Przesuń wyżej", disabled: i === 0, onclick: () => przesunKlip(i, -1) }, "↑"),
      el("button", { title: "Niżej", "aria-label": "Przesuń niżej", disabled: i === st.p.klipy.length - 1, onclick: () => przesunKlip(i, 1) }, "↓"),
      el("button", { title: "Usuń z projektu (plik zostaje)", "aria-label": "Usuń z projektu", onclick: proba(async () => {
        if (!confirm(`Usunąć ${nazwaPliku(k.plik)} z projektu? Plik zostanie na dysku, ale zaznaczenia w tym klipie znikną.`)) return;
        await api("/api/klipy/usun", { folder: st.folder, id: k.id });
        st.p.segmenty = st.p.segmenty.filter((s) => s.klip !== k.id);
        if (st.klip === k.id) st.klip = null;
        await odswiezZSerwera(); renderTranskrypcja();
      }) }, "✕")))));
}

const przesunKlip = proba(async (i, o) => {
  const k = st.p.klipy;
  [k[i], k[i + o]] = [k[i + o], k[i]];
  await api("/api/klipy/kolejnosc", { folder: st.folder, kolejnosc: k.map((x) => x.id) });
  renderKlipy(); renderTranskrypcja();
});

strefaUpuszczania($("#upusc-klipy"), proba(async (pliki) => {
  pliki.sort((a, b) => a.name.localeCompare(b.name, "pl", { numeric: true }));
  const pasek = $("#postep");
  pasek.hidden = false;
  try {
    for (const [n, plik] of pliki.entries()) {
      await wyslij(plik, { folder: st.folder, gdzie: "klip" }, (f) => {
        $("div", pasek).style.width = (f * 100) + "%";
        $("span", pasek).textContent = `${n + 1}/${pliki.length} · ${plik.name} · ${Math.round(f * 100)}%`;
      });
      await odswiezZSerwera();
    }
  } finally { pasek.hidden = true; }
  odpytuj();
}));

$("#skanuj").addEventListener("click", proba(async () => {
  const r = await api("/api/klipy/skanuj", { folder: st.folder });
  komunikat(r.dodane.length ? `Dodano: ${r.dodane.join(", ")}` : "Brak nowych plików wideo w folderze projektu");
  await odswiezZSerwera(); odpytuj();
}));

// ---------------------------------------------------------------- media

function renderMedia() {
  const seg = segment();
  $("#media").replaceChildren(...st.p.media.map((m) => {
    const sc = abs(m.plik);
    const b = el("button", {
      class: "miniatura" + (seg && (seg.media || []).includes(m.id) ? " wybrana" : ""),
      title: seg ? "Kliknij, żeby dodać do zaznaczonego fragmentu albo z niego zdjąć" : nazwaPliku(m.plik),
      style: OBRAZ.test(sc) ? `background-image:url("${url(sc)}")` : "",
      onclick: () => przelaczMedia(m.id),
    }, OBRAZ.test(sc) ? null : el("span", { class: "znak" }, "wideo"),
      el("span", { class: "podpis" }, nazwaPliku(m.plik)),
      el("span", { class: "x", title: "Usuń z biblioteki", onclick: proba(async (e) => {
        e.stopPropagation();
        await api("/api/media/usun", { folder: st.folder, id: m.id });
        for (const s of st.p.segmenty) s.media = (s.media || []).filter((x) => x !== m.id);
        await odswiezZSerwera();
      }) }, "✕"));
    return b;
  }));
}

function przelaczMedia(id) {
  const seg = segment();
  if (!seg) return komunikat("Najpierw zaznacz fragment w transkrypcji");
  if (seg.typ === "wytnij") return komunikat("Wycięty fragment nie ma grafik");
  seg.media = seg.media || [];
  seg.media = seg.media.includes(id) ? seg.media.filter((x) => x !== id) : [...seg.media, id];
  zapisz(); renderMedia(); renderInspektor();
}

async function wyslijMedia(pliki, doSegmentu) {
  const seg = doSegmentu ? segment() : null;
  for (const plik of pliki) {
    const r = await wyslij(plik, { folder: st.folder, gdzie: "media" });
    if (seg && r.id && !(seg.media || []).includes(r.id)) seg.media = [...(seg.media || []), r.id];
  }
  if (seg) zapisz();
  await odswiezZSerwera();
}
strefaUpuszczania($("#upusc-media"), proba((p) => wyslijMedia(p, false)));

// ---------------------------------------------------------------- materiały z folderu
// tylko podgląd tego, co Claude dostanie w zleceniu: wybiera z nich sam według notatek

async function wczytajMaterialy() {
  if (!st.folder) return;
  st.materialy = await api("/api/materialy", { folder: st.folder });
  renderMaterialy();
}

function renderMaterialy() {
  const m = st.materialy || { foldery: [], pliki: [] };
  $("#materialy").replaceChildren(...m.pliki.map((f) => el("button", {
    class: "miniatura",
    title: `${f.nazwa}${f.wymiary ? " · " + f.wymiary : ""}${f.dlugosc ? " · " + czas(f.dlugosc) : ""}\nKliknij, żeby pokazać w Finderze`,
    style: f.podglad ? `background-image:url("${url(f.podglad)}")` : "",
    onclick: () => api("/api/pokaz-w-finderze", { sciezka: f.plik }),
  }, f.rodzaj !== "zdjecie" ? el("span", { class: "znak" }, f.rodzaj === "wideo" ? "wideo" : "dźwięk") : null,
    el("span", { class: "podpis" }, nazwaPliku(f.nazwa)))));
  if (!m.pliki.length) $("#materialy").append(el("p", { class: "przyp" }, "Brak zdjęć i klipów poza klipami z mową."));
  const reczne = st.p.foldery_materialow || [];
  $("#foldery-materialow").replaceChildren(...m.foldery.map((f) => el("li", { title: f },
    el("span", {}, nazwaPliku(f)),
    reczne.includes(f) ? el("button", { title: "Przestań przeszukiwać ten folder", "aria-label": "Usuń folder", onclick: proba(async () => {
      await zapiszFolderyMaterialow(reczne.filter((x) => x !== f));
    }) }, "✕") : null)));
}

async function zapiszFolderyMaterialow(lista) {
  st.p.foldery_materialow = lista;
  await api("/api/projekt/zapisz", { folder: st.folder, projekt: { foldery_materialow: lista }, wersja: wersjaStrony });
  await wczytajMaterialy();
}

$("#odswiez-materialy").addEventListener("click", proba(wczytajMaterialy));
$("#dodaj-folder-materialow").addEventListener("click", proba(async () => {
  const r = await api("/api/wybierz-folder", { tytul: "Folder z materiałami do tego filmu" });
  if (!r.folder) return;
  await zapiszFolderyMaterialow([...new Set([...(st.p.foldery_materialow || []), r.folder])]);
}));
// wrzucił pliki w Finderze i wrócił do okna: od razu widać nowe
window.addEventListener("focus", () => { if (st.folder) wczytajMaterialy().catch(() => {}); });

// ---------------------------------------------------------------- transkrypcja

const segment = (id = st.wybrany) => st.p?.segmenty.find((s) => s.id === id) || null;
// scena: kilka zaznaczonych linii naraz (także przez cięcie albo dwa klipy) to jeden fragment filmu:
// jeden typ, styl, grafiki i notatka, a w filmie jedna przebitka. 3.11 (JESUS) dwie linie z cięciem
// między nimi dały dwa osobne fragmenty i dwie różne animacje.
const POLA_SCENY = ["typ", "notatka", "preset", "grafiki", "png", "referencje", "media"];
const czesciSceny = (s) => !s ? [] : s.scena ? st.p.segmenty.filter((x) => x.scena === s.scena) : [s];
const wybranyWScenie = (s) => !!s && (s.id === st.wybrany || (!!s.scena && s.scena === segment()?.scena));
// zmiana w inspektorze dotyczy wybranej części, a pozostałe części sceny dostają to samo
function zgrajScene() {
  const s = segment();
  for (const x of czesciSceny(s)) if (x !== s) for (const k of POLA_SCENY) x[k] = structuredClone(s[k]);
}
function przesuniecieKlipu(id) {
  let t = 0;
  for (const k of st.p.klipy) { if (k.id === id) return t; t += k.dlugosc || 0; }
  return t;
}
function mapaSegmentow(klipId, n) {
  const m = new Array(n).fill(null);
  for (const s of st.p.segmenty) if (s.klip === klipId) for (let i = s.w0; i <= Math.min(s.w1, n - 1); i++) m[i] = s;
  return m;
}

const trybMontazu = () => st.transkrypcja === "montaz" && !!st.p.montaz;
const kluczMontazu = () => st.p.montaz ? JSON.stringify([st.p.montaz.czas, st.p.montaz.slowa.length, st.p.montaz.cofnij]) : "";

function renderLegenda() {
  const m = trybMontazu();
  $("#tryb-transkrypcji").hidden = !st.p.montaz;
  $$("#tryb-transkrypcji button").forEach((b) => b.classList.toggle("aktywna", b.dataset.tryb === (m ? "montaz" : "surowka")));
  $("#cofnij-ciecie").hidden = !(m && st.p.montaz.cofnij);
  const n = ileDoWyciecia();
  $("#do-wyciecia").hidden = !(m && n);
  $("#wytnij-przekreslone").textContent = `✂ Wytnij przekreślone (${n})`;
  $("#podpowiedz").textContent = m
    ? `Film po cięciach: ${czas(st.p.montaz.dlugosc)} · zaznacz słowa → typ albo Wytnij (przekreśla, tniesz potem naraz) · klik w słowo = przewiń podgląd`
    : "Zaznacz tekst myszką · klik w słowo = przewiń wideo";
}
$$("#tryb-transkrypcji button").forEach((b) => b.addEventListener("click", () => {
  st.transkrypcja = b.dataset.tryb;
  renderTranskrypcja();
}));

// tekst gotowego filmu: jeden wiersz na ujęcie, czas = czas w filmie
// słowo z montażu → słowo w swoim klipie (typy fragmentów są zapisane na słowach klipów)
function slowoKlipu(w) {
  const k = st.p.klipy.find((x) => x.id === w.klip);
  const i = k ? k.slowa.findIndex((x) => x.s === w.ks) : -1;
  return i < 0 ? null : [k.id, i];
}
function segmentSlowaMontazu(w) {
  const r = slowoKlipu(w);
  return r ? st.p.segmenty.find((s) => s.klip === r[0] && s.w0 <= r[1] && r[1] <= s.w1) || null : null;
}
// zaznaczenie w montażu → ciągłe kawałki słów w klipach (słowa wycięte pomiędzy nie wchodzą)
function zakresyZMontazu(a, b) {
  const zakresy = [];
  for (const w of st.p.montaz.slowa.slice(a, b + 1)) {
    const r = slowoKlipu(w);
    if (!r) continue;
    const ost = zakresy[zakresy.length - 1];
    if (ost && ost[0] === r[0] && ost[1][1] === r[1] - 1) ost[1][1] = r[1];
    else zakresy.push([r[0], [r[1], r[1]]]);
  }
  return zakresy;
}

function renderMontaz(kont) {
  const m = st.p.montaz, czesci = [];
  m.segmenty.forEach((seg, n) => {
    if (n) czesci.push(el("div", { class: "ciecie" }, "✂ cięcie"));
    const tekst = el("div", { class: "tekst" });
    m.slowa.forEach((w, i) => {
      if (w.n !== n) return;
      const s = segmentSlowaMontazu(w);
      tekst.append(el("span", { class: "w " + (s ? "typ-" + s.typ : "typ-ja-dom") + (wybranyWScenie(s) ? " wybrany" : "")
        + (przekreslone().has(kluczSlowa(w)) ? " przekreslone" : ""), "data-m": i }, w.t), " ");
    });
    czesci.push(el("div", { class: "fragment" },
      el("span", { class: "czas", title: "Przewiń podgląd tutaj", onclick: () => przewinMontaz(seg.wy) }, czas(seg.wy)), tekst));
  });
  kont.replaceChildren(...czesci);
  poprzednieSlowo = null;
}

function renderTranskrypcja() {
  const kont = $("#transkrypcja");
  const przewin = kont.scrollTop;
  renderLegenda();
  if (trybMontazu()) {
    renderMontaz(kont);
    kont.scrollTop = przewin;
    return;
  }
  const czesci = [];
  if (!st.p.klipy.length) czesci.push(el("p", { class: "pusto" }, "Wrzuć klipy po lewej. Transkrypcja pojawi się tutaj."));
  for (const [nk, k] of st.p.klipy.entries()) {
    const off = przesuniecieKlipu(k.id);
    czesci.push(el("div", { class: "klip-naglowek" }, `Klip ${nk + 1} · ${nazwaPliku(k.plik)}`));
    if (!k.slowa.length) {
      czesci.push(el("p", { class: "pusto" }, k.stan === "blad" ? "Transkrypcja nie powiodła się. Kliknij ↻ przy klipie." :
        k.stan === "gotowe" ? "W tym klipie nie wykryto mowy." : "Trwa przygotowanie i transkrypcja…"));
      continue;
    }
    const segs = mapaSegmentow(k.id, k.slowa.length);
    let fr = null, tekst = null, poprzKoniec = null;
    k.slowa.forEach((w, i) => {
      if (w.f !== fr) {
        if (poprzKoniec != null && w.s - poprzKoniec >= 1)
          czesci.push(el("div", { class: "cisza" }, `· ${(w.s - poprzKoniec).toFixed(1).replace(".", ",")} s ciszy ·`));
        fr = w.f;
        tekst = el("div", { class: "tekst" });
        czesci.push(el("div", { class: "fragment" },
          el("span", { class: "czas", title: "Przewiń wideo tutaj", onclick: () => przewinDo(k.id, w.s) }, czas(off + w.s)), tekst));
      }
      const s = segs[i];
      const span = el("span", {
        class: "w " + (s ? "typ-" + s.typ : "typ-ja-dom") + (wybranyWScenie(s) ? " wybrany" : ""),
        "data-k": k.id, "data-i": i,
      }, w.t);
      tekst.append(span, " ");
      poprzKoniec = w.e;
    });
  }
  kont.replaceChildren(...czesci);
  kont.scrollTop = przewin;
}

// klik w słowo: przewiń; klik w zaznaczone słowo: pokaż fragment
$("#transkrypcja").addEventListener("click", (e) => {
  const w = e.target.closest(".w");
  if (!w || !getSelection().isCollapsed) return;
  if (w.dataset.m != null) {
    const sm = st.p.montaz.slowa[+w.dataset.m];
    przewinMontaz(sm.wy);
    return wybierz(segmentSlowaMontazu(sm)?.id || null);
  }
  const k = st.p.klipy.find((x) => x.id === w.dataset.k);
  const i = +w.dataset.i;
  przewinDo(k.id, k.slowa[i].s);
  const s = mapaSegmentow(k.id, k.slowa.length)[i];
  wybierz(s ? s.id : null);
});

// okno poprawki słowa: zwykłe pole na stronie, bo w prompt() dyktowanie Wispr Flow nie zawsze trafiało
function oknoSlowa(stare) {
  const okno = $("#okno-slowa"), pole = $("#slowo-tekst");
  pole.value = stare;
  okno.returnValue = "";
  okno.showModal();
  pole.focus(); pole.select();
  return new Promise((ok) => okno.addEventListener("close", () => ok(okno.returnValue === "ok" ? pole.value : null), { once: true }));
}
$("#slowo-tekst").addEventListener("keydown", (e) => {
  if (e.key === "Enter") { e.preventDefault(); $("#okno-slowa").close("ok"); }
});

// podwójny klik w słowo: poprawka źle rozpoznanego słowa („Barz” → „Bartosz”), bez Claude'a
$("#transkrypcja").addEventListener("dblclick", proba(async (e) => {
  const w = e.target.closest(".w");
  if (!w) return;
  getSelection().removeAllRanges();
  ukryjPasek();
  let klip, ks, stare;
  if (w.dataset.m != null) {
    const sm = st.p.montaz.slowa[+w.dataset.m];
    klip = sm.klip; ks = sm.ks; stare = sm.t;
  } else {
    const k = st.p.klipy.find((x) => x.id === w.dataset.k);
    klip = k.id; ks = k.slowa[+w.dataset.i].s; stare = k.slowa[+w.dataset.i].t;
  }
  const nowe = await oknoSlowa(stare.replace(/[.,!?:;…]+$/, ""));
  if (nowe == null || !nowe.trim() || nowe.trim() === stare) return;
  const r = await api("/api/popraw-slowo", { folder: st.folder, klip, ks, tekst: nowe.trim() });
  st.p.klipy = r.klipy;
  st.p.montaz = r.montaz;
  if (r.w_napisach) st.p.podglad_w_toku = true;
  renderTranskrypcja();
  komunikat(r.w_napisach ? `Poprawione: „${nowe.trim()}”. Podgląd z napisami renderuje się w tle`
                         : `Poprawione w transkrypcji: „${nowe.trim()}”`);
  if (r.w_napisach) odpytuj();
}));

// zaznaczenie myszką → pasek z typami
let zaznaczenie = null;
$("#transkrypcja").addEventListener("mouseup", () => setTimeout(() => {
  const sel = getSelection();
  if (sel.isCollapsed || !sel.rangeCount) return ukryjPasek();
  const zakres = sel.getRangeAt(0);
  const slowa = $$("#transkrypcja .w").filter((w) => zakres.intersectsNode(w.firstChild));
  if (!slowa.length) return ukryjPasek();
  if (trybMontazu()) {
    const idx = slowa.map((w) => +w.dataset.m);
    zaznaczenie = { montaz: [Math.min(...idx), Math.max(...idx)] };
  } else {
    const grupy = {};
    for (const w of slowa) {
      const g = (grupy[w.dataset.k] ||= [Infinity, -Infinity]);
      g[0] = Math.min(g[0], +w.dataset.i); g[1] = Math.max(g[1], +w.dataset.i);
    }
    zaznaczenie = grupy;
  }
  const r = zakres.getBoundingClientRect(), kont = $(".srodek").getBoundingClientRect();
  const pasek = $("#pasek");
  pasek.hidden = false;
  pasek.style.left = Math.max(8, Math.min(r.left - kont.left, kont.width - pasek.offsetWidth - 8)) + "px";
  // nad zaznaczeniem, żeby nie zasłaniać następnej linii; pod nim tylko przy górnej krawędzi
  const nad = r.top - kont.top - pasek.offsetHeight - 8;
  pasek.style.top = (nad > 50 ? nad : r.bottom - kont.top + 8) + "px";
}, 0));
document.addEventListener("mousedown", (e) => { if (!e.target.closest("#pasek")) ukryjPasek(); });
function ukryjPasek() { $("#pasek").hidden = true; }
$$("#pasek button").forEach((b) => b.addEventListener("mousedown", (e) => {
  e.preventDefault();
  if (zaznaczenie?.montaz && b.dataset.typ === "wytnij") przekresl(...zaznaczenie.montaz);
  else if (zaznaczenie?.montaz) {
    nadajTyp(zakresyZMontazu(...zaznaczenie.montaz), b.dataset.typ);
    komunikat("Zaznaczone. Ustaw styl po prawej, a potem „Popraw” w panelu Generowanie: animację robi Claude");
  } else if (zaznaczenie) nadajTyp(zaznaczenie, b.dataset.typ);
  getSelection().removeAllRanges();
  ukryjPasek();
}));

// cięcie w gotowym montażu robi aplikacja (bez Claude'a): plan zmienia się od razu,
// odtwarzacz gra cięcia z kopii klipów, a podgląd z napisami renderuje się w tle
const poCieciu = (r, tekst, wy = 0) => {
  st.p.montaz = r.montaz;
  st.p.podglad_w_toku = true;
  renderTranskrypcja();
  st.odtw = null;
  st.widok === "podglad" ? ustawWideo() : przelaczWidok("podglad");
  przewinMontaz(Math.max(0, wy - 1.5));   // odtwarzacz staje tuż przed miejscem cięcia
  komunikat(tekst);
  odpytuj();
};
// „Wytnij” w montażu tylko przekreśla (4.11): Mikołaj zbiera kilka kwestii i tnie je naraz, jednym renderem.
// Słowo poznajemy po klipie i czasie w klipie, bo te nie zmieniają się po innych cięciach.
const kluczSlowa = (w) => `${w.klip}|${w.ks}`;
const przekreslone = () => new Set(st.p.do_wyciecia || []);
// tylko słowa, które są jeszcze w montażu (Claude mógł je w międzyczasie wyciąć)
function ileDoWyciecia() {
  if (!st.p.montaz || !st.p.do_wyciecia?.length) return 0;
  const zbior = przekreslone();
  return st.p.montaz.slowa.filter((w) => zbior.has(kluczSlowa(w))).length;
}
function przekresl(a, b) {
  const zbior = przekreslone();
  const klucze = st.p.montaz.slowa.slice(a, b + 1).map(kluczSlowa);
  const zdejmij = klucze.every((k) => zbior.has(k));   // całe zaznaczenie już przekreślone → zdejmij
  for (const k of klucze) zdejmij ? zbior.delete(k) : zbior.add(k);
  st.p.do_wyciecia = [...zbior];
  zapisz();
  renderTranskrypcja();
  komunikat(zdejmij ? "Przekreślenie zdjęte"
    : "Przekreślone. Wytnie się dopiero po „Wytnij przekreślone” albo „Zaktualizuj film”");
}
// przekreślone słowa → ciągłe kawałki (klip, czas pierwszego i ostatniego słowa)
function zakresyPrzekreslonych() {
  const zbior = przekreslone(), sl = st.p.montaz?.slowa || [], zakresy = [];
  sl.forEach((w, i) => {
    if (!zbior.has(kluczSlowa(w))) return;
    const ost = zakresy[zakresy.length - 1];
    if (ost && ost.i === i - 1 && ost.klip === w.klip && sl[i - 1].n === w.n) { ost.ks_b = w.ks; ost.i = i; }
    else zakresy.push({ klip: w.klip, ks_a: w.ks, ks_b: w.ks, i0: i, i });
  });
  return zakresy;
}
// render = false, gdy zaraz rusza Claude (on robi podgląd po swojej pracy)
async function wytnijPrzekreslone(render = true) {
  const zakresy = zakresyPrzekreslonych();
  if (!zakresy.length) return false;
  const wy = st.p.montaz.slowa[zakresy[0].i].wy;
  let r;
  try {
    r = await api("/api/wytnij", { folder: st.folder, render, zakresy: zakresy.map((z) => [z.klip, z.ks_a, z.ks_b]) });
  } catch (e) {
    if (/animacja/.test(e.message)) throw new Error("Część przekreśleń leży pod animacją, więc aplikacja ich nie wytnie sama. "
      + "Kliknij „Zaktualizuj film”: Claude wytnie przekreślone i dopasuje animację");
    throw e;
  }
  await wyczyscPrzekreslone();
  if (render) poCieciu(r, `Wycięte (${zakresy.length}). Podgląd z napisami renderuje się w tle`, wy);
  else { st.p.montaz = r.montaz; renderTranskrypcja(); }
  return true;
}
async function wyczyscPrzekreslone() {
  st.p.do_wyciecia = [];
  clearTimeout(zapisTimer);
  await api("/api/projekt/zapisz", { folder: st.folder, projekt: polaUI(), wersja: wersjaStrony });
}
// przed Claude'em: cięcia, których aplikacja nie zrobi sama (pod animacją), idą do niego słowami
async function przekreslonePrzedClaudem(uwagi) {
  if (!ileDoWyciecia()) return uwagi;
  try {
    await wytnijPrzekreslone(false);
    return uwagi;
  } catch (e) {
    const sl = st.p.montaz.slowa;
    const cytaty = zakresyPrzekreslonych().map((z) =>
      `${czas(sl[z.i0].wy)} „${sl.slice(z.i0, z.i + 1).map((w) => w.t).join(" ")}”`);
    await wyczyscPrzekreslone();
    return `${uwagi}\n\nMikołaj przekreślił w aplikacji do wycięcia (czas w obecnym podglądzie). Wytnij je z filmu `
      + `i dopasuj animacje, które na nie wypadają:\n${cytaty.join("\n")}`;
  }
}
$("#wytnij-przekreslone").addEventListener("click", proba(() => wytnijPrzekreslone(true)));
$("#wyczysc-przekreslone").addEventListener("click", () => {
  st.p.do_wyciecia = []; zapisz(); renderTranskrypcja(); komunikat("Przekreślenia zdjęte");
});
$("#cofnij-ciecie").addEventListener("click", proba(async () => {
  poCieciu(await api("/api/cofnij-ciecie", { folder: st.folder }), "Cofnięte. Podgląd z napisami renderuje się w tle");
}));

function nowyId() { return "s" + Date.now().toString(36) + Math.random().toString(36).slice(2, 5); }
function uzupelnij(s) {
  const k = st.p.klipy.find((x) => x.id === s.klip);
  s.od = k.slowa[s.w0].s; s.do = k.slowa[s.w1].e;
  s.tekst = k.slowa.slice(s.w0, s.w1 + 1).map((w) => w.t).join(" ");
  return s;
}

// nowy fragment przykrywa stare: te, które nachodzą, są przycinane albo dzielone.
// Kilka kawałków naraz (linie z cięciem pomiędzy, dwa klipy) to jedna scena.
function nadajTyp(grupy, typ) {
  const d = st.p.domyslne;
  const kawalki = Array.isArray(grupy) ? grupy : Object.entries(grupy);
  const scena = kawalki.length > 1 && typ !== "wytnij" ? "sc" + nowyId().slice(1) : null;
  const nowe = [], przykryte = [];
  for (const [klip, [a, b]] of kawalki) {
    const zostaja = [];
    for (const s of st.p.segmenty) {
      if (s.klip !== klip || s.w1 < a || s.w0 > b) { zostaja.push(s); continue; }
      przykryte.push(s);
      if (s.w0 < a) zostaja.push(uzupelnij({ ...s, w1: a - 1 }));
      if (s.w1 > b) zostaja.push(uzupelnij({ ...structuredClone(s), id: nowyId(), w0: b + 1 }));
    }
    const nowy = uzupelnij({ id: nowyId(), klip, w0: a, w1: b, typ, notatka: "", preset: d.preset,
      grafiki: d.grafiki, png: d.png, referencje: [], media: [], ...(scena ? { scena } : {}) });
    st.p.segmenty = [...zostaja, nowy];
    nowe.push(nowy);
  }
  // zaznaczenie na fragmentach tego samego typu nie gubi ich notatek, grafik ani stylu
  const tenSam = przykryte.filter((s) => s.typ === typ);
  if (tenSam.length && nowe.length) {
    const wzor = tenSam[0], laczone = (k) => [...new Set(tenSam.flatMap((s) => s[k] || []))];
    Object.assign(nowe[0], { preset: wzor.preset, grafiki: wzor.grafiki, png: wzor.png,
      notatka: [...new Set(tenSam.map((s) => (s.notatka || "").trim()).filter(Boolean))].join("\n"),
      referencje: laczone("referencje"), media: laczone("media") });
  }
  st.wybrany = nowe[0]?.id || null;
  zapisz();
  wybierz(st.wybrany);
  przelaczPanel("fragment");
}

function wybierz(id) {
  st.wybrany = id;
  renderTranskrypcja();
  renderInspektor();
  renderMedia();
}

// ---------------------------------------------------------------- odtwarzacz

// podgląd z napisami pasuje do obecnego planu (nie jest starszy niż ostatnie cięcie)
const podgladAktualny = () => !!st.p.podglad && !st.p.podglad_w_toku &&
  (!st.p.montaz || st.p.podglad.czas >= st.p.montaz.czas);

function ustawWideo(tylkoGdyPuste = false) {
  const v = $("#wideo");
  if (st.widok === "podglad") {
    if (st.p.montaz && !podgladAktualny()) {
      if (st.odtw !== "zywy") zagrajSegment(0);
    } else {
      st.odtw = "mp4";
      const zrodlo = st.p.podglad ? url(st.p.podglad.sciezka, st.p.podglad.czas) : "";
      if (v.getAttribute("src") !== zrodlo) v.src = zrodlo;
    }
    renderStanPodgladu();
    return;
  }
  st.odtw = "klip";
  renderStanPodgladu();
  const k = st.p.klipy.find((x) => x.id === st.klip);
  const zrodlo = k && k.proxy ? url(abs(k.proxy)) : "";
  if (tylkoGdyPuste && v.getAttribute("src")) return;
  if (v.getAttribute("src") !== zrodlo) v.src = zrodlo;
}

function renderStanPodgladu() {
  const s = $("#stan-podgladu");
  s.hidden = st.odtw !== "zywy";
  if (s.hidden) return;
  s.textContent = st.p.podglad_w_toku || zadanieTrwa("podglad")
    ? "Na żywo z klipów: same cięcia, bez napisów. Podgląd z napisami renderuje się w tle…"
    : "Na żywo z klipów: same cięcia, bez napisów. Podgląd z napisami jest nieaktualny (zobacz „Generowanie”).";
}

// cięcia na żywo: kolejne ujęcia montażu z kopii klipów, bez czekania na render
function zagrajSegment(n, off = 0, graj = false) {
  const seg = st.p.montaz?.segmenty[n], k = seg && st.p.klipy.find((x) => x.id === seg.klip);
  if (!k?.proxy) return;
  st.odtw = "zywy";
  st.zywy = n;
  const v = $("#wideo"), zrodlo = url(abs(k.proxy));
  const ustaw = () => { v.currentTime = seg.ks + off; if (graj) v.play(); };
  if (v.getAttribute("src") !== zrodlo) {
    v.src = zrodlo;
    v.addEventListener("loadedmetadata", ustaw, { once: true });
  } else ustaw();
}
// timeupdate przychodzi co ~250 ms, za rzadko na cięcie, więc przy odtwarzaniu na żywo pilnujemy każdej klatki
function petlaNaZywo() {
  const v = $("#wideo"), m = st.p.montaz;
  if (st.odtw !== "zywy" || v.paused || !m) return;
  const seg = m.segmenty[st.zywy];
  if (seg && v.currentTime >= seg.kd - 0.02) {
    if (st.zywy + 1 < m.segmenty.length) return zagrajSegment(st.zywy + 1, 0, true);
    v.pause();
  }
  requestAnimationFrame(petlaNaZywo);
}
$("#wideo").addEventListener("play", () => requestAnimationFrame(petlaNaZywo));

function przewinMontaz(wy) {
  if (st.widok !== "podglad") przelaczWidok("podglad");
  const v = $("#wideo"), m = st.p.montaz;
  if (st.odtw === "zywy") {
    let n = 0;
    while (n + 1 < m.segmenty.length && m.segmenty[n + 1].wy <= wy) n++;
    return zagrajSegment(n, Math.max(0, wy - m.segmenty[n].wy - 0.05), !v.paused);
  }
  const ustaw = () => { v.currentTime = Math.max(0, wy - 0.05); };
  v.readyState >= 1 ? ustaw() : v.addEventListener("loadedmetadata", ustaw, { once: true });
}

let poprzednieM = null;
function podswietlMontaz(t) {
  const sl = st.p.montaz?.slowa;
  if (!sl?.length || !trybMontazu()) return;
  let lo = 0, hi = sl.length - 1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; sl[m].wy <= t ? (lo = m) : (hi = m - 1); }
  const span = $(`#transkrypcja .w[data-m="${lo}"]`);
  if (span !== poprzednieM) {
    poprzednieM?.classList.remove("teraz");
    span?.classList.add("teraz");
    poprzednieM = span;
  }
}

function przewinDo(klipId, t) {
  if (st.widok !== "zrodlo") przelaczWidok("zrodlo");
  const v = $("#wideo");
  if (st.klip !== klipId) { st.klip = klipId; ustawWideo(); }
  const ustaw = () => { v.currentTime = Math.max(0, t - 0.05); };
  v.readyState >= 1 ? ustaw() : v.addEventListener("loadedmetadata", ustaw, { once: true });
}

let poprzednieSlowo = null;
$("#wideo").addEventListener("timeupdate", () => {
  if (!st.p) return;
  if (st.widok === "podglad") {
    const v = $("#wideo"), seg = st.p.montaz?.segmenty[st.zywy];
    podswietlMontaz(st.odtw === "zywy" ? (seg ? seg.wy + v.currentTime - seg.ks : 0) : v.currentTime);
    return;
  }
  if (st.widok !== "zrodlo") return;
  const v = $("#wideo"), k = st.p.klipy.find((x) => x.id === st.klip);
  if (!k || !k.slowa.length) return;
  const t = v.currentTime;
  if ($("#pomijaj").checked && !v.paused) {
    const s = st.p.segmenty.find((s) => s.klip === k.id && s.typ === "wytnij" && t >= s.od && t < s.do);
    if (s) { v.currentTime = s.do; return; }
  }
  let lo = 0, hi = k.slowa.length - 1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; k.slowa[m].s <= t ? (lo = m) : (hi = m - 1); }
  const span = $(`#transkrypcja .w[data-k="${k.id}"][data-i="${lo}"]`);
  if (span !== poprzednieSlowo) {
    poprzednieSlowo?.classList.remove("teraz");
    span?.classList.add("teraz");
    poprzednieSlowo = span;
  }
});
// koniec klipu → następny klip, jak w gotowym filmie
$("#wideo").addEventListener("ended", () => {
  if (st.widok !== "zrodlo") return;
  const i = st.p.klipy.findIndex((x) => x.id === st.klip);
  const nast = st.p.klipy[i + 1];
  if (nast && nast.proxy) { st.klip = nast.id; ustawWideo(); $("#wideo").play(); }
});

function przelaczWidok(w) {
  st.widok = w;
  renderJasnosc();
  $$(".zakladki [data-widok]").forEach((b) => b.classList.toggle("aktywna", b.dataset.widok === w));
  $("#pomijaj").parentElement.hidden = w !== "zrodlo";
  ustawWideo();
  renderZnaczniki();
}
$$(".zakladki [data-widok]").forEach((b) => b.addEventListener("click", () => {
  if (b.dataset.widok === "podglad" && !st.p.podglad && !st.p.montaz) return komunikat("Podglądu jeszcze nie ma. Kliknij „Generuj podgląd”");
  przelaczWidok(b.dataset.widok);
}));

function przelaczPanel(p) {
  $$(".zakladki [data-panel]").forEach((b) => b.classList.toggle("aktywna", b.dataset.panel === p));
  $("#panel-fragment").hidden = p !== "fragment";
  $("#panel-generowanie").hidden = p !== "generowanie";
}
$$(".zakladki [data-panel]").forEach((b) => b.addEventListener("click", () => przelaczPanel(b.dataset.panel)));

// ---------------------------------------------------------------- inspektor fragmentu

function miniaturaInspiracji(r, naUsun) {
  const podglad = r.podglad && OBRAZ.test(r.podglad) ? r.podglad : null;
  return el("div", {
    class: "miniatura", title: r.url || nazwaPliku(r.plik || ""),
    style: podglad ? `background-image:url("${url(podglad)}")` : "",
  },
    r.rodzaj === "link" ? el("span", { class: "znak" }, r.stan === "pobieranie" ? "pobieram…" : r.stan === "blad" ? "nie pobrano" : (r.klatki ? "wideo" : "link")) : null,
    el("span", { class: "podpis" }, r.url ? r.url.replace(/^https?:\/\/(www\.)?/, "") : nazwaPliku(r.plik || "")),
    el("button", { class: "x", title: "Usuń", "aria-label": "Usuń inspirację", onclick: naUsun }, "✕"));
}

function polaInspiracji(lista, { naObrazy, naLink, naUsun }) {
  const input = el("input", { placeholder: "Link: Pinterest, TikTok, YouTube, Instagram…" });
  const dodaj = proba(async () => {
    if (!input.value.trim()) return;
    await naLink(input.value.trim()); input.value = "";
  });
  input.addEventListener("keydown", (e) => e.key === "Enter" && dodaj());
  const strefa = el("label", { class: "upuść maly-upusc" },
    el("input", { type: "file", accept: "image/*", multiple: true, hidden: true }), "Upuść zrzuty ekranu / obrazy");
  strefaUpuszczania(strefa, proba(naObrazy));
  return [
    el("div", { class: "siatka" }, lista.map((r) => miniaturaInspiracji(r, proba(() => naUsun(r))))),
    strefa,
    el("div", { class: "wiersz" }, input, el("button", { class: "drugi", onclick: dodaj }, "Dodaj")),
  ];
}

function przyciskiOpcji(opcje, wartosc, naZmiane, klasa = "opcje") {
  return el("div", { class: klasa }, Object.entries(opcje).map(([k, v]) =>
    el("button", { class: k === wartosc ? "aktywny" : "", onclick: () => naZmiane(k) }, v)));
}

let ostatniInspektor = null;
function renderInspektor(tylkoGdyZmiana = false) {
  const seg = segment();
  const panel = $("#panel-fragment");
  // przy odpytywaniu nie przerysowuj, gdy nic się nie zmieniło (pisanie w notatce)
  const klucz = JSON.stringify([seg, st.p.referencje, st.stan.presety.map((p) => p.slug)]);
  if (tylkoGdyZmiana && klucz === ostatniInspektor) return;
  if (tylkoGdyZmiana && panel.contains(document.activeElement) && document.activeElement.matches("textarea, input")) return;
  ostatniInspektor = klucz;

  if (!seg) {
    const n = (t) => new Set(st.p.segmenty.filter((s) => s.typ === t).map((s) => s.scena || s.id)).size;
    panel.replaceChildren(
      el("p", { class: "info" }, "Zaznacz tekst w transkrypcji myszką i wybierz typ. Niezaznaczony tekst to „Ja + napisy”."),
      el("p", { class: "info" }, "Kilka linii zaznaczonych naraz to jedna scena: jeden styl i grafiki, w filmie jedna animacja."),
      el("p", { class: "info" }, `Fragmenty: ${n("ja")} ja · ${n("division")} division · ${n("broll")} b-roll · ${n("wytnij")} wytnij`));
    return;
  }
  const zmienSeg = (pola, przerysuj = true) => { Object.assign(seg, pola); zapisz(); if (przerysuj) { renderTranskrypcja(); renderInspektor(); renderMedia(); } };
  const kolej = st.p.klipy.map((k) => k.id);
  const czesci = czesciSceny(seg).sort((a, b) => kolej.indexOf(a.klip) - kolej.indexOf(b.klip) || a.od - b.od);
  const pierwsza = czesci[0], ostatnia = czesci[czesci.length - 1];
  const refs = (seg.referencje || []).map((id) => st.p.referencje.find((r) => r.id === id)).filter(Boolean);
  const media = (seg.media || []).map((id) => st.p.media.find((m) => m.id === id)).filter(Boolean);
  const animacja = seg.typ === "division" || seg.typ === "broll";
  const presetSel = el("select", { onchange: (e) => zmienSeg({ preset: e.target.value || null }, false) });
  opcjePresetow(presetSel, seg.preset);
  const notatka = el("textarea", { rows: 3, "aria-label": "Notatka dla Claude'a", placeholder: animacja ? "np. pokaż herb Bayernu i statystykę 36 goli" : "np. tu zdjęcie Kane'a z trofeum" },
    seg.notatka || "");
  notatka.addEventListener("input", () => zmienSeg({ notatka: notatka.value }, false));

  panel.replaceChildren(...plaskie([
    el("div", { class: "wiersz miedzy" },
      el("strong", {}, `${czas(przesuniecieKlipu(pierwsza.klip) + pierwsza.od)}–${czas(przesuniecieKlipu(ostatnia.klip) + ostatnia.do)}`),
      el("button", { class: "drugi maly", onclick: () => {
        const usun = new Set(czesci.map((s) => s.id));
        st.p.segmenty = st.p.segmenty.filter((s) => !usun.has(s.id)); zapisz(); wybierz(null);
      } }, "Przywróć domyślne")),
    czesci.length > 1 ? el("div", { class: "wiersz miedzy" },
      el("span", { class: "info" }, `Jedna scena z ${czesci.length} części: wspólny styl, grafiki i notatka, w filmie jedna animacja`),
      el("button", { class: "drugi maly", title: "Każda część zostaje osobnym fragmentem z obecnymi ustawieniami", onclick: () => {
        for (const s of czesci) delete s.scena;
        zapisz(); wybierz(seg.id); komunikat("Rozdzielone: każda część jest teraz osobnym fragmentem");
      } }, "Rozdziel")) : null,
    el("div", { class: "cytat" }, czesci.map((s) => s.tekst).join(" … ")),
    el("div", { class: "pole" }, el("span", {}, "Typ"),
      el("div", { class: "typy" }, Object.entries(NAZWY_TYPOW).map(([k, v]) =>
        el("button", { "data-typ": k, class: seg.typ === k ? "aktywny" : "", onclick: () => zmienSeg({ typ: k }) }, v)))),
    seg.typ === "wytnij" ? el("p", { class: "info" }, "Ten fragment nie wejdzie do filmu. Cięcie wypadnie na granicy mowy, nigdy w środku słowa.") : [
      animacja ? el("div", { class: "pole" }, el("span", {}, "Styl animacji (zapisany)"), presetSel) : null,
      animacja ? el("div", { class: "pole" }, el("span", {}, "Inspiracje tylko dla tego fragmentu"),
        polaInspiracji(refs, {
          naObrazy: async (pliki) => {
            for (const p of pliki) {
              const r = await wyslij(p, { folder: st.folder, gdzie: "referencja" });
              seg.referencje = [...(seg.referencje || []), r.id];
            }
            zapisz(); await odswiezZSerwera(); renderInspektor();
          },
          naLink: async (adres) => {
            const r = await api("/api/referencja/link", { folder: st.folder, url: adres });
            seg.referencje = [...(seg.referencje || []), r.id];
            zapisz(); await odswiezZSerwera(); renderInspektor(); odpytuj();
          },
          naUsun: async (r) => { zmienSeg({ referencje: seg.referencje.filter((x) => x !== r.id) }); },
        })) : null,
      el("div", { class: "pole" }, el("span", {}, "Moje grafiki i wideo do tego fragmentu"),
        media.length ? el("div", { class: "siatka" }, media.map((m) => el("button", {
          class: "miniatura wybrana", title: "Kliknij, żeby zdjąć z fragmentu",
          style: OBRAZ.test(m.plik) ? `background-image:url("${url(abs(m.plik))}")` : "",
          onclick: () => przelaczMedia(m.id) }, el("span", { class: "podpis" }, nazwaPliku(m.plik)))))
          : el("p", { class: "info" }, "Kliknij grafikę w bibliotece po lewej albo upuść nową tutaj."),
        (() => {
          const s = el("label", { class: "upuść maly-upusc" }, el("input", { type: "file", accept: "image/*,video/*", multiple: true, hidden: true }), "Upuść grafiki do tego fragmentu");
          strefaUpuszczania(s, proba((p) => wyslijMedia(p, true)));
          return s;
        })()),
      el("div", { class: "pole" }, el("span", {}, "Szukanie grafik"),
        przyciskiOpcji(GRAFIKI, seg.grafiki, (v) => zmienSeg({ grafiki: v }))),
      seg.grafiki !== "tylko_moje" ? el("div", { class: "pole" }, el("span", {}, "Szukane grafiki (zawsze całe, nieucięte)"),
        przyciskiOpcji({ png: "PNG bez tła", dowolne: "Dowolny format" }, seg.png, (v) => zmienSeg({ png: v }), "opcje dwie")) : null,
      el("div", { class: "pole" }, el("span", {}, "Notatka dla Claude'a"), notatka),
    ]]));
}

// ---------------------------------------------------------------- generowanie

function zadanieTrwa(rodzaj) { return st.zadania.find((z) => z.rodzaj === rodzaj && (z.status === "trwa" || z.status === "czeka")); }
// 9.12 (UNITED CZY UNITED): zdublowany start z błędem był na liście za trwającym montażem, więc panel
// pokazywał czerwony błąd, a montaż szedł niewidoczny. Praca w toku ma pierwszeństwo przed ostatnią na liście.
function ostatnie(rodzaje) {
  const l = [...st.zadania].reverse().filter((z) => rodzaje.includes(z.rodzaj));
  return l.find((z) => z.status === "trwa" || z.status === "czeka") || l[0];
}

function renderLog(z) {
  const log = el("div", { class: "log" }, z.log.map((l) => el("div", {
    class: l.startsWith("Claude: ") ? "claude" : l.startsWith("▸") || l.startsWith("$") ? "narz" : l.startsWith("✗") || l.includes("⚠") ? "zle" : "",
  }, l)));
  return log;
}

const OPIS_STATUSU = { czeka: "czeka", trwa: "w toku", gotowe: "gotowe", blad: "błąd", zatrzymane: "zatrzymane" };
let ostatniGen = null;
function renderGenerowanie() {
  const z = ostatnie(["claude", "render", "podglad"]);
  const klucz = JSON.stringify([z && [z.id, z.status, z.log.length, z.podsumowanie, z.postep, z.etap, z.przyblizony], st.p.podglad, st.p.raport, st.p.film, st.p.claude_sesja]);
  const panel = $("#panel-generowanie");
  const wPanelu = panel.contains(document.activeElement) && document.activeElement.matches("textarea");
  const gotowe = st.p.klipy.length && st.p.klipy.every((k) => k.stan === "gotowe");
  const zajete = !!(zadanieTrwa("claude") || zadanieTrwa("render") || zadanieTrwa("podglad"));
  renderAktualizuj();
  renderFeedback(zajete, gotowe);
  // na przyciskach widać, ile procent pracy już jest zrobione
  const trwajace = zajete && z && ["czeka", "trwa"].includes(z.status) ? z : null;
  const proc = trwajace && trwajace.postep != null ? " " + procentZadania(trwajace) : "";
  if (trwajace) $(trwajace.rodzaj === "render" ? "#render" : "#generuj").textContent =
    (trwajace.rodzaj === "render" ? "Renderuję…" : "Generuję…") + proc;
  else $("#render").textContent = "Render finalny";
  $("#opis-montuj").textContent = trwajace && trwajace.rodzaj === "claude" ? "Montuję…" + proc : "Montuj według opisu";
  $("#aktualizuj").disabled = zajete || !gotowe;
  $("#generuj").disabled = zajete || !gotowe;
  $("#opis-montuj").disabled = zajete || !gotowe;
  $("#opis-montuj").title = zajete ? "Poczekaj, aż skończy się obecna praca" : !gotowe ? "Poczekaj na transkrypcję wszystkich klipów" : "";
  renderOpisStan();
  $("#generuj").title = !gotowe ? "Poczekaj na transkrypcję wszystkich klipów" : "";
  $("#render").disabled = zajete || !st.p.podglad;
  $("#znacznik-gen").replaceChildren(z ? el("span", { class: "kropka " + z.status }) : "");
  if (klucz === ostatniGen || wPanelu) {
    const stary = $(".postep-zad", panel), nowyP = pasekPostepu(z);
    if (stary && nowyP) stary.replaceWith(nowyP);
    const log = $(".log", panel);
    if (log && z) { const nowy = renderLog(z); log.replaceWith(nowy); nowy.scrollTop = nowy.scrollHeight; }
    return;
  }
  ostatniGen = klucz;
  const uwagi = el("textarea", { rows: 4, id: "uwagi", "aria-label": "Poprawki do podglądu", placeholder: "Co poprawić w podglądzie? np. „0:12: division za długo, skróć do końca zdania. Napisy w hooku wyżej.”" },
    st.szkicUwag || "");
  uwagi.addEventListener("input", () => { st.szkicUwag = uwagi.value; });
  const log = z ? renderLog(z) : null;
  panel.replaceChildren(...plaskie([
    z ? el("div", { class: "wiersz miedzy" },
      el("span", { class: "status" }, el("span", { class: "kropka " + z.status }), `${z.opis}: ${OPIS_STATUSU[z.status]}`),
      zajete ? el("button", { class: "niebezp maly", onclick: proba(async () => { await api("/api/zatrzymaj", { id: z.id }); odpytuj(); }) }, "Zatrzymaj") : null)
      : el("p", { class: "info" }, gotowe ? "Wszystko gotowe do pierwszego podglądu. Claude dostaje Twoje zaznaczenia, notatki, style i grafiki."
        : "Najpierw wrzuć klipy i poczekaj na transkrypcję."),
    pasekPostepu(z),
    z && z.podsumowanie ? el("div", { class: "cytat" }, z.podsumowanie) : null,
    log,
    st.p.film ? el("div", { class: "wiersz miedzy" }, el("span", { class: "info" }, "Gotowy film: " + nazwaPliku(st.p.film.sciezka)),
      el("button", { class: "drugi maly", onclick: () => api("/api/pokaz-w-finderze", { sciezka: st.p.film.sciezka }) }, "Pokaż w Finderze")) : null,
    st.p.podglad || st.p.claude_sesja ? el("div", { class: "pole" }, el("span", {}, "Poprawki do podglądu"), uwagi,
      el("button", { class: "glowny", disabled: zajete, onclick: proba(async () => {
        // bez uwag: Claude wprowadza to, co zmieniło się w zleceniu (nowe fragmenty, style, napisy)
        await uruchomGenerowanie("poprawki", uwagi.value.trim() ||
          "Wprowadź zmiany ze zlecenia: nowe lub zmienione fragmenty, ich style i styl napisów.");
      }) }, "Popraw")) : null,
    st.p.raport ? el("details", { open: true }, el("summary", {}, "Raport Claude'a"), el("div", { class: "raport" }, st.p.raport)) : null,
  ]));
  if (log) log.scrollTop = log.scrollHeight;
}

// ---------------------------------------------------------------- niezastosowane zmiany

// to, co o fragmencie wie Claude; kolejność i pola tylko dla przeglądarki nie są zmianą
function odciskSegmentu(s) {
  return JSON.stringify([s.typ, s.preset || null, s.grafiki, s.png, s.notatka || "", s.referencje || [], s.media || []]);
}
// liczba fragmentów (i stylu napisów) różnych od tego, co dostał Claude przy ostatniej udanej wersji
function niezastosowane() {
  const z = st.p.zastosowane;
  if (!z) return null;   // projekt sprzed tej funkcji: nie wiadomo, co Claude dostał
  const klucz = (s) => `${s.klip}:${s.w0}-${s.w1}`;
  const stare = new Map(z.segmenty.map((s) => [klucz(s), odciskSegmentu(s)]));
  const nowe = new Map(st.p.segmenty.map((s) => [klucz(s), odciskSegmentu(s)]));
  let n = (z.napisy || "tff") !== (st.p.napisy || "tff") ? 1 : 0;
  if ((st.p.opis_montazu || "").trim() && (z.opis_montazu || "") !== st.p.opis_montazu.trim()) n++;
  if (st.p.nowe_zasady) n++;
  if (ileDoWyciecia()) n++;   // zmieniona INSTRUKCJA_DLA_CLAUDE.md: Claude dopasuje do niej cały film
  for (const [k, o] of nowe) if (stare.get(k) !== o) n++;
  for (const k of stare.keys()) if (!nowe.has(k)) n++;
  return n;
}

function renderAktualizuj() {
  const b = $("#aktualizuj");
  const jestMontaz = !!(st.p.claude_sesja && (st.p.podglad || st.p.montaz));
  b.hidden = !jestMontaz;
  $("#generuj").textContent = jestMontaz ? "Montaż od nowa" : "Generuj podgląd";
  $("#generuj").className = jestMontaz ? "drugi" : "glowny";
  if (!jestMontaz) return;
  const n = niezastosowane();
  b.className = n ? "glowny" : "drugi";
  b.replaceChildren("Zaktualizuj film", n ? el("span", { class: "licznik", title: "Niezastosowane zmiany" }, String(n)) : "");
  b.title = n ? `Niezastosowane zmiany: ${n}. Claude wprowadzi je do obecnego montażu (jak „Popraw”)`
    : n === 0 ? "Film ma już wszystkie Twoje oznaczenia. Możesz też dopisać uwagi w panelu Generowanie"
    : "Claude wprowadzi do obecnego montażu to, co oznaczyłeś (jak „Popraw”)";
}
$("#aktualizuj").addEventListener("click", proba(async () => {
  const uwagi = $("#uwagi")?.value.trim() || "";
  if (niezastosowane() === 0 && !uwagi)
    throw new Error("Nie ma nowych oznaczeń. Dopisz uwagi w panelu Generowanie albo oznacz fragmenty");
  await uruchomGenerowanie("poprawki", uwagi ||
    "Wprowadź zmiany ze zlecenia: nowe lub zmienione fragmenty, ich style i styl napisów.");
}));

function renderOpisStan() {
  const opis = (st.p.opis_montazu || "").trim();
  const z = st.p.zastosowane;
  $("#opis-stan").textContent = !opis ? "" : z && z.opis_montazu === opis ? "✓ jest w filmie" : "nowy, jeszcze nie w filmie";
}
$("#opis-montuj").addEventListener("click", proba(async () => {
  const zWzorem = st.p.wzor?.stan === "gotowe";
  if (!(st.p.opis_montazu || "").trim() && !zWzorem) throw new Error("Najpierw opisz, co ma się dziać w filmie albo znajdź film-wzór");
  const jestMontaz = !!(st.p.claude_sesja && (st.p.podglad || st.p.montaz));
  await uruchomGenerowanie(jestMontaz ? "poprawki" : "podglad",
    (st.p.opis_montazu || "").trim()
      ? "Zmontuj film według opisu montażu (cały film) z polecenia. Sam podziel go na fragmenty i dobierz typy, style i efekty."
        + (zWzorem ? " Format weź z filmu-wzoru." : "")
      : "Zmontuj ten film 1:1 w formacie filmu-wzoru z polecenia (ta sama forma, nowa treść z nagrań).");
}));

// ---------------------------------------------------------------- plansza „Feedback do filmu” (5.11)
// Mikołaj chciał dawać feedback do gotowego podglądu tak jak w czacie, obok „Opisu montażu”
// (pole „Poprawki” w zakładce Generowanie było schowane). Tekst + wklejone zrzuty idą do Claude'a
// w tej samej rozmowie co montaż (tryb poprawki).
const ZNACZNIK_FB = "<<<FEEDBACK>>>";
function tekstFeedbacku(uwagi) {
  const i = (uwagi || "").indexOf(ZNACZNIK_FB);
  if (i < 0) return null;
  const reszta = uwagi.slice(i + ZNACZNIK_FB.length);
  const k = reszta.indexOf("<<<KONIEC>>>");
  return (k < 0 ? reszta : reszta.slice(0, k)).trim();
}
function renderFeedback(zajete, gotowe) {
  const jest = !!(st.p.podglad || st.p.claude_sesja);
  $("#feedback").hidden = !jest;
  if (!jest) return;
  const b = $("#feedback-wyslij");
  b.disabled = zajete || !gotowe;
  const ile = (st.p.komentarze || []).length;
  b.textContent = zajete && zadanieTrwa("claude") ? "Claude poprawia film…"
    : ile ? `Wyślij feedback (${ile} ${ile === 1 ? "komentarz" : ile < 5 ? "komentarze" : "komentarzy"})` : "Wyślij feedback";
  b.title = zajete ? "Poczekaj, aż skończy się obecna praca" : "";
  const lista = (st.p.generacje || []).map((g) => ({ g, t: tekstFeedbacku(g.uwagi) })).filter((x) => x.t).reverse();
  const klucz = JSON.stringify(lista.map((x) => x.g.czas));
  if ($("#feedback-historia").dataset.klucz === klucz) return;
  $("#feedback-historia").dataset.klucz = klucz;
  $("#feedback-historia").hidden = !lista.length;
  $("#feedback-stan").textContent = lista.length ? `wysłany ${lista.length}×, ostatnio ${lista[0].g.czas}` : "";
  $(".feedback-lista").replaceChildren(...lista.slice(0, 8).map(({ g, t }) =>
    el("div", {}, el("div", { class: "kiedy" }, g.czas), el("div", { class: "cytat" }, t))));
}
function renderZrzutyFeedbacku() {
  $("#feedback-zrzuty").replaceChildren(...st.feedbackZrzuty.map((plik, i) =>
    el("div", { class: "zrzut", title: nazwaPliku(plik) }, el("img", { src: url(plik), alt: "Zrzut do feedbacku" }),
      el("button", { "aria-label": "Usuń zrzut", onclick: () => { st.feedbackZrzuty.splice(i, 1); renderZrzutyFeedbacku(); } }, "×"))));
}
async function dodajZrzutyFeedbacku(pliki) {
  const obrazy = pliki.filter((f) => f.type.startsWith("image/"));
  if (!obrazy.length) return false;
  for (const f of obrazy) {
    const nazwa = f.name && f.name !== "image.png" ? f.name : `zrzut_${Date.now()}.png`;
    const plik = new File([f], nazwa, { type: f.type });
    const j = await wyslij(plik, { gdzie: "feedback", folder: st.folder });
    st.feedbackZrzuty.push(j.plik);
  }
  renderZrzutyFeedbacku();
  komunikat(obrazy.length > 1 ? `Dodano zrzuty: ${obrazy.length}` : "Dodano zrzut ekranu");
  return true;
}
$("#p-feedback").addEventListener("paste", proba(async (e) => {
  const pliki = [...(e.clipboardData?.files || [])];
  if (pliki.some((f) => f.type.startsWith("image/"))) { e.preventDefault(); await dodajZrzutyFeedbacku(pliki); }
}));
$("#p-feedback").addEventListener("dragover", (e) => { e.preventDefault(); e.target.classList.add("nad"); });
$("#p-feedback").addEventListener("dragleave", (e) => e.target.classList.remove("nad"));
$("#p-feedback").addEventListener("drop", proba(async (e) => {
  e.preventDefault(); e.target.classList.remove("nad");
  await dodajZrzutyFeedbacku([...(e.dataTransfer?.files || [])]);
}));
$("#feedback-wyslij").addEventListener("click", proba(async () => {
  const kom = st.p.komentarze || [];
  const tekst = [tekstKomentarzy(kom), $("#p-feedback").value.trim()].filter(Boolean).join("\n\n");
  if (!tekst && !st.feedbackZrzuty.length) throw new Error("Dodaj komentarz (dwuklik w film), napisz feedback albo wklej zrzut ekranu");
  const zrzuty = st.feedbackZrzuty.length ? "\n\nZrzuty ekranu od Mikołaja do tego feedbacku (obejrzyj każdy narzędziem Read):\n"
    + st.feedbackZrzuty.map((p) => "- " + p).join("\n") : "";
  const uwagi = "FEEDBACK MIKOŁAJA DO OBECNEGO PODGLĄDU (plansza „Feedback do filmu”). Traktuj go jak jego uwagi w czacie: "
    + "wprowadź każdą rzecz w całym filmie, obejrzyj efekt na klatkach i w raporcie odpowiedz punkt po punkcie, co zrobiłeś "
    + "(i czego nie dało się zrobić, z powodem). Gdy uwaga brzmi jak ogólna zasada na przyszłość, wpisz ją też do "
    + "„Propozycje do LEKCJE.md” w raporcie.\n" + ZNACZNIK_FB + "\n" + (tekst || "(sam zrzut ekranu)") + "\n<<<KONIEC>>>" + zrzuty;
  await uruchomGenerowanie(st.p.claude_sesja ? "poprawki" : "podglad", uwagi);
  $("#p-feedback").value = "";
  st.feedbackZrzuty = [];
  renderZrzutyFeedbacku();
  if (kom.length) {   // wysłane komentarze zostają w „Poprzedni feedback”, z osi czasu znikają
    st.p.komentarze = [];
    renderKomentarze();
    await api("/api/projekt/zapisz", { folder: st.folder, projekt: polaUI(), wersja: wersjaStrony });
  }
  komunikat("Feedback wysłany. Claude poprawia film (postęp w zakładce Generowanie)");
}));

// ---------------------------------------------------------------- komentarze na osi czasu (13.11)
// Mikołaj: „jestem na timelinie, dwa razy klikam w film i pojawia się małe okienko, gdzie wpisuję uwagi do
// tej konkretnej sceny… na końcu wysyłam feedback ze wszystkich zsumowanych komentarzy”. Komentarz pamięta
// czas: w „Podglądzie montażu” to czas gotowego filmu, w „Klipach” plik i czas surowego nagrania.
const czasD = (s) => { s = Math.max(0, s); const m = Math.floor(s / 60), r = s - m * 60;
  return `${m}:${r < 10 ? "0" : ""}${r.toFixed(1)}`; };
function miejsceTeraz() {
  const v = $("#wideo");
  if (st.widok === "podglad") {
    const seg = st.p.montaz?.segmenty[st.zywy];
    const t = st.odtw === "zywy" && seg ? seg.wy + v.currentTime - seg.ks : v.currentTime;
    return { widok: "podglad", t: Math.round(t * 10) / 10 };
  }
  const k = st.p.klipy.find((x) => x.id === st.klip);
  return { widok: "zrodlo", klip: k?.id, plik: k ? nazwaPliku(k.plik || k.nazwa || "") : "", t: Math.round(v.currentTime * 10) / 10 };
}
const etykietaMiejsca = (m) => m.widok === "podglad" ? czasD(m.t) : `${m.plik || "klip"} · ${czasD(m.t)}`;
function dlugoscWidoku() {
  const v = $("#wideo"), m = st.p.montaz;
  if (st.widok === "podglad" && st.odtw === "zywy" && m?.segmenty?.length) {
    const s = m.segmenty[m.segmenty.length - 1];
    return s.wy + s.kd - s.ks;
  }
  return isFinite(v.duration) ? v.duration : 0;
}
function tekstKomentarzy(lista) {
  if (!lista.length) return "";
  const pos = [...lista].sort((a, b) => (a.widok === b.widok ? a.t - b.t : a.widok === "podglad" ? -1 : 1));
  return "Komentarze z osi czasu (czas „podgląd” = gotowy film MONTAZ_HF/out/podglad.mp4; przy klipie = czas surowego nagrania). "
    + "Każdy dotyczy sceny w tym miejscu — obejrzyj tę klatkę, zanim poprawisz:\n"
    + pos.map((k) => `- [${k.widok === "podglad" ? "podgląd " + czasD(k.t) : "klip " + k.plik + " " + czasD(k.t)}] ${k.tekst}`).join("\n");
}
function przejdzDoKomentarza(k) {
  if (k.widok === "podglad") przewinMontaz(k.t + 0.05);
  else if (k.klip) przewinDo(k.klip, k.t + 0.05);
}
function renderKomentarze() {
  if (!st.p) return;
  const lista = st.p.komentarze || [];
  $("#ile-komentarzy").textContent = lista.length;
  $("#komentarze-wyczysc").hidden = !lista.length;
  $("#komentarze-pusto").hidden = !!lista.length;
  const pos = [...lista].sort((a, b) => (a.widok === b.widok ? a.t - b.t : a.widok === "podglad" ? -1 : 1));
  $("#lista-komentarzy").replaceChildren(...pos.map((k) => el("li", { class: "komentarz" },
    el("button", { class: "pigulka akcent", title: "Przewiń film tutaj", onclick: () => przejdzDoKomentarza(k) }, etykietaMiejsca(k)),
    el("span", { class: "komentarz-tekst" }, k.tekst),
    el("button", { class: "ikona maly", "aria-label": "Usuń komentarz", title: "Usuń komentarz", onclick: () => {
      st.p.komentarze = lista.filter((x) => x.id !== k.id); zapisz(); renderKomentarze(); } }, "✕"))));
  renderZnaczniki();
  const b = $("#feedback-wyslij");
  if (b && !b.disabled) {
    const ile = lista.length;
    b.textContent = ile ? `Wyślij feedback (${ile} ${ile === 1 ? "komentarz" : ile < 5 ? "komentarze" : "komentarzy"})` : "Wyślij feedback";
  }
}
function renderZnaczniki() {
  const pas = $("#znaczniki"), dl = dlugoscWidoku();
  const tu = (st.p?.komentarze || []).filter((k) => k.widok === st.widok && (k.widok === "podglad" || k.klip === st.klip));
  pas.hidden = !tu.length || !dl;
  pas.replaceChildren(...tu.map((k) => el("button", { class: "znacznik", title: `${etykietaMiejsca(k)} · ${k.tekst}`,
    "aria-label": `Komentarz ${etykietaMiejsca(k)}`, style: `left:${Math.min(100, (k.t / dl) * 100)}%`,
    onclick: () => przejdzDoKomentarza(k) })));
}
$("#wideo").addEventListener("loadedmetadata", () => renderZnaczniki());
let klikTimer = null, miejsceDymka = null;
$("#nakladka").addEventListener("click", () => {
  clearTimeout(klikTimer);
  klikTimer = setTimeout(() => { const v = $("#wideo"); v.paused ? v.play() : v.pause(); }, 230);
});
$("#nakladka").addEventListener("dblclick", (e) => {
  e.preventDefault();
  clearTimeout(klikTimer);
  if (!st.p || !$("#wideo").getAttribute("src")) return komunikat("Najpierw włącz film w odtwarzaczu");
  if ($("#feedback").hidden) return komunikat("Komentarze dodajesz do gotowego podglądu. Najpierw „Generuj podgląd”", true);
  $("#wideo").pause();
  miejsceDymka = miejsceTeraz();
  const ekran = $("#ekran").getBoundingClientRect(), d = $("#dymek");
  $("#dymek-czas").textContent = czasD(miejsceDymka.t);
  $("#dymek-gdzie").textContent = miejsceDymka.widok === "podglad" ? "w gotowym filmie" : `w klipie ${miejsceDymka.plik}`;
  $("#dymek-tekst").value = "";
  d.hidden = false;
  const w = d.offsetWidth, h = d.offsetHeight;
  d.style.left = Math.max(8, Math.min(e.clientX - ekran.left - w / 2, ekran.width - w - 8)) + "px";
  d.style.top = Math.max(8, Math.min(e.clientY - ekran.top - h - 14, ekran.height - h - 56)) + "px";
  $("#dymek-tekst").focus();
});
function zamknijDymek() { $("#dymek").hidden = true; miejsceDymka = null; }
$("#dymek-anuluj").addEventListener("click", zamknijDymek);
$("#dymek-tekst").addEventListener("keydown", (e) => {
  if (e.key === "Escape") { e.preventDefault(); zamknijDymek(); }
  else if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("#dymek").requestSubmit(); }
});
$("#dymek").addEventListener("submit", (e) => {
  e.preventDefault();
  const tekst = $("#dymek-tekst").value.trim();
  if (!tekst || !miejsceDymka) return zamknijDymek();
  st.p.komentarze = [...(st.p.komentarze || []), { id: "k" + Date.now().toString(36), ...miejsceDymka, tekst,
    czas: czasLokalny() }];
  zamknijDymek();
  zapisz();
  renderKomentarze();
  komunikat(`Komentarz zapisany (${etykietaMiejsca(st.p.komentarze.at(-1))})`);
});
$("#komentarze-wyczysc").addEventListener("click", () => {
  if (!confirm("Usunąć wszystkie komentarze z osi czasu? Wysłane wcześniej zostają w „Poprzedni feedback”.")) return;
  st.p.komentarze = [];
  zapisz();
  renderKomentarze();
});

async function uruchomGenerowanie(tryb, uwagi = "") {
  clearTimeout(zapisTimer);
  st.szkicUwag = "";
  uwagi = await przekreslonePrzedClaudem(uwagi);
  await api("/api/projekt/zapisz", { folder: st.folder, projekt: polaUI(), wersja: wersjaStrony });
  await api("/api/generuj", { folder: st.folder, tryb, uwagi });
  przelaczPanel("generowanie");
  odpytuj();
}
$("#generuj").addEventListener("click", proba(() => {
  const tryb = st.p.claude_sesja && st.p.podglad ? (confirm("Jest już podgląd. Zrobić montaż od nowa?\n\nOK = od nowa, Anuluj = nic nie rób (do zmian użyj „Popraw”).") ? "podglad" : null) : "podglad";
  return tryb && uruchomGenerowanie(tryb);
}));
$("#render").addEventListener("click", proba(async () => {
  await api("/api/render", { folder: st.folder });
  przelaczPanel("generowanie");
  odpytuj();
}));

// ---------------------------------------------------------------- odpytywanie zadań

let pollTimer, poprzedniStan = "", ostatnieOdswiezenie = 0;
async function odpytuj() {
  clearTimeout(pollTimer);
  if (!st.folder) return;
  try {
    st.zadania = await api("/api/zadania?folder=" + encodeURIComponent(st.folder));
    const stan = JSON.stringify(st.zadania.map((z) => [z.id, z.status]));
    const trwa = st.zadania.some((z) => z.status === "trwa" || z.status === "czeka");
    // Claude potrafi wyrenderować podgląd w trakcie pracy, więc w czasie zadania też zaglądamy co 5 s
    if (stan !== poprzedniStan || (trwa && Date.now() - ostatnieOdswiezenie > 5000)) {
      const bylPodglad = podgladAktualny() && st.p.podglad.czas;
      poprzedniStan = stan;
      ostatnieOdswiezenie = Date.now();
      await odswiezZSerwera();
      if (podgladAktualny() && st.p.podglad.czas !== bylPodglad) {
        if (!zadanieTrwa("claude")) {
          st.widok === "podglad" ? ustawWideo() : przelaczWidok("podglad");
          komunikat("Podgląd z napisami gotowy");
        } else {
          if (st.widok === "podglad") ustawWideo();
          komunikat("Roboczy podgląd gotowy (Claude jeszcze sprawdza): zakładka „Podgląd montażu”");
        }
      } else if (st.widok === "podglad") ustawWideo();
    }
    renderGenerowanie();
    renderMiniaturka();
    renderMiniaturkaAi();
    renderWzor();
    if ($("#style").open) { await renderStyle(true); renderBudowa(); }
  } catch (e) { /* serwer chwilowo zajęty, spróbuj za chwilę */ }
  const aktywne = st.zadania.some((z) => z.status === "trwa" || z.status === "czeka");
  pollTimer = setTimeout(odpytuj, aktywne ? 1200 : 5000);
}

// ---------------------------------------------------------------- style (presety)

$("#otworz-style").addEventListener("click", proba(async () => {
  st.stan = await api("/api/stan");
  st.stylEdytowany ||= st.stan.presety[0]?.slug || null;
  renderStyle();
  $("#style").showModal();
}));
$("#zamknij-style").addEventListener("click", () => $("#style").close());
$("#style").addEventListener("close", proba(async () => {
  st.stan = await api("/api/stan");
  renderDomyslne(); renderInspektor();
}));
$("#nowy-styl-z-filmu").addEventListener("click", () => { st.stylEdytowany = "__nowy"; renderStyle(); });

// formularz: efekt z filmu → Claude buduje szablon i porównanie ze wzorem (budowa_stylu/METODA.md)
function formularzNowegoStylu() {
  const nazwa = el("input", { placeholder: "np. Szybkie zdjęcia z nametagiem" });
  const link = el("input", { placeholder: "Link: Pinterest, Instagram, YouTube, TikTok…" });
  const plik = el("input", { type: "file", accept: "video/*" });
  const od = el("input", { placeholder: "np. 2.5 albo 0:02.5", inputmode: "decimal" });
  const doo = el("input", { placeholder: "np. 5.7 albo 0:05.7", inputmode: "decimal" });
  const opis = el("textarea", { rows: 5, "aria-label": "Opis efektu", placeholder: "Co Ci się podoba w tym efekcie i co jest najważniejsze? np. „szybkie przeskoki zdjęć, imię nad głową jak w Minecrafcie, na końcu najazd na jedno zdjęcie”" });
  const zgoda = el("input", { type: "checkbox" });
  const uklad = el("select", {}, ...["B-roll i Division", "Tylko B-roll (cały ekran)", "Tylko Division (górna połówka)"].map((t) => el("option", {}, t)));
  const start = el("button", { class: "glowny", onclick: proba(async () => {
    if (!nazwa.value.trim()) throw new Error("Podaj nazwę stylu");
    if (!link.value.trim() && !plik.files[0]) throw new Error("Wklej link albo wybierz plik wideo");
    start.disabled = true; start.textContent = "Uruchamiam…";
    try {
      const dane = { nazwa: nazwa.value.trim(), url: link.value.trim(), od: od.value, do: doo.value, opis: opis.value, uklad: uklad.value, zgoda_autora: zgoda.checked };
      if (!dane.url) {   // plik: najpierw folder stylu, potem wysyłka, potem budowa
        const r = await api("/api/preset/nowy", { nazwa: dane.nazwa });
        const w = await wyslij(plik.files[0], { gdzie: "preset", preset: r.slug });
        Object.assign(dane, { slug: r.slug, plik: w.plik });
      }
      const r = await api("/api/styl/zbuduj", dane);
      st.stylEdytowany = r.slug;
      st.stan = await api("/api/stan");
      renderStyle();
      odpytuj();
    } finally { start.disabled = false; start.textContent = "Zbuduj styl"; }
  }) }, "Zbuduj styl");
  return [
    el("p", { class: "info" }, "Wklej film z efektem, który Ci się podoba, i zaznacz, od której do której sekundy jest ten efekt. "
      + "Claude rozłoży go na klatki, zbuduje szablon i zrobi film porównawczy: wzór obok wersji z aplikacji. "
      + "Obejrzysz go i dasz uwagi albo zaakceptujesz. Trwa to zwykle 20–40 minut."),
    el("label", {}, "Nazwa stylu", nazwa),
    el("label", {}, "Link do filmu", link),
    el("label", {}, "…albo plik wideo (np. nagranie ekranu)", plik),
    el("div", { class: "wiersz" }, el("label", {}, "Efekt od (s)", od), el("label", {}, "do (s)", doo)),
    el("label", {}, "Co Ci się podoba", opis),
    el("label", {}, "Gdzie ma działać", uklad),
    el("label", { class: "wiersz", title: "Wtedy Claude bierze telewizor, papier, tło prosto z filmu (najbliżej 1:1). Bez zgody tylko mierzy film i szuka zdjęć na wolnej licencji." }, zgoda, "Mam zgodę autora filmu na użycie jego materiału"),
    start,
  ];
}

const OPIS_BUDOWY = { czeka: "czeka", trwa: "Claude buduje styl", do_oceny: "gotowy do oceny", gotowy: "zaakceptowany", blad: "błąd" };
let ostatniaBudowa = null;
function renderBudowa() {
  const box = $("#budowa-stylu");
  const p = (st.stan.presety || []).find((x) => x.slug === st.stylEdytowany);
  if (!box || !p || !p.budowa) return;
  const b = p.budowa;
  const z = [...st.zadania].reverse().find((x) => x.rodzaj === "styl" && x.cel === p.slug);
  const trwaB = z && (z.status === "trwa" || z.status === "czeka");
  const klucz = JSON.stringify([b, z && [z.id, z.status, z.log.length]]);
  if (klucz === ostatniaBudowa || box.contains(document.activeElement)) return;
  ostatniaBudowa = klucz;
  const uwagi = el("textarea", { rows: 4, "aria-label": "Poprawki stylu", placeholder: "Co poprawić? Pisz konkretnie, z czasem z filmu porównawczego, np. „0:01.2: błysk za długi, we wzorze to jedna klatka”." });
  const stan = trwaB ? "trwa" : b.stan;
  box.replaceChildren(...plaskie([
    el("div", { class: "wiersz miedzy" },
      el("span", { class: "status" }, el("span", { class: "kropka " + (stan === "do_oceny" || stan === "gotowy" ? "gotowe" : stan === "blad" ? "blad" : "trwa") }),
        `Budowa z filmu: ${OPIS_BUDOWY[stan] || stan}`),
      trwaB ? el("button", { class: "niebezp maly", onclick: proba(async () => { await api("/api/zatrzymaj", { id: z.id }); odpytuj(); }) }, "Zatrzymaj") : null),
    b.blad && !trwaB ? el("p", { class: "info zle" }, b.blad) : null,
    trwaB && z ? renderLog(z) : null,
    !trwaB && z && z.podsumowanie ? el("div", { class: "cytat" }, z.podsumowanie) : null,
    !trwaB && b.krytyk && b.krytyk.length ? el("p", { class: "info" + (b.krytyk[b.krytyk.length - 1].ocena >= 8 ? "" : " zle") },
      `Niezależny krytyk: ${b.krytyk.map((k) => k.ocena + "/10").join(" → ")}` +
      (b.krytyk[b.krytyk.length - 1].ocena >= 8 ? "" : ". Poniżej progu 8 — zostały różnice ze wzorem.")) : null,
    !trwaB && b.porownanie ? el("div", { class: "pole" }, el("span", {}, "Porównanie: wzór (lewo) | Twój styl (prawo)"),
      el("video", { src: url(b.porownanie) + "&v=" + encodeURIComponent(JSON.stringify(b.poprawki || []).length), controls: true, loop: true, playsinline: true, class: "porownanie" })) : null,
    !trwaB && (b.stan === "do_oceny" || b.stan === "gotowy" || b.stan === "blad") && b.sesja ? el("div", { class: "pole" }, el("span", {}, "Poprawki"), uwagi,
      el("div", { class: "wiersz" },
        el("button", { class: "drugi", onclick: proba(async () => { await api("/api/styl/popraw", { slug: p.slug, uwagi: uwagi.value }); ostatniaBudowa = null; odpytuj(); }) }, "Popraw"),
        el("button", { class: "drugi", title: "Odkłada obecną wersję do _poprzednie/ i buduje styl od zera według aktualnych wytycznych (Twoje uwagi zostają)", onclick: proba(async () => { if (!confirm("Zbudować ten styl od nowa? Obecna wersja trafi do folderu _poprzednie.")) return; await api("/api/styl/od-nowa", { slug: p.slug }); ostatniaBudowa = null; odpytuj(); }) }, "Zbuduj od nowa"),
        b.stan !== "gotowy" ? el("button", { class: "glowny", onclick: proba(async () => { await api("/api/styl/akceptuj", { slug: p.slug }); st.stan = await api("/api/stan"); ostatniaBudowa = null; renderBudowa(); }) }, "Akceptuj styl") : null)) : null,
  ]));
  const log = $(".log", box);
  if (log) log.scrollTop = log.scrollHeight;
}

let ostatniStyl = null;
async function renderStyle(tylkoGdyZmiana = false) {
  if (tylkoGdyZmiana) {
    st.stan = await api("/api/stan");
    const k = JSON.stringify(st.stan.presety);
    if (k === ostatniStyl || $("#edycja-stylu").contains(document.activeElement)) return;
  }
  ostatniStyl = JSON.stringify(st.stan.presety);
  const presety = st.stan.presety;
  $("#lista-stylow").replaceChildren(...presety.map((p) => el("li", {},
    el("button", { class: p.slug === st.stylEdytowany ? "aktywny" : "", onclick: () => { st.stylEdytowany = p.slug; renderStyle(); } },
      p.nazwa, p.budowa && p.budowa.stan !== "gotowy" ? el("span", { class: "przyp" }, p.budowa.stan === "do_oceny" ? " · do oceny" : p.budowa.stan === "blad" ? " · błąd" : " · w budowie") : ""))));
  const ed = $("#edycja-stylu");
  if (st.stylEdytowany === "__nowy") { ed.replaceChildren(...formularzNowegoStylu()); return; }
  const p = presety.find((x) => x.slug === st.stylEdytowany);
  if (!p) {
    ed.replaceChildren(el("p", { class: "info" }, "Styl to zestaw inspiracji (zrzuty z Pinteresta, linki do filmów) i opis słowami. Wybierasz go potem dla fragmentów Division i B-roll."));
    return;
  }
  let t;
  const zapiszPreset = (pola) => { clearTimeout(t); t = setTimeout(proba(() => api("/api/preset/zapisz", { slug: p.slug, ...pola })), 400); };
  const nazwa = el("input", { value: p.nazwa });
  nazwa.addEventListener("input", () => zapiszPreset({ nazwa: nazwa.value }));
  const opis = el("textarea", { rows: 4, "aria-label": "Opis stylu", placeholder: "Opisz styl słowami: np. papierowe wycinki, kremowe tło, ruch 15 kl/s, czerwone markery, bez ozdobników" }, p.opis || "");
  opis.addEventListener("input", () => zapiszPreset({ opis: opis.value }));
  const odswiez = async () => { st.stan = await api("/api/stan"); renderStyle(); };
  ostatniaBudowa = null;
  ed.replaceChildren(
    p.budowa ? el("div", { id: "budowa-stylu", class: "budowa" }) : "",
    el("label", {}, "Nazwa", nazwa),
    el("label", {}, "Opis stylu (dla Claude'a)", opis),
    el("div", { class: "pole" }, el("span", {}, "Inspiracje: zrzuty ekranu i linki (Pinterest, TikTok, YouTube…)"),
      polaInspiracji(p.referencje, {
        naObrazy: async (pliki) => { for (const f of pliki) await wyslij(f, { gdzie: "preset", preset: p.slug }); await odswiez(); },
        naLink: async (adres) => { await api("/api/referencja/link", { preset: p.slug, url: adres }); await odswiez(); odpytuj(); },
        naUsun: async (r) => { await api("/api/referencja/usun", { preset: p.slug, id: r.id }); await odswiez(); },
      })),
    el("div", {}, el("button", { class: "niebezp maly", onclick: proba(async () => {
      if (!confirm(`Usunąć styl „${p.nazwa}”? Trafi do folderu dane/usuniete_presety.`)) return;
      await api("/api/preset/usun", { slug: p.slug });
      st.stylEdytowany = null; await odswiez();
    }) }, "Usuń styl")));
  renderBudowa();
}

// ---------------------------------------------------------------- start aplikacji

(async () => {
  const projekt = new URLSearchParams(location.search).get("projekt");
  try {
    if (projekt) await otworzProjekt(projekt);
    else await ekranStartowy();
  } catch (e) {
    await ekranStartowy();
    komunikat(e.message, true);
  }
})();


// ---------------------------------------------------------------- film-wzór (26.11)
// Mikołaj: „żeby Claude przeszukał mój komputer i znalazł dokładnie film, który ma być bezpośrednią referencją”.
// Pole przyjmuje ścieżkę, link albo opis; szuka serwer (zadanie „wzor”), wynik trafia do projektu (p.wzor).
let wzorWpisany = null, wzorKlik = 0;
function renderWzor() {
  const wz = st.p?.wzor || null;
  const pole = $("#wzor-pole");
  if (wzorWpisany !== st.folder) {   // nowy projekt: pole z zapisanego zapytania
    pole.value = wz?.zapytanie || "";
    wzorWpisany = st.folder;
  }
  // po restarcie serwera zostaje „szukam” bez zadania: wtedy pole znowu działa
  const szuka = wz?.stan === "szukam" && (Date.now() - wzorKlik < 4000
    || (st.zadania || []).some((z) => z.rodzaj === "wzor" && (z.status === "trwa" || z.status === "czeka")));
  $("#wzor-znajdz").disabled = szuka;
  $("#wzor-znajdz").textContent = szuka ? "Szukam…" : "Znajdź";
  $("#wzor-stan").textContent = !wz ? "" : szuka ? "szukam na komputerze, na Dysku i w sieci…"
    : wz.stan === "gotowe" ? "✓ znaleziony" : wz.stan === "nie_znaleziono" ? "nie znalazłem" : wz.stan === "blad" ? "błąd" : "";
  const wynik = $("#wzor-wynik");
  const pokaz = wz && ["gotowe", "nie_znaleziono", "blad"].includes(wz.stan);
  wynik.hidden = !pokaz;
  if (!pokaz) return;
  const ark = wz.stan === "gotowe" && wz.arkusze?.[0];
  $("#wzor-arkusz").hidden = !ark;
  if (ark) $("#wzor-arkusz").src = url(ark, wz.czas);
  $("#wzor-plik").textContent = wz.stan === "gotowe"
    ? `${wz.plik.split("/").pop()} · ${Math.round(wz.dlugosc || 0)} s · ${wz.skad}${wz.projekt ? " · projekt Montażysty: Claude weźmie jego plan i przebitki" : ""}`
    : wz.stan === "blad" ? (wz.blad || "Błąd szukania") : "";
  $("#wzor-plik").title = wz.plik || "";
  $("#wzor-opis").textContent = wz.opis || "";
  const kand = $("#wzor-kandydaci");
  kand.innerHTML = "";
  if ((wz.kandydaci || []).length) {
    const t = document.createElement("p");
    t.className = "przyp";
    t.textContent = wz.stan === "gotowe" ? "Nie ten? Inne pasujące:" : "Podobne, które znalazłem:";
    kand.append(t);
  }
  for (const k of wz.kandydaci || []) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "drugi maly wzor-kandydat";
    const nazwa = k.plik ? k.plik.split("/").pop() : k.dysk_id ? "Dysk Google" : k.url;
    b.textContent = `To ten: ${nazwa}${k.opis ? " — " + k.opis : ""}`.slice(0, 140);
    b.addEventListener("click", proba(async () => {
      await api("/api/wzor/szukaj", { folder: st.folder, zapytanie: $("#wzor-pole").value.trim(), wybor: k });
      st.p.wzor = { ...(st.p.wzor || {}), stan: "szukam" };
      wzorKlik = Date.now();
      renderWzor(); odpytuj();
    }));
    kand.append(b);
  }
}
$("#wzor-forma").addEventListener("submit", proba(async (e) => {
  e.preventDefault();
  const zapytanie = $("#wzor-pole").value.trim();
  if (!zapytanie) throw new Error("Wpisz ścieżkę, link albo opis filmu-wzoru");
  await api("/api/wzor/szukaj", { folder: st.folder, zapytanie });
  st.p.wzor = { ...(st.p.wzor || {}), zapytanie, stan: "szukam" };
  wzorKlik = Date.now();
  renderWzor(); odpytuj();
}));
$("#wzor-usun").addEventListener("click", proba(async () => {
  await api("/api/wzor/usun", { folder: st.folder });
  st.p.wzor = null;
  $("#wzor-pole").value = "";
  renderWzor();
}));

// ---------------------------------------------------------------- telefon (parowanie QR, tunel Cloudflare)

const tel = { stan: null, adresIdx: 0, timer: null, tick: null, qrUkryty: false, mialInternet: false };

function dataGodzina(ts) {
  const d = new Date(ts * 1000), teraz = new Date(), z = (n) => String(n).padStart(2, "0");
  const godz = `${z(d.getHours())}:${z(d.getMinutes())}`;
  return d.toDateString() === teraz.toDateString() ? `dziś ${godz}` : `${z(d.getDate())}.${z(d.getMonth() + 1)} ${godz}`;
}

function kopiuj(tekst) {
  return el("button", { class: "drugi maly", onclick: async () => {
    try { await navigator.clipboard.writeText(tekst); komunikat("Skopiowane do schowka"); }
    catch { komunikat("Nie udało się skopiować", true); }
  } }, "Kopiuj");
}

function uruchomTelefon() {
  zatrzymajTelefon();
  odswiezTelefon();
  tel.timer = setInterval(() => { if (!$("#start").hidden) odswiezTelefon(); }, 2500);
  tel.tick = setInterval(aktualizujWaznoscKodu, 1000);
}
function zatrzymajTelefon() {
  clearInterval(tel.timer); clearInterval(tel.tick);
  tel.timer = tel.tick = null;
}

async function odswiezTelefon() {
  try {
    const nowy = await api("/api/telefon");
    const stary = tel.stan;
    const adresy = nowy.kod?.adresy || [];
    const maInternet = adresy.some((a) => /Internet/i.test(a.etykieta));
    const sekarangy = !stary?.kod || stary.kod.kod !== nowy.kod?.kod;
    if (sekarangy) {
      tel.qrUkryty = false;
      tel.adresIdx = Math.max(0, adresy.findIndex((a) => /Internet/i.test(a.etykieta)));
    } else if (maInternet && !tel.mialInternet) {
      tel.adresIdx = adresy.findIndex((a) => /Internet/i.test(a.etykieta));
    }
    tel.mialInternet = maInternet;
    tel.stan = nowy;
    renderTelefon();
  } catch (e) { /* telefon nie może zepsuć ekranu startowego */ }
}

function aktualizujWaznoscKodu() {
  const kod = tel.stan?.kod, elW = $("#tel-kod-waznosc");
  if (!kod || !elW) return;
  const zostalo = Math.max(0, Math.round(kod.wygasa - Date.now() / 1000));
  elW.textContent = zostalo <= 0 ? "Kod wygasł — wygeneruj nowy"
    : `Ważny jeszcze ${Math.floor(zostalo / 60)}:${String(zostalo % 60).padStart(2, "0")}`;
}

function rysujQr(tekst) {
  const plotno = $("#tel-qr-plotno"), ctx = plotno.getContext("2d");
  const qr = qrcode(0, "M");
  qr.addData(tekst);
  qr.make();
  const n = qr.getModuleCount(), bok = plotno.width;
  const skala = Math.max(1, Math.floor(bok / (n + 4))), off = Math.floor((bok - n * skala) / 2);
  ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, bok, bok);
  ctx.fillStyle = "#111114";
  for (let r = 0; r < n; r++) for (let c = 0; c < n; c++)
    if (qr.isDark(r, c)) ctx.fillRect(off + c * skala, off + r * skala, skala, skala);
}

function renderTelefon() {
  const s = tel.stan; if (!s) return;
  const tun = s.tunel || {};
  const stanEl = $("#tel-stan");
  stanEl.textContent = tun.stan === "dziala" ? "internet działa" : tun.stan === "laczy" ? "łączę tunel…"
    : tun.stan === "blad" ? "błąd tunelu" : "tylko Wi-Fi";
  stanEl.className = "pigulka" + (tun.stan === "dziala" ? " akcent" : "");
  const cb = $("#tel-tunel");
  cb.checked = !!s.tunel_wlaczony;
  cb.disabled = !s.cloudflared && !s.tunel_wlaczony;

  const w = [];
  if (!s.cloudflared) w.push(el("div", { class: "zle" }, "Brak cloudflared — zainstaluj w Terminalu: brew install cloudflared"));
  for (const adres of s.adresy_lan || [])
    w.push(el("div", { class: "adres" }, el("span", {}, "Wi-Fi"), el("code", {}, adres + "/m"), kopiuj(adres + "/m")));
  if (tun.stan === "dziala" && tun.url)
    w.push(el("div", { class: "adres" }, el("span", {}, "Internet"), el("code", {}, tun.url + "/m"), kopiuj(tun.url + "/m")));
  if (tun.stan === "laczy") w.push(el("div", { class: "przyp" }, "Łączę tunel Cloudflare… (kilka sekund)"));
  if (tun.blad) w.push(el("div", { class: "zle" }, tun.blad));
  if (!(s.adresy_lan || []).length) w.push(el("div", { class: "przyp" }, "Komputer nie jest podłączony do sieci lokalnej."));
  $("#tel-info").replaceChildren(...w);

  $("#tel-urzadzenia").replaceChildren(...(s.urzadzenia || []).map((u) => el("div", { class: "tel-urzadzenie" },
    el("span", {}, "📱 " + u.nazwa),
    el("span", { class: "wiersz" },
      el("span", { class: "przyp" }, u.ostatnio ? "widziany " + dataGodzina(u.ostatnio) : ""),
      el("button", { class: "drugi maly", onclick: proba(async () => {
        await api("/api/telefon/urzadzenie/usun", { id: u.id });
        komunikat("Telefon odłączony");
        odswiezTelefon();
      }) }, "Usuń")))));

  const kod = s.kod, qr = $("#tel-qr");
  $("#tel-zamknij-kod").hidden = !kod || tel.qrUkryty;
  const pokazany = kod && !tel.qrUkryty;
  $("#tel-kod").textContent = kod && !tel.qrUkryty ? "Nowy kod QR" : "Pokaż kod QR";
  if (!pokazany) { qr.hidden = true; return; }
  const adr = kod.adresy || [];
  if (tel.adresIdx >= adr.length) tel.adresIdx = 0;
  const wybrany = adr[tel.adresIdx];
  if (!wybrany) {
    qr.hidden = false;
    $("#tel-kod-tekst").textContent = kod.kod;
    $("#tel-kod-waznosc").textContent = "Komputer nie ma adresu, pod którym telefon może się połączyć";
    $("#tel-adresy").replaceChildren();
    return;
  }
  rysujQr(wybrany.url);
  $("#tel-kod-tekst").textContent = kod.kod;
  aktualizujWaznoscKodu();
  $("#tel-adresy").replaceChildren(...adr.map((a, i) =>
    el("button", { class: i === tel.adresIdx ? "aktywny" : "", onclick: () => { tel.adresIdx = i; renderTelefon(); } }, a.etykieta)));
  qr.hidden = false;
}

$("#tel-kod").addEventListener("click", proba(async () => {
  if (tel.stan?.kod && tel.qrUkryty) { tel.qrUkryty = false; renderTelefon(); return; }
  await api("/api/telefon/kod", {});
  await odswiezTelefon();
  komunikat("Kod gotowy — zeskanuj go telefonem");
}));
$("#tel-zamknij-kod").addEventListener("click", () => { tel.qrUkryty = true; renderTelefon(); });
$("#tel-tunel").addEventListener("change", proba(async (e) => {
  const wlacz = e.target.checked;
  e.target.disabled = true;
  try {
    await api("/api/telefon/tunel", { wlacz });
    komunikat(wlacz ? "Włączam tunel Cloudflare…" : "Tunel wyłączony");
    await odswiezTelefon();
  } finally { e.target.disabled = false; renderTelefon(); }
}));
$("#tel-staly-zapisz").addEventListener("click", proba(async () => {
  const token = $("#tel-staly-token").value.trim(), url = $("#tel-staly-url").value.trim();
  if (token && !/^https:\/\//i.test(url)) throw new Error("Stały adres musi zaczynać się od https://");
  await api("/api/telefon/staly", { token, url });
  $("#tel-staly-token").value = "";
  await odswiezTelefon();
  komunikat(token && url ? "Zapisano stały adres" : "Wyczyszczono stały adres");
}));

// ---------------------------------------------------------------- miniaturka AI (szkic z Canvy -> Nano Banana Pro)

let ostatniaMai = null;

async function wczytajRefMiniaturkiAi() {
  try {
    const r = await api("/api/miniaturka-ai-referencje", {});
    st.mai.ref = r;
    const info = $("#mai-ref-info");
    if (info) info.textContent = `Referencje stylu: ${(r.pliki || []).length} zdjęć · ${r.model} (${r.rozmiar})`;
  } catch (e) { /* nie blokuje pracy */ }
}

function renderMiniaturkaAi() {
  const z = ostatnie(["miniaturka_ai"]);
  const w = st.p?.miniaturka_ai;
  const trwaA = !!zadanieTrwa("miniaturka_ai");
  const draft = st.mai?.draft || (w && w.draft) || null;
  $("#mai-generuj").disabled = trwaA || !draft;
  $("#mai-popraw").hidden = !w || trwaA;
  $("#mai-etykieta").textContent = draft
    ? "Zmień szkic z Canvy (kliknij albo upuść nowy plik)"
    : "Wrzuć szkic miniaturki z Canvy (PNG/JPG) albo kliknij";
  const klucz = JSON.stringify([z && [z.id, z.status, z.log.length, z.postep, z.etap], w, draft, st.mai?.upload]);
  if (klucz === ostatniaMai) return;
  ostatniaMai = klucz;

  const podglad = $("#mai-podglad");
  const czesci = [];
  if (draft) czesci.push(el("figure", {}, el("img", { src: url(draft), alt: "Szkic z Canvy" }),
    el("figcaption", {}, "Twój szkic z Canvy")));
  if (w) czesci.push(el("figure", { class: draft ? "" : "pelny" },
    el("img", { src: url(w.plik) + "&v=" + encodeURIComponent(w.czas || Date.now()), alt: "Miniaturka AI" }),
    el("figcaption", {}, `Miniaturka AI · ${w.rozmiar}${w.koszt ? " · $" + Number(w.koszt).toFixed(2) : ""}`)));
  if (st.mai?.upload) czesci.push(el("figure", { class: czesci.length ? "" : "pelny" },
    el("div", { class: "przyp", style: "padding:18px;text-align:center;background:var(--tlo3);border-radius:14px" }, st.mai.upload)));
  podglad.replaceChildren(...czesci);
  podglad.hidden = !czesci.length;

  const ostatniaLinia = z ? [...(z.log || [])].reverse().find((l) => l.startsWith("✓") || l.startsWith("✗") || l.startsWith("— Prompt")) : null;
  $("#mai-stan").replaceChildren(...plaskie([
    pasekPostepu(z),
    z && z.status !== "gotowe" ? el("div", { class: "status" }, el("span", { class: "kropka " + z.status }),
      `${OPIS_STATUSU[z.status]}${ostatniaLinia ? ": " + ostatniaLinia.replace(/^✓ /, "") : ""}`) : null,
    z && trwaA ? el("button", { class: "niebezp maly", onclick: proba(async () => { await api("/api/zatrzymaj", { id: z.id }); odpytuj(); }) }, "Zatrzymaj") : null,
    w ? el("div", { class: "wiersz miedzy" },
      el("span", { class: "info" }, w.czas + (w.koszt ? ` · $${Number(w.koszt).toFixed(2)}` : "")),
      el("button", { class: "drugi maly", onclick: () => api("/api/pokaz-w-finderze", { sciezka: w.plik_w_projekcie || w.plik }) }, "Pokaż w Finderze")) : null,
    w && w.prompt ? el("details", { class: "mai-prompt-blok" },
      el("summary", {}, "Prompt wysłany do AI"), el("pre", { class: "mai-prompt" }, w.prompt)) : null,
  ]));
}

async function wyslijSzkicAi(file) {
  if (!file) return;
  st.mai.upload = "Wysyłam szkic z Canvy…";
  ostatniaMai = null;
  renderMiniaturkaAi();
  try {
    const r = await wyslij(file, { gdzie: "miniaturka_ai", folder: st.folder }, (fr) => {
      st.mai.upload = `Wysyłam szkic z Canvy… ${Math.round(fr * 100)}%`;
      ostatniaMai = null;
      renderMiniaturkaAi();
    });
    st.mai.draft = r.plik;
    st.mai.upload = null;
    komunikat("Szkic wrzucony — kliknij „Zrób miniaturkę AI”");
  } catch (e) {
    st.mai.upload = null;
    komunikat(e.message, true);
  }
  ostatniaMai = null;
  renderMiniaturkaAi();
}

$("#mai-plik").addEventListener("change", () => {
  const input = $("#mai-plik");
  const f = input.files[0];
  input.value = "";
  wyslijSzkicAi(f);
});
(() => {
  const strefa = $("#upusc-miniaturka-ai");
  strefa.addEventListener("dragover", (e) => { e.preventDefault(); strefa.classList.add("nad"); });
  strefa.addEventListener("dragleave", () => strefa.classList.remove("nad"));
  strefa.addEventListener("drop", (e) => {
    e.preventDefault();
    strefa.classList.remove("nad");
    wyslijSzkicAi(e.dataTransfer.files[0]);
  });
})();
$("#mai-generuj").addEventListener("click", proba(async () => {
  const draft = st.mai?.draft || st.p?.miniaturka_ai?.draft;
  if (!draft) throw new Error("Najpierw wrzuć szkic miniaturki z Canvy");
  const uwagi = $("#mai-uwagi").value.trim();
  await api("/api/miniaturka-ai", { folder: st.folder, uwagi });
  komunikat("Miniaturka AI się robi (ok. 30–60 s)…");
  $("#mai-uwagi").value = "";
  odpytuj();
}));
$("#mai-popraw").addEventListener("click", proba(async () => {
  const uwagi = $("#mai-uwagi").value.trim();
  if (!uwagi) throw new Error("Napisz w polu „Uwagi do AI”, co poprawić");
  await api("/api/miniaturka-ai-poprawki", { folder: st.folder, uwagi });
  komunikat("Poprawiam miniaturkę według uwag…");
  $("#mai-uwagi").value = "";
  odpytuj();
}));
$("#mai-ref-folder").addEventListener("click", proba(async () => {
  const r = st.mai?.ref || await api("/api/miniaturka-ai-referencje", {});
  await api("/api/pokaz-w-finderze", { sciezka: r.folder });
}));
