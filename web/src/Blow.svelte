<script lang="ts">
  import { app } from "./app.svelte";
  import { blower as b } from "./blower.svelte";
  import { fmt } from "./util";
  const mph = (v: number) => Math.round(v * 2.237);
  /** How rare a year's strongest gust is here, in words. */
  const odds = (v: number) => {
    const y = app.W?.gust_years?.[v];
    if (!y) return "";
    if (y < 1.5) return "Most years";
    if (y > 10000) return "Rarer than 1 in 10,000 years";
    return `1 in ${fmt(y < 10 ? Math.round(y) : +y.toPrecision(y < 1000 ? 2 : 1))} year storm`;
  };
  const last = $derived(b.last?.world === app.W ? b.last : null);
  const rows = $derived((last?.did["by height"] ?? []).map((r, i, all) => ({ ...r, name: all[i + 1] ? `${r.above} to ${all[i + 1].above} m` : `Over ${r.above} m`, part: r.stood ? (100 * r.fell) / r.stood : 0 })).filter((r) => r.stood).reverse());
</script>

<div id="storm">
  <small>An experiment, not part of the game. One gust, as strong everywhere on open ground: hills and valleys make no difference.{#if app.W?.gust_years}{' '}How rare it is counts low, open ground here; tops get such gusts far more often.{/if}</small>
  <div class="send"><b>Strongest gust</b><input type="range" id="gust" min="20" max="80" aria-label="Strongest gust" bind:value={b.gust}><output>{b.gust} m/s, {mph(b.gust)} mph{#if odds(b.gust)}<em id="odds">{odds(b.gust)}</em>{/if}</output><button class="b go" id="blow" onclick={() => b.blow()}>Blow</button></div>
  {#if last}
    <div id="toll">
      <b>Year {fmt(last.year)}, {last.gust} m/s{odds(last.gust) && ` (${odds(last.gust).replace(/^[MR]/, (c) => c.toLowerCase())})`}: {fmt(last.did["basal area felled %"], 1)}% of basal area fell</b>
      <small>They show red in the Forest view for a minute. Share of trees that fell, by height:</small>
      {#each rows as r (r.above)}<span>{r.name}</span><i><u style:width="{r.part}%"></u></i><span class="n num">{r.part > 0 && r.part < 1 ? "under 1" : fmt(r.part)}% of {fmt(r.stood)}</span>{/each}
    </div>
  {/if}
</div>
