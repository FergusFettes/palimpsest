<script lang="ts">
  // One deer: where it went on one day of the month before the season on show, what it weighed, and what the day cost it.
  import { app } from "./app.svelte";
  import { herder as h } from "./herder.svelte";
  import { nav } from "./nav.svelte";
  import type { Tried } from "./types";
  import { fmt, MONTH } from "./util";

  const LONG = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31], KIND = ["Hind", "Stag", "Calf"];
  const DIED: Record<string, string> = { accident: "by chance or in its first winter", newborn: "soon after birth", hunger: "of hunger", left: "left the map for good", drowned: "drowned" };
  const BAD: Record<string, string> = { "water refused": "would not cross the water", "over the water from its mother": "over the water from its mother" };
  const date = (day: number) => { let d = day % 365, m = 0; while (d >= LONG[m]) d -= LONG[m++]; return `${d + 1} ${MONTH[m]}`; };
  const c = $derived(h.chosen!), t = $derived(h.told), day = $derived(h.day), W = $derived(app.W!);
  const km = (a: number, b: number) => (Math.hypot((a % W.nx) - (b % W.nx), Math.floor(a / W.nx) - Math.floor(b / W.nx)) * W.cell_m) / 1000;
  const away = (k: number) => (k ? `${fmt(k, k < 10 ? 1 : 0)} km` : "here");
  const signed = (v: number | null, d = 1) => (v === null ? "" : `${v < -0.05 ? "−" : ""}${fmt(Math.abs(v), d)}`);
  const age = $derived(t?.born === undefined ? 0 : Math.floor((t.day! - t.born) / 365));
  const seasons = $derived(h.seasons());

  const PARTS: [keyof Tried, string][] = [["food", "better food"], ["cold", "better shelter"], ["walk", "a shorter walk"], ["luck", "luck"]];
  /** What set the winner most apart from another place. */
  function over(rows: Tried[], won: number) {
    const best = rows.find((r) => r.cell === won && r.why === "weighed"), others = rows.filter((r) => r.cell !== won && r.why === "weighed").sort((a, b) => b.score! - a.score!);
    if (!best || !others.length) return "";
    const next = others[0], [k, word] = PARTS.map((p): [number, string] => [(best[p[0]] as number) - (next[p[0]] as number), p[1]]).sort((a, b) => b[0] - a[0])[0];
    return k > 0 ? `, ahead of the next best mostly by ${word}` : "";
  }
  const said = $derived.by(() => {
    if (!day) return "";
    if (day.how === "went with its mother") return "It went with its mother, and chose nothing itself.";
    if (day.how === "away on a trip") return `It was away on a trip, ${away(km(day.start, day.first))} from where it woke. The scores below are what it would have gone by; none of them decided.`;
    const one = `${day.first === day.start ? "It stayed where it woke" : `It went ${away(km(day.start, day.first))}`}${over(day.first_choice, day.first)}.`;
    return `${one} ${day.how === "topped up at a second" ? `Then it topped up ${away(km(day.first, day.second))} on.` : "It stayed there all day."}`;
  });
  const books = $derived(!day ? [] : ([["Eaten", day.eaten], ["Milk drunk", day.milk], ["Staying alive", -day.upkeep], ["Cold", -day.cold], ["Walking", -day.walk], ["Carrying a calf", -day.womb], ["Giving milk", -day.suckling], [day.lost > 0 ? "Lost in laying down fat" : "Its own fat goes further than food", -day.lost]] as [string, number][]).filter((b) => Math.abs(b[1]) >= 0.05));
</script>

{#snippet places(rows: Tried[], from: number, won: number)}
  <table class="tried"><thead><tr><th></th><th>Away</th><th>Food</th><th>Cold</th><th>Walk</th><th>Luck</th><th>Score</th></tr></thead><tbody>
    {#each rows.filter((r) => r.why !== "the first place itself") as r, i (i)}
      <tr class={{ on: r.cell === won && r.why === "weighed", off: r.score === null }}><td><b>{h.letters.get(r.cell) ?? "–"}</b></td><td class="n">{r.why === "off the map" ? "" : away(km(from, r.cell))}</td>
        {#if r.score === null || r.why !== "weighed"}<td colspan="5">{BAD[r.why] ?? r.why}</td>{:else}<td class="n">{signed(r.food)}</td><td class="n">{signed(r.cold)}</td><td class="n">{signed(r.walk)}</td><td class="n">{signed(r.luck)}</td><td class="n"><b>{signed(r.score)}</b></td>{/if}</tr>
    {/each}
  </tbody></table>
{/snippet}

<section id="stand" class="p one" aria-label="One deer">
  <header>
    <h3>{KIND[c.kind]}{age ? `, ${age} year${age === 1 ? "" : "s"} old` : ""}</h3>
    <button class="tab" title="Back to the whole map (Esc)" onclick={() => h.drop()}>Whole map</button>
  </header>
  {#if app.playing}<p>Time is running. Pause to see its days.</p>
  {:else if !h.here}<p>{t?.ended ? (t.ended.cause === "left" ? `It left the map for good on ${date(t.ended.day)}, ${app.tell(Math.floor(t.ended.day / 365))}.` : `It died on ${date(t.ended.day)}, ${app.tell(Math.floor(t.ended.day / 365))}: ${DIED[t.ended.cause]}.`) : h.asking ? "Looking…" : "It is not alive in this season."}</p>
  {:else}
    {#if seasons.length > 1}<div class="when">{#each seasons as s, i (i)}<button class="b sm" aria-pressed={h.shot === i} onclick={() => h.season(i)}>{s}</button>{/each}</div>{/if}
    {#if t?.none}<p>{t.none === "too long ago" ? "Its days this long ago are no longer kept. Look at a later year." : t.none === "recorded" ? "Days are not kept in a saved run. Open it as a live world to ask." : t.none === "not known" ? "Not known: this month could not be lived over exactly." : "Its days are kept from the first season that runs after a world opens or deer are let go. Let time run on a little."}</p>
    {:else if !t}<p>Looking…</p>
    {:else}
      <div class="day"><button class="b sm" aria-label="A day back" disabled={h.at <= 0} onclick={() => h.at--}>‹</button><input type="range" min="0" max={t.days!.length - 1} aria-label="Day" bind:value={h.at}><button class="b sm" aria-label="A day on" disabled={h.at >= t.days!.length - 1} onclick={() => h.at++}>›</button><b>{date(t.day! + h.at)}</b></div>
      {#if !day}<p>It was not born yet, or not here yet.</p>{:else}
        <p>{said}</p>
        {#if day.first_choice.length}
          <h4>Where to go</h4>{@render places(day.first_choice, day.start, day.how === "away on a trip" ? -1 : day.first)}
          {#if day.second_choice.length}<h4>Where to top up</h4>{@render places(day.second_choice, day.first, day.how === "topped up at a second" ? day.second : day.how === "away on a trip" ? -1 : day.first)}{/if}
          <small>MJ a day, as the deer expects them. A is where it woke. The highest score wins.</small>
        {/if}
        <h4>What the day came to</h4>
        <table class="tried"><tbody>{#each books as [what, v] (what)}<tr><td>{what}</td><td class="n">{signed(v)}</td></tr>{/each}<tr class="on"><td><b>{day.body < 0 ? "Off its body" : "Onto its body"}</b></td><td class="n"><b>{signed(day.body)}</b></td></tr></tbody></table>
        <small>MJ. It weighs {fmt(day.kg)} kg, {fmt(100 * day.fat_share)} % of it fat.</small>
      {/if}
    {/if}
  {/if}
  <button class="link" onclick={() => nav.tell("deer")}>How deer work</button>
</section>
