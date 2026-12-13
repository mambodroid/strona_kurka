/**
 * Pan Kurka – JEDNO MIEJSCE na dane do uzupełnienia przed startem jajomatów.
 *
 * PLACEHOLDERY: dopóki wartość to null, na stronie widać wyróżniony tekst
 * w nawiasach, np. „[Cena do uzupełnienia]”. Wpisz tekst (np. '12,00 zł / 10 szt.'),
 * a skrypt podmieni go we wszystkich miejscach i zdejmie wyróżnienie.
 * Miejsca w HTML: elementy z atrybutem data-ph="<klucz>".
 */
window.PK_KONFIG = {
    PLACEHOLDERY: {
        // obecnie brak placeholderów na stronie; przykład: data_startu: 'w marcu 2027'
    },

    /** false = ukryj plakietki „Wkrótce” przy pozycji „Jajomaty” w menu (po starcie). */
    POKAZ_PLAKIETKE_WKROTCE: true,

    /** Lista lokalizacji na /jajomaty.html */
    JAJOMATY: {
        PLIK_DANYCH: 'data/jajomaty.json',
        TELEFON: '661 94 94 98',
        TELEFON_HREF: 'tel:+48661949498',
        // Po ilu godzinach od ostatniej aktualizacji status jajek uznajemy za nieaktualny
        // i pokazujemy „Brak danych”. TODO: do potwierdzenia z Panem Kurką.
        PROG_NIEAKTUALNOSCI_H: {
            databox: 6,   // automatyczny odczyt (Data Box) – TODO: do potwierdzenia
            reczne: 24    // ręczne wpisy w arkuszu         – TODO: do potwierdzenia
            // 'nieustalone' (do potwierdzenia) => zawsze „Brak danych”
        }
    }
};
