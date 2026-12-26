<script lang="ts">
  // Pins where a small piece of ground has runs of its own. Point at one to see them; choose one to lay it on the map.
  import { draw, frameAt, layer, type Run, type Spot } from "./playback";
  import { fmt, words } from "./util";
  let { grounds, px, w, h, year, on, lay, need }: { grounds: Spot[]; px: (e: number, n: number) => { x: number; y: number }; w: number; h: number; year: number; on: string[]; lay: (name: string) => void; need: (name: string) => Promise<Run | null> } = $props();
  let open = $state(""), shut = 0, small = $state.raw<Record<string, string>>({}), busy = $state("");
  const spot = $derived(grounds.find((g) => g.name === open) ?? null);
  function show(name: string) { clearTimeout(shut); open = name; }
  function leave() { clearTimeout(shut); shut = window.setTimeout(() => (open = ""), 220); }
  const cells = (m: number) => (m < 1000 ? `${m} m` : `${fmt(m / 1000, m % 1000 ? 1 : 0)} km`);
  async function choose(r: Spot["runs"][number]) { if (r.opens) return r.opens(); busy = r.name; try { await lay(r.name); } finally { busy = ""; } }
  function click(g: Spot) { if (open !== g.name) show(g.name); else if (g.runs.length === 1) choose(g.runs[0]); }

  $effect(() => { // a small picture of each, as it is in the year on the clock
    for (const r of spot?.runs ?? []) if (!r.opens) need(r.name).then(async (run) => {
      const a = run?.h.layers.find((l) => l.key === "lead") ?? run?.h.layers[0];
      if (!run || !a) return;
      const d = await layer(run, a), c = Object.assign(document.createElement("canvas"), { width: run.h.nx, height: run.h.ny }), g = c.getContext("2d")!, i = g.createImageData(run.h.nx, run.h.ny);
      draw(run, a, d, frameAt(run.h, year).frame, i, true);
      g.putImageData(i, 0, 0);
      small = { ...small, [r.name]: c.toDataURL() };
    }).catch(() => {});
  });
  const card = $derived.by(() => { if (!spot) return null; const p = px(...spot.at), high = 58 + 74 * spot.runs.length; return { x: Math.max(8, Math.min(w - 308, p.x + 300 + 20 > w ? p.x - 320 : p.x + 20)), y: Math.max(8, Math.min(h - high - 8, p.y - 40)) }; });
</script>

{#if spot}
  <svg class="marks reach" width={w} height={h} aria-hidden="true">{#each spot.runs as r (r.name)}{const a = $derived(px(r.box[0], r.box[3])), b = $derived(px(r.box[2], r.box[1]))}<rect x={a.x} y={a.y} width={b.x - a.x} height={b.y - a.y} />{/each}</svg>
{/if}
{#each grounds as g (g.name)}{const p = $derived(px(...g.at)), laid = $derived(g.runs.some((r) => on.includes(r.name)))}
  <button class={["pin", { on: laid, open: open === g.name }]} style:left="{p.x}px" style:top="{p.y}px" aria-expanded={open === g.name} aria-label="{g.name}: {g.runs.length} {g.runs.length === 1 ? 'run' : 'runs'}" onpointerdown={(e) => e.stopPropagation()} onpointerenter={() => show(g.name)} onpointerleave={leave} onfocus={() => show(g.name)} onclick={() => click(g)}>{g.name}<b>{g.runs.length}</b></button>
{/each}
{#if spot && card}
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="p runs" style:left="{card.x}px" style:top="{card.y}px" onpointerdown={(e) => e.stopPropagation()} onpointermove={(e) => e.stopPropagation()} onwheel={(e) => e.stopPropagation()} onpointerenter={() => show(open)} onpointerleave={leave}>
    <b>{spot.name}</b>
    {#each spot.runs as r (r.name)}
      <button aria-pressed={on.includes(r.name)} disabled={busy === r.name} onclick={() => choose(r)}>
        {#if small[r.name]}<img src={small[r.name]} alt="" />{:else}<i></i>{/if}
        <span><b>{r.title}</b><small>{r.note ?? `${words(r.begins)} to ${words(r.ends)}`}</small><small>{cells(r.cell_m)} squares</small></span>
        <em>{r.opens ? "Open" : on.includes(r.name) ? "Take off" : "Lay on map"}</em>
      </button>
    {/each}
  </div>
{/if}
