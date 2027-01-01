<script lang="ts">
  // Share of each species over time.
  import { app } from "./app.svelte";
  import { fmt, sum } from "./util";

  let canvas: HTMLCanvasElement, wide = $state(0), high = $state(0), at = $state<number | null>(null), up = $state(0), from: number | null = null, dragged = false;
  const lit = $derived(app.lit ? app.W!.detail.labels.indexOf(app.lit) : -1);

  $effect(() => {
    const H = app.hist, r = devicePixelRatio || 1, w = (canvas.width = wide * r), h = (canvas.height = high * r), g = canvas.getContext("2d")!, dx = w / Math.max(1, H.length - 1);
    if (!w || !H.length) return;
    const cum = H.map((m) => { const t = sum(m.mean) || 1; let s = 0; return m.mean.map((v) => (s += v / t)); }), any = H.map((m) => m.mean.some((v) => v > 0.05));
    app.W!.detail.colours.forEach((c, i) => {
      g.fillStyle = c; g.globalAlpha = lit < 0 || lit === i ? 1 : 0.2; g.beginPath();
      for (let j = 0; j < H.length; j++) g.lineTo(j * dx, h - (any[j] ? cum[j][i] : 0) * h);
      for (let j = H.length - 1; j >= 0; j--) g.lineTo(j * dx, h - (any[j] && i ? cum[j][i - 1] : 0) * h);
      g.fill();
    });
    g.globalAlpha = 1;
    const k = H.findLastIndex((m) => m.y <= app.year);
    if (k >= 0 && k < H.length - 1) { g.fillStyle = "#b0134f"; g.fillRect(k * dx - r / 2, 0, 1.5 * r, h); }
  });

  const under = $derived.by(() => {
    const m = at === null ? undefined : app.hist[Math.round(at * (app.hist.length - 1))];
    if (!m) return app.tell(app.hist[0]?.y ?? 0);
    const t = sum(m.mean);
    if (lit >= 0) return `${app.tell(m.y)}: ${app.lit} ${fmt((100 * m.mean[lit]) / (t || 1))}%`;
    const top = m.mean.map((v, i): [number, number] => [v, i]).sort((a, b) => b[0] - a[0]).slice(0, 3).filter((a) => a[0] > 0.05);
    return `${app.tell(m.y)}: ${top.map(([v, i]) => `${app.W!.detail.labels[i]} ${fmt((100 * v) / t)}%`).join(", ") || "no trees"}`;
  });

  /** The tree drawn under the pointer. */
  function band() {
    const m = at === null ? undefined : app.hist[Math.round(at * (app.hist.length - 1))], t = sum(m?.mean ?? []);
    if (!m || !m.mean.some((v) => v > 0.05)) return null;
    let s = 0;
    const k = m.mean.findIndex((v) => (s += v / t) >= up);
    return k < 0 ? null : app.W!.detail.labels[k];
  }
  const go = () => { const m = at === null ? null : app.hist[Math.round(at * (app.hist.length - 1))]; if (m) app.goto(m.y); };
  function point(e: PointerEvent) {
    at = Math.max(0, Math.min(1, e.offsetX / wide)); up = 1 - e.offsetY / high;
    if (e.type === "pointerdown") { from = e.offsetX; dragged = false; canvas.setPointerCapture(e.pointerId); }
    else if (e.type === "pointermove" && from !== null && (dragged ||= Math.abs(e.offsetX - from) > 3)) go();
    else if (e.type === "pointerup") { const t = band(); if (from !== null && !dragged) { if (t) app.light(t); else go(); } from = null; }
  }
</script>

<div id="past">
  <canvas id="hist" aria-label="Share of each species over time" bind:this={canvas} bind:clientWidth={wide} bind:clientHeight={high} title="Click a tree to pick it out on the map. Drag to see the map as it was then" onpointerdown={point} onpointermove={point} onpointerup={point} onpointercancel={() => (from = null)} onpointerleave={() => (at = null)}></canvas>
  <div id="histcap"><small>{under}</small><small>{app.tell(app.hist.at(-1)?.y ?? 0)}</small></div>
</div>
