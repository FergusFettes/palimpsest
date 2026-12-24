<script lang="ts">
  import { untrack } from "svelte";
  import Place from "./Place.svelte";
  import Section from "./Section.svelte";
  import { DIFF, draw, drawLess, floor, layer, less, line as history, means, read, type Entry, type Event, type Run } from "./playback";
  import { RAMPS } from "./ramps";
  import { fmt, sum, toRef, words } from "./util";

  type Spot = { e: number; n: number }; type Cut = { a: Spot; b: Spot }; type Lines = { coast: Path2D; rivers: { path: Path2D; wide: number }[] };
  type View = { x: number; y: number; s: number };
  let { run, key, list, year, relief, at, hover, view = $bindable(), mark, pick, change, box: want, first = null, pins = false, lines = null, coast = true, rivers = true, cut = null, cutting = false, recut, pinned = null, pin }: { pins?: boolean; lines?: Lines | null; coast?: boolean; rivers?: boolean; cut?: Cut | null; cutting?: boolean; recut: (c: Cut | null) => void; pinned?: Spot | null; pin: (p: Spot | null) => void; first?: Run | null; /* take this run's layer of the same name and show how much more it has */ box: ((e: number, n: number, bp: number) => void) | null; run: Run; key: string; list: Entry[]; year: number; relief: boolean; at: { e: number; n: number } | null; hover: (p: { e: number; n: number } | null) => void; view: View; mark: Event | null; pick: (e: Event | null) => void; change: (run: string, key?: string) => void } = $props();

  let box: HTMLDivElement, canvas: HTMLCanvasElement, w = $state(0), h = $state(0), data: Awaited<ReturnType<typeof layer>> | null = $state.raw(null), of = $state(""), failed = $state(""), line: (number | null)[][] = $state.raw([]);
  const H = $derived(run.h), a = $derived(H.layers.find((l) => l.key === key)!), km = $derived(H.cell_m / 1000);
  const frame = $derived.by(() => { const k = H.years_bp.findIndex((y) => y <= year); return k < 0 ? H.years_bp.length - 1 : k; });
  const over = $derived(year < H.years_bp.at(-1)! ? "This run ends in " : year > H.years_bp[0] ? "This run begins in " : "");
  const now = $derived(over ? [] : H.events.filter((e) => e.bp >= H.years_bp[frame] && (frame === 0 || e.bp < H.years_bp[frame - 1])));
  const before = $derived(H.events.findLast((e) => e.bp >= (H.years_bp[frame - 1] ?? Infinity))), after = $derived(H.events.find((e) => e.bp < H.years_bp[frame]));
  const px = (e: number, n: number) => ({ x: w / 2 + (e / 1000 - view.x) * view.s, y: h / 2 + (view.y - n / 1000) * view.s });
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
  const shown = $derived(own ?? line), whose = $derived(own ? "this place" : run.over);

  let pic: HTMLCanvasElement | null = null, img: ImageData | null = null;
  $effect(() => {
    if (!w || !h) return;
    if (!view.s) view = { x: H.west / 1000 + (H.nx * km) / 2, y: H.north / 1000 - (H.ny * km) / 2, s: Math.min(w / (H.nx * km), h / (H.ny * km)) * 0.96 };
    if (!pic || pic.width !== H.nx || pic.height !== H.ny) { pic = document.createElement("canvas"); pic.width = H.nx; pic.height = H.ny; img = new ImageData(H.nx, H.ny); }
    if (!ready) return;
    if (first && !more) return;
    if (more) drawLess(run, more, frame, most, img!, relief); else draw(run, a, data!, frame, img!, relief);
    pic.getContext("2d")!.putImageData(img!, 0, 0);
    show();
  });
  $effect(() => { void [view.x, view.y, view.s, lines, coast, rivers]; show(); });
  function show() {
    if (!pic || !canvas || !w) return;
    const d = devicePixelRatio, W = Math.round(w * d), K = Math.round(h * d), g = canvas.getContext("2d")!;
    if (canvas.width !== W || canvas.height !== K) { canvas.width = W; canvas.height = K; }
    g.setTransform(d, 0, 0, d, 0, 0);
    g.clearRect(0, 0, w, h);
    g.imageSmoothingEnabled = view.s * km * d < 1; // whole cells, unless one is smaller than a pixel
    g.imageSmoothingQuality = "high";
    g.drawImage(pic, w / 2 + (H.west / 1000 - view.x) * view.s, h / 2 + (view.y - H.north / 1000) * view.s, H.nx * km * view.s, H.ny * km * view.s);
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
    const [P, Q] = [c.a, c.b].map((p) => px(p.e * 1000, p.n * 1000));
    if ([P, Q].some((p) => p.x < 10 || p.y < 10 || p.x > w - 10 || p.y > h - 10))
      view = { x: (c.a.e + c.b.e) / 2, y: (c.a.n + c.b.n) / 2, s: Math.min(view.s, (0.8 * w) / Math.max(1, Math.abs(c.a.e - c.b.e)), (0.7 * h) / Math.max(1, Math.abs(c.a.n - c.b.n))) };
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
    if (end) { if (still && cutting && laid && laid.a.e === laid.b.e) recut({ a: { e: p.e - 30, n: p.n }, b: { e: p.e + 30, n: p.n } }); end = null; laid = null; setTimeout(() => cut && recentre(cut), 60); return; }
    if (held && still) { if (corner) want!(corner.e, corner.n, H.years_bp[frame]); else pin(pinned && Math.hypot(pinned.e - p.e, pinned.n - p.n) * view.s < 8 ? null : p); }
    held = null;
  }
  function move(e: PointerEvent) {
    if (end && laid) { laid = { ...laid, [end]: place(e) }; if (Math.hypot(laid.a.e - laid.b.e, laid.a.n - laid.b.n) > 2) recut(laid); hover(place(e)); return; }
    if (held) { view = { ...view, x: view.x - (e.clientX - held.x) / view.s, y: view.y + (e.clientY - held.y) / view.s }; held = { x: e.clientX, y: e.clientY }; }
    hover(place(e));
  }
  function wheel(e: WheelEvent) {
    e.preventDefault();
    const p = place(e), s = Math.max(0.3, Math.min(40, view.s * Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0015))));
    view = { s, x: p.e - ((p.e - view.x) * view.s) / s, y: p.n - ((p.n - view.y) * view.s) / s };
  }

  // the chart under each map
  const T = $derived(H.years_bp.length), X = (i: number) => (300 * i) / Math.max(1, T - 1);
  const top = $derived(Math.max(1e-9, ...shown.flat().map((v) => v ?? 0)));
  const path = $derived(!mix && shown[0] ? shown[0].map((v, i) => (v === null ? "" : `${i && shown[0][i - 1] !== null ? "L" : "M"}${X(i).toFixed(1)} ${(43 - (40 * Math.max(0, v)) / top).toFixed(1)}`)).join("") : "");
  const bands = $derived.by(() => {
    if (!mix || !shown.length) return [];
    const under = Array(T).fill(0), all = Array.from({ length: T }, (_, i) => Math.max(1e-9, sum(shown.map((l) => l[i] ?? 0))));
    return shown.map((l, k) => {
      const lo = under.slice();
      l.forEach((v, i) => (under[i] += (v ?? 0) / all[i]));
      return { c: colour(shares[k].label), d: "M" + lo.map((v, i) => `${X(i).toFixed(1)} ${(44 * (1 - v)).toFixed(1)}`).join("L") + "L" + under.map((v, i) => `${X(i).toFixed(1)} ${(44 * (1 - v)).toFixed(1)}`).reverse().join("L") + "Z" };
    });
  });
  function colour(name: string) { const l = H.layers.find((x) => x.key === "lead"), k = l?.labels?.findIndex((x) => x.toLowerCase() === name.toLowerCase()) ?? -1; return k < 0 ? "#888" : l!.colours![k]; }
  const near = (v: number) => v.toFixed(a.digits ?? 0);
</script>

<section class="half" aria-label={H.title}>
  <header>
    <select aria-label="Run" value={run.name} onchange={(e) => change(e.currentTarget.value)}>{#each list as x (x.name)}<option value={x.name}>{x.title}</option>{/each}</select>
    <select aria-label="Layer" value={key} onchange={(e) => change(run.name, e.currentTarget.value)}>
      {#each groups as g (g)}<optgroup label={g || "Layers"}>{#each H.layers.filter((l) => (l.group ?? "") === g) as l (l.key)}<option value={l.key}>{l.label}</option>{/each}</optgroup>{/each}
    </select>
  </header>
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="map" bind:this={box} bind:clientWidth={w} bind:clientHeight={h} onwheel={wheel} onpointermove={move} onpointerleave={() => hover(null)} onpointerup={up} onpointercancel={() => { held = null; end = null; }} onpointerdown={down}>
    <canvas bind:this={canvas} class={{ stale: over }}></canvas>
    {#if now.length && !pins}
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
    {#if H.events.length}
      <div class="p happened" onpointerdown={(e) => e.stopPropagation()}>
        <div class="row"><b>{now.length ? `${now.length} ${now.length === 1 ? "event" : "events"}` : "Nothing marked"}</b><span><button class="b" disabled={!before} onclick={() => pick(before!)}>Last</button> <button class="b" disabled={!after} onclick={() => pick(after!)}>Next</button></span></div>
        {#each [...now].sort((a, b) => (b.km2 ?? 0) - (a.km2 ?? 0)).slice(0, 4) as e (e)}<button class={["ev", { on: mark === e }]} onclick={() => pick(e)}>{e.text}</button>{/each}
      </div>
    {/if}
    {#if cut}{const p = $derived(px(cut.a.e * 1000, cut.a.n * 1000)), q = $derived(px(cut.b.e * 1000, cut.b.n * 1000))}
      <svg class="marks line" width={w} height={h} aria-hidden="true"><path d="M{p.x} {p.y}L{q.x} {q.y}" class="halo" /><path d="M{p.x} {p.y}L{q.x} {q.y}" /><circle cx={p.x} cy={p.y} r="5" /><circle cx={q.x} cy={q.y} r="5" /></svg>{/if}
    {#if corner}{const q = $derived(px(corner.e * 1000, (corner.n + 10) * 1000))}<i class="box" style:left="{q.x}px" style:top="{q.y}px" style:width="{10 * view.s}px" style:height="{10 * view.s}px"></i>{/if}
    {#if at}<i class={["cross", { on: pinned }]} style:left="{w / 2 + (at.e - view.x) * view.s}px" style:top="{h / 2 + (view.y - at.n) * view.s}px"></i>{/if}
    {#if pinned}<Place {run} cell={spotCell} spot={pinned} {frame} {colour} close={() => pin(null)} />{/if}
    {#if failed}<p class="p note">{failed}</p>{:else if !ready}<p class="p note">Reading {a.label.toLowerCase()}</p>{:else if first && !same}<p class="p note">{first.h.title} has no such layer to take away</p>{:else if over}<p class="p note ended">{over}{words(over.includes("ends") ? H.years_bp.at(-1)! : H.years_bp[0])}</p>{/if}
  </div>
  {#if cut}<Section {run} {cut} {frame} {at} {hover} {colour} close={() => recut(null)} />{/if}
  <div class="under">
    <div class="key">
      <div class="row"><b>{more ? `${a.label}: left less right` : a.label}</b><span>{more ? under : spot && at ? `${at.e >= 0 && at.n >= 0 && at.e < 700 && at.n < 1300 ? toRef((at.e / 10) | 0, (at.n / 10) | 0) + ", " : ""}${spot.text}` : ""}</span></div>
      {#if a.labels}<div class="kinds">{#each a.labels as l, k (l)}<span><i style:background={a.colours![k]}></i>{l}</span>{/each}</div>
      {:else if more}<div class="bar" style:background={DIFF}></div><div class="row"><small>Right has {fmt(most)} more</small><small>{gap === null ? "" : `On average ${signed(gap)}`}</small><small>Left has {fmt(most)} {a.unit} more</small></div><small>Grey: only one of them has land there.</small>
      {:else}<div class="bar" style:background="linear-gradient(90deg,{RAMPS[a.ramp]})"></div><div class="row"><small>{ready ? fmt(floor(a, data!), floor(a, data!) % 1 ? 1 : 0) : ""}</small><small>{a.max} {a.unit} or more</small></div>{/if}
      {#if a.text}<small>{a.text}</small>{/if}
      <small>{H.credit}</small>
    </div>
    {#if path || bands.length}
      <figure>
        <svg viewBox="0 0 300 46" preserveAspectRatio="none" role="img" aria-label="Mean over {whose} through time">
          {#each bands as b, k (k)}<path d={b.d} fill={b.c} />{/each}
          {#if path}<path class="ln" d={path} />{/if}
          <line x1={X(frame)} x2={X(frame)} y1="0" y2="46" />
        </svg>
        <figcaption><small>{bands.length ? `Shares over ${whose}` : `Mean over ${whose}`}</small><small>{path && shown[0][frame] !== null ? `${near(shown[0][frame]!)} ${a.unit}` : ""}</small></figcaption>
      </figure>
    {/if}
  </div>
</section>
