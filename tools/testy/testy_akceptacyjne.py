#!/usr/bin/env python3
"""
Testy akceptacyjne zakładki „Jajomaty” (brief klienta, str. 10 – wersja informacyjna,
bez formularzy, kodu pocztowego i pinezek).

Uruchomienie (z katalogu głównego strony):
    pip install playwright openpyxl && python -m playwright install chromium
    python tools/testy/testy_akceptacyjne.py [--zrzuty KATALOG]

Skrypt sam stawia lokalny serwer HTTP. Zrzuty ekranu domyślnie trafiają do
docs/jajomaty/testy-zrzuty/ (katalog docs/ nie jest publikowany).
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse, unquote

from playwright.sync_api import sync_playwright

KATALOG = Path(__file__).resolve().parents[2]
STRONY = ["index.html", "jajomaty.html", "regulamin.html", "polityka_prywatnosci.html",
          "in_progress.html", "confirmation.html", "reset.html"]
STRONY_Z_MENU = ["index.html", "jajomaty.html", "regulamin.html", "polityka_prywatnosci.html"]
SZABLON = KATALOG / "docs" / "jajomaty" / "szablon-danych-jajomaty.xlsx"
TAILWIND_OSTRZEZENIE = "cdn.tailwindcss.com should not be used in production"

wyniki: list[tuple[str, bool, str]] = []


def wynik(nazwa: str, ok: bool, szczegoly: str = "") -> None:
    wyniki.append((nazwa, ok, szczegoly))
    print(f"{'✅' if ok else '❌'} {nazwa}" + (f"\n     {szczegoly}" if szczegoly else ""))


# ---------------------------------------------------------------- serwer
def uruchom_serwer() -> tuple[http.server.ThreadingHTTPServer, str]:
    class Cichy(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):  # noqa: D401
            pass
    handler = functools.partial(Cichy, directory=str(KATALOG))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


def przewin_cala(page) -> None:
    """Przewija stronę, żeby doczytały się obrazy z loading=lazy."""
    page.evaluate("""async () => {
        for (let y = 0; y < document.body.scrollHeight; y += 500) {
            window.scrollTo(0, y); await new Promise(r => setTimeout(r, 60));
        }
        window.scrollTo(0, 0);
    }""")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)


def dane_testowe() -> dict:
    """Prawdziwe (nie-przykładowe) lokalizacje do testu statusów."""
    teraz = datetime.now().replace(microsecond=0)
    def lok(i, status_punktu, status_jajek, godz_temu, zrodlo="databox", zdjecie=None):
        return {
            "id": f"TST-{i:03d}", "nazwa": f"Jajomat testowy {i}", "ulica": "ul. Długa",
            "numer": f"{i}A", "kod": "00-950", "miejscowosc": "Warszawa",
            "punkt_orientacyjny": "przy wejściu", "status_punktu": status_punktu,
            "status_jajek": status_jajek,
            "aktualizacja": None if godz_temu is None else (teraz - timedelta(hours=godz_temu)).isoformat(),
            "zrodlo": zrodlo, "zdjecie": zdjecie, "przyklad": False,
        }
    return {"lokalizacje": [
        lok(1, "czynny_24_7", "dostepne", 1),
        lok(2, "czynny_24_7", "koncza_sie", 2),
        lok(3, "czynny_24_7", "brak_chwilowo", 0.5),
        lok(4, "czynny_24_7", "brak_danych", 1),
        lok(5, "czynny_24_7", "dostepne", 10),                    # databox > 6 h => Brak danych
        lok(6, "czynny_24_7", "dostepne", 10, zrodlo="reczne"),   # ręczne < 24 h => Dostępne
        lok(7, "czynny_24_7", "dostepne", 1, zrodlo="nieustalone"),  # => Brak danych
        lok(8, "czynny_24_7", "dostepne", None),                  # brak godziny => Brak danych
        lok(9, "wkrotce", "dostepne", 1),                         # bez statusu jajek
        lok(10, "czasowo_niedostepny", "dostepne", 1),            # wyszarzona, bez statusu
        lok(11, "czynny_24_7", "dostepne", 30, zrodlo="reczne"),  # ręczne > 24 h => Brak danych
    ]}


# ---------------------------------------------------------------- testy
def test_linki(ctx, baza):
    page = ctx.new_page()
    problemy, sprawdzone = [], 0
    for strona in STRONY:
        page.goto(baza + strona, wait_until="networkidle")
        hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))")
        for h in hrefs:
            sprawdzone += 1
            if h.startswith(("tel:", "mailto:")):
                if h.startswith("tel:") and h != "tel:+48661949498":
                    problemy.append(f"{strona}: niestandardowy link tel {h}")
                continue
            if h.startswith("http"):
                if "google.com/maps" not in h and "pankurka.pl" not in h:
                    problemy.append(f"{strona}: link zewnętrzny {h}")
                continue
            cel, _, kotwica = h.partition("#")
            plik = cel or strona
            sciezka = KATALOG / unquote(plik)
            if not sciezka.is_file():
                problemy.append(f"{strona}: brak pliku dla {h}")
                continue
            if kotwica:
                odp = page.request.get(baza + plik)
                if f'id="{kotwica}"' not in odp.text():
                    problemy.append(f"{strona}: brak kotwicy #{kotwica} w {plik}")
            if "form-okolica" in h or "form-miejsce" in h:
                problemy.append(f"{strona}: link do usuniętej ankiety {h}")
    wynik("Linki i kotwice działają na wszystkich stronach", not problemy,
          f"sprawdzono {sprawdzone} linków" + ("; " + "; ".join(problemy) if problemy else ""))

    # kolejność menu + aktywna pozycja
    bledy = []
    for strona in STRONY_Z_MENU:
        page.goto(baza + strona, wait_until="networkidle")
        teksty = page.eval_on_selector_all(
            "#navbar .lg\\:flex > a", "els => els.map(e => e.textContent.replace(/\\s+/g,' ').trim())")
        oczekiwane = ["O nas", "Produkty", "Aplikacja", "Jajomaty Wkrótce", "Sprawdź dostępność"]
        if teksty != oczekiwane:
            bledy.append(f"{strona}: menu {teksty}")
        aktywne = page.eval_on_selector_all("#navbar a[aria-current=page]", "els => els.map(e => e.getAttribute('href'))")
        if strona == "jajomaty.html":
            if aktywne != ["jajomaty.html", "jajomaty.html"]:
                bledy.append(f"jajomaty.html: aktywne {aktywne}")
            else:
                kolor = page.eval_on_selector(
                    "#navbar .lg\\:flex a[aria-current=page]",
                    "e => getComputedStyle(e, '::after').backgroundColor")
                if kolor != "rgb(251, 192, 45)":
                    bledy.append(f"podkreślenie aktywnej pozycji ma kolor {kolor}")
        elif aktywne:
            bledy.append(f"{strona}: nieoczekiwanie aktywne {aktywne}")
    wynik("Menu: O nas · Produkty · Aplikacja · Jajomaty (Wkrótce) · Sprawdź dostępność; „Jajomaty” aktywne (żółte podkreślenie) tylko na podstronie",
          not bledy, "; ".join(bledy))
    page.close()


def test_mobile(browser, baza, zrzuty: Path):
    bledy = []
    for szer in (320, 375):
        ctx = browser.new_context(viewport={"width": szer, "height": 800})
        page = ctx.new_page()
        for strona in STRONY:
            page.goto(baza + strona, wait_until="networkidle")
            sw, cw = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
            if sw > cw:
                bledy.append(f"{strona} @{szer}px: scrollWidth {sw} > {cw}")
            if strona in STRONY_Z_MENU:
                page.click("#mobile-menu-btn")
                if page.get_attribute("#mobile-menu-btn", "aria-expanded") != "true":
                    bledy.append(f"{strona} @{szer}px: aria-expanded nie zmienia się")
                sw, cw = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
                if sw > cw:
                    bledy.append(f"{strona} @{szer}px (menu otwarte): scrollWidth {sw} > {cw}")
                # „Jajomaty” + plakietka w jednej linii
                h = page.eval_on_selector("#mobile-menu a[href='jajomaty.html']",
                                          "e => { const r = e.getClientRects(); return [r.length, e.getBoundingClientRect().height]; }")
                if h[1] > 60:
                    bledy.append(f"{strona} @{szer}px: pozycja Jajomaty zawija się (wys. {h[1]}px)")
                if strona == "index.html" and szer == 375:
                    page.screenshot(path=str(zrzuty / "menu-mobilne-375.png"))
        ctx.close()
    wynik("Wersja mobilna bez poziomego przewijania (320 i 375 px, także z otwartym menu); „Jajomaty” z plakietką w jednej linii",
          not bledy, "; ".join(bledy))


def test_xlsx():
    skrypt = KATALOG / "tools" / "xlsx-do-json.py"
    if not SZABLON.is_file():
        wynik("Skrypt XLSX → JSON", False, f"brak szablonu {SZABLON}")
        return
    tmp = Path(tempfile.mkdtemp())
    try:
        wyj = tmp / "jajomaty.json"
        r = subprocess.run([sys.executable, str(skrypt), str(SZABLON), "--wyjscie", str(wyj)],
                           capture_output=True, text=True, encoding="utf-8")
        ok = r.returncode == 0 and wyj.is_file()
        dane = json.loads(wyj.read_text(encoding="utf-8")) if ok else {}
        lok = dane.get("lokalizacje", [])
        ok = ok and [l["id"] for l in lok] == ["PRZ-001", "PRZ-002", "PRZ-003"] and all(l["przyklad"] for l in lok) \
            and lok[1]["status_jajek"] == "koncza_sie" and lok[0]["status_punktu"] == "wkrotce" \
            and lok[2]["zrodlo"] == "nieustalone" and lok[0]["aktualizacja"] == "2026-12-07T07:30:00" \
            and not lok[0]["nazwa"].startswith("PRZYKŁAD") and "uwagi" not in lok[0]
        wynik("tools/xlsx-do-json.py na oryginalnym szablonie generuje poprawny JSON", ok,
              f"kod wyjścia {r.returncode}; lokalizacji: {len(lok)}")

        from openpyxl import load_workbook
        zepsuty = tmp / "zepsuty.xlsx"
        shutil.copy(SZABLON, zepsuty)
        wb = load_workbook(zepsuty)
        ws = wb["Lokalizacje"]
        ws["E5"] = "00001"            # zły kod
        ws["D6"] = None               # brak numeru
        ws["A7"] = "PRZ-001"          # duplikat ID
        ws["I7"] = "otwarty"          # spoza listy
        wb.save(zepsuty)
        wyj2 = tmp / "zepsuty.json"
        r2 = subprocess.run([sys.executable, str(skrypt), str(zepsuty), "--wyjscie", str(wyj2)],
                            capture_output=True, text=True, encoding="utf-8")
        out = r2.stdout
        oczekiwane = ["Wiersz 5: zły format kodu pocztowego", "Wiersz 6: brak pola „Numer”",
                      "Wiersz 7: zduplikowane ID „PRZ-001”", "Wiersz 7: wartość „otwarty” w kolumnie I"]
        brakuje = [o for o in oczekiwane if o not in out]
        wynik("Na zepsutej kopii skrypt wypisuje błędy z numerami wierszy i nie zapisuje JSON",
              r2.returncode == 1 and not brakuje and not wyj2.exists(),
              "\n     ".join(l for l in out.splitlines() if l.startswith("BŁĄD")) + (f"\n     brakuje: {brakuje}" if brakuje else ""))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_przyklady_ukryte(browser, baza):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    page.goto(baza + "jajomaty.html", wait_until="networkidle")
    karty = page.locator(".pk-lok").count()
    pusto = page.is_visible("#pk-lok-pusto")
    tekst = page.inner_text("#lokalizacje")
    ok = karty == 0 and pusto and "Pierwsze lokalizacje ogłosimy wkrótce na tej stronie" in tekst \
        and "Przykładowa" not in tekst and "PRZ-" not in page.content() and page.is_visible("#pk-lok-pusto a[href='tel:+48661949498']")
    wynik("Przy samych lokalizacjach przykładowych publiczna strona ich nie pokazuje (komunikat „Pierwsze lokalizacje ogłosimy wkrótce” + telefon)",
          ok, f"kart: {karty}, komunikat widoczny: {pusto}")

    page.goto(baza + "jajomaty.html?podglad=1", wait_until="networkidle")
    karty = page.locator(".pk-lok").count()
    przyklad = page.locator(".pk-lok .pk-tag-przyklad").count()
    wynik("Podgląd lokalny (?podglad=1) pokazuje karty przykładowe z plakietką „Przykład”",
          karty == 3 and przyklad == 3 and page.is_visible("#pk-lok-podglad-info"), f"kart: {karty}")

    # ?podglad=1 na domenie produkcyjnej NIE pokazuje przykładów (symulacja hosta pankurka.pl)
    def serwuj(route):
        sciezka = urlparse(route.request.url).path.lstrip("/") or "index.html"
        plik = KATALOG / unquote(sciezka)
        if plik.is_file():
            typ = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
                   ".webp": "image/webp", ".png": "image/png", ".svg": "image/svg+xml"}.get(plik.suffix, "application/octet-stream")
            route.fulfill(status=200, body=plik.read_bytes(), headers={"Content-Type": typ + "; charset=utf-8"})
        else:
            route.fulfill(status=404, body="")
    ctx2 = browser.new_context()
    ctx2.route("https://pankurka.pl/**", serwuj)
    p2 = ctx2.new_page()
    p2.goto("https://pankurka.pl/jajomaty.html?podglad=1", wait_until="networkidle")
    karty = p2.locator(".pk-lok").count()
    wynik("Na domenie pankurka.pl parametr ?podglad=1 nie odsłania przykładów", karty == 0, f"kart: {karty}")
    ctx2.close()
    ctx.close()


def test_statusy_i_nawiguj(browser, baza, zrzuty: Path):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    dane = dane_testowe()
    ctx.route("**/data/jajomaty.json", lambda r: r.fulfill(status=200, body=json.dumps(dane),
                                                            headers={"Content-Type": "application/json"}))
    page = ctx.new_page()
    page.goto(baza + "jajomaty.html", wait_until="networkidle")

    def karta(i):
        return page.locator(f".pk-lok[data-id='TST-{i:03d}']")

    def status(i):
        k = karta(i).locator(".pk-avail")
        return k.inner_text().strip() if k.count() else None

    oczekiwane = {1: "Jajka: Dostępne", 2: "Jajka: Kończą się", 3: "Jajka: Brak chwilowo", 4: "Jajka: Brak danych",
                  5: "Jajka: Brak danych", 6: "Jajka: Dostępne", 7: "Jajka: Brak danych", 8: "Jajka: Brak danych",
                  9: None, 10: None, 11: "Jajka: Brak danych"}
    bledy = []
    for i, ocz in oczekiwane.items():
        s = status(i)
        s = re.sub(r"^[✓!✕?]\s*", "", s) if s else s
        if s != ocz:
            bledy.append(f"TST-{i:03d}: {s!r} zamiast {ocz!r}")
    # godzina aktualizacji
    czas = karta(1).locator(".pk-avail-czas").inner_text()
    if not re.match(r"aktualizacja: (dziś|wczoraj), \d{2}:\d{2}$", czas):
        bledy.append(f"czas: {czas!r}")
    if karta(8).locator(".pk-avail-czas").inner_text() != "brak godziny aktualizacji":
        bledy.append("brak informacji o braku godziny")
    # telefon przy „Brak danych”
    for i in (4, 5, 7, 8, 11):
        if karta(i).locator("a[href='tel:+48661949498']").count() != 1:
            bledy.append(f"TST-{i:03d}: brak telefonu przy „Brak danych”")
    for i in (1, 2, 3, 6):
        if karta(i).locator("a[href^='tel:']").count():
            bledy.append(f"TST-{i:03d}: telefon przy aktualnym statusie")
    # status punktu
    if karta(9).locator(".pk-status-punktu").inner_text() != "Wkrótce":
        bledy.append("TST-009 bez „Wkrótce”")
    if "pk-lok-niedostepny" not in (karta(10).get_attribute("class") or "") or \
            karta(10).locator(".pk-status-punktu").inner_text() != "Czasowo niedostępny":
        bledy.append("TST-010 nie jest wyszarzony / bez statusu")
    if karta(1).locator(".pk-status-punktu").inner_text() != "Czynny 24/7":
        bledy.append("TST-001 bez „Czynny 24/7”")
    # kształt/ikona (nie tylko kolor)
    ikony = page.eval_on_selector_all(".pk-lok .pk-avail-ikona", "els => [...new Set(els.map(e => e.textContent))]")
    if set(ikony) != {"✓", "!", "✕", "?"}:
        bledy.append(f"ikony statusów: {ikony}")
    legenda = page.is_visible("#pk-lok-legenda")
    if not legenda:
        bledy.append("brak legendy statusów")
    przewin_cala(page)
    page.locator("#lokalizacje").screenshot(path=str(zrzuty / "statusy-dane-testowe-1280.png"))
    wynik("Status jajek: 4 stany + godzina; nieaktualne/nieustalone/bez godziny → „Brak danych” + telefon; tylko przy „Czynny 24/7”; legenda",
          not bledy, "; ".join(bledy))

    # Nawiguj
    a = karta(1).locator("a.pk-btn-nawiguj")
    href = a.get_attribute("href")
    ocz = "https://www.google.com/maps/dir/?api=1&destination=ul.%20D%C5%82uga%201A%2C%2000-950%20Warszawa"
    ok = href == ocz and a.get_attribute("target") == "_blank" and a.get_attribute("rel") == "noopener"
    with ctx.expect_page() as nowa:
        ctx.route("https://www.google.com/**", lambda r: r.fulfill(status=200, body="mapa"))
        a.click()
    otwarta = nowa.value.url
    wynik("„Nawiguj” otwiera Mapy Google z adresem punktu (jak formuła w kolumnie H), w nowej karcie",
          ok and otwarta.startswith("https://www.google.com/maps/dir/?api=1&destination="), f"href: {href}")
    ctx.close()


def test_bez_gps_i_formularzy(browser, baza):
    kod = ""
    for p in list(KATALOG.glob("*.html")) + list((KATALOG / "assets").rglob("*.js")) + [KATALOG / "script.js"]:
        kod += p.read_text(encoding="utf-8")
    gps = "geolocation" in kod
    page = browser.new_page()
    bledy = []
    for strona in ["index.html", "jajomaty.html"]:
        page.goto(baza + strona, wait_until="networkidle")
        if strona == "jajomaty.html":
            n = page.locator("form, input, select, textarea").count()
            if n:
                bledy.append(f"{strona}: {n} pól formularza")
        pola = page.eval_on_selector_all("input", "els => els.map(e => (e.name||'') + (e.id||'') + (e.placeholder||''))")
        if any(re.search(r"lat|lng|lon|szeroko|długo|wsp[oó]łrz", p, re.I) for p in pola):
            bledy.append(f"{strona}: pole na współrzędne")
        if page.locator("a[href*='form-okolica'], a[href*='form-miejsce'], #form-okolica, #form-miejsce").count():
            bledy.append(f"{strona}: pozostałości ankiet")
    page.close()
    wynik("Brak navigator.geolocation w kodzie; brak ankiet, pól formularza i pól na współrzędne na podstronie",
          not gps and not bledy, ("geolocation w kodzie; " if gps else "") + "; ".join(bledy))


def test_seo(browser, baza):
    page = browser.new_page()
    page.goto(baza + "jajomaty.html", wait_until="networkidle")
    info = page.evaluate("""() => ({
        title: document.title,
        desc: document.querySelector('meta[name=description]')?.content,
        lang: document.documentElement.lang,
        canonical: document.querySelector('link[rel=canonical]')?.href,
        og: ['og:title','og:description','og:image','og:url'].map(p => !!document.querySelector(`meta[property="${p}"]`)?.content),
        h1: [...document.querySelectorAll('h1')].map(h => h.textContent.replace(/\\s+/g,' ').trim()),
        poziomy: [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(h => h.offsetParent !== null || h.closest('[hidden]') === null).map(h => +h.tagName[1]),
    })""")
    bledy = []
    if info["title"] != "Jajomaty Pan Kurka — świeże jajka 24/7 z jajomatu w Twojej okolicy | Pan Kurka":
        bledy.append(f"title: {info['title']}")
    if not (info["desc"] or "").startswith("Jajomaty Pan Kurka wkrótce w Twojej okolicy — świeże jajka 24/7, codziennie."):
        bledy.append("description")
    if info["lang"] != "pl":
        bledy.append("lang")
    if info["canonical"] != "https://pankurka.pl/jajomaty.html":
        bledy.append(f"canonical {info['canonical']}")
    if not all(info["og"]):
        bledy.append(f"Open Graph {info['og']}")
    if info["h1"] != ["Jajomaty — wkrótce w Twojej okolicy"]:
        bledy.append(f"H1 {info['h1']}")
    poprz = 0
    for poz in info["poziomy"]:
        if poz > poprz + 1:
            bledy.append(f"przeskok nagłówków h{poprz}→h{poz}")
            break
        poprz = poz
    for plik in ("sitemap.xml", "robots.txt"):
        if page.request.get(baza + plik).status != 200:
            bledy.append(f"brak {plik}")
    if "jajomaty.html" not in page.request.get(baza + "sitemap.xml").text():
        bledy.append("sitemap bez /jajomaty.html")
    page.close()
    wynik("SEO podstrony: title, description, lang, canonical, Open Graph, jeden H1, nagłówki bez przeskoków, sitemap/robots",
          not bledy, "; ".join(bledy) or f"kolejność nagłówków: {info['poziomy']}")


def test_alt_i_favicon(browser, baza):
    page = browser.new_page()
    bledy = []
    wymagane = {
        "img/webp/poziomy": "Kogut Pan Kurka w słomkowym kapeluszu, kamizelce i muszce prezentuje otwarty karton brązowych jaj; w tle czerwona stodoła, silos i kury na pastwisku",
        "img/webp/baner": "Wiklinowy kosz z warzywami i zakupami oraz brązowe jajka na drewnianym stole",
        "img/webp/hero-kogut-autko-jajomat": "Kogut Pan Kurka w słomkowym kapeluszu i kamizelce stoi na pastwisku między autkiem dostawczym z kartonami jajek a zielono-żółtym jajomatem; w tle czerwona stodoła i kury nioski",
        "img/webp/dostawa-autkiem": "Kogut Pan Kurka niesie karton jajek od autka dostawczego pod drzwi domu o poranku; w tle pastwisko z kurami nioskami",
        "img/webp/hqklasa0": "Karton jajek Pan Kurka klasa 0",
        "img/webp/hqklasa1": "Karton jajek Pan Kurka klasa 1",
    }
    jajomat_alt = "Nowoczesny ciemnozielony jajomat Pan Kurka z podświetlanym szyldem z logo i napisem Świeże jajka 24/7, panelem z kogutem, kartonami jajek za szkłem i ekranem wyboru produktu; obok kogut Pan Kurka w kapeluszu i kamizelce"
    for strona in ["index.html", "jajomaty.html"]:
        page.goto(baza + strona, wait_until="networkidle")
        przewin_cala(page)
        obrazy = page.eval_on_selector_all("img", """els => els.map(e => ({src: e.getAttribute('src'), alt: e.getAttribute('alt'),
            w: e.getAttribute('width'), h: e.getAttribute('height'), lazy: e.getAttribute('loading'), ok: e.complete && e.naturalWidth > 0}))""")
        for o in obrazy:
            if not o["alt"]:
                bledy.append(f"{strona}: brak alt {o['src']}")
            if not (o["w"] and o["h"]):
                bledy.append(f"{strona}: brak width/height {o['src']}")
            if not o["ok"]:
                bledy.append(f"{strona}: obraz się nie wczytał {o['src']}")
            if not o["src"].endswith(".webp"):
                bledy.append(f"{strona}: nie-WebP {o['src']}")
            if re.search(r"\bkur[aęą]\b", o["alt"] or "", re.I):
                bledy.append(f"{strona}: alt nazywa kogoś kurą: {o['alt']}")
            hero = "hero-kogut" in o["src"] or (strona == "jajomaty.html" and "jajomat-1280" in o["src"])
            if not hero and o["lazy"] != "lazy":
                bledy.append(f"{strona}: bez loading=lazy {o['src']}")
            for pref, alt in wymagane.items():
                if o["src"].startswith(pref) and o["alt"] != alt:
                    bledy.append(f"{strona}: alt {pref}: {o['alt']!r}")
            if strona == "jajomaty.html" and o["src"].startswith("img/webp/jajomat") and o["alt"] != jajomat_alt:
                bledy.append("alt grafiki jajomatu na podstronie")
    for strona in STRONY:
        page.goto(baza + strona)
        ikony = page.eval_on_selector_all("link[rel~=icon], link[rel=apple-touch-icon]", "els => els.map(e => e.getAttribute('href'))")
        if sorted(ikony) != ["apple-touch-icon.png", "favicon-32.png", "favicon.svg"]:
            bledy.append(f"{strona}: favicon {ikony}")
    for f in ("favicon.svg", "favicon-32.png", "apple-touch-icon.png"):
        if page.request.get(baza + f).status != 200:
            bledy.append(f"{f} nie odpowiada 200")
    page.close()
    wynik("Alt grafik (wg pkt 5 makiety), WebP + width/height + lazy, favicon SVG/32/180 na wszystkich stronach",
          not bledy, "; ".join(bledy[:12]))


def test_placeholdery(browser, baza):
    ctx = browser.new_context()
    konfig = (KATALOG / "assets" / "js" / "konfiguracja.js").read_text(encoding="utf-8")
    konfig = konfig.replace("POKAZ_PLAKIETKE_WKROTCE: true", "POKAZ_PLAKIETKE_WKROTCE: false")
    ctx.route("**/assets/js/konfiguracja.js", lambda r: r.fulfill(status=200, body=konfig, headers={"Content-Type": "text/javascript"}))
    page = ctx.new_page()
    page.goto(baza + "jajomaty.html", wait_until="networkidle")
    plakietka = page.is_visible("#navbar .pk-badge-wkrotce")
    ctx.close()
    page = browser.new_page()
    zostaly = []
    for strona in ["index.html", "jajomaty.html"]:
        page.goto(baza + strona, wait_until="networkidle")
        zostaly += [f"{strona}: {t}" for t in page.locator(".ph").all_text_contents()]
        zostaly += [f"{strona}: {m}" for m in re.findall(r"\[[^\]]*(?:do potwierdzenia|do uzupełnienia)[^\]]*\]", page.content(), re.I)]
    page.close()
    wynik("Brak placeholderów „[… do potwierdzenia/uzupełnienia]” na stronach; plakietka „Wkrótce” wyłączana flagą w assets/js/konfiguracja.js",
          not zostaly and not plakietka, "; ".join(zostaly))


def test_konsola(browser, baza):
    bledy = []
    page = browser.new_page()
    page.on("console", lambda m: m.type in ("error", "warning") and TAILWIND_OSTRZEZENIE not in m.text
            and bledy.append(f"{page.url.rsplit('/', 1)[-1]}: {m.type}: {m.text}"))
    page.on("pageerror", lambda e: bledy.append(f"{page.url}: {e}"))
    page.on("requestfailed", lambda r: bledy.append(f"nieudane żądanie: {r.url}"))
    page.on("response", lambda r: r.status >= 400 and bledy.append(f"HTTP {r.status}: {r.url}"))
    for strona in STRONY + ["jajomaty.html?podglad=1"]:
        page.goto(baza + strona, wait_until="networkidle")
        przewin_cala(page)
    page.close()
    wynik("Brak błędów w konsoli i nieudanych żądań (poza znanym ostrzeżeniem Tailwind CDN)", not bledy, "; ".join(bledy[:8]))


def test_html_validate():
    npx = shutil.which("npx")
    if not npx:
        wynik("Walidacja HTML (html-validate)", False, "brak npx/Node.js")
        return
    pliki = ["index.html", "jajomaty.html", "regulamin.html", "polityka_prywatnosci.html"]
    konf = KATALOG / "tools" / "testy" / "html-validate.json"
    r = subprocess.run([npx, "--yes", "html-validate", "--config", str(konf), "--formatter", "text", *pliki],
                       cwd=KATALOG, capture_output=True, text=True, encoding="utf-8")
    linie = [l for l in (r.stdout + r.stderr).splitlines() if l.strip()]
    wynik("HTML waliduje się bez błędów (html-validate, reguły recommended z wyłączeniami stylistycznymi)",
          r.returncode == 0, "; ".join(linie[:10]))


def zrzuty_ekranu(browser, baza, zrzuty: Path):
    zapisane = []
    for szer in (375, 768, 1280):
        ctx = browser.new_context(viewport={"width": szer, "height": 900})
        page = ctx.new_page()
        for strona, nazwa in [("index.html", "strona-glowna"), ("jajomaty.html", "jajomaty"),
                              ("jajomaty.html?podglad=1", "jajomaty-podglad")]:
            page.goto(baza + strona, wait_until="networkidle")
            przewin_cala(page)
            plik = zrzuty / f"{nazwa}-{szer}.png"
            page.screenshot(path=str(plik), full_page=True)
            zapisane.append(plik.name)
        ctx.close()
    wynik("Zrzuty ekranu 375/768/1280 px (obie strony + podgląd)", True, ", ".join(zapisane))


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--zrzuty", type=Path, default=KATALOG / "docs" / "jajomaty" / "testy-zrzuty")
    a = ap.parse_args()
    a.zrzuty.mkdir(parents=True, exist_ok=True)
    srv, baza = uruchom_serwer()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context()
            test_linki(ctx, baza)
            ctx.close()
            test_mobile(browser, baza, a.zrzuty)
            test_xlsx()
            test_przyklady_ukryte(browser, baza)
            test_statusy_i_nawiguj(browser, baza, a.zrzuty)
            test_bez_gps_i_formularzy(browser, baza)
            test_seo(browser, baza)
            test_alt_i_favicon(browser, baza)
            test_placeholdery(browser, baza)
            test_konsola(browser, baza)
            test_html_validate()
            zrzuty_ekranu(browser, baza, a.zrzuty)
            browser.close()
    finally:
        srv.shutdown()
    nieudane = [w for w in wyniki if not w[1]]
    print(f"\nWynik: {len(wyniki) - len(nieudane)}/{len(wyniki)} testów zaliczonych. Zrzuty: {a.zrzuty}")
    return 1 if nieudane else 0


if __name__ == "__main__":
    sys.exit(main())
