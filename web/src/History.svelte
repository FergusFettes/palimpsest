<script lang="ts">
  // Share of each species over time.
  import { app } from "./app.svelte";
  import { fmt, sum } from "./util";

  let canvas: HTMLCanvasElement, wide = $state(0), high = $state(0), at = $state<number | null>(null);

  $effect(() => {
    const H = app.hist, r = devicePixelRatio || 1, w = (canvas.width = wide * r), h = (canvas.height = high * r), g = canvas.getContext("2d")!, dx = w / Math.max(1, H.length - 1);
    if (!w || !H.length) return;
    const cum = H.map((m) => { const t = sum(m.mean) || 1; let s = 0; return m.mean.map((v) => (s += v / t)); }), any = H.map((m) => m.mean.some((v) => v > 0.05));
    app.W!.detail.colours.forEach((c, i) => {
      g.fillStyle = c; g.beginPath();
      for (let j = 0; j < H.length; j++) g.lineTo(j * dx, h - (any[j] ? cum[j][i] : 0) * h);
      for (let j = H.length - 1; j >= 0; j--) g.lineTo(j * dx, h - (any[j] && i ? cum[j][i - 1] : 0) * h);
      g.fill();
    });
    const k = H.findLastIndex((m) => m.y <= app.year);
    if (k >= 0 && k < H.length - 1) { g.fillStyle = "#b0134f"; g.fillRect(k * dx - r / 2, 0, 1.5 * r, h); }
  });

  const under = $derived.by(() => {
    const m = at === null ? undefined : app.hist[Math.round(at * (app.hist.length - 1))];
    if (!m) return app.tell(app.hist[0]?.y ?? 0);
    const t = sum(m.mean), top = m.mean.map((v, i): [number, number] => [v, i]).sort((a, b) => b[0] - a[0]).slice(0, 3).filter((a) => a[0] > 0.05);
    return `${app.tell(m.y)}: ${top.map(([v, i]) => `${app.W!.detail.labels[i]} ${fmt((100 * v) / t)}%`).join(", ") || "no trees"}`;
  });
</script>

<div id="past">
  <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
  <canvas id="hist" aria-label="Share of each species over time" bind:this={canvas} bind:clientWidth={wide} bind:clientHeight={high} title="Click to see the map as it was then" onclick={() => { const m = at === null ? null : app.hist[Math.round(at * (app.hist.length - 1))]; if (m) app.goto(m.y); }} onmousemove={(e) => (at = e.offsetX / wide)} onmouseleave={() => (at = null)}></canvas>
  <div id="histcap"><small>{under}</small><small>{app.tell(app.hist.at(-1)?.y ?? 0)}</small></div>
</div>
