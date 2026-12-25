<script lang="ts">
  // A run of one narrow strip, south to north: drawn wider than it is, with the mix of trees by northing beside it.
  import { draw, drawLess, layer, type About, type Run } from "./playback";
  import { fmt } from "./util";

  type Spot = { e: number; n: number };
  let { run: given, a, data, frame, relief, at, hover, pin, colour, solo, more, most }: { more: Float32Array | null /* against the run on the left */; most: number; run: Run; a: About; data: Awaited<ReturnType<typeof layer>>; frame: number; relief: boolean; at: Spot | null; hover: (p: Spot | null) => void; pin: (p: Spot | null) => void; colour: (name: string) => string; solo: boolean } = $props();
  const WIDE = 110, BAND = 10; // px; km
  const run = $derived(given), H = $derived(run.h), km = $derived(H.cell_m / 1000), long = $derived(H.ny * km), across = $derived(H.nx * km), top = $derived(H.north / 1000);
  const kinds = $derived(H.layers.filter((l) => l.key.startsWith("crown_")));
  let canvas: HTMLCanvasElement, tall = $state(0), crowns = $state.raw<Awaited<ReturnType<typeof layer>>[]>([]);

  $effect(() => {
    let live = true;
    crowns = [];
    Promise.all(kinds.map((l) => layer(run, l))).then((d) => live && (crowns = d)).catch(() => {});
    return () => (live = false);
  });
  $effect(() => {
    canvas.width = H.nx; canvas.height = H.ny;
    const img = new ImageData(H.nx, H.ny);
    if (more) drawLess(run, more, frame, most, img, relief); else draw(run, a, data, frame, img, relief);
    canvas.getContext("2d")!.putImageData(img, 0, 0);
  });
  /** For each band: how much of its land the crowns cover, up to all of it, split by kind. */
  const bands = $derived.by(() => {
    if (!crowns.length) return [];
    const n = Math.ceil(long / BAND), all = Array.from({ length: n }, () => new Float64Array(kinds.length)), land = new Float64Array(n), o = frame * H.cells;
    for (let i = 0; i < H.cells; i++) {
      if (!run.land[o + i]) continue;
      const b = Math.floor((((run.cell[i] / H.nx) | 0) * km) / BAND);
      land[b]++;
      kinds.forEach((l, k) => (all[b][k] += (l.lo + l.step * crowns[k][o + i]) / 1e4));
    }
    return all.flatMap((v, b) => {
      if (!land[b]) return [];
      const m = Array.from(v, (x) => x / land[b]), t = m.reduce((p, q) => p + q, 0), f = t > 1 ? 1 / t : 1;
      let x = 0;
      return [{ b, parts: m.map((q, k) => ({ k, w: q * f, x: (x += q * f) - q * f })).filter((q) => q.w > 0.002) }];
    });
  });
  const marks = $derived(Array.from({ length: Math.floor(top / 100) + 1 }, (_, k) => k * 100).filter((n) => n >= top - long && n <= top));
  const y = (n: number) => ((top - n) / long) * tall;
  const spot = (e: PointerEvent | MouseEvent): Spot => { const b = canvas.getBoundingClientRect(); return { e: H.west / 1000 + Math.max(0, Math.min(0.999, (e.clientX - b.left) / b.width)) * across, n: top - Math.max(0, Math.min(0.999, (e.clientY - b.top) / b.height)) * long }; };
  const inside = $derived(!!at && at.n <= top && at.n >= top - long && at.e >= H.west / 1000 && at.e <= H.west / 1000 + across);
</script>

<!-- svelte-ignore a11y_no_static_element_interactions, a11y_click_events_have_key_events -->
<div class={["p strip", { solo }]} onpointerdown={(e) => e.stopPropagation()} onpointerup={(e) => e.stopPropagation()} onwheel={(e) => e.stopPropagation()} onpointermove={(e) => { e.stopPropagation(); hover(spot(e)); }} onpointerleave={() => hover(null)} onclick={(e) => pin(spot(e))}>
  <div class="heads"><small>The strip</small><small>Under crowns, by kind</small></div>
  <div class="body" bind:clientHeight={tall}>
    <div class="ticks">{#each marks as n (n)}<small style:top="{y(n)}px">{n}</small>{/each}</div>
    <canvas bind:this={canvas} style:width="{WIDE}px"></canvas>
    <svg viewBox="0 0 1 {long}" preserveAspectRatio="none" shape-rendering="crispEdges" role="img" aria-label="Trees by distance north">
      {#each bands as r (r.b)}{#each r.parts as q (q.k)}<rect x={q.x} y={r.b * BAND} width={q.w} height={BAND} fill={colour(kinds[q.k].label)} />{/each}{/each}
    </svg>
    {#if inside}<i style:top="{y(at!.n)}px"></i>{/if}
  </div>
  <small>{fmt(across)} km wide, drawn {fmt((WIDE / across) / Math.max(0.01, tall / long))} times too wide. Figures: km north on the British grid.</small>
</div>

<style>
  .strip { position: absolute; top: 12px; right: 12px; bottom: 12px; width: 312px; padding: 10px 12px; display: flex; flex-direction: column; gap: 6px; cursor: crosshair; }
  .strip.solo { top: 68px; right: 240px; bottom: 116px; }
  .heads { display: flex; gap: 8px; margin-left: 36px; }
  .heads small:first-child { width: 110px; }
  .body { position: relative; flex: 1; min-height: 0; }
  .ticks small { position: absolute; left: 0; width: 28px; text-align: right; transform: translateY(-50%); }
  .strip .body canvas { position: absolute; left: 36px; top: 0; height: 100%; image-rendering: pixelated; background: #8bbcdc; cursor: inherit; }
  .strip .body svg { position: absolute; left: 154px; top: 0; width: calc(100% - 154px); height: 100%; background: #efede4; }
  i { position: absolute; left: 36px; right: 0; height: 1px; background: #b01050; pointer-events: none; }
</style>
