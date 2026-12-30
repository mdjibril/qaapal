document.addEventListener('DOMContentLoaded', () => {
    // ----------------------------------------------------
    // 0. Auth Synchronicity — Toggle Login vs Dashboard
    // ----------------------------------------------------
    (async function syncAuthState() {
        try {
            const supabase = window.supabase?.createClient(
                'https://omsvxmtssqqrznvesdfe.supabase.co',
                'sb_publishable_Yf3med4tdrvF00APs6rFmQ_7jbwP_0I'
            );
            if (!supabase) return;

            const { data: { session } } = await supabase.auth.getSession();
            if (session) {
                document.querySelectorAll('[data-auth="signup"]').forEach(el => {
                    el.textContent = 'Go to Dashboard';
                    el.href = '/app/';
                });
                document.querySelectorAll('[data-auth="login"]').forEach(el => {
                    el.style.display = 'none';
                });
            }
        } catch (e) {
            // Network error or Supabase unreachable — leave signup buttons as default
            console.log('Auth sync skipped:', e.message);
        }
    })();

    // ----------------------------------------------------
    // 1. Pricing Toggle Logic
    // ----------------------------------------------------
    const billingToggle = document.getElementById('billing-toggle');
    const pricingCards = document.querySelectorAll('.pricing-card');

    const updatePricing = (isYearly) => {
        pricingCards.forEach(card => {
            const priceEl = card.querySelector('.price-value');
            const periodEl = card.querySelector('.price-period');
            const annualBillingEl = card.querySelector('.annual-billing-note');

            if (!priceEl) return;

            const monthlyPrice = parseFloat(card.getAttribute('data-price-monthly'));
            const yearlyPrice = parseFloat(card.getAttribute('data-price-yearly'));

            if (monthlyPrice === 0) {
                // Free plan remains free
                priceEl.textContent = '0';
                periodEl.textContent = '/forever';
                if (annualBillingEl) annualBillingEl.style.display = 'none';
            } else if (!isNaN(monthlyPrice)) {
                if (isYearly) {
                    priceEl.textContent = yearlyPrice;
                    periodEl.textContent = '/month';
                    if (annualBillingEl) {
                        const totalBilled = yearlyPrice * 12;
                        annualBillingEl.textContent = `Billed annually (₦${totalBilled.toLocaleString()}/yr)`;
                        annualBillingEl.style.display = 'block';
                    }
                } else {
                    priceEl.textContent = monthlyPrice;
                    periodEl.textContent = '/month';
                    if (annualBillingEl) annualBillingEl.style.display = 'none';
                }
            }
        });
    };

    if (billingToggle) {
        billingToggle.addEventListener('change', () => {
            updatePricing(billingToggle.checked);
        });
    }

    // ----------------------------------------------------
    // 2. Savings Calculator (time + money)
    // ----------------------------------------------------
    const reportsSlider = document.getElementById('reports-slider');
    const reportsValue = document.getElementById('reports-value');
    const traditionalCostEl = document.getElementById('cost-traditional');
    const byokCostEl = document.getElementById('cost-byok');
    const savingsEl = document.getElementById('savings-value');
    const packCostEl = document.getElementById('pack-cost');

    const calculateSavings = () => {
        if (!reportsSlider) return;
        const reportsCount = parseInt(reportsSlider.value, 10);
        reportsValue.textContent = reportsCount;

        // Manual drafting estimate: ~2 hours per report. NSQAssessment: ~3 minutes.
        const manualHours = reportsCount * 2;
        const nsqHours = reportsCount * 0.05;
        const savedHours = manualHours - nsqHours;

        // Credit pack pricing tiers (never expire, stack with weekly free reports).
        const PACKS = [
            { reports: 400, price: 10000 },
            { reports: 150, price: 5000 },
            { reports: 20, price: 1000 }
        ];

        // Minimum cost using whole packs to cover the report count.
        let creditPackCost = Infinity;
        for (let a = 0; a <= Math.ceil(reportsCount / 400) + 1; a++) {
            for (let b = 0; b <= Math.ceil(reportsCount / 150) + 1; b++) {
                const covered = a * 400 + b * 150;
                const remainder = Math.max(0, reportsCount - covered);
                const c = Math.ceil(remainder / 20);
                const cost = a * 10000 + b * 5000 + c * 1000;
                if (cost < creditPackCost) creditPackCost = cost;
            }
        }

        traditionalCostEl.textContent = `${manualHours} hrs`;
        byokCostEl.textContent = nsqHours < 1 ? '< 1 hr' : `≈ ${Math.round(nsqHours)} hrs`;
        savingsEl.textContent = `≈ ${Math.round(savedHours)} hrs`;
        if (packCostEl) packCostEl.textContent = `₦${creditPackCost.toLocaleString()}`;
    };

    if (reportsSlider) {
        reportsSlider.addEventListener('input', calculateSavings);
        // Run once on load to initialize values
        calculateSavings();
    }

    // ----------------------------------------------------
    // 3. FAQ Accordion Logic (Smooth Height Transitions)
    // ----------------------------------------------------
    const faqItems = document.querySelectorAll('.faq-item');

    faqItems.forEach(item => {
        const question = item.querySelector('.faq-question');
        const answer = item.querySelector('.faq-answer');

        if (question && answer) {
            question.addEventListener('click', () => {
                const isOpen = item.classList.contains('active');
                
                // Close all other items first (optional, creates single-open accordion)
                faqItems.forEach(otherItem => {
                    if (otherItem !== item) {
                        otherItem.classList.remove('active');
                        const otherAnswer = otherItem.querySelector('.faq-answer');
                        if (otherAnswer) otherAnswer.style.maxHeight = null;
                    }
                });

                // Toggle current item
                if (isOpen) {
                    item.classList.remove('active');
                    answer.style.maxHeight = null;
                } else {
                    item.classList.add('active');
                    answer.style.maxHeight = answer.scrollHeight + 'px';
                }
            });
        }
    });

    // ----------------------------------------------------
    // 4. Mobile Navigation Toggle
    // ----------------------------------------------------
    const hamburgerMenu = document.getElementById('hamburger-menu');
    const navLinks = document.getElementById('nav-links');
    const navOverlay = document.getElementById('nav-overlay');

    const closeMenu = () => {
        hamburgerMenu.classList.remove('active');
        navLinks.classList.remove('active');
        navOverlay.classList.remove('active');
        hamburgerMenu.setAttribute('aria-expanded', 'false');
        document.body.style.overflow = '';
        document.documentElement.style.overflow = '';
    };

    const openMenu = () => {
        hamburgerMenu.classList.add('active');
        navLinks.classList.add('active');
        navOverlay.classList.add('active');
        hamburgerMenu.setAttribute('aria-expanded', 'true');
        document.body.style.overflow = 'hidden';
        document.documentElement.style.overflow = 'hidden';
    };

    if (hamburgerMenu && navLinks && navOverlay) {
        hamburgerMenu.addEventListener('click', () => {
            const isActive = hamburgerMenu.classList.contains('active');
            isActive ? closeMenu() : openMenu();
        });

        // Close menu when overlay is clicked
        navOverlay.addEventListener('click', closeMenu);

        // Close menu when a nav link is clicked
        navLinks.querySelectorAll('a').forEach(link => {
            link.addEventListener('click', closeMenu);
        });
    }

    // ----------------------------------------------------
    // 5. Fixed Navbar Scroll Effect
    // ----------------------------------------------------
    const navbarWrapper = document.querySelector('.navbar-wrapper');
    if (navbarWrapper) {
        const handleScroll = () => {
            if (window.scrollY > 20) {
                navbarWrapper.classList.add('scrolled');
            } else {
                navbarWrapper.classList.remove('scrolled');
            }
        };
        window.addEventListener('scroll', handleScroll);
        // Run once on load to set initial state
        handleScroll();
    }

    // ----------------------------------------------------
    // 6. Testimonials Carousel (Endless 3D Rotate)
    // ----------------------------------------------------
    const track = document.getElementById('carouselTrack');
    if (track) {
        const slides = Array.from(track.children);
        let currentIndex = 0;
        let carouselInterval;

        function updateContainerHeight() {
            let maxHeight = 0;
            slides.forEach(slide => {
                slide.style.position = 'relative'; // temporarily relative to measure
                const h = slide.getBoundingClientRect().height;
                if (h > maxHeight) maxHeight = h;
                slide.style.position = 'absolute'; // revert
            });
            track.parentElement.style.height = `${maxHeight + 40}px`; // Add padding
        }

        function updateCarousel() {
            const total = slides.length;
            slides.forEach((slide, index) => {
                // Calculate relative position to active slide
                let rel = (index - (currentIndex % total));
                
                // Wrap around for seamless infinite rotation
                if (rel > Math.floor(total / 2)) rel -= total;
                if (rel < -Math.floor(total / 2)) rel += total;
                
                if (rel === 0) {
                    // Active slide in the middle
                    slide.style.transform = `translateX(0) scale(1)`;
                    slide.style.opacity = '1';
                    slide.style.zIndex = '5';
                    slide.style.pointerEvents = 'auto';
                } else if (Math.abs(rel) === 1) {
                    // Immediate siblings
                    const sign = Math.sign(rel);
                    slide.style.transform = `translateX(${sign * 70}%) scale(0.85)`;
                    slide.style.opacity = '0.4';
                    slide.style.zIndex = '4';
                    slide.style.pointerEvents = 'auto';
                } else {
                    // Outer siblings (wrap behind)
                    const sign = Math.sign(rel);
                    slide.style.transform = `translateX(${sign * 110}%) scale(0.65)`;
                    slide.style.opacity = '0.1';
                    slide.style.zIndex = '3';
                    slide.style.pointerEvents = 'none';
                }
            });
        }

        function nextSlide() {
            currentIndex++;
            updateCarousel();
        }

        function startCarousel() {
            carouselInterval = setInterval(nextSlide, 4500); // Wait 4.5s
        }

        function stopCarousel() {
            clearInterval(carouselInterval);
        }

        slides.forEach((slide, index) => {
            slide.addEventListener('click', () => {
                const total = slides.length;
                let rel = (index - (currentIndex % total));
                if (rel > Math.floor(total / 2)) rel -= total;
                if (rel < -Math.floor(total / 2)) rel += total;
                
                if (rel !== 0) {
                    currentIndex += rel;
                    updateCarousel();
                    stopCarousel();
                    startCarousel();
                }
            });
        });

        window.addEventListener('resize', () => {
            updateContainerHeight();
            updateCarousel();
        });
        
        setTimeout(() => {
            updateContainerHeight();
            updateCarousel();
            startCarousel();
        }, 150);
    }

    // ----------------------------------------------------
    // 7. PWA Install Prompt
    // ----------------------------------------------------
    const installBanner = document.getElementById('pwa-install-banner');
    const installBtn = document.getElementById('pwa-install-btn');
    const installDismiss = document.getElementById('pwa-install-dismiss');
    const installHint = document.getElementById('pwa-install-hint');

    let deferredPrompt = null;
    const isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent);
    const isStandalone = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone === true;

    // iOS Safari never fires beforeinstallprompt — show a manual hint instead.
    if (isIOS && !isStandalone && installBanner) {
        installBanner.hidden = false;
        if (installHint) installHint.textContent = 'Tap the Share button, then "Add to Home Screen".';
    }

    window.addEventListener('beforeinstallprompt', (event) => {
        event.preventDefault();
        deferredPrompt = event;
        if (!isStandalone && installBanner) installBanner.hidden = false;
    });

    window.addEventListener('appinstalled', () => {
        deferredPrompt = null;
        if (installBanner) installBanner.hidden = true;
    });

    if (installBtn) {
        installBtn.addEventListener('click', async () => {
            if (deferredPrompt) {
                deferredPrompt.prompt();
                await deferredPrompt.userChoice;
                deferredPrompt = null;
                if (installBanner) installBanner.hidden = true;
            }
        });
    }

    if (installDismiss) {
        installDismiss.addEventListener('click', () => {
            if (installBanner) installBanner.hidden = true;
        });
    }
});
