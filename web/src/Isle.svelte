<script lang="ts">
  // Runs of one island side by side on one clock, with every deer where it was at the end of each month.
  import Icon from "./Icon.svelte";
  import { nav } from "./nav.svelte";
  import { RAMPS } from "./ramps";
  import { ask, bin } from "./server";
  import { cap, fmt, MONTH, rgb } from "./util";

  type Kept = { name: string; start: number; seed: number; picks: string; years: number };
  type Row = { year: number; deer: number; wooded: number; over: number; grass: number };
  type Head = Kept & { nx: number; ny: number; cell: number; frames: number; taxa: string[]; colours: string[]; wights: string; rows: Row[] };
  type Run = { h: Head; months: Uint32Array; from: Float64Array; z: Int16Array; over: Uint16Array; cell: Uint16Array; kind: Uint16Array; dry: Uint8Array; crowns: Uint8Array; lead: Uint8Array; grass: Uint8Array; shade: Float32Array; km2: number };
  const LINES = ["#1f8a5c", "#b87408", "#b0134f"], DEER = ["#f2b705", "#d1361f", "#1c2733"], WHO = ["Calves", "Hinds", "Stags"], SPEEDS = [3, 12, 36], VIEWS = [["lead", "Leading tree"], ["crowns", "Crown cover"], ["grass", "Grass"]] as const;
  let runs = $state.raw<Run[]>([]), wanted = $state(0), trouble = $state(""), t = $state(0), playing = $state(false), speed = $state(12), view = $state<"lead" | "crowns" | "grass">("lead"), herd = $state(true), at = $state<{ x: number; y: number } | null>(null), page: HTMLElement, wide = $state(0), tall = $state(0);
  const maps: HTMLCanvasElement[] = $state([]);

  async function read(k: Kept): Promise<Run> {
    const r = (await bin<Head>("/isle", { name: k.name }))!, h = { ...k, ...r.h }, n = h.nx * h.ny, m = h.frames;
    const months = new Uint32Array(r.take(4 * k.years * 12).slice().buffer), from = new Float64Array(months.length + 1);
    months.forEach((v, i) => (from[i + 1] = from[i] + v));
    const all = from[months.length], z = new Int16Array(r.take16(n).buffer), over = r.take16(n * m), cell = r.take16(all), kind = r.take16(all), dry = r.take(n), crowns = r.take(n * m), lead = r.take(n * m), grass = r.take(n * m);
    const up = (x: number, y: number) => z[Math.max(0, Math.min(h.ny - 1, y)) * h.nx + Math.max(0, Math.min(h.nx - 1, x))];
    const shade = Float32Array.from({ length: n }, (_, i) => { const x = i % h.nx, y = (i / h.nx) | 0; return 1 - Math.max(-0.07, Math.min(0.24, (up(x + 1, y) - up(x - 1, y) + up(x, y + 1) - up(x, y - 1)) / 700)); }); // light from the north-west
    return { h, months, from, z, over, cell, kind, dry, crowns, lead, grass, shade, km2: (dry.reduce((a, v) => a + v, 0) * h.cell ** 2) / 1e6 };
  }
  $effect(() => {
    page.focus({ preventScroll: true });
    ask<Kept[]>("/isles").then(async (list) => { const some = list.slice(0, 3); wanted = some.length; for (const k of some) runs = [...runs, await read(k)]; }).catch((e) => (trouble = e.message));
  });

  const long = $derived(runs.length ? Math.max(...runs.map((r) => r.months.length)) : 1);
  const year = $derived(Math.floor(t / 12) + 1), when = $derived(`Year ${year}, ${MONTH[t % 12]}`);
  const called = (r: Run) => (r.h.start ? `${r.h.start < 2 ? "A few deer let loose" : "Many deer let loose"}` : "No deer");
  const one = $derived(runs[0]?.h), size = $derived(one ? Math.max(2, Math.floor(devicePixelRatio * Math.min((wide - 40 - 28 * (wanted - 1)) / wanted / one.nx, (tall - 440) / one.ny)) / devicePixelRatio) : 0);

  const ramp = (name: string) => { const c = RAMPS[name].map(rgb); return (q: number) => { const v = Math.max(0, Math.min(1, q)) * (c.length - 1), j = Math.min(c.length - 2, v | 0); return c[j].map((x, k) => x + (c[j + 1][k] - x) * (v - j)); }; };
  const green = ramp("green"), hay = ramp("dry");
  function paint(r: Run, c: HTMLCanvasElement) {
    const { nx, ny } = r.h, d = devicePixelRatio, s = Math.round(size * d), n = nx * ny, f = Math.min(r.h.frames - 1, Math.floor((t + 1) / 12)) * n, g = c.getContext("2d")!; // the wood is that of the last December
    if (c.width !== nx * s || c.height !== ny * s) { c.width = nx * s; c.height = ny * s; }
    g.clearRect(0, 0, c.width, c.height);
    const col = r.h.colours.map(rgb), bare = [232, 229, 221];
    for (let i = 0; i < n; i++) {
      if (!r.dry[i]) continue;
      const v = view === "lead" ? (r.lead[f + i] ? col[r.lead[f + i] - 1] : bare) : view === "crowns" ? green(r.crowns[f + i] / 200) : hay((r.grass[f + i] * 20) / 3000), l = r.shade[i];
      g.fillStyle = `rgb(${v[0] * l},${v[1] * l},${v[2] * l})`;
      g.fillRect((i % nx) * s, ((i / nx) | 0) * s, s, s);
    }
    if (herd && t < r.months.length) for (let k = r.from[t], w = Math.max(2, Math.round(1.5 * d)); k < r.from[t + 1]; k++) {
      const i = r.cell[k], o = r.kind[k] & 16383; // each deer keeps its own spot within whatever cell it is in
      g.fillStyle = DEER[r.kind[k] >> 14];
      g.fillRect(((i % nx) + (o & 127) / 128) * s, (((i / nx) | 0) + (o >> 7) / 128) * s, w, w);
    }
    if (at) { g.strokeStyle = "#1c2733"; g.lineWidth = d; g.strokeRect(at.x * s - d, at.y * s - d, s + 2 * d, s + 2 * d); }
  }
  $effect(() => { void [t, view, herd, at, size]; runs.forEach((r, k) => maps[k] && paint(r, maps[k])); });

  $effect(() => {
    if (!playing) return;
    let id = 0, last = performance.now(), owed = 0;
    const step = (now: number) => { owed += ((now - last) / 1000) * speed; last = now; if (owed >= 1) { t = Math.min(long - 1, t + Math.floor(owed)); owed %= 1; } if (t >= long - 1) playing = false; else id = requestAnimationFrame(step); };
    id = requestAnimationFrame(step);
    return () => cancelAnimationFrame(id);
  });
  function toggle() { if (!playing && t >= long - 1) t = 0; playing = !playing; }
  const go = (by: number) => { playing = false; t = Math.max(0, Math.min(long - 1, t + by)); };
  function keys(e: KeyboardEvent) {
    if (document.querySelector("dialog[open]") || e.metaKey || e.ctrlKey) return;
    if (e.key === "Escape") nav.shut();
    else if (e.key === " " && (e.target as Element).tagName !== "BUTTON") { e.preventDefault(); toggle(); }
    else if (e.key === ",") go(-1); else if (e.key === ".") go(1);
  }
  function point(e: PointerEvent & { currentTarget: HTMLCanvasElement }) { const b = e.currentTarget.getBoundingClientRect(), x = Math.floor((e.clientX - b.left) / size), y = Math.floor((e.clientY - b.top) / size); at = one && x >= 0 && y >= 0 && x < one.nx && y < one.ny ? { x, y } : null; }
  function here(r: Run) {
    const now = r.months[t] ?? 0;
    if (!at) return `${fmt(now)} deer, ${fmt(now / r.km2, 1)} a km²`;
    const n = r.h.nx * r.h.ny, i = at.y * r.h.nx + at.x, f = Math.min(r.h.frames - 1, Math.floor((t + 1) / 12)) * n;
    if (!r.dry[i]) return "Sea or fresh water";
    let d = 0;
    for (let k = r.from[t]; k < (r.from[t + 1] ?? 0); k++) if (r.cell[k] === i) d++;
    return `${r.lead[f + i] ? `${cap(r.h.taxa[r.lead[f + i] - 1])}, crowns over ${fmt(r.crowns[f + i] / 2)} %` : "Open"}, ${fmt(r.z[i])} m up, ${fmt(d)} deer`;
  }

  const W = 640, H = 128, L = 34, B = 20;
  const charts = $derived([{ title: "Deer, a km² of land in October", get: (r: Row) => r.deer, unit: "" }, { title: "Land under wood, %", get: (r: Row) => 100 * r.wooded, unit: " %" }].map((c) => {
    const most = Math.max(1, ...runs.flatMap((r) => r.h.rows.map(c.get))), p = 10 ** Math.floor(Math.log10(most / 3)), step = [1, 2, 5, 10].map((k) => k * p).find((k) => most / k <= 4)!, top = Math.ceil(most / step) * step;
    return { ...c, top, ups: Array.from({ length: Math.round(top / step) + 1 }, (_, i) => i * step), y: (v: number) => H - B - (v / top) * (H - B - 8) };
  }));
  const px = (v: number) => L + (v / (long / 12)) * (W - L - 6);
  function seek(e: PointerEvent & { currentTarget: SVGSVGElement }) { if (e.type === "pointermove" && !e.buttons) return; const b = e.currentTarget.getBoundingClientRect(); t = Math.max(0, Math.min(long - 1, Math.round(((((e.clientX - b.left) / b.width) * W - L) / (W - L - 6)) * long))); }
  const grown = $derived(one ? one.taxa.map((name, k) => ({ name, k })).filter(({ k }) => runs.some((r) => r.lead.includes(k + 1))) : []);
</script>

<svelte:window onkeydown={keys} bind:innerHeight={tall} />
<main id="beast" class="isle" bind:this={page} bind:clientWidth={wide} tabindex="-1" aria-label="Deer on Arran">
  <header>
    <Icon name="isle" /><h1>Deer on Arran</h1>
    <span></span>
    <button class="b sm" onclick={() => nav.shut()}>Close <kbd>Esc</kbd></button>
  </header>
  {#if one}
    <p class="lead">Arran's own hills, soils and weather, with every tree cleared away at the start. Seed blows in, and nobody shoots the deer. Can they keep the wood from coming back?</p>
    <div class="bar">
      <button class="go" title="Play or pause (space)" aria-label={playing ? "Pause" : "Play"} onclick={toggle}><Icon name={playing ? "pause" : "play"} /></button>
      <b class="when">{when}</b>
      <input type="range" min="0" max={long - 1} bind:value={t} oninput={() => (playing = false)} aria-label="Month" />
      <div class="seg" role="group" aria-label="Speed, months a second">{#each SPEEDS as v (v)}<button aria-pressed={speed === v} title="{v} months a second" onclick={() => (speed = v)}>{v}</button>{/each}</div>
      <div class="seg" role="group" aria-label="What the ground shows">{#each VIEWS as [k, name] (k)}<button aria-pressed={view === k} onclick={() => (view = k)}>{name}</button>{/each}</div>
      <label><input type="checkbox" bind:checked={herd} /> Deer</label>
    </div>
    <div class="isles">
      {#each { length: wanted } as _, k (k)}{let r = $derived(runs[k])}
        <figure style:width="{size * one.nx}px">
          <figcaption><b><i style:background={LINES[k]}></i>{r ? called(r) : "Reading…"}</b><small>{r?.h.start ? `${fmt(r.h.start, r.h.start % 1 ? 1 : 0)} a km² at first` : ""}</small></figcaption>
          <canvas bind:this={maps[k]} style:width="{size * one.nx}px" style:height="{size * one.ny}px" onpointermove={point} onpointerleave={() => (at = null)}></canvas>
          <p class="num">{r ? here(r) : ""}</p>
        </figure>
      {/each}
    </div>
    <div class="keys">
      {#if view === "lead"}<span><i style:background="#e8e5dd"></i>Open</span>{#each grown as g (g.name)}<span><i style:background={one.colours[g.k]}></i>{cap(g.name)}</span>{/each}
      {:else}<span>{view === "crowns" ? "No crowns" : "No grass"} <i class="long" style:background="linear-gradient(90deg,{RAMPS[view === 'crowns' ? 'green' : 'dry']})"></i> {view === "crowns" ? "all under crowns" : "3 t a hectare or more, live and dead, in December"}</span>{/if}
      {#if herd}{#each WHO as w, k (w)}<span><i class="dot" style:background={DEER[k]}></i>{w}</span>{/each}{/if}
    </div>
    <div class="lines">
      {#each charts as c (c.title)}
        <div><b>{c.title}</b>
          <svg viewBox="0 0 {W} {H}" role="img" aria-label={c.title} onpointerdown={seek} onpointermove={seek}>
            {#each c.ups as v (v)}<line x1={L} x2={W - 6} y1={c.y(v)} y2={c.y(v)} stroke="var(--rule)" /><text x={L - 5} y={c.y(v) + 4} text-anchor="end">{+v.toPrecision(3)}</text>{/each}
            {#each [0, 25, 50, 75, 100].filter((v) => v <= long / 12) as v (v)}<text x={px(v)} y={H - 5} text-anchor={v === 100 ? "end" : "middle"}>{v ? `year ${v}` : ""}</text>{/each}
            {#each runs as r, k (r.h.name)}<polyline points={r.h.rows.map((w) => `${px(w.year - 0.2).toFixed(1)},${c.y(c.get(w)).toFixed(1)}`).join(" ")} fill="none" stroke={LINES[k]} stroke-width="2" stroke-linejoin="round" />{/each}
            <line x1={px(t / 12)} x2={px(t / 12)} y1="4" y2={H - B} stroke="var(--ink)" />
          </svg>
          <small>{#each runs as r, k (r.h.name)}{let w = $derived(r.h.rows[Math.min(r.h.rows.length, year) - 1])}<span><i style:background={LINES[k]}></i>{called(r)} <b class="num">{fmt(c.get(w), 1)}{c.unit}</b></span>{/each}</small>
        </div>
      {/each}
    </div>
    <p class="sub">Each deer is one the model followed, shown in the {one.cell} m cell it was in at the end of the month; its place inside the cell is made up. The wood is that of the last December. "Under wood" is land where crowns cover at least half the cell. One run of each, with the same chance draws; wights runs three. No wolves, sheep or people. Not checked against any real island. wights {one.wights}.</p>
  {:else}<p class="none">{trouble || "Reading the island…"}</p>{/if}
</main>
