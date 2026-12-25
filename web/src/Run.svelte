<script lang="ts">
  // One finished run of the country: what it began with, where its seed came from, and what it was told.
  import Icon from "./Icon.svelte";
  import Letting from "./Letting.svelte";
  import type { Seed } from "./Letting.svelte";
  import { nav } from "./nav.svelte";
  import { ask } from "./server";
  import { fmt, words } from "./util";

  type Item = { title: string; text: string; guess: boolean; wrong: boolean };
  type Told = { title: string; running: boolean; first: number; last: number; pictures: number; years_bp: number[]; cell_m: number; cells: number; nx: number; ny: number; cell: number[]; faults: string[]; credit: string; made: boolean;
    weald: string | null; wold: string | null; began: string | null; took_s: number | null; draw: number; start: number; end: number; every: number; stands: number; single: boolean; kinds: number | null;
    begins: Item[]; spread: Item[]; seed: Seed | null; ground: Item[]; trees: Item[]; without: string[]; settings: { key: string; what: string; value: string; trees: boolean }[] };
  let { name }: { name: string } = $props();
  let p = $state.raw<Told | null>(null), list = $state.raw<{ name: string; title: string }[]>([]), trouble = $state(""), at = $state("start"), page: HTMLElement;
  $effect(() => {
    const read = () => ask<Told>("/run-told", { name }).then((r) => { p = r; trouble = ""; if (!r.running) clearInterval(again); }).catch((e) => { if (!p) trouble = e.message; });
    const again = setInterval(read, 30_000); // a run still going gains pictures
    read();
    ask<{ histories: { name: string; title: string }[] }>("/menu").then((m) => (list = m.histories)).catch(() => {});
    page.focus({ preventScroll: true });
    return () => clearInterval(again);
  });
  const span = (s: number) => (s < 5400 ? `${Math.round(s / 60)} minutes` : `${fmt(s / 3600, 1)} hours`);
  const km = $derived(p ? p.cell_m / 1000 : 1);
  const facts = $derived.by((): [string, string][] => {
    if (!p) return [];
    const size: [string, string] = [`${fmt(p.cells)} squares`, p.made && p.every > 1 ? `one worked in each ${km} by ${km} km, 1 in ${p.every ** 2}` : `of ${km} km`];
    if (!p.made) return [[`${words(p.first)} to ${words(p.last)}`, "what its pictures cover"], size, [`${p.pictures}`, "pictures"]];
    return [[`${fmt(p.start - p.end)} years`, `${words(p.start)} to ${words(p.end)}`], size, [p.single ? "Single trees" : "Size classes", p.stands > 1 ? `${p.stands} stands to each kind of ground` : "one stand to each kind of ground"], ...(p.kinds ? [[`${p.kinds} trees`, "kinds that may come in"] as [string, string]] : []),
      ["One run", `chance draws from number ${p.draw}`], ...(p.took_s ? [[span(p.took_s), "on a rented graphics card"] as [string, string]] : [])];
  });
  const parts = $derived(p ? ([["start", "At the start"], ...(p.seed ? [["seed", "Where the seed comes from"]] : []), ...(p.made ? [["ground", "Ground and weather"], ["trees", "How trees live"], ["without", "Not in it"]] : []), ["faults", "Known faults"], ...(p.made ? [["settings", "Every setting"]] : [])] as [string, string][]).slice(p.made ? 0 : 1) : []);
  function go(key: string) { document.getElementById("p-" + key)!.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" }); }
  function seen() { const top = page.getBoundingClientRect().top + 120, end = page.scrollTop + page.clientHeight > page.scrollHeight - 4; const all = [...page.querySelectorAll<HTMLElement>("section[id]")]; at = (end ? all.at(-1) : all.filter((s) => s.getBoundingClientRect().top <= top).at(-1))?.id.slice(2) ?? parts[0]?.[0] ?? ""; }
</script>

{#snippet items(rows: Item[])}<div class="facts">{#each rows as r (r.title)}<div class={{ wrong: r.wrong }}><h3>{r.title}{#if r.wrong}<em>went wrong in this run</em>{:else if r.guess}<em title="No count, or only a weak one, stands behind part of this">partly a guess</em>{/if}</h3><p>{r.text}</p></div>{/each}</div>{/snippet}

<svelte:window onkeydown={(e) => { if (e.key === "Escape" && !document.querySelector("dialog[open]")) nav.shut(); }} />
<main id="beast" class="ran" bind:this={page} tabindex="-1" onscroll={seen} aria-label="How this run was made">
  <header>
    <Icon name="globe" /><h1>About this run</h1>
    <select aria-label="Run" value={name} onchange={(e) => location.replace("#run=" + e.currentTarget.value)}>{#each list.length ? list : [{ name, title: p?.title ?? name }] as x (x.name)}<option value={x.name}>{x.title}</option>{/each}</select>
    <span></span>
    <button class="b sm" onclick={() => nav.shut()}>Close <kbd>Esc</kbd></button>
  </header>
  {#if p}
    <div class="body">
      <nav aria-label="On this page">{#each parts as [k, t] (k)}<button aria-current={at === k} onclick={() => go(k)}>{t}</button>{/each}</nav>
      <div class="told">
        <h2 class="ttl">{p.title.replace(", still running", "")}</h2>
        {#if p.running}<p class="going"><b>Still running.</b> It has reached {words(p.last)}. This page keeps up with it.</p>{/if}
        <dl class="tiles">{#each facts as [v, what] (what)}<div><dt>{v}</dt><dd>{what}</dd></div>{/each}</dl>
        {#if p.made}
          <section id="p-start"><h2>At the start, {words(p.start)}</h2>{@render items(p.begins)}</section>
          {#if p.seed}<section id="p-seed"><h2>Where the seed comes from</h2>{@render items(p.spread)}<Letting s={p.seed} years={p.years_bp} nx={p.nx} ny={p.ny} cell={p.cell} /></section>{/if}
          <section id="p-ground"><h2>Ground and weather</h2>{@render items(p.ground)}</section>
          <section id="p-trees"><h2>How trees live</h2>{@render items(p.trees)}</section>
          <section id="p-without"><h2>Not in it</h2><ul>{#each p.without as t (t)}<li>{t}</li>{/each}</ul></section>
        {:else}<p class="flag">The settings of this run were not kept with it, so this page has only what its file says.</p>{/if}
        <section id="p-faults"><h2>Known faults</h2><ul>{#each p.faults as t (t)}<li>{t}</li>{/each}</ul></section>
        {#if p.made}
          <section id="p-settings"><h2>Every setting</h2>
            <p>Made with weald {p.weald ?? "(version not kept)"} for the trees and wold {p.wold ?? "(version not kept)"} for ground and water{p.began ? `, begun ${p.began}` : ""}. Anything not listed was left as those versions have it.</p>
            <details><summary>{p.settings.length} settings</summary>
              <table><thead><tr><th>What</th><th>Value</th><th>Name</th></tr></thead><tbody>{#each p.settings as r (r.key + r.trees)}<tr><td>{r.what}</td><td class="v">{r.value}</td><td><code>{r.key}</code></td></tr>{/each}</tbody></table>
            </details>
          </section>
        {/if}
        <p class="sub">{p.credit}</p>
      </div>
    </div>
  {:else}<p class="none">{trouble || "Reading how this run was made…"}</p>{/if}
</main>
