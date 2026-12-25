<script lang="ts">
  // What an animal is and does: every rule that moves it, in words, with the numbers it runs on and where they came from.
  import { app } from "./app.svelte";
  import Curve from "./Curve.svelte";
  import type { Chart, Knob } from "./Curve.svelte";
  import Icon from "./Icon.svelte";
  import { nav } from "./nav.svelte";
  import Figure from "./Figure.svelte";
  import type { Box } from "./Figure.svelte";
  import { ask } from "./server";
  import { FINE, herd } from "./stag";
  import { untrack } from "svelte";
  import { cap, date } from "./util";
  import Who from "./Who.svelte";

  type Value = number | boolean | number[] | number[][] | Record<string, number>;
  type From = { name: string; note: string; kind: string; read: string; cite: string[] };
  type Num = From & { value: Value; what: string; unit: string; rows: string[] | null; range: string };
  type Rule = { title: string; text: string; math: string; note: string; fault: string; numbers: Num[]; inner: { value: number; what: string }[]; from: From[] };
  type Told = {
    name: string; latin: string; line: string; switches: string; boxes: (Box & { to: string })[]; parts: { key: string; title: string; off: string; said: string; rules: Rule[] }[]; never: string[]; off: { title: string; text: string }[];
    tests: { when: string; text: string; rows: [string, string, string][]; after: string }; kinds: Record<string, number>; settings: { body: string; browsing: string; held: number | null; floor: string };
    sources: Record<string, { authors: string; year: string; title: string; link: string }>;
  };
  let { who }: { who: string } = $props();
  const pic = herd();

  const KINDS: Record<string, [string, string]> = {
    measured: ["#1f5a4c", "worked out from data by wights itself"], published: ["#2d6f97", "as the source has it"], adapted: ["#7a93a0", "changed from a source"],
    fitted: ["#c98a2b", "moved until the herds came out like a record"], assumed: ["#b0134f", "nobody has measured it, or no source was noted"],
  };
  const READ: Record<string, string> = { source: "", secondhand: ", as another quotes it", unread: ", abstract only" }, MARK: Record<string, string> = { hit: "Close", near: "Low", miss: "Off" };
  let deer = $state<Record<string, number>>({}), curves = $state.raw<{ knobs: Knob[]; charts: Chart[] } | null>(null), busy = false, again = false;
  const knobs = $derived(curves?.knobs ?? []), HELD = ["kg", "fat", "day", "crowd"]; // the rest are set on their own chart
  /** One request at a time, and the last thing asked for always answered. */
  async function draw() {
    if (busy) { again = true; return; }
    busy = true;
    try { do { again = false; curves = await ask("/curves", { settings: here ?? {}, deer }); } while (again); } catch (e) { trouble = (e as Error).message; } finally { busy = false; }
  }
  function turn(key: string, v: number) { deer[key] = v; draw(); }
  $effect(() => { void here; untrack(draw); });
  let p = $state.raw<Told | null>(null), trouble = $state(""), all = $state(false), at = $state(""), page: HTMLElement;
  const here = $derived(!nav.home && app.W ? app.W.settings : null), count = $derived(p ? Object.values(p.kinds).reduce((a, b) => a + b, 0) : 0);
  $effect(() => { ask<Told>("/profile", { name: who, settings: here ?? {} }).then((r) => (p = r)).catch((e) => (trouble = e.message)); });
  $effect(() => { page.focus({ preventScroll: true }); });

  const num = (v: number) => (Math.abs(v) >= 1e4 ? v.toLocaleString("en-GB") : v !== 0 && Math.abs(v) < 1e-3 ? v.toExponential(1).replace("e-", " × 10^−") : (+v.toPrecision(4)).toLocaleString("en-GB", { maximumFractionDigits: 6 }));
  const power = (t: string) => t.split("^−"); // ten to a power, for the small ones
  const flat = (v: Value) => (typeof v === "boolean" ? (v ? "yes" : "no") : typeof v === "number" ? num(v) : "");
  const link = (l: string) => (l.startsWith("10.") ? `https://doi.org/${l}` : /^https?:/.test(l) ? l : "");
  const by = (k: string) => { const s = p!.sources[k], names = s.authors.split(";").map((a) => a.split(",")[0].trim()); return `${names[0]}${names.length > 2 ? " and others" : names[1] ? ` and ${names[1]}` : ""}${s.year ? " " + s.year : ""}`; };
  const tally = (r: Rule) => Object.keys(KINDS).map((k) => [k, r.numbers.filter((n) => n.kind === k).length] as const).filter(([, n]) => n);
  function go(key: string) { document.getElementById("p-" + key)!.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" }); }
  function seen() { const top = page.getBoundingClientRect().top + 120; at = [...page.querySelectorAll<HTMLElement>("section[id]")].filter((s) => s.getBoundingClientRect().top <= top).at(-1)?.id.slice(2) ?? ""; }
</script>

{#snippet kind(k: string)}<span class="kd" title={cap(KINDS[k][1])}><i style:background={KINDS[k][0]}></i>{cap(k)}</span>{/snippet}
{#snippet cites(f: From)}{#each f.cite as c, i (c)}{let s = $derived(p!.sources[c])}{i ? "; " : ""}{#if link(s.link)}<a href={link(s.link)} target="_blank" rel="noreferrer" title={s.title}>{by(c)}</a>{:else}<span title={s.title}>{by(c)}</span>{/if}{/each}{f.cite.length ? READ[f.read] ?? "" : ""}{/snippet}
{#snippet small(v: number)}{let [a, b] = $derived(power(num(v)))}{a}{#if b}<sup>−{b}</sup>{/if}{/snippet}

<svelte:window onkeydown={(e) => { if (e.key === "Escape" && !document.querySelector("dialog[open]")) nav.shut(); }} />
<main id="beast" bind:this={page} tabindex="-1" onscroll={seen} aria-label="How red deer work">
  <header>
    <Icon name="deer" /><h1>{p?.name ?? "Red deer"}</h1><em>{p?.latin ?? ""}</em><Who {who} />
    <span>{here ? `As they are in ${here.name || "this world"}` : "As a new world has them"}</span>
    <label><input type="checkbox" bind:checked={all} /> Show all numbers</label>
    <button class="b sm" onclick={() => nav.shut()}>Close <kbd>Esc</kbd></button>
  </header>
  {#if p}<Figure {pic} boxes={p.boxes} go={(k) => go(p!.boxes.find((b) => b.key === k)!.to)} scale={["To scale: a stag, a hind and her calf, and a young birch", `Each cell is ${(100 / FINE).toFixed(1)} cm`]} note="Ours was set from many of these facts, so a match proves nothing." label="A stag, a hind and her calf beside a young birch and a stream" />{/if}
  {#if knobs.length}
    <div class="try"><b>Try a deer</b>
      {#each knobs.filter((k) => HELD.includes(k.key)) as k (k.key)}{let v = $derived(deer[k.key] ?? k.value)}
        <label>{k.name}<input type="range" min={k.min} max={k.max} step={k.step} value={v} oninput={(e) => turn(k.key, +e.currentTarget.value)}><output>{k.key === "day" ? date(v) : `${v}${k.unit ? ` ${k.unit}` : ""}`}</output></label>
      {/each}
    </div>
  {/if}
  {#if p}
    <div class="body">
      <nav aria-label="On this page">
        {#each p.parts as s (s.key)}<button class={{ quiet: s.off }} aria-current={at === s.key} onclick={() => go(s.key)}>{s.title}{#if s.off}<small>off</small>{/if}</button>{/each}
        <button aria-current={at === "never"} onclick={() => go("never")}>What it never does</button>
        <button aria-current={at === "tests"} onclick={() => go("tests")}>Against real deer</button>
      </nav>
      <div class="told">
        <p class="lead">{p.line}</p>{#if p.switches}<p class="sub">{p.switches}</p>{/if}
        <figure>
          <div class="mix">{#each Object.entries(p.kinds) as [k, n] (k)}{#if n}<i style:flex={n} style:background={KINDS[k][0]} title="{n} {k}"></i>{/if}{/each}</div>
          <figcaption><b>{count} numbers.</b>{#each Object.entries(p.kinds) as [k, n] (k)}{#if n}<span title={cap(KINDS[k][1])}><i style:background={KINDS[k][0]}></i>{n} {k}</span>{/if}{/each}</figcaption>
        </figure>
        {#each p.parts as s (s.key)}
          <section id="p-{s.key}" class={{ quiet: s.off }}>
            <h2>{s.title}</h2>
            {#if s.off}<p class="flag">{s.off}</p>{/if}{#if s.said}<p class="sub">{s.said}</p>{/if}
            {#each s.rules as r (r.title)}
              <article id="p-{r.title}">
                <div class="say"><h3>{r.title}</h3><p>{r.text}</p>{#if r.note}<p>{r.note}</p>{/if}{#if r.fault}<p class="flag"><b>Known fault.</b> {r.fault}</p>{/if}</div>
                <div class="show">
                  {#if r.math}<pre>{r.math}</pre>{/if}
                  {#each curves?.charts.filter((c) => c.rule === r.title) ?? [] as c (c.rule)}<Curve {c} knob={knobs.find((k) => k.key === c.over)!} at={deer[c.over] ?? knobs.find((k) => k.key === c.over)!.value} set={(v) => turn(c.over, v)} />{/each}
                </div>
                {#if r.numbers.length || r.inner.length || r.from.length}
                  <details open={all}>
                    <summary>{#if r.numbers.length}{r.numbers.length} number{r.numbers.length > 1 ? "s" : ""}{#each tally(r) as [k, n] (k)}<span class="kd"><i style:background={KINDS[k][0]}></i>{n} {k}</span>{/each}{:else}Where it comes from{/if}</summary>
                    {#if r.numbers.length}
                      <table><thead><tr><th>Name</th><th>What</th><th>Value</th><th>Likely range</th><th>From</th></tr></thead><tbody>
                        {#each r.numbers as n (n.name)}
                          <tr><td><code>{n.name}</code></td><td>{cap(n.what)}{#if n.note}<small>{cap(n.note)}</small>{/if}</td>
                            <td class="n">{#if typeof n.value === "number"}{@render small(n.value)}{:else}{flat(n.value)}{/if}{#if typeof n.value !== "object" && n.unit}<small>{n.unit}</small>{/if}</td>
                            <td>{n.range}</td><td>{@render kind(n.kind)}<small>{@render cites(n)}</small></td></tr>
                          {#if typeof n.value === "object"}
                            <tr class="many"><td></td><td colspan="4">
                              {#if !Array.isArray(n.value)}<div class="row">{#each Object.entries(n.value) as [k, v] (k)}<span>{k} <b>{num(v)}</b></span>{/each}</div>
                              {:else}{#each (Array.isArray(n.value[0]) ? n.value : [n.value]) as number[][] as row, i (i)}<div class="row">{#if n.rows}<em>{n.rows[i]}</em>{/if}{#each row as v, j (j)}<span><b>{num(v)}</b></span>{/each}</div>{/each}{/if}
                              {#if n.unit}<small>{n.unit}</small>{/if}
                            </td></tr>
                          {/if}
                        {/each}
                      </tbody></table>
                    {/if}
                    {#if r.inner.length}<p class="inner"><b>Written into the rule:</b> {r.inner.map((x) => `${num(x.value)}, ${x.what}`).join("; ")}.</p>{/if}
                    {#each r.from as f (f.name)}<p class="inner"><b>The rule itself</b> ({f.name}): {@render kind(f.kind)} {@render cites(f)}{f.cite.length && f.note ? ". " : ""}{cap(f.note)}</p>{/each}
                  </details>
                {/if}
              </article>
            {/each}
          </section>
        {/each}
        <section id="p-never">
          <h2>What it never does</h2>
          <p>Nothing in the code makes a deer do any of these.</p>
          <ul>{#each p.never as t (t)}<li>{t}</li>{/each}</ul>
          <h3>Written, but not used here</h3>
          <dl>{#each p.off as o (o.title)}<dt>{o.title}</dt><dd>{o.text}</dd>{/each}</dl>
        </section>
        <section id="p-tests">
          <h2>Against real deer</h2>
          <p>{p.tests.text} As of {p.tests.when}.</p>
          <table class="tests"><tbody>{#each p.tests.rows as [what, came, mark] (what)}<tr><td><b>{what}</b></td><td>{came}</td><td class={mark}>{MARK[mark]}</td></tr>{/each}</tbody></table>
          <p>{p.tests.after}</p>
        </section>
      </div>
    </div>
  {:else}<p class="none">{trouble || "Reading the deer's rules…"}</p>{/if}
</main>
