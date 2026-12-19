/* TechJobsData UI behaviour. No framework: progressive enhancement only. */
(function () {
  'use strict';
  var root = document.documentElement;
  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- Theme toggle (dark default; choice remembered) ---------- */
  function setTheme(mode) {
    root.classList.toggle('light', mode === 'light');
    root.classList.toggle('dark', mode !== 'light');
    try { localStorage.setItem('tjd-theme', mode); } catch (e) {}
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', mode === 'light' ? '#f6f7fb' : '#070b1a');
  }
  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-theme-toggle]');
    if (t) setTheme(root.classList.contains('light') ? 'dark' : 'light');
  });

  /* ---------- Mobile menu ---------- */
  document.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-menu-toggle]');
    var menu = document.getElementById('mobile-menu');
    if (!menu) return;
    if (btn) {
      var open = menu.classList.toggle('hidden') === false;
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      document.body.classList.toggle('overflow-hidden', open);
    } else if (!menu.classList.contains('hidden') && e.target.closest('#mobile-menu a')) {
      menu.classList.add('hidden');
      document.body.classList.remove('overflow-hidden');
    }
  });

  /* ---------- Nav: solid background once scrolled ---------- */
  var nav = document.getElementById('site-nav');
  function onScroll() { if (nav) nav.classList.toggle('is-scrolled', window.scrollY > 8); }
  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  /* ---------- Reveal on scroll + animated counters ---------- */
  function animateCount(el) {
    var target = parseFloat(el.getAttribute('data-count'));
    if (isNaN(target)) return;
    var prefix = el.getAttribute('data-prefix') || '', suffix = el.getAttribute('data-suffix') || '';
    var fmt = function (n) { return prefix + Math.round(n).toLocaleString('en-US') + suffix; };
    if (reduceMotion) { el.textContent = fmt(target); return; }
    var start = performance.now(), dur = 1400;
    (function frame(now) {
      var p = Math.min(1, (now - start) / dur), eased = 1 - Math.pow(1 - p, 3);
      el.textContent = fmt(target * eased);
      if (p < 1) requestAnimationFrame(frame);
    })(start);
  }
  function observe(scope) {
    var els = (scope || document).querySelectorAll('[data-reveal]:not(.is-visible), [data-count]:not([data-counted])');
    if (!('IntersectionObserver' in window)) {
      els.forEach(function (el) { el.classList.add('is-visible'); if (el.hasAttribute('data-count')) animateCount(el); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var el = entry.target;
        var delay = parseInt(el.getAttribute('data-reveal-delay') || '0', 10);
        setTimeout(function () { el.classList.add('is-visible'); }, delay);
        if (el.hasAttribute('data-count') && !el.hasAttribute('data-counted')) {
          el.setAttribute('data-counted', '1');
          animateCount(el);
        }
        io.unobserve(el);
      });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
    els.forEach(function (el) { io.observe(el); });
  }

  /* ---------- Spotlight follows the cursor on cards ---------- */
  document.addEventListener('pointermove', function (e) {
    var card = e.target.closest && e.target.closest('.spotlight');
    if (!card) return;
    var r = card.getBoundingClientRect();
    card.style.setProperty('--mx', (e.clientX - r.left) + 'px');
    card.style.setProperty('--my', (e.clientY - r.top) + 'px');
  }, { passive: true });

  /* ---------- Typewriter placeholder on hero search ---------- */
  function typewriter() {
    var input = document.querySelector('[data-typewriter]');
    if (!input || reduceMotion) return;
    var words = (input.getAttribute('data-typewriter') || '').split('|').filter(Boolean);
    var base = input.getAttribute('placeholder') || '';
    var wi = 0, ci = 0, deleting = false;
    (function tick() {
      if (document.activeElement === input || input.value) { input.setAttribute('placeholder', base); return setTimeout(tick, 1200); }
      var word = words[wi % words.length];
      ci += deleting ? -1 : 1;
      input.setAttribute('placeholder', 'Try "' + word.slice(0, ci) + '"');
      var wait = deleting ? 35 : 75;
      if (!deleting && ci === word.length) { deleting = true; wait = 1600; }
      else if (deleting && ci === 0) { deleting = false; wi++; wait = 300; }
      setTimeout(tick, wait);
    })();
  }

  /* ---------- Top progress bar ---------- */
  var bar = document.getElementById('progress');
  function progressStart() { if (bar) { bar.classList.remove('done'); void bar.offsetWidth; bar.classList.add('active'); } }
  function progressDone() { if (bar) { bar.classList.remove('active'); bar.classList.add('done'); } }
  document.addEventListener('htmx:beforeRequest', progressStart);
  document.addEventListener('htmx:afterSettle', function (e) { progressDone(); observe(e.target); });
  document.addEventListener('htmx:responseError', progressDone);
  window.addEventListener('beforeunload', progressStart);
  window.addEventListener('pageshow', progressDone);

  /* ---------- Installable app ---------- */
  var deferredPrompt = null;
  window.addEventListener('beforeinstallprompt', function (e) {
    e.preventDefault();
    deferredPrompt = e;
    document.querySelectorAll('[data-install]').forEach(function (el) { el.hidden = false; });
  });
  document.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-install]');
    if (!btn || !deferredPrompt) return;
    deferredPrompt.prompt();
    deferredPrompt.userChoice.finally(function () {
      deferredPrompt = null;
      document.querySelectorAll('[data-install]').forEach(function (el) { el.hidden = true; });
    });
  });
  window.addEventListener('appinstalled', function () {
    if (window.gtag) window.gtag('event', 'pwa_installed');
  });
  if ('serviceWorker' in navigator && location.protocol === 'https:') {
    window.addEventListener('load', function () { navigator.serviceWorker.register('/sw.js').catch(function () {}); });
  }

  /* ---------- Copy buttons ---------- */
  document.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-copy]');
    if (!btn) return;
    var text = btn.getAttribute('data-copy') || location.href;
    navigator.clipboard && navigator.clipboard.writeText(text).then(function () {
      var label = btn.querySelector('[data-copy-label]') || btn;
      var old = label.textContent;
      label.textContent = 'Copied!';
      setTimeout(function () { label.textContent = old; }, 1600);
    });
  });

  /* ---------- "/" focuses the main search box ---------- */
  document.addEventListener('keydown', function (e) {
    if (e.key !== '/' || /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) return;
    var box = document.querySelector('[data-search-focus]');
    if (box) { e.preventDefault(); box.focus(); box.select && box.select(); }
  });

  /* ---------- Resume match: load a .txt file into the textarea ---------- */
  document.addEventListener('change', function (e) {
    var input = e.target.closest('[data-resume-file]');
    if (!input || !input.files || !input.files[0]) return;
    var reader = new FileReader();
    reader.onload = function () {
      var box = document.getElementById('resume');
      if (box) { box.value = String(reader.result).slice(0, 20000); box.focus(); }
    };
    reader.readAsText(input.files[0]);
  });

  var started = false;
  function init() { if (started) return; started = true; observe(); typewriter(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
