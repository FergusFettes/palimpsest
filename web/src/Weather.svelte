<script lang="ts">
  // The last years one by one: how much stood, and what the weather was. Its own scale for each row.
  import { app } from "./app.svelte";
  import type { Felt } from "./types";
  import { fmt } from "./util";

  type Row = { name: string; unit: string; digits: number; tip: string; of: (m: (typeof app.years)[number]) => number | undefined };
  const felt = (k: keyof Felt) => (m: { felt?: Felt }) => m.felt?.[k];
  const ALL: Row[] = [
    { name: "Tree cover", unit: "%", digits: 0, tip: "Share of the ground under crowns", of: (m) => m.cover },
    { name: "Whole year", unit: "°C", digits: 1, tip: "Mean temperature of the year", of: felt("warm") },
    { name: "Summer", unit: "°C", digits: 1, tip: "Mean of June to August", of: felt("summer") },
    { name: "Winter", unit: "°C", digits: 1, tip: "Mean of January, February and December", of: felt("winter") },
    { name: "Summer rain", unit: "mm", digits: 0, tip: "June to August together", of: felt("rain") },
    { name: "Thirst met", unit: "%", digits: 0, tip: "Of the water the trees could have used while growing, what they got. A low year is a drought", of: felt("drink") },
  ];
  ALL.push({ name: "Deer", unit: "", digits: 0, tip: "How many at the end of the year", of: felt("deer") }, { name: "Deer born", unit: "", digits: 0, tip: "In the year", of: felt("born") },
    { name: "Deer died", unit: "", digits: 0, tip: "In the year, of anything", of: felt("died") }, { name: "Wolves", unit: "", digits: 0, tip: "How many at the end of the year, pups too", of: felt("wolves") }, { name: "Killed by wolves", unit: "", digits: 0, tip: "Deer, in the year", of: felt("killed") }, { name: "Leanest fat", unit: "%", digits: 1, tip: "Mean fat of the herd in its leanest month, share of live weight. Low means hunger", of: felt("fat") });
  const WIDE = 150, HIGH = 17, LOSS = 3; // points of cover lost in a year that are marked

  let at = $state<number | null>(null);
  const years = $derived(app.years), step = $derived(WIDE / Math.max(1, years.length - 1));
  const here = $derived(Math.max(0, years.findLastIndex((m) => m.y <= app.year)));
  const i = $derived(at === null ? here : Math.min(years.length - 1, Math.max(0, Math.round(at * (years.length - 1)))));
  const rows = $derived(ALL.map((r) => {
    const v = years.map(r.of), has = v.filter((x) => x !== undefined), lo = Math.min(...has), span = Math.max(...has) - lo || 1;
    const y = (x: number) => HIGH - 1.5 - ((HIGH - 3) * (x - lo)) / span;
    let pen = "M";
    const path = v.map((x, j) => { if (x === undefined) { pen = "M"; return ""; } const s = `${pen}${(j * step).toFixed(1)} ${y(x).toFixed(1)}`; pen = "L"; return s; }).join("");
    return { ...r, v, path, y, n: has.length };
  }).filter((r) => r.n > 1));
  const falls = $derived(years.flatMap((m, j) => (j && years[j - 1].cover - m.cover > LOSS ? [j] : [])));
  const over = (e: MouseEvent) => { const b = (e.currentTarget as HTMLElement).querySelector("svg")!.getBoundingClientRect(); at = (e.clientX - b.left) / b.width; };
</script>

{#if rows.length}
  <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
  <div id="weather" role="group" title="Click a year to see the map as it was then" aria-label="The last years, one by one" onmousemove={over} onmouseleave={() => (at = null)} onclick={() => { if (at !== null) app.goto(years[i].y); }}>
    <small class="cap">{at === null ? (app.year < years.at(-1)!.y ? app.tell(app.year) : `Last ${fmt(years.length)} years`) : app.tell(years[i].y)}{#if falls.length}<em>Red: cover fell sharply</em>{/if}</small>
    {#each rows as r (r.name)}
      <span title={r.tip}>{r.name}</span>
      <svg viewBox="0 0 {WIDE} {HIGH}" preserveAspectRatio="none" aria-hidden="true">
        {#each falls as j (j)}<line class="fall" x1={j * step} x2={j * step} y1="0" y2={HIGH} />{/each}
        <path d={r.path} />
        {#if at !== null || app.year < years.at(-1)!.y}<line class="now" x1={i * step} x2={i * step} y1="0" y2={HIGH} />{/if}
      </svg>
      <b class="num">{r.v[i] === undefined ? "–" : `${fmt(r.v[i], r.digits)} ${r.unit}`}</b>
    {/each}
  </div>
{/if}
