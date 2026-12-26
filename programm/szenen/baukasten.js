/* Baukasten fuer Szenen. Er wird in jede Szene von selbst geladen, die Uhr laeuft Bild fuer Bild statt in Echtzeit. */
(() => {
  const about = window.__szene || { daten: {}, dauer: 5, breite: innerWidth, hoehe: innerHeight, ordner: "", durchsichtig: false };
  let now = 0, seed = 7, count = 0, frames = [], timers = [];
  const errors = [], fits = [], tones = [], draw = [], seen = new WeakMap(), RealDate = Date;
  addEventListener("error", e => errors.push(e.message ? `${e.message} (Zeile ${e.lineno})` : `Datei fehlt: ${e.target?.src || e.target?.href}`), true);
  addEventListener("unhandledrejection", e => errors.push(String(e.reason?.message || e.reason)));
  Math.random = () => { seed = seed + 0x6D2B79F5 | 0; let x = Math.imul(seed ^ seed >>> 15, 1 | seed); x = x + Math.imul(x ^ x >>> 7, 61 | x) ^ x; return ((x ^ x >>> 14) >>> 0) / 4294967296; };
  performance.now = () => now * 1000;
  window.Date = class extends RealDate { constructor(...a) { a.length ? super(...a) : super(1767225600000 + now * 1000); } static now() { return 1767225600000 + now * 1000; } };
  window.requestAnimationFrame = f => (frames.push([++count, f]), count);
  window.cancelAnimationFrame = id => { frames = frames.filter(x => x[0] !== id); };
  window.setTimeout = (f, ms = 0, ...a) => (timers.push({ id: ++count, at: now + Math.max(0, ms) / 1000, f, a }), count);
  window.setInterval = (f, ms = 0, ...a) => (timers.push({ id: ++count, at: now + Math.max(1, ms) / 1000, f, a, every: Math.max(1, ms) / 1000 }), count);
  window.clearTimeout = window.clearInterval = id => { timers = timers.filter(x => x.id !== id); };

  function step(t) {
    now = t;
    for (let guard = 0; guard < 2000; guard++) {
      timers.sort((a, b) => a.at - b.at || a.id - b.id);
      if (!timers.length || timers[0].at > t + 1e-6) break;
      const x = timers.shift(); if (x.every) timers.push({ ...x, at: x.at + x.every });
      try { typeof x.f === "function" && x.f(...x.a); } catch (e) { errors.push(e.message); }
    }
    const list = frames; frames = [];
    for (const [, f] of list) try { f(t * 1000); } catch (e) { errors.push(e.message); }
    for (const f of draw) try { f(t, t / about.dauer); } catch (e) { if (errors.length < 5) errors.push(e.message); }
    for (const a of document.getAnimations()) { if (!seen.has(a)) seen.set(a, t); a.pause(); a.currentTime = (t - seen.get(a)) * 1000; }
  }
  async function films(t) {
    for (const v of document.querySelectorAll("video")) {
      const want = Math.max(0, t - +(v.dataset.ab || 0) + +(v.dataset.start || 0)); if (!v.duration || Math.abs(v.currentTime - want) < .001) continue;
      await new Promise(ok => { v.onseeked = ok; v.currentTime = v.loop ? want % v.duration : Math.min(want, v.duration - .04); });
    }
  }
  window.__uhr = {
    fehler: errors, toene: tones,
    async bereit() {
      await Promise.all(["800 20px Unbounded", "600 20px Figtree"].map(f => document.fonts.load(f))); await document.fonts.ready; for (const f of fits) f[1]();
      await Promise.all([...document.images].filter(i => !i.complete).map(i => new Promise(ok => { i.onload = i.onerror = ok; })));
      await Promise.all([...document.querySelectorAll("video")].map(v => { v.muted = true; v.preload = "auto"; v.pause(); return v.readyState >= 2 ? 0 : new Promise(ok => { v.onloadeddata = v.onerror = ok; }); }));
      step(0);
    },
    async auf(t) { step(t); await films(t); },
    vor(n, fps) { for (let i = 0; i < n; i++) step(i / fps); },
    strecke(a, b, fps) { for (let t = a; t < b; t += 1 / fps) step(t); },
    pruefen() {
      const out = [], W = innerWidth, H = innerHeight, short = Math.min(W, H);
      const seeAll = e => { let a = 1; for (; e && e !== document; e = e.parentElement) a *= +getComputedStyle(e).opacity; return a; };
      for (const e of document.querySelectorAll("body *")) {
        const own = [...e.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim()); if (!own.length || e.closest("script,style,[data-deko]")) continue;
        const r = document.createRange(); r.selectNodeContents(e); const b = r.getBoundingClientRect(), s = getComputedStyle(e);
        if (!b.width || s.visibility === "hidden" || seeAll(e) < .6) continue;
        const text = e.textContent.trim().slice(0, 30), shown = b.right > 0 && b.left < W && b.bottom > 0 && b.top < H; if (!shown) continue;
        if (b.left < -2 || b.top < -2 || b.right > W + 2 || b.bottom > H + 2) out.push(`„${text}“ ragt aus dem Bild`);
        else if (Math.min(b.left, W - b.right) < W * .025 || Math.min(b.top, H - b.bottom) < H * .025) out.push(`„${text}“ klebt am Rand`);
        const grow = b.height && e.offsetHeight ? e.getBoundingClientRect().height / e.offsetHeight : 1;
        if (parseFloat(s.fontSize) * grow < short * .026) out.push(`„${text}“ ist fürs Handy zu klein`);
      }
      return out;
    }
  };

  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const ease = {
    gleich: p => p, raus: p => 1 - (1 - p) ** 4, rein: p => p ** 3, beides: p => p < .5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2,
    feder: p => p >= 1 ? 1 : 1 - Math.exp(-6 * p) * Math.cos(9 * p), stoss: p => { const c = 1.9; return 1 + (c + 1) * (p - 1) ** 3 + c * (p - 1) ** 2; }
  };
  const CURVES = { raus: "cubic-bezier(.16,1,.3,1)", rein: "cubic-bezier(.7,0,.84,0)", beides: "cubic-bezier(.65,0,.35,1)", stoss: "cubic-bezier(.34,1.56,.64,1)", gleich: "linear" };
  const WAYS = {
    hoch: [{ transform: "translateY(115%)" }, { transform: "none" }], knall: [{ transform: "scale(2.4)", opacity: 0 }, { transform: "scale(1)", opacity: 1 }],
    auf: [{ transform: "scale(0)" }, { transform: "scale(1)" }], scharf: [{ filter: "blur(.35em)", opacity: 0, transform: "translateY(.25em)" }, { filter: "blur(0)", opacity: 1, transform: "none" }],
    kippen: [{ transform: "perspective(6em) rotateX(-95deg)", opacity: 0 }, { transform: "perspective(6em) rotateX(0)", opacity: 1 }], links: [{ transform: "translateX(-115vw)" }, { transform: "none" }], rechts: [{ transform: "translateX(115vw)" }, { transform: "none" }],
    blende: [{ opacity: 0 }, { opacity: 1 }]
  };
  const $ = x => typeof x === "string" ? document.querySelector(x) : x;
  window.S = {
    daten: about.daten, dauer: about.dauer, breite: about.breite, hoehe: about.hoehe, hoch: about.hoehe > about.breite, ease, clamp,
    get t() { return now; },
    /** f(t, anteil) wird fuer jedes Bild gerufen. */
    bild(f) { draw.push(f); },
    /** Wert zwischen a und b, der bei `ab` losgeht und `dauer` Sekunden braucht. */
    weg(t, ab, dauer, a = 0, b = 1, art = "raus") { return a + (b - a) * (ease[art] || ease.raus)(clamp((t - ab) / dauer)); },
    /** Element auftreten lassen. art: hoch, knall, auf, scharf, kippen, links, rechts, blende */
    rein(x, { art = "scharf", ab = 0, dauer = .6, kurve = "raus" } = {}) { return $(x).animate(WAYS[art], { duration: dauer * 1000, delay: ab * 1000, easing: CURVES[kurve] || kurve, fill: "both" }); },
    /** Element abtreten lassen, also rueckwaerts. */
    raus(x, { art = "blende", ab = about.dauer - .4, dauer = .4, kurve = "rein" } = {}) { return $(x).animate([...WAYS[art]].reverse(), { duration: dauer * 1000, delay: ab * 1000, easing: CURVES[kurve] || kurve, fill: "forwards" }); },
    /** Text in Woerter oder Buchstaben zerlegen und nacheinander auftreten lassen. */
    worte(x, { art = "hoch", ab = 0, abstand = .07, dauer = .6, kurve = "raus", teile = "wort" } = {}) {
      const e = $(x), text = e.textContent; e.textContent = ""; e.setAttribute("aria-label", text); let k = 0;
      text.split("\n").forEach((line, row) => { if (row) e.append(document.createElement("br")); line.split(/\s+/).filter(Boolean).forEach((w, i) => { if (i) e.append(" ");
        const box = document.createElement("span"); box.style.cssText = `display:inline-block;white-space:nowrap;vertical-align:top;${art === "hoch" ? "overflow:hidden;padding:.12em .06em;margin:-.12em -.06em" : ""}`;
        for (const c of teile === "buchstabe" ? [...w] : [w]) { const s = document.createElement("span"); s.style.display = "inline-block"; s.textContent = c; s.animate(WAYS[art], { duration: dauer * 1000, delay: (ab + abstand * k++) * 1000, easing: CURVES[kurve] || kurve, fill: "both" }); box.append(s); }
        e.append(box); }); });
      return ab + abstand * Math.max(0, k - 1) + dauer;
    },
    /** Zahl hochzaehlen. */
    zahl(x, { von = 0, bis = 100, ab = 0, dauer = 1.2, stellen = 0, vor = "", nach = "", art = "raus" } = {}) { const e = $(x); draw.push(t => { e.textContent = vor + S.weg(t, ab, dauer, von, bis, art).toLocaleString("de-DE", { minimumFractionDigits: stellen, maximumFractionDigits: stellen }) + nach; }); },
    /** Schriftgroesse so waehlen, dass der Text in Breite und Hoehe seines Kastens passt. */
    passend(x, groesste = 30, kleinste = 2) { const again = () => S.passend(x, groesste, kleinste); if (!now && !fits.some(f => f[0] === x)) fits.push([x, again]); const e = $(x), box = e.parentElement, s = getComputedStyle(box), w = box.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight), h = box.clientHeight - parseFloat(s.paddingTop) - parseFloat(s.paddingBottom); let v = groesste; e.classList.add("__mess"); do { e.style.fontSize = v + "vmin"; v *= .95; } while (v > kleinste && (e.scrollWidth > w + 1 || e.offsetWidth > w + 1 || e.offsetHeight > h + 1)); e.classList.remove("__mess"); return v; },
    /** Eingebauter Sound: whoosh, whoosh_long, pop, click, ding, boom, hit, riser, success, fail, error, glitch, shutter, tick */
    ton(name, t, db = -9) { tones.push({ name, t: +t, db }); },
    /** Zufall, der bei jedem Rendern gleich ist. */
    zufall: (a = 0, b = 1) => a + (b - a) * Math.random(),
    /** Farbe mit Deckkraft oder gemischt mit einer zweiten. */
    misch: (a, b, p) => `color-mix(in oklab, ${a} ${100 - p * 100}%, ${b})`,
    /** Teilchen auf eine Leinwand ueber dem ganzen Bild: konfetti, schnee, funken, regen, herzen, lichter, sterne, blasen */
    teilchen(art = "konfetti", { menge = 1, farben, ab = 0, vor = true } = {}) {
      const c = document.createElement("canvas"), g = c.getContext("2d"), W = c.width = about.breite, H = c.height = about.hoehe, u = Math.min(W, H) / 100, D = about.dauer;
      c.style.cssText = `position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:${vor ? 50 : -1}`; document.body.append(c);
      const col = farben || { konfetti: ["#ffd23f", "#2be3d2", "#8f5bff", "#ff5d7d", "#ffffff"], schnee: ["#ffffff"], funken: ["#ffd98a", "#ffb03a", "#ff7a1f"], regen: ["#bcd6ff"], herzen: ["#ff4d78", "#ff86a3", "#ffc2d0"], lichter: ["#ffd98a", "#8f5bff", "#2be3d2"], sterne: ["#ffffff", "#cfe0ff"], blasen: ["#bff6f0"] }[art];
      const many = Math.round({ konfetti: 170, schnee: 190, funken: 150, regen: 260, herzen: 46, lichter: 34, sterne: 220, blasen: 60 }[art] * menge), r = Math.random;
      const all = Array.from({ length: many }, () => ({ x: r(), y: r(), d: .35 + r() * .65, a: r() * 6.28, b: r(), s: r() - .5, c: col[Math.floor(r() * col.length)] })).sort((a, b) => a.d - b.d);
      const heart = s => { g.beginPath(); g.moveTo(0, s * .9); g.bezierCurveTo(-s * 1.5, -s * .1, -s * .8, -s * 1.1, 0, -s * .35); g.bezierCurveTo(s * .8, -s * 1.1, s * 1.5, -s * .1, 0, s * .9); g.fill(); };
      draw.push(time => {
        const t = time - ab; g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, H); if (t < 0) return;
        for (const p of all) {
          g.save(); g.fillStyle = g.strokeStyle = p.c; const fall = v => { const k = (p.y + t * v) % 1.2; return (k - .1) * H; };
          if (art === "konfetti") { // zwei Kanonen unten, danach segeln
            const side = p.b < .5 ? 0 : 1, go = p.y * .35, q = Math.max(0, t - go), vx = (.25 + p.x * .75) * (side ? -1 : 1), up = .9 + p.d * .95, drag = 1 - Math.exp(-1.7 * q);
            if (q <= 0) { g.restore(); continue; }
            g.translate((side + vx * drag * .75) * W + Math.sin(q * 3 + p.a) * u * 2, H * (1.03 - up * drag * .72) + H * (.13 * q + .035 * q * q)); g.rotate(p.a + q * p.s * 9); g.scale(1, Math.cos(q * (4 + p.d * 5) + p.a)); g.fillRect(-u * 1.3 * p.d, -u * .8 * p.d, u * 2.6 * p.d, u * 1.6 * p.d);
          } else if (art === "schnee") { g.globalAlpha = .35 + p.d * .6; g.beginPath(); g.arc(((p.x + Math.sin(t * .7 + p.a) * .02 + t * .012) % 1.05) * W, fall(.05 + p.d * .1), u * p.d * .55, 0, 7); g.fill(); }
          else if (art === "regen") { g.globalAlpha = .15 + p.d * .4; g.lineWidth = u * .16 * p.d; const y = fall(1 + p.d * .9), l = u * 6 * p.d; g.beginPath(); g.moveTo(p.x * 1.1 * W - y * .08, y); g.lineTo(p.x * 1.1 * W - y * .08 + l * .08, y - l); g.stroke(); }
          else if (art === "funken") { const k = (p.b + t * (.22 + p.d * .3)) % 1; g.globalCompositeOperation = "lighter"; g.globalAlpha = Math.sin(k * 3.14) * (.6 + .4 * Math.sin(t * 22 + p.a)); const x = (p.x + Math.sin(k * 5 + p.a) * .05) * W, y = H * (1.05 - k * 1.05), s = u * p.d; const q = g.createRadialGradient(x, y, 0, x, y, s * 1.6); q.addColorStop(0, "#fff"); q.addColorStop(.25, p.c); q.addColorStop(1, "transparent"); g.fillStyle = q; g.fillRect(x - s * 2, y - s * 2, s * 4, s * 4); }
          else if (art === "herzen") { const k = (p.b + t * (.12 + p.d * .13)) % 1; g.globalAlpha = Math.min(1, k * 6, (1 - k) * 4); g.translate((p.x + Math.sin(t * 1.6 + p.a) * .025) * W, H * (1.08 - k * 1.15)); g.rotate(Math.sin(t * 1.4 + p.a) * .3); heart(u * 2.8 * p.d); }
          else if (art === "lichter") { g.globalCompositeOperation = "lighter"; const x = (p.x + Math.sin(t * .25 + p.a) * .07) * W, y = (p.y + Math.cos(t * .2 + p.a) * .07) * H, s = u * (4 + p.d * 11); g.globalAlpha = .1 + .22 * (.5 + .5 * Math.sin(t * .9 + p.a)); const q = g.createRadialGradient(x, y, s * .7, x, y, s); q.addColorStop(0, p.c); q.addColorStop(.9, p.c); q.addColorStop(1, "transparent"); g.fillStyle = q; g.beginPath(); g.arc(x, y, s, 0, 7); g.fill(); }
          else if (art === "sterne") { const z = (p.y - t * .16 + 9) % 1 + .02, x = (p.x - .5) / z * .55 + .5, y = (p.b - .5) / z * .55 + .5; g.globalAlpha = clamp((1.02 - z) * 1.4); g.beginPath(); g.arc(x * W, y * H, u * .13 / z ** .75 + .3, 0, 7); g.fill(); }
          else if (art === "blasen") { const k = (p.b + t * (.07 + p.d * .1)) % 1; g.globalAlpha = .75 * Math.min(1, (1 - k) * 5); g.lineWidth = u * .18; g.beginPath(); g.arc((p.x + Math.sin(t * 1.3 + p.a) * .015) * W, H * (1.06 - k * 1.15), u * (.6 + p.d * 2.4), 0, 7); g.stroke(); }
          g.restore();
        }
        g.globalAlpha = 1; void D;
      });
    }
  };
  const root = document.documentElement, d = about.daten || {}, css = document.createElement("style");
  css.textContent = `@font-face{font-family:Unbounded;src:url(${about.ordner}/schrift/unbounded.woff2);font-weight:200 900}@font-face{font-family:Figtree;src:url(${about.ordner}/schrift/figtree.woff2);font-weight:300 900}
.__mess *{transform:none!important}
:where(html){--farbe:${d.farbe || "#2be3d2"};--farbe2:${d.farbe2 || "#8f5bff"};--grund:${d.grund || "#130a2e"};--schrift:${d.schrift || "#ffffff"}}:where(*){box-sizing:border-box;margin:0}:where(html,body){width:100%;height:100%;overflow:hidden}:where(body){font-family:Figtree,"Segoe UI",sans-serif;color:var(--schrift);background:${about.durchsichtig ? "transparent" : "var(--grund)"}}`;
  const put = () => root.prepend(css); root ? put() : new MutationObserver((_, o) => { if (document.documentElement) { o.disconnect(); document.documentElement.prepend(css); } }).observe(document, { childList: true });
  if (about.hoehe > about.breite) { const mark = () => document.documentElement.classList.add("hoch"); document.documentElement ? mark() : addEventListener("DOMContentLoaded", mark); }
})();
