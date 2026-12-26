<script lang="ts">
  import { untrack, type Snippet } from "svelte";
  import FindPlace, { type Found } from "./FindPlace.svelte";
  import { nav } from "./nav.svelte";
  import Here from "./Here.svelte";
  import Place from "./Place.svelte";
  import Section from "./Section.svelte";
  import Strip from "./Strip.svelte";
  import Through from "./Through.svelte";
  import Pinned from "./Pinned.svelte";
  import { DIFF, draw, frameAt, drawLess, floor, layer, less, line as history, means, oldAt, oldLand, oldPicture, read, small, type Entry, type Event, type Run, type Spot as Ground } from "./playback";
  import { RAMPS } from "./ramps";
  import { fmt, sum, toRef, words } from "./util";

  type Spot = { e: number; n: number }; type Cut = { a: Spot; b: Spot }; type Lines = { coast: Path2D; rivers: { path: Path2D; wide: number }[] };
  let { tops = [], grounds = [], lay, need, seek, solo = false, marks = false, reading = false, nums = {}, dock, ticks, faults = "", can = null, run: given, key, list, year, relief, at, hover,  mark, pick, change, box: want, first = null, pins = false, lines = null, coast = true, rivers = true, cut = null, cutting = false, recut, pinned = null, pin }: { tops?: Run[] /* finer runs of small ground, laid over this one, the finest last */; grounds?: Ground[]; lay: (name: string) => void; need: (name: string) => Promise<Run | null>; seek: (bp: number) => void; solo?: boolean /* the only map: it fills the page and the panels lie on it */; marks?: boolean; reading?: boolean; nums?: Record<string, number>; dock?: Snippet; ticks?: Snippet; faults?: string; can?: ((e: number, n: number, bp: number, name: string) => void) | null; pins?: boolean; lines?: Lines | null; coast?: boolean; rivers?: boolean; cut?: Cut | null; cutting?: boolean; recut: (c: Cut | null) => void; pinned?: Spot | null; pin: (p: Spot | null) => void; first?: Run | null; /* take this run's layer of the same name and show how much more it has */ box: ((e: number, n: number, bp: number) => void) | null; run: Run; key: string; list: Entry[]; year: number; relief: boolean; at: { e: number; n: number } | null; hover: (p: { e: number; n: number } | null) => void; mark: Event | null; pick: (e: Event | null) => void; change: (run: string, key?: string) => void } = $props();

  const run = $derived(given), view = $derived(nav.view);
  let foot = $state(0), all = $state(false);
  let box: HTMLDivElement, canvas: HTMLCanvasElement, w = $state(0), h = $state(0), data: Awaited<ReturnType<typeof layer>> | null = $state.raw(null), of = $state(""), failed = $state(""), line: (number | null)[][] = $state.raw([]);
  const H = $derived(run.h), a = $derived(H.layers.find((l) => l.key === key)!), km = $derived(H.cell_m / 1000);
  const frame = $derived.by(() => { const k = H.years_bp.findIndex((y) => y <= year); return k < 0 ? H.years_bp.length - 1 : k; });
  const over = $derived(year < H.years_bp.at(-1)! ? "This run ends in " : year > H.years_bp[0] ? "This run begins in " : "");
  const now = $derived(over ? [] : H.events.filter((e) => e.bp >= H.years_bp[frame] && (frame === 0 || e.bp < H.years_bp[frame - 1])));
  const before = $derived(H.events.findLast((e) => e.bp >= (H.years_bp[frame - 1] ?? Infinity))), after = $derived(H.events.find((e) => e.bp < H.years_bp[frame]));
  const px = (e: number, n: number) => ({ x: w / 2 + (e / 1000 - view.x) * view.s, y: h / 2 + (view.y - n / 1000) * view.s });
  const thin = $derived(H.ny > 8 * H.nx && H.nx * km <= 60); // a strip, too narrow to read on the map
  const ready = $derived(data && of === run.name + "/" + key);
  const groups = $derived([...new Set(H.layers.map((l) => l.group ?? ""))]);
  const sort = $derived(H.layers.some((l) => l.key.startsWith("share_")) ? "share_" : "crown_"), shares = $derived(H.layers.filter((l) => l.key.startsWith(sort)));
  const mix = $derived(shares.length > 1 && (key === "lead" || key.startsWith(sort)));
  const spot = $derived(ready && at ? read(run, a, data!, frame, (at.e * 1000 - H.west) / H.cell_m, (H.north - at.n * 1000) / H.cell_m) : null);

  $effect(() => {
    const id = run.name + "/" + key, r = run, l = a;
    failed = "";
    layer(r, l).then((d) => { if (id === run.name + "/" + key) { data = d; of = id; } }).catch((e: Error) => (failed = e.message));
  });
  const same = $derived(first?.h.layers.find((l) => l.key === key && !l.labels) ?? null);
  let others: Awaited<ReturnType<typeof layer>> | null = $state.raw(null), otherOf = $state("");
  $effect(() => {
    if (!first || !same) return;
    const id = first.name + "/" + key;
    layer(first, same).then((d) => { others = d; otherOf = id; }).catch((e: Error) => (failed = e.message));
  });
  const more = $derived.by(() => {
    if (!first || !same || !ready || a.labels || otherOf !== first.name + "/" + key) return null;
    const k = first.h.years_bp.findIndex((y) => y <= year);
    return less({ run: first, a: same, data: others!, frame: k < 0 ? first.h.years_bp.length - 1 : k }, { run, a, data: data!, frame });
  });
  let most = $state(1), mostOf = "";
  $effect.pre(() => { // the colours reach the largest difference met so far, but for one cell in fifty, so that years can be told apart
    if (!more) return;
    const id = `${first!.name}/${run.name}/${key}`, some = more.filter((v) => !Number.isNaN(v)).map(Math.abs).sort(), p = some[(some.length * 0.98) | 0] || a.step, t = 10 ** Math.floor(Math.log10(p));
    const nice = [1, 2, 5, 10].find((k) => k * t >= p * 0.999)! * t;
    if (id !== mostOf || nice > untrack(() => most)) { mostOf = id; most = nice; }
  });
  const gap = $derived.by(() => { if (!more) return null; let s = 0, n = 0; for (const v of more) if (!Number.isNaN(v)) { s += v; n++; } return n ? s / n : null; });
  const signed = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(a.digits ?? 0)} ${a.unit}`;
  const under = $derived.by(() => {
    if (!more || !at) return "";
    const x = Math.floor((at.e * 1000 - H.west) / H.cell_m), y = Math.floor((H.north - at.n * 1000) / H.cell_m), i = x < 0 || y < 0 || x >= H.nx || y >= H.ny ? -1 : run.at[y * H.nx + x];
    return i < 0 || Number.isNaN(more[i]) ? "" : signed(more[i]);
  });

  // pollen: a pair of bars a site, counted beside modelled; none where a run says nothing
  const grains = $derived.by(() => {
    const P = run.pollen;
    if (!pins || !P || over) return [];
    return P.sites.flatMap((s) => { const t = s.times.find((t) => year <= t.bp && year > t.bp - P.step); return t ? [{ ...s, ...t, id: s.site + s.east }] : []; });
  });
  let site = $state("");
  const told = $derived(grains.find((g) => g.id === site) ?? null);
  const stack = (v: number[]) => { let y = 0; return v.map((s, k) => { y += s; return { k, h: 30 * s, y: 30 * (1 - y) }; }).filter((b) => b.h > 0.2); };

  $effect(() => {
    const id = run.name + "/" + key, keys = mix ? shares.map((l) => l.key) : a.labels || a.still ? [] : [key];
    line = [];
    if (keys.length) means(run, keys).then((m) => { if (id === run.name + "/" + key) line = m; }).catch(() => {});
  });

  // the same chart for one pinned cell
  const spotCell = $derived.by(() => { if (!pinned) return -1; const x = Math.floor((pinned.e * 1000 - H.west) / H.cell_m), y = Math.floor((H.north - pinned.n * 1000) / H.cell_m); return x < 0 || y < 0 || x >= H.nx || y >= H.ny ? -1 : run.at[y * H.nx + x]; });
  let own = $state.raw<(number | null)[][] | null>(null);
  $effect(() => {
    const id = `${run.name}/${key}/${spotCell}`, use = mix ? shares : a.labels || a.still ? [] : [a];
    own = null;
    if (spotCell >= 0 && use.length) history(run, use.map((l) => l.key), [spotCell]).then((r) => {
      if (id === `${run.name}/${key}/${spotCell}`) own = use.map((l) => Array.from(r.got[l.key], (v, i) => (!r.land[i] || v === l.none ? null : l.lo + l.step * v)));
    }).catch((e: Error) => (failed = e.message));
  });
  const shown = $derived(own ?? line), whose = $derived(own ? "this place" : !line.length ? "" : thin ? "the strip" : run.over); // run.over comes with the line

  let old = $state.raw<Awaited<ReturnType<typeof oldLand>>>(null); // land the run leaves out, laid faintly under it
  $effect(() => { oldLand().then((o) => (old = o)).catch(() => {}); });
  const outside = $derived(!!old && !!at && ready && !spot && oldAt(old, year, at.e, at.n));
  // the runs laid on top: each keeps its own squares and shows the picture it has for the year
  const above = $derived(first ? [] : tops.map((r) => { const { frame, out } = frameAt(r.h, year); return { r, a: r.h.layers.find((l) => l.key === key) ?? null, frame, out }; }));
  let lain = $state.raw<Record<string, Awaited<ReturnType<typeof layer>>>>({});
  $effect(() => { for (const { r, a } of above) { const id = r.name + "/" + key; if (a && !untrack(() => lain)[id]) layer(r, a).then((d) => (lain = { ...lain, [id]: d })).catch((e: Error) => (failed = e.message)); } });
  const sheets = new Map<string, { pic: HTMLCanvasElement; born: number; on: boolean }>();
  $effect(() => {
    for (const name of [...sheets.keys()]) if (!above.some((t) => t.r.name === name)) sheets.delete(name);
    for (const { r, a, frame, out } of above) {
      const d = lain[r.name + "/" + key], s = sheets.get(r.name) ?? { pic: Object.assign(document.createElement("canvas"), { width: r.h.nx, height: r.h.ny }), born: 0, on: false };
      sheets.set(r.name, s);
      s.on = !!a && !!d && !out;
      if (!s.on) { if (!a || out) s.born = 0; continue; }
      const g = s.pic.getContext("2d")!, i = g.createImageData(r.h.nx, r.h.ny);
      draw(r, a!, d, frame, i, relief);
      g.putImageData(i, 0, 0);
      s.born ||= performance.now();
    }
    show();
  });
  const within = (r: Run, p: { e: number; n: number }) => { const x = Math.floor((p.e * 1000 - r.h.west) / r.h.cell_m), y = Math.floor((r.h.north - p.n * 1000) / r.h.cell_m); return x < 0 || y < 0 || x >= r.h.nx || y >= r.h.ny ? -1 : r.at[y * r.h.nx + x]; };
  /** What each laid run says under the pointer, the finest first. */
  const says = $derived(at ? above.toReversed().flatMap(({ r, a, frame, out }) => { const d = lain[r.name + "/" + key]; if (!a || !d || out || within(r, at) < 0) return []; const v = read(r, a, d, frame, (at.e * 1000 - r.h.west) / r.h.cell_m, (r.h.north - at.n * 1000) / r.h.cell_m); return v ? [{ name: r.h.title, text: v.text }] : []; }) : []);
  /** The run told of beside the map: the finest that holds the kept place now, or the one beneath. */
  const teller = $derived.by(() => { const t = pinned && above.findLast(({ r, frame, out }) => { const c = within(r, pinned!); return !out && c >= 0 && r.land[frame * r.h.cells + c]; }); return t ? { run: t.r, cell: within(t.r, pinned!), frame: t.frame, over: "" } : { run, cell: spotCell, frame, over }; });

  let pic: HTMLCanvasElement | null = null, img: ImageData | null = null;
  $effect(() => {
    if (!w || !h) return;
    const low = solo ? 100 : 0, z = Math.min(w / 640, (h - low) / 1240) * 0.97, aside = thin ? (solo ? 118 : 162) : 0, whole = { x: 368 + aside / z, y: 612 - low / 2 / z, s: z }; // Great Britain, clear of the panels
    if (small(H)) { // or the run's own ground
      const wide = H.nx * km, high = H.ny * km, s = Math.min((w - (solo ? 640 : 40)) / wide, (h - (solo ? 260 : 200)) / high) * 0.9;
      Object.assign(whole, { x: H.west / 1000 + wide / 2 - (solo ? 50 / s : 0), y: H.north / 1000 - high / 2 - (solo ? 40 : 60) / s, s });
    }
    nav.whole = whole;
    if (!view.s) nav.view = whole;
    if (!pic || pic.width !== H.nx || pic.height !== H.ny) { pic = document.createElement("canvas"); pic.width = H.nx; pic.height = H.ny; img = new ImageData(H.nx, H.ny); }
    if (!ready) return;
    if (first && !more) return;
    if (more) drawLess(run, more, frame, most, img!, relief); else draw(run, a, data!, frame, img!, relief);
    pic.getContext("2d")!.putImageData(img!, 0, 0);
    show();
  });
  $effect(() => { void [view.x, view.y, view.s, lines, coast, rivers, old, year, relief]; show(); });
  function show() {
    if (!pic || !canvas || !w) return;
    const d = devicePixelRatio, W = Math.round(w * d), K = Math.round(h * d), g = canvas.getContext("2d")!;
    if (canvas.width !== W || canvas.height !== K) { canvas.width = W; canvas.height = K; }
    g.setTransform(d, 0, 0, d, 0, 0);
    g.clearRect(0, 0, w, h);
    g.imageSmoothingEnabled = view.s * km * d < 1; // whole cells, unless one is smaller than a pixel
    g.imageSmoothingQuality = "high";
    if (old) { const o = old.h, s = o.cell_m / 1000; g.imageSmoothingEnabled = view.s * s * d < 1; g.drawImage(oldPicture(old, year, relief), w / 2 + (o.west / 1000 - view.x) * view.s, h / 2 + (view.y - o.north / 1000) * view.s, o.nx * s * view.s, o.ny * s * view.s); g.imageSmoothingEnabled = view.s * km * d < 1; }
    g.drawImage(pic, w / 2 + (H.west / 1000 - view.x) * view.s, h / 2 + (view.y - H.north / 1000) * view.s, H.nx * km * view.s, H.ny * km * view.s);
    let fading = false;
    for (const { r } of above) {
      const s = sheets.get(r.name), k = r.h.cell_m / 1000;
      if (!s?.on) continue;
      const q = Math.min(1, (performance.now() - s.born) / 500);
      fading ||= q < 1;
      g.globalAlpha = q * (2 - q);
      g.imageSmoothingEnabled = view.s * k * d < 1;
      g.drawImage(s.pic, w / 2 + (r.h.west / 1000 - view.x) * view.s, h / 2 + (view.y - r.h.north / 1000) * view.s, r.h.nx * k * view.s, r.h.ny * k * view.s);
    }
    g.globalAlpha = 1;
    if (fading) requestAnimationFrame(show);
    if (!lines) return;
    g.save();
    g.translate(w / 2 - view.x * view.s, h / 2 + view.y * view.s);
    g.scale(view.s, -view.s);
    g.lineJoin = g.lineCap = "round";
    if (rivers) { g.strokeStyle = "#2f72a8"; for (const r of lines.rivers) { if (r.wide < 1 && view.s < 1.6) continue; g.lineWidth = (r.wide * Math.min(2, Math.max(0.7, view.s / 2))) / view.s; g.stroke(r.path); } }
    if (coast) { g.strokeStyle = "#1c2733"; g.lineWidth = 0.9 / view.s; g.stroke(lines.coast); }
    g.restore();
  }

  const place = (e: { clientX: number; clientY: number }) => { const b = box.getBoundingClientRect(); return { e: view.x + (e.clientX - b.left - w / 2) / view.s, n: view.y - (e.clientY - b.top - h / 2) / view.s }; };
  const crowned = $derived(H.layers.some((l) => l.key.startsWith("crown_")));
  const corner = $derived(want && at && crowned && !over ? { e: Math.round(at.e - 5), n: Math.round(at.n - 5) } : null); // south-west, whole km
  let from = { x: 0, y: 0 };
  let held: { x: number; y: number } | null = null;
  /** The section takes room from the map: bring its line back into sight. */
  function recentre(c: Cut) {
    const high = solo ? h - foot - 110 : h; // what the section leaves of the map
    const [P, Q] = [c.a, c.b].map((p) => px(p.e * 1000, p.n * 1000));
    if ([P, Q].some((p) => p.x < 10 || p.y < 10 || p.x > w - 10 || p.y > high - 10))
{ const z = Math.min(view.s, (0.5 * w) / Math.max(1, Math.abs(c.a.e - c.b.e)), (0.6 * high) / Math.max(1, Math.abs(c.a.n - c.b.n))); nav.fly({ x: (c.a.e + c.b.e) / 2, y: (c.a.n + c.b.n) / 2 - (h - high) / 2 / z, s: z }, 500); }
  }
  let end: "a" | "b" | null = null, laid: Cut | null = null; // the end of the line being drawn, and the line so far
  function down(e: PointerEvent) {
    from = { x: e.clientX, y: e.clientY };
    box.setPointerCapture(e.pointerId);
    const p = place(e), near = (s: Spot) => Math.hypot((s.e - p.e) * view.s, (s.n - p.n) * view.s) < 12;
    if (cut && (near(cut.b) || near(cut.a))) { end = near(cut.b) ? "b" : "a"; laid = cut; }
    else if (cutting) { end = "b"; laid = { a: p, b: p }; }
    else held = { x: e.clientX, y: e.clientY };
  }
  function up(e: PointerEvent) {
    const still = Math.hypot(e.clientX - from.x, e.clientY - from.y) < 4, p = place(e);
    if (end) { if (still && cutting && laid && laid.a.e === laid.b.e) recut({ a: { e: p.e - 30, n: p.n }, b: { e: p.e + 30, n: p.n } }); end = null; laid = null; setTimeout(() => cut && recentre(cut), 120); return; }
    if (held && still) { if (corner) want!(corner.e, corner.n, H.years_bp[frame]); else pin(pinned && Math.hypot(pinned.e - p.e, pinned.n - p.n) * view.s < 8 ? null : p); }
    held = null;
  }
  function move(e: PointerEvent) {
    if (end && laid) { laid = { ...laid, [end]: place(e) }; if (Math.hypot(laid.a.e - laid.b.e, laid.a.n - laid.b.n) > 2) recut(laid); hover(place(e)); return; }
    if (held) { nav.view = { ...view, x: view.x - (e.clientX - held.x) / view.s, y: view.y + (e.clientY - held.y) / view.s }; held = { x: e.clientX, y: e.clientY }; }
    hover(place(e));
  }
  function wheel(e: WheelEvent) {
    e.preventDefault();
    if (nav.moving) return;
    const p = place(e), s = Math.max(0.3, Math.min(150, view.s * Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0015))));
    nav.view = { s, x: p.e - ((p.e - view.x) * view.s) / s, y: p.n - ((p.n - view.y) * view.s) / s };
  }

  /** A place found by name: go there and keep it. */
  function found(q: Found) { const p = { e: q.x / 1000, n: q.y / 1000 }; pin(p); nav.fly({ x: p.e, y: p.n, s: Math.max(view.s, 12) }, 900); }
  const swatch = (l: typeof a) => (l.colours ? `linear-gradient(90deg,${(l.colours.length > 9 ? l.colours.slice(1, 7) : l.colours).map((c, i, x) => `${c} ${(100 * i) / x.length}% ${(100 * (i + 1)) / x.length}%`).join(",")})` : `linear-gradient(90deg,${RAMPS[l.ramp]})`);
  const boxes = $derived(nav.spots.filter((q) => q.box && !q.error).map((q) => { const [x0, y0, x1, y1] = q.box!, p = px(x0, y1), z = px(x1, y0); return { ...q, x: p.x, y: p.y, w: z.x - p.x, h: z.y - p.y }; }));

  // the chart under each of two maps: every tree's part of the ground
  const wooded = $derived.by(() => {
    const T = H.years_bp.length, total = Array.from({ length: T }, (_, i) => sum(shown.map((l) => l[i] ?? 0))), per = sort === "crown_" ? 100 : 1;
    return shares.map((l, k) => ({ name: l.label, key: l.key, colour: colour(l.label), of: Array.from({ length: T }, (_, i) => (shown[k]?.[i] == null ? null : (shown[k][i]! / per) * Math.min(1, (100 * per) / Math.max(1e-9, total[i])))) }));
  });
  function colour(name: string) { const l = H.layers.find((x) => x.key === "lead"), k = l?.labels?.findIndex((x) => x.toLowerCase() === name.toLowerCase()) ?? -1; return k < 0 ? "#888" : l!.colours![k]; }
</script>

<section class={["half", { solo, cutting: cut }]} aria-label={H.title} style:--foot="{solo && cut ? foot : 0}px">
  {#if !solo}<header>
    <select aria-label="Run" value={run.name} onchange={(e) => change(e.currentTarget.value)}>{#each list as x (x.name)}<option value={x.name}>{x.title}</option>{/each}</select>
    <button class="b sm" title="How this run was made (i)" onclick={() => nav.about(run.name)}>About</button>
    <select aria-label="Layer" value={key} onchange={(e) => change(run.name, e.currentTarget.value)}>
      {#each groups as g (g)}<optgroup label={g || "Layers"}>{#each H.layers.filter((l) => (l.group ?? "") === g) as l (l.key)}<option value={l.key}>{l.label}</option>{/each}</optgroup>{/each}
    </select>
  </header>{/if}
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="map" bind:this={box} bind:clientWidth={w} bind:clientHeight={h} onwheel={wheel} onpointermove={move} onpointerleave={() => hover(null)} onpointerup={up} onpointercancel={() => { held = null; end = null; }} onpointerdown={down}>
    <canvas bind:this={canvas} class={{ stale: over }}></canvas>
    {#if marks && now.length && !pins}
      <svg class="marks" width={w} height={h} role="group" aria-label="What happened here in these years">
        {#each now as e (e)}{const p = $derived(px(e.east, e.north))}
          {#if e.path}<polyline points={e.path.map(([a, b]) => { const q = px(a, b); return `${q.x},${q.y}`; }).join(" ")} />{/if}
          <!-- svelte-ignore a11y_click_events_have_key_events -->
          <circle class={{ on: mark === e }} cx={p.x} cy={p.y} r={Math.min(16, 5 + Math.sqrt(e.km2 ?? 0) / 5)} role="button" tabindex="-1" aria-label={e.text} onpointerdown={(v) => v.stopPropagation()} onclick={() => pick(e)}><title>{e.text}</title></circle>
        {/each}
      </svg>
    {/if}
    {#if grains.length}
      <svg class="marks pins" width={w} height={h} role="group" aria-label="Pollen counted beside pollen modelled">
        {#each grains as g (g.id)}{const p = $derived(px(g.east, g.north))}
          <!-- svelte-ignore a11y_click_events_have_key_events -->
          <g class={{ on: g.id === site }} transform="translate({p.x - 8},{p.y - 34})" role="button" tabindex="-1" aria-label="{g.site}: off by {Math.round(100 * g.miss)}%" onpointerdown={(v) => v.stopPropagation()} onclick={() => (site = site === g.id ? "" : g.id)}>
            <title>{g.site}</title><rect class="back" x="-1.5" y="-1.5" width="19" height="33" /><path d="M5 31.5L8 36L11 31.5z" />
            {#each [g.seen, g.made] as v, i (i)}{#each stack(v) as b (b.k)}<rect x={i * 8.5} y={b.y} width="7.5" height={b.h} fill={colour(run.pollen!.trees[b.k])} />{/each}{/each}
          </g>
        {/each}
      </svg>
    {/if}
    {#if pins && run.pollen && !over}
      <div class={["p grains", { beside: pinned }]} onpointerdown={(e) => e.stopPropagation()}>
        {#if told}
          <b>{told.site}</b><small>Of the tree pollen, {words(told.bp)} to {words(told.bp - run.pollen.step)}</small>
          <table><thead><tr><th></th><th>Counted</th><th>Run</th></tr></thead><tbody>{#each run.pollen.trees.map((t, k) => ({ t, a: told.seen[k], b: told.made[k] })).filter((r) => r.a >= 0.01 || r.b >= 0.01).sort((x, y) => y.a - x.a) as r (r.t)}<tr><td><i style:background={colour(r.t)}></i>{r.t}</td><td class="n">{Math.round(100 * r.a)}%</td><td class="n">{Math.round(100 * r.b)}%</td></tr>{/each}</tbody></table>
          <small>{Math.round(100 * told.miss)}% of the mix differs</small>
        {:else}
          <b>{grains.length ? `Pollen at ${grains.length} sites` : "No counts in these years"}</b><small>{grains.length ? "Left bar counted, right bar what this run would shed. Click one for numbers." : "They run from about 11,500 to today, thinly at the ends."}</small>
        {/if}
        <small>{run.pollen.credit}. England only: the rest is kept back for tests.</small>
      </div>
    {/if}
    {#if marks && H.events.length}
      <div class="p happened" onpointerdown={(e) => e.stopPropagation()}>
        <div class="row"><b>{now.length ? `${now.length} ${now.length === 1 ? "event" : "events"}` : "Nothing marked"}</b><span><button class="b" disabled={!before} onclick={() => pick(before!)}>Last</button> <button class="b" disabled={!after} onclick={() => pick(after!)}>Next</button></span></div>
        {#each [...now].sort((a, b) => (b.km2 ?? 0) - (a.km2 ?? 0)).slice(0, 4) as e (e)}<button class={["ev", { on: mark === e }]} onclick={() => pick(e)}>{e.text}</button>{/each}
      </div>
    {/if}
    {#if cut}{const p = $derived(px(cut.a.e * 1000, cut.a.n * 1000)), q = $derived(px(cut.b.e * 1000, cut.b.n * 1000))}
      <svg class="marks line" width={w} height={h} aria-hidden="true"><path d="M{p.x} {p.y}L{q.x} {q.y}" class="halo" /><path d="M{p.x} {p.y}L{q.x} {q.y}" /><circle cx={p.x} cy={p.y} r="5" /><circle cx={q.x} cy={q.y} r="5" /></svg>{/if}
    {#each boxes as b (b.key)}
      <div class={["spot", { busy: !b.id, small: b.w < 60 }]} style:left="{b.x}px" style:top="{b.y}px" style:width="{b.w}px" style:height="{b.h}px">
        <button disabled={!b.id} title={b.id ? "Go there" : "Still opening"} onpointerdown={(v) => v.stopPropagation()} onclick={() => nav.enter(b.id)}>{b.name}</button></div>
    {/each}
    {#if grounds.length}<Pinned {grounds} {px} {w} {h} {year} on={tops.map((r) => r.name)} {lay} {need} />{/if}
    {#if corner}{const q = $derived(px(corner.e * 1000, (corner.n + 10) * 1000))}<i class="box" style:left="{q.x}px" style:top="{q.y}px" style:width="{10 * view.s}px" style:height="{10 * view.s}px"></i>{/if}
    {#if at}<i class={["cross", { on: pinned }]} style:left="{w / 2 + (at.e - view.x) * view.s}px" style:top="{h / 2 + (view.y - at.n) * view.s}px"></i>{/if}
    {#if thin && ready && !over}<Strip {run} {a} data={data!} {frame} {relief} {at} {hover} {pin} {colour} {solo} {more} {most} />{/if}
    {#if pinned && !solo}<Place {run} cell={spotCell} spot={pinned} {frame} {colour} close={() => pin(null)} />{/if}
    {#if failed}<p class="p note">{failed}</p>{:else if !ready}<p class="p note">Reading {a.label.toLowerCase()}</p>{:else if first && !same}<p class="p note">{first.h.title} has no such layer to take away</p>{:else if over}<p class="p note ended">{over}{words(over.includes("ends") ? H.years_bp.at(-1)! : H.years_bp[0])}</p>{/if}
  </div>
  {#if cut}<div class="slice" bind:offsetHeight={foot}><Section {run} {cut} {frame} {at} {hover} {colour} close={() => recut(null)} /></div>{/if}
  {#snippet legend()}
    <div class="key">
      <div class="row"><b>{more ? `${a.label}: left less right` : a.label}</b><span>{more ? under : spot && at ? `${at.e >= 0 && at.n >= 0 && at.e < 700 && at.n < 1300 ? toRef((at.e / 10) | 0, (at.n / 10) | 0) + ", " : ""}${says.length ? "beneath: " : ""}${spot.text}` : outside ? "Land then, not in this run" : ""}</span></div>
      {#each says as s (s.name)}<div class="row says"><small>{s.name}</small><span>{s.text}</span></div>{/each}
      {#if a.labels}<div class="kinds">{#each a.labels as l, k (l)}<span><i style:background={a.colours![k]}></i>{l}</span>{/each}</div>
      {:else if more}<div class="bar" style:background={DIFF}></div><div class="row"><small>Right has {fmt(most)} more</small><small>{gap === null ? "" : `On average ${signed(gap)}`}</small><small>Left has {fmt(most)} {a.unit} more</small></div><small>Grey: only one of them has land there.</small>
      {:else}<div class="bar" style:background="linear-gradient(90deg,{RAMPS[a.ramp]})"></div><div class="row"><small>{ready ? fmt(floor(a, data!), floor(a, data!) % 1 ? 1 : 0) : ""}</small><small>{a.max} {a.unit} or more</small></div>{/if}
      {#if a.text}<small>{a.text}</small>{/if}
      <small>{H.credit}</small>
    </div>
  {/snippet}
  {#snippet chart()}
    {#if shown.length}<Through years={H.years_bp} {frame} {seek} high={62} kinds={mix ? wooded : []} one={mix ? null : { of: shown[0], label: `${a.label}, ${whose}`, unit: a.unit, digits: a.digits }} />{/if}
  {/snippet}
  {#if solo}
    <div class="p west">
      <FindPlace {found} first={false} />
      <div class="which"><select aria-label="Run" title="Which run of the country is on show" value={run.name} onchange={(e) => change(e.currentTarget.value)}>{#each list as x (x.name)}<option value={x.name}>{x.title}</option>{/each}</select><button class="b" title="About this run: its start, its seed, its settings (i)" onclick={() => nav.about(run.name)}>About</button></div>
      <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
      <p class={["faults", { all }]} title={all ? "Click to shorten" : "Click for all of it"} onclick={() => (all = !all)}><b>Known faults.</b> {faults}</p>
      {#if teller.run !== run}<p class="whose">From {teller.run.h.title}</p>{/if}
      <Here run={teller.run} cell={teller.cell} spot={pinned} frame={teller.frame} over={teller.over} {key} {colour} {seek} choose={(k) => change(run.name, k)} close={() => pin(null)} open={can && crowned && pinned ? () => can!(Math.round(pinned!.e - 5), Math.round(pinned!.n - 5), H.years_bp[frame], toRef(Math.floor(pinned!.e / 10), Math.floor(pinned!.n / 10))) : null} />
    </div>
    <div class="p legend under">{@render legend()}</div>
    <div class="p east">
      <div class="groups">
        {#each groups as g (g)}<details open><summary>{g || "Layers"}</summary>{#each H.layers.filter((l) => (l.group ?? "") === g) as l (l.key)}<button class="lay" title={l.text} aria-pressed={l.key === key} onclick={() => change(run.name, l.key)}><i style:background={swatch(l)}></i>{l.label}<span class="st">{nums[l.key] ?? ""}</span></button>{/each}</details>{/each}
        {#if reading}<p>Reading today's ground, water and climate…</p>{/if}
      </div>
      {@render ticks?.()}
    </div>
    {@render dock?.()}
  {:else}
    <div class="under">
      {@render legend()}
      {@render chart()}
    </div>
  {/if}
</section>
