#!/usr/bin/env python3
"""
Zamienia arkusz „Lokalizacje” z szablonu danych jajomatów (XLSX) na plik
data/jajomaty.json, z którego korzysta podstrona /jajomaty.html.

Użycie (z katalogu głównego strony):
    python tools/xlsx-do-json.py ŚCIEŻKA/DO/szablon-danych-jajomaty.xlsx
    python tools/xlsx-do-json.py plik.xlsx --wyjscie data/jajomaty.json

Gdy w arkuszu są błędy, skrypt je wypisuje (z numerami wierszy) i NIE zapisuje
pliku JSON – strona dalej pokazuje poprzednie dane.
Wymaga: pip install openpyxl
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, date, time
from pathlib import Path

try:
    from openpyxl import load_workbook
except ImportError:
    sys.exit("Brak biblioteki openpyxl. Zainstaluj: pip install openpyxl")

KATALOG = Path(__file__).resolve().parent.parent
ARKUSZ = "Lokalizacje"
WIERSZ_NAGLOWKOW = 4
PIERWSZY_WIERSZ_DANYCH = 5
KATALOG_ZDJEC = KATALOG / "img" / "jajomaty"

PREFIKS_PRZYKLADU = "PRZYKŁAD — do podmiany: "

STATUS_PUNKTU = {
    "wkrótce": "wkrotce",
    "czynny 24/7": "czynny_24_7",
    "czasowo niedostępny": "czasowo_niedostepny",
}
STATUS_JAJEK = {
    "dostępne": "dostepne",
    "kończą się": "koncza_sie",
    "brak chwilowo": "brak_chwilowo",
    "brak danych": "brak_danych",
}
ZRODLO = {
    "data box": "databox",
    "ręczne uzupełnienie": "reczne",
    "do potwierdzenia": "nieustalone",
}
KOD_RE = re.compile(r"^\d{2}-\d{3}$")

# Kolumna arkusza -> (pole JSON, nazwa kolumny do komunikatów). H (link) pomijamy.
KOLUMNY = {
    "A": ("id", "ID"),
    "B": ("nazwa", "Nazwa miejsca"),
    "C": ("ulica", "Ulica"),
    "D": ("numer", "Numer"),
    "E": ("kod", "Kod pocztowy"),
    "F": ("miejscowosc", "Miejscowość"),
    "G": ("punkt_orientacyjny", "Punkt orientacyjny"),
    "I": ("status_punktu", "Status punktu"),
    "J": ("status_jajek", "Status dostępności jajek"),
    "K": ("aktualizacja", "Ostatnia aktualizacja statusu"),
    "L": ("zrodlo", "Źródło danych o stanach"),
    "M": ("zdjecie", "Zdjęcie punktu"),
    "N": ("uwagi", "Uwagi"),  # czytane, ale NIE trafia do JSON (plik jest publiczny)
}


def tekst(wartosc) -> str:
    if wartosc is None:
        return ""
    if isinstance(wartosc, float) and wartosc.is_integer():
        wartosc = int(wartosc)
    return str(wartosc).strip()


def na_iso(wartosc) -> str | None:
    """Data/godzina z arkusza -> 'RRRR-MM-DDTGG:MM:SS' (czas lokalny, bez strefy)."""
    if wartosc is None or wartosc == "":
        return None
    if isinstance(wartosc, datetime):
        return wartosc.replace(microsecond=0).isoformat()
    if isinstance(wartosc, date):
        return datetime.combine(wartosc, time()).isoformat()
    s = tekst(wartosc)
    for wzor in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S",
                 "%Y-%m-%dT%H:%M", "%d.%m.%Y %H:%M", "%d.%m.%Y %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, wzor).isoformat()
        except ValueError:
            pass
    raise ValueError(s)


def konwertuj(sciezka: Path, wyjscie: Path) -> int:
    try:
        wb = load_workbook(sciezka, data_only=False)
    except Exception as e:  # noqa: BLE001
        print(f"BŁĄD: nie można otworzyć pliku {sciezka}: {e}")
        return 2
    if ARKUSZ not in wb.sheetnames:
        print(f"BŁĄD: w pliku nie ma arkusza „{ARKUSZ}”.")
        return 2
    ws = wb[ARKUSZ]

    naglowek_id = tekst(ws[f"A{WIERSZ_NAGLOWKOW}"].value)
    if naglowek_id != "ID":
        print(f"BŁĄD: w wierszu {WIERSZ_NAGLOWKOW} (kolumna A) spodziewano się nagłówka „ID”, "
              f"jest „{naglowek_id}”. Czy to właściwy szablon?")
        return 2

    bledy: list[str] = []
    ostrzezenia: list[str] = []
    lokalizacje = []
    widziane_id: dict[str, int] = {}

    for nr in range(PIERWSZY_WIERSZ_DANYCH, ws.max_row + 1):
        surowe = {kol: ws[f"{kol}{nr}"].value for kol in KOLUMNY}
        # Pusty wiersz = brak danych w kolumnach innych niż formuła H.
        if all(tekst(v) == "" for v in surowe.values()):
            continue

        w = {pole: tekst(surowe[kol]) for kol, (pole, _) in KOLUMNY.items()}
        przyklad = w["id"].upper().startswith("PRZ-") or w["nazwa"].upper().startswith("PRZYKŁAD")

        def blad(tresc: str) -> None:
            bledy.append(f"Wiersz {nr}: {tresc}")

        if not w["id"]:
            blad("brak ID (kolumna A).")
        elif w["id"] in widziane_id:
            blad(f"zduplikowane ID „{w['id']}” (już w wierszu {widziane_id[w['id']]}).")
        else:
            widziane_id[w["id"]] = nr

        if not w["nazwa"]:
            blad("brak nazwy miejsca (kolumna B).")

        for kol in ("C", "D", "E", "F"):
            pole, opis = KOLUMNY[kol]
            if not w[pole]:
                blad(f"brak pola „{opis}” (kolumna {kol}) – adres musi być pełny.")

        if w["kod"] and not KOD_RE.match(w["kod"]):
            blad(f"zły format kodu pocztowego „{w['kod']}” (kolumna E) – wymagany format 00-000.")

        def z_listy(kol: str, slownik: dict[str, str], wymagane: bool) -> str | None:
            pole, opis = KOLUMNY[kol]
            if not w[pole]:
                if wymagane:
                    blad(f"brak wartości „{opis}” (kolumna {kol}).")
                return None
            klucz = slownik.get(w[pole].lower())
            if klucz is None:
                dozwolone = ", ".join(f"„{k}”" for k in slownik)
                blad(f"wartość „{w[pole]}” w kolumnie {kol} ({opis}) spoza listy: {dozwolone}.")
            return klucz

        status_punktu = z_listy("I", STATUS_PUNKTU, wymagane=True)
        status_jajek = z_listy("J", STATUS_JAJEK, wymagane=False) or "brak_danych"
        zrodlo = z_listy("L", ZRODLO, wymagane=False) or "nieustalone"

        try:
            aktualizacja = na_iso(surowe["K"])
        except ValueError as e:
            blad(f"nieczytelna data aktualizacji „{e}” (kolumna K) – użyj formatu RRRR-MM-DD GG:MM.")
            aktualizacja = None

        zdjecie = w["zdjecie"] or None
        if zdjecie:
            if "/" in zdjecie or "\\" in zdjecie:
                blad(f"w kolumnie M wpisz samą nazwę pliku (bez folderów), jest „{zdjecie}”.")
                zdjecie = None
            elif not (KATALOG_ZDJEC / zdjecie).is_file():
                tresc = f"brak pliku zdjęcia „{zdjecie}” w folderze img/jajomaty/."
                if przyklad:
                    ostrzezenia.append(f"Wiersz {nr}: {tresc} (lokalizacja przykładowa – zdjęcie pominięte)")
                else:
                    blad(tresc)
                zdjecie = None

        if status_punktu == "czynny_24_7" and status_jajek != "brak_danych" and not aktualizacja:
            ostrzezenia.append(f"Wiersz {nr}: brak godziny aktualizacji (kolumna K) – "
                               f"strona pokaże „Brak danych”.")

        nazwa = w["nazwa"]
        if nazwa.startswith(PREFIKS_PRZYKLADU):
            nazwa = nazwa[len(PREFIKS_PRZYKLADU):]
        elif nazwa.upper().startswith("PRZYKŁAD"):
            nazwa = re.sub(r"^PRZYKŁAD\s*[—–-]?\s*(do podmiany:)?\s*", "", nazwa, flags=re.I)
        nazwa = nazwa[:1].upper() + nazwa[1:]

        lokalizacje.append({
            "id": w["id"],
            "nazwa": nazwa,
            "ulica": w["ulica"],
            "numer": w["numer"],
            "kod": w["kod"],
            "miejscowosc": w["miejscowosc"],
            "punkt_orientacyjny": w["punkt_orientacyjny"] or None,
            "status_punktu": status_punktu,
            "status_jajek": status_jajek,
            "aktualizacja": aktualizacja,
            "zrodlo": zrodlo,
            "zdjecie": zdjecie,
            "przyklad": przyklad,
        })

    for o in ostrzezenia:
        print(f"UWAGA  {o}")
    if bledy:
        print()
        for b in bledy:
            print(f"BŁĄD   {b}")
        print(f"\nZnaleziono błędów: {len(bledy)}. Plik {wyjscie} NIE został zmieniony – popraw arkusz i uruchom ponownie.")
        return 1

    dane = {
        "wygenerowano": datetime.now().replace(microsecond=0).isoformat(),
        "zrodlo": sciezka.name,
        "lokalizacje": lokalizacje,
    }
    wyjscie.parent.mkdir(parents=True, exist_ok=True)
    wyjscie.write_text(json.dumps(dane, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    prawdziwe = sum(1 for l in lokalizacje if not l["przyklad"])
    print(f"\nOK: zapisano {wyjscie} – lokalizacji: {len(lokalizacje)} "
          f"(prawdziwych: {prawdziwe}, przykładowych: {len(lokalizacje) - prawdziwe}).")
    if prawdziwe == 0:
        print("Na stronie publicznej będzie widoczny komunikat „Pierwsze lokalizacje ogłosimy wkrótce”. "
              "Przykłady zobaczysz w podglądzie: jajomaty.html?podglad=1")
    return 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Arkusz Lokalizacje (XLSX) -> data/jajomaty.json")
    p.add_argument("xlsx", type=Path, help="ścieżka do pliku XLSX z danymi jajomatów")
    p.add_argument("--wyjscie", type=Path, default=KATALOG / "data" / "jajomaty.json",
                   help="plik wynikowy (domyślnie data/jajomaty.json)")
    a = p.parse_args()
    if not a.xlsx.is_file():
        print(f"BŁĄD: nie znaleziono pliku {a.xlsx}")
        return 2
    return konwertuj(a.xlsx, a.wyjscie)


if __name__ == "__main__":
    sys.exit(main())
