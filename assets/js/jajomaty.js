/**
 * Pan Kurka – lista lokalizacji jajomatów (/jajomaty.html)
 *
 * Dane: data/jajomaty.json (generowany z arkusza XLSX: tools/xlsx-do-json.py).
 * - Lokalizacje przykładowe (przyklad: true, ID „PRZ-…”) NIE są pokazywane publicznie.
 *   Widać je tylko w podglądzie lokalnym: jajomaty.html?podglad=1 (localhost / 127.0.0.1).
 * - Gdy nie ma żadnej prawdziwej lokalizacji – komunikat „Pierwsze lokalizacje ogłosimy wkrótce”.
 * - Status jajek tylko przy punkcie „czynny 24/7”; nieaktualny => „Brak danych” + telefon.
 */
(function () {
    'use strict';

    const KONFIG = (window.PK_KONFIG && window.PK_KONFIG.JAJOMATY) || {};
    const PLIK_DANYCH = KONFIG.PLIK_DANYCH || 'data/jajomaty.json';
    const TELEFON = KONFIG.TELEFON || '661 94 94 98';
    const TELEFON_HREF = KONFIG.TELEFON_HREF || 'tel:+48661949498';
    const PROGI_H = KONFIG.PROG_NIEAKTUALNOSCI_H || { databox: 6, reczne: 24 };

    const STATUS_PUNKTU = {
        czynny_24_7: 'Czynny 24/7',
        wkrotce: 'Wkrótce',
        czasowo_niedostepny: 'Czasowo niedostępny'
    };
    // tekst + kształt ikony (nie tylko kolor)
    const STATUS_JAJEK = {
        dostepne: { tekst: 'Dostępne', ikona: '✓' },
        koncza_sie: { tekst: 'Kończą się', ikona: '!' },
        brak_chwilowo: { tekst: 'Brak chwilowo', ikona: '✕' },
        brak_danych: { tekst: 'Brak danych', ikona: '?' }
    };

    /**
     * Jedyne miejsce, z którego strona bierze dane o jajomatach.
     * Dziś: statyczny plik JSON. Później można tu dołożyć np. odczyt stanów z Data Box
     * (zwracając ten sam format: { lokalizacje: [...] }).
     */
    async function pobierzLokalizacje() {
        const odp = await fetch(PLIK_DANYCH, { cache: 'no-cache' });
        if (!odp.ok) throw new Error('HTTP ' + odp.status);
        const dane = await odp.json();
        return Array.isArray(dane.lokalizacje) ? dane.lokalizacje : [];
    }

    function czyPodglad() {
        const host = window.location.hostname;
        const lokalnie = host === 'localhost' || host === '127.0.0.1' || host === '[::1]' || host === '';
        return lokalnie && new URLSearchParams(window.location.search).get('podglad') === '1';
    }

    // ---------- pomocnicze ----------
    function el(tag, atrybuty, ...dzieci) {
        const e = document.createElement(tag);
        for (const [k, v] of Object.entries(atrybuty || {})) {
            if (v === null || v === undefined || v === false) continue;
            if (k === 'class') e.className = v;
            else e.setAttribute(k, v === true ? '' : v);
        }
        for (const d of dzieci.flat()) {
            if (d === null || d === undefined || d === false) continue;
            e.append(d instanceof Node ? d : document.createTextNode(String(d)));
        }
        return e;
    }

    function dwieCyfry(n) { return String(n).padStart(2, '0'); }

    function formatujCzas(data, teraz) {
        const godz = dwieCyfry(data.getHours()) + ':' + dwieCyfry(data.getMinutes());
        const dzisiaj = new Date(teraz.getFullYear(), teraz.getMonth(), teraz.getDate());
        const dzien = new Date(data.getFullYear(), data.getMonth(), data.getDate());
        const roznica = Math.round((dzisiaj - dzien) / 86400000);
        if (roznica === 0) return 'dziś, ' + godz;
        if (roznica === 1) return 'wczoraj, ' + godz;
        return data.getDate() + '.' + dwieCyfry(data.getMonth() + 1) + '.' + data.getFullYear() + ', ' + godz;
    }

    /** Status do pokazania + czy dane są aktualne. */
    function ustalStatusJajek(lok, teraz) {
        const data = lok.aktualizacja ? new Date(lok.aktualizacja) : null;
        const poprawnaData = data && !isNaN(data.getTime());
        let status = STATUS_JAJEK[lok.status_jajek] ? lok.status_jajek : 'brak_danych';
        const progH = PROGI_H[lok.zrodlo];
        if (!poprawnaData || typeof progH !== 'number') {
            status = 'brak_danych';             // brak godziny lub źródło „do potwierdzenia”
        } else if ((teraz - data) / 3600000 > progH) {
            status = 'brak_danych';             // dane nieaktualne – nie pokazujemy ostatniego stanu
        }
        return { status, data: poprawnaData ? data : null };
    }

    function adresNawigacji(lok) {
        // Ten sam adres co formuła „Link Nawiguj” w arkuszu: „ulica numer, kod miejscowość”.
        const adres = `${lok.ulica} ${lok.numer}, ${lok.kod} ${lok.miejscowosc}`;
        return 'https://www.google.com/maps/dir/?api=1&destination=' + encodeURIComponent(adres);
    }

    function ikonaJajomatu() {
        const ns = 'http://www.w3.org/2000/svg';
        const svg = document.createElementNS(ns, 'svg');
        svg.setAttribute('viewBox', '0 0 48 48');
        svg.setAttribute('fill', 'none');
        svg.setAttribute('aria-hidden', 'true');
        svg.innerHTML = '<rect x="10" y="4" width="28" height="40" rx="4" stroke="#FBC02D" stroke-width="3"/>' +
            '<path d="M24 13c-3.4 0-5.6 4.6-5.6 8a5.6 5.6 0 0 0 11.2 0c0-3.4-2.2-8-5.6-8Z" fill="#fffdf6"/>' +
            '<rect x="17" y="31" width="14" height="4" rx="2" fill="#FBC02D"/>';
        return svg;
    }

    function znacznikStatusu(klucz, prefiks) {
        const s = STATUS_JAJEK[klucz];
        return el('span', { class: 'pk-avail ' + klucz },
            el('span', { class: 'pk-avail-ikona', 'aria-hidden': 'true' }, s.ikona),
            (prefiks || '') + s.tekst);
    }

    // ---------- karta lokalizacji ----------
    function kartaLokalizacji(lok, teraz) {
        const ulicaNumer = `${lok.ulica} ${lok.numer}`;
        const klasy = ['pk-lok'];
        if (lok.przyklad) klasy.push('pk-lok-przyklad');
        if (lok.status_punktu === 'czasowo_niedostepny') klasy.push('pk-lok-niedostepny');

        const gora = el('div', { class: 'pk-lok-gora' },
            el('h3', null, lok.nazwa),
            lok.przyklad ? el('span', { class: 'pk-tag pk-tag-przyklad' }, 'Przykład') : null,
            el('span', { class: 'pk-status-punktu ' + lok.status_punktu },
                STATUS_PUNKTU[lok.status_punktu] || 'Wkrótce'));

        let dostepnosc = null;
        if (lok.status_punktu === 'czynny_24_7') {
            const { status, data } = ustalStatusJajek(lok, teraz);
            dostepnosc = el('p', { class: 'pk-dostepnosc' },
                znacznikStatusu(status, 'Jajka: '),
                el('span', { class: 'pk-avail-czas' },
                    data ? 'aktualizacja: ' + formatujCzas(data, teraz) : 'brak godziny aktualizacji'),
                status === 'brak_danych'
                    ? el('a', { class: 'pk-avail-tel', href: TELEFON_HREF }, 'Zadzwoń: ' + TELEFON)
                    : null);
        }

        const foto = lok.zdjecie
            ? el('img', {
                class: 'pk-lok-foto', src: 'img/jajomaty/' + encodeURIComponent(lok.zdjecie),
                alt: `Jajomat Pan Kurka – ${lok.nazwa}, ${ulicaNumer}`,
                loading: 'lazy', width: '96', height: '96'
            })
            : null;
        if (foto) foto.addEventListener('error', () => foto.remove());

        return el('article', { class: klasy.join(' '), 'data-id': lok.id },
            foto || el('div', { class: 'pk-lok-ikona' }, ikonaJajomatu()),
            el('div', { class: 'pk-lok-glowna' },
                gora,
                el('p', { class: 'pk-lok-adres' }, ulicaNumer, el('br'), `${lok.kod} ${lok.miejscowosc}`),
                lok.punkt_orientacyjny
                    ? el('p', { class: 'pk-lok-punkt' }, 'Punkt orientacyjny: ' + lok.punkt_orientacyjny)
                    : null,
                dostepnosc),
            el('div', { class: 'pk-lok-boczna' },
                el('a', {
                    class: 'pk-btn-nawiguj', href: adresNawigacji(lok), target: '_blank', rel: 'noopener',
                    'aria-label': `Nawiguj do: ${lok.nazwa}, ${ulicaNumer}, ${lok.kod} ${lok.miejscowosc} (otwiera Mapy Google w nowej karcie)`
                }, 'Nawiguj ', el('span', { class: 'pk-strzalka', 'aria-hidden': 'true' }, '➜'))));
    }

    // ---------- render ----------
    function pokaz(lokalizacje, podglad) {
        const lista = document.getElementById('pk-lok-lista');
        const pusto = document.getElementById('pk-lok-pusto');
        const legenda = document.getElementById('pk-lok-legenda');
        const info = document.getElementById('pk-lok-podglad-info');
        if (!lista || !pusto) return;

        const widoczne = lokalizacje.filter(l => podglad || !l.przyklad);
        if (info) info.hidden = !(podglad && widoczne.some(l => l.przyklad));

        if (widoczne.length === 0) {
            lista.hidden = true;
            lista.replaceChildren();
            pusto.hidden = false;
            if (legenda) legenda.hidden = true;
            return;
        }

        const teraz = new Date();
        lista.replaceChildren(...widoczne.map(l => kartaLokalizacji(l, teraz)));
        lista.hidden = false;
        pusto.hidden = true;
        if (legenda) legenda.hidden = !(podglad || widoczne.some(l => l.status_punktu === 'czynny_24_7'));
    }

    async function start() {
        const podglad = czyPodglad();
        try {
            pokaz(await pobierzLokalizacje(), podglad);
        } catch (e) {
            // Bez danych zostaje domyślny komunikat „Pierwsze lokalizacje ogłosimy wkrótce”.
            console.warn('Jajomaty: nie udało się wczytać ' + PLIK_DANYCH, e);
        }
    }

    // Na potrzeby testów i przyszłej rozbudowy.
    window.PK_JAJOMATY = { pobierzLokalizacje, ustalStatusJajek, adresNawigacji, pokaz };

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
    else start();
})();
