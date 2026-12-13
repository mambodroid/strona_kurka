/* Wspólna konfiguracja Tailwind (CDN) dla wszystkich podstron Pan Kurka.
   Ładować zaraz po <script src="https://cdn.tailwindcss.com"></script>. */
tailwind.config = {
    theme: {
        extend: {
            colors: {
                cream: '#FDFBF7',
                'cream-dark': '#F4EFE6',
                forest: '#1B5E20',        /* świeża, głęboka zieleń */
                'forest-light': '#2E7D32',
                'forest-deep': '#0d3b13', /* tło hero / pasy */
                terracotta: '#E01616',    /* wyrazista czerwień */
                'terracotta-light': '#FF1F1F',
                wood: '#A0522D',          /* ciepły brąz */
                parchment: '#F5F1E8',
                sun: '#FBC02D'            /* żółty dopełniający */
            },
            fontFamily: {
                serif: ['Playfair Display', 'serif'],
                sans: ['Source Sans Pro', 'sans-serif'],
            }
        }
    }
};
