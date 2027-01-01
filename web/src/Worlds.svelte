<script lang="ts">
  // Choosing a place in Britain, a starting forest, or a run made before.
  import { onMount, tick } from "svelte";
  import { app } from "./app.svelte";
  import Dialog from "./Dialog.svelte";
  import FindPlace, { type Found } from "./FindPlace.svelte";
  import { Picker, type Box, type Pin } from "./picker.js";
  import { ask, bin } from "./server";
  import { nav } from "./nav.svelte";
  import { fresh, type Wanted } from "./start";
  import { dice, fmt, toRef } from "./util";

  type Place = { k: string; t: string; d: string; box?: Box; pin?: Pin; sizes?: [number, string][] };
  type Old = { name: string; world: string; square?: string; place?: string; years: number };
  type Menu = { worlds: (Old & { id: string })[]; runs: Old[]; starts?: { name: string; title: string }[]; woods: { place: string; size: number; years: number; names: string[] }[]; histories: { name: string; title: string; frames: number }[]; maps: boolean; records: boolean };

  const PLACES: Place[] = [
    { k: "affric", t: "Glen Affric", d: "Native pinewood, lochs and high hills. 10 km across.", box: [214000, 818000, 224000, 828000], pin: { n: "Glen Affric", x: 222722, y: 824319 } },
    { k: "lakes_fine", t: "Lake District", d: "South of Helvellyn, down to Grasmere.", box: [327000, 507000, 337000, 517000], sizes: [[100, "100 m"], [250, "250 m, faster"]] },
    { k: "humber_fine", t: "Humber", d: "Where the Ouse and the Trent meet.", box: [480000, 418000, 490000, 428000], sizes: [[100, "100 m"], [250, "250 m, faster"]] },
    { k: "rum", t: "Rum", d: "The whole island, with its own hills and burns. 108 km² of land.", box: [129000, 790000, 143500, 805500], sizes: [[250, "250 m"], [100, "100 m, slower"]] },
    { k: "island", t: "Invented island", d: "Made from random noise. Every number in it is invented.", sizes: [[64, "120 m"], [32, "240 m, faster"], [128, "60 m, slower"]] },
  ];
  const CELLS: [number, string][] = [[100, "100 m"], [250, "250 m"], [1000, "1 km, coarse"]], MOST = 40000, MOST_SINGLE = 2500;
  const NAMES: Record<string, string> = { lakes_fine: "Lake District", humber_fine: "Humber", humber: "Humber", island: "Island", britain: "Britain", place: "Place" };

  let canvas: HTMLCanvasElement, picker: Picker, loading: Promise<void> | null = null;
  let place = $state("affric"), size = $state(100), model = $state("light"), precision = $state("float32"), disturbance = $state("reset"), plants = $state(false), water = $state("recorded"), eat = $state("scottish"), wolves = $state("hunger"), begins = $state<number | null>(null), box = $state.raw<Box>(PLACES[0].box!), menu = $state.raw<Menu | null>(null);

  const spot = $derived(PLACES.find((p) => p.k === place)), island = $derived(place === "island"), bare = $derived(!!menu && !menu.maps), own = $derived(island || (!bare && !!spot && !spot.pin && spot.k !== "rum")); // own: a world with its own ground, not one cut for a box
  const sizes = $derived(island ? spot!.sizes! : bare ? CELLS.slice(-1) : (spot?.sizes ?? CELLS)), wide = $derived((box[2] - box[0]) / 1000), high = $derived((box[3] - box[1]) / 1000);
  const cells = $derived(island ? size * size : (wide * high * 1e6) / size ** 2);
  const whole = $derived(model === "boxes"); // weald's preset, taken whole
  const bad = $derived(whole && island ? "Weald's box preset needs real ground. Choose a place in Britain." : island ? "" : whole && cells > MOST_SINGLE ? `That is ${fmt(cells)} cells. With every tree by itself the most is ${fmt(MOST_SINGLE)}, and ${fmt(400)} is already slow to watch: 2 km across at 100 m.` : cells > MOST ? `That is ${fmt(cells)} cells and the most is ${fmt(MOST)}. Use larger cells or a smaller box.`
    : (Math.min(wide, high) * 1000) / size < 10 ? `Too small. Each side needs at least ${size / 100} km at this cell size.` : "");
  const roomy = $derived(!island && (wide * high > 400 || size > 500)); // more than deer are run on
  const fed = $derived(!island && !roomy && !!eat && model !== "boxes"); // deer that browse graze plants of their own
  const estimate = $derived.by(() => {
    const v = whole ? 1100 / cells : (120000 / cells) * ({ light: 0.55, shared: 0.5, full: 0.28, height: 1 }[model] ?? 1) * (island || water === "bucket" ? 1 : 0.7);
    return `${fmt(cells)} cells. Roughly ${v < 10 ? fmt(Math.max(1, v)) : fmt(Math.round(v / 10) * 10)} years a second once it runs. ${own || size === 1000 ? "" : "The first time, the ground takes about 10 to 40 seconds to cut. After that it is kept."}`;
  });

  onMount(() => {
    picker = new Picker(canvas);
    picker.box = [...box]; picker.pin = PLACES[0].pin!;
    picker.changed = () => { if (island) return; if (spot) set("box"); box = [...picker.box]; };
  });

  /** Choose a ready-made place, or "box" for wherever the box is. */
  function set(k: string) {
    place = k;
    if (!sizes.some(([v]) => v === size)) size = sizes[0][0];
    picker.fixed = island;
    picker.cell = island ? 100 : size;
  }
  function ready(p: Place) {
    set(p.k);
    if (p.k === "rum" && !bare) { size = picker.cell = 250; eat ||= "scottish"; }
    if (p.box) { picker.box = [...p.box]; picker.pin = p.pin ?? null; box = p.box; }
    if (picker.img) picker.look();
    picker.draw();
  }
  function found(r: Found) {
    if (spot && wide !== 10) picker.box = [0, 0, 1e4, 1e4];
    picker.fixed = false;
    picker.pin = r;
    picker.centre(r.x, r.y);
    set("box");
    box = [...picker.box];
    if (picker.img) picker.look();
  }
  function measure(w: number, h: number) { if (w > 0 && h > 0 && w <= 300 && h <= 300) { picker.size(w, h); picker.changed(); picker.draw(); } }

  $effect(() => {
    if (!app.worlds) return;
    const failed = (e: Error) => app.say(e.message);
    ask<Menu>("/menu").then((m) => {
      menu = m;
      if (!m.records && water === "recorded") water = "average";
      if (!sizes.some(([v]) => v === size)) set(place);
    }).catch(failed);
    loading ??= bin<{ nx: number; ny: number; x0: number; y1: number }>("/britain").then((r) => { const n = r!.h.nx * r!.h.ny; picker.load(r!.h, r!.take16(n), r!.take(n)); }).catch((e) => { loading = null; throw e; });
    loading.then(tick).then(() => { const p = nav.home && nav.pin; if (p) found({ x: p.e * 1000, y: p.n * 1000, n: toRef(Math.floor(p.e / 10), Math.floor(p.n / 10)) }); else picker.look(); }).catch(failed);
  });

  const close = () => (app.worlds = false);
  function begin(then: "play" | "paint") {
    close();
    const b = box, p = picker.pin, o: Wanted = { world: own ? place : "place", size, model, precision, disturbance: whole ? "storm" : disturbance, plants: plants && !fed && model !== "height" && !whole, seed: dice() };
    if (!island) { o.water = water === "bucket" && !whole ? "bucket" : "engine"; o.weather = water === "recorded" ? "recorded" : "average"; if (begins) o.begins = begins; if (fed) { o.browsing = eat; o.floor = "weald"; } if (!roomy && wolves !== "middle" && !whole) o.wolves = wolves; }
    if (!own) { o.box = b; o.name = p && p.x >= b[0] && p.x <= b[2] && p.y >= b[1] && p.y <= b[3] ? p.n : spot?.k === "rum" ? "Rum" : toRef(((b[0] + b[2]) / 2e4) | 0, ((b[1] + b[3]) / 2e4) | 0); }
    fresh(o, then);
  }
  const named = (x: Old, n?: string) => n || x.square || NAMES[x.world] || x.world;
  const others = $derived(menu?.worlds.filter((x) => x.id !== app.id || nav.home) ?? []);
  function play(name: string) { close(); go(name, "/play", "play"); }
  function go(name: string, how: string, then?: "play") {
    const make = () => ask<{ id: string }>(how, { name });
    if (nav.home) nav.start(name, null, "", make, true, then);
    else app.serial(async () => app.open((await make()).id, then));
  }
  function resume(name: string) {
    close();
    if (!nav.home) app.waiting = { title: "Opening the saved world", text: "It carries on from its last year." };
    go(name, "/resume");
  }
</script>

<svelte:window onresize={() => { if (app.worlds && picker.img) { picker.fit(); picker.draw(); } }} />

<Dialog id="dworld" title="Choose a place" bind:open={app.worlds}>
  <div id="atlas">
    <div id="side">
      <FindPlace {found} />
      <div id="places">{#each PLACES as p (p.k)}<button class="place" data-k={p.k} aria-pressed={place === p.k} onclick={() => ready(p)}><b>{p.t}</b><small>{p.d}</small></button>{/each}</div>
      {#if !island && menu && (bare || !menu.records)}<p id="lacks">{bare ? "This machine has no raw maps, so real places have 1 km cells only" : "Cells of 100 m and 250 m work here"}{menu.records ? "." : bare ? ", and no weather records, so every year is the average year." : ", but there are no weather records, so every year is the average year."} The README says which files to get.</p>{/if}
      <div class="opts">
        <label>Cell size<select id="size" bind:value={size} onchange={() => (picker.cell = size)}>{#each sizes as [v, t] (v)}<option value={v}>{t}</option>{/each}</select></label>
        {#if !island}<label id="widelab">Width and height, km<span class="two"><input class="txt" id="bw" type="number" min="1" aria-label="Width, km" value={wide} oninput={(e) => measure(+e.currentTarget.value, high)}><input class="txt" id="bh" type="number" min="1" aria-label="Height, km" value={high} oninput={(e) => measure(wide, +e.currentTarget.value)}></span></label>{/if}
        {#if !island}<label title="Let them go with the deer tool once the world runs. Two studies, in Scotland and in Germany, disagree on which trees they pick">Deer you let go<select id="eat" bind:value={eat} disabled={roomy || whole}><option value="">{roomy ? "None: over 400 km² or 500 m" : "Leave trees alone"}</option><option value="scottish">Eat young trees, Scottish</option><option value="hainich">Eat young trees, German</option></select></label>{/if}
      </div>
      <details id="more"><summary>More choices: weather, storms, ground plants, wolves, dates</summary><div class="opts">
        <label>Trees<select id="model" bind:value={model}><option value="light">10 size classes, faster</option><option value="shared">20 fixed size classes, as before 24 December</option><option value="full">40 size classes</option><option value="height">20 height classes, weald's older rules</option><option value="boxes">Every tree by itself: weald's newest rules, slow</option></select></label>
        <label>Storms and fire<select id="disturbance" bind:value={disturbance} disabled={whole} title={whole ? "Weald's own storms, which come with its rules" : ""}><option value="reset">Random, 1 in 300 years</option><option value="storm+fire">Storms and fire, early models</option><option value="storm">Storms, early model</option><option value="fire">Fire, early model</option><option value="none">None</option></select></label>
        <label title="Grass, heather, bracken and wet grass under the trees, month by month. Deer that eat young trees have plants of their own instead">Ground plants<select id="plants" bind:value={plants} disabled={fed || model === "height" || whole}><option value={false}>None</option><option value={true}>Four kinds, early model</option></select></label>
        {#if !island}<label>Water and weather<select id="water" bind:value={water}><option value="recorded" disabled={menu?.records === false}>Wet and dry years</option><option value="average">Average year, repeated</option><option value="bucket" disabled={whole}>Older rules, faster</option></select></label>{/if}
        {#if !island}<label title="Let them go with the deer tool. How much wolves eat and find is poorly known: these are the two ends and the middle">Wolves you let go<select id="wolves" bind:value={wolves} disabled={roomy}><option value="hunger">Kill till they are fed</option><option value="few">Take few deer</option><option value="middle">Middling</option><option value="many">Take many deer</option></select></label>{/if}
        {#if !island}<label title="Leave it empty for a world without dates. A dated year from 1950 to 2025 has the weather it really had">First year<input class="txt" id="begins" type="number" min="1000" max="2100" placeholder="No date" bind:value={begins}></label>{/if}
        <label>Numbers<select id="precision" bind:value={precision}><option value="float32">32-bit, faster, for trying things</option><option value="float64">64-bit, for runs to keep</option></select></label>
      </div></details>
      <p id="est" class={{ bad }}>{bad || estimate}</p>
      <div class="go2"><button class="b go" id="new" disabled={!!bad} onclick={() => begin("play")}>Start from bare ground</button><button class="b" id="newpaint" disabled={!!bad || whole} onclick={() => begin("paint")}>Paint a forest first</button></div>
      <div id="menu">
        {#if menu?.woods.length}<h3>Grown woods</h3>{#each menu.woods as x (x.names[0])}<button class="run" title="One of {x.names.length} woods grown there with different luck, picked at random" onclick={() => { close(); fresh({ wood: x.names[(Math.random() * x.names.length) | 0], seed: dice() }, "play"); }}><b>{x.place}</b><small>{fmt(x.years)} years grown, {x.size < 1000 ? `${x.size} m` : `${x.size / 1000} km`} cells</small></button>{/each}<small>For trying storms, fire, drought or deer on a full-grown wood. Not for how a wood grows up.</small>{/if}
        {#if menu?.histories.length}<h3>All of Britain, played back</h3>{#each menu.histories as x (x.name)}<button class="run" onclick={() => { close(); location.hash = `past=${x.name}:`; }}><b>{x.title}</b><small>{x.frames} pictures</small></button>{/each}{/if}
        {#if menu?.starts?.length}<h3>Starting forests</h3>{#each menu.starts as x (x.name)}<button class="run" onclick={() => { close(); fresh({ from: x.name, seed: dice() }, "play"); }}><b>{x.name}</b><small>{x.title}</small></button>{/each}{/if}
        {#if others.length}<h3>Open now</h3>{#each others as x (x.id)}<button class="run" onclick={() => { close(); if (nav.home) nav.enter(x.id); else app.open(x.id); }}><b>{named(x, x.name)}</b><small>year {fmt(x.years)}</small></button>{/each}{/if}
        {#if menu?.runs.length}<h3>Saved runs</h3>{#each menu.runs as x (x.name)}<div class="runrow"><button class="run" onclick={() => play(x.name)}><b>{x.name}</b><small>{named(x, x.place)}, {fmt(x.years)} years</small></button><button class="b sm" title="Open it as a live world, from its last year. The saved run stays as it is." onclick={() => resume(x.name)}>Carry on</button></div>{/each}{/if}
      </div>
    </div>
    <div id="gbside"><canvas id="gb" bind:this={canvas} tabindex="0" aria-label="Map of Britain. Drag the box to move it, its corners to resize it, the map to pan."></canvas><small>Drag the box or its corners. Drag the map to move, scroll to zoom, click to put the box there. Contains OS data © Crown copyright and database right 2026, and others named in NOTICE.</small></div>
  </div>
</Dialog>
