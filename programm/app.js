"use strict";
const KEY = new URLSearchParams(location.search).get("k") || "";
const $ = id => document.getElementById(id);
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const mediaUrl = (id, part = "file") => `/media?id=${id}&part=${part}&k=${KEY}`;
const store = {
  get(k, d) { try { return localStorage.getItem("cp-" + k) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem("cp-" + k, v); } catch { /* geht auch ohne */ } }
};

/** Baut ein Element. Text kommt immer als Text hinein, nie als HTML. */
function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "class") e.className = v;
    else if (k === "style") Object.assign(e.style, v);
    else if (k in e && typeof v !== "string") e[k] = v;
    else e.setAttribute(k, v);
  }
  e.append(...kids.filter(k => k !== null && k !== undefined && k !== false));
  return e;
}
const ICONS = {
  gear: "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9 7 7M17 17l2.1 2.1M4.9 19.1 7 17M17 7l2.1-2.1", film: "M4 5h16v14H4zM8 5v14M16 5v14M4 9.7h4M4 14.3h4M16 9.7h4M16 14.3h4",
  undo: "M9 7 4 12l5 5M4 12h10a6 6 0 0 1 6 6", redo: "m15 7 5 5-5 5M20 12H10a6 6 0 0 0-6 6", eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z", export: "M12 15V3M7 8l5-5 5 5M4 15v5h16v-5",
  cut: "M6 4a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5zM6 15a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5zM8 8l12 9M8 16l12-9", copy: "M8 8h12v12H8zM16 8V4H4v12h4", bin: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5", zoom: "M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13zM15.5 15.5 21 21M7.5 10.5h6M10.5 7.5v6",
  send: "M4 4l17 8-17 8 3-8zM7 12h7", close: "M5 5l14 14M19 5 5 19", tune: "M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4", media: "M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4M15.5 9h.01", text: "M5 7V4h14v3M12 4v16M9 20h6", cube: "M12 2.5 20.5 7v10L12 21.5 3.5 17V7zM3.5 7 12 11.5 20.5 7M12 11.5v10",
  sound: "M4 9v6h4l5 4V5L8 9zM16.5 9a4 4 0 0 1 0 6M19 6.5a8 8 0 0 1 0 11", style: "M12 3a9 9 0 1 0 0 18c2 0 1.5-2 1-3s0-2.500 2-2.500h2.500a3.500 3.500 0 0 0 3.500-3.500c0-5-4-9-9-9zM7.500 11h.01M10 7.500h.01M15 7.500h.01", music: "M9 18V5l11-2v13M6.500 15.500a2.500 2.500 0 1 0 0 5 2.500 2.500 0 0 0 0-5zM17.500 13.500a2.500 2.500 0 1 0 0 5 2.500 2.500 0 0 0 0-5z", video: "M3 6h12v12H3zM15 10l6-3v10l-6-3z",
  plus: "M12 5v14M5 12h14", play: "M8 5v14l11-7z", punch: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5M12 9v6M9 12h6", push: "M12 4v5M12 15v5M4 12h5M15 12h5", shock: "M13 2 5 13h6l-1 9 8-12h-6z", fail: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM8.500 16.500c2-2.500 5-2.500 7 0M9 9.500h.01M15 9.500h.01", win: "M7 4h10v5a5 5 0 0 1-10 0zM7 5H4c0 3 1 5 3 5M17 5h3c0 3-1 5-3 5M12 14v4M8 21h8M9 18h6",
  spark: "M12 3l2 6.500L20.500 12 14 14.500 12 21l-2-6.500L3.500 12 10 9.500zM19 3v4M17 5h4", cutleft: "M20 5v14M4 12h11M8.500 7.500 4 12l4.500 4.500", cutright: "M4 5v14M20 12H9M15.500 7.500 20 12l-4.500 4.500", still: "M4 7h3l2-3h6l2 3h3v12H4zM12 10a3.200 3.200 0 1 0 0 6.400 3.200 3.200 0 0 0 0-6.400z", aim: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5M12 9v6M9 12h6",
  scene: "M4 9h16v11H4zM4 9l1-5 15-1v3zM9 4l2 4M14 3.500l2 4", fx: "M5 19 15 9M13 5l1 2 2 1-2 1-1 2-1-2-2-1 2-1zM19 11l.7 1.300 1.300.7-1.300.7L19 15l-.7-1.300L17 13l1.300-.7z", trans: "M3 5h8v14H3zM13 5h8v14h-8zM8 12h8M13.500 9.500 16 12l-2.500 2.500", move: "M12 3v18M3 12h18M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3", mic: "M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5.500 11a6.500 6.500 0 0 0 13 0M12 17.500V21",
  arrow: "M3 12h17M13 5l7 7-7 7", circle: "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16z", coin: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7l1.500 3.300 3.500.4-2.600 2.400.7 3.500L12 14.800l-3.100 1.800.7-3.500L7 10.700l3.500-.4z"
};
function icon(name) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), p = document.createElementNS(s.namespaceURI, "path");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", "i"); s.setAttribute("aria-hidden", "true"); p.setAttribute("d", ICONS[name]); s.append(p); return s;
}
document.querySelectorAll("[data-icon]").forEach(e => e.prepend(icon(e.dataset.icon)));
// Die Landebahn auf der Startseite ist eine Zeitleiste in Perspektive
$("lanes3d").append(...Array.from({ length: 25 }, (_, i) => {
  const lane = el("div"); let at = (i * 37) % 6;
  for (let k = 0; at < 100; k++) { const long = 2 + (i * 7 + k * 5) % 5; lane.append(el("i", { class: ["", "m", "", "l", ""][(i * 3 + k * 2) % 5], style: { top: at + "%", height: Math.min(long, 100 - at) + "%" } })); at += long + 1 + (i + k * 3) % 4; }
  return lane;
}));
async function api(path, data = {}) {
  let r;
  try {
    r = await fetch("/api/" + path, { method: "POST", headers: { "X-Cut-Pilot": KEY, "Content-Type": "application/json" }, body: JSON.stringify(data) });
  } catch { throw new Error("Cut Pilot antwortet nicht mehr. Bitte neu starten."); }
  const out = await r.json();
  if (!r.ok) throw new Error(out.error || "Das hat nicht geklappt.");
  return out;
}
let toastTimer;
function toast(text, bad) {
  const t = $("toast");
  t.textContent = text; t.classList.toggle("bad", !!bad); t.hidePopover(); t.showPopover(); // ganz oben, auch über Dialogen
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.hidePopover(), bad ? 7000 : 3500);
}
const tryIt = fn => async (...a) => { try { return await fn(...a); } catch (e) { toast(e.message, true); } };
const clock = t => { t = Math.max(0, t); const m = Math.floor(t / 60), s = t % 60; return `${String(m).padStart(2, "0")}:${s.toFixed(1).padStart(4, "0")}`; };
const loudness = db => db <= -59 ? 0 : clamp(10 ** ((db || 0) / 20), 0, 1);

const MODELS = [["sonnet", "Sparsam (Sonnet)"], ["opus", "Gründlich (Opus)"]];
for (const id of ["model", "model-start"]) {
  $(id).append(...MODELS.map(([v, t]) => el("option", { value: v }, t)));
  $(id).value = store.get("mode", "sonnet");
  $(id).onchange = e => { store.set("mode", e.target.value); $("model").value = $("model-start").value = e.target.value; };
}

/* ------------------------------------------------------------ Startseite */
let chosen = [], homeData = null, project = null;

function showFiles() {
  $("files").replaceChildren(...chosen.map((p, i) => el("li", {}, el("span", { title: p }, p.split(/[\\/]/).pop()),
    el("button", { class: "ghost", type: "button", onclick: () => { chosen.splice(i, 1); showFiles(); } }, "Entfernen"))));
  $("files").hidden = !chosen.length; $("drop-title").textContent = chosen.length ? "Noch ein Video dazu" : "Video hierher ziehen";
  $("start").disabled = !idea && !chosen.length;
}
let idea = false;
const HINTS = { film: $("wish").placeholder, idea: "Ein Video über die fünf verrücktesten Karts: erst ein großer Titel, dann eine Rangliste mit einem Satz zu jedem Kart, am Ende ein Duell zwischen Platz 1 und 2. Etwa 40 Sekunden, mit Musik." };
function mode(on) {
  idea = on; $("mode-idea").setAttribute("aria-selected", on); $("mode-film").setAttribute("aria-selected", !on); $("start-form").classList.toggle("idea", on);
  $("wish-label").textContent = on ? "Worum geht es in dem Video?" : "Dein Auftrag an Claude"; $("wish").placeholder = on ? HINTS.idea : HINTS.film; $("wish").oninput(); showFiles();
}
$("mode-film").onclick = () => mode(false); $("mode-idea").onclick = () => mode(true);
$("wish").oninput = () => { $("start-note").textContent = idea ? "Claude schreibt, gestaltet und animiert alles selbst. Du brauchst keine Aufnahme. " + payer() : $("wish").value.trim() ? "Claude fängt sofort an. " + payer() : "Ohne Auftrag öffnet sich gleich die Timeline zum Selberschneiden."; };

const payer = () => homeData?.claude?.mode === "lokal" ? "Das läuft auf deinem eigenen Rechner." : homeData?.claude?.mode === "api" ? "Das läuft über deinen API-Schlüssel." : "Das läuft über dein Claude-Konto.";
async function home() { homeData = await api("home"); cards(); }
let drawnCards = "";
function cards() {
  const mark = JSON.stringify(homeData.projects.map(p => [p.id, p.name, homeData.media[p.media]?.ready]));
  if (mark === drawnCards) return;
  drawnCards = mark;
  const box = $("projects");
  $("recent").hidden = !homeData.projects.length;
  box.replaceChildren(...homeData.projects.map(p => {
    const m = homeData.media[p.media];
    const pic = el("i"); if (m && m.ready && m.strip) { pic.style.backgroundImage = `url("${mediaUrl(p.media, "strip")}")`; pic.style.backgroundPosition = "0 0"; pic.style.backgroundSize = "auto 100%"; }
    return el("button", { class: "project", onclick: tryIt(() => open(p.id)) }, pic, el("b", {}, p.name),
      el("small", {}, p.missing ? "Aufnahme fehlt" : new Date(p.made * 1000).toLocaleDateString("de-DE", { day: "numeric", month: "long" })));
  }));
}
/** Aus hineingezogenen Dateien Pfade machen: erst suchen, sonst in den Cut-Pilot-Ordner kopieren. */
async function resolveFile(file, say) {
  say(`${file.name} wird gesucht …`);
  const found = await api("find", { name: file.name, size: file.size });
  if (found.path) return found.path;
  return new Promise((ok, no) => {
    const x = new XMLHttpRequest();
    x.open("POST", "/api/upload?name=" + encodeURIComponent(file.name));
    x.setRequestHeader("X-Cut-Pilot", KEY);
    x.upload.onprogress = e => say(`${file.name} wird kopiert, ${Math.round(100 * e.loaded / e.total)} %`);
    x.onload = () => { let d = {}; try { d = JSON.parse(x.responseText); } catch { /* unten */ } x.status === 200 ? ok(d.path) : no(new Error(d.error || "Kopieren fehlgeschlagen.")); };
    x.onerror = () => no(new Error("Kopieren fehlgeschlagen."));
    x.send(file);
  });
}
const dropText = t => { $("drop-info").textContent = t; };
async function takeFiles(list) {
  for (const f of list) {
    const path = await resolveFile(f, t => project ? toast(t) : dropText(t));
    if (project) await addFile(path); else if (!chosen.includes(path)) chosen.push(path);
  }
  dropText("oder klicken und auswählen"); showFiles();
}
let dragDepth = 0;
addEventListener("dragenter", e => { if ([...e.dataTransfer.types].includes("Files")) { dragDepth++; $("veil").hidden = false; document.body.classList.add("over"); } });
addEventListener("dragleave", () => { if (--dragDepth <= 0) { dragDepth = 0; $("veil").hidden = true; document.body.classList.remove("over"); } });
addEventListener("dragover", e => e.preventDefault());
addEventListener("drop", tryIt(async e => {
  e.preventDefault(); dragDepth = 0; $("veil").hidden = true; document.body.classList.remove("over");
  if (e.dataTransfer.files.length) await takeFiles([...e.dataTransfer.files]);
}));
document.querySelector(".load").classList.add("film-only");
$("drop").onclick = tryIt(async () => { const { paths } = await api("pick"); for (const p of paths) if (!chosen.includes(p)) chosen.push(p); showFiles(); });
$("start-form").onsubmit = tryIt(async e => {
  e.preventDefault();
  $("start").disabled = true; $("start").textContent = "Wird vorbereitet …";
  try {
    const made = await api("create", { files: idea ? [] : chosen, idea, format: new FormData(e.target).get("format"), wish: $("wish").value, model: $("model-start").value });
    chosen = []; $("wish").value = "";
    mode(false); await open(made.project);
  } finally { $("start").textContent = "Los geht’s"; showFiles(); }
});

/* ------------------------------------------------------------ Einstellungen */
async function settings() {
  const box = $("dialog-body");
  const draw = async () => {
    const d = homeData = await api("home"), c = d.claude, paid = c?.mode === "api", local = c?.mode === "lokal", models = local ? (await api("local")).models : null;
    const line = (title, small, right) => el("div", { class: "setting" }, el("span", {}, title, small && el("small", {}, small)), right);
    box.replaceChildren(...[el("h2", {}, "Einstellungen"),
      seg("Wer die Arbeit macht", c?.mode || "abo", [["abo", "Claude-Abo"], ["api", "API-Schlüssel"], ["lokal", "Lokale KI"]], tryIt(async v => { if (v === "api" && !c?.key) { keyOpen = "claude"; return draw(); } await api("settings", { claude: v }); draw(); })),
      local && line("Adresse", "Ollama läuft meist unter http://localhost:11434, LM Studio unter http://localhost:1234.", (() => { const i = el("input", { type: "text", value: c.local_url, "aria-label": "Adresse der lokalen KI", spellcheck: "false", onchange: tryIt(async () => { await api("settings", { local_url: i.value, local_model: "" }); draw(); }) }); return i; })()),
      local && (models?.length ? line("Modell", "Am besten eins mit „tools“ und mindestens 64k Kontextlänge. Kleine Modelle machen mehr Fehler als Claude. Modelle mit „cloud“ im Namen laufen im Internet.", (() => { const i = el("select", { "aria-label": "Lokales Modell", onchange: tryIt(async () => { await api("settings", { local_model: i.value }); toast("Gespeichert."); }) }, ...models.map(m => el("option", { value: m }, m))); i.value = c.local_model; return i; })()) : el("p", { class: "note" }, models ? "Dort ist noch kein Modell installiert. Mit Ollama zum Beispiel: ollama pull qwen3.5" : "Unter dieser Adresse antwortet niemand. Ollama gibt es auf ollama.com, danach hier auf Neu prüfen klicken.")),
      (paid || c?.key || keyOpen === "claude") && line("Claude-API", c?.key ? "Schlüssel ist gespeichert, nur auf diesem Rechner. Abgerechnet wird direkt bei Anthropic." : "Den Schlüssel bekommst du auf platform.claude.com. Er bleibt nur auf diesem Rechner.",
        c?.key ? el("button", { class: "ghost", onclick: tryIt(async () => { await api("key", { kind: "claude", value: "" }); draw(); }) }, "Entfernen") : keyField("claude", draw)),
      paid && line("Höchstens pro Auftrag", "In Dollar. Danach hält Claude an.", (() => { const i = el("input", { type: "number", min: .5, max: 100, step: .5, value: String(c.limit), "aria-label": "Höchstens pro Auftrag in Dollar", style: { width: "84px" }, onchange: tryIt(async () => { await api("settings", { limit: +i.value || 5 }); toast("Gespeichert."); }) }); return i; })()),
      !paid && !local && line("Claude-Konto", !c ? "wird geprüft …" : !c.found ? "Claude Code ist nicht installiert (claude.com/claude-code)" : c.login ? "Angemeldet. Aufträge zählen zu deinem Claude-Guthaben." : c.login === null ? "Lässt sich nicht prüfen. Vielleicht hilft claude update." : "Nicht angemeldet",
        c && c.login ? el("b", { class: "good" }, "Verbunden") : c && c.found ? el("button", { onclick: tryIt(async () => { await api("login"); toast("Melde dich im Browser an. Danach hier auf Neu prüfen."); }) }, "Anmelden") : null),
      (paid || local) && c && !c.found && el("p", { class: "note" }, "Auch dafür braucht Cut Pilot das Programm Claude Code (claude.com/claude-code). Es führt die Aufträge aus."),
      line("ElevenLabs", d.eleven.key ? "Verbunden. Sounds, Musik und Stimmen kosten Credits von deinem ElevenLabs-Konto." : "Für die Soundbibliothek, eigene Musik und Stimmen. Den Schlüssel erstellst du auf elevenlabs.io unter Developers.",
        d.eleven.key ? el("button", { class: "ghost", onclick: tryIt(async () => { await api("key", { kind: "elevenlabs", value: "" }); shelf = null; draw(); }) }, "Trennen") : keyOpen === "elevenlabs" ? keyField("elevenlabs", draw) : el("button", { onclick: () => { keyOpen = "elevenlabs"; draw(); } }, "Verbinden")),
      d.eleven.key && el("div", { class: "setting" }, check("Claude darf ElevenLabs-Guthaben benutzen, wenn ich im Chat zustimme", d.eleven.claude, tryIt(v => api("settings", { claude_elevenlabs: v })))),
      ...Object.entries(d.names).map(([k, name]) => line(name, { sprache: "Für Untertitel, Pausen und Aufträge wie „nimm die lustigen Stellen“. Etwa 500 MB.", bild: "Etwa 200 MB.", ton: "Etwa 100 MB.", modelle: "Für 3D-Schrift und eigene Modelle. Klein." }[k],
        !d.parts ? el("span", {}) : d.parts[k] ? el("b", { class: "good" }, "Bereit") : el("button", { disabled: !!(d.job && d.job.running), onclick: tryIt(async () => { await api("setup", { part: k }); draw(); }) }, "Installieren"))),
      d.job && el("p", { class: "note" }, d.job.running ? `${d.job.title} … Das kann ein paar Minuten dauern.` : d.job.error ? `Hat nicht geklappt: ${d.job.error}` : "Fertig."),
      el("div", { class: "actions" }, el("button", { class: "ghost", onclick: async () => { await api("look"); setTimeout(draw, 3500); toast("Wird neu geprüft."); } }, "Neu prüfen"), el("button", { onclick: () => $("dialog").close() }, "Schließen"))].filter(Boolean));
  };
  await draw(); $("dialog").showModal();
  const again = setInterval(() => $("dialog").open && box.querySelector("h2")?.textContent === "Einstellungen" && !box.contains(document.activeElement) ? draw().catch(() => {}) : clearInterval(again), 3000);
}
$("settings-open").onclick = tryIt(() => { keyOpen = null; return settings(); });
let keyOpen = null;
/** Der Schluessel geht nur an den Dienst auf diesem Rechner, das Feld wird danach geleert. */
function keyField(kind, draw) {
  const i = el("input", { type: "password", autocomplete: "off", spellcheck: "false", "aria-label": "Schlüssel", placeholder: "Schlüssel einfügen" }), b = el("button", { type: "button" }, "Speichern");
  b.onclick = tryIt(async () => { b.disabled = true; b.textContent = "Wird geprüft …"; try { await api("key", { kind, value: i.value }); i.value = ""; keyOpen = null; shelf = null; toast("Verbunden."); await draw(); } finally { b.disabled = false; b.textContent = "Speichern"; } });
  i.onkeydown = e => { if (e.key === "Enter") b.click(); };
  return el("div", { class: "keyfield" }, i, b);
}

/* ------------------------------------------------------------ Projekt */
let view = null, version = -1, picked = [], media = {}, now = 0, playing = false, scale = 40, tab = "medien", busy = false, lastJob = null, soundNames = {};
const isPicked = (k, n) => picked.some(p => p[0] === k && p[1] === n);
const itemOf = ([k, n]) => k === "music" ? view.music : view[k]?.[n];

async function open(id) {
  if (!homeData) homeData = await api("home");
  soundNames = homeData.sounds;
  project = id; version = -1; view = null; sceneForm = null; tileSet = null; tileWait = ""; picked = []; now = 0; scale = 0; lastJob = null; tab = "medien"; media = {};
  $("log").replaceChildren(); $("home").hidden = true; $("editor").hidden = false;
  await poll(true);
}
async function close() {
  pause(); project = null; view = null; players.clear();
  $("editor").hidden = true; $("home").hidden = false; await home();
}
$("back").onclick = tryIt(close);

function wantedMedia() {
  if (!view) return [];
  return [...new Set([...view.segments, ...view.overlays, ...view.sounds, view.music || {}].map(x => x.media).filter(Boolean))];
}
let polling = false;
async function poll(first) {
  if (!project || polling) return;
  polling = true;
  try {
    const id = project, s = await api("state", { project: id, version, media: wantedMedia() });
    if (project !== id) return;
    let redraw = false;
    for (const [k, m] of Object.entries(s.media)) { if (!media[k] || media[k].ready !== m.ready) redraw = true; media[k] = m; }
    const was = busy; busy = !!s.claude;
    if (s.view !== undefined) {
      version = s.version;
      if (s.view) view = s.view;
      picked = picked.filter(p => itemOf(p)); now = Math.min(now, view ? view.duration : 0);
      $("undo").disabled = !s.undo || busy; $("redo").disabled = !s.redo || busy;
      if (document.activeElement !== $("name")) $("name").value = s.name;
      drawLog(s.messages); problem(s.problem); redraw = true;
      if (scale === 0 || view && +$("zoom").value === 0) fitScale();
    }
    if (was !== busy) { $("undo").disabled = $("redo").disabled = busy; redraw = true; if (first) version = -1; }
    working(s.claude); job(s.job);
    if (redraw && view) { drawTimeline(); if (!editing()) drawPanel(); players.refresh(); paint(); }
    if (redraw && first) setTimeout(() => poll(), 150);
  } catch (e) { if (first) toast(e.message, true); else $("view-note").textContent = e.message; }
  finally { polling = false; }
}
const showModel = () => { const m = homeData?.claude; for (const id of ["model", "model-start"]) $(id).hidden = m?.mode === "lokal"; };
setInterval(() => { showModel(); if (project) poll(); else api("home").then(d => { homeData = d; cards(); }).catch(() => {}); }, 900);
const editing = () => $("panel").contains(document.activeElement) && /INPUT|TEXTAREA/.test(document.activeElement.tagName) && document.activeElement.type !== "range" && document.activeElement.type !== "checkbox";

function problem(text) {
  const p = $("problem"); p.hidden = !text;
  if (text) p.replaceChildren(el("span", {}, `Der Schnitt hat einen Fehler, du siehst den letzten guten Stand: ${text}`),
    el("button", { onclick: tryIt(() => send(`Der Plan hat diesen Fehler, bitte beheben: ${text}`)) }, "Claude beheben lassen"));
}
async function edit(op, keep) {
  if (busy) { toast("Claude arbeitet gerade am Schnitt.", true); drawTimeline(); return; }
  try {
    const r = await api("edit", { project, op });
    if (!keep) picked = r.picked ? [r.picked] : [];
    await force();
  } catch (e) { toast(e.message, true); drawTimeline(); drawPanel(); paint(); }
}
async function force() { while (polling) await new Promise(r => setTimeout(r, 15)); await poll(); }
$("undo").onclick = tryIt(async () => { await api("undo", { project }); await force(); });
$("redo").onclick = tryIt(async () => { await api("redo", { project }); await force(); });
$("name").onchange = tryIt(() => api("rename", { project, name: $("name").value }));
async function addFile(path, how) {
  const last = picked.find(p => p[0] === "segments");
  const r = await api("add", { project, path, how, at: now, after: last ? last[1] : undefined });
  if (r.picked) picked = [r.picked];
  await force();
}

/* ------------------------------------------------------------ Chat */
function rich(text) {
  const out = [], add = (box, line) => { for (const part of line.split(/(\*\*[^*]+\*\*|`[^`]+`)/)) box.append(/^\*\*/.test(part) ? el("strong", {}, part.slice(2, -2)) : /^`/.test(part) ? part.slice(1, -1) : part); return box; };
  let list = null;
  for (const line of text.split("\n")) {
    const m = line.match(/^\s*(?:[-*•]|\d+\.)\s+(.*)/);
    if (m) { if (!list) out.push(list = el("ul")); list.append(add(el("li"), m[1])); }
    else { list = null; if (line.trim()) out.push(add(el("p"), line.replace(/^#+\s*/, ""))); }
  }
  return out;
}
const IDEAS = ["Schneide lange Pausen und Ähms raus.", "Mach einen Short aus dem besten Moment.", "Zoome auf meine Facecam, wenn ich mich erschrecke.", "Mach Untertitel dazu."];
function drawLog(messages) {
  const log = $("log"), low = log.scrollHeight - log.scrollTop - log.clientHeight < 60;
  log.replaceChildren(...messages.map(m => {
    const box = el("div", { class: "msg " + m.who }, ...(m.who === "du" ? [m.text] : rich(m.text)));
    if (m.cost !== undefined) box.append(el("small", { title: "Zum Vergleichen, wie viel ein Auftrag verbraucht" }, `${m.paid === false ? "Verbrauch wie" : "etwa"} ${m.cost.toLocaleString("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: m.cost < .1 ? 3 : 2 })} $${m.paid === false ? " über die API, zählt zu deinem Abo" : ""}`));
    if (m.fix) box.append(el("button", { onclick: tryIt(() => send("Bitte behebe den Fehler im Plan.")) }, "Claude beheben lassen"));
    return box;
  }));
  if (!messages.length) log.append(el("p", { class: "hint", style: { color: "var(--dim)" } }, "Sag Claude, was er schneiden soll. Klickst du vorher etwas in der Timeline an, weiß er, was du meinst."),
    el("div", { class: "ideas" }, ...IDEAS.map(t => el("button", { onclick: () => { $("say").value = t; $("say").focus(); } }, t))));
  if (low || messages.length < 3) log.scrollTop = log.scrollHeight;
}
function working(c) {
  $("working").hidden = !c; $("lock").hidden = !c; $("timeline").classList.toggle("locked", !!c); $("send").disabled = !!c;
  if (c) { const s = Math.round(Date.now() / 1000 - c.since); $("working-text").textContent = `Claude ${c.now || "arbeitet"} (${s < 60 ? s + " s" : Math.floor(s / 60) + " min"})`; }
}
async function send(text) {
  await api("chat", { project, text, picked, head: now, model: $("model").value });
  $("say").value = ""; await force(); $("log").scrollTop = $("log").scrollHeight;
}
$("ask").onsubmit = tryIt(async e => { e.preventDefault(); if ($("say").value.trim()) await send($("say").value); });
$("say").onkeydown = e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("ask").requestSubmit(); } };
$("stop").onclick = tryIt(() => api("stop", { project }));
const nameOf = ([k, n]) => {
  const o = itemOf([k, n]); if (!o) return "";
  return k === "segments" ? `Clip ${n + 1}` : k === "music" ? "Musik" : k === "texts" ? `Text „${String(o.text || o.shape || "").slice(0, 24)}“` : `${k === "sounds" ? "Ton" : "Ebene"} „${label(k, o)}“`;
};
function label(k, o) {
  if (k === "texts") return String(o.text ?? (o.count ? o.count.join(" → ") : { arrow: "Pfeil", circle: "Kreis", rect: "Kasten" }[o.shape] || ""));
  if (o.sfx) return o.sfx.slice(4);
  if (o.scene) return homeData.scenes.find(x => x.id === o.scene.vorlage)?.name || "Szene";
  const s = String(o.name || "").match(/^(?:sound|musik|stimme)-(.*)-[0-9a-f]{8}\.mp3$/); if (s) return s[1].replace(/-/g, " ");
  const m = String(o.name || "").match(/^3d-(.*)-\d+\.mov$/);
  return m ? "3D " + m[1].replace(/-/g, " ") : o.name || "";
}
function drawChip() {
  $("chip").hidden = !picked.length;
  $("chip-text").textContent = picked.length > 2 ? `${picked.length} Elemente ausgewählt` : picked.map(nameOf).join(" und ");
}
$("chip-off").onclick = () => select([]);

/* ------------------------------------------------------------ Bauen */
function job(j) {
  $("job").hidden = !(j && j.running); $("export").disabled = $("exact").disabled = !!(j && j.running);
  if (j && j.running) { $("job-text").textContent = j.note ? `${j.title}: ${j.note}` : j.title; $("job-part").style.width = `${Math.max(3, j.part * 100)}%`; }
  if (lastJob && lastJob.running && j && !j.running) {
    if (j.error) toast(j.error, true);
    else if (j.show) result(j);
    else toast("Fertig.");
  }
  lastJob = j;
}
function result(j) {
  pause();
  const v = el("video", { src: `/result?id=${j.show}&k=${KEY}`, controls: true, autoplay: true });
  $("dialog-body").replaceChildren(el("h2", {}, j.result.final ? "Dein Video ist fertig" : "Genaue Vorschau"), v,
    el("div", { class: "actions" }, j.result.final && el("button", { class: "main", onclick: tryIt(() => api("show", { id: j.show })) }, "Im Ordner zeigen"), el("button", { onclick: () => $("dialog").close() }, "Schließen")));
  $("dialog").showModal();
}
$("dialog").onclose = () => { if (view && project) drawPanel(); $("dialog-body").querySelector("video")?.pause(); $("dialog-body").replaceChildren(); };
$("exact").onclick = tryIt(async () => { await api("render", { project, final: false }); await force(); });
$("export").onclick = tryIt(async () => { await api("render", { project, final: true }); await force(); });
$("job-stop").onclick = tryIt(() => api("cancel", { project }));

/* ------------------------------------------------------------ Vorschau */
const canvas = $("view"), under = document.createElement("canvas"); let g = canvas.getContext("2d");
const EASE = { smooth: p => p * p * (3 - 2 * p), linear: p => p, fast_start: p => 1 - (1 - p) ** 2, snap: () => 0 };
function along(keys, name, t, d) {
  if (!keys || !keys.length) return d;
  if (t <= keys[0].t) return keys[0][name] ?? d;
  for (let i = 0; i + 1 < keys.length; i++) {
    const a = keys[i], b = keys[i + 1];
    if (t < b.t) return a[name] + (b[name] - a[name]) * (EASE[b.ease] || EASE.smooth)((t - a.t) / (b.t - a.t));
  }
  return keys.at(-1)[name] ?? d;
}
const segmentAt = t => { let k = 0; view.segments.forEach((s, i) => { if (t >= s.at - 1e-4) k = i; }); return k; };

/** Zwei Videos im Wechsel: Das naechste ist schon geladen, wenn der Schnitt kommt. */
const players = {
  deck: [], over: new Map(), sounds: new Map(), images: new Map(),
  clear() { for (const v of [...this.deck, ...this.over.values(), ...this.sounds.values()]) { v.pause(); v.removeAttribute("src"); v.load(); } this.deck = []; this.over.clear(); this.sounds.clear(); this.images.clear(); },
  refresh() { this.deck.forEach(v => { v._seg = null; }); for (const [k, v] of this.over) if (!view.overlays[k] || view.overlays[k].media !== v._id) { v.pause(); this.over.delete(k); } for (const [k, v] of this.sounds) { const o = k === "music" ? view.music : view.sounds[k]; if (!o || o.media !== v._id) { v.pause(); this.sounds.delete(k); } } },
  image(id) { let i = this.images.get(id); if (!i && media[id]?.ready) { i = new Image(); i.onload = paint; i.src = mediaUrl(id); this.images.set(id, i); } return i; },
  load(v, seg, time) {
    if (v._id !== seg.media) { v.src = mediaUrl(seg.media); v._id = seg.media; }
    if (Math.abs(v.currentTime - time) > 0.03) v.currentTime = time;
  },
  main(k, inside) {
    const seg = view.segments[k];
    if (seg.kind !== "video" || !media[seg.media]?.ready) return null;
    while (this.deck.length < 2) { const v = el("video", { preload: "auto", playsInline: true }); v.addEventListener("seeked", paint); v.addEventListener("loadeddata", paint); this.deck.push(v); }
    let v = this.deck.find(x => x._seg === k);
    const want = seg.freeze ? seg.start : seg.reverse ? seg.end - inside * seg.speed : seg.start + inside * seg.speed;
    if (!v) { v = this.deck.find(x => x !== this.on) || this.deck[0]; v._seg = k; this.load(v, seg, want); }
    if (this.on !== v) { if (!(this.on && seg.overlap && this.on._seg === k - 1)) this.on?.pause(); this.on = v; }
    v.playbackRate = clamp(seg.speed, 0.1, 16); v.volume = seg.volume === null ? 0 : loudness(seg.volume); v.muted = seg.volume === null;
    const still = seg.freeze || seg.reverse;
    if (playing && !still) { if (v.paused) v.play().catch(() => {}); } else { if (!v.paused) v.pause(); if (Math.abs(v.currentTime - want) > 0.04 && !v.seeking) v.currentTime = want; }
    const next = view.segments[k + 1];
    if (playing && next && next.kind === "video" && next.media && media[next.media]?.ready) {
      const w = this.deck.find(x => x !== v);
      if (w._seg !== k + 1 && seg.length - inside < 4) { w.pause(); w._seg = k + 1; this.load(w, next, next.reverse ? next.end : next.start); }
    }
    return v;
  },
  /** Der alte Clip laeuft waehrend eines Uebergangs weiter. */
  before(k, inside) {
    const seg = view.segments[k]; if (seg.kind === "image") return this.image(seg.media); if (seg.kind !== "video" || !media[seg.media]?.ready) return null;
    const v = this.deck.find(x => x !== this.on); if (!v) return null;
    const want = Math.min(seg.end - .02, seg.freeze ? seg.start : seg.reverse ? seg.end - inside * seg.speed : seg.start + inside * seg.speed);
    if (v._seg !== k) { v._seg = k; this.load(v, seg, want); }
    if (playing && !seg.freeze && !seg.reverse) { v.playbackRate = clamp(seg.speed, .1, 16); v.volume = 0; if (v.paused) v.play().catch(() => {}); } else { v.pause(); if (Math.abs(v.currentTime - want) > .04 && !v.seeking) v.currentTime = want; }
    return v;
  },
  overlay(i, o) {
    if (!media[o.media]?.ready) return null;
    if (media[o.media].kind === "bild") return this.image(o.media);
    let v = this.over.get(i);
    if (!v) { v = el("video", { preload: "auto", muted: true, playsInline: true, src: mediaUrl(o.media) }); v._id = o.media; v.addEventListener("seeked", paint); v.addEventListener("loadeddata", paint); this.over.set(i, v); }
    const long = media[o.media].duration || 1; let want = (o.start || 0) + now - o.at; if (o.loop) want %= long;
    if (playing) { if (v.paused) v.play().catch(() => {}); if (Math.abs(v.currentTime - want) > 0.25) v.currentTime = want; } else { v.pause(); if (Math.abs(v.currentTime - want) > 0.03 && !v.seeking) v.currentTime = Math.min(want, long - 0.03); }
    return v;
  },
  audio() {
    const all = [...view.sounds.map((o, i) => [i, o]), ...(view.music ? [["music", { ...view.music, at: 0, end: view.duration, loop: true }]] : [])];
    for (const [k, o] of all) {
      let a = this.sounds.get(k); const on = playing && now >= o.at && now < o.end && media[o.media]?.ready;
      if (!on) { a?.pause(); continue; }
      if (!a) { a = el("audio", { preload: "auto", src: mediaUrl(o.media) }); a._id = o.media; this.sounds.set(k, a); }
      const long = media[o.media].duration || 1; let want = (o.start || 0) + (now - o.at) * (o.speed || 1); if (o.loop) want = (o.start || 0) + (want - (o.start || 0)) % Math.max(0.5, long - (o.start || 0));
      a.volume = loudness(o.volume_db); a.playbackRate = o.speed || 1;
      if (Math.abs(a.currentTime - want) > 0.25) a.currentTime = want;
      if (a.paused) a.play().catch(() => {});
    }
  },
  hush() { for (const v of [...this.deck, ...this.over.values(), ...this.sounds.values()]) v.pause(); }
};

function cover(src, sw, sh, sx, sy, dx, dy, dw, dh, cx, cy) {
  // Ausschnitt so waehlen, dass das Ziel ganz gefuellt ist
  const z = Math.max(dw / sw, dh / sh), w = dw / z, h = dh / z;
  g.drawImage(src, sx + clamp(sw * cx - w / 2, 0, sw - w), sy + clamp(sh * cy - h / 2, 0, sh - h), w, h, dx, dy, dw, dh);
}
function filterOf(effects, t) {
  const out = [];
  for (const e of effects || []) {
    if (t < (e.from ?? 0) || t > (e.to ?? 1e9)) continue;
    const s = e.strength ?? 0.5;
    if (e.type === "black_white") out.push("grayscale(1)"); else if (e.type === "sepia") out.push("sepia(1)"); else if (e.type === "invert") out.push("invert(1)");
    else if (e.type === "blur") out.push(`blur(${(s * canvas.height / 40).toFixed(1)}px)`);
    else if (e.type === "color") out.push(`brightness(${1 + (e.brightness || 0)}) contrast(${e.contrast ?? 1}) saturate(${e.saturation ?? 1})`);
    else if (e.type === "glow" || e.type === "dream") out.push(`brightness(${1 + s * .25}) saturate(1.15)`);
    else if (e.type === "rainbow") out.push(`hue-rotate(${(t * (e.speed ?? .4) * 360) % 360}deg) saturate(1.4)`);
    else if (e.type === "duotone" && s > .8 || e.type === "night_vision" || e.type === "handheld" || e.type === "film") out.push(e.type === "film" ? "sepia(.8)" : "grayscale(1)");
    else if (e.type === "comic" || e.type === "posterize" || e.type === "oil") out.push("saturate(1.5) contrast(1.25)");
    else if (e.type === "sketch") out.push("grayscale(1) contrast(2.2) brightness(1.7)"); else if (e.type === "emboss") out.push("grayscale(1) contrast(1.6)"); else if (e.type === "heat") out.push("grayscale(1)");
    else if (e.type === "blueprint") out.push("grayscale(1) contrast(1.5)"); else if (e.type === "swap_colors") out.push("hue-rotate(120deg)"); else if (e.type === "vhs") out.push("saturate(.75) contrast(.95)"); else if (e.type === "tilt_shift") out.push("saturate(1.35)");
    else if (e.type === "pulse" && s) out.push(`brightness(${1 + s * .5 * (.5 + .5 * Math.cos(2 * Math.PI * t * (e.bpm ?? 120) / 60)) ** 4})`); else if (e.type === "strobe") out.push(t % .4 < .2 ? `brightness(${1 - s * .55})` : "brightness(1)");
  }
  return out.join(" ") || "none";
}
const active = (effects, type, t) => (effects || []).find(e => e.type === type && t >= (e.from ?? 0) && t <= (e.to ?? 1e9));
/** Was ueber das fertige Clipbild gelegt wird. Angenaehert, damit es in Echtzeit laeuft. */
function finish(effects, t, W, H) {
  const wash = (color, how, a = 1) => { g.save(); g.globalCompositeOperation = how; g.globalAlpha = a; g.fillStyle = color; g.fillRect(0, 0, W, H); g.restore(); };
  const again = (sx, sy, sw, sh, x, y, w, h, fx, fy) => { g.save(); g.translate(x + (fx ? w : 0), y + (fy ? h : 0)); g.scale(fx ? -1 : 1, fy ? -1 : 1); g.drawImage(under, sx, sy, sw, sh, 0, 0, w, h); g.restore(); };
  const copy = () => { under.width = W; under.height = H; under.getContext("2d").drawImage(g.canvas, 0, 0); };
  for (const e of effects) {
    if (t < (e.from ?? 0) || t > (e.to ?? 1e9)) continue; const s = e.strength ?? .5;
    if (e.type === "duotone") { wash(e.light || "#2BE3D2", "multiply", s); wash(e.dark || "#2A0B5E", "lighten", s); } else if (e.type === "night_vision") wash("#2dff50", "multiply"); else if (e.type === "handheld") { wash("#9bbc0f", "multiply"); wash("#0f380f", "lighten"); } else if (e.type === "heat") { wash("#ffb020", "multiply", .9); wash("#2030c0", "lighten", .8); } else if (e.type === "blueprint") { wash("#0b3a8c", "lighten"); wash("#cfe0ff", "multiply"); }
    else if (e.type === "temperature") wash((e.kelvin ?? 5500) < 5500 ? "#ff9a3c" : "#4c8dff", "soft-light", clamp(Math.abs((e.kelvin ?? 5500) - 5500) / 4500, 0, .8));
    else if (e.type === "light_leak") { const q = g.createLinearGradient(0, H, W, 0), p = .5 + .4 * Math.sin(t * .6); q.addColorStop(clamp(p - .3, 0, 1), "transparent"); q.addColorStop(p, "#ff8a2f"); q.addColorStop(clamp(p + .3, 0, 1), "transparent"); wash(q, "screen", s); }
    else if (e.type === "disco") { const q = g.createLinearGradient(0, 0, W * Math.cos(t), H); ["#ff2d95", "#2b5bff", "#19e3c2"].forEach((c, i) => q.addColorStop(i / 2, c)); wash(q, "overlay", s); }
    else if (e.type === "vignette" || e.type === "film") { const q = g.createRadialGradient(W / 2, H / 2, Math.min(W, H) * .3, W / 2, H / 2, Math.hypot(W, H) / 2); q.addColorStop(0, "transparent"); q.addColorStop(1, `rgba(0,0,0,${.35 + .6 * s})`); wash(q, "source-over"); }
    else if (e.type === "scanlines") { g.fillStyle = `rgba(0,0,0,${s})`; const k = Math.max(3, H / 180); for (let y = 0; y < H; y += k) g.fillRect(0, y, W, Math.max(1, k / 3)); }
    else if (e.type === "cinema_bars") { const k = H * (e.size ?? .11); g.fillStyle = "#000"; g.fillRect(0, 0, W, k); g.fillRect(0, H - k, W, k); }
    else if (e.type === "frame") { const k = Math.max(2, H * (e.size ?? .03)); g.strokeStyle = e.color || "#fff"; g.lineWidth = k; g.strokeRect(k / 2, k / 2, W - k, H - k); }
    else if (e.type === "mirror_halves") { copy(); again(0, 0, W / 2, H, W / 2, 0, W / 2, H, true); }
    else if (e.type === "mirror_four") { copy(); for (const [x, y] of [[0, 0], [1, 0], [0, 1], [1, 1]]) again(0, 0, W, H, x * W / 2, y * H / 2, W / 2, H / 2, x, y); }
    else if (e.type === "split_screen" || e.type === "pop_art") { copy(); const n = e.count ?? 2; for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { g.filter = e.type === "pop_art" ? `hue-rotate(${(x + y * 2) * 85}deg) saturate(2)` : "none"; again(0, 0, W, H, x * W / n, y * H / n, W / n, H / n); } g.filter = "none"; }
    else if (e.type === "pixelate") { copy(); const k = Math.max(2, s * H * .05), q = under.getContext("2d"); q.drawImage(g.canvas, 0, 0, W, H, 0, 0, W / k, H / k); g.imageSmoothingEnabled = false; g.drawImage(under, 0, 0, W / k, H / k, 0, 0, W, H); g.imageSmoothingEnabled = true; }
    else if (e.type === "zoom_echo" || e.type === "ghost") { copy(); for (const [z, a] of [[1.09, .4], [1.2, .28]]) { g.globalAlpha = a * s; const w = e.type === "ghost" ? 1 + (z - 1) / 5 : z; g.drawImage(under, W * (1 - w) / 2, H * (1 - w) / 2, W * w, H * w); } g.globalAlpha = 1; }
    else if (e.type === "rgb_split" || e.type === "drift_colors" || e.type === "vhs" || e.type === "glitch" && (t - (e.from ?? 0)) % .27 < .13) { copy(); const k = W * .008 * (.4 + s) * (e.type === "drift_colors" ? 1 + Math.sin(t * 3) : 1); g.save(); g.globalCompositeOperation = "lighten"; g.globalAlpha = .5; g.drawImage(under, k, 0); g.restore(); g.save(); g.globalCompositeOperation = "multiply"; g.globalAlpha = .28; g.drawImage(under, -k, 0); g.restore(); }
    else if (e.type === "wobble") { copy(); const a = .01 + .045 * s, z = 1 + 1.9 * a * Math.max(W / H, H / W); g.save(); g.translate(W / 2, H / 2); g.rotate(a * Math.sin(t * 2.1)); g.scale(z, z); g.drawImage(under, -W / 2, -H / 2); g.restore(); }
  }
}
const front = document.createElement("canvas");
/** Alter Clip liegt schon auf g, der neue in front. p laeuft von 0 bis 1. */
function blend(kind, p, W, H) {
  const put = (x = 0, y = 0) => g.drawImage(front, x, y), clip = f => { g.save(); g.beginPath(); f(); g.clip(); put(); g.restore(); }, soft = EASE.smooth(p);
  const old = () => { under.width = W; under.height = H; under.getContext("2d").drawImage(g.canvas, 0, 0); g.fillStyle = "#000"; g.fillRect(0, 0, W, H); };
  const way = kind.match(/(left|right|up|down)$/)?.[1], dx = { left: 1, right: -1 }[way] || 0, dy = { up: 1, down: -1 }[way] || 0;
  if (/^slide/.test(kind)) { old(); g.drawImage(under, -dx * W * p, -dy * H * p); put(dx * W * (1 - p), dy * H * (1 - p)); }
  else if (/^cover/.test(kind)) put(dx * W * (1 - p), 0); else if (/^reveal/.test(kind)) { old(); put(); g.drawImage(under, -dx * W * p, 0); }
  else if (/^(wipe|smooth)/.test(kind)) clip(() => g.rect(dx > 0 ? W * (1 - p) : 0, dy > 0 ? H * (1 - p) : 0, dx ? W * p : W, dy ? H * p : H));
  else if (kind === "fadeblack" || kind === "fadewhite") { const c = kind === "fadeblack" ? "0,0,0" : "255,255,255"; if (p > .5) put(); g.fillStyle = `rgba(${c},${1 - Math.abs(p - .5) * 2})`; g.fillRect(0, 0, W, H); }
  else if (kind === "circleopen") clip(() => g.arc(W / 2, H / 2, Math.hypot(W, H) / 2 * p, 0, 7)); else if (kind === "circleclose") { old(); put(); g.save(); g.beginPath(); g.arc(W / 2, H / 2, Math.hypot(W, H) / 2 * (1 - p), 0, 7); g.clip(); g.drawImage(under, 0, 0); g.restore(); }
  else if (kind === "circlecrop" || kind === "rectcrop") { old(); const q = Math.abs(1 - 2 * p), src = p < .5 ? under : front; g.save(); g.beginPath(); kind === "circlecrop" ? g.arc(W / 2, H / 2, Math.hypot(W, H) / 2 * q, 0, 7) : g.rect(W * (1 - q) / 2, H * (1 - q) / 2, W * q, H * q); g.clip(); g.drawImage(src, 0, 0); g.restore(); }
  else if (kind === "vertopen") clip(() => g.rect(W * (1 - p) / 2, 0, W * p, H)); else if (kind === "horzopen") clip(() => g.rect(0, H * (1 - p) / 2, W, H * p));
  else if (kind === "radial") clip(() => { g.moveTo(W / 2, H / 2); g.arc(W / 2, H / 2, W + H, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * p); });
  else if (kind === "diagtl" || kind === "diagbr") clip(() => { const k = (W + H) * p; kind === "diagbr" ? (g.moveTo(0, 0), g.lineTo(k, 0), g.lineTo(0, k)) : (g.moveTo(W, H), g.lineTo(W - k, H), g.lineTo(W, H - k)); });
  else if (kind === "squeezeh" || kind === "squeezev") { old(); put(); const w = kind === "squeezev" ? W * (1 - p) : W, h = kind === "squeezeh" ? H * (1 - p) : H; g.drawImage(under, (W - w) / 2, (H - h) / 2, w, h); }
  else if (kind === "zoomin") { old(); const z = 1 + soft * 1.6; g.drawImage(under, W * (1 - z) / 2, H * (1 - z) / 2, W * z, H * z); g.globalAlpha = soft; put(); g.globalAlpha = 1; }
  else { g.globalAlpha = p; put(); g.globalAlpha = 1; }
}
let boxes = [], drag = null, aiming = null;

function paint() {
  if (!view) return;
  const [vw, vh] = view.size, k = Math.min(960 / vw, 960 / vh), W = Math.round(vw * k), H = Math.round(vh * k);
  if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; canvas.style.aspectRatio = `${W}/${H}`; }
  canvas.style.width = `min(100cqw - 28px, (100cqh - 28px) * ${W / H})`;
  g.setTransform(1, 0, 0, 1, 0, 0); g.filter = "none"; g.globalAlpha = 1; g.fillStyle = "#000"; g.fillRect(0, 0, W, H);
  const n = segmentAt(now), seg = view.segments[n], t = clamp(now - seg.at, 0, seg.length);
  let note = "";
  boxes = [];
  const mix = n && seg.overlap ? seg.overlap / view.fps : 0, main = g;
  if (mix && t < mix) { // erst der alte Clip, dann der neue auf eigener Flaeche
    const last = view.segments[n - 1], inside = last.length - mix + t; players.main(n, t); const src = last.kind === "background" ? null : players.before(n - 1, inside), sw = src && (src.videoWidth || src.naturalWidth);
    if (last.kind === "background") { g.fillStyle = last.background; g.fillRect(0, 0, W, H); } else if (sw) { picture(src, sw, src.videoHeight || src.naturalHeight, last, inside, W, H); finish([...(last.effects || []), ...(view.effects || [])], inside, W, H); }
    front.width = W; front.height = H; g = front.getContext("2d"); g.fillStyle = "#000"; g.fillRect(0, 0, W, H);
  } else if (n && players.deck.some(v => v._seg === n - 1 && !v.paused)) players.deck.find(v => v._seg === n - 1).pause();
  if (seg.kind === "background") { g.fillStyle = seg.background; g.fillRect(0, 0, W, H); if (players.on && !players.on.paused) players.on.pause(); }
  else {
    const m = media[seg.media]; const src = seg.kind === "image" ? players.image(seg.media) : players.main(n, t);
    if (seg.kind === "image" && players.on && !players.on.paused) players.on.pause();
    const sw = src && (src.videoWidth || src.naturalWidth), sh = src && (src.videoHeight || src.naturalHeight);
    if (m?.error) note = `Vorschau geht nicht: ${m.error}`;
    else if (!m?.ready) note = `Vorschau wird vorbereitet, ${Math.round((m?.part || 0) * 100)} %`;
    else if (sw) picture(src, sw, sh, seg, t, W, H);
  }
  finish([...(seg.effects || []), ...(view.effects || [])], t, W, H);
  if (g !== main) { g = main; blend(seg.transition?.type || "fade", clamp(t / mix, 0, 1), W, H); }
  const flash = active(seg.effects, "flash", t); if (flash) { g.fillStyle = "#fff"; g.globalAlpha = clamp((flash.strength ?? .7) * (1 - (t - (flash.from ?? 0)) / Math.max(.1, (flash.to ?? 0) - (flash.from ?? 0) || .3)), 0, 1); g.fillRect(0, 0, W, H); g.globalAlpha = 1; }
  const dark = Math.max(seg.fade_in ? 1 - t / seg.fade_in : 0, seg.fade_out ? 1 - (seg.length - t) / seg.fade_out : 0); if (dark > 0) { g.fillStyle = `rgba(0,0,0,${dark})`; g.fillRect(0, 0, W, H); }
  view.overlays.forEach((o, i) => { if (now >= o.at && now < o.end) layer(o, i, W, H); else players.over.get(i)?.pause(); });
  if (seg.text) write({ text: seg.text, size: .065, y: .1 }, 1, W, H);
  view.texts.forEach((o, i) => { if (now >= o.at && now < o.end) textLayer(o, i, W, H); });
  const cap = view.captions.find(c => now >= c.at && now < c.end + .1);
  if (cap) { const st = view.caption_style, tall = H > W; write({ text: st.uppercase ? cap.text.toUpperCase() : cap.text, size: Math.min(st.size || (tall ? .048 : .055), .12 * W / H), color: st.color, outline: st.outline, box: st.box, font: st.font, y: 1 - (st.bottom ?? (tall ? .27 : .07)) - .03 }, 1, W, H); }
  for (const b of boxes) if (isPicked(b.kind, b.n)) { g.strokeStyle = "#22d3c5"; g.lineWidth = 2; g.setLineDash([7, 5]); g.strokeRect(b.x, b.y, b.w, b.h); g.setLineDash([]); }
  if (aiming?.box) { const [x, y, w, h] = aiming.box; g.fillStyle = "rgba(10,4,28,.55)"; g.beginPath(); g.rect(0, 0, W, H); g.rect(x, y, w, h); g.fill("evenodd"); g.strokeStyle = "#2be3d2"; g.lineWidth = 3; g.strokeRect(x, y, w, h); }
  $("view-note").textContent = note; $("time").textContent = clock(now); $("total").textContent = clock(view.duration);
  $("head").style.left = `${now * scale}px`;
}
function picture(src, sw, sh, seg, t, W, H) {
  g.save();
  const shake = active(seg.effects, "shake", t), a = shake ? .012 * (shake.strength ?? .5) : 0;
  const z = along(seg.camera, "zoom", t, 1) * (1 + 2.4 * a), half = .5 / z;
  const cx = clamp(along(seg.camera, "x", t, .5) + a * (Math.sin(t * 71) + Math.sin(t * 113)) / 2, half, 1 - half), cy = clamp(along(seg.camera, "y", t, .5) + a * (Math.sin(t * 89 + 1) + Math.sin(t * 127)) / 2, half, 1 - half);
  g.translate(W / 2, H / 2); g.rotate(along(seg.camera, "rotate", t, 0) * Math.PI / 180); g.scale(z, z); g.translate(-cx * W, -cy * H);
  if (active(seg.effects, "mirror", t)) { g.translate(W, 0); g.scale(-1, 1); }
  g.filter = filterOf([...(seg.effects || []), ...(view.effects || [])], t);
  let zx = 0, zy = 0, zw = sw, zh = sh, fx = seg.follow ? along(seg.follow, "x", t, .5) : seg.x ?? .5, fy = seg.follow ? along(seg.follow, "y", t, .5) : seg.y ?? .5;
  if (seg.zoom > 1) { zw = sw / seg.zoom; zh = sh / seg.zoom; zx = clamp(sw * (seg.x ?? .5) - zw / 2, 0, sw - zw); zy = clamp(sh * (seg.y ?? .5) - zh / 2, 0, sh - zh); if (!seg.follow) fx = fy = .5; }
  const whole = () => { const f = Math.min(W / zw, H / zh), w = zw * f, h = zh * f; g.drawImage(src, zx, zy, zw, zh, (W - w) / 2, (H - h) / 2, w, h); };
  if (seg.layout === "crop") cover(src, zw, zh, zx, zy, 0, 0, W, H, fx, fy);
  else if (seg.layout === "blur") { const f = g.filter; g.filter = `blur(${W / 40}px) brightness(.7)`; cover(src, zw, zh, zx, zy, -W * .05, -H * .05, W * 1.1, H * 1.1, .5, .5); g.filter = f; whole(); }
  else if (seg.layout === "split" && seg.cam) { const c = seg.cam, top = H * seg.cam_height; cover(src, sw * c[2], sh * c[3], sw * c[0], sh * c[1], 0, 0, W, top, .5, .5); cover(src, zw, zh, zx, zy, 0, top, W, H - top, fx, fy); }
  else whole();
  g.filter = "none";
  for (const e of seg.effects || []) if (e.type === "hide" && t >= (e.from ?? 0) && t <= (e.to ?? 1e9)) { const r = e.area || [along(e.path, "x", t, .4), along(e.path, "y", t, .4), along(e.path, "w", t, .2), along(e.path, "h", t, .2)]; g.fillStyle = "#1b1b22"; g.fillRect(r[0] * W, r[1] * H, r[2] * W, r[3] * H); }
  g.restore();
  for (const h of seg.hud || []) { const [ax, ay, aw, ah] = h.area, w = h.width * W, hh = w * (ah * sh) / (aw * sw); g.save(); g.globalAlpha = h.opacity ?? 1; g.beginPath(); if (h.shape === "circle") g.arc(h.x * W, h.y * H, w / 2, 0, 7); else g.roundRect(h.x * W - w / 2, h.y * H - hh / 2, w, hh, h.shape === "rounded" ? w * .08 : 0); g.clip(); g.drawImage(src, ax * sw, ay * sh, aw * sw, ah * sh, h.x * W - w / 2, h.y * H - hh / 2, w, hh); g.restore(); }
}
function entrance(o, name, W, H) {
  const long = o.end - o.at, soft = Math.min(.35, long / 3), inn = clamp((now - o.at) / soft, 0, 1), out = clamp((o.end - now) / soft, 0, 1);
  let x = 0, y = 0, alpha = 1;
  for (const [how, p, s] of [[o.enter ?? name, inn, 1], [o.leave ?? (name === "fade" ? "fade" : "none"), out, 1]]) {
    if (how === "fade") alpha = Math.min(alpha, p);
    const far = 1 - EASE.fast_start(p);
    if (how === "slide_left") x += far * W * s; if (how === "slide_right") x -= far * W * s; if (how === "slide_up") y += far * H * s; if (how === "slide_down") y -= far * H * s;
  }
  return { x, y, alpha, inn };
}
function layer(o, i, W, H) {
  const src = players.overlay(i, o); const sw = src && (src.videoWidth || src.naturalWidth), sh = src && (src.videoHeight || src.naturalHeight);
  if (!sw) return;
  const c = o.crop || [0, 0, 1, 1], m = entrance(o, "none", W, H), t = now - o.at; let w = o.fill ? W : (o.width ?? .3) * W, h = o.fill ? H : w * (sh * c[3]) / (sw * c[2]);
  if (o.shape === "circle") h = w;
  const x = (o.path ? along(o.path, "x", t, .5) : o.x ?? .5) * W + m.x, y = (o.path ? along(o.path, "y", t, .5) : o.y ?? .5) * H + m.y;
  g.save(); g.globalAlpha = (o.opacity ?? 1) * m.alpha; g.translate(o.fill ? W / 2 : x, o.fill ? H / 2 : y); g.rotate((o.rotate || 0) * Math.PI / 180);
  if (o.blend && o.blend !== "normal") g.globalCompositeOperation = { screen: "screen", add: "lighter", multiply: "multiply" }[o.blend];
  if (o.shape === "circle" || o.shape === "rounded") { g.beginPath(); if (o.shape === "circle") g.arc(0, 0, w / 2, 0, 7); else g.roundRect(-w / 2, -h / 2, w, h, Math.min(w, h) * .1); if (o.border) { g.lineWidth = o.border * H * 2; g.strokeStyle = o.border_color || "#fff"; g.stroke(); } g.clip(); }
  cover(src, sw * c[2], sh * c[3], sw * c[0], sh * c[1], -w / 2, -h / 2, w, h, .5, .5);
  g.restore();
  boxes.push({ kind: "overlays", n: i, x: x - w / 2, y: y - h / 2, w, h });
}
const fontScale = {};
function setFont(font, size) {
  // Die Schriftgroesse im fertigen Video zaehlt die ganze Zeilenhoehe
  if (!fontScale[font]) { g.font = `700 100px "${font}", Arial, sans-serif`; const m = g.measureText("Hg"); fontScale[font] = 100 / ((m.fontBoundingBoxAscent + m.fontBoundingBoxDescent) || 115); }
  g.font = `700 ${size * fontScale[font]}px "${font}", Arial, sans-serif`;
}
function write(o, alpha, W, H, grow = 1) {
  const size = (o.size ?? .07) * H, font = o.font || "Arial"; g.save(); setFont(font, size);
  const lines = []; for (const raw of String(o.text ?? "").split("\n")) { let line = ""; for (const w of raw.split(" ")) { const next = line ? line + " " + w : w; if (g.measureText(next).width > W * .94 && line) { lines.push(line); line = w; } else line = next; } lines.push(line); }
  const w = Math.max(...lines.map(l => g.measureText(l).width)), h = lines.length * size, x = (o.x ?? .5) * W + (o.dx || 0), y = (o.y ?? .5) * H + (o.dy || 0);
  g.globalAlpha = alpha; g.translate(x, y); g.rotate((o.rotate || 0) * Math.PI / 180); g.scale(grow, grow); g.textAlign = "center"; g.textBaseline = "middle"; g.lineJoin = "round";
  if (o.box) { g.fillStyle = o.box; g.fillRect(-w / 2 - size * .2, -h / 2 - size * .05, w + size * .4, h + size * .1); }
  lines.forEach((l, i) => { const ly = (i - (lines.length - 1) / 2) * size; if (!o.box) { g.strokeStyle = o.outline || "#000"; g.lineWidth = (o.outline_width ? o.outline_width * H : size * .07) * 2; g.strokeText(l, 0, ly); } g.fillStyle = o.color || "#fff"; g.fillText(l, 0, ly); });
  g.restore(); return { x: x - w / 2 - 6, y: y - h / 2 - 4, w: w + 12, h: h + 8 };
}
function textLayer(o, i, W, H) {
  const anim = o.animation ?? "fade", m = entrance({ at: o.at, end: o.end }, anim, W, H), t = now - o.at; let grow = 1, text = o.text ?? "#";
  if (anim === "pop") grow = t < .12 ? .6 + t / .12 * .5 : t < .2 ? 1.1 - (t - .12) / .8 : 1; if (anim === "stamp") grow = 1 + 1.2 * (1 - clamp(t / .15, 0, 1));
  if (anim === "typewriter") text = text.slice(0, Math.ceil(text.length * clamp(t / Math.max(.3, (o.end - o.at) * .5), 0, 1)));
  if (o.count) text = String(text).replace("#", Math.round(o.count[0] + (o.count[1] - o.count[0]) * clamp(t / (o.end - o.at), 0, 1)));
  const place = o.keys ? { x: along(o.keys, "x", t, .5), y: along(o.keys, "y", t, .5) } : {};
  if (o.shape) return shape({ ...o, ...place }, i, m, W, H);
  boxes.push({ kind: "texts", n: i, ...write({ ...o, ...place, text, dx: m.x, dy: m.y }, m.alpha, W, H, grow) });
}
function shape(o, i, m, W, H) {
  const w = (o.w ?? .2) * W, h = (o.h ?? (o.shape === "arrow" ? .08 : .2)) * H, x = (o.x ?? .5) * W + m.x, y = (o.y ?? .5) * H + m.y;
  g.save(); g.globalAlpha = m.alpha; g.translate(x, y); g.rotate((o.rotate || 0) * Math.PI / 180); g.strokeStyle = g.fillStyle = o.color || "#FF3B30"; g.lineWidth = (o.line ?? .008) * H; g.beginPath();
  if (o.shape === "circle") g.ellipse(0, 0, w / 2, h / 2, 0, 0, 7); else if (o.shape === "rect") g.rect(-w / 2, -h / 2, w, h); else { const s = w / 2, q = h / 2; g.moveTo(-s, -q * .4); g.lineTo(s - q * 1.6, -q * .4); g.lineTo(s - q * 1.6, -q); g.lineTo(s, 0); g.lineTo(s - q * 1.6, q); g.lineTo(s - q * 1.6, q * .4); g.lineTo(-s, q * .4); g.closePath(); }
  o.filled || o.shape === "arrow" ? g.fill() : g.stroke(); g.restore(); boxes.push({ kind: "texts", n: i, x: x - w / 2, y: y - h / 2, w, h });
}

let tick = 0;
function loop(ms) {
  if (!playing) return;
  const dt = Math.min(.1, (ms - tick) / 1000); tick = ms;
  const n = segmentAt(now), seg = view.segments[n], v = players.on; let next = now + dt;
  if (seg.kind === "video" && !seg.freeze && !seg.reverse && v && v._seg === n) {
    const real = seg.at + (v.currentTime - seg.start) / seg.speed;
    next = v.readyState < 3 || v.seeking ? now : Math.abs(real - next) > .08 ? now + clamp(real - now, 0, dt * 2) : next;   // auf das Bild warten, statt vorzulaufen
  } else if (seg.kind === "video" && !media[seg.media]?.ready) next = now;
  now = next;
  if (now >= view.duration - .02) { now = view.duration - .02; pause(); paint(); return; }
  paint(); players.audio(); follow(); requestAnimationFrame(loop);
}
function play() { if (!view) return; if (now >= view.duration - .1) now = 0; playing = true; tick = performance.now(); $("play-icon").setAttribute("d", "M6 4h4v16H6zM14 4h4v16h-4z"); $("play").setAttribute("aria-label", "Anhalten"); requestAnimationFrame(loop); }
function pause() { playing = false; players.hush(); $("play-icon").setAttribute("d", "M7 4v16l13-8z"); $("play").setAttribute("aria-label", "Abspielen"); }
const toggle = () => playing ? (pause(), paint()) : play();
$("play").onclick = toggle;
function seek(t) { now = clamp(t, 0, Math.max(0, view.duration - .02)); players.deck.forEach(v => { if (v._seg !== segmentAt(now)) v._seg = null; }); const v = players.on, seg = view.segments[segmentAt(now)]; if (playing && v && v._seg === segmentAt(now)) v.currentTime = seg.start + (now - seg.at) * seg.speed; paint(); }
function follow() { const s = $("scroll"), x = now * scale; if (x > s.scrollLeft + s.clientWidth - 60 || x < s.scrollLeft) s.scrollLeft = x - 80; }

/* Texte und Ebenen direkt im Bild verschieben */
canvas.onpointerdown = e => {
  if (!view) return;
  if (aiming) return aim(e);
  const r = canvas.getBoundingClientRect(), x = (e.clientX - r.left) * canvas.width / r.width, y = (e.clientY - r.top) * canvas.height / r.height;
  const hit = [...boxes].reverse().find(b => x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + b.h);
  if (!hit) { select([["segments", segmentAt(now)]]); return; }
  select([[hit.kind, hit.n]]); const o = view[hit.kind][hit.n];
  if (!o.raw || busy || o.keys || o.path || o.fill) return;
  pause(); canvas.setPointerCapture(e.pointerId); const from = [o.x ?? .5, o.y ?? .5]; let moved = false;
  canvas.onpointermove = m => { const dx = (m.clientX - e.clientX) / r.width, dy = (m.clientY - e.clientY) / r.height; if (!moved && Math.hypot(m.clientX - e.clientX, m.clientY - e.clientY) < 4) return; moved = true; o.x = clamp(from[0] + dx, -.2, 1.2); o.y = clamp(from[1] + dy, -.2, 1.2); if (Math.abs(o.x - .5) < .012) o.x = .5; if (Math.abs(o.y - .5) < .012) o.y = .5; paint(); };
  canvas.onpointerup = () => { canvas.onpointermove = canvas.onpointerup = null; if (moved) edit({ op: "set", kind: hit.kind, n: hit.n, values: { x: +o.x.toFixed(3), y: +o.y.toFixed(3) } }, true); };
};

/** Zoom auf eine Stelle: Kasten ziehen, im Seitenverhaeltnis des Videos. */
function aimMode(on) { aiming = on ? {} : null; canvas.classList.toggle("aiming", on); $("aim").classList.toggle("on", on); if (on) { pause(); toast("Zieh im Bild einen Kasten um die Stelle, die groß werden soll."); } paint(); }
function aim(e) {
  const r = canvas.getBoundingClientRect(), W = canvas.width, H = canvas.height, at = m => [clamp((m.clientX - r.left) * W / r.width, 0, W), clamp((m.clientY - r.top) * H / r.height, 0, H)], [x0, y0] = at(e);
  canvas.setPointerCapture(e.pointerId);
  canvas.onpointermove = m => { const [x, y] = at(m), w = Math.max(Math.abs(x - x0), Math.abs(y - y0) * W / H, W * .12), h = w * H / W; aiming.box = [clamp(x < x0 ? x0 - w : x0, 0, W - w), clamp(y < y0 ? y0 - h : y0, 0, H - h), Math.min(w, W), Math.min(h, H)]; paint(); };
  canvas.onpointerup = () => {
    canvas.onpointermove = canvas.onpointerup = null; const b = aiming.box; aimMode(false); if (!b) return;
    const n = segmentAt(now), o = view.segments[n], t = clamp(now - o.at, 0, o.length), left = o.length - t; if (!o.raw) return;
    if (o.raw.camera) return toast("Dieser Clip hat schon eine Kamerafahrt. Entferne sie zuerst unter Bewegung.", true); if (left < 1.2) return toast("Hinter dem Abspielkopf ist im Clip zu wenig Platz für den Zoom.", true);
    const hold = Math.min(2, left - 1.05), old = (o.raw.moments || []).filter(m => Math.abs((m.t ?? 0) - t) > hold + 1);
    edit({ op: "set", kind: "segments", n, values: { moments: [...old, { type: "push", t: +t.toFixed(2), hold: +hold.toFixed(2), focus: [b[0] / W, b[1] / H, b[2] / W, b[3] / H].map(v => +v.toFixed(3)) }].sort((a, c) => a.t - c.t) } });
  };
}

/* ------------------------------------------------------------ Zeitleiste */
function fitScale() { const w = $("scroll").clientWidth - 40; scale = view ? Math.max(.5, w / Math.max(1, view.duration)) : 40; zoomTo(0); }
const least = () => Math.max(.5, ($("scroll").clientWidth - 40) / Math.max(1, view.duration));
function setZoom(v, around = now) { const s = $("scroll"), low = least(), x = around * scale - s.scrollLeft; scale = low * (Math.max(240, low * 2) / low) ** (v / 100); zoomTo(v); drawTimeline(); s.scrollLeft = around * scale - x; }
$("zoom").oninput = e => setZoom(+e.target.value);
const zoomTo = v => { $("zoom").value = v; $("zoom").style.setProperty("--p", v + "%"); };
$("scroll").addEventListener("wheel", e => { if (!view) return; if (e.ctrlKey) { e.preventDefault(); const t = (e.clientX - $("lanes").getBoundingClientRect().left) / scale; setZoom(clamp(+$("zoom").value - Math.sign(e.deltaY) * 6, 0, 100), t); } else if (!e.shiftKey && Math.abs(e.deltaY) > Math.abs(e.deltaX) && $("scroll").scrollHeight <= $("scroll").clientHeight + 2) { e.preventDefault(); $("scroll").scrollLeft += e.deltaY; } }, { passive: false });

function lanesOf(items) {
  const ends = [], where = [];
  items.forEach((o, i) => { let k = ends.findIndex(e => e <= o.at + 1e-3); if (k < 0) k = ends.length; ends[k] = o.end; where[i] = k; });
  return { count: Math.max(1, ends.length), where };
}
function drawTimeline() {
  if (!view) return;
  const wide = Math.max($("scroll").clientWidth, view.duration * scale + 120); $("lanes").style.width = `${wide}px`;
  const steps = [.1, .5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800], step = steps.find(s => s * scale >= 62) || 3600, marks = [];
  for (let t = 0; t <= wide / scale && marks.length < 600; t += step) marks.push(el("span", { style: { left: `${t * scale}px` } }, step < 1 ? t.toFixed(1) : `${Math.floor(t / 60)}:${String(Math.round(t % 60)).padStart(2, "0")}`));
  $("ruler").replaceChildren(...marks);
  const rows = [], labels = [], add = (name, h, kids) => { rows.push(el("div", { class: "lane", style: { height: `${h}px` } }, ...kids)); labels.push(el("div", { style: { height: `${h + 3}px` } }, name && icon({ Text: "text", "3D, Bilder": "cube", Video: "video", Ton: "sound", Musik: "music" }[name]), name)); };
  for (const [kind, name] of [["texts", "Text"], ["overlays", "3D, Bilder"]]) {
    const items = view[kind], { count, where } = lanesOf(items);
    for (let k = 0; k < count; k++) add(k ? "" : name, 28, items.map((o, i) => where[i] === k ? clip(kind, i, o.at, o.end, label(kind, o), o) : null).filter(Boolean));
  }
  add("Video", 66, view.segments.map((s, i) => clip("segments", i, s.at, s.at + s.length, s.raw ? String(i + 1) : "Abspann", s)));
  const { count, where } = lanesOf(view.sounds);
  for (let k = 0; k < count; k++) add(k ? "" : "Ton", 28, view.sounds.map((o, i) => where[i] === k ? clip("sounds", i, o.at, o.end, label("sounds", o), o) : null).filter(Boolean));
  add("Musik", 30, view.music ? [clip("music", 0, 0, view.duration, label("music", view.music).replace(/^musik-(\w+)-\d+\.m4a$/, (_, k) => `Eigene Musik, ${k}`), { ...view.music, raw: true })] : []);
  $("rows").replaceChildren(...rows); $("labels").replaceChildren(...labels); $("labels").scrollTop = $("scroll").scrollTop;
  $("head").style.left = `${now * scale}px`; drawChip();
  $("remove").disabled = !picked.length; $("copy").disabled = picked.length !== 1 || picked[0][0] === "music"; 
}
$("scroll").onscroll = () => { $("labels").style.transform = `translateY(${-$("scroll").scrollTop}px)`; };
const FX = { speed: s => s.speed !== 1 && `${+s.speed.toFixed(2)}x`, zoom: s => s.camera && "Zoom", freeze: s => s.freeze && "Standbild", rev: s => s.reverse && "rückwärts", fx: s => (s.effects || []).some(e => !["shake", "flash"].includes(e.type)) && "Effekt", tr: s => s.transition && "Übergang" };
function clip(kind, n, at, end, text, o) {
  const w = Math.max(6, (end - at) * scale), c = el("div", { class: `clip ${kind}${w < 46 ? " slim" : ""}${isPicked(kind, n) ? " on" : ""}${o.raw ? "" : " auto"}`, style: { left: `${at * scale}px`, width: `${w - 1}px` }, tabindex: "0", role: "button", "aria-label": `${kind === "segments" ? "Clip" : ""} ${text}, ${clock(at)}`, title: text });
  const m = media[o.media];
  if (kind === "segments" && m?.ready && m.strip && w > 14) {
    const tile = 54 * m.width / m.height, many = clamp(Math.ceil(w / tile), 1, 150), film = el("div", { class: "film" });
    for (let i = 0; i < many; i++) { const t = o.freeze ? o.start : o.start + (i + .5) / Math.max(many, w / tile) * (o.end - o.start), k = clamp(Math.floor(t / m.every), 0, m.count - 1); film.append(el("i", { style: { width: `${tile}px`, backgroundImage: `url("${mediaUrl(o.media, "strip")}")`, backgroundPosition: `${-k * tile * 60 / 54}px 0`, backgroundSize: `${m.count * tile * 60 / 54}px 100%` } })); }
    c.append(film);
  } else if (kind === "segments" && o.kind === "image" && m?.ready) c.append(el("div", { class: "film" }, el("i", { style: { width: "100%", backgroundImage: `url("${mediaUrl(o.media)}")`, backgroundSize: "auto 100%", backgroundRepeat: "repeat-x" } })));
  if (m?.waves && w > 20 && (kind === "sounds" || kind === "music" || o.volume !== null)) c.append(wave(m.waves, kind === "segments" ? o.start : o.start || 0, kind === "segments" ? o.end : (o.start || 0) + (end - at) * (o.speed || 1), w, kind === "music" ? m.duration : 0));
  c.append(el("b", {}, text));
  if (kind === "segments") { const tags = Object.values(FX).map(f => f(o)).filter(Boolean); if (tags.length && w > 60) c.append(el("span", { class: "fx" }, tags.join(" · "))); }
  if (o.raw && kind !== "music") c.append(el("i", { class: "grip l", "data-g": "l" }), el("i", { class: "grip r", "data-g": "r" }));
  c.onpointerdown = e => grab(e, c, kind, n, o); c.onkeydown = e => { if (e.key === "Enter") select([[kind, n]]); };
  return c;
}
function wave(data, from, to, w, wrap) {
  const c = el("canvas"), x = Math.min(1600, Math.ceil(w)); c.width = x; c.height = 24; const q = c.getContext("2d"); q.fillStyle = "#a8f5ee";
  for (let i = 0; i < x; i += 2) { let t = from + (to - from) * i / x; if (wrap) t %= wrap; const v = data[Math.floor(t * 10)] || 0; if (v) q.fillRect(i, 24 - v * 2.6, 1.4, v * 2.6); }
  return c;
}
function select(list, more) {
  picked = more ? (list.every(p => isPicked(...p)) ? picked.filter(p => !list.some(q => q[0] === p[0] && q[1] === p[1])) : [...picked, ...list]) : list;
  if (picked.length && !(["effekte", "wege", "fahrt"].includes(tab) && picked.length === 1 && picked[0][0] === "segments")) tab = "auswahl"; else if (tab === "auswahl") tab = "medien";
  drawTimeline(); drawPanel(); paint();
}
/** Raster: Abspielkopf und Clipkanten ziehen an. */
function snap(t, skip) {
  const spots = [0, now, view.duration, ...view.segments.flatMap(s => [s.at, s.at + s.length]), ...["texts", "overlays", "sounds"].flatMap(k => view[k].flatMap((o, i) => skip && skip[0] === k && skip[1] === i ? [] : [o.at, o.end]))];
  const best = spots.reduce((a, b) => Math.abs(b - t) < Math.abs(a - t) ? b : a); return Math.abs(best - t) * scale < 8 ? best : t;
}
function grab(e, c, kind, n, o) {
  if (e.button) return;
  e.stopPropagation(); const more = e.shiftKey || e.ctrlKey, grip = e.target.dataset?.g, x0 = e.clientX; let moved = false, dt = 0, to = n;
  if (more) { select([[kind, n]], true); return; }
  const was = isPicked(kind, n) && picked.length === 1;
  if (!was) { picked = [[kind, n]]; if (!(["effekte", "wege", "fahrt"].includes(tab) && kind === "segments")) tab = "auswahl"; document.querySelectorAll(".clip.on").forEach(x => x.classList.remove("on")); c.classList.add("on"); drawChip(); drawPanel(); $("remove").disabled = false; $("copy").disabled = kind === "music"; paint(); }
  if (!o.raw || busy || kind === "music") return;
  c.setPointerCapture(e.pointerId); const at = o.at, end = kind === "segments" ? o.at + o.length : o.end, sp = o.speed || 1, left0 = at * scale, w0 = (end - at) * scale;
  c.onpointermove = m => {
    if (!moved && Math.abs(m.clientX - x0) < 4) return; moved = true; pause(); dt = (m.clientX - x0) / scale;
    if (grip === "r") {
      let stop = snap(end + dt, [kind, n]); let max = 1e9; if (kind === "segments" && o.kind === "video" && !o.freeze) max = at + (o.limit - o.start) / sp; if (kind !== "segments" && kind !== "texts" && o.limit > 0 && !o.loop) max = at + (o.limit - (o.start || 0)) / sp;
      stop = clamp(stop, at + .1, max); dt = stop - end; c.style.width = `${(stop - at) * scale - 1}px`; peek(kind === "segments" ? stop - .03 : null, o, "end", dt);
    } else if (grip === "l") {
      let go = snap(at + dt, [kind, n]); let min = 0; if (kind === "segments") min = o.kind === "video" && !o.freeze ? at - o.start / sp : at; else if (o.limit > 0 && kind !== "texts") min = Math.max(0, at - (o.start || 0) / sp);
      go = clamp(go, min, end - .1); dt = go - at; c.style.left = `${go * scale}px`; c.style.width = `${(end - go) * scale - 1}px`; peek(null, o, "start", dt);
    } else if (kind === "segments") {
      c.style.transform = `translate(${m.clientX - x0}px,-4px)`; c.style.opacity = .75; c.style.zIndex = 5; const mid = (m.clientX - $("lanes").getBoundingClientRect().left) / scale;
      const others = view.segments.map((s, i) => [s, i]).filter(([s, i]) => i !== n && s.raw); to = others.filter(([s]) => s.at + s.length / 2 < mid).length; const next = others[to], edge = next ? next[0].at : others.length ? others.at(-1)[0].at + others.at(-1)[0].length : 0; $("mark").hidden = false; $("mark").style.left = `${edge * scale - 1}px`;
    } else { let go = snap(at + dt, [kind, n]); const tail = snap(end + dt, [kind, n]); if (go === at + dt && tail !== end + dt) go = tail - (end - at); go = clamp(go, 0, view.duration - .1); dt = go - at; c.style.left = `${go * scale}px`; }
  };
  c.onpointerup = () => {
    c.onpointermove = c.onpointerup = null; $("mark").hidden = true;
    if (!moved) { if (was && !grip) seek(clamp((x0 - $("lanes").getBoundingClientRect().left) / scale, 0, view.duration)); return; }
    if (kind === "segments") {
      if (grip === "r") return edit({ op: "trim", n, end: o.kind === "video" && !o.freeze ? o.end + dt * sp : o.length + dt });
      if (grip === "l") return edit(o.kind === "video" && !o.freeze ? { op: "trim", n, start: o.start + dt * sp } : { op: "trim", n, end: o.length - dt });
      return to === n ? drawTimeline() : edit({ op: "move", n, to });
    }
    if (grip === "r") return edit({ op: "place", kind, n, duration: end - at + dt });
    if (grip === "l") return edit({ op: "place", kind, n, at: at + dt, duration: end - at - dt, ...(kind !== "texts" && o.limit > 0 ? { start: (o.start || 0) + dt * sp } : {}) });
    return Math.abs(dt) < .005 ? drawTimeline() : edit({ op: "place", kind, n, at: at + dt });
  };
}
/** Beim Kuerzen das Bild an der neuen Kante zeigen. */
function peek(_, o, side, dt) {
  const v = players.on; if (o.kind !== "video" || !v || v._id !== o.media) return; const t = side === "end" ? o.end + dt * o.speed - .04 : o.start + dt * o.speed; if (!v.seeking) { v._seg = null; v.currentTime = Math.max(0, t); v.onseeked = () => { v.onseeked = null; g.drawImage(v, 0, 0, canvas.width, canvas.height); }; }
}
$("ruler").onpointerdown = e => { const r = $("ruler"); r.setPointerCapture(e.pointerId); const go = m => seek((m.clientX - $("lanes").getBoundingClientRect().left) / scale); go(e); r.onpointermove = go; r.onpointerup = () => { r.onpointermove = null; }; };
$("rows").onpointerdown = e => { if (e.target.classList.contains("lane")) { select([]); seek((e.clientX - $("lanes").getBoundingClientRect().left) / scale); } };

const split = () => { if (!view) return; const n = segmentAt(now); edit({ op: "split", n, t: now - view.segments[n].at }); };
const remove = () => { if (picked.length) { const items = picked.filter(p => p[0] === "music" || itemOf(p)?.raw); if (!items.length) return toast("Das kommt aus dem Look oder einem Effekt. Sag Claude, dass es weg soll.", true); edit({ op: "delete", items }); } };
const twice = () => { if (picked.length === 1 && picked[0][0] !== "music") edit({ op: "duplicate", kind: picked[0][0], n: picked[0][1] }); };
const side = left => { if (!view) return; const n = segmentAt(now), o = view.segments[n], t = now - o.at; if (!o.raw || t < .1 || o.length - t < .1) return toast("Setz den Abspielkopf mitten in den Clip.", true); const film = o.kind === "video" && !o.freeze, back = o.reverse;
  edit(film ? { op: "trim", n, ...(left !== back ? { start: back ? o.end - t * o.speed : o.start + t * o.speed } : { end: back ? o.end - t * o.speed : o.start + t * o.speed }) } : { op: "trim", n, end: left ? o.length - t : t }).then(() => { if (left) seek(o.at); }); };
const still = () => { if (!view) return; const n = segmentAt(now); edit({ op: "freeze", n, t: now - view.segments[n].at }); };
$("cut-left").onclick = () => side(true); $("cut-right").onclick = () => side(false); $("still").onclick = still; $("aim").onclick = () => aimMode(!aiming);
$("split").onclick = split; $("remove").onclick = remove; $("copy").onclick = twice;
addEventListener("keydown", e => {
  if (!project || !view || $("dialog").open || /INPUT|TEXTAREA|SELECT/.test(e.target.tagName) && e.target.type !== "range" && e.target.type !== "checkbox") return;
  const k = e.key.toLowerCase(), c = e.ctrlKey || e.metaKey;
  if (c && k === "z") { e.preventDefault(); (e.shiftKey ? $("redo") : $("undo")).click(); } else if (c && k === "y") { e.preventDefault(); $("redo").click(); } else if (c && k === "d") { e.preventDefault(); twice(); }
  else if (c) return;
  else if (k === " ") { e.preventDefault(); toggle(); } else if (k === "s") split(); else if (k === "q") side(true); else if (k === "w") side(false); else if (k === "f") still(); else if (k === "z") aimMode(!aiming); else if (k === "delete" || k === "backspace") { e.preventDefault(); remove(); }
  else if (k === "arrowleft" || k === "arrowright") { e.preventDefault(); pause(); seek(now + (k === "arrowleft" ? -1 : 1) * (e.shiftKey ? 1 : 1 / view.fps)); } else if (k === "home") seek(0); else if (k === "end") seek(view.duration); else if (k === "escape") aiming ? aimMode(false) : select([]);
});
addEventListener("resize", () => { if (view) { if (scale < least()) fitScale(); drawTimeline(); paint(); } });

/* ------------------------------------------------------------ Werkzeuge links */
const TABS = [["medien", "Medien", "media"], ["szenen", "Szenen", "scene"], ["effekte", "Effekte", "fx"], ["wege", "Übergänge", "trans"], ["fahrt", "Bewegung", "move"], ["text", "Text", "text"], ["ton", "Ton", "sound"], ["drei", "3D", "cube"], ["stil", "Stil", "style"], ["auswahl", "Anpassen", "tune"]];
function drawPanel() {
  if (!view) return;
  if (tab === "auswahl" && !picked.length) tab = "medien";
  $("tabs").replaceChildren(...TABS.filter(([k]) => k !== "auswahl" || picked.length).map(([k, name, sign]) => el("button", { role: "tab", "aria-selected": String(k === tab), onclick: () => { tab = k; drawPanel(); } }, icon(sign), name)));
  const p = $("panel"), top = p.scrollTop; p.replaceChildren(...PANELS[tab]().filter(Boolean)); p.scrollTop = tab === lastTab ? top : 0; lastTab = tab;
}
let lastTab = "";
const set = (kind, n, values) => edit({ op: "set", kind, n, values }, true);
const filled = r => { r.style.setProperty("--p", `${(r.value - r.min) / (r.max - r.min || 1) * 100}%`); return r; };
function knob(name, value, min, max, step, apply, live) {
  const r = el("input", { type: "range", min, max, step, "aria-label": name }), i = el("input", { type: "number", min, max, step, "aria-label": name + " Zahl" }); r.value = i.value = +(+value).toFixed(3); filled(r);
  const go = v => { v = clamp(+v, min, max); if (!Number.isNaN(v)) apply(v); };
  r.oninput = () => { i.value = r.value; filled(r); if (live) { live(+r.value); paint(); } }; r.onchange = () => go(r.value); i.onchange = () => go(i.value);
  return el("div", { class: "knob" }, el("span", {}, name), i, r);
}
const pick = (name, value, options, apply) => { const s = el("select", { onchange: () => apply(s.value) }, ...options.map(([v, t]) => el("option", { value: v }, t))); s.value = value; return el("label", { class: "field" }, el("span", {}, name), s); };
const PALETTE = ["#FFFFFF", "#FFD400", "#22D3C5", "#8F5BFF", "#FF3B5C", "#000000"];
const color = (name, value, apply) => {
  const now = /^#[0-9a-f]{6}$/i.test(value) ? value.toUpperCase() : "#FFFFFF", row = el("div", { class: "swatches", role: "group", "aria-label": name });
  const mark = v => row.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", String(b.title === v.toUpperCase())));
  row.append(...[...new Set([...PALETTE, now])].slice(-7).map(c => el("button", { title: c, "aria-label": c, style: { background: c }, onclick: () => { mark(c); apply(c); } })), el("label", { title: "Eigene Farbe" }, el("input", { type: "color", value: now.toLowerCase(), "aria-label": name + ", eigene Farbe", onchange: e => apply(e.target.value.toUpperCase()) })));
  mark(now); return el("div", { class: "field" }, el("span", {}, name), row);
};
/** Wenige Moeglichkeiten nebeneinander statt in einem Klappmenue. */
const seg = (name, value, options, apply) => { const row = el("div", { class: "seg", role: "group", "aria-label": name }); row.append(...options.map(([v, t]) => el("button", { "aria-pressed": String(v === value), onclick: () => { row.childNodes.forEach(b => b.setAttribute("aria-pressed", "false")); row.childNodes[options.findIndex(o => o[0] === v)].setAttribute("aria-pressed", "true"); apply(v); } }, t))); return el("div", { class: "field" }, el("span", {}, name), row); };
const block = (title, ...kids) => el("div", { class: "block" }, el("h3", {}, title), ...kids);
const check = (name, on, apply) => el("label", { class: "check" }, name, el("input", { type: "checkbox", checked: !!on, onchange: e => apply(e.target.checked) }));
const MOVES = [["none", "Keine"], ["fade", "Einblenden"], ["slide_left", "Von rechts"], ["slide_right", "Von links"], ["slide_up", "Von unten"], ["slide_down", "Von oben"]];

const PANELS = {
  auswahl() {
    if (picked.length > 1) return [el("h3", {}, `${picked.length} Elemente`), el("p", { class: "hint" }, "Lösche sie zusammen oder sag Claude rechts, was damit passieren soll."), el("button", { onclick: remove }, "Alle löschen")];
    const [kind, n] = picked[0], o = itemOf(picked[0]); if (!o) return [];
    if (kind !== "music" && !o.raw) return [el("h3", {}, nameOf(picked[0])), el("p", { class: "hint" }, "Das gehört zu einem Effekt oder zum Look. Sag Claude rechts, was sich ändern soll.")];
    return [el("h3", {}, nameOf(picked[0])), ...FORMS[kind](o, n)];
  },
  medien() {
    return [el("button", { class: "drop-small", onclick: tryIt(async () => { for (const p of (await api("pick")).paths) await addFile(p); }) }, icon("film"), "Datei hinzufügen oder hierher ziehen"),
      el("p", { class: "hint" }, "Videos kommen hinter den ausgewählten Clip, lange Lieder werden zur Musik, Modelle vom 3D-Drucker oder aus Blender drehen sich im Bild."),
      el("button", { onclick: tryIt(async () => { for (const p of (await api("pick")).paths) await addFile(p, "overlay"); }) }, icon("media"), "Als kleines Bild darüberlegen"),
      el("button", { onclick: tryIt(async () => { for (const p of (await api("pick")).paths.slice(0, 1)) await addFile(p, "music"); }) }, icon("music"), view.music ? "Musik austauschen" : "Musik auswählen")];
  },
  szenen() {
    if (sceneForm) return sceneEditor();
    const card = x => el("button", { onclick: () => { sceneForm = { id: x.id, data: structuredClone(Object.fromEntries(Object.entries(x.felder).map(([k, f]) => [k, f.wert]))), long: x.dauer }; drawPanel(); } }, el("i", { style: { backgroundImage: `url(/szenen/bild/${x.id}.jpg)` } }), x.name);
    const all = homeData.scenes; return [el("p", { class: "hint" }, "Fertige Animationen mit deinem Text. Für etwas ganz Eigenes sag Claude, was er bauen soll."),
      block("Eigener Clip", el("div", { class: "tiles two-up" }, ...all.filter(x => !x.durchsichtig).map(card))), block("Über dem Video", el("div", { class: "tiles two-up" }, ...all.filter(x => x.durchsichtig).map(card)))];
  },
  effekte() {
    const [n, o] = target(), mine = o.raw?.effects || []; loadTiles(n, o);
    const sub = seg("Zeigen", fxTab, [["filter", "Filter"], ["effekte", "Effekte"]], v => { fxTab = v; drawPanel(); }), where = seg("Wirkt auf", fxAll ? "alle" : "clip", [["clip", `Clip ${n + 1}`], ["alle", "Alle Clips"]], v => { fxAll = v === "alle"; });
    const save = list => { const v = { effects: list.length ? list : null }; edit(fxAll ? { op: "everywhere", values: v } : { op: "set", kind: "segments", n, values: v }, true); };
    const has = list => list.every(e => mine.some(m => same(m, e)));
    if (fxTab === "filter") {
      const now = PRESETS.filter.find(f => has(f.effects)), rest = now ? mine.filter(m => !now.effects.some(e => same(m, e))) : mine;
      return [sub, where, el("div", { class: "tiles" }, tile(null, "Ohne", !now, () => save(rest)), ...PRESETS.filter.map((f, i) => tile("f" + i, f.name, f === now, () => save(f === now ? rest : [...f.effects, ...rest]))))];
    }
    const span = seg("Dauer", fxSpan, [["0", "Ganzer Clip"], ["1", "1 s"], ["3", "3 s"]], v => { fxSpan = v; }); let i = 0;
    return [sub, where, span, ...PRESETS.effekte.map(g => block(g.gruppe, el("div", { class: "tiles" }, ...g.eintraege.map(f => { const on = has(f.effects); return tile("e" + i++, f.name, on, () => {
      if (on) return save(mine.filter(m => !f.effects.some(e => same(m, e)))); const t = clamp(now - o.at, 0, o.length), add = fxSpan === "0" || fxAll ? f.effects : f.effects.map(e => ({ ...e, from: +t.toFixed(2), to: +Math.min(o.length, t + +fxSpan).toFixed(2) })); if (add[0].to - add[0].from < .1) return toast("Setz den Abspielkopf weiter nach vorn im Clip.", true); save([...mine, ...add]); }); })))),
      mine.length ? el("button", { onclick: () => save([]) }, "Alle Effekte entfernen") : null];
  },
  wege() {
    const [n, o] = target(true); loadTiles(n, o); let i = 0; const long = +store.get("mix", ".4"), len = el("div", {}, knob("Dauer in Sekunden", long, .1, 1.5, .05, v => { store.set("mix", v); if (o.transition && n) put(o.transition.type); }));
    const put = type => { if (fxAll) return edit({ op: "everywhere", values: { transition: type ? { type, duration: +store.get("mix", ".4") } : null } }, true); if (!n) return toast("Vor dem ersten Clip gibt es keinen Übergang. Klick den zweiten an.", true); const short = Math.min(o.length, view.segments[n - 1].length); edit({ op: "set", kind: "segments", n, values: { transition: type ? { type, duration: +Math.min(+store.get("mix", ".4"), short / 2.2).toFixed(3) } : null } }, true).then(() => { if (type) { seek(Math.max(0, view.segments[n].at - .5)); play(); } }); };
    if (view.segments.length < 2) return [el("p", { class: "hint" }, "Übergänge brauchen mindestens zwei Clips. Teile den Clip mit S oder leg ein zweites Video dazu.")];
    return [seg("Wirkt", fxAll ? "alle" : "clip", [["clip", n ? `Vor Clip ${n + 1}` : "Ein Clip"], ["alle", "Überall"]], v => { fxAll = v === "alle"; }), len, el("div", { class: "tiles" }, tile(null, "Harter Schnitt", !o.transition, () => put(null))), ...PRESETS.uebergaenge.map(g => block(g.gruppe, el("div", { class: "tiles" }, ...g.eintraege.map(([k, name]) => tile("u" + i++, name, o.transition?.type === k, () => put(k))))))];
  },
  fahrt() {
    const [n, o] = target(), r = o.raw || {}, film = o.kind === "video" && !o.freeze && !o.reverse, keys = c => c.map(({ p, ...k }) => ({ t: +(p * o.length).toFixed(3), ...k })), sig = c => JSON.stringify(c);
    return [el("p", { class: "hint" }, `Für Clip ${n + 1}. Zum Ansehen drücke die Leertaste.`), block("Kamera", el("div", { class: "presets" }, ...PRESETS.bewegung.map(m => el("button", { "aria-pressed": String(sig(keys(m.camera)) === sig(r.camera)), onclick: () => { if (o.length < .4) return toast("Der Clip ist dafür zu kurz.", true); edit({ op: "set", kind: "segments", n, values: { camera: keys(m.camera), moments: null } }, true).then(() => { seek(view.segments[n].at); play(); }); } }, moveSign(m.camera), m.name)))),
      (r.camera || r.moments) && el("button", { onclick: () => edit({ op: "set", kind: "segments", n, values: { camera: null, moments: null } }, true) }, "Bewegung entfernen"),
      film && block("Tempo-Kurven", el("p", { class: "hint" }, "Teilt den Clip in Stücke mit eigenem Tempo."), el("div", { class: "presets" }, ...PRESETS.tempo.map(m => el("button", { title: m.info, onclick: () => edit({ op: "pace", n, parts: m.teile }) }, paceSign(m.teile), m.name))))];
  },
  text() {
    const add = v => edit({ op: "insert", kind: "texts", at: now, value: { duration: 2.5, ...v } });
    const face = v => ({ color: v.color || "#fff", fontWeight: 800, fontSize: `${Math.min(clamp((v.size || .07) * 170, 11, 22), 165 / String(v.text).length)}px`, rotate: `${v.rotate || 0}deg`, ...(v.box ? { background: v.box, padding: "3px 9px", borderRadius: "3px" } : { WebkitTextStroke: `4px ${v.outline || "#000"}`, paintOrder: "stroke fill" }), ...(v.glow ? { filter: `drop-shadow(0 0 5px ${v.outline || v.color})` } : {}) });
    const shapes = [["Pfeil", { shape: "arrow", w: .18, h: .1, color: "#FFD400", animation: "slide_right" }], ["Kreis", { shape: "circle", w: .16, h: .28, color: "#FF3B5C", animation: "pop" }]];
    return [block("Text am Abspielkopf", el("div", { class: "presets" }, ...PRESETS.texte.map(({ name, text: v }) => el("button", { title: name, onclick: () => add(v) }, el("span", { style: face(v) }, String(v.text).replace("#", v.count ? v.count[1] || 7 : "")))))), block("Zeigen", el("div", { class: "presets" }, ...shapes.map(([name, v]) => { const i = icon(v.shape); i.style.color = v.color; return el("button", { title: name, "aria-label": name, onclick: () => add(v) }, i, name); }))),
      check("Untertitel für alles Gesprochene", view.plan.captions, v => v ? captions() : set("plan", 0, { captions: null }))];
  },
  drei() {
    const f = D3, field = (name, input) => el("label", { class: "field" }, el("span", {}, name), input);
    const word = el("input", { type: "text", value: f.word, maxlength: "24", oninput: e => { f.word = e.target.value; } });
    const make = (what, more = {}) => tryIt(async () => { await api("model", { project, what, at: now, options: { farbe: f.color, rand: f.side, bewegung: f.move, rein: f.into, dauer: f.long, ...more } }); await force(); toast("3D wird gebaut. Das dauert bis zu einer Minute."); });
    return [el("h3", {}, "3D-Schrift"), field("Wort", word), color("Vorne", f.color, v => { f.color = v; }), color("Seiten", f.side, v => { f.side = v; }),
      pick("Bewegung", f.move, [["pendeln", "Pendeln"], ["drehen", "Drehen"], ["schweben", "Schweben"], ["still", "Still"]], v => { f.move = v; }), pick("Auftritt", f.into, [["fallen", "Von oben fallen"], ["pop", "Aufploppen"], ["heranfliegen", "Heranfliegen"], ["nichts", "Einfach da"]], v => { f.into = v; }),
      knob("Dauer in Sekunden", f.long, 1, 10, .5, v => { f.long = v; }), el("button", { class: "main", onclick: () => f.word.trim() ? make("text:" + f.word.trim())() : toast("Schreib zuerst ein Wort.", true) }, "3D-Schrift einfügen"),
      el("h3", {}, "Formen und eigene Modelle"), el("div", { class: "presets" }, el("button", { onclick: make("muenze", { material: "metall", bewegung: "drehen", farbe: "#FFC21F", rand: "#C98A00", rein: "pop" }) }, icon("coin"), "Münze"), el("button", { onclick: tryIt(async () => { const p = (await api("pick")).paths[0]; if (p) await make("wuerfel", { bild: p, bewegung: "drehen" })(); }) }, icon("cube"), "Bildwürfel")),
      el("button", { onclick: tryIt(async () => { for (const p of (await api("pick")).paths) await addFile(p); }) }, "Modell auswählen (STL, 3MF, GLB, Blender)")];
  },
  ton() {
    const free = [el("div", { class: "sounds" }, ...Object.keys(soundNames).map(k => soundRow(NAMES[k] || k, soundNames[k], async () => (await api("effect", { name: k })).media, () => edit({ op: "insert", kind: "sounds", at: now, value: { file: "sfx:" + k, volume_db: -8 } })))),
      block("Musik ohne Kosten", el("p", { class: "hint" }, "Einfache eigene Stücke, passend zur Länge des Videos."), el("div", { class: "presets low" }, ...Object.entries(homeData.tunes).map(([k, text]) => el("button", { title: text, onclick: tryIt(async () => { await api("tune", { project, name: k }); await force(); }) }, icon("music"), k[0].toUpperCase() + k.slice(1))))),
      el("button", { onclick: tryIt(async () => { for (const p of (await api("pick")).paths) await addFile(p, "sound"); }) }, "Eigener Ton")];
    return [seg("Quelle", soundTab, [["frei", "Eingebaut"], ["eleven", "ElevenLabs"]], v => { soundTab = v; drawPanel(); }), ...(soundTab === "frei" ? free : elevenPanel())];
  },
  stil() {
    const p = view.plan, c = p.caption_style || {};
    return [seg("Format", view.format, [["short", "Short"], ["long", "Quer"], ["square", "Quadrat"], ["portrait", "4:5"]], v => set("plan", 0, { format: v, resolution: null })),
      pick("Look", p.look || "", [["", "Keiner"], ["ruhig", "Ruhig"], ["gaming", "Gaming"], ["kino", "Kino"], ["retro", "Retro"], ["neon", "Neon"], ["sport", "Sport"]], v => set("plan", 0, { look: v || null })),
      check("Untertitel", p.captions, v => v ? captions() : set("plan", 0, { captions: null })), p.captions && el("div", { class: "block" }, el("div", { class: "presets low" }, ...PRESETS.untertitel.map(u => el("button", { "aria-pressed": String(JSON.stringify(c) === JSON.stringify(u.stil)), onclick: () => set("plan", 0, { caption_style: u.stil }) }, el("span", { style: { fontWeight: 800, color: u.stil.highlight || u.stil.color, background: u.stil.box || "", padding: u.stil.box ? "2px 7px" : 0, WebkitTextStroke: u.stil.box ? "" : `3px ${u.stil.outline || "#000"}`, paintOrder: "stroke fill" } }, u.name)))), color("Schrift", c.color || "#FFFFFF", v => set("plan", 0, { caption_style: { ...c, color: v } })), color("Gerade gesprochen", c.highlight || "#22D3C5", v => set("plan", 0, { caption_style: { ...c, highlight: v } }))),
      check("Fortschrittsbalken", p.progress_bar, v => set("plan", 0, { progress_bar: v ? { color: "#22D3C5" } : null })), check("Bei Schnitten leicht größer", p.jump_zoom > 1, v => set("plan", 0, { jump_zoom: v ? 1.08 : null })),
      el("p", { class: "hint" }, "Looks und manche Effekte siehst du erst in der genauen Vorschau ganz richtig.")];
  }
};
/* Fertige Vorlagen */
let PRESETS = null, fxTab = "filter", fxAll = false, fxSpan = "0", soundTab = "frei", sceneForm = null, shelf = null, tileSet = null, tileWait = "";
const same = (a, b) => a.type === b.type && Object.entries(b).every(([k, v]) => ["from", "to"].includes(k) || a[k] === v);
/** Clip, auf den sich ein Bereich bezieht: der ausgewaehlte, sonst der am Abspielkopf. */
function target(second) { const p = picked.find(p => p[0] === "segments"), n = p ? p[1] : segmentAt(now); return second && !n && view.segments.length > 1 && !p ? [1, view.segments[1]] : [n, view.segments[n]]; }
function tile(name, text, on, click) { const i = el("i"); if (name && tileSet) { i.className = "strip"; i.style.backgroundImage = `url("/tile?id=${tileSet}&n=${name}&k=${KEY}")`; } else if (!name) i.append(icon("close")); return el("button", { "aria-pressed": String(!!on), onclick: click }, i, text); }
function loadTiles(n, o) {
  const m = media[o.media]; if (!m?.ready || m.error) { if (o.kind === "background") tileSet = null; return; }
  const t = clamp(now - o.at, 0, o.length), mark = `${o.media}|${Math.round((o.start || 0) / 4 + t / 6)}`; if (mark === tileWait) return; tileWait = mark;
  api("tiles", { project, n, t }).then(r => { if (r.id !== tileSet) { tileSet = r.id; if (["effekte", "wege"].includes(tab)) drawPanel(); } }).catch(() => { tileWait = ""; });
}
const line = d => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), p = document.createElementNS(s.namespaceURI, "path"); s.setAttribute("viewBox", "0 0 60 26"); s.setAttribute("class", "graph"); s.setAttribute("aria-hidden", "true"); p.setAttribute("d", d); s.append(p); return s; };
const moveSign = c => line(c.map((k, i) => `${i && k.ease === "snap" ? `L${2 + k.p * 56} ${23 - (c[i - 1].zoom - 1) * 17}` : ""}${i ? "L" : "M"}${2 + k.p * 56} ${Math.max(2, 23 - (k.zoom - 1) * 17 - ((k.x ?? .5) - .5) * 40 - (.5 - (k.y ?? .5)) * 40 + (k.rotate || 0) * .4)}`).join(""));
const paceSign = parts => { const all = parts.reduce((a, p) => a + p[0], 0); let x = 2, d = ""; for (const [share, v] of parts) { const y = 13 - Math.log2(v) * 4.4, w = share / all * 56; d += `${d ? "L" : "M"}${x} ${y}L${x + w} ${y}`; x += w; } return line(d); };
function sceneEditor() {
  const f = sceneForm, about = homeData.scenes.find(x => x.id === f.id); if (!about) { sceneForm = null; return PANELS.szenen(); }
  const field = ([k, x]) => x.art === "farbe" ? color(x.name, f.data[k], v => { f.data[k] = v; }) : x.art === "zahl" ? knob(x.name, f.data[k], x.min, x.max, x.max > 5 ? 1 : .1, v => { f.data[k] = v; }) : x.art === "wahl" ? pick(x.name, f.data[k], x.wahl, v => { f.data[k] = v; }) :
    (() => { const many = x.art === "liste", i = el("textarea", { rows: many ? 5 : 2, oninput: e => { f.data[k] = many ? e.target.value.split("\n") : e.target.value; } }); i.value = many ? f.data[k].join("\n") : f.data[k]; return el("label", { class: "field" }, el("span", {}, many ? `${x.name}, je Zeile eins` : x.name), i); })();
  const go = tryIt(async () => { const last = picked.find(p => p[0] === "segments"); await api("scene", { project, name: f.id, data: f.data, long: f.long, at: now, after: last ? last[1] : segmentAt(now), replace: f.replace }); sceneForm = null; await force(); drawPanel(); });
  return [el("button", { class: "ghost", onclick: () => { sceneForm = null; drawPanel(); } }, "Zurück zu allen Szenen"), el("i", { class: "poster", style: { backgroundImage: `url(/szenen/bild/${f.id}.jpg)` } }), el("h3", {}, about.name), ...Object.entries(about.felder).map(field), knob("Dauer in Sekunden", f.long, 1, 30, .5, v => { f.long = v; }), el("button", { class: "main", disabled: !!lastJob?.running, onclick: go }, f.replace ? "Szene neu bauen" : about.durchsichtig ? "Am Abspielkopf einsetzen" : "Hinter dem Clip einsetzen"), el("p", { class: "hint" }, "Das Bauen dauert meist weniger als eine halbe Minute.")];
}
const sceneAgain = (kind, n, o) => o.scene && el("button", { onclick: () => { sceneForm = { id: o.scene.vorlage, data: structuredClone(o.scene.daten), long: o.scene.dauer, replace: [kind, n] }; tab = "szenen"; drawPanel(); } }, icon("scene"), "Text und Farben ändern");
let heard = null;
async function listen(id) { heard?.pause(); for (let i = 0; i < 60 && !(await api("state", { project, version, media: [id] })).media[id]?.ready; i++) await new Promise(r => setTimeout(r, 120)); heard = new Audio(mediaUrl(id)); heard.play(); }
const soundRow = (name, title, media, put) => el("div", {}, el("button", { title, onclick: tryIt(async () => listen(await media())) }, icon("play"), el("span", {}, name)), el("button", { "aria-label": `${name} einfügen`, title: "Am Abspielkopf einfügen", onclick: put }, icon("plus")));

/* ElevenLabs: Jede Erzeugung kostet Credits, darum immer erst nach einem eigenen Klick */
const EL = { what: "sound", text: "", seconds: 3, auto: true, loop: false, voice: store.get("voice", ""), voices: null, busy: "", left: undefined, tier: null, search: "" };
async function eleven(what, more = {}) {
  if (EL.busy) return; EL.busy = more.text || "…"; drawPanel();
  try { const { item } = await api("eleven", { what, ...more }); shelf = null; toast(item.cost ? `Fertig. Das hat ${item.cost.toLocaleString("de-DE")} Credits gekostet.` : "Fertig."); EL.left = undefined; await listen(item.media); } catch (e) { toast(e.message, true); } finally { EL.busy = ""; if (tab === "ton") drawPanel(); }
}
function elevenPanel() {
  if (!homeData.eleven.key) return [el("p", { class: "hint" }, "Mit deinem eigenen ElevenLabs-Konto kannst du hier Sounds aussuchen, eigene Sounds, Musik und Stimmen erzeugen."), el("button", { class: "main", onclick: tryIt(() => { keyOpen = "elevenlabs"; return settings(); }) }, "ElevenLabs verbinden"), el("p", { class: "hint" }, "Jede Erzeugung kostet Credits von deinem ElevenLabs-Konto.")];
  if (!shelf) { api("eleven", { what: "shelf" }).then(r => { shelf = r.items; if (tab === "ton") drawPanel(); }).catch(e => toast(e.message, true)); shelf = []; }
  if (EL.left === undefined) { EL.left = null; api("eleven", { what: "account" }).then(r => { EL.left = r.left; EL.tier = r.tier; if (tab === "ton" && !editing()) drawPanel(); }).catch(e => toast(e.message, true)); }
  const put = x => x.kind === "musik" ? edit({ op: "insert", kind: "music", value: { file: x.path, volume_db: -20 } }) : edit({ op: "insert", kind: "sounds", at: now, value: { file: x.path, volume_db: x.kind === "stimme" ? 0 : -8, ...(x.kind === "stimme" ? { duck: true } : {}) } });
  const area = el("textarea", { rows: 3, placeholder: { sound: "Schwere Steintür schiebt sich auf", music: "Schnelle Synthesizer-Musik für ein Rennen, treibend, ohne Gesang", speech: "Und dann passierte das, womit keiner gerechnet hat." }[EL.what], oninput: e => { EL.text = e.target.value; } }); area.value = EL.text;
  const price = { sound: `Etwa 11 bis 40 Credits je Sekunde.`, music: "Musik kostet deutlich mehr als Sounds.", speech: "Etwa ein Credit je Buchstabe." }[EL.what];
  const make = () => { const text = EL.text.trim(); if (text.length < 3) return toast("Beschreib zuerst, was du hören willst.", true); if (EL.what === "speech" && !EL.voice) return toast("Such zuerst eine Stimme aus.", true); eleven(EL.what, { text, seconds: EL.what === "sound" && EL.auto ? null : EL.seconds, loop: EL.loop, voice: EL.voice }); };
  if (EL.what === "speech" && !EL.voices) { EL.voices = []; api("eleven", { what: "voices" }).then(r => { EL.voices = r.voices; if (!r.voices.some(v => v.id === EL.voice)) EL.voice = r.voices[0]?.id || ""; if (tab === "ton" && !editing()) drawPanel(); }).catch(e => { EL.voices = null; toast(e.message, true); }); }
  const own = new Set(shelf.map(x => x.text)), find = EL.search.toLowerCase(), look = el("input", { type: "text", placeholder: "Sounds suchen", "aria-label": "Sounds suchen", oninput: e => { EL.search = e.target.value; const q = EL.search.toLowerCase(); $("panel").querySelectorAll("[data-sound]").forEach(x => { x.hidden = !x.dataset.sound.toLowerCase().includes(q); }); } }); look.value = EL.search;
  const row = (text, node) => { node.dataset.sound = text; node.hidden = !text.toLowerCase().includes(find); return node; };
  return [EL.left != null && el("p", { class: "hint" }, `Noch ${EL.left.toLocaleString("de-DE")} Credits auf deinem Konto.`), EL.tier === "free" && el("p", { class: "warn" }, "Mit dem kostenlosen Tarif darfst du Sounds nicht in Videos nutzen, mit denen Geld verdient wird, und musst elevenlabs.io im Titel nennen. Musik geht erst ab einem Bezahltarif."),
    seg("Erzeugen", EL.what, [["sound", "Sound"], ["music", "Musik"], ["speech", "Stimme"]], v => { EL.what = v; EL.seconds = v === "music" ? Math.min(300, Math.max(10, Math.round(view.duration))) : 3; drawPanel(); }), area,
    EL.what === "sound" && check("Länge von selbst", EL.auto, v => { EL.auto = v; drawPanel(); }), (EL.what === "music" || EL.what === "sound" && !EL.auto) && knob("Sekunden", EL.seconds, EL.what === "music" ? 3 : .5, EL.what === "music" ? 300 : 30, EL.what === "music" ? 1 : .5, v => { EL.seconds = v; }), EL.what === "sound" && check("Endlos wiederholbar", EL.loop, v => { EL.loop = v; }),
    EL.what === "speech" && (EL.voices?.length ? pick("Stimme", EL.voice, EL.voices.map(v => [v.id, v.about ? `${v.name} (${v.about})` : v.name]), v => { EL.voice = v; store.set("voice", v); }) : el("p", { class: "hint" }, "Stimmen werden geladen …")),
    el("button", { class: "main", disabled: !!EL.busy, onclick: make }, EL.busy ? "Wird erzeugt …" : "Erzeugen, kostet Credits"), el("p", { class: "hint" }, price + " Den genauen Preis siehst du danach."),
    look, shelf.length ? block("Deine Sounds", el("p", { class: "hint" }, "Schon bezahlt, du kannst sie beliebig oft benutzen."), el("div", { class: "sounds" }, ...shelf.map(x => row(x.text, soundRow(x.text, `${x.seconds} s`, async () => x.media, () => put(x)))))) : null,
    ...PRESETS.klangideen.map(g => block(g.gruppe, el("div", { class: "sounds" }, ...g.eintraege.filter(t => !own.has(t)).map(t => row(t, el("div", {}, el("button", { title: "Erzeugen und anhören, kostet Credits", disabled: !!EL.busy, onclick: () => eleven("sound", { text: t, seconds: null }) }, icon("spark"), el("span", {}, EL.busy === t ? "Wird erzeugt …" : t)))))))),
    el("p", { class: "hint" }, "Ein Klick auf einen Vorschlag erzeugt ihn für dich und kostet Credits. In deinen Videos darfst du die Sounds benutzen, sie aber nicht einzeln oder als Sammlung weitergeben.")];
}
const D3 = { word: "SIEG!", color: "#22d3c5", side: "#5b2fd6", move: "pendeln", into: "fallen", long: 3 };
const NAMES = { whoosh: "Wusch", whoosh_long: "Langes Wusch", pop: "Plopp", click: "Klick", ding: "Ding", boom: "Boom", hit: "Treffer", riser: "Spannung steigt", success: "Sieg", fail: "Niederlage", coin: "Münze", levelup: "Aufstieg", laser: "Laser", jump: "Sprung", powerdown: "Kraft weg", heartbeat: "Herzschlag", drumroll: "Trommelwirbel", bassdrop: "Bass fällt", sparkle: "Glitzern", swipe: "Wischen", typing: "Tippen", alarm: "Alarm", rewind: "Zurückspulen", whistle: "Pfiff runter", notification: "Nachricht", explosion: "Explosion", error: "Falsch", glitch: "Störung", shutter: "Kamera", tick: "Ticken" };
async function captions() { try { await api("edit", { project, op: { op: "set", kind: "plan", n: 0, values: { captions: true } } }); await force(); if (!view.captions.length) toast("Es gibt noch keinen erkannten Text. Sag Claude: „Mach Untertitel dazu.“"); } catch (e) { toast(e.message, true); drawPanel(); } }

const DEFAULTS = { vignette: .5, grain: .3, sharpen: .5, denoise: .4, blur: .5, pixelate: .5, rgb_split: .4, fisheye: .5, flash: .8, glitch: .5, vhs: .5, glow: .5, shake: .5, scanlines: .4, ghost: .6, trails: .6, duotone: 1, comic: .6, neon_edges: .8, oil: .5, strobe: .7, light_leak: .6, disco: .6, wobble: .4, zoom_echo: .5, drift_colors: .5, pulse: .35, film: .6, dream: .6, tilt_shift: .6 };
const FXNAMES = { color: "Farbe", temperature: "Farbwärme", black_white: "Schwarz-weiß", sepia: "Sepia", invert: "Negativ", vignette: "Dunkler Rand", grain: "Filmkorn", sharpen: "Schärfer", denoise: "Rauschen weg", blur: "Unscharf", pixelate: "Pixel", rgb_split: "Farbversatz", mirror: "Gespiegelt", upside_down: "Auf dem Kopf", fisheye: "Fischauge", cinema_bars: "Kinobalken", flash: "Blitz", glitch: "Störung", vhs: "Videoband", glow: "Leuchten", shake: "Wackeln", lut: "Farbtabelle", hide: "Verdeckt", spotlight: "Scheinwerfer", posterize: "Plakat", scanlines: "Zeilen", rainbow: "Regenbogen", ghost: "Nachbild", trails: "Lichtspuren", heat: "Wärmebild", duotone: "Zwei Farben", comic: "Comic", neon_edges: "Neonkanten", mirror_halves: "Spiegelhälften", mirror_four: "Kaleidoskop", split_screen: "Kacheln", color_splash: "Nur eine Farbe", frame: "Rahmen", pulse: "Pulsieren", film: "Alter Film", dream: "Traumschein", tilt_shift: "Miniaturwelt", sketch: "Bleistift", emboss: "Relief", oil: "Ölbild", handheld: "Handkonsole", night_vision: "Nachtsicht", blueprint: "Bauplan", swap_colors: "Farben getauscht", strobe: "Stroboskop", light_leak: "Lichtstreif", disco: "Disco", wobble: "Schaukeln", zoom_echo: "Zoom-Echo", pop_art: "Pop-Art", drift_colors: "Farben wandern" };
const FORMS = {
  segments(o, n) {
    const r = o.raw, mine = r.effects || [], film = o.kind === "video" && !o.freeze, s = v => set("segments", n, v), t = clamp(now - o.at, 0, o.length);
    const moment = (type, more) => { if (r.camera) return toast("Dieser Clip hat schon eine Kamerafahrt. Sag Claude, was sich ändern soll.", true); if (now < o.at || now > o.at + o.length - .3) return toast("Setz den Abspielkopf in den Clip, dort beginnt der Effekt.", true); if ((r.moments || []).some(m => Math.abs((m.t ?? 0) - t) < 1.3)) return toast("Hier ist schon ein Effekt. Setz den Abspielkopf ein Stück weiter.", true); s({ moments: [...(r.moments || []), { type, t: +t.toFixed(2), ...more }].sort((a, b) => a.t - b.t) }); };
    return [sceneAgain("segments", n, o), film && knob("Tempo", o.speed, .25, 8, .05, v => s({ speed: v })), film && o.volume !== null && knob("Lautstärke in dB", o.volume, -40, 12, 1, v => s({ volume_db: v || null })),
      film && check("Stumm", r.mute, v => s({ mute: v || null })), film && check("Rückwärts", r.reverse, v => s({ reverse: v || null })),
      film && block("Am Abspielkopf", el("div", { class: "chips" }, el("button", { onclick: () => moment("punch", { zoom: 1.7 }) }, icon("punch"), "Zoom"), el("button", { onclick: () => moment("push", { zoom: 1.4 }) }, icon("push"), "Heranfahren"), el("button", { onclick: () => moment("shock") }, icon("shock"), "Schreck"), el("button", { onclick: () => moment("fail") }, icon("fail"), "Niederlage"), el("button", { onclick: () => moment("win") }, icon("win"), "Sieg"), (r.moments || r.camera) && el("button", { class: "ghost", onclick: () => s({ moments: null, camera: null }) }, "Entfernen"))),
      o.kind !== "background" && seg("Bild", o.layout, [["fit", "Ganz"], ["crop", "Füllen"], ["blur", "Weich"], ...(o.layout === "split" ? [["split", "Facecam"]] : [])], v => s({ layout: v })),
      o.kind !== "background" && knob("Vergrößern", o.zoom, 1, 4, .05, v => s({ zoom: v === 1 ? null : v }), v => { o.zoom = v; }), o.kind !== "background" && !o.follow && (o.zoom > 1 || o.layout === "crop") && knob("Ausschnitt nach links oder rechts", o.x, 0, 1, .01, v => s({ x: v }), v => { o.x = v; }), o.kind !== "background" && !o.follow && (o.zoom > 1 || o.layout === "crop") && knob("Ausschnitt nach oben oder unten", o.y, 0, 1, .01, v => s({ y: v }), v => { o.y = v; }),
      n > 0 && el("button", { onclick: () => { tab = "wege"; drawPanel(); } }, icon("trans"), o.transition ? "Übergang davor ändern" : "Übergang davor"),
      block("Effekte", ...mine.map((e, i) => { const has = e.strength ?? DEFAULTS[e.type]; return el("div", { class: "fxrow" }, el("div", { class: "fxhead" }, el("b", {}, FXNAMES[e.type] || e.type), e.from !== undefined && el("small", {}, `${e.from} bis ${e.to ?? "Ende"} s`), el("button", { class: "ghost icon", "aria-label": "Effekt entfernen", onclick: () => { const next = mine.filter((_, k) => k !== i); s({ effects: next.length ? next : null }); } }, icon("close"))), has !== undefined && knob("Stärke", has, e.type === "fisheye" ? -1 : 0, 1, .05, v => s({ effects: mine.map((x, k) => k === i ? { ...x, strength: v } : x) }), v => { (o.effects.find(x => x.type === e.type) || {}).strength = v; })); }), el("button", { onclick: () => { tab = "effekte"; drawPanel(); } }, icon("fx"), "Filter und Effekte")),
      knob("Aus Schwarz einblenden", o.fade_in, 0, Math.min(3, o.length / 2), .1, v => s({ fade_in: v || null })), knob("In Schwarz ausblenden", o.fade_out, 0, Math.min(3, o.length / 2), .1, v => s({ fade_out: v || null }))];
  },
  texts(o, n) {
    const s = v => set("texts", n, v), area = el("textarea", { rows: 2, onchange: e => s({ text: e.target.value }), oninput: e => { o.text = e.target.value; paint(); } }); area.value = o.text ?? "";
    return [!o.shape && el("label", { class: "field" }, el("span", {}, "Text"), area), o.shape ? knob("Breite", o.w ?? .2, .02, 1, .01, v => s({ w: v }), v => { o.w = v; }) : knob("Größe", o.size ?? .07, .02, .3, .005, v => s({ size: v }), v => { o.size = v; }), o.shape && knob("Höhe", o.h ?? .1, .02, 1, .01, v => s({ h: v }), v => { o.h = v; }),
      color("Farbe", o.color || "#FFFFFF", v => s({ color: v })), !o.shape && color("Rand", o.outline || "#000000", v => s({ outline: v })),
      pick("Auftritt", o.animation ?? "fade", [...MOVES, ...(o.shape ? [["pop", "Aufploppen"]] : [["pop", "Aufploppen"], ["stamp", "Stempel"], ["typewriter", "Tippen"], ["blur_in", "Scharf werden"], ["wipe", "Aufziehen"]])], v => s({ animation: v })),
      !o.shape && pick("Schrift", o.font || "Arial", [...new Set([o.font || "Arial", "Arial", "Arial Black", "Impact", "Segoe UI", "Verdana", "Comic Sans MS", "Georgia"])].map(f => [f, f]), v => s({ font: v })), !o.shape && check("Kasten dahinter", o.box, v => s({ box: v ? "#5B2FD6" : null })), knob("Drehen", o.rotate || 0, -180, 180, 1, v => s({ rotate: v || null }), v => { o.rotate = v; }), el("p", { class: "hint" }, "Verschieben: einfach im Bild anfassen.")];
  },
  overlays(o, n) {
    const s = v => set("overlays", n, v); const fixed = o.fill;
    return [sceneAgain("overlays", n, o), !fixed && knob("Größe", o.width ?? .3, .03, 1.5, .01, v => s({ width: v }), v => { o.width = v; }), knob("Drehen", o.rotate || 0, -180, 180, 1, v => s({ rotate: v || null }), v => { o.rotate = v; }), knob("Deckkraft", o.opacity ?? 1, 0, 1, .05, v => s({ opacity: v === 1 ? null : v }), v => { o.opacity = v; }),
      el("div", { class: "two" }, pick("Auftritt", o.enter || "none", MOVES, v => s({ enter: v })), pick("Abgang", o.leave || "none", MOVES, v => s({ leave: v }))), media[o.media] && !media[o.media].clear && seg("Form", o.shape || "rect", [["rect", "Eckig"], ["rounded", "Rund"], ["circle", "Kreis"]], v => s({ shape: v })),
      check("Ganzes Bild füllen", o.fill, v => s({ fill: v || null })), check("Vor der Schrift", o.above_text, v => s({ above_text: v || null })), el("p", { class: "hint" }, "Verschieben: einfach im Bild anfassen.")];
  },
  sounds(o, n) { const s = v => set("sounds", n, v); return [knob("Lautstärke in dB", o.volume_db || 0, -40, 12, 1, v => s({ volume_db: v }), v => { o.volume_db = v; }), knob("Tempo", o.speed || 1, .5, 2, .05, v => s({ speed: v === 1 ? null : v })), knob("Einblenden", o.fade_in || 0, 0, 3, .1, v => s({ fade_in: v || null })), knob("Ausblenden", o.fade_out || 0, 0, 3, .1, v => s({ fade_out: v || null })), check("Alles andere leiser machen", o.duck, v => s({ duck: v || null }))]; },
  music(o) { const s = v => set("music", 0, v); return [knob("Lautstärke in dB", o.volume_db ?? -22, -50, 6, 1, v => s({ volume_db: v }), v => { o.volume_db = v; }), knob("Einstieg ins Lied, Sekunden", o.start || 0, 0, Math.max(1, Math.floor((media[o.media]?.duration || 60) - 5)), 1, v => s({ start: v })), knob("Ausblenden", o.fade_out ?? 1.5, 0, 10, .5, v => s({ fade_out: v })), check("Unter der Stimme leiser", o.duck !== false, v => s({ duck: v })), el("button", { onclick: remove }, "Musik entfernen")]; }
};

fetch("/vorlagen.json").then(r => r.json()).then(p => { PRESETS = p; });
home().catch(e => toast(e.message, true));
showFiles();
