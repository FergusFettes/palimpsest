<script lang="ts">
  import { app } from "./app.svelte";
  import { cap, fmt } from "./util";
  const free = (on: boolean) => app.serial(async () => { await app.send("free", { actor: app.me, free: on }); });
</script>

<div id="folk">
  {#each app.E!.h.actors as a (a.name)}
    <div class="row"><b>{a.name === app.me ? `You, ${a.name}` : a.name}</b><small>{a.policy ? "scripted" : ""}</small><span class="num">{a.free ? "no limit" : `${fmt(a.work)} work`}</span></div>
  {:else}<p>Nobody is here.</p>{/each}
  {#if app.W!.tools.length}<p>With a limit, an actor gets 100 work a year. {cap(app.W!.tools.map((t) => `${t.kind}ing a hectare costs ${t.per_ha}`).join(" and "))}. These prices are invented.</p>{/if}
  {#if app.actor}<label id="limit"><input type="checkbox" id="capped" checked={!app.actor.free} onchange={(e) => free(!e.currentTarget.checked)}>Limit my work</label>{/if}
  <div class="end"><button class="b sm" id="bot" disabled={app.recorded} onclick={() => app.addClearer()}>Add a scripted clearer</button></div>
</div>
