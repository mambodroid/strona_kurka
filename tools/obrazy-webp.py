#!/usr/bin/env python3
"""
Generuje lekkie wersje WebP grafik strony (img/webp/<nazwa>-<szerokość>.webp)
oraz obraz Open Graph dla podstrony Jajomaty.

Uruchomienie (z katalogu głównego strony):
    python tools/obrazy-webp.py

Gdy grafik dostarczy finalne pliki autka / jajomatu / hero, podmień ścieżki
w ZRODLA_TYMCZASOWE (albo wgraj pliki pod te same nazwy) i uruchom skrypt ponownie.
Wymaga: pip install pillow
"""
from pathlib import Path
import sys

try:
    from PIL import Image
except ImportError:
    sys.exit("Brak biblioteki Pillow. Zainstaluj: pip install pillow")

KATALOG = Path(__file__).resolve().parent.parent
WYJSCIE = KATALOG / "img" / "webp"
JAKOSC = 80

# Grafiki tymczasowe wyodrębnione z makiety klienta (docs/ nie trafia do repozytorium).
TYMCZASOWE = KATALOG / "docs" / "jajomaty" / "grafiki-z-makiety"

# (plik źródłowy, nazwa wyjściowa, szerokości)
GRAFIKI = [
    # --- TYMCZASOWE – do podmiany na finalne ---
    (TYMCZASOWE / "hero-kogut-autko-jajomat.webp", "hero-kogut-autko-jajomat", [900, 1600]),
    (TYMCZASOWE / "dostawa-autkiem.webp", "dostawa-autkiem", [640, 1280]),
    (TYMCZASOWE / "jajomat.webp", "jajomat", [640, 1280]),
    (TYMCZASOWE / "kogut-portret.webp", "kogut-portret", [184]),
    # --- istniejące grafiki strony ---
    (KATALOG / "img" / "poziomy.png", "poziomy", [768, 1536]),
    (KATALOG / "img" / "baner.png", "baner", [768, 1536]),
    (KATALOG / "img" / "rolnicy.png", "rolnicy", [640, 1280]),
    (KATALOG / "img" / "hqklasa0.png", "hqklasa0", [128, 400]),
    (KATALOG / "img" / "hqklasa1.png", "hqklasa1", [128, 400]),
    *[(KATALOG / "img" / f"5.{i}.png", f"5.{i}", [240]) for i in range(1, 5)],
    *[(KATALOG / "img" / f"6.{i}.png", f"6.{i}", [384]) for i in range(1, 5)],
]


def zapisz(zrodlo: Path, nazwa: str, szerokosci: list[int]) -> None:
    if not zrodlo.exists():
        print(f"  POMINIĘTO {nazwa}: brak pliku {zrodlo}")
        return
    with Image.open(zrodlo) as im:
        im.load()
        for w in szerokosci:
            w = min(w, im.width)
            h = round(im.height * w / im.width)
            kopia = im.resize((w, h), Image.LANCZOS)
            cel = WYJSCIE / f"{nazwa}-{w}.webp"
            kopia.save(cel, "WEBP", quality=JAKOSC, method=6)
            print(f"  {cel.relative_to(KATALOG)}  {w}×{h}  {cel.stat().st_size // 1024} KB")


def obraz_og() -> None:
    """1200×630 JPEG do udostępnień (Facebook, WhatsApp) – kadr grafiki jajomatu."""
    zrodlo = TYMCZASOWE / "jajomat.webp"
    if not zrodlo.exists():
        print("  POMINIĘTO obraz OG: brak grafiki jajomatu")
        return
    with Image.open(zrodlo) as im:
        im = im.convert("RGB")
        skala = 1200 / im.width
        im = im.resize((1200, round(im.height * skala)), Image.LANCZOS)
        gora = max(0, (im.height - 630) // 2)
        im = im.crop((0, gora, 1200, gora + 630))
        cel = KATALOG / "img" / "og-jajomaty.jpg"
        im.save(cel, "JPEG", quality=82, optimize=True, progressive=True)
        print(f"  {cel.relative_to(KATALOG)}  1200×630  {cel.stat().st_size // 1024} KB")


if __name__ == "__main__":
    WYJSCIE.mkdir(parents=True, exist_ok=True)
    for zrodlo, nazwa, szer in GRAFIKI:
        zapisz(zrodlo, nazwa, szer)
    obraz_og()
