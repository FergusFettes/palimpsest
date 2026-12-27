<script lang="ts">
  import { onMount, untrack } from "svelte";
  import Icon from "./Icon.svelte";
  import PastMap from "./PastMap.svelte";
  import { ask } from "./server";
  import { local, nation, open, outlines, small, spots, withToday, type Entry, type Event, type Run } from "./playback";
  import { app } from "./app.svelte";
  import { nav } from "./nav.svelte";
  import { dice, fmt, toRef, words } from "./util";

  type Side = { run: string; key: string };
  let events = $state(false); // rings where something first happened
  let list: Entry[] = $state([]), sides: Side[] = $state([]), got: Record<string, Run> = $state.raw({});
  let year = $state(11700), playing = $state(false), speed = $state(8), trouble = $state(""), none = $state(false), said = $state(false), isles = $state(false), relief = $state(true), coast = $state(true), rivers = $state(true);
  let mark: Event | null = $state.raw(null);
  type Spot = { e: number; n: number };
  let point: Spot | null = $state(null), pinned: Spot | null = $state(null), over = $state(0); // under the pointer; clicked and kept; the map the pointer is on
  const at = $derived(point ?? pinned);
  $effect(() => { nav.pin = pinned; });
  let cut: { a: Spot; b: Spot } | null = $state.raw(null), cutting = $state(false), help = $state(false);
  let lines: Awaited<ReturnType<typeof outlines>> | null = $state.raw(null), today: Awaited<ReturnType<typeof nation>> | null = null;
  const VIEWS: [string, string[]][] = [["Trees", ["lead", "landscape"]], ["Cover", ["cover"]], ["Peat", ["peat_depth"]], ["Wetland", ["wetland"]], ["Deer", ["deer"]], ["Height", ["now_elevation"]], ["Rock", ["now_bedrock"]], ["Loose cover", ["now_superficial"]], ["Lie of the land", ["now_habitat"]], ["Rain", ["now_pr"]], ["Warmth", ["now_tas"]]];
  const has = (s: Side, keys: string[]) => keys.find((k) => got[s.run]?.h.layers.some((l) => l.key === k));
  const wide = $derived(list.filter((x) => !local(x))); // runs that can be the map itself
  const views = $derived(VIEWS.filter(([, keys]) => sides.some((s) => has(s, keys))));
  /** One of the usual views, on every map that has it. */
  const look = (keys: string[]) => Promise.all(sides.map((s, k) => { const key = has(s, keys); return key && change(k, s.run, key); }));
  const nums = $derived(Object.fromEntries(views.slice(0, 9).flatMap(([, keys], k) => { const key = sides[0] && has(sides[0], keys); return key ? [[key, k + 1]] : []; })));
  const which = $derived(Math.min(over, sides.length - 1));
  function next(by: number) { const s = sides[which], ls = got[s.run].h.layers; change(which, s.run, ls[(ls.findIndex((l) => l.key === s.key) + by + ls.length) % ls.length].key); }
  const SPEEDS = [2, 4, 8, 16, 30];
  function step(by: number) { playing = false; year = years[Math.max(0, Math.min(years.length - 1, i + by))]; }

  let tops: string[] = $state([]), deer: Kept[] = $state.raw([]); // runs of small ground laid over every map
  type Kept = { name: string; box: number[]; cell: number; years: number };
  const tiles = $derived(tops.flatMap((n) => got[n] ?? []).sort((p, q) => q.h.cell_m - p.h.cell_m || q.h.nx * q.h.ny - p.h.nx * p.h.ny));
  const grounds = $derived(spots([...list.filter((x) => !sides.some((s) => s.run === x.name)), ...(deer.length ? [{ name: "deer-on-arran", title: "Arran, deer one by one", frames: deer[0].years * 12, box: deer[0].box, cell_m: deer[0].cell, begins: 0, ends: 0, note: `${deer.length} runs, ${deer[0].years} years, no date`, opens: () => nav.land() }] : [])]));
  async function lay(name: string) {
    if (tops.includes(name)) tops = tops.filter((n) => n !== name);
    else {
      await need(name);
      const r = got[name];
      if (!r) return;
      tops = [...tops, name];
      playing = false;
      if (year > r.h.years_bp[0]) year = r.h.years_bp[0]; else if (year < r.h.years_bp.at(-1)!) year = r.h.years_bp.at(-1)!;
      const k = r.h.cell_m / 1000, wide = r.h.nx * k, high = r.h.ny * k, z = Math.min((innerWidth - 640) / wide, (innerHeight - 260) / high) * 0.8;
      if (tallness(r) < 0.3) nav.fly({ x: r.h.west / 1000 + wide / 2, y: r.h.north / 1000 - high / 2 - 40 / z, s: z }, 900);
    }
    put(address());
  }
  /** How much of the window's height a run takes up now. */
  const tallness = (r: Run) => ((r.h.ny * r.h.cell_m) / 1000) * nav.view.s / innerHeight;
  const address = () => "#past=" + sides.map((s) => `${s.run}:${s.key}`).join(",") + (tops.length ? "~" + tops.join("~") : "");

  const years = $derived([...new Set([...sides.map((s) => s.run), ...tops].flatMap((n) => got[n]?.h.years_bp ?? []))].sort((a, b) => b - a));
  const solo = $derived(sides.length < 2);
  let diff = $state(false); // the second map shows how far the first is from it
  // where "All of Britain" in a live world comes back to
  $effect(() => { if (sides.length && years.length) { const to = `${address()}@${year}`, t = setTimeout(() => (localStorage["past"] = to), 400); return () => clearTimeout(t); } });
  /** A layer of amounts that both maps have, so that one can be taken from the other: the one on show if it will do. */
  const shared = $derived.by(() => {
    if (sides.length < 2) return null;
    const [p, q] = sides.map((s) => got[s.run]?.h.layers.filter((l) => !l.labels && !l.still) ?? []), both = p.filter((l) => q.some((m) => m.key === l.key)).map((l) => l.key);
    return [sides[0].key, "cover", ...both].find((k) => both.includes(k)) ?? null;
  });
  async function differ() { if (diff) diff = false; else if (shared) { await look([shared]); diff = true; } }
  $effect(() => { if (sides.length < 2 || !shared) diff = false; else if (diff) { if (shared !== sides[0].key) diff = false; else if (sides[1].key !== shared) change(1, sides[1].run, shared); } });
  let pins = $state(false), all = $state(false); // all of the known faults, or their first lines
  const counted = $derived(sides.some((s) => got[s.run]?.pollen));
  let opening = $state(false), cell = $state(250);
  const can = $derived(sides.some((s) => got[s.run]?.h.layers.some((l) => l.key.startsWith("crown_"))));
  /** Start a live world on 10 km, with what stands there in this frame. It is made while the map stays in use. */
  function openBox(run: string, bp: number, e: number, n: number, name = toRef(Math.floor((e + 5) / 10), Math.floor((n + 5) / 10))) {
    opening = false;
    nav.open({ world: "place", box: [e, n, e + 10, n + 10].map((v) => v * 1000), size: cell, name, precision: "float32", seed: dice(), ...{ deer: -1 }, opened: { history: run, bp } });
  }
  const i = $derived(years.length && years.at(-1)! > year ? years.length - 1 : Math.max(0, years.findIndex((y) => y <= year)));
  const problems = $derived([...new Set(sides.map((s) => got[s.run]).filter(Boolean).map((r) => `${r.h.title}: ${r.h.faults}`))]);

  async function need(name: string) {
    try { if (!got[name]) { const r = await open(name); got = { ...got, [name]: today ? withToday(r, today) : r }; } }
    catch (e) { trouble = (e as Error).message; }
  }
  async function ground() { today = await nation(); got = Object.fromEntries(Object.entries(got).map(([k, r]) => [k, withToday(r, today!)])); lines = await outlines(); }
  const put = (to: string) => { if (nav.home && !nav.covered) history.replaceState(null, "", to); };
  async function change(k: number, run: string, key?: string) {
    await need(run);
    const ls = got[run]?.h.layers;
    if (!ls) return;
    const want = key ?? sides[k]?.key, was = got[sides[k]?.run ?? ""];
    if (was && was.name !== run && (small(was.h) || small(got[run].h))) setTimeout(() => nav.fly(nav.whole, 900), 150);
    sides[k] = { run, key: ls.some((l) => l.key === want) ? want! : ls[0].key };
    tops = tops.filter((n) => n !== run);
    put(address());
  }
  async function second() {
    const all = Math.abs(nav.view.s / nav.whole.s - 1) < 0.03, refit = () => all && setTimeout(() => nav.fly(nav.whole, 500), 150); // the whole country stays the whole country
    if (sides.length > 1) { sides.pop(); refit(); return void put(address()); }
    const s = sides[0], other = wide.find((x) => x.name !== s.run)?.name ?? s.run;
    await change(1, other, other === s.run ? got[s.run].h.layers.find((l) => l.key !== s.key)?.key : s.key);
    refit();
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
    ask<{ histories: Entry[]; worlds: { id: string }[]; said: boolean; isles: boolean }>("/menu").then((m) => { said = m.said; isles = m.isles; if (isles) ask<Kept[]>("/isles").then((d) => (deer = d)).catch(() => {}); nav.known(m.worlds); list = m.histories; if (!list.length) { none = true; if (nav.home && !nav.covered && !nav.waiting.length) app.worlds = true; } }).catch((e: Error) => (trouble = e.message));
    return () => (stop = true);
  });

  /** Show what an address asks for: #past=run:layer,run:layer@years before 1950. */
  async function show(to: string) {
    try {
      const [what, when] = decodeURIComponent(to).slice(6).split("@"), [maps, ...laid] = what.split("~"), asked = maps.split(",").map((x) => x.split(":")).filter(([r]) => list.some((l) => l.name === r)).slice(0, 2);
      if (!asked.length) asked.push([(list.find((x) => x.name === "weald-on-wold") ?? list[0]).name, "lead"]);
      sides.length = Math.min(sides.length, asked.length);
      for (const [k, [r, key]] of asked.entries()) await change(k, r, key);
      const kept = laid.filter((n) => list.some((l) => l.name === n));
      await Promise.all(kept.map(need));
      tops = kept.filter((n) => got[n]);
      const have = [...new Set(sides.flatMap((s) => got[s.run]?.h.years_bp ?? []))];
      if (when) year = +when;
      else if (!have.some((y) => y <= year) || year > Math.max(...have)) year = Math.max(...have) > 6600 ? 6600 : Math.min(...have); // a time with woods in it
      if (!today) { ground().then(async () => { for (const [k, [r, key]] of asked.entries()) if (key?.startsWith("now_")) await change(k, r, key); }).catch((e: Error) => (trouble = `Today's ground could not be read: ${e.message}`)); }
    } catch (e) { trouble = (e as Error).message; }
  }
  $effect(() => { if (list.length) { const last = localStorage["past"] ?? "", to = !nav.wish || last.startsWith(nav.wish + "@") ? last : nav.wish; untrack(() => show(to)); } });

  function pick(e: Event | null) {
    mark = e;
    if (e) { playing = false; year = years.find((y) => y <= e.bp) ?? year; nav.fly({ x: e.east / 1000, y: e.north / 1000, s: Math.max(nav.view.s, 4) }, 700); }
  }
  function toggle() { if (!playing && i === years.length - 1) year = years[0]; playing = !playing; }
  function section() { if (cut) { cut = null; cutting = false; } else { cutting = !cutting; opening = false; playing = false; } }
  const KEYS: [string, string][] = [["space", "Play or pause"], [", .", "One picture back or on. Arrows do the same; with shift, ten"], ["- =", "Play slower or faster"], ["1 to 9", "The layers with those numbers"], ["j k", "Next or last layer, on the map under the pointer"], ["b i", "Next run, on that map; how that run was made"],
    ["h c r p e", "Relief, today's coast, rivers, pollen, events"], ["x", "Cross-section: draw a line, or click for 60 km west to east. Its ends can be dragged"], ["v d", "Two maps or one; difference between them"], ["o", "Open a place as a live world"], ["enter", "Go to the place that is ready"], ["f", "Fit the whole map"], ["click", "Keep a place: its trees, ground and climate, with its own history below. Again, or Esc, lets go"], ["?", "This list"]];
  function keys(e: KeyboardEvent) {
    const t = e.target as HTMLInputElement, k = e.key, slide = t.tagName === "INPUT" && t.type === "range";
    if (t.tagName === "SELECT" || (t.tagName === "INPUT" && !slide && t.type !== "checkbox") || e.metaKey || e.ctrlKey || e.altKey || !years.length || !nav.home || nav.moving || nav.covered || document.querySelector("dialog[open]")) return;
    const n = +k, act: Record<string, () => void> = {
      ",": () => step(-1), ".": () => step(1), "<": () => step(-10), ">": () => step(10), "-": () => (speed = SPEEDS[Math.max(0, SPEEDS.indexOf(speed) - 1)]), "=": () => (speed = SPEEDS[Math.min(SPEEDS.length - 1, SPEEDS.indexOf(speed) + 1)]),
      j: () => next(1), k: () => next(-1), b: () => { const s = sides[which]; change(which, wide[(wide.findIndex((x) => x.name === s.run) + 1) % wide.length].name, s.key); },
      i: () => nav.about(sides[which].run), h: () => (relief = !relief), c: () => (coast = !coast), r: () => (rivers = !rivers), p: () => { if (counted) pins = !pins; }, x: section, v: second, d: differ, e: () => (events = !events), Enter: () => { const s = nav.fresh.find((s) => s.id); if (s) nav.enter(s.id); }, o: () => { if (can) opening = !opening; }, f: () => nav.fly(nav.whole, 600), "?": () => (help = !help),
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

{#snippet ticks()}
  <div class="ticks">
    <label title="Key h"><input type="checkbox" bind:checked={relief} />Relief</label>
    <label title="Key r"><input type="checkbox" bind:checked={rivers} disabled={!lines} />Rivers</label>
    <label title="Key c"><input type="checkbox" bind:checked={coast} disabled={!lines} />Today's coast</label>
    <label title="Key e. Rings where a tree first takes hold, returns or goes"><input type="checkbox" bind:checked={events} />Events</label>
    {#if counted}<label title="Key p. Pollen counted at sites in England, beside what the run would have shed there"><input type="checkbox" bind:checked={pins} />Pollen</label>{/if}
  </div>
{/snippet}
{#snippet clock()}
  <div class={["clock", { p: solo }]}>
    <div class="year" aria-live="off" title="{fmt(years[i])} years before 1950"><small>Year</small><span class="when">{words(years[i])}</span></div>
    <button class="go" title="Play or pause (space)" aria-label={playing ? "Pause" : "Play"} onclick={toggle}><Icon name={playing ? "pause" : "play"} /></button>
    <div class="rate" role="group" aria-label="Speed, pictures a second">{#each SPEEDS as v (v)}<button aria-pressed={speed === v} title="{v} pictures a second" onclick={() => (speed = v)}>{v}</button>{/each}</div>
    <button class="ib" title={sides.length > 1 ? "Back to one map (v)" : "Two maps side by side (v)"} aria-label="Compare" aria-pressed={sides.length > 1} onclick={second}><Icon name="split" /></button>
    <button class="ib" title="Keys (?)" aria-label="Keys" aria-pressed={help} onclick={() => (help = !help)}><Icon name="info" /></button>
    <button class="ib" title="Full screen" aria-label="Full screen" onclick={() => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen())}><Icon name="full" /></button>
    <button class="ib" title="Red deer: how they work" aria-label="Red deer: how they work" onclick={() => nav.tell("deer")}><Icon name="deer" /></button>
    <button class="ib" title="Wolves: how they work so far" aria-label="Wolves: how they work so far" onclick={() => nav.tell("wolf")}><Icon name="wolf" /></button>
    <button class="ib" title="Trees: how they work" aria-label="Trees: how they work" onclick={() => nav.tell("oak")}><Icon name="tree" /></button>
    {#if isles}<button class="ib" title="Deer on Arran, one by one" aria-label="Deer on Arran, one by one" onclick={() => nav.land()}><Icon name="isle" /></button>{/if}
    {#if said}<button class="ib" title="Everything Fergus said to the swarm" aria-label="Everything Fergus said to the swarm" onclick={() => nav.hear()}><Icon name="said" /></button>{/if}
    <button class="ib" title="Worlds and saved runs" aria-label="Worlds and saved runs" onclick={() => (app.worlds = true)}><Icon name="globe" /></button>
  </div>
{/snippet}
{#snippet dock()}
  <div class={["dockb", { p: solo }]}>
    <div class="tape">
      <button class="b sm" title="One picture back (,)" aria-label="One picture back" disabled={!i} onclick={() => step(-1)}>‹</button>
      <input type="range" min="0" max={years.length - 1} value={i} aria-label="Time" aria-valuetext={words(years[i])} oninput={(e) => { playing = false; year = years[+e.currentTarget.value]; }} />
      <button class="b sm" title="One picture on (.)" aria-label="One picture on" disabled={i === years.length - 1} onclick={() => step(1)}>›</button>
    </div>
    <div class="acts">
      <button class="act" aria-pressed={!opening && !cutting && !cut} onclick={() => { opening = cutting = false; cut = null; }}><Icon name="look" />Inspect</button>
      <button class="act" aria-pressed={cutting || !!cut} title="Draw a line on the map to cut through the land there" onclick={section}><Icon name="slice" />Cross-section<kbd>x</kbd></button>
      <button class="act" aria-pressed={opening} disabled={!can} title={can ? "Pick 10 km on the map and carry on from what stands there, live" : "This run has no trees to start from"} onclick={() => { opening = !opening; cutting = false; }}><Icon name="plant" />Open a place<kbd>o</kbd></button>
      {#if sides.length > 1}<button class="act" aria-pressed={diff} disabled={!shared} title={shared ? "Show on the right how much more the left has" : "These runs have no layer in common"} onclick={differ}>Difference<kbd>d</kbd></button>{/if}
    </div>
  </div>
{/snippet}

<main id="home" class={{ away: !nav.home, moving: nav.moving }} inert={!nav.home || nav.moving || nav.covered}>
  {#if !solo}<div id="look">
    {#each views as [name, keys], k (name)}<button class="b sm" aria-pressed={sides.some((s) => keys.includes(s.key))} title={k < 9 ? `Key ${k + 1}` : ""} onclick={() => look(keys)}>{name}</button>{/each}
    <span></span>{@render ticks()}
  </div>{/if}
  <div id="pair">
    {#each sides as s, k (k)}
      {#if got[s.run]}<PastMap {solo} tops={tiles} {grounds} {lay} need={async (n) => { await need(n); return got[n] ?? null; }} seek={(bp) => { playing = false; year = bp; }} marks={events} reading={!lines} {nums} {ticks} {dock} faults={got[s.run].h.faults} can={(e, n, bp, name) => openBox(s.run, bp, e, n, name)} run={got[s.run]} key={s.key} list={wide.some((x) => x.name === s.run) ? wide : list} year={years[i]} {relief} {at} {mark} {pick} hover={(p) => { point = p; if (p) over = k; }} {pinned} pin={(p) => (pinned = p)} {lines} {coast} {rivers} {cut} {cutting} recut={(c) => { cut = c; if (c) cutting = false; }} box={opening ? (e, n, bp) => openBox(s.run, bp, e, n) : null} {pins} first={k && diff ? got[sides[0].run] ?? null : null} change={(r, key) => change(k, r, key)} />{/if}
    {:else}{#if none}<div class="p note"><p>No history of all Britain is kept on this machine, so there is none to play back. You can still grow a wood on a place of your choice.</p><button class="b go" id="choose" onclick={() => (app.worlds = true)}>Choose a place</button></div>{:else}<p class="p note">{trouble || "Reading the map of Britain…"}</p>{/if}{/each}
    {#if trouble && sides.length}<p class="p note">{trouble}</p>{/if}
  </div>
  {#if years.length}
    {#if solo}{@render clock()}{:else}
      <div class="low">{@render dock()}{@render clock()}</div>
      <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
      <p class={["faults", { all }]} title={all ? "Click to shorten" : "Click for all of it"} onclick={() => (all = !all)}>{#each problems as t (t)}<span>{t}</span>{/each}</p>
    {/if}
  {/if}
  <div class="tray" role="status">
    {#if cutting && !cut}<p class="p">Draw a line on the map, or click for 60 km west to east. Esc to leave.</p>{/if}
    {#if opening}<p class="p">Click the 10 km to open. <label>Cells <select bind:value={cell}><option value={250}>250 m</option><option value={100}>100 m, slower</option><option value={1000}>1 km, coarse</option></select></label></p>{/if}
    {#each nav.fresh as s (s.key)}
      <div class={["p job", { done: s.id, failed: s.error }]}>
        {#if s.error}<span><b>{s.name} could not be opened</b><small>{s.error}</small></span><button class="b sm" onclick={() => nav.drop(s.key)}>Close</button>
        {:else if s.id}<span><b>{s.name}{s.date ? `, ${s.date}` : ""} is ready</b><small>Took {Math.round(s.took)} s</small></span><button class="b sm go" title="Enter" onclick={() => nav.enter(s.id)}>Go there</button>
        {:else}<i></i><span><b>Opening {s.name}{s.date ? `, ${s.date}` : ""}</b><small>{Math.max(0, Math.round((nav.clock - s.began) / 1000))} s, usually 20 to 60. Carry on meanwhile.</small></span>{/if}
      </div>
    {/each}
  </div>
  {#if help}<div id="keys" class="p"><b>Keys</b><table><tbody>{#each KEYS as [k, what] (k)}<tr><td>{#each k.split(" ") as c (c)}{#if c === "to"} to {:else}<kbd>{c}</kbd>{/if}{/each}</td><td>{what}</td></tr>{/each}</tbody></table></div>{/if}
</main>
