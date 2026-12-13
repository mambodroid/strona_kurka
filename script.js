/**
 * Pan Kurka - Skrypt obsługujący interakcje na stronie
 */

// --- 0. KONFIGURACJA: plakietka „Wkrótce” i placeholdery (assets/js/konfiguracja.js) ---
(function zastosujKonfiguracje() {
    const konfig = window.PK_KONFIG;
    if (!konfig) return;
    if (konfig.POKAZ_PLAKIETKE_WKROTCE === false) {
        document.documentElement.classList.add('pk-bez-wkrotce');
    }
    const podmien = () => {
        const ph = konfig.PLACEHOLDERY || {};
        document.querySelectorAll('[data-ph]').forEach(el => {
            const wartosc = ph[el.dataset.ph];
            if (typeof wartosc === 'string' && wartosc.trim() !== '') {
                el.textContent = wartosc;
                el.classList.remove('ph');
            }
        });
    };
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', podmien);
    } else {
        podmien();
    }
})();

document.addEventListener('DOMContentLoaded', () => {
    // --- 1. OBSŁUGA MENU MOBILNEGO ---
    const mobileMenuBtn = document.getElementById('mobile-menu-btn');
    const mobileMenu = document.getElementById('mobile-menu');
    const navbar = document.getElementById('navbar');

    const ustawIkoneMenu = (otwarte) => {
        mobileMenuBtn.innerHTML = otwarte
            ? '<i data-lucide="x" class="w-6 h-6"></i>'
            : '<i data-lucide="menu" class="w-6 h-6"></i>';
        mobileMenuBtn.setAttribute('aria-expanded', String(otwarte));
        mobileMenuBtn.setAttribute('aria-label', otwarte ? 'Zamknij menu' : 'Otwórz menu');
        // Odświeżenie ikon Lucide po zmianie HTML przycisku
        if (window.lucide) window.lucide.createIcons();
    };

    if (mobileMenuBtn && mobileMenu) {
        mobileMenuBtn.addEventListener('click', () => {
            const otwarte = mobileMenu.classList.toggle('hidden') === false;
            ustawIkoneMenu(otwarte);
        });

        // Zamykanie menu po kliknięciu w dowolny link (płynne przejście do sekcji)
        mobileMenu.querySelectorAll('a').forEach(link => {
            link.addEventListener('click', () => {
                mobileMenu.classList.add('hidden');
                ustawIkoneMenu(false);
            });
        });
    }

    // --- 2. DYNAMIKA NAWIGACJI PODCZAS SCROLLOWANIA ---
    if (navbar) {
        window.addEventListener('scroll', () => {
            if (window.scrollY > 50) {
                // Styl po przewinięciu: dodajemy cień i pełne tło
                navbar.classList.add('shadow-lg', 'bg-white/100');
                navbar.classList.remove('bg-cream/95', 'backdrop-blur-sm');
            } else {
                // Styl początkowy: lekka przezroczystość
                navbar.classList.remove('shadow-lg', 'bg-white/100');
                navbar.classList.add('bg-cream/95', 'backdrop-blur-sm');
            }
        }, { passive: true });
    }

    // --- 3. PŁYNNE PRZEWIJANIE (SMOOTH SCROLL) ---
    // Obsługuje wszystkie linki zaczynające się od #
    const bezAnimacji = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function (e) {
            const targetId = this.getAttribute('href');

            // Ignoruj puste linki #
            if (targetId === '#') return;

            const targetElement = document.querySelector(targetId);
            if (targetElement) {
                e.preventDefault();

                // Obliczanie pozycji z uwzględnieniem wysokości fixed navbaru (80px)
                const offset = 80;
                const elementPosition = targetElement.getBoundingClientRect().top;
                const offsetPosition = elementPosition + window.pageYOffset - offset;

                window.scrollTo({
                    top: offsetPosition,
                    behavior: bezAnimacji ? 'auto' : 'smooth'
                });
                history.replaceState(null, '', targetId);
            }
        });
    });

    // --- 4. INICJALIZACJA IKON ---
    if (window.lucide) {
        window.lucide.createIcons();
    }
});
