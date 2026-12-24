<script lang="ts">
  import { onMount } from "svelte";
  import Icon from "./Icon.svelte";
  import PastMap from "./PastMap.svelte";
  import { ask } from "./server";
  import { nation, open, outlines, withToday, type Entry, type Event, type Run } from "./playback";
  import { fmt, toRef, words } from "./util";

  type Side = { run: string; key: string };
  let list: Entry[] = $state([]), sides: Side[] = $state([]), got: Record<string, Run> = $state.raw({});
  let year = $state(11700), playing = $state(false), speed = $state(8), trouble = $state(""), relief = $state(true), coast = $state(true), rivers = $state(true);
  let view = $state({ x: 0, y: 0, s: 0 }); // the British grid, km, at the middle of a map, and pixels a km
  let mark: Event | null = $state.raw(null);
  type Spot = { e: number; n: number };
  let point: Spot | null = $state(null), pinned: Spot | null = $state(null), over = $state(0); // under the pointer; clicked and kept; the map the pointer is on
  const at = $derived(point ?? pinned);
  let cut: { a: Spot; b: Spot } | null = $state.raw(null), cutting = $state(false), help = $state(false);
  let lines: Awaited<ReturnType<typeof outlines>> | null = $state.raw(null), today: Awaited<ReturnType<typeof nation>> | null = null;
  const VIEWS: [string, string[]][] = [["Trees", ["lead", "landscape"]], ["Cover", ["cover"]], ["Peat", ["peat_depth"]], ["Wetland", ["wetland"]], ["Deer", ["deer"]], ["Height", ["now_elevation"]], ["Rock", ["now_bedrock"]], ["Loose cover", ["now_superficial"]], ["Lie of the land", ["now_habitat"]], ["Rain", ["now_pr"]], ["Warmth", ["now_tas"]]];
  const has = (s: Side, keys: string[]) => keys.find((k) => got[s.run]?.h.layers.some((l) => l.key === k));
  const views = $derived(VIEWS.filter(([, keys]) => sides.some((s) => has(s, keys))));
  /** One of the usual views, on every map that has it. */
  function look(keys: string[]) { sides.forEach((s, k) => { const key = has(s, keys); if (key) change(k, s.run, key); }); }
  const which = $derived(Math.min(over, sides.length - 1));
  function next(by: number) { const s = sides[which], ls = got[s.run].h.layers; change(which, s.run, ls[(ls.findIndex((l) => l.key === s.key) + by + ls.length) % ls.length].key); }
  const SPEEDS = [2, 4, 8, 16, 30];
  function step(by: number) { playing = false; year = years[Math.max(0, Math.min(years.length - 1, i + by))]; }

  const years = $derived([...new Set(sides.flatMap((s) => got[s.run]?.h.years_bp ?? []))].sort((a, b) => b - a));
  let diff = $state(false); // the second map shows how far the first is from it
  // where "All of Britain" in a live world comes back to
  $effect(() => { if (sides.length && years.length) { const to = "#past=" + sides.map((s) => `${s.run}:${s.key}`).join(",") + `@${year}`, t = setTimeout(() => (localStorage["past"] = to), 400); return () => clearTimeout(t); } });
  $effect(() => { if (diff && sides.length > 1 && got[sides[1].run]?.h.layers.some((l) => l.key === sides[0].key) && sides[1].key !== sides[0].key) change(1, sides[1].run, sides[0].key); });
  let pins = $state(false), all = $state(false); // all of the known faults, or their first lines
  const counted = $derived(sides.some((s) => got[s.run]?.pollen));
  let opening = $state(false), cell = $state(250), said = $state(""), quiet = 0;
  const can = $derived(sides.some((s) => got[s.run]?.h.layers.some((l) => l.key.startsWith("crown_"))));
  /** Start a live world on the 10 km under the pointer, with what stands there in this frame. */
  function openBox(run: string, bp: number, e: number, n: number) {
    opening = false;
    const box = [e, n, e + 10, n + 10].map((v) => v * 1000), ref = toRef((e / 10) | 0, (n / 10) | 0);
    const o = { world: "place", box, size: cell, name: ref, precision: "float32", deer: -1, seed: 1 + ((Math.random() * 99999) | 0), opened: { history: run, bp } };
    // a click with the command key opens a tab behind this one, which builds the place itself
    const a = Object.assign(document.createElement("a"), { href: `${location.pathname}#open=${encodeURIComponent(JSON.stringify(o))}`, target: "_blank" }), mac = /Mac/.test(navigator.platform);
    a.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, view: window, metaKey: mac, ctrlKey: !mac }));
    said = `${ref}, ${words(bp)}, is opening in the tab behind this one. Its title says when it is ready.`;
    clearTimeout(quiet);
    quiet = setTimeout(() => (said = ""), 9000);
  }
  const i = $derived(Math.max(0, years.findIndex((y) => y <= year)));
  const problems = $derived([...new Set(sides.map((s) => got[s.run]).filter(Boolean).map((r) => `${r.h.title}: ${r.h.faults}`))]);

  async function need(name: string) {
    try { if (!got[name]) { const r = await open(name); got = { ...got, [name]: today ? withToday(r, today) : r }; } }
    catch (e) { trouble = (e as Error).message; }
  }
  async function ground() { today = await nation(); got = Object.fromEntries(Object.entries(got).map(([k, r]) => [k, withToday(r, today!)])); lines = await outlines(); }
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
        const [what, when] = decodeURIComponent(location.hash).slice(6).split("@"), asked = what.split(",").map((x) => x.split(":")).filter(([r]) => list.some((l) => l.name === r)).slice(0, 2);
        for (const [k, [r, key]] of (asked.length ? asked : [[(list.find((x) => x.name === "weald-on-wold") ?? list[0]).name, "lead"]]).entries()) await change(k, r, key);
        if (asked.some(([, key]) => key?.startsWith("now_"))) { await ground(); for (const [k, [r, key]] of asked.entries()) await change(k, r, key); }
        else ground().catch(() => {}); // today's layers follow when they are ready
        year = when ? +when : Math.max(...sides.flatMap((s) => got[s.run].h.years_bp));
      } catch (e) { trouble = (e as Error).message; }
    })();
    return () => (stop = true);
  });

  function pick(e: Event | null) {
    mark = e;
    if (e) { playing = false; year = years.find((y) => y <= e.bp) ?? year; view = { x: e.east / 1000, y: e.north / 1000, s: Math.max(view.s, 4) }; }
  }
  function toggle() { if (!playing && i === years.length - 1) year = years[0]; playing = !playing; }
  function section() { if (cut) { cut = null; cutting = false; } else { cutting = !cutting; opening = false; playing = false; } }
  const KEYS: [string, string][] = [["space", "Play or pause"], [", .", "One picture back or on. Arrows do the same; with shift, ten"], ["- =", "Play slower or faster"], ["1 to 9", "The views along the top"], ["j k", "Next or last layer, on the map under the pointer"], ["b", "Next run, on that map"],
    ["h c r p", "Relief, today's coast, rivers, pollen"], ["x", "Cross-section: draw a line, or click for 60 km west to east. Its ends can be dragged"], ["v d", "Two maps or one; difference between them"], ["o", "Open a place as a live world"], ["f", "Fit the whole map"], ["click", "Keep a place: its trees, ground and climate, with its own history below. Again, or Esc, lets go"], ["?", "This list"]];
  function keys(e: KeyboardEvent) {
    const t = e.target as HTMLInputElement, k = e.key, slide = t.tagName === "INPUT" && t.type === "range";
    if (t.tagName === "SELECT" || (t.tagName === "INPUT" && !slide && t.type !== "checkbox") || e.metaKey || e.ctrlKey || e.altKey || !years.length) return;
    const n = +k, act: Record<string, () => void> = {
      ",": () => step(-1), ".": () => step(1), "<": () => step(-10), ">": () => step(10), "-": () => (speed = SPEEDS[Math.max(0, SPEEDS.indexOf(speed) - 1)]), "=": () => (speed = SPEEDS[Math.min(SPEEDS.length - 1, SPEEDS.indexOf(speed) + 1)]),
      j: () => next(1), k: () => next(-1), b: () => { const s = sides[which]; change(which, list[(list.findIndex((x) => x.name === s.run) + 1) % list.length].name, s.key); },
      h: () => (relief = !relief), c: () => (coast = !coast), r: () => (rivers = !rivers), p: () => { if (counted) pins = !pins; }, x: section, v: second, d: () => { if (sides.length > 1) diff = !diff; }, o: () => { if (can) opening = !opening; }, f: () => (view = { x: 0, y: 0, s: 0 }), "?": () => (help = !help),
      Escape: () => { if (help) help = false; else if (opening) opening = false; else if (cutting) cutting = false; else if (pinned) pinned = null; else cut = null; },
    };
    act["+"] = act["="]; act["_"] = act["-"];
    if (k === " " && t.tagName !== "BUTTON") toggle();
    else if ((k === "ArrowLeft" || k === "ArrowRight") && !slide) step((k === "ArrowLeft" ? -1 : 1) * (e.shiftKey ? 10 : 1));
    else if (n >= 1 && n <= 9) { if (views[n - 1]) look(views[n - 1][1]); }
    else if (act[k]) act[k]();
    else return;
    e.preventDefault();
  }
</script>

<svelte:window onkeydown={keys} />

<main id="past">
  <div id="look">
    {#each views as [name, keys], k (name)}<button class="b sm" aria-pressed={sides.some((s) => keys.includes(s.key))} title={k < 9 ? `Key ${k + 1}` : ""} onclick={() => look(keys)}>{name}</button>{/each}
    {#if years.length && !lines}<small>Reading today's ground…</small>{/if}
    <span></span>
    <label class="tick" title="Key h"><input type="checkbox" bind:checked={relief} />Relief</label>
    <label class="tick" title="Key c"><input type="checkbox" bind:checked={coast} disabled={!lines} />Today's coast</label>
    <label class="tick" title="Key r"><input type="checkbox" bind:checked={rivers} disabled={!lines} />Rivers</label>
    {#if counted}<label class="tick" title="Pollen counted at sites in England, beside what the run would have shed there"><input type="checkbox" bind:checked={pins} />Pollen</label>{/if}
    <button class="b sm" title="Keys (?)" aria-label="Keys" onclick={() => (help = !help)}>?</button>
  </div>
  <div id="pair">
    {#each sides as s, k (k)}
      {#if got[s.run]}<PastMap run={got[s.run]} key={s.key} {list} {year} {relief} {at} {mark} {pick} hover={(p) => { point = p; if (p) over = k; }} {pinned} pin={(p) => (pinned = p)} {lines} {coast} {rivers} {cut} {cutting} recut={(c) => { cut = c; if (c) cutting = false; }} box={opening ? (e, n, bp) => openBox(s.run, bp, e, n) : null} bind:view {pins} first={k && diff ? got[sides[0].run] ?? null : null} change={(r, key) => change(k, r, key)} />{/if}
    {/each}
    {#if trouble}<p class="p note">{trouble}</p>{/if}
  </div>
  {#if help}<div id="keys" class="p"><b>Keys</b><table><tbody>{#each KEYS as [k, what] (k)}<tr><td>{#each k.split(" ") as c (c)}{#if c === "to"} to {:else}<kbd>{c}</kbd>{/if}{/each}</td><td>{what}</td></tr>{/each}</tbody></table></div>{/if}
  {#if cutting && !cut}<p class="p hint">Draw a line on the map, or click for 60 km west to east. Esc to leave.</p>{/if}
  {#if said}<p class="p hint" role="status">{said}</p>{/if}
  {#if years.length}
    <footer>
      <button class="ib" title="Play or pause (space)" aria-label={playing ? "Pause" : "Play"} onclick={toggle}><Icon name={playing ? "pause" : "play"} /></button>
      <div class="when" aria-live="off"><b>{words(years[i])}</b><small>{fmt(years[i])} years before 1950</small></div>
      <input id="when" type="range" min="0" max={years.length - 1} value={i} aria-label="Time" aria-valuetext={words(years[i])} oninput={(e) => { playing = false; year = years[+e.currentTarget.value]; }} />
      <label><small>Frames a second</small><select bind:value={speed}>{#each SPEEDS as v (v)}<option value={v}>{v}</option>{/each}</select></label>
      <button class="b" aria-pressed={cutting || !!cut} title="Draw a line on the map to cut through the land there (x)" onclick={section}>Cross-section</button>
      {#if can}<button class="b" aria-pressed={opening} title="Pick 10 km on the map and carry on from what stands there, live" onclick={() => (opening = !opening)}>Open a place</button>{/if}
      {#if opening}<label><small>Cells</small><select bind:value={cell}><option value={250}>250 m</option><option value={100}>100 m, slower</option><option value={1000}>1 km, coarse</option></select></label>{/if}
      {#if sides.length > 1}<button class="b" aria-pressed={diff} title="Show on the right how much more the left has, cell by cell" onclick={() => (diff = !diff)}>Difference</button>{/if}
      <button class="b" onclick={second}>{sides.length > 1 ? "One map" : "Compare"}</button>
      <button class="b" onclick={() => (location.hash = "")}>Local worlds</button>
    </footer>
    <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
    <p class={["faults", { all }]} title={all ? "Click to shorten" : "Click for all of it"} onclick={() => (all = !all)}>{#each problems as t (t)}<span>{t}</span>{/each}</p>
  {/if}
</main>
