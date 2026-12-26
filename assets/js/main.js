/* Deadglaze Studios — site script. No dependencies, no tracking. */
(() => {
  'use strict';

  const doc = document.documentElement;
  const body = document.body;
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } },
  };

  /* ---------- Appearance: auto / light / dark ---------- */
  const THEME_COLOR = { dark: '#0c0b09', light: '#f3efe7' };
  const systemLight = window.matchMedia('(prefers-color-scheme: light)');
  const applyTheme = (pref) => {
    const mode = pref === 'light' || pref === 'dark' ? pref : (systemLight.matches ? 'light' : 'dark');
    const changed = doc.dataset.theme !== mode;
    doc.dataset.theme = mode;
    doc.dataset.themePref = pref;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = THEME_COLOR[mode];
    document.querySelectorAll('[data-theme-set]').forEach((b) => b.setAttribute('aria-checked', String(b.dataset.themeSet === pref)));
    if (changed) window.dispatchEvent(new Event('dg:theme'));
  };
  applyTheme(doc.dataset.themePref || 'auto');
  systemLight.addEventListener('change', () => { if (doc.dataset.themePref === 'auto') applyTheme('auto'); });

  const themeBox = document.querySelector('[data-theme-switch]');
  if (themeBox) {
    const btn = themeBox.querySelector('.theme-btn');
    const menu = themeBox.querySelector('.theme-menu');
    const items = [...menu.querySelectorAll('[data-theme-set]')];
    const setMenu = (open, focus) => {
      menu.hidden = !open;
      btn.setAttribute('aria-expanded', String(open));
      if (open && focus) (items.find((b) => b.getAttribute('aria-checked') === 'true') || items[0]).focus();
    };
    btn.addEventListener('click', () => setMenu(menu.hidden, true));
    items.forEach((b, i) => {
      b.addEventListener('click', () => {
        const pref = b.dataset.themeSet;
        if (pref === 'auto') { try { localStorage.removeItem('dg_theme'); } catch (e) { /* private mode */ } }
        else store.set('dg_theme', pref);
        applyTheme(pref);
        setMenu(false);
        btn.focus();
      });
      b.addEventListener('keydown', (e) => {
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
          e.preventDefault();
          items[(i + (e.key === 'ArrowDown' ? 1 : items.length - 1)) % items.length].focus();
        }
      });
    });
    document.addEventListener('click', (e) => { if (!menu.hidden && !themeBox.contains(e.target)) setMenu(false); });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !menu.hidden) { setMenu(false); btn.focus(); } });
  }

  /* ---------- Header: scrolled state ---------- */
  const header = document.querySelector('[data-header]');
  const onScroll = () => header && header.classList.toggle('is-scrolled', window.scrollY > 24);
  onScroll();
  window.addEventListener('scroll', onScroll, { passive: true });

  /* ---------- Mobile navigation ---------- */
  const toggle = document.querySelector('.nav-toggle');
  const nav = document.getElementById('main-nav');
  if (toggle && nav) {
    const setOpen = (open) => {
      body.classList.toggle('nav-open', open);
      toggle.setAttribute('aria-expanded', String(open));
      const label = toggle.querySelector('.visually-hidden');
      if (label) label.textContent = open ? toggle.dataset.labelClose : toggle.dataset.labelOpen;
    };
    toggle.addEventListener('click', () => setOpen(!body.classList.contains('nav-open')));
    nav.addEventListener('click', (e) => { if (e.target.closest('a')) setOpen(false); });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && body.classList.contains('nav-open')) { setOpen(false); toggle.focus(); }
    });
    window.matchMedia('(min-width: 901px)').addEventListener('change', (m) => { if (m.matches) setOpen(false); });
  }

  /* ---------- Reveal on scroll ---------- */
  const revealEls = document.querySelectorAll('.reveal');
  if ('IntersectionObserver' in window && !reduceMotion) {
    const io = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) { entry.target.classList.add('is-visible'); io.unobserve(entry.target); }
      }
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
    revealEls.forEach((el) => io.observe(el));
  } else {
    revealEls.forEach((el) => el.classList.add('is-visible'));
  }

  /* ---------- Remember language choice, suggest the visitor's language ---------- */
  const langBox = document.querySelector('[data-lang-switch]');
  if (langBox) {
    document.addEventListener('click', (e) => { if (langBox.open && !langBox.contains(e.target)) langBox.open = false; });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && langBox.open) { langBox.open = false; langBox.querySelector('summary').focus(); }
    });
  }
  const pageLang = (doc.getAttribute('lang') || 'en').toLowerCase();
  document.querySelectorAll('a[data-lang]').forEach((a) => {
    a.addEventListener('click', () => store.set('dg_lang', a.dataset.lang));
  });
  const HINT = {
    en: { text: 'This page is available in English.', go: 'Switch', close: 'Close' },
    es: { text: 'Esta página está en español.', go: 'Cambiar', close: 'Cerrar' },
    'pt-br': { text: 'Esta página está em português.', go: 'Mudar', close: 'Fechar' },
    de: { text: 'Diese Seite gibt es auf Deutsch.', go: 'Wechseln', close: 'Schließen' },
    fr: { text: 'Cette page existe en français.', go: 'Changer', close: 'Fermer' },
    it: { text: 'Questa pagina è in italiano.', go: 'Cambia', close: 'Chiudi' },
    pl: { text: 'Ta strona jest po polsku.', go: 'Przejdź', close: 'Zamknij' },
    tr: { text: 'Bu sayfanın Türkçesi var.', go: 'Geç', close: 'Kapat' },
    ru: { text: 'Эта страница есть на русском.', go: 'Перейти', close: 'Закрыть' },
    uk: { text: 'Ця сторінка є українською.', go: 'Перейти', close: 'Закрити' },
  };
  const preferred = (() => {
    const chosen = store.get('dg_lang');
    if (HINT[chosen]) return chosen;
    for (const l of navigator.languages || [navigator.language || 'en']) {
      const c = String(l).slice(0, 2).toLowerCase();
      if (c === 'pt') return 'pt-br';
      if (HINT[c]) return c;
      if (c === 'be' || c === 'kk') return 'ru';
    }
    return 'en';
  })();
  if (preferred !== pageLang && !store.get('dg_lang') && !store.get('dg_hint_closed')) {
    const target = document.querySelector(`a[data-lang="${preferred}"]`);
    const h = HINT[preferred];
    if (target && h) {
      const box = document.createElement('div');
      box.className = 'lang-hint';
      box.setAttribute('role', 'region');
      box.setAttribute('lang', preferred);
      box.setAttribute('aria-label', h.text);
      const span = document.createElement('span');
      span.textContent = h.text;
      const link = document.createElement('a');
      link.href = target.getAttribute('href');
      link.hreflang = preferred;
      link.textContent = h.go;
      link.addEventListener('click', () => store.set('dg_lang', preferred));
      const close = document.createElement('button');
      close.type = 'button';
      close.setAttribute('aria-label', h.close);
      close.textContent = '×';
      close.addEventListener('click', () => { store.set('dg_hint_closed', '1'); box.remove(); });
      box.append(span, link, close);
      setTimeout(() => body.appendChild(box), 1200);
    }
  }

  /* ---------- Hero: fractured ice (flat lines, follows the theme) ---------- */
  const canvas = document.querySelector('.hero-ice');
  if (canvas && canvas.getContext) initIce(canvas);

  function initIce(canvas) {
    const host = canvas.parentElement;
    const emblem = host.querySelector('.hero-emblem');
    const ctx = canvas.getContext('2d');
    const dim = document.createElement('canvas');
    const bright = document.createElement('canvas');
    const scratch = document.createElement('canvas');
    let W = 0, H = 0, DPR = 1, cx = 0, cy = 0;
    let running = false, inView = true, raf = 0;
    const light = { x: 0, y: 0, tx: 0, ty: 0, active: false, last: 0 };

    function rng(seed) {
      let s = seed % 2147483647;
      return () => (s = (s * 16807) % 2147483647) / 2147483647;
    }

    function generate(rand) {
      const lines = [];
      const reach = Math.hypot(Math.max(cx, W - cx), Math.max(cy, H - cy)) + 40;
      const rays = W < 700 ? 14 : 20;
      const rayPoints = [];
      for (let i = 0; i < rays; i++) {
        let ang = (i / rays) * Math.PI * 2 + (rand() - 0.5) * 0.28;
        let x = cx, y = cy;
        const pts = [x, y];
        const samples = [];
        let d = 0;
        while (d < reach) {
          const step = 16 + rand() * 34;
          ang += (rand() - 0.5) * 0.32;
          x += Math.cos(ang) * step;
          y += Math.sin(ang) * step;
          d = Math.hypot(x - cx, y - cy);
          pts.push(x, y);
          samples.push([x, y, d]);
          if (d > 80 && rand() < 0.09) {
            let bx = x, by = y, ba = ang + (rand() < 0.5 ? -1 : 1) * (0.35 + rand() * 0.6);
            const bp = [bx, by];
            const len = 50 + rand() * 260;
            for (let s = 0; s < len; s += 14 + rand() * 22) {
              ba += (rand() - 0.5) * 0.4;
              bx += Math.cos(ba) * 18;
              by += Math.sin(ba) * 18;
              bp.push(bx, by);
            }
            lines.push({ pts: bp, w: 0.8, d });
          }
        }
        lines.push({ pts, w: 1.5, d: 0 });
        rayPoints.push(samples);
      }
      // Concentric fractures between neighbouring rays (spider-web impact)
      const rings = [60, 110, 175, 260, 370, 520];
      const atRadius = (samples, r) => samples.find((p) => p[2] >= r);
      for (const R of rings) {
        for (let i = 0; i < rays; i++) {
          if (rand() > 0.72) continue;
          const a = atRadius(rayPoints[i], R * (0.88 + rand() * 0.24));
          const b = atRadius(rayPoints[(i + 1) % rays], R * (0.88 + rand() * 0.24));
          if (!a || !b) continue;
          const pts = [a[0], a[1]];
          const segs = 3;
          for (let s = 1; s < segs; s++) {
            const t = s / segs;
            pts.push(a[0] + (b[0] - a[0]) * t + (rand() - 0.5) * 10, a[1] + (b[1] - a[1]) * t + (rand() - 0.5) * 10);
          }
          pts.push(b[0], b[1]);
          lines.push({ pts, w: 0.9, d: R });
        }
      }
      return lines;
    }

    function paint(target, lines, style) {
      target.width = W * DPR;
      target.height = H * DPR;
      const c = target.getContext('2d');
      c.setTransform(DPR, 0, 0, DPR, 0, 0);
      c.lineCap = 'round';
      c.lineJoin = 'round';
      c.strokeStyle = style.color;
      for (const l of lines) {
        c.lineWidth = l.w * style.width;
        c.beginPath();
        c.moveTo(l.pts[0], l.pts[1]);
        for (let i = 2; i < l.pts.length; i += 2) c.lineTo(l.pts[i], l.pts[i + 1]);
        c.stroke();
      }
      if (style.falloff) {
        c.globalCompositeOperation = 'destination-in';
        const g = c.createRadialGradient(cx, cy, 0, cx, cy, Math.max(W, H) * 0.85);
        g.addColorStop(0, 'rgba(0,0,0,1)');
        g.addColorStop(0.45, 'rgba(0,0,0,0.55)');
        g.addColorStop(1, 'rgba(0,0,0,0.12)');
        c.fillStyle = g;
        c.fillRect(0, 0, W, H);
        c.globalCompositeOperation = 'source-over';
      }
    }

    function build() {
      const r = host.getBoundingClientRect();
      W = Math.max(1, r.width);
      H = Math.max(1, r.height);
      DPR = Math.min(window.devicePixelRatio || 1, W < 700 ? 1.25 : 1.5);
      canvas.width = W * DPR;
      canvas.height = H * DPR;
      scratch.width = canvas.width;
      scratch.height = canvas.height;
      if (emblem && emblem.offsetWidth) {
        const e = emblem.getBoundingClientRect();
        cx = e.left - r.left + e.width / 2;
        cy = e.top - r.top + e.height * 0.46;
      } else {
        cx = W * 0.5;
        cy = H * 0.36;
      }
      const lines = generate(rng(90210));
      const cs = getComputedStyle(doc);
      const rgb = (cs.getPropertyValue('--crack').trim() || '222, 210, 188');
      const a1 = parseFloat(cs.getPropertyValue('--crack-a')) || 0.2;
      const a2 = parseFloat(cs.getPropertyValue('--crack-a2')) || 0.45;
      paint(dim, lines, { color: `rgba(${rgb}, ${a1})`, width: 1, falloff: true });
      paint(bright, lines, { color: `rgba(${rgb}, ${a2})`, width: 1.2 });
      if (!light.active) { light.x = light.tx = cx; light.y = light.ty = cy; }
    }

    function frame(now) {
      raf = 0;
      if (!running) return;
      // Idle: the light drifts slowly around the impact point
      if (!light.active || now - light.last > 2500) {
        light.active = false;
        const t = now / 1000;
        light.tx = cx + Math.cos(t * 0.23) * W * 0.28 + Math.sin(t * 0.11) * 60;
        light.ty = cy + Math.sin(t * 0.31) * H * 0.22;
      }
      light.x += (light.tx - light.x) * 0.06;
      light.y += (light.ty - light.y) * 0.06;
      draw(now);
      raf = requestAnimationFrame(frame);
    }

    function draw(now) {
      const w = canvas.width, h = canvas.height;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, w, h);
      ctx.drawImage(dim, 0, 0);
      // Flashlight: reveal the bright crack layer around the light
      const s = scratch.getContext('2d');
      s.globalCompositeOperation = 'source-over';
      s.clearRect(0, 0, w, h);
      s.drawImage(bright, 0, 0);
      s.globalCompositeOperation = 'destination-in';
      const R = Math.max(220, Math.min(w, h) * 0.32);
      const g = s.createRadialGradient(light.x * DPR, light.y * DPR, 0, light.x * DPR, light.y * DPR, R);
      g.addColorStop(0, 'rgba(0,0,0,1)');
      g.addColorStop(0.5, 'rgba(0,0,0,0.35)');
      g.addColorStop(1, 'rgba(0,0,0,0)');
      s.fillStyle = g;
      s.fillRect(0, 0, w, h);
      ctx.drawImage(scratch, 0, 0);
    }

    function start() {
      if (running || reduceMotion) return;
      running = true;
      if (!raf) raf = requestAnimationFrame(frame);
    }
    function stop() {
      running = false;
      if (raf) cancelAnimationFrame(raf);
      raf = 0;
    }

    host.addEventListener('pointermove', (e) => {
      const r = host.getBoundingClientRect();
      light.tx = e.clientX - r.left;
      light.ty = e.clientY - r.top;
      light.active = true;
      light.last = performance.now();
    }, { passive: true });

    let resizeTimer = 0;
    window.addEventListener('resize', () => {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(() => { build(); if (!running) draw(0); }, 150);
    });
    window.addEventListener('dg:theme', () => { build(); draw(0); });
    document.addEventListener('visibilitychange', () => (document.hidden ? stop() : inView && start()));
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(([entry]) => {
        inView = entry.isIntersecting;
        inView && !document.hidden ? start() : stop();
      }).observe(host);
    }

    const boot = () => { build(); draw(0); start(); };
    if (emblem && !emblem.complete) emblem.addEventListener('load', boot, { once: true });
    else boot();
  }
})();
