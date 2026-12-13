# Narzędzia strony Pan Kurka

## Jak dodać albo zmienić jajomat (instrukcja dla osoby nietechnicznej)

Lista jajomatów na stronie **/jajomaty.html** powstaje z arkusza Excel
`szablon-danych-jajomaty.xlsx` (arkusz **Lokalizacje**). Strona nie czyta Excela
bezpośrednio, tylko plik `data/jajomaty.json`, który robi się z arkusza jednym poleceniem.

### 1. Uzupełnij arkusz
W arkuszu **Lokalizacje** każdy jajomat to jeden wiersz (od wiersza 5):

| Kolumna | Co wpisać | Uwagi |
|---|---|---|
| A – ID | np. `WAW-001` | stały, niepowtarzalny. **Nie zaczynaj od `PRZ-`** – takie wiersze to przykłady i strona ich nie pokaże |
| B – Nazwa miejsca | np. `Jajomat przy sklepie Groszek` | **bez** słowa „PRZYKŁAD” na początku |
| C–F – Ulica, Numer, Kod, Miejscowość | `ul. Długa`, `12A`, `00-950`, `Warszawa` | wszystkie wymagane, kod w formacie `00-000` |
| G – Punkt orientacyjny | np. `przy parkingu, od strony wejścia` | opcjonalnie |
| H – Link Nawiguj | **nie ruszaj** (formuła) | strona buduje link sama z adresu |
| I – Status punktu | `wkrótce` / `czynny 24/7` / `czasowo niedostępny` | z listy |
| J – Status jajek | `Dostępne` / `Kończą się` / `Brak chwilowo` / `Brak danych` | pokazywany **tylko** przy „czynny 24/7” |
| K – Ostatnia aktualizacja | np. `2027-03-01 07:30` | bez godziny strona pokaże „Brak danych” |
| L – Źródło danych | `Data Box` / `ręczne uzupełnienie` / `do potwierdzenia` | przy „do potwierdzenia” zawsze „Brak danych” |
| M – Zdjęcie punktu | sama nazwa pliku, np. `waw-001.jpg` | opcjonalnie, plik wgraj do `img/jajomaty/` |
| N – Uwagi | notatki wewnętrzne | **nie trafiają** na stronę |

Wiersze przykładowe `PRZ-001…003` możesz zostawić albo usunąć: na stronie publicznej
i tak się nie pojawią. Dopóki nie ma żadnego prawdziwego jajomatu, strona pokazuje
komunikat „Pierwsze lokalizacje ogłosimy wkrótce na tej stronie” i numer telefonu.

### 2. Wygeneruj plik dla strony
W folderze strony uruchom (raz trzeba zainstalować: `pip install openpyxl`):

```
python tools/xlsx-do-json.py ŚCIEŻKA/DO/szablon-danych-jajomaty.xlsx
```

- **OK** – skrypt napisze, ile lokalizacji zapisał w `data/jajomaty.json`.
- **BŁĄD** – skrypt wypisze, w którym wierszu i kolumnie jest problem (np. zły kod
  pocztowy, brak numeru, powtórzone ID, wartość spoza listy, brak pliku zdjęcia).
  Plik JSON **nie zostanie zmieniony**. Popraw arkusz i uruchom ponownie.
- **UWAGA** – informacja, ale plik się zapisał (np. brak zdjęcia w wierszu przykładowym).

### 3. Wgraj na serwer
Wgraj `data/jajomaty.json` oraz nowe zdjęcia z `img/jajomaty/`. Nic więcej nie trzeba zmieniać.

### Podgląd przed publikacją
Na komputerze z lokalnym serwerem (np. `python -m http.server 8000` w folderze strony)
otwórz `http://localhost:8000/jajomaty.html?podglad=1` – zobaczysz także karty przykładowe
(z plakietką „Przykład”). Na pankurka.pl ten parametr nic nie odsłania.

---

## Placeholdery, plakietka „Wkrótce”, progi

Wszystko w jednym pliku: **`assets/js/konfiguracja.js`**
- `PLACEHOLDERY` – obecnie puste (na stronie nie ma już tekstów „[… do uzupełnienia]”); ceny (X zł / Y zł) i płatności (Karta / BLIK) są wpisane wprost w `jajomaty.html` i `index.html`,
- `POKAZ_PLAKIETKE_WKROTCE` – `false` ukrywa plakietkę przy „Jajomaty” w menu,
- `JAJOMATY.PROG_NIEAKTUALNOSCI_H` – po ilu godzinach status jajek uznajemy za nieaktualny.

Menu jest powtórzone w czterech plikach: `index.html`, `jajomaty.html`, `regulamin.html`
i `polityka_prywatnosci.html`. Zmiany menu trzeba wprowadzić we wszystkich.

## Pozostałe skrypty

| Skrypt | Do czego |
|---|---|
| `tools/xlsx-do-json.py` | arkusz Lokalizacje → `data/jajomaty.json` (z walidacją) |
| `tools/obrazy-webp.py` | lekkie wersje WebP grafik (`img/webp/`) i obraz Open Graph; uruchom po podmianie grafik tymczasowych na finalne (`pip install pillow`) |
| `tools/testy/testy_akceptacyjne.py` | testy akceptacyjne w przeglądarce + zrzuty ekranu (`pip install playwright openpyxl`, `python -m playwright install chromium`, do walidacji HTML potrzebny Node.js) |
