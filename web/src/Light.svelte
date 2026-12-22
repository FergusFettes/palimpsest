<script lang="ts">
  import { lighter as f } from "./lighter.svelte";
  import { MONTH } from "./util";
  const FROM = ["North", "North-east", "East", "South-east", "South", "South-west", "West", "North-west"];
</script>

<div id="fire">
  <small>An experiment, not part of the game. Click the map to start a fire.</small>
  <label>Month<select id="fmonth" bind:value={f.month}>{#each MONTH as m, i (m)}<option value={i + 1}>{m}</option>{/each}</select></label>
  <label>Wind from<select id="ffrom" bind:value={f.source}>{#each FROM as d, i (d)}<option value={45 * i}>{d}</option>{/each}</select></label>
  <label>Dry for<input type="range" id="fdry" min="0" max="40" bind:value={f.dry_days}><output>{f.dry_days} days</output></label>
  <label>Wind<input type="range" id="fwind" min="0" max="20" bind:value={f.wind}><output>{f.wind} m/s</output></label>
  <label>Burns for<input type="range" id="fhours" min="0.5" max="12" step="0.5" bind:value={f.hours}><output>{f.hours} hours</output></label>
</div>
