// The tree painter: a mix of species and ages, how dense, on which ground, and a brush, an outline or the whole map.
"use strict";
const painter = (() => {
  const EX = { // examples to start from; nobody measured them
    "Old pinewood": {unit: "cover", amount: 45, rows: [["pine", 70, 80, 250], ["birch", 20, 20, 80], ["juniper", 5, 20, 80], ["rowan", 5, 10, 60]]},
    "Young birch and rowan": {unit: "cover", amount: 60, rows: [["birch", 70, 5, 30], ["rowan", 20, 5, 30], ["aspen", 10, 5, 30]]},
    "Upland oakwood": {unit: "cover", amount: 85, rows: [["oak", 60, 60, 200], ["birch", 20, 20, 60], ["hazel", 15, 10, 50], ["holly", 5, 20, 80]]},
    "Lowland mixed wood": {unit: "cover", amount: 90, rows: [["oak", 30, 40, 200], ["lime", 25, 40, 200], ["ash", 15, 20, 100], ["elm", 15, 30, 150], ["hazel", 15, 10, 60]]},
    "Wet wood": {unit: "cover", amount: 70, rows: [["alder", 60, 15, 80], ["willow", 25, 10, 50], ["birch", 15, 10, 50]]},
    "Pine plantation, one age": {unit: "stems", amount: 2000, rows: [["pine", 100, 40, 40]]}};
  const TOP = {cover: [5, 100, 5], stems: [50, 5000, 50]}, seg = (id, f) => { for (const b of $(id).children) b.onclick = () => { for (const o of $(id).children) o.setAttribute("aria-pressed", o === b); f(b.dataset.v); }; };
  let rows = [], mode = "replace", shape = "brush", habitats = null, growth = null, stroke = null, mask = null, undo = 0, seen = null;
  const stored = () => { try { return JSON.parse(localStorage.mixes || "{}"); } catch { return {}; } };
  const num = (v, d) => v.trim() === "" || !Number.isFinite(+v) ? d : +v, form = () => tool === "paint" ? shape : "brush"; // clearing and planting only have the brush
  const colour = n => W.detail.colours[W.detail.labels.indexOf(n)] || "#888";

  function use(m) { rows = m.rows.filter(r => W.detail.labels.includes(r[0])).map(([what, share, a, b]) => ({what, share, a, b})); $("unit").value = m.unit; unit(m.amount); draw(); }
  function unit(v) { const [lo, hi, st] = TOP[$("unit").value]; Object.assign($("amount"), {min: lo, max: hi, step: st}); $("amount").value = v; $("amountn").value = v; }
  function presets(sel) {
    const S = stored(), g = (t, o) => { const e = el("optgroup", {label: t}); e.append(...Object.keys(o).map(k => el("option", {value: t[0] + k, textContent: k}))); return e; };
    $("preset").replaceChildren(el("option", {value: "", textContent: "Your own mix"}), g("Examples, invented", EX), ...(Object.keys(S).length ? [g("Saved in this browser", S)] : [])); $("preset").value = sel || "";
    $("keepmix").textContent = $("preset").value[0] === "S" ? "Delete mix" : "Save mix";
  }
  const own = () => { if ($("preset").value) { $("preset").value = ""; $("keepmix").textContent = "Save mix"; } };
  const tall = (g, v, age) => g.h_max / (1 + (g.h_max / growth.h0 - 1) * Math.exp(-g.r * v * age));
  function note(r) { // what this ground does to that species at those ages
    const g = growth && growth.taxa.find(t => t.name === r.what); if (!g) return ["", false]; const v = g.vigour[1], no = Math.round(100 * g.dies); if (no > 97) return [`Too ${g.why} for it here, by weald's rules.`, true];
    const ok = v >= .1 ? v : g.vigour[2], a = tall(g, ok, r.a), b = tall(g, ok, r.b), t = fmt(a) === fmt(b) ? `About ${fmt(b)} m tall` : `About ${fmt(a)} to ${fmt(b)} m tall`;
    return [`${t} on ${v >= .1 ? "typical" : "the best"} ground here.${no >= 1 ? ` Too ${g.why} for it on ${no}% of it.` : ""}${r.b > g.oldest ? ` Fewer than 1 in 100 reach ${fmt(g.oldest)} years.` : ""}`, no > 50 || r.b > g.oldest];
  }
  function sums() {
    const t = rows.reduce((a, r) => a + r.share, 0); $("mixbar").replaceChildren(...rows.filter(r => r.share > 0).map(r => { const i = el("i"); i.style.cssText = `background:${colour(r.what)};flex:${r.share}`; return i; }));
    $("mixsum").textContent = !rows.length ? "Add a species from the list" : !t ? "Give at least one a share" : Math.abs(t - 100) < .01 ? "Adds up to 100%" : `Adds up to ${fmt(t, t % 1 ? 1 : 0)}, so it is scaled to 100%`; ready();
  }
  function add(what) { const left = 100 - rows.reduce((a, r) => a + r.share, 0); rows.push({what, share: left > 0 ? left : 10, a: 20, b: 60}); own(); draw(); }
  function list() { // every species weald knows, by any of its names
    const words = $("spq").value.toLowerCase().split(/\s+/).filter(Boolean), N = W.names || {}, all = [...W.detail.labels].sort(), hit = all.filter(t => { const s = [t, ...(N[t] || [])].join(" ").toLowerCase(); return words.every(w => s.includes(w)); });
    $("spq").placeholder = `Search ${all.length} species`; const top = $("splist").scrollTop;
    $("splist").replaceChildren(...hit.map(t => {
      const g = growth && growth.taxa.find(q => q.name === t), no = g ? Math.round(100 * g.dies) : 0, on = rows.some(r => r.what === t), dot = el("i"); dot.style.background = colour(t);
      const b = el("button", {title: `${on ? "Take out of" : "Add to"} the mix`}, dot, cap(t), el("em", {textContent: (N[t] || [""])[0]}), el("small", {className: no > 50 ? "bad" : "", textContent: !g ? "" : no > 97 ? `too ${g.why} here` : no >= 1 ? `too ${g.why} on ${no}%` : `up to ${fmt(g.h_max)} m`}), el("u", {textContent: on ? "✓" : ""})); b.dataset.t = t; b.setAttribute("aria-pressed", on);
      b.onclick = () => { if (on) { rows = rows.filter(r => r.what !== t); own(); draw(); } else add(t); const again = $("splist").querySelector(`[data-t="${t}"]`); if (again) again.focus({preventScroll: true}); }; return b;
    }), ...(hit.length ? [] : [el("p", {textContent: "No species by that name."})])); $("splist").scrollTop = top;
  }
  function draw() {
    $("mixrows").replaceChildren(...rows.map((r, i) => {
      const dot = el("i"), sel = el("select"), n = (k, name, max) => { const e = el("input", {className: "txt", type: "number", min: 0, max, value: r[k]}); e.setAttribute("aria-label", `${name}, ${r.what}`); return e; }, sh = n("share", "Share", 100), a = n("a", "Youngest", 1000), b = n("b", "Oldest", 1000), x = el("button", {className: "x", title: `Remove ${r.what}`, textContent: "×"}), s = el("small");
      sel.setAttribute("aria-label", "Species"); dot.style.background = colour(r.what); sel.append(...W.detail.labels.map(t => el("option", {value: t, textContent: cap(t), selected: t === r.what})));
      const tell = () => { const [t, bad] = note(r); s.textContent = t; s.className = bad ? "bad" : ""; };
      sel.onchange = () => { r.what = sel.value; own(); draw(); }; sh.oninput = () => { r.share = Math.max(0, num(sh.value, 0)); own(); sums(); };
      a.oninput = () => { r.a = Math.min(1000, Math.max(0, num(a.value, 0))); own(); if (r.a > r.b) { r.b = r.a; b.value = r.b; } tell(); }; b.oninput = () => { r.b = Math.min(1000, Math.max(0, num(b.value, 0))); own(); tell(); }; b.onchange = () => { if (r.b < r.a) { r.a = r.b; a.value = r.a; } tell(); };
      x.onclick = () => { rows.splice(i, 1); own(); draw(); }; tell(); return el("div", {className: "mrow"}, el("span", {className: "sp"}, dot, sel), sh, el("span", {className: "ag"}, a, "–", b), x, s);
    })); sums(); list();
  }
  const limits = () => { const p = (a, b, lo, hi) => { const x = num($(a).value, null), y = num($(b).value, null); return x === null && y === null ? null : [Math.max(lo, x ?? lo), Math.min(hi, y ?? hi)]; }; const o = {}, h = p("h0i", "h1i", -500, 5000), s = p("s0i", "s1i", 0, 90); if (h) o.height = h; if (s) o.slope = s; if (habitats) o.habitats = [...habitats]; return o; };
  function limited() {
    const l = limits(), t = []; if (l.height) t.push("height"); if (l.slope) t.push("slope"); if (l.habitats) t.push("habitat"); $("limsum").textContent = t.length ? "Limited by " + t.join(", ") : "No limits"; mask = null;
    if (W && G && (l.height || l.slope)) { // shade the cells that height or slope leaves out
      const c = el("canvas", {width: W.nx, height: W.ny}), g = c.getContext("2d"), m = g.createImageData(W.nx, W.ny), sl = G.layers.find(x => x.key === "slope"), S = sl && values(sl), out = (v, q) => q && (v < q[0] || v > q[1]);
      for (let i = 0; i < W.c; i++) if (W.land[i] && (out(G.elev[i], l.height) || S && out(S[i], l.slope))) m.data.set([28, 39, 51, 120], 4 * i); g.putImageData(m, 0, 0); mask = c;
    } if (W) map.draw(); ready();
  }
  function ready() {
    const ok = mode === "clear" || rows.some(r => r.share > 0); $("pmix").hidden = mode === "clear"; if (tool === "paint") $("brush").hidden = shape !== "brush"; $("pall").hidden = shape !== "all"; $("pall").disabled = !ok; $("pall").textContent = {replace: "Replace the whole area with this mix", fill: "Fill gaps over the whole area", clear: "Clear the whole area"}[mode];
    $("phow").textContent = shape === "brush" ? "Drag on the map to paint. The brush size is at the bottom of the screen, or [ and ]. Hold Shift to move the map." : shape === "outline" ? "Drag a line around the ground you want. Hold Shift to move the map." : "Everything inside the frame, within the limits above."; cv.style.cursor = "";
  }
  function state(r) { if (r.undo !== undefined) undo = r.undo; if (r.painted !== undefined) W.painted = r.painted; $("pundo").disabled = !undo; $("pstart").disabled = !W.painted; $("pstart").title = W.painted ? "Keep this place and what was painted at year 0, to start other runs from" : "Paint at year 0 first. What is painted later is not a starting forest."; }
  const big = n => n >= 1e6 ? `${fmt(n / 1e6, 1)} million` : fmt(n);
  function told(d, how) {
    const P = Object.entries(d.planted || {}), no = Object.entries(d["cannot live on %"] || {}), want = how.amount && how.amount.cover, t = [];
    if (how.mode === "clear") t.push(`Cleared ${big(d["stems felled"])} trees from ${fmt(d.ha, d.ha < 10 ? 1 : 0)} ha.`); else if (P.length) t.push(`Planted ${P.map(([k, v]) => `${big(v)} ${k}`).join(", ")} on ${fmt(d.ha, d.ha < 10 ? 1 : 0)} ha. Cover there is now ${fmt(d.cover)}%.`); else t.push(how.mode === "fill" && !no.length ? "Nothing planted: it is already that dense." : "Nothing planted.");
    if (no.length) t.push(`Left out where weald says they cannot live: ${no.map(([k, v]) => `${k} on ${v}% of it`).join(", ")}.`); else if (want && d.cover < .7 * want) t.push("Cover is lower than asked, because young trees have small crowns and planting stops at 10,000 a hectare."); return t.join(" ");
  }
  function apply(area) {
    const how = {mode}; if (mode !== "clear") Object.assign(how, {amount: {[$("unit").value]: +$("amountn").value}, mix: rows.filter(r => r.share > 0).map(r => ({what: r.what, share: r.share, ages: [Math.min(r.a, r.b), Math.max(r.a, r.b)]}))}); const where = limits();
    serial(async () => { const r = await send("paint", {area, where, how}); if (r) { state(r); say(told(r.did, how)); } });
  }
  $("pall").onclick = () => apply({shape: "all"}); $("pundo").onclick = () => { if (undo) serial(async () => { const r = await send("undo"); if (r) { state(r); say("Took back the last painting."); } }); };
  $("pclose").onclick = () => setTool("look"); $("spq").oninput = () => { $("splist").scrollTop = 0; list(); };
  $("spq").onkeydown = e => { const b = $("splist").querySelector("button"); if (e.key === "Enter" && b && $("spq").value.trim()) { e.preventDefault(); if (b.getAttribute("aria-pressed") !== "true") add(b.dataset.t); $("spq").value = ""; list(); } };
  $("preset").onchange = () => { const v = $("preset").value, m = v && (v[0] === "E" ? EX : stored())[v.slice(1)]; if (m) use(m); presets(v); };
  $("keepmix").onclick = () => { const v = $("preset").value, S = stored(); if (v[0] === "S") { delete S[v.slice(1)]; localStorage.mixes = JSON.stringify(S); presets(); return; } if (!rows.length) return; const n = (prompt("Name this mix") || "").trim().slice(0, 40); if (!n) return; S[n] = {unit: $("unit").value, amount: +$("amountn").value, rows: rows.map(r => [r.what, r.share, r.a, r.b])}; localStorage.mixes = JSON.stringify(S); presets("S" + n); };
  $("unit").onchange = () => { own(); unit($("unit").value === "cover" ? 40 : 1600); }; $("amount").oninput = () => { $("amountn").value = $("amount").value; own(); }; $("amountn").oninput = () => { $("amount").value = $("amountn").value; own(); };
  for (const i of ["h0i", "h1i", "s0i", "s1i"]) $(i).oninput = limited; seg("pmode", v => { mode = v; ready(); map.draw(); }); seg("pshape", v => { shape = v; ready(); map.draw(); });
  $("pstart").onclick = () => $("dstart").showModal(); $("fstart").onsubmit = e => { e.preventDefault(); const name = $("stname").value; $("dstart").close(); serial(async () => { await ask(at("keep-start"), {name}); say(`Kept as ${name}. Start new runs from it in the list of worlds.`); }); };

  const ink = () => (tool === "paint" ? mode : tool) === "clear" ? ["#b0134f", "#b0134f4d"] : ["#1f6a45", "#1f6a4559"];
  return {
    world() { // another world is open, or its climate has changed
      growth = null; if (seen !== id) { seen = id; undo = 0; habitats = null; for (const i of ["h0i", "h1i", "s0i", "s1i"]) $(i).value = ""; }
      const H = W.habitats || []; $("habs").hidden = H.length < 2; $("habs").replaceChildren(...H.map(h => { const b = el("button", {textContent: `${cap(h.label)} ${fmt(100 * h.share, h.share < .01 ? 1 : 0)}%`, title: "Share of the land"}); b.setAttribute("aria-pressed", !habitats || habitats.has(h.name)); b.onclick = () => { habitats ||= new Set(H.map(q => q.name)); habitats.has(h.name) ? habitats.delete(h.name) : habitats.add(h.name); if (!habitats.size || habitats.size === H.length) habitats = null; [...$("habs").children].forEach((c, i) => c.setAttribute("aria-pressed", !habitats || habitats.has(H[i].name))); limited(); }; return b; }));
      if (!rows.length && W.can_paint) { presets(); $("preset").value = "EOld pinewood"; use(EX["Old pinewood"]); } limited(); if (tool === "paint") this.open(); },
    open() { setPlay(false); if (view !== "forest") setView("forest"); state({}); draw(); limited(); if (!growth) { const k = id; ask(at("growth")).then(g => { if (k === id) { growth = g; draw(); } }).catch(() => {}); } },
    busy: () => !!stroke, spent() { undo = 0; $("pundo").disabled = true; }, drop() { stroke = null; }, ready,
    down(e) { if (form() === "all" || !W || !E) return true; if (tool === "paint" && mode !== "clear" && !rows.some(r => r.share > 0)) { say("Add a species to the mix first."); return true; } stroke = [map.toMap(e.clientX, e.clientY)]; try { cv.setPointerCapture(e.pointerId); } catch {} map.draw(); return true; },
    move(e) { const p = map.toMap(e.clientX, e.clientY), q = stroke.at(-1), least = Math.max(3 / map.cam.s, form() === "brush" ? radius() / 4 : 0); if (Math.hypot(p[0] - q[0], p[1] - q[1]) >= least) stroke.push(p); if (stroke.length > 590) stroke = stroke.filter((_, i) => i % 2 === 0); map.draw(); },
    up() { const p = stroke.map(([x, y]) => [Math.round(x * 10) / 10, Math.round(y * 10) / 10]); stroke = null; map.draw(); if (tool !== "paint") work(p); else if (shape === "brush") apply({shape, points: p, radius: radius()}); else if (p.length > 2) apply({shape, points: p}); else say("Drag a line around the ground you want."); },
    dim(x) { if (!mask) return; const [a, b] = map.toPx(0, 0); x.imageSmoothingEnabled = false; x.drawImage(mask, a, b, map.W * map.cam.s, map.H * map.cam.s); },
    marks(x) {
      const [line, fill] = ink(), s = map.cam.s, path = stroke && new Path2D(); if (stroke) stroke.forEach(([u, v], i) => { const [a, b] = map.toPx(u, v); i ? path.lineTo(a, b) : path.moveTo(a, b); });
      x.lineJoin = x.lineCap = "round"; if (stroke && form() === "brush") { x.strokeStyle = fill; x.lineWidth = 2 * radius() * s; if (stroke.length < 2) { const [a, b] = map.toPx(...stroke[0]); path.lineTo(a + .01, b); } x.stroke(path); }
      if (stroke && form() === "outline") { path.closePath(); x.fillStyle = fill; x.fill(path); x.lineWidth = 3.5; x.strokeStyle = "#f7f6f0"; x.stroke(path); x.lineWidth = 1.75; x.strokeStyle = line; x.stroke(path); }
      if (hover && form() === "brush") { x.beginPath(); x.arc(hover.x, hover.y, Math.max(3, radius() * s), 0, 7); if (!stroke) { x.fillStyle = fill; x.fill(); } x.lineWidth = 3.5; x.strokeStyle = "#f7f6f0"; x.stroke(); x.lineWidth = 1.75; x.strokeStyle = line; x.stroke(); }
    }};
})();
