<script lang="ts">
  import { app } from "./app.svelte";
  import type { Knob } from "./types";
  let moving = $state<Record<string, number>>({}); // while a slider is held
  const at = (k: Knob) => moving[k.key] ?? k.value;
  $effect(() => { void app.knobs; moving = {}; });
</script>

<section id="clim" class="p pop">
  <h3>Change the climate{app.knobs.some((k) => k.part === "fire") ? " and fire" : ""}</h3>
  <div id="knobs">
    {#each app.knobs as k (k.part + k.key)}
      <div><label for="knob-{k.key}">{k.label}<output>{at(k)} {k.unit}</output></label>
        <input id="knob-{k.key}" type="range" min={k.min} max={k.max} step={k.step} value={at(k)} oninput={(e) => (moving[k.key] = +e.currentTarget.value)} onchange={(e) => app.turn(k, +e.currentTarget.value)}></div>
    {:else}<p>This run is marked scientific, so nothing can be changed by hand.</p>{/each}
    <p>This is an experiment on the world, not something a person in it could do. It is written in the run's log.</p>
  </div>
</section>
