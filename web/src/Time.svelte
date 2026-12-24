<script lang="ts">
  import { app } from "./app.svelte";
  import Icon from "./Icon.svelte";
  import { again } from "./start";
  import { fmt } from "./util";
  let { about, save }: { about: () => void; save: () => void } = $props();
  // the national run this place was opened from, at its date, or the one looked at last
  const back = $derived.by(() => { const o = app.W?.settings.opened; return o?.history ? `#past=${o.history}:lead@${o.bp}` : localStorage["past"] || "#past="; });
  const full = () => (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen());
</script>

<section id="time" class="p" aria-label="Time">
  <a id="bback" href={back} title="Back to the map of all Britain">‹ All of Britain</a>
  <div id="year" aria-live="off"><small>Year</small><span id="y">{app.dated ? app.tell(app.year) : fmt(app.year)}</span></div>
  <button class="ib" id="bagain" title="Start again from {app.tell(0).toLowerCase()}" aria-label="Start again from the first year" disabled={app.recorded || !app.F?.t} onclick={again}><Icon name="again" /></button>
  <button id="play" title="Play or pause (space)" onclick={() => app.togglePlay()}><Icon name={app.playing ? "pause" : "play"} /></button>
  <div id="rate" role="group" aria-label="Speed, years a second">
    {#each [[1, "1"], [5, "5"], [15, "15"], [60, "60"], [1000, "Max"]] as [v, t] (v)}<button aria-pressed={app.speed === v} title={+v > 60 ? "As fast as the model runs" : `At most ${v} year${v === 1 ? "" : "s"} a second`} onclick={() => (app.speed = +v)}>{t}</button>{/each}
  </div>
  <button class="ib" id="bclim" title="Change the climate" disabled={app.recorded} onclick={() => (app.climate = !app.climate)}><Icon name="dial" /></button>
  <button class="ib" id="bsave" title="Save this run" disabled={app.recorded} onclick={save}><Icon name="save" /></button>
  <button class="ib" id="babout" title="What this rests on" onclick={about}><Icon name="info" /></button>
  <button class="ib" id="bsplit" title="Two maps side by side (c)" aria-pressed={app.split} disabled={!app.F} onclick={() => app.setSplit(!app.split)}><Icon name="split" /></button>
  <button class="ib" id="bfull" title="Full screen" onclick={full}><Icon name="full" /></button>
  <button class="ib" id="bworld" title="Worlds and saved runs" onclick={() => (app.worlds = true)}><Icon name="globe" /></button>
</section>
