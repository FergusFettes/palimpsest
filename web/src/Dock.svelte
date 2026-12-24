<script lang="ts">
  // The tools, the brush and the work they cost.
  import { app } from "./app.svelte";
  import Deer from "./Deer.svelte";
  import Icon from "./Icon.svelte";
  import Blow from "./Blow.svelte";
  import Light from "./Light.svelte";
  import { painter } from "./painter.svelte";
  import { area, cap, fmt } from "./util";

  const NAMES: Record<string, string> = { look: "Inspect", fire: "Light", storm: "Storm" };
  let { side }: { side: boolean } = $props();
  // The radius is rounded, so a slider that followed it could snap back to where it was.
  let held = $state.raw<{ v: number; tool: string; radius: number } | null>(null);
  const slider = $derived(held && held.tool === app.tool && held.radius === app.radius ? held.v : app.slider);
  function slide(v: number) { app.slide(v); held = { v, tool: app.tool, radius: app.radius }; }

  const most = $derived(app.W!.work_max || 2000), me = $derived(app.actor), spend = $derived(Math.min(app.cost, me?.work ?? 0));
  const costs = $derived(!!me && !me.free && app.cost > 0);
  const size = $derived.by(() => {
    const r = app.radius, h = `${fmt(area(r), area(r) < 10 ? 1 : 0)} ha`;
    if (costs) return `${h} for ${fmt(app.cost, app.cost < 10 ? 1 : 0)} work`;
    return !r ? "One cell" : `${r < 1000 ? `${fmt(r)} m` : `${fmt(r / 1000, 1)} km`} radius, ${h}`;
  });
  const brush = $derived(app.tool !== "seed" && app.tool !== "fire" && app.tool !== "storm" && app.tool !== "deer" && !(app.tool === "paint" && painter.shape !== "brush"));
  const last = $derived(app.W!.packets - 1);
</script>

<section id="dock" class={["p", { side, wide: app.W!.can_blow, both: app.W!.can_light }]} aria-label="Act on the land">
  {#if app.recorded}
    <div id="tape"><b>Recorded</b><input id="seek" type="range" min="0" max={last} value={app.packet - 1} aria-label="Position in the run" onchange={(e) => app.seek(+e.currentTarget.value)}><span class="num">Year {fmt((app.E!.h.times.at(-1)! / 12) | 0)}</span></div>
  {:else}
    {#if me && !me.free}
      <div id="work"><b>Work</b><div id="purse"><i style:width="{(100 * me.work) / most}%"></i><u style:left="{(100 * (me.work - spend)) / most}%" style:width="{(100 * spend) / most}%"></u></div><span class="num" id="left">{fmt(me.work)} of {fmt(most)}</span></div>
    {/if}
    <div id="acts">{#each app.tools as k, i (k)}<button class="act" data-k={k} aria-pressed={app.tool === k} onclick={() => app.setTool(k)}><Icon name={k} />{NAMES[k] ?? cap(k)}<kbd>{i + 1}</kbd></button>{/each}</div>
    {#if app.tool === "fire"}<Light />{:else if app.tool === "storm"}<Blow />{/if}
    {#if app.tool === "deer"}<Deer />{/if}
    {#if brush}
      <div id="brush">
        {#if app.tool === "plant"}<select id="what" aria-label="Species to plant" bind:value={app.planting}>{#each app.W!.choices?.plant ?? [] as t (t)}<option value={t}>{cap(t)}</option>{/each}</select>{/if}
        <b>Brush</b><input id="radius" type="range" min="0" max="100" step="0.5" aria-label="Brush radius" value={slider} oninput={(e) => slide(+e.currentTarget.value)}><output id="ro" class={{ over: costs && app.cost > me!.work }}>{size}</output>
      </div>
    {/if}
  {/if}
</section>
