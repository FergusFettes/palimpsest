<script lang="ts">
  // One run told several ways, such as by how many deer: a map of each side by side, on one clock.
  import Icon from "./Icon.svelte";
  import { nav } from "./nav.svelte";
  import { layer, open, type Raw, type Run } from "./playback";
  import { RAMPS } from "./ramps";
  import { fmt, rgb } from "./util";
  let { name }: { name: string } = $props();
  const INKS = ["#1f8a5c", "#b87408", "#b0134f", "#3f5f8f", "#5b4a7a"], SPEEDS = [5, 10, 20], WOODED = 20; // %: crowns that make a wood
  let run = $state.raw<Run | null>(null), got = $state.raw<Record<string, Raw>>({}), group = $state(""), trouble = $state(""), t = $state(0), playing = $state(false), speed = $state(10);
  let page: HTMLElement, wide = $state(0), tall = $state(0), at = $state<{ x: number; y: number } | null>(null);
  const maps: HTMLCanvasElement[] = $state([]);

  const H = $derived(run?.h), groups = $derived([...new Set(H?.layers.map((l) => l.group ?? "") ?? [])]);
  const arms = $derived(H?.layers.filter((l) => (l.group ?? "") === group).toSorted((p, q) => parseFloat(p.label) - parseFloat(q.label)) ?? []), ready = $derived(arms.length > 0 && arms.every((l) => got[l.key]));
  const short = (label: string) => label.split(",")[0];
  const long = $derived(H ? H.years_bp[0] - H.years_bp.at(-1)! : 1);
  $effect(() => { page.focus({ preventScroll: true }); open(name).then((r) => { run = r; group = r.h.layers[0].group ?? ""; }).catch((e: Error) => (trouble = e.message)); });
  $effect(() => { const r = run; if (r) for (const l of arms) if (!got[l.key]) layer(r, l).then((d) => (got = { ...got, [l.key]: d })).catch((e: Error) => (trouble = e.message)); });

  /** Whether each cell is a loch: the largest dead level piece of ground where no arm ever grows a tree. */
  const loch = $derived.by(() => {
    const out = new Uint8Array(H ? H.cells : 0);
    if (!run || !H || !ready) return out;
    const n = H.cells, T = H.years_bp.length, bare = new Uint8Array(n).fill(1), seen = new Uint8Array(n);
    for (const l of arms) { const d = got[l.key]; for (let i = 0; i < n * T; i++) if (d[i]) bare[i % n] = 0; }
    let best: number[] = [];
    for (let s = 0; s < n; s++) {
      if (!bare[s] || seen[s]) continue;
      const some = [s]; seen[s] = 1;
      for (let q = 0; q < some.length; q++) {
        const c = run.cell[some[q]], x = c % H.nx, y = (c / H.nx) | 0;
        for (const [a, b] of [[x - 1, y], [x + 1, y], [x, y - 1], [x, y + 1]]) { const i = a < 0 || b < 0 || a >= H.nx || b >= H.ny ? -1 : run.at[b * H.nx + a]; if (i >= 0 && bare[i] && !seen[i] && Math.abs(run.shade[i] - 1) < 0.02) { seen[i] = 1; some.push(i); } }
      }
      if (some.length > best.length) best = some;
    }
    if (best.length > n / 50) for (const i of best) out[i] = 1;
    return out;
  });

  /** The two pictures a moment lies between, and how far on from the first. */
  const moment = $derived.by(() => { if (!H) return { k: 0, m: 0, e: 0 }; const y = H.years_bp[0] - t, m = H.years_bp.findIndex((b) => b <= y + 1e-9), j = m < 0 ? H.years_bp.length - 1 : m, k = Math.max(0, j - 1); return { k, m: j, e: j === k ? 0 : (H.years_bp[k] - y) / (H.years_bp[k] - H.years_bp[j]) }; });
  const crowns = (d: Raw, i: number, none = 255) => { const n = H!.cells, a = d[moment.k * n + i], b = d[moment.m * n + i]; return a === none || b === none ? NaN : a + (b - a) * moment.e; };
  const size = $derived(H ? Math.max(1, Math.min((wide - 40 - 20 * (arms.length - 1)) / Math.max(1, arms.length) / H.nx, (tall - 330) / H.ny)) : 0);
  const TABLE = (() => { const c = RAMPS.green.map(rgb); return Array.from({ length: 101 }, (_, q) => { const v = (q / 100) * (c.length - 1), j = Math.min(c.length - 2, v | 0); return c[j].map((x, k) => x + (c[j + 1][k] - x) * (v - j)); }); })();
  function paint(c: HTMLCanvasElement, d: Raw) {
    const r = run!, g = c.getContext("2d")!, img = g.createImageData(H!.nx, H!.ny), px = img.data;
    for (let i = 0; i < H!.cells; i++) {
      const p = 4 * r.cell[i], v = crowns(d, i), s = r.shade[i], ink = loch[i] ? [139, 188, 220] : Number.isNaN(v) ? [205, 200, 192] : TABLE[Math.round(Math.max(0, Math.min(100, v)))], q = loch[i] ? 1 : s;
      px[p] = ink[0] * q; px[p + 1] = ink[1] * q; px[p + 2] = ink[2] * q; px[p + 3] = 255;
    }
    g.putImageData(img, 0, 0);
  }
  $effect(() => { void [moment, loch, size]; if (ready) arms.forEach((l, k) => maps[k] && paint(maps[k], got[l.key])); });

  /** The part of the ground that is wood, %, in each picture: of what is told of, less the loch. */
  const lines = $derived(!ready ? [] : arms.map((l) => H!.years_bp.map((_, f) => { let n = 0, w = 0; const d = got[l.key], o = f * H!.cells; for (let i = 0; i < H!.cells; i++) if (!loch[i] && d[o + i] !== l.none) { n++; if (d[o + i] >= WOODED) w++; } return n ? (100 * w) / n : 0; })));
  const now = (k: number) => (lines[k] ? lines[k][moment.k] + (lines[k][moment.m] - lines[k][moment.k]) * moment.e : 0);

  $effect(() => {
    if (!playing) return;
    let id = 0, last = performance.now();
    const step = (n: number) => { t = Math.min(long, t + ((n - last) / 1000) * speed); last = n; if (t >= long) playing = false; else id = requestAnimationFrame(step); };
    id = requestAnimationFrame(step);
    return () => cancelAnimationFrame(id);
  });
  function toggle() { if (!playing && t >= long) t = 0; playing = !playing; }
  const go = (by: number) => { playing = false; t = Math.max(0, Math.min(long, Math.round(t) + by)); };
  function keys(e: KeyboardEvent) {
    if (document.querySelector("dialog[open]") || e.metaKey || e.ctrlKey) return;
    if (e.key === "Escape") nav.shut();
    else if (e.key === " " && (e.target as Element).tagName !== "BUTTON") { e.preventDefault(); toggle(); }
    else if (e.key === ",") go(-5); else if (e.key === ".") go(5);
  }
  function point(e: PointerEvent & { currentTarget: HTMLCanvasElement }) { const b = e.currentTarget.getBoundingClientRect(), x = Math.floor((e.clientX - b.left) / size), y = Math.floor((e.clientY - b.top) / size); at = H && x >= 0 && y >= 0 && x < H.nx && y < H.ny ? { x, y } : null; }
  function here(key: string, k: number) {
    if (!at) return `${fmt(now(k))} % wooded`;
    const i = run!.at[at.y * H!.nx + at.x];
    if (i < 0) return "";
    const v = crowns(got[key], i);
    return loch[i] ? "Loch" : Number.isNaN(v) ? "Not told of" : `Here: ${fmt(v)} % under crowns`;
  }
  const W = 640, HIGH = 150, L = 34, B = 20, px = (y: number) => L + (y / long) * (W - L - 8), py = (v: number) => HIGH - B - (v / 100) * (HIGH - B - 8);
  function seek(e: PointerEvent & { currentTarget: SVGSVGElement }) { if (e.type === "pointermove" && !e.buttons) return; const b = e.currentTarget.getBoundingClientRect(); playing = false; t = Math.max(0, Math.min(long, ((((e.clientX - b.left) / b.width) * W - L) / (W - L - 8)) * long)); }
</script>

<svelte:window onkeydown={keys} bind:innerHeight={tall} />
<main id="beast" class="isle arms" bind:this={page} bind:clientWidth={wide} tabindex="-1" aria-label={H?.title ?? "Runs side by side"}>
  <header>
    <Icon name="split" /><h1>{H?.title ?? "Runs side by side"}</h1>
    <span></span>
    <button class="b sm" onclick={() => nav.shut()}>Close <kbd>Esc</kbd></button>
  </header>
  {#if H && ready}
    <div class="bar">
      <button class="go" title="Play or pause (space)" aria-label={playing ? "Pause" : "Play"} onclick={toggle}><Icon name={playing ? "pause" : "play"} /></button>
      <b class="when">Year {fmt(t)} of {long}</b>
      <input type="range" min="0" max={long} step="0.1" bind:value={t} oninput={() => (playing = false)} aria-label="Year" />
      <div class="seg" role="group" aria-label="Speed, years a second">{#each SPEEDS as v (v)}<button aria-pressed={speed === v} title="{v} years a second" onclick={() => (speed = v)}>{v}</button>{/each}</div>
      <label>Ground <select bind:value={group}>{#each groups as g (g)}<option>{g}</option>{/each}</select></label>
    </div>
    <div class="isles">
      {#each arms as l, k (k)}
        <figure style:width="{size * H.nx}px">
          <figcaption><b><i style:background={INKS[k]}></i>{short(l.label)}{H.told ? " a km²" : ""}</b></figcaption>
          <div class="over" style:width="{size * H.nx}px" style:height="{size * H.ny}px">
            <canvas bind:this={maps[k]} width={H.nx} height={H.ny} onpointermove={point} onpointerleave={() => (at = null)}></canvas>
            {#if at}<span style:left="{at.x * size}px" style:top="{at.y * size}px" style:width="{size}px" style:height="{size}px"></span>{/if}
          </div>
          <p class="num">{here(l.key, k)}</p>
        </figure>
      {/each}
    </div>
    <div class="keys"><span>Bare <i class="long" style:background="linear-gradient(90deg,{RAMPS.green})"></i> all under crowns</span><span><i style:background="#cdc8c0"></i>Not told of</span><span><i style:background="#8bbcdc"></i>Loch</span></div>
    <div class="lines">
      <div><b>Wooded, % of the ground told of, in the run on show</b>
        <svg viewBox="0 0 {W} {HIGH}" role="img" aria-label="Wooded, through time" onpointerdown={seek} onpointermove={seek}>
          {#each [0, 50, 100] as v (v)}<line x1={L} x2={W - 8} y1={py(v)} y2={py(v)} stroke="var(--rule)" /><text x={L - 5} y={py(v) + 4} text-anchor="end">{v}</text>{/each}
          {#each [25, 50, 75, 100].filter((v) => v <= long) as v (v)}<text x={px(v)} y={HIGH - 5} text-anchor={v === long ? "end" : "middle"}>year {v}</text>{/each}
          {#each lines as l, k (k)}<polyline points={l.map((v, i) => `${px(H.years_bp[0] - H.years_bp[i]).toFixed(1)},${py(v).toFixed(1)}`).join(" ")} fill="none" stroke={INKS[k]} stroke-width="2" stroke-linejoin="round" />{/each}
          <line x1={px(t)} x2={px(t)} y1="4" y2={HIGH - B} stroke="var(--ink)" />
        </svg>
      </div>
      {#if H.told}
        <div><b>{H.told.what}, %</b>
          <table><thead><tr><th></th>{#each H.told.when as w (w)}<th>{w}</th>{/each}</tr></thead><tbody>
            {#each arms as l, k (l.key)}{#if H.told.by[l.key]}<tr><td><i style:background={INKS[k]}></i>{short(l.label)}</td>{#each H.told.by[l.key] as [mid, lo, hi], j (j)}<td class="num">{fmt(mid, mid < 10 ? 1 : 0)} <small>{fmt(lo, lo < 10 ? 1 : 0)} to {fmt(hi, hi < 10 ? 1 : 0)}</small></td>{/each}</tr>{/if}{/each}
          </tbody></table>
          <p class="how">{H.told.how}</p>
        </div>
      {/if}
    </div>
    <p class="sub">The run kept a picture every {H.years_bp[0] - H.years_bp[1]} years; between them the page blends one into the next. The loch is told by its level ground. {H.faults} {H.credit} <button class="link" onclick={() => nav.about(name)}>How this run was made</button></p>
  {:else}<p class="none">{trouble || "Reading the run…"}</p>{/if}
</main>
