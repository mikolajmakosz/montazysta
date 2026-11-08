"""Prawdziwy zrzut ekranu artykułu / strony (np. wykres NASDAQ, wyniki wyborów, cennik) do przebitki.

8.11.2026, film BAŃKA AI. Mikołaj opisał: „znajdź artykuł w internecie, pokaż tytuł, podkreśl zdanie
o 50 miliardach”, „faktyczny screen spadku NASDAQ”, „Financial Statement obu spółek”. Claude w tle miał
tylko WebSearch, więc zrobił schematy w stylu Apple. Mikołaj: „nie użyłeś prawdziwych zdjęć z artykułów,
tylko animacji”. Ten skrypt otwiera stronę w Chrome (bez okna), zamyka okna cookies, robi zrzut
i zwraca POŁOŻENIE zdań do zaznaczenia (piksele na zrzucie), żeby przebitka mogła je podkreślić.

  python3 zrzut_artykulu.py "<adres strony>" --cel MONTAZ_HF/assets/zrzuty/google_50mld.png \
      [--zaznacz "50 billion" --zaznacz "negative free cash flow"] [--komputer] [--wysokosc 1600]

Domyślnie widok telefonu (szerokość zrzutu ~1080 px, pasuje do rolki 9:16); --komputer = widok 1440 px.
Kadr zaczyna się od tytułu artykułu (h1); gdy pierwsze zdanie z --zaznacz się wtedy nie mieści,
strona jest przewinięta tak, że to zdanie jest na środku (działa też na stronach-aplikacjach).
Wynik (stdout, JSON): plik, url, tytul, szerokosc, wysokosc, naglowek [x,y,w,h], zaznaczenia
[{tekst, prostokaty:[[x,y,w,h], …]}] (jeden prostokąt na linijkę tekstu), nie_znaleziono [...].
Kod 2 = strona się nie otworzyła albo jest pusta (paywall, blokada botów): weź INNY artykuł o tym samym.
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import tempfile

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

JS = r"""
const puppeteer = require(process.env.PUP);
const a = JSON.parse(process.env.ARGS);
(async () => {
  const b = await puppeteer.launch({executablePath: process.env.CHROME, headless: true,
    args: ['--no-first-run', '--disable-blink-features=AutomationControlled', '--lang=en-US,en,pl']});
  const p = await b.newPage();
  if (a.komputer) await p.setViewport({width: 1440, height: Math.round(a.wysokosc), deviceScaleFactor: 1});
  else {
    await p.setUserAgent('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1');
    await p.setViewport({width: 432, height: Math.round(a.wysokosc / 2.5), deviceScaleFactor: 2.5, isMobile: true, hasTouch: true});
  }
  let status = 0;
  try { const r = await p.goto(a.url, {waitUntil: 'networkidle2', timeout: 45000}); status = r ? r.status() : 0; }
  catch (e) { try { await p.goto(a.url, {waitUntil: 'domcontentloaded', timeout: 30000}); } catch (e2) {} }
  await new Promise(r => setTimeout(r, 2500));
  // okna cookies / zgody: kliknij „akceptuj” (także w ramkach), potem usuń to, co dalej zasłania
  const slowa = /^(accept( all)?( cookies)?|i agree|agree|allow all|got it|ok|zgadzam się|akceptuj(ę)?( wszystkie)?|przejdź do serwisu|alle akzeptieren|tout accepter|aceptar( todo)?)$/i;
  for (const f of p.frames()) {
    try {
      await f.evaluate((src) => {
        const re = new RegExp(src, 'i');
        for (const el of document.querySelectorAll('button, a[role=button], [role=button], input[type=button], input[type=submit]')) {
          const t = (el.innerText || el.value || '').trim();
          if (re.test(t)) { el.click(); return; }
        }
      }, slowa.source);
    } catch (e) {}
  }
  await new Promise(r => setTimeout(r, 1500));
  await p.evaluate(() => {
    for (const el of document.querySelectorAll('body *')) {
      const s = getComputedStyle(el);
      if ((s.position === 'fixed' || s.position === 'sticky') && el.offsetHeight > 40) el.remove();
    }
    for (const el of document.querySelectorAll('[id*=cookie i], [class*=cookie i], [id*=consent i], [class*=consent i], [class*=paywall i], [class*=newsletter i], iframe[src*=consent]'))
      el.remove();
    document.documentElement.style.overflow = 'auto'; document.body.style.overflow = 'auto';
  });
  await new Promise(r => setTimeout(r, 500));
  // 1) znajdź tytuł i zdania (pierwsze wystąpienie od góry, najgłębszy element)
  const info = await p.evaluate((zazn) => {
    const norm = s => s.replace(/\s+/g, ' ').toLowerCase();
    const h1 = document.querySelector('article h1, main h1, h1');
    window.__h1 = h1;
    window.__cele = [];
    const brak = [];
    for (const z of zazn) {
      const cel = norm(z);
      const w = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
      let best = null;
      while (w.nextNode()) {
        const el = w.currentNode;
        if (!norm(el.innerText || '').includes(cel)) continue;
        if ([...el.children].some(c => norm(c.innerText || '').includes(cel))) continue;
        const r0 = el.getBoundingClientRect();
        if (r0.width < 2 || r0.height < 2) continue;
        best = el; break;
      }
      if (!best) { brak.push(z); continue; }
      let zakres = null;
      const tw = document.createTreeWalker(best, NodeFilter.SHOW_TEXT);
      let pelny = '', wezly = [];
      while (tw.nextNode()) { wezly.push([tw.currentNode, pelny.length]); pelny += tw.currentNode.textContent; }
      const i = pelny.replace(/\s/g, ' ').toLowerCase().indexOf(z.toLowerCase());
      if (i >= 0) {
        const pozycja = k => { for (let j = wezly.length - 1; j >= 0; j--) if (wezly[j][1] <= k) return [wezly[j][0], k - wezly[j][1]]; };
        const [n1, o1] = pozycja(i), [n2, o2] = pozycja(i + z.length);
        try { zakres = document.createRange(); zakres.setStart(n1, o1); zakres.setEnd(n2, Math.min(o2, n2.textContent.length)); } catch (e) { zakres = null; }
      }
      window.__cele.push({tekst: z, el: best, zakres});
    }
    return {tytul: (h1 && h1.innerText.trim()) || document.title, brak, tekstu: (document.body.innerText || '').length};
  }, a.zaznacz);
  // 2) przewiń (działa też na stronach z wewnętrznym przewijaniem): tytuł u góry, a gdy pierwsze zdanie
  //    wtedy nie mieści się w kadrze — zdanie na środku. Potem zrzut tego, co widać, i pomiar w pikselach.
  const wynik = await p.evaluate(() => {
    const H = innerHeight;
    const prost = c => (c.zakres ? [...c.zakres.getClientRects()].filter(r => r.width > 2) : []).concat(
      c.zakres && c.zakres.getClientRects().length ? [] : [c.el.getBoundingClientRect()]);
    if (window.__h1) { window.__h1.scrollIntoView({block: 'start'}); window.scrollBy(0, -30); }
    const c0 = window.__cele[0];
    if (c0) {
      const r = prost(c0);
      if (!r.length || r[r.length - 1].bottom > H - 40 || r[0].top < 0) c0.el.scrollIntoView({block: 'center'});
    }
    return true;
  });
  await new Promise(r => setTimeout(r, 900));
  const pomiar = await p.evaluate(() => {
    const rr = r => [r.left, r.top, r.width, r.height];
    const prost = c => {
      const z = c.zakres ? [...c.zakres.getClientRects()].filter(r => r.width > 2) : [];
      return (z.length ? z : [c.el.getBoundingClientRect()]).map(rr);
    };
    return {naglowek: window.__h1 ? rr(window.__h1.getBoundingClientRect()) : null,
            cele: window.__cele.map(c => ({tekst: c.tekst, prostokaty: prost(c)})),
            szer: document.documentElement.clientWidth, H: innerHeight};
  });
  const skala = a.komputer ? 1 : 2.5;
  await p.screenshot({path: a.cel});
  const prz = r => r.map(v => Math.round(v * skala));
  const widoczne = r => r[1] + r[3] > 0 && r[1] < pomiar.H;
  console.log(JSON.stringify({plik: a.cel, url: p.url(), status, tytul: info.tytul,
    szerokosc: Math.round(pomiar.szer * skala), wysokosc: Math.round(pomiar.H * skala),
    naglowek: pomiar.naglowek && widoczne(pomiar.naglowek) ? prz(pomiar.naglowek) : null,
    zaznaczenia: pomiar.cele.map(c => ({tekst: c.tekst, prostokaty: c.prostokaty.filter(widoczne).map(prz),
                                        poza_kadrem: !c.prostokaty.some(widoczne)})),
    nie_znaleziono: info.brak, znakow_tekstu: info.tekstu}));
  await b.close();
})().catch(e => { console.error(String(e)); process.exit(2); });
"""


def puppeteer():
    for d in sorted(glob.glob(os.path.expanduser("~/.npm/_npx/*/node_modules/puppeteer-core")),
                    key=os.path.getmtime, reverse=True):
        if os.path.exists(os.path.join(d, "package.json")):
            return d
    sys.exit("brak puppeteer-core (uruchom raz: npx --yes hyperframes@0.8.193 --version)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--cel", required=True)
    ap.add_argument("--zaznacz", action="append", default=[])
    ap.add_argument("--komputer", action="store_true")
    ap.add_argument("--wysokosc", type=int, default=1600, help="maks. wysokość zrzutu w pikselach")
    a = ap.parse_args()
    cel = os.path.abspath(a.cel)
    os.makedirs(os.path.dirname(cel), exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(JS)
    env = dict(os.environ, PUP=puppeteer(), CHROME=CHROME, ARGS=json.dumps(
        {"url": a.url, "cel": cel, "zaznacz": a.zaznacz, "komputer": a.komputer, "wysokosc": a.wysokosc}))
    try:
        r = subprocess.run(["node", f.name], env=env, capture_output=True, text=True, timeout=150)
    finally:
        os.remove(f.name)
    if r.returncode or not r.stdout.strip():
        sys.stderr.write(r.stderr[-1500:])
        sys.exit(2)
    w = json.loads(r.stdout.strip().splitlines()[-1])
    if w["znakow_tekstu"] < 400 or (w["status"] and w["status"] >= 400):
        w["uwaga"] = ("strona prawie pusta albo zablokowana (paywall / ochrona przed botami) — obejrzyj zrzut "
                      "(Read) i jeśli nie widać artykułu, weź inny artykuł o tym samym")
    print(json.dumps(w, ensure_ascii=False))
    return 2 if "uwaga" in w and w["znakow_tekstu"] < 400 else 0


if __name__ == "__main__":
    sys.exit(main())
