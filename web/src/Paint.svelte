<script lang="ts">
  import { app } from "./app.svelte";
  import { colour } from "./cells";
  import MixBar from "./MixBar.svelte";
  import Num from "./Num.svelte";
  import { EXAMPLES, painter as p, TOP, type Row } from "./painter.svelte";
  import SpeciesList from "./SpeciesList.svelte";
  import { cap, fmt } from "./util";

  let { keep }: { keep: () => void } = $props();
  const HOW = {
    brush: "Drag on the map to paint. The brush size is at the bottom of the screen, or [ and ]. Hold Shift to move the map.",
    outline: "Drag a line around the ground you want. Hold Shift to move the map.",
    all: "Everything inside the frame, within the limits above.",
  };
  const MODES = [["replace", "Replace", "Take away what grows there, then plant the mix"], ["fill", "Fill gaps", "Keep what grows there and plant only what is missing"], ["clear", "Clear", "Take trees away and plant nothing"]] as const;
  const SHAPES = [["brush", "Brush"], ["outline", "Outline"], ["all", "Whole area"]] as const;
  const ALL = { replace: "Replace the whole area with this mix", fill: "Fill gaps over the whole area", clear: "Clear the whole area" };

  const habitats = $derived(app.W!.habitats ?? []), top = $derived(TOP[p.unit]);
  const adds = $derived(!p.rows.length ? "Add a species from the list" : !p.total ? "Give at least one a share" : Math.abs(p.total - 100) < 0.01 ? "Adds up to 100%" : `Adds up to ${fmt(p.total, p.total % 1 ? 1 : 0)}, so it is scaled to 100%`);
  const limited = $derived(Object.keys(p.limits).map((k) => k.replace("habitats", "habitat")).join(", "));
  const age = (v: number | null) => Math.min(1000, Math.max(0, v ?? 0));
  const own = () => (p.preset = "");

  function youngest(r: Row, v: number | null) { r.a = age(v); r.b = Math.max(r.a, r.b); own(); }
  function habitat(name: string) {
    const now = p.habitats ?? habitats.map((h) => h.name), next = now.includes(name) ? now.filter((n) => n !== name) : [...now, name];
    p.habitats = !next.length || next.length === habitats.length ? null : next;
  }
</script>

<section id="paint" class="p" aria-label="Paint trees">
  <header><h3>Paint trees</h3><small>Free, and not part of the game</small><button class="tab" title="Close (Esc)" onclick={() => app.setTool("look")}>Close</button></header>
  <div id="pbody">
    <div class="seg" id="pmode" role="group" aria-label="What to do with trees already there">{#each MODES as [k, name, title] (k)}<button data-v={k} aria-pressed={p.mode === k} {title} onclick={() => (p.mode = k)}>{name}</button>{/each}</div>
    {#if p.mode !== "clear"}
      <div id="pmix">
        <div class="ph"><b>Mix</b>
          <select id="preset" aria-label="Ready-made and saved mixes" value={p.preset} onchange={(e) => p.use(e.currentTarget.value)}>
            <option value="">Your own mix</option>
            <optgroup label="Examples, invented">{#each Object.keys(EXAMPLES) as k (k)}<option value="E{k}">{k}</option>{/each}</optgroup>
            {#if Object.keys(p.saved).length}<optgroup label="Saved in this browser">{#each Object.keys(p.saved) as k (k)}<option value="S{k}">{k}</option>{/each}</optgroup>{/if}
          </select>
          <button class="b sm" id="keepmix" onclick={() => p.keep()}>{p.preset[0] === "S" ? "Delete mix" : "Save mix"}</button></div>
        <MixBar parts={p.rows.map((r) => [r.what, r.share])} />
        <div class="mrow mh"><span>Species</span><span>Share %</span><span>Age, years</span><span></span></div>
        <div id="mixrows">
          {#each p.rows as r (r)}
            {const [text, bad] = $derived(p.note(r))}
            <div class="mrow">
              <span class="sp"><i style:background={colour(r.what)}></i><select aria-label="Species" bind:value={r.what} onchange={own}>{#each app.W!.detail.labels as t (t)}<option value={t}>{cap(t)}</option>{/each}</select></span>
              <Num value={r.share} min="0" max="100" aria-label="Share, {r.what}" set={(v) => { r.share = Math.max(0, v ?? 0); own(); }} />
              <span class="ag"><Num value={r.a} min="0" max="1000" aria-label="Youngest, {r.what}" set={(v) => youngest(r, v)} />–<Num value={r.b} min="0" max="1000" aria-label="Oldest, {r.what}" set={(v) => { r.b = age(v); own(); }} onchange={() => (r.a = Math.min(r.a, r.b))} /></span>
              <button class="x" title="Remove {r.what}" onclick={() => p.toggle(r.what)}>×</button>
              <small class={{ bad }}>{text}</small>
            </div>
          {/each}
        </div>
        <small id="mixsum">{adds}</small>
        <SpeciesList />
        <div class="ph"><b>How dense</b><select id="unit" aria-label="Unit of density" bind:value={p.unit} onchange={() => { p.amount = p.unit === "cover" ? 40 : 1600; own(); }}><option value="cover">Crown cover, %</option><option value="stems">Trees per hectare</option></select></div>
        <div class="sl"><input type="range" id="amount" min={top[0]} max={top[1]} step={top[2]} aria-label="Density" value={p.amount} oninput={(e) => { p.amount = +e.currentTarget.value; own(); }}><Num id="amountn" value={p.amount} aria-label="Density, as a number" set={(v) => { p.amount = v ?? 0; own(); }} /></div>
      </div>
    {/if}
    <details id="plim"><summary>Only on some ground<small id="limsum">{limited ? `Limited by ${limited}` : "No limits"}</small></summary>
      <div class="lim">
        <span>Height, m</span><Num id="h0i" value={p.between.h0} aria-label="Lowest height" set={(v) => (p.between.h0 = v)} /><span>to</span><Num id="h1i" value={p.between.h1} aria-label="Highest height" set={(v) => (p.between.h1 = v)} />
        <span>Slope, °</span><Num id="s0i" value={p.between.s0} min="0" max="90" aria-label="Least slope" set={(v) => (p.between.s0 = v)} /><span>to</span><Num id="s1i" value={p.between.s1} min="0" max="90" aria-label="Greatest slope" set={(v) => (p.between.s1 = v)} />
      </div>
      {#if habitats.length > 1}<div id="habs">{#each habitats as h (h.name)}<button title="Share of the land" aria-pressed={!p.habitats || p.habitats.includes(h.name)} onclick={() => habitat(h.name)}>{cap(h.label)} {fmt(100 * h.share, h.share < 0.01 ? 1 : 0)}%</button>{/each}</div>{/if}
    </details>
    <div class="ph"><b>Where</b></div>
    <div class="seg" id="pshape" role="group" aria-label="Shape">{#each SHAPES as [k, name] (k)}<button data-v={k} aria-pressed={p.shape === k} onclick={() => (p.shape = k)}>{name}</button>{/each}</div>
    <small id="phow">{HOW[p.shape]}</small>
    {#if p.shape === "all"}<button class="b go" id="pall" disabled={!p.ready} onclick={() => p.apply({ shape: "all" })}>{ALL[p.mode]}</button>{/if}
  </div>
  <footer>
    <button class="b sm" id="pundo" disabled={!p.undo} title="Take back the last painting (Z)" onclick={() => p.back()}>Undo</button>
    <button class="b sm" id="pstart" disabled={!app.painted} title={app.painted ? "Keep this place and what was painted at year 0, to start other runs from" : "Paint at year 0 first. What is painted later is not a starting forest."} onclick={keep}>Keep as a starting forest</button>
  </footer>
</section>
