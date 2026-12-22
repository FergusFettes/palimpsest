// Seed that blows in from outside the map: from which side, how much, and of which species.
"use strict";
const seeder = (() => {
  const EDGES = ["north", "east", "south", "west"];
  let how = null, kept = {seeds: .3, cover: 60}; // the amount last used each way
  const unit = () => how.edges.length ? "cover" : "seeds", amount = () => how.amount[unit()];
  const to = v => unit() === "cover" ? v : v ? .01 * 10 ** (v / 25) : 0, from = a => unit() === "cover" ? a : a ? Math.max(1, 25 * Math.log10(a / .01)) : 0; // 0.01 to 100 seeds, evenly by tens
  const total = () => W.detail.labels.reduce((a, t) => a + (how.mix[t] || 0), 0), usual = () => ({edges: [], amount: {seeds: +(.02 * W.detail.labels.length).toFixed(6)}, mix: Object.fromEntries(W.detail.labels.map(t => [t, 1]))});
  const push = () => { if (total()) put(JSON.parse(JSON.stringify(how))); }, put = d => { serial(async () => { const r = await send("drift", {how: d}); if (r) { W.drift = d; W.notes = r.notes; notes(); } }); };
  function amountText() {
    const a = amount(), c = unit() === "cover"; $("sdo").textContent = !a ? "None" : c ? `${fmt(a)}% cover` : `${a < 1 ? a.toPrecision(1) : a < 10 ? fmt(a, 1) : fmt(a)} a m²`; $("sdhow").textContent = c ? "How dense the wood beyond is" : "How much falls, a year";
    $("sdtext").textContent = c ? `As if a wood of this mix stood along the ${how.edges.join(" and ")} edge${how.edges.length > 1 ? "s" : ""}. Each species sheds and spreads its own way: birch in clouds, oak in handfuls. Most lands within a few hundred metres.` : "The same on every hectare, wherever the trees are. The mix is counted in seeds.";
  }
  function share() {
    const t = total(); $("sdbar").replaceChildren(...W.detail.labels.filter(n => how.mix[n] > 0).map(n => { const i = el("i"); i.style.cssText = `background:${tint(n)};flex:${how.mix[n]}`; return i; }));
    for (const l of $("sdlist").querySelectorAll("label")) { const v = how.mix[l.dataset.t] || 0; l.className = v ? "" : "off"; l.lastChild.textContent = v ? `${fmt(100 * v / t, 100 * v / t < 1 ? 1 : 0)}%` : "–"; }
    $("sdnote").textContent = t ? "" : "Give at least one species a share. Until then nothing changes.";
  }
  const tint = n => W.detail.colours[W.detail.labels.indexOf(n)] || "#888";
  function list() {
    const most = Math.max(...Object.values(how.mix), 1e-9), hit = matching($("sdq").value); $("sdq").placeholder = `Search ${W.detail.labels.length} species`;
    $("sdlist").replaceChildren(...hit.map(t => { const dot = el("i"), r = el("input", {type: "range", min: 0, max: 100, step: 1, value: 100 * (how.mix[t] || 0) / Math.max(most, 1e-9)}), l = el("label", {title: (W.names && W.names[t] || [""])[0]}, dot, cap(t), r, el("output")); dot.style.background = tint(t); l.dataset.t = t; r.setAttribute("aria-label", `Share of ${t}`);
      r.oninput = () => { how.mix[t] = +r.value; share(); }; r.onchange = push; return l; }), ...(hit.length ? [] : [el("p", {textContent: "No species by that name."})])); share();
  }
  function draw() { // shares are kept on a scale of 0 to 100, the largest being 100, so a slider can be moved against the rest
    const most = Math.max(...Object.values(how.mix), 0); if (most) for (const t in how.mix) how.mix[t] *= 100 / most;
    for (const b of $("rose").children) b.setAttribute("aria-pressed", b.dataset.e ? how.edges.includes(b.dataset.e) : !how.edges.length); $("sdr").value = from(amount()); amountText(); list(); map.draw();
  }
  const mix = f => { how.mix = Object.fromEntries(W.detail.labels.map((t, i) => [t, f(t, i)])); draw(); push(); };
  for (const b of $("rose").children) b.onclick = () => {
    const e = b.dataset.e; kept[unit()] = amount(); how.edges = e ? EDGES.filter(k => (k === e) !== how.edges.includes(k)) : []; how.amount = {[unit()]: kept[unit()]}; draw(); push(); };
  $("sdr").oninput = () => { how.amount = {[unit()]: +(+to(+$("sdr").value)).toPrecision(2)}; amountText(); map.draw(); }; $("sdr").onchange = push; $("sdq").oninput = list;
  $("sdsame").onclick = () => mix(() => 100); $("sdnone").onclick = () => { how.mix = {}; draw(); };
  $("sdmap").onclick = () => { const m = E.h.mean; if (m.some(v => v > .01)) mix((_, i) => m[i] > .01 ? m[i] : 0); else say("No trees on the map yet."); };
  $("sdreset").onclick = () => { how = usual(); draw(); put(usual()); }; $("sclose").onclick = () => setTool("look");
  return {
    world() { how = W.drift ? JSON.parse(JSON.stringify(W.drift)) : null; if (tool === "seed" && how) draw(); },
    open() { if (view !== "forest") setView("forest"); draw(); },
    marks(x) { // arrows across the sides it comes over
      if (!how || !amount()) return; const [l, t] = map.toPx(0, 0), w = map.W * map.cam.s, h = map.H * map.cam.s; x.lineCap = x.lineJoin = "round";
      for (const e of how.edges) { const flat = e === "north" || e === "south", n = Math.max(3, Math.round((flat ? w : h) / 90)), s = e === "north" || e === "west" ? 1 : -1;
        for (const [c, k] of [["#f7f6f0", 5], ["#1f6a45", 2.2]]) { x.strokeStyle = c; x.lineWidth = k; x.beginPath(); for (let i = 0; i < n; i++) { const p = (i + .5) / n, a = flat ? l + p * w : l + (s > 0 ? 0 : w), b = flat ? t + (s > 0 ? 0 : h) : t + p * h, q = (m, o) => flat ? [a + o, b + s * m] : [a + s * m, b + o]; x.moveTo(...q(-13, 0)); x.lineTo(...q(17, 0)); x.moveTo(...q(10, -6)); x.lineTo(...q(17, 0)); x.lineTo(...q(10, 6)); } x.stroke(); } }
    }};
})();
