<script lang="ts">
  // What the run has over the whole country, or at a kept place: the same table and the same chart for both.
  import { app } from "./app.svelte";
  import Ground from "./Ground.svelte";
  import { line, means, small, type About, type Run } from "./playback";
  import Through, { type Kind } from "./Through.svelte";
  import { cap, fmt, sum, toRef, words } from "./util";

  let { run: given, cell, spot, frame, over, key, colour, seek, choose, light = null, close, open }: { run: Run; cell: number; spot: { e: number; n: number } | null; frame: number; over: string; key: string; colour: (name: string) => string; seek: (bp: number) => void; choose: (key: string) => void; light?: ((name: string) => void) | null /* pick a tree out on the map */; close: () => void; open: (() => void) | null } = $props();
  const run = $derived(given), H = $derived(run.h), own = $derived(H.layers.filter((l) => !l.still)), sort = $derived(own.some((l) => l.key.startsWith("share_")) ? "share_" : "crown_");
  const trees = $derived(own.filter((l) => l.key.startsWith(sort))), rest = $derived(own.filter((l) => l.key !== "cover" && !l.labels && !l.key.startsWith(sort))), named = $derived(own.filter((l) => l.labels && l.key !== "lead"));
  const place = $derived(!!spot), where = $derived(spot ? cell : -2); // -2: the whole country
  let got = $state.raw<{ of: string; by: Record<string, (number | null)[]>; kinds: Record<string, (number | null)[]>; whose: string } | null>(null), water = $state<number | null>(null), failed = $state(""), every = $state(false);
  const id = $derived(`${run.name}/${where}`), ready = $derived(got?.of === id ? got : null);

  $effect(() => {
    const me = id, r = run, c = where, keys = own.filter((l) => !l.labels).map((l) => l.key), labelled = named.map((l) => l.key);
    let live = true;
    failed = "";
    const bad = (e: Error) => live && (failed = e.message);
    if (c === -2) means(r, keys).then((m) => live && (got = { of: me, by: Object.fromEntries(keys.map((k, i) => [k, m[i]])), kinds: {}, whose: r.over })).catch(bad);
    else if (c >= 0) line(r, [...keys, ...labelled], [c]).then((x) => {
      const read = (l: About) => Array.from(x.got[l.key], (v, i) => (!x.land[i] || v === l.none ? null : l.labels ? v : l.lo + l.step * v)), pickOf = (ks: string[]) => Object.fromEntries(ks.map((k) => [k, read(r.h.layers.find((l) => l.key === k)!)]));
      if (live) got = { of: me, by: pickOf(keys), kinds: pickOf(labelled), whose: "" };
    }).catch(bad);
    return () => (live = false);
  });

  /** Each tree's part of the ground: its share of the trees, times how much of the ground they cover. */
  const kinds = $derived.by((): Kind[] => {
    if (!ready || !trees.length) return [];
    const all = trees.map((l) => ready.by[l.key]), cover = ready.by.cover, T = H.years_bp.length;
    const total = Array.from({ length: T }, (_, i) => sum(all.map((v) => v[i] ?? 0)));
    return trees.map((l, k) => ({ name: l.label, colour: colour(l.label), key: l.key, of: Array.from({ length: T }, (_, i) => { const c = cover ? cover[i] : Math.min(100, total[i] / (sort === "crown_" ? 100 : 1)); return c === null || all[k][i] === null ? null : total[i] ? (c * all[k][i]!) / total[i] : 0; }) }));
  });
  const dry = $derived(!kinds.length || kinds[0].of[frame] !== null), cover = $derived(sum(kinds.map((k) => k.of[frame] ?? 0)));
  const rows = $derived(kinds.map((k) => ({ ...k, v: k.of[frame] ?? 0 })).filter((k) => k.v >= 0.05).sort((p, q) => q.v - p.v));
  const lit = $derived(light && key === "lead" ? kinds.find((k) => k.name.toLowerCase() === app.lit) : undefined), few = $derived.by(() => { const f = every ? rows : rows.slice(0, 6); return !lit || f.some((k) => k.key === lit.key) ? f : [...f, { ...lit, v: lit.of[frame] ?? 0 }]; });
  const part = (v: number) => (!v ? "0%" : v < 0.5 ? "<1%" : `${fmt(v)}%`);
  const facts = $derived.by((): [string, string][] => (!kinds.length || !dry ? [] : [[`${fmt(cover)}%`, "wooded"], [rows.length ? rows[0].name : "None", "leading tree"], [`${rows.length}`, "kinds of tree"]]));
  /** From when to the end of the run nothing stands, if it is so now or was not always so. */
  const bare = $derived.by(() => {
    if (!place || !kinds.length) return "";
    const c = H.years_bp.map((_, i) => (kinds[0].of[i] === null ? null : sum(kinds.map((k) => k.of[i] ?? 0)))), k = c.findLastIndex((v) => v !== null && v >= 1);
    return k < 0 ? "No trees ever grow here in this run." : k < c.length - 3 && c.slice(k + 1).every((v) => v !== null) ? `No trees here after ${words(H.years_bp[k])}.` : "";
  });
  const rule = $derived((H as unknown as { void?: { crown: string; from: number } }).void), wrong = $derived(place && !!rule && rows.some((k) => k.name.toLowerCase() === rule.crown && k.v >= rule.from * cover));
  const unit = (l: About) => (l.unit ?? "").replace("km2", "km²"), tell = (l: About, v: number | null) => (v === null ? "none" : `${fmt(v, l.digits ?? (v && Math.abs(v) < 10 ? 1 : 0))} ${unit(l)}`);
  const main = $derived(rest.find((l) => l.key === key) ?? rest[0]); // of a run without trees
  const spark = (v: (number | null)[]) => { const m = Math.max(1e-9, ...v.map((x) => x ?? 0)), n = Math.max(1, v.length - 1); return v.map((x, i) => (x === null ? "" : `${i && v[i - 1] !== null ? "L" : "M"}${((78 * i) / n + 1).toFixed(1)} ${(17 - (15 * x) / m).toFixed(1)}`)).join(""); };
  const mark = $derived(1 + (78 * frame) / Math.max(1, H.years_bp.length - 1));
  const pick = (k: string, off: string) => choose(key === k ? off : k);
</script>

{#snippet row(name: string, c: string, k: string, off: string, v: (number | null)[], cells: string[])}
  {const on = $derived(key === k || lit?.key === k)}
  {const act = () => (c && light && key !== k ? light(name.toLowerCase()) : pick(k, off))}
  <tr class={{ on }} title={on ? "Back to all of them" : c ? `Pick out ${name.toLowerCase()} on the map` : `Show ${name.toLowerCase()} on the map`} tabindex="0" onclick={act} onkeydown={(e) => { if (e.key === "Enter") act(); }}>
    <td>{#if c}<i style:background={c}></i>{/if}{name}</td><td class="trend"><svg width="80" height="18" aria-hidden="true"><path d={spark(v)} /><path class="now" d="M{mark} 0V18" /></svg></td>{#each cells as t, i (i)}<td class="n">{t}</td>{/each}
  </tr>
{/snippet}

<section class="here" aria-label="What the run has here">
  <header><h3>{spot ? (spot.e >= 0 && spot.n >= 0 && spot.e < 700 && spot.n < 1300 ? toRef((spot.e / 10) | 0, (spot.n / 10) | 0) : "Here") : ready ? cap(ready.whose || "the whole run") : small(H) ? "All of this map" : "The whole country"}<small>{words(H.years_bp[frame])}</small></h3>
    {#if spot}<button class="b sm" title="Let go of this place (Esc)" onclick={close}>{small(H) ? "Whole map" : "Whole country"}</button>{/if}</header>
  {#if failed}<p>{failed}</p>
  {:else if !place && H.told}
    {const told = $derived(H.told!), group = $derived(H.layers.find((l) => l.key === key)?.group)}
    <p><b>{told.what}.</b> {told.how}</p>
    <table><thead><tr><th>{group}</th>{#each told.when as t (t)}<th class="n">{t}</th>{/each}</tr></thead><tbody>
      {#each H.layers.filter((l) => l.group === group && told.by[l.key]) as l (l.key)}
        <tr class={{ on: key === l.key }} title="Show it on the map" tabindex="0" onclick={() => choose(l.key)} onkeydown={(e) => { if (e.key === "Enter") choose(l.key); }}><td>{l.label.split(",")[0]}</td>{#each told.by[l.key] as [m, lo, hi], i (i)}<td class="n" title="{lo} to {hi}">{fmt(m, m && m < 10 ? 1 : 0)}%{#if hi > lo}<small class="range">{fmt(lo, hi < 10 ? 1 : 0)}–{fmt(hi, hi < 10 ? 1 : 0)}</small>{/if}</td>{/each}</tr>
      {/each}
    </tbody></table>
  {:else if over}<p>{over}{words(over.includes("ends") ? H.years_bp.at(-1)! : H.years_bp[0])}.</p>
  {:else if where === -1}<p>Sea all through this run.</p>
  {:else if !ready}<p>{place ? "Reading this place…" : small(H) ? "Adding up the map…" : "Adding up the whole country…"}</p>
  {:else}
    {#if facts.length}<div class="tell">{#each facts as [v, what] (what)}<div><b>{v}</b><small>{what}</small></div>{/each}</div>{/if}
    {#if !dry}<p>Sea or ice in this year.</p>{/if}
    {#if rows.length || rest.length}
      <table><thead><tr><th>{rows.length ? "Tree" : "What"}</th><th title="Each line fills its own height: compare the shape, not the size">Whole run</th>{#if rows.length}<th title="Its part of all the ground">Ground</th><th title="Its part of the trees">Share</th>{:else}<th></th>{/if}</tr></thead><tbody>
        {#each few as k (k.key)}{@render row(k.name, k.colour, k.key, "lead", k.of, [part(k.v), part(cover ? (100 * k.v) / cover : 0)])}{/each}
        {#each rest as l (l.key)}{@render row(l.label, "", l.key, rows.length ? "lead" : l.key, ready.by[l.key], rows.length ? ["", tell(l, ready.by[l.key][frame])] : [tell(l, ready.by[l.key][frame])])}{/each}
      </tbody></table>
      {#if rows.length > 6}<button class="link" onclick={() => (every = !every)}>{every ? "Fewer" : `${rows.length - 6} more`}</button>{/if}
    {/if}
    {#if wrong}<p class="bad">Do not trust these trees: {(water ?? 0) >= 50 ? "this is a lake, and the run's older map had land here." : "this was bog, where the run wrongly grows almost only alder."}</p>{/if}
    {#if kinds.length}<Through years={H.years_bp} {frame} {seek} {kinds} lit={lit ? app.lit : null} light={light ?? undefined} />{:else if main}<Through years={H.years_bp} {frame} {seek} one={{ of: ready.by[main.key], label: main.label, unit: unit(main), digits: main.digits }} />{/if}
    {#if bare}<p>{bare}</p>{/if}
    {#if place && dry && named.length}<dl>{#each named as l (l.key)}{let v = $derived(ready.kinds[l.key]?.[frame] ?? null)}{#if v !== null}<dt>{l.label}</dt><dd>{cap(l.labels![v])}</dd>{/if}{/each}</dl>{/if}
  {/if}
  {#if spot}
    {#if open && dry && !over && where >= 0}<button class="b go" onclick={open}>Open these 10 km as a live world</button>{/if}
    <Ground {spot} bind:water />
  {:else}<p class="ask">Click the map for one place: its trees, ground and climate.</p>{/if}
</section>
