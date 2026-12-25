<script lang="ts">
  // One kept place: what the run has there in this picture, and the ground and climate it has today.
  import { line, nation, still, type About, type Run } from "./playback";
  import type { Snippet } from "svelte";
  import { cap, fmt, sum, toRef, words } from "./util";

  let { run: given, cell, spot, frame, colour, close, within = false, children }: { within?: boolean; children?: Snippet; run: Run; cell: number; spot: { e: number; n: number }; frame: number; colour: (name: string) => string; close: () => void } = $props();
  const GROUND = ["elevation", "slope", "habitat", "bedrock", "superficial", "base", "water", "runoff", "tas", "t_cold", "pr", "pet"].map((k) => "now_" + k);
  const run = $derived(given); // the same run stays the same when another layer is chosen
  const H = $derived(run.h), own = $derived(H.layers.filter((l) => !l.still)), sort = $derived(own.some((l) => l.key.startsWith("share_")) ? "share_" : "crown_"), kinds = $derived(own.filter((l) => l.key.startsWith(sort)));
  let ran = $state.raw<Awaited<ReturnType<typeof line>> | null>(null), now = $state.raw<Record<string, { a: About; v: number }> | null>(null), river = $state<number | null>(null), failed = $state("");

  $effect(() => {
    const c = cell, r = run;
    let live = true;
    ran = null; failed = "";
    if (c >= 0) line(r, own.map((l) => l.key), [c]).then((x) => live && (ran = x)).catch((e: Error) => live && (failed = e.message));
    return () => (live = false);
  });
  $effect(() => {
    const { e, n } = spot;
    let live = true;
    now = null; river = null;
    Promise.all([nation(), ...GROUND.map(still)]).then(([g, ...all]) => {
      if (!live) return;
      const X = e * 1000 - g.west, Y = g.north - n * 1000, x = Math.floor(X / g.cell_m), y = Math.floor(Y / g.cell_m), i = x < 0 || y < 0 || x >= g.nx || y >= g.ny ? -1 : y * g.nx + x, out: typeof now = {};
      GROUND.forEach((k, j) => { const a = g.layers.find((l) => l.key === k)!, v = i < 0 ? a.none! : all[j][i]; if (v !== a.none) out[k.slice(4)] = { a, v: a.labels ? v : a.lo + a.step * v }; });
      let best = Infinity;
      for (const { p } of g.rivers) for (let k = 2; k < p.length; k += 2) {
        const ax = p[k - 2], ay = p[k - 1], dx = p[k] - ax, dy = p[k + 1] - ay, u = Math.max(0, Math.min(1, ((X - ax) * dx + (Y - ay) * dy) / (dx * dx + dy * dy || 1)));
        best = Math.min(best, (ax + u * dx - X) ** 2 + (ay + u * dy - Y) ** 2);
      }
      now = out; river = Math.sqrt(best) / 1000;
    }).catch((e: Error) => live && (failed = e.message));
    return () => (live = false);
  });

  const val = (l: About) => { const v = ran?.got[l.key]?.[frame]; return v === undefined || v === l.none ? null : l.labels ? v : l.lo + l.step * v; };
  const dry = $derived(!!ran?.land[frame]);
  const trees = $derived.by(() => {
    if (!ran || !dry || !kinds.length) return null;
    const all = kinds.map((l) => ({ n: l.label, v: val(l) ?? 0 })), t = sum(all.map((k) => k.v)), c = own.find((l) => l.key === "cover"), rule = (H as unknown as { void?: { crown: string; from: number } }).void;
    const mix = t ? all.map((k) => ({ n: k.n, v: k.v / t })).sort((p, q) => q.v - p.v) : [];
    return { cover: c ? val(c) : null, mix: mix.filter((k) => k.v >= 0.02).slice(0, 6), bad: !!rule && mix.some((k) => k.n.toLowerCase() === rule.crown && k.v >= rule.from) };
  });
  const rest = $derived(own.filter((l) => l.key !== "lead" && l.key !== "cover" && !l.key.startsWith(sort)));
  const tell = (l: About) => { const v = val(l); return v === null ? "none" : l.labels ? cap(l.labels[v]) : `${fmt(v, l.digits ?? (v && Math.abs(v) < 10 ? 1 : 0))} ${(l.unit ?? "").replace("km2", "km²")}`; };
  const steep = (v: number) => (v < 2 ? "flat" : v < 5 ? "gentle slopes" : v < 12 ? "hilly" : v < 25 ? "steep" : "very steep");
  const lime = (v: number) => (v < 0.2 ? "Acid" : v < 0.45 ? "Slightly acid" : v < 0.7 ? "Fairly rich" : "Limy");
  const is = (k: string, d = 0) => fmt(now![k].v, d), called = (k: string) => { const x = now?.[k]; return x ? cap(x.a.labels![x.v].replaceAll("_", " ")) : ""; };
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class={["kept", within ? "within" : "p"]} onpointerdown={(e) => e.stopPropagation()} onpointermove={(e) => e.stopPropagation()} onwheel={(e) => e.stopPropagation()}>
  <div class="row"><b>{spot.e >= 0 && spot.n >= 0 && spot.e < 700 && spot.n < 1300 ? toRef((spot.e / 10) | 0, (spot.n / 10) | 0) : "Here"}, {words(H.years_bp[frame])}</b><button aria-label="Let go of this place" title="Let go (Esc)" onclick={close}>×</button></div>
  {#if failed}<p>{failed}</p>{/if}
  {#if cell < 0}<p>Sea all through this run.</p>
  {:else if !ran}<p>Reading this place…</p>
  {:else if !dry}<p>Sea or ice in this picture.</p>
  {:else}
    {#if trees}
      <h4>Trees{trees.cover !== null ? `, ${fmt(trees.cover)}% cover` : ""}</h4>
      {#each trees.mix as t (t.n)}<div class="mix"><span>{t.n}</span><i><u style:width="{100 * t.v}%" style:background={colour(t.n)}></u></i><span>{fmt(100 * t.v)}%</span></div>{:else}<p>No trees.</p>{/each}
      {#if trees.bad && now?.water && now.water.v >= 50}<p class="bad">Do not trust these trees: this is a lake, and the run's older map had land here.</p>
      {:else if trees.bad}<p class="bad">Do not trust these trees: this was bog, where the run wrongly grows almost only alder.</p>{/if}
    {/if}
    {#if rest.length}<dl>{#each rest as l (l.key)}<dt>{l.label}</dt><dd>{tell(l)}</dd>{/each}</dl>{/if}
  {/if}
  {@render children?.()}
  <h4>The ground today</h4>
  {#if !now}<p>{failed ? "" : "Reading today's ground…"}</p>
  {:else if !now.elevation}<p>Sea.</p>
  {:else}
    <dl>
      <dt>Height</dt><dd>{is("elevation")} m{now.slope ? `, ${steep(now.slope.v)}` : ""}</dd>
      {#if now.habitat}<dt>Lies on</dt><dd>{called("habitat")}</dd>{/if}
      {#if now.bedrock}<dt>Rock</dt><dd>{called("bedrock")}</dd>{/if}
      {#if now.superficial}<dt>On the rock</dt><dd>{called("superficial")}</dd>{/if}
      {#if now.base}<dt>Soil</dt><dd>{lime(now.base.v)} <small>assumed</small></dd>{/if}
      <dt>Water</dt><dd>{now.water && now.water.v >= 5 ? `${is("water")}% lake or river` : ""}{#if river !== null}{now.water && now.water.v >= 5 ? ", " : ""}{river < 1 ? "larger river here" : `larger river ${fmt(river)} km away`}{/if}</dd>
    </dl>
    {#if now.tas && now.pr}<h4>The climate, 1981 to 2010</h4>
      <dl><dt>Warmth</dt><dd>{is("tas", 1)} °C{now.t_cold ? `, ${is("t_cold", 1)} in the coldest month` : ""}</dd><dt>Rain</dt><dd>{is("pr")} mm a year{now.runoff ? `, ${is("runoff")} runs off` : ""}</dd></dl>{/if}
  {/if}
</div>
