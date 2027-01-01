<script lang="ts">
  // One kind of tree, or the wolf: a drawing with a box for each part, then real ones and ours side by side, with every number ours runs on.
  import { app } from "./app.svelte";
  import Figure from "./Figure.svelte";
  import type { Box } from "./Figure.svelte";
  import { PER, tree } from "./figure";
  import Icon from "./Icon.svelte";
  import { nav } from "./nav.svelte";
  import Plot from "./Plot.svelte";
  import type { Plotted } from "./Plot.svelte";
  import { ask } from "./server";
  import { cap } from "./util";
  import Who from "./Who.svelte";
  import { pack } from "./wolf";

  type Num = { name: string; value: number; what: string; unit: string; kind: string; who: string; note: string };
  type Part = Box & { life: string; text: string; note: string; math: string; faults: string; numbers: Num[]; charts: Plotted[] };
  type Told = { name: string; latin: string; many: string; line: string; old: boolean | "single"; parts: Part[]; never: string[]; off: { title: string; text: string }[]; tests: { title?: string; heads?: string[]; text: string; rows: string[][]; after: string }; kinds: Record<string, number>; icon?: string; where?: string; flag?: string; label?: string; scale?: [string, string]; note?: string };
  let { who }: { who: string } = $props();
  const KINDS: Record<string, [string, string, string]> = {
    counted: ["#1f5a4c", "Counted", "someone measured it, in the field or in a trial"], model: ["#7a93a0", "Another model's", "taken over from another forest model"],
    worked: ["#5c9a6d", "Worked out", "from counts, stretched past what was counted"], judged: ["#c98a2b", "Judged", "an expert's opinion or a class on a scale"], guessed: ["#b0134f", "Guessed", "no source at all"],
    published: ["#2d6f97", "Published", "as the source has it"], adapted: ["#7a93a0", "Adapted", "changed from a source, most often from elk in America"], assumed: ["#b0134f", "Assumed", "nobody has measured it, or no source was noted"],
  };
  const MARK: Record<string, string> = { hit: "Close", near: "Within twofold", miss: "Far off" }, HEADS = ["What", "Ours", "Real", "From"];
  let p = $state.raw<Told | null>(null), trouble = $state(""), all = $state(false), at = $state(""), page: HTMLElement;
  const here = $derived(!nav.home && app.W ? app.W.settings : null), pic = $derived(who === "wolf" ? pack() : tree(who)), count = $derived(p ? Object.values(p.kinds).reduce((a, b) => a + b, 0) : 0);
  $effect(() => { ask<Told>("/profile", { name: who, settings: here ?? {} }).then((r) => (p = r)).catch((e) => (trouble = e.message)); });
  $effect(() => { page.focus({ preventScroll: true }); });
  const num = (v: number) => (+v.toPrecision(4)).toLocaleString("en-GB", { maximumFractionDigits: 6 });
  function go(key: string) { document.getElementById("p-" + key)!.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" }); }
  function seen() { const top = page.getBoundingClientRect().top + 120; at = [...page.querySelectorAll<HTMLElement>("section[id]")].filter((s) => s.getBoundingClientRect().top <= top).at(-1)?.id.slice(2) ?? ""; }
</script>

<svelte:window onkeydown={(e) => { if (e.key === "Escape" && !document.querySelector("dialog[open]")) nav.shut(); }} />
<main id="beast" bind:this={page} tabindex="-1" onscroll={seen} aria-label="How {who} works">
  <header>
    <Icon name={who === "wolf" ? "wolf" : "tree"} /><h1>{p?.name ?? cap(who)}</h1><em>{p?.latin ?? ""}</em><Who {who} />
    <span>{p?.where ? p.where : here ? `As in ${here.name || "this world"}` : "As a new world has it"}</span>
    <label><input type="checkbox" bind:checked={all} /> Show all numbers</label>
    <button class="b sm" onclick={() => nav.shut()}>Close <kbd>Esc</kbd></button>
  </header>
  {#if p}
    <Figure {pic} boxes={p.parts} {go} scale={p.scale ?? [`To scale: a hind and a young ${who} on the right`, `Each cell is ${100 / PER} cm`]} label={p.label ?? `A whole ${who}, from its crown to its roots`} note={p.note ?? `Ours is the ${who} of ${here ? "the world you have open" : "a new world made here"}. The recorded runs of Britain can use other settings.`} />
    <div class="body">
      <nav aria-label="On this page">
        {#each p.parts as s (s.key)}<button aria-current={at === s.key} onclick={() => go(s.key)}>{s.title}</button>{/each}
        <button aria-current={at === "never"} onclick={() => go("never")}>What it never does</button>
        <button aria-current={at === "tests"} onclick={() => go("tests")}>{p.tests.title ?? `Against real ${p.many}`}</button>
      </nav>
      <div class="told">
        <p class="lead">{p.line}</p>
        {#if p.flag}<p class="flag">{p.flag}</p>{/if}
        {#if p.old === "single"}<p class="flag">This world runs weald's box preset, whose young trees enter, grow and die by other rules. What is told here is the ordinary choice.</p>{:else if p.old}<p class="flag">This world runs weald's older growth rules. Its heights and shade follow other sums than those told here.</p>{/if}
        <figure>
          <div class="mix">{#each Object.entries(p.kinds) as [k, n] (k)}{#if n}<i style:flex={n} style:background={KINDS[k][0]} title="{n} {KINDS[k][1].toLowerCase()}"></i>{/if}{/each}</div>
          <figcaption><b>{count} numbers make ours.</b>{#each Object.entries(p.kinds) as [k, n] (k)}{#if n}<span title={cap(KINDS[k][2])}><i style:background={KINDS[k][0]}></i>{n} {KINDS[k][1].toLowerCase()}</span>{/if}{/each}</figcaption>
        </figure>
        {#each p.parts as s (s.key)}
          <section id="p-{s.key}">
            <h2>{s.title}</h2>
            <article>
              <div class="say"><h4>Real {p.many}</h4><p>{s.life}</p><h4>Ours</h4><p>{s.text}</p>{#if s.note}<p>{s.note}</p>{/if}{#if s.fault}<p class="flag"><b>Known fault.</b> {s.fault}{#if s.faults}{" "}{s.faults}{/if}</p>{/if}</div>
              <div class="show">{#each s.charts as c (c.title)}<Plot {c} one={who} />{/each}{#if s.math}<pre>{s.math}</pre>{/if}</div>
              {#if s.numbers.length}
                <details open={all}>
                  <summary>{s.numbers.length} number{s.numbers.length > 1 ? "s" : ""}{#each Object.keys(KINDS) as k (k)}{let n = $derived(s.numbers.filter((x) => x.kind === k).length)}{#if n}<span class="kd"><i style:background={KINDS[k][0]}></i>{n} {KINDS[k][1].toLowerCase()}</span>{/if}{/each}</summary>
                  <table><thead><tr><th>Name</th><th>What</th><th>Value</th><th>From</th></tr></thead><tbody>
                    {#each s.numbers as n (n.name)}<tr><td><code>{n.name}</code></td><td>{cap(n.what)}</td><td class="n">{num(n.value)}{#if n.unit}<small>{n.unit}</small>{/if}</td><td><span class="kd" title={cap(KINDS[n.kind][2])}><i style:background={KINDS[n.kind][0]}></i>{KINDS[n.kind][1]}</span><small>{n.who}{n.who && n.note ? ", " : ""}{n.note}</small></td></tr>{/each}
                  </tbody></table>
                </details>
              {/if}
            </article>
          </section>
        {/each}
        <section id="p-never">
          <h2>What it never does</h2>
          <p>Real {p.many} do these. Ours does not.</p>
          <ul>{#each p.never as t (t)}<li>{t}</li>{/each}</ul>
          {#if p.off.length}<h3>Written, but not used here</h3>
          <dl>{#each p.off as o (o.title)}<dt>{o.title}</dt><dd>{o.text}</dd>{/each}</dl>{/if}
        </section>
        <section id="p-tests">
          <h2>{p.tests.title ?? `Against real ${p.many}`}</h2>
          <p>{p.tests.text}</p>
          <table class="tests"><thead><tr>{#each p.tests.heads ?? HEADS as t (t)}<th>{t}</th>{/each}<th></th></tr></thead><tbody>{#if p.tests.heads}{#each p.tests.rows as [what, told, came, mark] (what)}<tr><td><b>{what}</b></td><td>{told}</td><td>{came}</td><td class={mark}>{mark === "miss" ? "Missed" : ""}</td></tr>{/each}
            {:else}{#each p.tests.rows as [what, ours, real, unit, from, mark] (what)}<tr><td><b>{what}</b></td><td>{ours} {unit}</td><td>{real} {unit}</td><td>{from}</td><td class={mark}>{MARK[mark]}</td></tr>{/each}{/if}</tbody></table>
          <p>{p.tests.after}</p>
        </section>
      </div>
    </div>
  {:else}<p class="none">{trouble || `Reading the ${who}'s rules…`}</p>{/if}
</main>
