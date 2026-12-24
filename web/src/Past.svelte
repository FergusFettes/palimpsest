<script lang="ts">
  import { onMount } from "svelte";
  import Icon from "./Icon.svelte";
  import PastMap from "./PastMap.svelte";
  import { ask } from "./server";
  import { open, type Entry, type Event, type Run } from "./playback";
  import { fmt, toRef, words } from "./util";

  type Side = { run: string; key: string };
  let list: Entry[] = $state([]), sides: Side[] = $state([]), got: Record<string, Run> = $state.raw({});
  let year = $state(11700), playing = $state(false), speed = $state(8), trouble = $state(""), relief = $state(true);
  let view = $state({ x: 0, y: 0, s: 0 }); // the British grid, km, at the middle of a map, and pixels a km
  let mark: Event | null = $state.raw(null);
  let at: { e: number; n: number } | null = $state(null);

  const years = $derived([...new Set(sides.flatMap((s) => got[s.run]?.h.years_bp ?? []))].sort((a, b) => b - a));
  let diff = $state(false); // the second map shows how far the first is from it
  $effect(() => { if (diff && sides.length > 1 && got[sides[1].run]?.h.layers.some((l) => l.key === sides[0].key) && sides[1].key !== sides[0].key) change(1, sides[1].run, sides[0].key); });
  let pins = $state(false);
  const counted = $derived(sides.some((s) => got[s.run]?.pollen));
  let opening = $state(false), cell = $state(250), busy = $state("");
  const can = $derived(sides.some((s) => got[s.run]?.h.layers.some((l) => l.key.startsWith("crown_"))));
  /** Start a live world on the 10 km under the pointer, with what stands there in this frame. */
  async function openBox(run: string, bp: number, e: number, n: number) {
    if (busy) return;
    const box = [e, n, e + 10, n + 10].map((v) => v * 1000), ref = toRef((e / 10) | 0, (n / 10) | 0);
    playing = false; trouble = "";
    busy = `Opening ${ref}, ${words(bp)}`;
    try { location.hash = (await ask<{ id: string }>("/new", { world: "place", box, size: cell, name: ref, precision: "float32", deer: -1, seed: 1 + ((Math.random() * 99999) | 0), opened: { history: run, bp } })).id; }
    catch (x) { trouble = (x as Error).message; busy = ""; }
  }
  const i = $derived(Math.max(0, years.findIndex((y) => y <= year)));
  const problems = $derived([...new Set(sides.map((s) => got[s.run]).filter(Boolean).map((r) => `${r.h.title}: ${r.h.faults}`))]);

  async function need(name: string) {
    try { if (!got[name]) { const r = await open(name); got = { ...got, [name]: r }; } }
    catch (e) { trouble = (e as Error).message; }
  }
  async function change(k: number, run: string, key?: string) {
    await need(run);
    const ls = got[run]?.h.layers;
    if (!ls) return;
    const want = key ?? sides[k]?.key;
    sides[k] = { run, key: ls.some((l) => l.key === want) ? want! : ls[0].key };
    history.replaceState(null, "", "#past=" + sides.map((s) => `${s.run}:${s.key}`).join(","));
  }
  async function second() {
    if (sides.length > 1) { sides.pop(); return void history.replaceState(null, "", `#past=${sides[0].run}:${sides[0].key}`); }
    const s = sides[0], other = list.find((x) => x.name !== s.run)?.name ?? s.run;
    await change(1, other, other === s.run ? got[s.run].h.layers.find((l) => l.key !== s.key)?.key : s.key);
  }

  onMount(() => {
    let last = 0, part = 0, stop = false;
    const tick = (now: number) => {
      const dt = Math.min(0.2, (now - last) / 1000);
      last = now;
      if (playing && years.length) {
        part += dt * speed;
        if (part >= 1) { const k = Math.min(years.length - 1, i + Math.floor(part)); part %= 1; year = years[k]; if (k === years.length - 1) playing = false; }
      }
      if (!stop) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
    (async () => {
      try {
        list = (await ask<{ histories: Entry[] }>("/menu")).histories;
        if (!list.length) return void (trouble = "No national run is kept here yet.");
        const asked = decodeURIComponent(location.hash).slice(6).split(",").map((x) => x.split(":")).filter(([r]) => list.some((l) => l.name === r)).slice(0, 2);
        for (const [k, [r, key]] of (asked.length ? asked : [[list[0].name, ""]]).entries()) await change(k, r, key);
        year = Math.max(...sides.flatMap((s) => got[s.run].h.years_bp));
      } catch (e) { trouble = (e as Error).message; }
    })();
    return () => (stop = true);
  });

  function pick(e: Event | null) {
    mark = e;
    if (e) { playing = false; year = years.find((y) => y <= e.bp) ?? year; view = { x: e.east / 1000, y: e.north / 1000, s: Math.max(view.s, 4) }; }
  }
  function toggle() { if (!playing && i === years.length - 1) year = years[0]; playing = !playing; }
  function keys(e: KeyboardEvent) {
    if (/SELECT/.test((e.target as HTMLElement).tagName)) return;
    if (e.key === "Escape") opening = false;
    if (e.key === " " && (e.target as HTMLElement).tagName !== "BUTTON") { e.preventDefault(); toggle(); }
    else if ((e.key === "ArrowLeft" || e.key === "ArrowRight") && (e.target as HTMLElement).tagName !== "INPUT") { playing = false; year = years[Math.max(0, Math.min(years.length - 1, i + (e.key === "ArrowLeft" ? -1 : 1)))]; }
  }
</script>

<svelte:window onkeydown={keys} />

<main id="past">
  <div id="pair">
    {#each sides as s, k (k)}
      {#if got[s.run]}<PastMap run={got[s.run]} key={s.key} {list} {year} {relief} {at} {mark} {pick} hover={(p) => (at = p)} box={opening ? (e, n, bp) => openBox(s.run, bp, e, n) : null} bind:view {pins} first={k && diff ? got[sides[0].run] ?? null : null} change={(r, key) => change(k, r, key)} />{/if}
    {/each}
    {#if trouble}<p class="p note">{trouble}</p>{/if}
  </div>
  {#if busy}<div id="wait"><div><b>{busy}</b><br><small>Cutting the ground, then growing sizes and places for 150 years. Half a minute to two minutes.</small><i></i></div></div>{/if}
  {#if years.length}
    <footer>
      <button class="ib" title="Play or pause (space)" aria-label={playing ? "Pause" : "Play"} onclick={toggle}><Icon name={playing ? "pause" : "play"} /></button>
      <div class="when" aria-live="off"><b>{words(years[i])}</b><small>{fmt(years[i])} years before 1950</small></div>
      <input id="when" type="range" min="0" max={years.length - 1} value={i} aria-label="Time" aria-valuetext={words(years[i])} oninput={(e) => { playing = false; year = years[+e.currentTarget.value]; }} />
      <label><small>Frames a second</small><select bind:value={speed}>{#each [2, 4, 8, 16, 30] as v (v)}<option value={v}>{v}</option>{/each}</select></label>
      <label class="tick"><input type="checkbox" bind:checked={relief} />Relief</label>
      {#if counted}<label class="tick" title="Pollen counted at sites in England, beside what the run would have shed there"><input type="checkbox" bind:checked={pins} />Pollen</label>{/if}
      {#if can}<button class="b" aria-pressed={opening} title="Pick 10 km on the map and carry on from what stands there, live" onclick={() => (opening = !opening)}>Open a place</button>{/if}
      {#if opening}<label><small>Cells</small><select bind:value={cell}><option value={250}>250 m</option><option value={100}>100 m, slower</option><option value={1000}>1 km, coarse</option></select></label>{/if}
      {#if sides.length > 1}<button class="b" aria-pressed={diff} title="Show on the right how much more the left has, cell by cell" onclick={() => (diff = !diff)}>Difference</button>{/if}
      <button class="b" onclick={second}>{sides.length > 1 ? "One map" : "Compare"}</button>
      <button class="b" onclick={() => (location.hash = "")}>Local worlds</button>
    </footer>
    <p class="faults">{#each problems as t (t)}<span>{t}</span>{/each}</p>
  {/if}
</main>
