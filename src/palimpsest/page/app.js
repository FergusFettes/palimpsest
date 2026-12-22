"use strict";
const $ = i => document.getElementById(i), el = (t, p = {}, ...c) => { const e = Object.assign(document.createElement(t), p); e.append(...c); return e; };
const icon = n => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), u = document.createElementNS("http://www.w3.org/2000/svg", "use"); s.setAttribute("class", "i"); u.setAttribute("href", "#s-" + n); s.append(u); return s; };
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), cap = s => s[0].toUpperCase() + s.slice(1), fmt = (v, d = 0) => (Object.is(+v.toFixed(d), -0) ? 0 : v).toLocaleString("en-GB", {minimumFractionDigits: d, maximumFractionDigits: d});
const RAMPS = {
  heat: ["#fbf3c4", "#f5c56b", "#e5823f", "#bd3f35", "#6d1d3a"], rain: ["#f1f3e4", "#b5dbd3", "#62aec2", "#2f72a8", "#1f3a78"], wet: ["#efeeda", "#a9d3c3", "#4f9fb0", "#215f8b", "#14305e"],
  dry: ["#f6f1d6", "#e3c77c", "#c08f45", "#85572f", "#4b2e23"], sun: ["#f7f2df", "#f7d774", "#ee9c3c", "#b84a2f"], balance: ["#7e421e", "#d9a766", "#ecece6", "#7db4c9", "#1b5686"],
  height: ["#8aa67c", "#c3c98d", "#dcc48a", "#b48a62", "#8a6a5a", "#f0ece6"], steep: ["#f4f1e6", "#cdbb9a", "#8d7a6e", "#3e3a45"], soil: ["#efe4c8", "#c69c6a", "#7d5233", "#3d2619"],
  burn: ["#ece8d8", "#e8a15a", "#b8432f", "#5a1a20", "#1d1210"], after: ["#1d1210", "#7d3524", "#d08d4e", "#dcd3a0", "#a9bd93"],
  lime: ["#a03c5c", "#dfb9ab", "#f2efdf", "#8fb0a0", "#2f6f7c"], green: ["#ece8d0", "#b7cc8a", "#5f9f5a", "#1f6a45", "#0d3b30"]};
const MONTH = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"], NONE = 65535;
const PLACES = [
  {k: "affric", t: "Glen Affric", d: "Native pinewood, lochs and high hills. 10 km, 100 m cells.", box: [214000, 818000, 224000, 828000], pin: {n: "Glen Affric", x: 222722, y: 824319}},
  {k: "lakes_fine", t: "Lake District", d: "South of Helvellyn, from finer 10 m terrain.", box: [327000, 507000, 337000, 517000], s: [[100, "100 m"], [250, "250 m, faster"]]},
  {k: "humber_fine", t: "Humber", d: "Where the Ouse and the Trent meet, from finer 10 m terrain.", box: [480000, 418000, 490000, 428000], s: [[100, "100 m"], [250, "250 m, faster"]]},
  {k: "island", t: "Invented island", d: "Made from random noise. Every number in it is invented.", s: [[64, "120 m"], [32, "240 m, faster"], [128, "60 m, slower"]]}];
const CELLS = [[100, "100 m"], [250, "250 m"], [1000, "1 km, coarse"]];

let id = null, W = null, F = null, E = null, me = null, next = 0, ended = false, playing = false, busy = false, queue = [], hist = [], tool = "look", brush = {look: 0, act: 300}, pick = null, hover = null, gen = 0, rate = 0, speed = 15;
let G = null, view = "forest", month = -1, solo = null, place = "affric";
let map; try { map = new Atlas($("gl"), $("top")); } catch (e) { $("wt").textContent = "The map cannot be drawn"; $("ws").textContent = e.message; throw e; }

// ---- talking to the server --------------------------------------------------------------------------------
let hush; const say = m => { clearTimeout(hush); $("say").hidden = !m; $("say").textContent = m || ""; if (m) hush = setTimeout(() => $("say").hidden = true, 7000); };
async function post(u, b) { const r = await fetch(u, {method: "POST", headers: {"X-Viewer": "1"}, body: JSON.stringify(b || {})}); if (!r.ok) throw Error(await r.text()); return r; }
const ask = async (u, b) => (await post(u, b)).json(), at = u => `/w/${id}/${u}`;
async function bin(u, b) {
  const r = await post(u, b); if (r.headers.get("Content-Type").includes("json")) return null;
  const a = await r.arrayBuffer(), n = new DataView(a).getUint32(0, true); let o = 4 + n;
  return {h: JSON.parse(new TextDecoder().decode(new Uint8Array(a, 4, n))), take: l => { const v = new Uint8Array(a, o, l); o += l; return v; }, take16: l => { const v = new Uint16Array(a.slice(o, o + 2 * l)); o += 2 * l; return v; }};
}
let chain = Promise.resolve();
const serial = f => chain = chain.then(f).catch(e => { $("wait").hidden = !!W; $("wt").textContent = "That did not work"; $("ws").textContent = e.message; say(e.message === "Failed to fetch" ? "The server has stopped. Start it again, then reload." : e.message); setPlay(false); });
function setPlay(v) { playing = v; if (!v && map) { map.fade = {uCover: 1, uTree: 1}; part = 1; map.draw(); } $("play").firstChild.firstChild.setAttribute("href", v ? "#s-pause" : "#s-play"); if (v) pump(); }

function open_(k, auto, paintFirst) {
  const g = ++gen; id = k; F = E = me = pick = solo = null; queue = []; hist = []; next = 0; ended = false; rate = flow = pace = 0; part = 1; setPlay(false); location.hash = k; wait("Opening the world", "Reading the ground, rivers and names.");
  serial(async () => {
    if (g !== gen) return; const r = await bin(at("head")), h = r.h, c = h.ny * h.nx; W = {...h, c}; W.land = r.take(c); W.elev = r.take16(c); W.rgb = W.detail.colours.map(rgb);
    await ground(); const rec = W.kind === "recorded"; next = rec ? 0 : W.packets - 1; $("seek").max = W.packets - 1; $("play-live").hidden = rec; $("tape").hidden = !rec; $("bsave").disabled = rec; $("bclim").disabled = rec; $("bot").disabled = rec;
    if (!rec) { me = sessionStorage["me" + k]; if (!me) { const j = await ask(at("join")); me = sessionStorage["me" + k] = j.name; next = j.packet; } }
    setTool("look"); controls(); view = "forest"; month = -1; await pull(); flush(); say(""); $("wait").hidden = true; if (paintFirst && W.can_paint) setTool("paint"); else if (auto) setPlay(true);
  });
}
const wait = (a, b) => { $("wt").textContent = a; $("ws").textContent = b; $("wait").hidden = false; };
async function ground(keep) {
  const r = await bin(at("ground")), {c, nx, ny} = W; G = {layers: []};
  let land = Uint8Array.from(W.land, v => v * 255), elev = Float32Array.from(W.elev), more = {};
  if (r) {
    for (const l of r.h.layers) { l.data = r.take16(l.months ? 12 * c : c); G.layers.push(l); }
    if (r.h.around) { const a = r.h.around, n = a.nx * a.ny, wet = r.take(c); land = land.map((v, i) => v ? 255 - wet[i] : 0); a.elev = Float32Array.from(r.take16(n), v => v / 10 - 100); a.land = r.take(n); more = {around: a, rivers: r.h.rivers, names: r.h.names, origin: r.h.origin}; }
    const e = G.layers.find(l => l.key === "elevation"); if (e) elev = Float32Array.from(e.data, v => v === NONE ? 0 : e.lo + v * e.step);
  }
  G.elev = elev; if (!keep) map.world({nx, ny, cell: W.cell_m, elev, land, ...more});
  const pc = {height: "Tree height", cover: "Canopy cover"};
  G.layers.unshift({key: "forest", group: "Forest", label: "Forest", status: "modelled", text: "Dots are a drawing, not single trees. How many shows the cover, and their colours, blended with the cell's average, follow each species' share."},
    ...W.layers.filter(l => l.type === "ramp").map(l => ({key: l.key, group: l.group || "Forest", label: pc[l.key] || l.label, unit: l.unit, status: "modelled", ramp: l.ramp || "green", live: l.key, lo: 0, step: l.per, max: l.max, none: l.none, digits: 0, text: l.text || (l.key === "height" ? "Tallest tree in the cell." : "Share of the ground under crowns.")})),
    {key: "basal", group: "Forest", label: "Basal area", unit: "m²/ha", status: "modelled", ramp: "green", live: "basal", lo: 0, step: W.detail.per, max: 60, digits: 1, text: "Trunk area at chest height. Click a species in the table to see it alone."});
}
let since = 0, flow = 0; // years a second that really reach this page
function arrived(n) { const now = performance.now(), v = n * 1000 / Math.max(1, now - since); flow = flow ? .7 * flow + .3 * v : v; }
async function pull() {
  since = performance.now();
  const r = await bin(at("packet"), {i: next}); if (!r) { ended = true; return; }
  next++; const h = r.h; if (!h.why) arrived(h.times.length);  if (h.why !== "paint" && h.why !== "undo") painter.spent(); const n = h.times.length, fr = h.times.map(t => ({t})); for (const k of h.layers) for (let i = 0; i < n; i++) fr[i][k] = r.take(W.c);
  fr[n - 1].end = {h, total: r.take(W.c), share: r.take(W.c * W.detail.labels.length)}; if (h.ms) rate = n * 1000 / h.ms; queue.push(...fr);
}
function pump() { if (!playing || busy || ended || queue.length > 9) return; busy = true; const g = gen; serial(async () => { try { if (g === gen) await pull(); } finally { busy = false; } pump(); }); }
function show(f) { F = f; if (f.end) { E = f.end; const y = f.t / 12 | 0, m = {y, mean: E.h.mean}; if (hist.length && hist.at(-1).y === y) hist[hist.length - 1] = m; else hist.push(m); table(); past(); status(); } $("y").textContent = fmt(Math.floor(f.t / 12)); }
function flush() { for (const f of queue) show(f); queue = []; paint(); }
// Time runs evenly at the chosen speed, or at the speed the model keeps up with, and each year fades into the next.
let last = 0, pace = 0, part = 1;
function tick(now) {
  const dt = Math.min(.1, (now - last) / 1000); last = now;
  if (playing && W && F) {
    const want = Math.min(speed, (flow || speed) * (.55 + .08 * queue.length)); pace += (want - pace) * Math.min(1, 2 * dt); part += pace * dt; map.fade.uTree = Math.min(1, map.fade.uTree + pace * dt / 5);
    let ends = false, moved = false; while (part >= 1 && queue.length) { const f = queue.shift(); show(f); part -= 1; moved = true; ends ||= !!f.end; } part = Math.min(part, 1);
    const forest = view === "forest"; if (moved) { if (forest || cur().live && (ends || view !== "basal")) paint(true); pump(); } map.fade.uCover = part; if (forest) map.draw();
    if (ended && !queue.length && part >= 1) { setPlay(false); say("End of the recorded run."); }
  } requestAnimationFrame(tick);
}
async function send(u, b) { const r = await ask(at(u), b); if (r.ok === false) { say("Refused: " + r.reason + "."); return null; } flush(); while (next <= r.packet) await pull(); flush(); if (playing) pump(); return r; }

// ---- layers -----------------------------------------------------------------------------------------------
const cur = () => G.layers.find(l => l.key === view) || G.layers[0];
function values(l) {
  if (l.live === "basal") { const T = W.detail.labels.length, s = solo; return Float32Array.from(E.total, (v, i) => !W.land[i] ? NaN : v * l.step * (s === null ? 1 : E.share[i * T + s] / 255)); }
  if (l.live) return F && Float32Array.from(F[l.live], (v, i) => W.land[i] && v !== l.none ? v * l.step : NaN);
  const k = l.months ? month : 0; l.memo ||= {}; if (l.memo[k]) return l.memo[k];
  const c = W.c, out = new Float32Array(c), get = (m, i) => { const v = l.data[m * c + i]; return v === NONE ? NaN : l.lo + v * l.step; };
  if (l.months && k < 0) for (let i = 0; i < c; i++) { let s = 0; for (let m = 0; m < 12; m++) s += get(m, i); out[i] = l.agg === "mean" ? s / 12 : s; } else for (let i = 0; i < c; i++) out[i] = get(k, i);
  return l.memo[k] = out;
}
function range(l) {
  if (l.live) return [0, l.live === "basal" && solo !== null ? Math.max(5, l.max / 2) : l.max];
  const k = l.months && month >= 0 ? "m" : "y"; l.span_ ||= {}; if (l.span_[k]) return l.span_[k];
  const v = k === "m" ? Float32Array.from(l.data).filter(x => x !== NONE).map(x => l.lo + x * l.step) : values(l).filter(Number.isFinite); v.sort();
  let a = v[v.length * .01 | 0] ?? 0, b = v[Math.min(v.length - 1, v.length * .99 | 0)] ?? 1; const least = (l.span || 0) * (l.agg === "sum" && k === "y" ? 4 : 1);
  if (l.ramp === "balance") { const m = Math.max(Math.abs(a), Math.abs(b), least); a = -m; b = m; } else if (b - a < least) { const m = (a + b) / 2, lo = l.lo >= 0 ? Math.max(0, m - least / 2) : m - least / 2; a = lo; b = lo + least; }
  return l.span_[k] = [a, b];
}
const LUT = {}; const lut = n => LUT[n] ||= (() => { const c = RAMPS[n].map(rgb), t = new Uint8Array(768); for (let i = 0; i < 256; i++) { const q = i / 255 * (c.length - 1), a = Math.min(c.length - 2, q | 0), f = q - a; for (let k = 0; k < 3; k++) t[3 * i + k] = c[a][k] + (c[a + 1][k] - c[a][k]) * f; } return t; })();
function paint(fade) {
  if (!W || !F || !E) return; const {nx, ny, c} = W, l = cur();
  if (view === "forest") {
    const cov = new Uint8Array(4 * c); for (let i = 0; i < c; i++) { cov[4 * i] = W.land[i] ? F.cover[i] : 0; cov[4 * i + 1] = F.height[i]; cov[4 * i + 2] = F.burned ? F.burned[i] : 0; }
    if (E.mix !== true) { E.mix = true; map.next("uTree", 4 * nx, 4 * ny, "c", mixed(), false); } map.next("uCover", nx, ny, "c", cov, !map.show.cells); if (!fade) map.fade = {uCover: 1, uTree: 1}; map.mode = 0;
  } else {
    const v = values(l), out = new Uint8Array(4 * c); if (l.colours) { const C = l.colours.map(rgb); for (let i = 0; i < c; i++) if (Number.isFinite(v[i])) { out.set(C[v[i]] || [160, 160, 160], 4 * i); out[4 * i + 3] = 255; } }
    else { const [a, b] = range(l), t = lut(l.ramp); for (let i = 0; i < c; i++) if (Number.isFinite(v[i])) { const q = 3 * Math.max(0, Math.min(255, (v[i] - a) / (b - a) * 255 | 0)); out[4 * i] = t[q]; out[4 * i + 1] = t[q + 1]; out[4 * i + 2] = t[q + 2]; out[4 * i + 3] = 255; } }
    map.put("uCol", nx, ny, "c", out, !l.colours && !map.show.cells); map.mode = 1;
  }
  map.draw(); tip();
}
const DEAL = [0, 9, 3, 12, 6, 15, 1, 10, 4, 13, 7, 2, 11, 5, 14, 8];
function mixed() { // sixteen dots a cell, dealt out by each species' share of basal area
  const {nx, ny} = W, T = W.detail.labels.length, out = new Uint8Array(64 * W.c);
  for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) { const i = y * nx + x, turn = (x * 7 + y * 11) % 16; let t = 0, s = E.share[i * T], sum = 0; const m = [0, 0, 0]; for (let k = 0; k < T; k++) { const v = E.share[i * T + k]; sum += v; for (let j = 0; j < 3; j++) m[j] += v * W.rgb[k][j]; }
    for (let k = 0; k < 16; k++) { const want = (k + .5) / 16 * sum; while (t < T - 1 && s < want) s += E.share[i * T + ++t]; const d = (DEAL[k] + turn) % 16, o = 4 * ((y * 4 + (d >> 2)) * 4 * nx + x * 4 + (d & 3)), q = W.rgb[t]; for (let j = 0; j < 3; j++) out[o + j] = sum ? .5 * q[j] + .5 * m[j] / sum : [150, 160, 95][j]; out[o + 3] = 255; } }
  return out; }
function setView(k, m = month) { view = k; month = m; if (k !== "basal") solo = null; for (const b of document.querySelectorAll(".lay")) b.setAttribute("aria-pressed", b.dataset.k === k); key(); paint(); if (E) table(); }
const swatch = l => l.colours ? `linear-gradient(90deg,${l.colours.slice(1, 6).map((c, i) => `${c} ${20 * i}% ${20 * i + 20}%`)})` : l.ramp ? `linear-gradient(90deg,${RAMPS[l.ramp]})` : `linear-gradient(90deg,${["birch", "oak", "elm", "lime", "pine"].map((t, i) => `${W.detail.colours[W.detail.labels.indexOf(t)] || "#7fa650"} ${20 * i}% ${20 * i + 20}%`)})`;
function key() {
  const l = cur(), one = l.key === "basal" && solo !== null; $("kname").textContent = (one ? cap(W.detail.labels[solo]) + " alone" : l.label) + (l.months ? `, ${month < 0 ? "whole year" : MONTH[month]}` : ""); $("kst").textContent = cap(l.status); $("kst").className = "st " + l.status; $("ktext").textContent = l.text;
  const ramp = !!l.ramp; $("bar").hidden = $("ends").hidden = !ramp; $("swatches").hidden = ramp;
  if (ramp) { const [a, b] = range(l), e = $("ends").children, d = b - a < 3 ? 2 : b - a < 12 ? 1 : 0; $("bar").style.background = `linear-gradient(90deg,${RAMPS[l.ramp]})`; e[0].textContent = fmt(a, d); e[1].textContent = l.agg === "sum" && month < 0 ? l.unit + " a year" : l.unit; e[2].textContent = fmt(b, d); }
  else { const seen = new Set(l.colours ? Array.from(l.data) : []), n = l.colours ? l.labels : W.detail.labels, C = l.colours || W.detail.colours; $("swatches").replaceChildren(...n.map((t, i) => [t, i]).filter(([, i]) => !l.colours || seen.has(i)).map(([t, i]) => { const s = el("i"); s.style.background = C[i]; return el("span", {}, s, cap(t)); })); if (l.colours && l.data.some((v, i) => v === NONE && W.land[i])) $("swatches").append(el("span", {}, "Hatched: no data")); }
  $("months").hidden = !l.months;
  if (l.months) {
    const c = W.c; l.means ||= MONTH.map((_, m) => { let s = 0, n = 0; for (let i = 0; i < c; i++) { const v = l.data[m * c + i]; if (v !== NONE && W.land[i]) { s += v; n++; } } return l.lo + s / Math.max(1, n) * l.step; });
    const lo = Math.min(0, ...l.means), hi = Math.max(...l.means, 1e-9), mk = (t, m, h, title) => { const b = el("button", {title}, ...(h === null ? [] : [Object.assign(el("b"), {style: `height:${h}px`})]), t); b.setAttribute("aria-pressed", month === m); b.onclick = () => setView(view, m); return b; };
    const y = mk("Year", -1, null, "The whole year"); y.className = "yr"; $("months").replaceChildren(...MONTH.map((n, m) => mk(n[0], m, 2 + 26 * (l.means[m] - lo) / (hi - lo), `${n}: ${fmt(l.means[m], l.digits || 0)} ${l.unit}`)), y);
  }
}
const GROUPS = ["Forest", "Fire", "Water", "Climate", "Ground"];
const matching = q => { const words = q.toLowerCase().split(/\s+/).filter(Boolean), N = W.names || {}; return [...W.detail.labels].sort().filter(t => { const s = [t, ...(N[t] || [])].join(" ").toLowerCase(); return words.every(w => s.includes(w)); }); }; // species with that common or Latin name
const press = (b, on) => { for (const o of b.parentNode.children) o.setAttribute("aria-pressed", o === b); on(); };
function controls() {
  const groups = [...new Set(G.layers.map(l => l.group))].sort((a, b) => GROUPS.indexOf(a) - GROUPS.indexOf(b));
  $("groups").replaceChildren(...groups.map(g => { const d = el("details", {open: true}, el("summary", {}, g)); for (const l of G.layers.filter(l => l.group === g)) { const s = el("i"); s.style.background = swatch(l); const b = el("button", {className: "lay", title: l.text}, s, l.label, el("span", {className: "st " + l.status, textContent: ["assumed", "invented"].includes(l.status) ? cap(l.status) : ""})); b.dataset.k = l.key; b.setAttribute("aria-pressed", l.key === view); b.onclick = () => setView(l.key); d.append(b); } return d; }));
  const O = [["rivers", "Rivers"], ["names", "Names"], ["contours", "Contours"], ["relief", "Relief"], ["cells", "Show cells"]].filter(([k]) => map.around || !["rivers", "names"].includes(k));
  $("over").replaceChildren(...O.map(([k, t]) => { const i = el("input", {type: "checkbox", checked: map.show[k]}); i.onchange = () => { map.show[k] = i.checked; paint(); }; return el("label", {}, i, t); }));
  $("acts").replaceChildren(...[{kind: "look"}, ...W.tools, ...(W.can_paint ? [{kind: "paint"}] : []), ...(W.can_drift ? [{kind: "seed"}] : []), ...(W.can_light ? [{kind: "fire"}] : [])].map((t, i) => { const b = el("button", {className: "act"}, icon(t.kind), {look: "Inspect", paint: "Paint", seed: "Seed", fire: "Light"}[t.kind] || cap(t.kind), el("kbd", {textContent: i + 1})); b.dataset.k = t.kind; b.setAttribute("aria-pressed", t.kind === tool); b.onclick = () => setTool(t.kind); return b; }));
  if (W.choices && W.choices.plant) $("what").replaceChildren(...W.choices.plant.map(x => el("option", {value: x, textContent: cap(x), selected: x === "oak"})));
  $("knobs").replaceChildren(...(W.knobs.length ? W.knobs.map(k => { const o = el("output"), i = el("input", {type: "range", min: k.min, max: k.max, step: k.step, value: k.value}), t = () => o.textContent = `${i.value} ${k.unit}`; i.setAttribute("aria-label", k.label); i.oninput = t; t(); i.onchange = () => serial(async () => { const r = await send("experiment", {part: k.part, knob: k.key, value: +i.value}); if (r) { W.notes = r.notes; k.value = +i.value; await ground(true); controls(); key(); paint(); notes(); say(`From year ${fmt(r.year)}: ${k.label.toLowerCase()} ${i.value} ${k.unit}.`); } }); return el("div", {}, el("label", {}, k.label, o), i); }) : [el("p", {textContent: "This run is marked scientific, so nothing can be changed by hand."})]), el("p", {textContent: "This is an experiment on the world, not something a person in it could do. It is written in the run's log."}));
  document.body.classList.toggle("fires", !!W.can_light); $("clim").querySelector("h3").textContent = W.knobs.some(k => k.part === "fire") ? "Change the climate and fire" : "Change the climate";
  notes(); key(); painter.world(); seeder.world();
}
function notes() { $("about").replaceChildren(...W.notes.map(n => el("div", {}, el("h3", {}, n.what + " ", el("span", {className: "st " + n.status.replace("prior", "assumed"), textContent: cap(n.status.replace("prior", "assumed"))})), el("p", {textContent: n.text}))), ...(map.around ? [el("div", {}, el("h3", {}, "Backdrop"), el("p", {textContent: "Rivers and names are today's, from Ordnance Survey open data, without channels people dug. River width is drawn from the length of river upstream. The faded land outside the frame is 1 km terrain and is not simulated. The model reads none of these."}))] : []), el("div", {}, el("h3", {}, "Made with"), el("p", {textContent: `weald ${W.settings.versions.weald.slice(0, 7)}, wold ${W.settings.versions.wold.slice(0, 7)}, seed ${W.settings.seed}${W.settings.precision === "float32" ? ", 32-bit numbers, for viewing only" : ""}.`}))); }

// ---- panels -----------------------------------------------------------------------------------------------
const cellRef = q => { if (!map.origin) return `${fmt(q.x * W.cell_m)} m east, ${fmt(q.y * W.cell_m)} m south`; const e = map.origin[0] + (q.x + .5) * W.cell_m, n = map.origin[1] - (q.y + .5) * W.cell_m, r = toRef(e / 1e4 | 0, n / 1e4 | 0), d = W.cell_m < 1000 ? 100 : 1000, k = W.cell_m < 1000 ? 3 : 2; return `${r.slice(0, 2)} ${String(e % 1e5 / d | 0).padStart(k, "0")} ${String(n % 1e5 / d | 0).padStart(k, "0")}`; };
function inside(q, r) { // land cells whose centres are in the circle, or the one cell under it
  const c = W.cell_m, out = [], x0 = Math.max(0, (q.mx - r) / c | 0), x1 = Math.min(W.nx - 1, (q.mx + r) / c | 0), y0 = Math.max(0, (q.my - r) / c | 0), y1 = Math.min(W.ny - 1, (q.my + r) / c | 0);
  if (r) for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) if (((x + .5) * c - q.mx) ** 2 + ((y + .5) * c - q.my) ** 2 <= r * r && W.land[y * W.nx + x]) out.push(y * W.nx + x);
  return out.length ? out : [q.y * W.nx + q.x];
}
const mean = (I, f) => { let s = 0, n = 0; for (const i of I) { const v = f(i); if (Number.isFinite(v)) { s += v; n++; } } return n ? s / n : NaN; };
const species = I => { const T = W.detail.labels.length, v = new Array(T).fill(0); for (const i of I) { const b = E.total[i] * W.detail.per / 255 / I.length; if (b) for (let t = 0; t < T; t++) v[t] += E.share[i * T + t] * b; } return v; };
function table() {
  const I = pick && inside(pick, pick.r), v = pick ? species(I) : E.h.mean;
  $("who").textContent = pick ? pick.r ? `${fmt(I.length)} cell${I.length === 1 ? "" : "s"} around ${cellRef(pick)}` : (W.land[I[0]] ? "Cell " : "Sea, ") + cellRef(pick) : W.settings.world === "island" ? "Invented island" : W.settings.name || W.size; $("unpick").hidden = !pick; const tot = v.reduce((a, b) => a + b, 0);
  const S = pick ? [[fmt(mean(I, i => G.elev[i])), "m high"], [fmt(mean(I, i => F.height[i] / 5)), pick.r ? "m, tall trees" : "m, tallest"], [fmt(mean(I, i => F.cover[i] / 2.55)) + "%", "cover"], [fmt(tot, 1), "m²/ha"]] : [...E.h.stats.map(s => { const m = /^([\d.]+%?) (.*)$/.exec(s); return m ? [fmt(+m[1].replace("%", "")) + (m[1].endsWith("%") ? "%" : ""), m[2]] : [s, ""]; }), [fmt(tot, 1), "m²/ha"], [rate ? fmt(rate, rate < 10 ? 1 : 0) : "–", "years/s"]];
  $("facts").replaceChildren(...S.map(([a, b]) => el("div", {}, el("b", {textContent: a}), el("small", {textContent: b}))));
  const L = v.map((x, i) => [x, i]).filter(a => a[0] >= .05).sort((a, b) => b[0] - a[0]).slice(0, 8); $("bare").hidden = L.length > 0;
  $("rows").replaceChildren(...L.map(([x, i]) => { const d = el("i"), c = el("canvas", {width: 128, height: 34}); d.style.background = W.detail.colours[i]; const r = el("tr", {title: `Show ${W.detail.labels[i]} alone on the map`, tabIndex: 0}, el("td", {}, d, cap(W.detail.labels[i])), el("td", {className: "trend"}, c), el("td", {className: "n", textContent: fmt(x, 1)}), el("td", {className: "n", textContent: fmt(100 * x / tot) + "%"})); if (solo === i && view === "basal") r.className = "on";
    r.onclick = () => { const off = solo === i && view === "basal"; if (off) { solo = null; setView("forest"); } else { solo = i; view = "basal"; setView("basal"); } }; r.onkeydown = e => { if (e.key === "Enter") r.onclick(); }; spark(c, i); return r; }));
}
function spark(c, i) { const h = hist.slice(-60).map(m => m.mean[i]), g = c.getContext("2d"), m = Math.max(1, ...h); if (h.length < 2) return; g.strokeStyle = "#1c2733"; g.lineWidth = 2.5; g.lineJoin = "round"; g.beginPath(); h.forEach((v, j) => g.lineTo(2 + j * 124 / (h.length - 1), 31 - 28 * v / m)); g.stroke(); }
function past() { const c = $("hist"), r = devicePixelRatio || 1, w = c.width = c.clientWidth * r, h = c.height = c.clientHeight * r, g = c.getContext("2d"), N = hist.length; if (!w || !N) return; const dx = w / Math.max(1, N - 1); $("h0").textContent = "Year " + fmt(hist[0].y); $("h1").textContent = "Year " + fmt(hist.at(-1).y);
  const cum = hist.map(m => { const t = m.mean.reduce((a, b) => a + b, 0) || 1; let s = 0; return m.mean.map(v => s += v / t); }), any = hist.map(m => m.mean.some(v => v > .05));
  W.detail.labels.forEach((_, i) => { g.fillStyle = W.detail.colours[i]; g.beginPath(); for (let j = 0; j < N; j++) g.lineTo(j * dx, h - (any[j] ? cum[j][i] : 0) * h); for (let j = N - 1; j >= 0; j--) g.lineTo(j * dx, h - (any[j] && i ? cum[j][i - 1] : 0) * h); g.fill(); }); }
$("hist").onmousemove = e => { const R = $("hist").getBoundingClientRect(), m = hist[Math.round((e.clientX - R.left) / R.width * (hist.length - 1))]; if (!m) return; const t = m.mean.reduce((a, b) => a + b, 0), top = m.mean.map((v, i) => [v, i]).sort((a, b) => b[0] - a[0]).slice(0, 3).filter(a => a[0] > .05); $("h0").textContent = `Year ${fmt(m.y)}: ${top.map(([v, i]) => `${W.detail.labels[i]} ${fmt(100 * v / t)}%`).join(", ") || "no trees"}`; }; $("hist").onmouseleave = () => { if (hist.length) $("h0").textContent = "Year " + fmt(hist[0].y); };
function status() {
  const A = E.h.actors, a = A.find(a => a.name === me); $("people").replaceChildren(...A.map(x => el("div", {className: "row"}, el("b", {textContent: x.name === me ? `You, ${me}` : x.name}), el("small", {textContent: x.policy ? "scripted" : ""}), el("span", {className: "num", textContent: x.free ? "no limit" : fmt(x.work) + " work"})))); if (!A.length) $("people").replaceChildren(el("p", {textContent: "Nobody is here."}));
  $("price").textContent = W.tools.length ? "With a limit, an actor gets 100 work a year. " + cap(W.tools.map(t => `${t.kind}ing a hectare costs ${t.per_ha}`).join(" and ")) + ". These prices are invented." : ""; if (a) { W.work = a.work; W.free = a.free; $("capped").checked = !a.free; } $("limit").hidden = !a; purse();
  if (W.kind === "recorded") { $("seek").value = next - 1; $("recat").textContent = "Year " + fmt(E.h.times.at(-1) / 12 | 0); }
}
const cost = () => { const t = W && W.tools.find(t => t.kind === tool); return t ? Math.PI * radius() ** 2 / 1e4 * t.per_ha : 0; };
const radius = () => brush[tool === "look" ? "look" : "act"]; // metres; 0 when inspecting is one cell
const least = () => tool === "look" && W ? .6 * W.cell_m : 10; // the smallest brush the slider gives above none
function resize(r, sliding) { const look = tool === "look"; r = Math.min(10000, r); if (look && r <= W.cell_m * .55) r = 0; else r = Math.max(10, r); brush[look ? "look" : "act"] = r && +r.toPrecision(2); if (look && pick) { pick = {...pick, r: brush.look}; if (E) table(); } if (!sliding) slide(); purse(); map.draw(); tip(); } // a pinned place takes the new size too
const slide = () => $("radius").value = radius() ? Math.max(tool === "look" ? .5 : 0, 100 * Math.log(radius() / least()) / Math.log(10000 / least())) : 0;
function purse() {
  if (!W || W.work === undefined) return; $("work").hidden = W.free; const m = W.work_max || 2000, c = Math.min(cost(), W.work), q = $("purse").children, r = radius(), h = Math.PI * r ** 2 / 1e4; q[0].style.width = 100 * W.work / m + "%"; q[1].style.left = 100 * (W.work - c) / m + "%"; q[1].style.width = 100 * c / m + "%"; $("left").textContent = `${fmt(W.work)} of ${fmt(m)}`;
  const size = !r ? "One cell" : `${r < 1000 ? fmt(r) + " m" : fmt(r / 1000, 1) + " km"} radius`; $("ro").textContent = !r || tool === "look" || tool === "paint" || W.free ? size + (r ? `, ${fmt(h, h < 10 ? 1 : 0)} ha` : "") : `${fmt(h, h < 10 ? 1 : 0)} ha for ${fmt(cost(), cost() < 10 ? 1 : 0)} work`; $("ro").style.color = !W.free && tool !== "look" && tool !== "paint" && cost() > W.work ? "var(--hot)" : "";
}
function setTool(k) { tool = k; document.body.classList.toggle("painting", k === "paint" || k === "seed"); $("paint").hidden = k !== "paint"; $("seed").hidden = k !== "seed"; if (k === "seed") seeder.open(); if (k === "paint") painter.open(); else if (hist.length) past(); for (const b of $("acts").children) b.setAttribute("aria-pressed", b.dataset.k === k); $("brush").hidden = k === "seed" || k === "fire"; $("fire").hidden = k !== "fire"; $("what").hidden = k !== "plant"; painter.drop(); painter.ready(); slide(); purse(); map.draw(); tip(); }

// ---- the pointer ------------------------------------------------------------------------------------------
const weather = () => ({month: +$("fmonth").value, dry_days: +$("fdry").value, wind: +$("fwind").value, source: +$("ffrom").value, hours: +$("fhours").value});
function torch(x) { // where it starts, and which way the wind takes it
  const w = weather(), a = (w.source + 90) * Math.PI / 180, l = 14 + 3 * w.wind, {x: p, y: q} = hover, X = p + l * Math.cos(a), Y = q + l * Math.sin(a);
  for (const [c, n] of [["#f7f6f0", 5], ["#b0134f", 2]]) { x.strokeStyle = c; x.lineWidth = n; x.beginPath(); x.arc(p, q, 5, 0, 7); if (w.wind) { x.moveTo(p + 5 * Math.cos(a), q + 5 * Math.sin(a)); x.lineTo(X, Y); for (const d of [2.6, -2.6]) { x.moveTo(X, Y); x.lineTo(X + 8 * Math.cos(a + d), Y + 8 * Math.sin(a + d)); } } x.stroke(); }
}
function light(p) { const how = weather(); serial(async () => { const r = await send("light", {place: p, how}); if (r) say(`Year ${fmt(r.year)}: it burned ${r.did.ha < .1 ? "under 0.1" : fmt(r.did.ha, r.did.ha < 100 ? 1 : 0)} ha and killed ${fmt(r.did["stems killed"])} trees.`); }); }
const ring = (x, a, b, r, c) => { x.beginPath(); x.arc(a, b, Math.max(3, r), 0, 7); x.lineWidth = 3.5; x.strokeStyle = "#f7f6f0"; x.stroke(); x.lineWidth = 1.75; x.strokeStyle = c; x.stroke(); };
map.marks = x => {
  if (!W || !E) return; const c = map.cam; if (tool === "paint") painter.dim(x);
  if (pick && pick.r) ring(x, ...map.toPx(pick.mx, pick.my), pick.r * c.s, "#b0134f"); else if (pick) { const [a, b] = map.toPx(pick.x * W.cell_m, pick.y * W.cell_m), s = W.cell_m * c.s; x.lineWidth = 4; x.strokeStyle = "#f7f6f0"; x.strokeRect(a, b, s, s); x.lineWidth = 2; x.strokeStyle = "#b0134f"; x.strokeRect(a, b, s, s); }
  for (const a of E.h.actors) if (a.policy) { const [q, r] = map.toPx(...a.place); x.beginPath(); x.moveTo(q, r); x.lineTo(q - 6, r - 11); x.arc(q, r - 14, 7, Math.PI * .85, Math.PI * .15); x.closePath(); x.fillStyle = "#b0134f"; x.strokeStyle = "#f7f6f0"; x.lineWidth = 2; x.stroke(); x.fill(); x.font = "600 12px 'Avenir Next',sans-serif"; x.lineWidth = 3; x.strokeText(a.name, q + 11, r - 10); x.fillStyle = "#1c2733"; x.fillText(a.name, q + 11, r - 10); }
  if (tool === "fire") { if (hover) torch(x); } else if (tool === "seed") seeder.marks(x); else if (tool !== "look") painter.marks(x); else if (hover && radius() && !(drag && drag.m)) ring(x, hover.x, hover.y, radius() * c.s, "#1c2733");
  const k = [50, 100, 200, 500, 1000, 2000, 5000, 10000].findLast(k => k * c.s < 130) || 50; $("sb").style.width = k * c.s + "px"; $("sl").textContent = k < 1000 ? k + " m" : k / 1000 + " km";
};
function tip() {
  const q = hover && W && F && E && map.cellAt(hover.x, hover.y), u = $("bar").firstChild; $("tip").hidden = !q || !!drag; u.hidden = true; $("where").textContent = q ? cellRef(q) : ""; if (!q) return; const i = q.y * W.nx + q.x, l = cur(), lead = F.taxon[i];
  const r = tool === "look" ? radius() : 0, I = inside(q, r), many = I.length > 1; let t;
  if (!many && !W.land[I[0]]) t = [el("b", {textContent: "Sea"})];
  else if (view === "forest" && many) { const v = species(I), sum = v.reduce((a, b) => a + b, 0), top = v.map((b, k) => [b, k]).sort((a, b) => b[0] - a[0]).slice(0, 3).filter(a => a[0] > .02 * sum && sum > .05); t = [el("b", {textContent: top.length ? top.map(([b, k]) => `${cap(W.detail.labels[k])} ${fmt(100 * b / sum)}%`).join(", ") : "Open ground"}), `  ·  ${fmt(mean(I, i => F.cover[i] / 2.55))}% cover, tall trees ${fmt(mean(I, i => F.height[i] / 5))} m`]; }
  else if (view === "forest") t = [el("b", {textContent: lead === 255 ? "Open ground" : cap(W.detail.labels[lead])}), lead === 255 ? "" : `, ${fmt(F.cover[i] / 2.55)}% cover, ${fmt(F.height[i] / 5)} m tall`];
  else { const V = values(l), v = l.colours ? 0 : mean(I, i => V[i]);
    if (l.colours) { const n = new Map(); for (const i of I) if (Number.isFinite(V[i])) n.set(V[i], (n.get(V[i]) || 0) + 1); const top = [...n].sort((a, b) => b[1] - a[1]).slice(0, 3); t = [el("b", {textContent: top.length ? top.map(([k, c]) => cap(l.labels[k]) + (many ? ` ${fmt(100 * c / I.length)}%` : "")).join(", ") : "No data"})]; }
    else if (!Number.isFinite(v)) t = [el("b", {textContent: "No data"})]; else { const [a, b] = range(l); u.hidden = false; u.style.left = `calc(${100 * Math.max(0, Math.min(1, (v - a) / (b - a)))}% - 1px)`; t = [el("b", {textContent: `${fmt(v, l.digits || 0)} ${l.unit === "0 to 1" ? "" : l.unit}`}), many ? " on average" : ""]; } }
  if (W.land[I[0]]) t.push(`  ·  ${fmt(mean(I, i => G.elev[i]))} m up`); if (many) t.push(`  ·  ${fmt(I.length)} cells`); $("tip").replaceChildren(...t); const w = $("tip").offsetWidth, off = Math.max(14, Math.min(120, radius() * map.cam.s) + 10); $("tip").style.left = Math.min(innerWidth - w - 8, hover.x + off) + "px"; $("tip").style.top = Math.max(6, hover.y - 34) + "px";
}
let drag = null; const cv = $("top");
cv.oncontextmenu = e => e.preventDefault();
cv.onpointerdown = e => { cv.focus({preventScroll: true}); if (tool === "fire" && e.button === 0 && !e.shiftKey) { if (W && E) light(map.toMap(e.clientX, e.clientY)); return; } if (tool !== "look" && tool !== "seed" && e.button === 0 && !e.shiftKey) { painter.down(e); return; } drag = {x: e.clientX, y: e.clientY, cx: map.cam.x, cy: map.cam.y, m: false}; try { cv.setPointerCapture(e.pointerId); } catch {} };
cv.onpointermove = e => { if (!W) return; hover = {x: e.clientX, y: e.clientY}; if (painter.busy()) painter.move(e); else if (drag) { const dx = e.clientX - drag.x, dy = e.clientY - drag.y; if (Math.hypot(dx, dy) > 5) { drag.m = true; cv.classList.add("drag"); } if (drag.m) { map.cam.x = drag.cx - dx / map.cam.s; map.cam.y = drag.cy - dy / map.cam.s; map.clamp(); map.draw(); } } else if (tool !== "look") map.draw(); tip(); };
cv.onpointerleave = () => { hover = null; map.draw(); tip(); };
cv.onpointercancel = () => { drag = null; painter.drop(); cv.classList.remove("drag"); map.draw(); };
cv.onpointerup = e => {
  if (painter.busy()) return painter.up();
  const d = drag; drag = null; cv.classList.remove("drag"); $("clim").hidden = true; if (!d || d.m || !W || !E) return; const q = map.cellAt(e.clientX, e.clientY); if (!q || tool !== "look") return;
  const r = radius(); pick = pick && pick.r === r && (r ? Math.hypot(pick.mx - q.mx, pick.my - q.my) < r / 3 : pick.x === q.x && pick.y === q.y) ? null : {...q, r}; table(); map.draw();
};
function work(path) { // clear or plant along a stroke, as the player
  const on = path.find(p => p[0] >= 0 && p[1] >= 0 && p[0] < map.W && p[1] < map.H), kind = tool, what = kind === "plant" ? $("what").value : ""; if (!on) return;
  serial(async () => { const r = await send("command", {actor: me, kind, place: on, size: radius(), what, path: path.length > 1 ? path : []}); if (r) say(`Year ${fmt(r.year)}: ${kind === "clear" ? "cleared" : "planted " + what + " on"} ${fmt(r.area_ha, 1)} ha${W.free ? "" : ` for ${fmt(r.cost)} work`}. ${Object.entries(r.did).map(([k, v]) => `${v.toLocaleString("en-GB")} ${k}`).join(", ")}.`); });
}
cv.addEventListener("wheel", e => { e.preventDefault(); if (W) map.zoom(Math.exp(-e.deltaY * (e.ctrlKey ? .01 : .0018)), e.clientX, e.clientY); }, {passive: false}); cv.ondblclick = () => {};
addEventListener("keydown", e => {
  if (/INPUT|SELECT|TEXTAREA/.test(e.target.tagName) && e.target.type !== "range" && e.target.type !== "checkbox" || document.querySelector("dialog[open]") || e.metaKey || e.ctrlKey || !W) return;
  if (e.key === " " && e.target.tagName !== "BUTTON") { e.preventDefault(); $("play").click(); } else if ("123456".includes(e.key)) { const b = $("acts").children[e.key - 1]; if (b) b.click(); } else if (e.key === "[" || e.key === "]") resize((radius() || W.cell_m * .5) * (e.key === "]" ? 1.25 : .8)); else if (e.key === "z" && tool === "paint") $("pundo").click(); else if (e.key === "+" || e.key === "=") map.zoom(1.3, innerWidth / 2, innerHeight / 2); else if (e.key === "-") map.zoom(1 / 1.3, innerWidth / 2, innerHeight / 2); else if (e.key === "0") map.fit(); else if (e.key === "Escape") { if (tool !== "look") setTool("look"); else { pick = null; if (E) table(); map.draw(); } }
});

// ---- choosing a world -------------------------------------------------------------------------------------
const LET = "ABCDEFGHJKLMNOPQRSTUVWXYZ", toRef = (e, n) => { const E = e / 10 | 0, N = n / 10 | 0, c = E + 10, r = 19 - N; return LET[(r / 5 | 0) * 5 + (c / 5 | 0) % 5] + LET[r % 5 * 5 + c % 5] + e % 10 + n % 10; };
const picker = new Picker($("gb")); picker.box = [...PLACES[0].box]; picker.pin = PLACES[0].pin; let loading = null;
const relief = () => loading ||= bin("/britain").then(r => { const n = r.h.nx * r.h.ny; picker.load(r.h, r.take16(n), r.take(n)); }).catch(e => { loading = null; throw e; });
const spot = () => PLACES.find(p => p.k === place), kept = () => spot() && !spot().pin; // a world with its own ground, not one cut for a box
function choose(k, box, look) {
  place = k; const p = spot(), was = +$("size").value; for (const b of $("places").children) b.setAttribute("aria-pressed", b.dataset.k === k);
  const S = p && p.s || CELLS; $("size").replaceChildren(...S.map(([v, t]) => el("option", {value: v, textContent: t}))); if (S.some(([v]) => v === was)) $("size").value = was;
  picker.fixed = k === "island"; $("widelab").hidden = k === "island"; if (p && p.box && !box) { picker.box = [...p.box]; picker.pin = p.pin || null; look = true; } picker.cell = k === "island" ? 100 : +$("size").value; if (picker.img && look) picker.look(); sized(); picker.draw();
}
picker.changed = () => { if (place === "island") return; if (spot()) choose("box", true); else sized(); };
function sized() { // what the chosen box costs, and whether it may be built
  const b = picker.box, w = (b[2] - b[0]) / 1000, h = (b[3] - b[1]) / 1000, c = +$("size").value, isle = place === "island"; if (document.activeElement !== $("bw")) $("bw").value = w; if (document.activeElement !== $("bh")) $("bh").value = h;
  const nx = isle ? c : w * 1000 / c, n = isle ? c * c : nx * h * 1000 / c, bad = isle ? "" : n > 40000 ? `That is ${fmt(n)} cells and the most is 40,000. Use larger cells or a smaller box.` : Math.min(nx, h * 1000 / c) < 10 ? `Too small. Each side needs at least ${c / 100} km at this cell size.` : ""; const v = 120000 / n * ($("model").value === "full" ? .55 : 1);
  $("est").textContent = bad || `${fmt(n)} cells. Roughly ${v < 10 ? fmt(v, 0) || "1" : fmt(Math.round(v / 10) * 10)} years a second once it runs. ${isle || kept() || c === 1000 ? "" : "The first time, the ground takes about 10 to 40 seconds to cut. After that it is kept."}`; $("est").className = bad ? "bad" : ""; $("new").disabled = $("newpaint").disabled = !!bad;
}
$("places").replaceChildren(...PLACES.map(p => { const b = el("button", {className: "place"}, el("b", {textContent: p.t}), el("small", {textContent: p.d})); b.dataset.k = p.k; b.onclick = () => choose(p.k); return b; }));
$("size").onchange = () => { picker.cell = +$("size").value; sized(); }; $("model").onchange = sized; for (const i of ["bw", "bh"]) $(i).oninput = () => { const w = +$("bw").value, h = +$("bh").value; if (w > 0 && h > 0 && w <= 300 && h <= 300) { picker.size(w, h); picker.changed(); } };
let asked = 0, typed = null; const hits = []; let hit = 0;
const go = r => { $("found").hidden = true; $("q").value = r.n; const b = picker.box; if (spot() && !(b[2] - b[0] === 1e4)) picker.box = [0, 0, 1e4, 1e4]; if (place === "island") $("size").replaceChildren(); picker.fixed = false; picker.pin = {n: r.n, x: r.x, y: r.y}; picker.centre(r.x, r.y); choose("box", true, true); };
const list = () => $("found").replaceChildren(...(hits.length ? hits.map((r, i) => { const b = el("button", {type: "button", className: i === hit ? "on" : ""}, el("span", {}, el("b", {textContent: r.n}), r.alt ? ` (${r.alt})` : ""), el("small", {textContent: [r.kind, r.area].filter(Boolean).join(", ")})); b.onclick = () => go(r); return b; }) : [el("p", {textContent: "Nothing by that name in Britain."})]));
$("q").oninput = () => { clearTimeout(typed); const t = $("q").value.trim(); if (t.length < 2) { $("found").hidden = true; return; } typed = setTimeout(async () => { const k = ++asked; const slow = setTimeout(() => { if (k === asked) { $("found").hidden = false; $("found").replaceChildren(el("p", {textContent: "Reading the names of Britain. The first search takes about 15 seconds."})); } }, 700); try { const r = await ask("/find", {text: t}); if (k === asked) { hits.splice(0, 99, ...r.places); hit = 0; $("found").hidden = false; list(); } } catch (e) { say(e.message); } finally { clearTimeout(slow); } }, 160); };
$("q").onkeydown = e => { if (e.key === "Escape" && !$("found").hidden) { e.preventDefault(); $("found").hidden = true; } else if (e.key === "Enter") { e.preventDefault(); if (!$("found").hidden && hits[hit]) go(hits[hit]); } else if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); if (hits.length) { hit = (hit + (e.key === "ArrowDown" ? 1 : hits.length - 1)) % hits.length; list(); } } };
const called = {lakes_fine: "Lake District", humber_fine: "Humber", humber: "Humber", island: "Island", britain: "Britain", place: "Place"}, named = (x, n) => n || x.square || called[x.world] || x.world;
async function menu() { const m = await ask("/menu"), b = (t, s, f) => { const x = el("button", {className: "run"}, el("b", {textContent: t}), el("small", {textContent: s})); x.onclick = () => { $("dworld").close(); f(); }; return x; }, L = m.worlds.filter(x => x.id !== id), R = m.runs;
  const S = m.starts || [];
  $("menu").replaceChildren(...(S.length ? [el("h3", {textContent: "Starting forests", style: "margin-top:18px"}), ...S.map(x => b(x.name, x.title, () => fresh({from: x.name, seed: dice()})))] : []), ...(L.length ? [el("h3", {textContent: "Open now", style: "margin-top:18px"}), ...L.map(x => b(named(x, x.name), `year ${fmt(x.years)}`, () => open_(x.id)))] : []), ...(R.length ? [el("h3", {textContent: "Saved runs", style: "margin-top:18px"}), ...R.map(x => { const on = el("button", {className: "b sm", textContent: "Carry on", title: "Open it as a live world, from its last year. The saved run stays as it is."}); on.onclick = () => { $("dworld").close(); wait("Opening the saved world", "It carries on from its last year."); serial(async () => open_((await ask("/resume", {name: x.name})).id)); }; return el("div", {className: "runrow"}, b(x.name, `${named(x, x.place)}, ${fmt(x.years)} years`, () => serial(async () => open_((await ask("/play", {name: x.name})).id, true))), on); })] : [])); }
const dice = () => 1 + Math.random() * 99999 | 0;
const fresh = (o, paintFirst) => { const cut = o.world === "place" && o.size < 1000; wait(cut ? `Cutting the ground of ${o.name}` : "Building the world", cut ? "Terrain, rivers, rock and climate, from files on this machine. 10 to 40 seconds the first time, quick after that." : "The first years take a few seconds."); setPlay(false); serial(async () => { try { open_((await ask("/new", o)).id, !paintFirst, paintFirst); } catch (e) { if (W) $("wait").hidden = true; throw e; } }); };
const begin = paintFirst => { $("dworld").close(); const own = kept(), b = picker.box, p = picker.pin, o = {world: own ? place : "place", size: +$("size").value, model: $("model").value, precision: $("precision").value, disturbance: $("disturbance").value, seed: dice()};
  if (!own) { o.box = b; o.name = p && p.x >= b[0] && p.x <= b[2] && p.y >= b[1] && p.y <= b[3] ? p.n : toRef((b[0] + b[2]) / 2e4 | 0, (b[1] + b[3]) / 2e4 | 0); } fresh(o, paintFirst); };
$("new").onclick = () => begin(false); $("newpaint").onclick = () => begin(true);

$("play").onclick = () => { if (ended && !playing) { next = 0; ended = false; hist = []; } setPlay(!playing); };
$("rate").replaceChildren(...[[5, "5"], [15, "15"], [60, "60"], [1000, "Max"]].map(([v, t]) => { const b = el("button", {textContent: t, title: v > 60 ? "As fast as the model runs" : `At most ${v} years a second`}); b.setAttribute("aria-pressed", v === speed); b.onclick = () => press(b, () => speed = v); return b; }));
$("fmonth").replaceChildren(...MONTH.map((m, i) => el("option", {value: i + 1, textContent: m, selected: i === 3})));
for (const [i, u] of [["fdry", "days"], ["fwind", "m/s"], ["fhours", "hours"]]) { const t = () => $(i + "o").textContent = `${$(i).value} ${u}`; $(i).oninput = t; t(); }
for (const b of document.querySelectorAll("[data-tab]")) b.onclick = () => { for (const o of document.querySelectorAll("[data-tab]")) o.setAttribute("aria-pressed", o === b); $("trees").hidden = b.dataset.tab !== "trees"; $("folk").hidden = b.dataset.tab !== "folk"; if (hist.length) past(); };
$("unpick").onclick = () => { pick = null; table(); map.draw(); }; $("bclim").onclick = () => $("clim").hidden = !$("clim").hidden; $("babout").onclick = () => $("dabout").showModal(); $("bworld").onclick = () => { $("dworld").showModal(); choose(place, true); $("q").focus(); menu().catch(e => say(e.message)); relief().then(() => { picker.look(); }).catch(e => say(e.message)); }; $("bsave").onclick = () => $("dsave").showModal();
$("bfull").onclick = () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen(); for (const b of document.querySelectorAll("[data-close]")) b.onclick = () => b.closest("dialog").close();
$("fsave").onsubmit = e => { e.preventDefault(); const name = $("sname").value; $("dsave").close(); serial(async () => { await ask(at("save"), {name}); say(`Saved as ${name}.`); }); };
$("radius").oninput = () => { const v = +$("radius").value; resize(v || tool !== "look" ? least() * (10000 / least()) ** (v / 100) : 0, true); }; $("capped").onchange = () => { const free = !$("capped").checked; serial(async () => { await send("free", {actor: me, free}); }); }; $("bot").onclick = () => serial(async () => { const r = await send("policy"); if (r) say(`${cap(r.name)} starts in the middle of the map. It obeys the same rules as you.`); });
$("seek").onchange = () => { const v = +$("seek").value; serial(async () => { queue = []; hist = []; next = v; ended = false; await pull(); flush(); if (playing) pump(); }); };
addEventListener("resize", () => { map.draw(); if ($("dworld").open) { picker.fit(); picker.draw(); } if (hist.length) past(); }); addEventListener("hashchange", () => { const k = location.hash.slice(1); if (k && k !== id) open_(k); }); requestAnimationFrame(tick);
addEventListener("load", () => location.hash.length > 1 ? open_(location.hash.slice(1)) : fresh({world: "lakes_fine", size: 100, model: "light", precision: "float64", seed: dice()}));
// After a mouse click the keys go back to the map, so space plays rather than pressing the last button again.
addEventListener("click", e => { const b = e.target.closest && e.target.closest("button"); if (b && e.detail && !b.closest("dialog")) b.blur(); });
for (const d of document.querySelectorAll("dialog")) d.addEventListener("close", () => $("top").focus({preventScroll: true}));
