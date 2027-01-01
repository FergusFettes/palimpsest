<script lang="ts" module>
  import type { Pin } from "./picker.js";
  export type Tree = { name: string; colour: string; also?: string[]; note?: string };
  export type Found = Pin & { alt?: string; kind?: string; area?: string };
</script>

<script lang="ts">
  import { app } from "./app.svelte";
  import { ask } from "./server";
  import { cap } from "./util";

  let { found = () => {}, first = true, trees = [], places = true }: { found?: (r: Found) => void; first?: boolean /* take the keys at once */; trees?: Tree[] /* to pick out on the map */; places?: boolean } = $props();
  let text = $state(""), hits = $state.raw<Found[] | null>(null), at = $state(0), open = $state(false), slow = $state(false), typed = 0, asked = 0;

  const woods = $derived.by(() => {
    const t = text.trim().toLowerCase();
    return t.length < 2 ? [] : trees.filter((k) => [k.name, ...(k.also ?? [])].some((n) => n.toLowerCase().split(/\s+/).some((w, i, x) => x.slice(i).join(" ").startsWith(t))));
  });
  const count = $derived(woods.length + (places ? (hits?.length ?? 0) : 0));
  function choose(k: Tree) { open = false; text = ""; input.blur(); if (app.lit !== k.name.toLowerCase()) app.light(k.name.toLowerCase()); }

  function type() {
    clearTimeout(typed);
    asked++; hits = null; at = 0;
    const t = text.trim();
    if (t.length < 2) { open = false; return; }
    open = woods.length > 0 || !places;
    if (places) typed = setTimeout(async () => {
      const k = ++asked, wait = setTimeout(() => { if (k === asked) slow = open = true; }, 700);
      try {
        const r = await ask<{ places: Found[] }>("/find", { text: t });
        if (k === asked) { hits = r.places; open = true; }
      } catch (e) { app.say((e as Error).message); } finally { clearTimeout(wait); if (k === asked) slow = false; }
    }, 160);
  }
  let input: HTMLInputElement;
  function go(r: Found) { open = false; text = r.n; if (!first) input.blur(); found(r); }
  function keys(e: KeyboardEvent) {
    const n = count, down = e.key === "ArrowDown";
    if (e.key === "Escape" && (open || !first)) { e.preventDefault(); if (!open) input.blur(); open = false; }
    else if (e.key === "Enter") { e.preventDefault(); if (open && woods[at]) choose(woods[at]); else if (open && hits?.[at - woods.length]) go(hits[at - woods.length]); }
    else if (down || e.key === "ArrowUp") { e.preventDefault(); if (n) at = (at + (down ? 1 : n - 1)) % n; }
  }
</script>

<div class="find">
  <!-- svelte-ignore a11y_autofocus -->
  <input class="txt" type="search" placeholder={!places ? "Find a tree on the map" : trees.length ? "Search a place or a tree" : "Search, like Glen Affric or NH 22 24"} autocomplete="off" spellcheck="false" autofocus={first} aria-label={!places ? "Find a tree on the map" : trees.length ? "Find a place in Britain, or a tree" : "Find a place in Britain"} bind:this={input} bind:value={text} oninput={type} onkeydown={keys}>
  {#if open}
    <div class="found">
      {#each woods as k, i (k.name)}<button type="button" class={{ on: i === at }} onclick={() => choose(k)}><span><i style:background={k.colour}></i><b>{cap(k.name)}</b>{k.also?.[0] ? ` (${k.also[0]})` : ""}</span><small>{k.note ?? "tree"}</small></button>{/each}
      {#if !places}{#if !woods.length}<p>No tree by that name here.</p>{/if}
      {:else if !hits}{#if slow}<p>Reading the names of Britain. The first search takes about 15 seconds.</p>{/if}
      {:else}{#each hits as r, i (i)}<button type="button" class={{ on: i + woods.length === at }} onclick={() => go(r)}><span><b>{r.n}</b>{r.alt ? ` (${r.alt})` : ""}</span><small>{[r.kind, r.area].filter(Boolean).join(", ")}</small></button>{:else}{#if !woods.length}<p>Nothing by that name in Britain.</p>{/if}{/each}{/if}
    </div>
  {/if}
</div>
