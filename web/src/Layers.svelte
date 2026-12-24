<script lang="ts">
  import { app } from "./app.svelte";
  import type { Show } from "./atlas.js";
  import { GROUPS, swatch } from "./layers";
  import { cap } from "./util";
  const OVER: [keyof Show, string][] = [["rivers", "Rivers"], ["names", "Names"], ["contours", "Contours"], ["relief", "Relief"], ["cells", "Show cells"], ["deer", "Deer"]];
  const over = $derived(OVER.filter(([k]) => app.backdrop || (k !== "rivers" && k !== "names")).filter(([k]) => k !== "deer" || app.W!.can_deer));
</script>

<section id="layers" class="p" aria-label="Map layers">
  <button class="tab shut" title="Fold these panels away (h: both sides)" aria-label="Fold away" onclick={() => (app.right = false)}>›</button>
  <div id="groups">
    {#each GROUPS as g (g)}
      {const layers = $derived(app.G!.layers.filter((l) => l.group === g))}
      {#if layers.length}
        <details open><summary>{g}</summary>
          {#each layers as l (l.key)}<button class="lay" title={l.text} data-k={l.key} aria-pressed={l.key === app.view} onclick={() => app.setView(l.key)}><i style:background={swatch(l, app.W!)}></i>{l.label}<span class="st {l.status}">{["assumed", "invented"].includes(l.status) ? cap(l.status) : ""}</span></button>{/each}
        </details>
      {/if}
    {/each}
  </div>
  <div id="over">{#each over as [k, name] (k)}<label><input type="checkbox" checked={app.show[k]} onchange={(e) => app.overlay(k, e.currentTarget.checked)}>{name}</label>{/each}
    {#if app.view === "forest"}<label title="How a tree is drawn up close. A mark stands for a share of the wood, not one stem">Trees <select value={app.crown} onchange={(e) => app.setCrown(+e.currentTarget.value)}>{#each [[4, "Closed canopy, little trees up close"], [3, "Closed canopy"], [2, "Little trees"], [1, "Clumps from above"], [0, "Round"]] as [k, t] (k)}<option value={k}>{t}</option>{/each}</select></label>{/if}</div>
</section>
