<script lang="ts" module>
  import type { Pin } from "./picker.js";
  export type Found = Pin & { alt?: string; kind?: string; area?: string };
</script>

<script lang="ts">
  import { app } from "./app.svelte";
  import { ask } from "./server";

  let { found, first = true }: { found: (r: Found) => void; first?: boolean /* take the keys at once */ } = $props();
  let text = $state(""), hits = $state.raw<Found[] | null>(null), at = $state(0), open = $state(false), typed = 0, asked = 0;

  function type() {
    clearTimeout(typed);
    const t = text.trim();
    if (t.length < 2) { open = false; return; }
    typed = setTimeout(async () => {
      const k = ++asked, slow = setTimeout(() => { if (k === asked) { hits = null; open = true; } }, 700);
      try {
        const r = await ask<{ places: Found[] }>("/find", { text: t });
        if (k === asked) { hits = r.places; at = 0; open = true; }
      } catch (e) { app.say((e as Error).message); } finally { clearTimeout(slow); }
    }, 160);
  }
  let input: HTMLInputElement;
  function go(r: Found) { open = false; text = r.n; if (!first) input.blur(); found(r); }
  function keys(e: KeyboardEvent) {
    const n = hits?.length ?? 0, down = e.key === "ArrowDown";
    if (e.key === "Escape" && (open || !first)) { e.preventDefault(); if (!open) input.blur(); open = false; }
    else if (e.key === "Enter") { e.preventDefault(); if (open && hits?.[at]) go(hits[at]); }
    else if (down || e.key === "ArrowUp") { e.preventDefault(); if (n) at = (at + (down ? 1 : n - 1)) % n; }
  }
</script>

<div class="find">
  <!-- svelte-ignore a11y_autofocus -->
  <input class="txt" type="search" placeholder="Search, like Glen Affric or NH 22 24" autocomplete="off" spellcheck="false" autofocus={first} aria-label="Find a place in Britain" bind:this={input} bind:value={text} oninput={type} onkeydown={keys}>
  {#if open}
    <div class="found">
      {#if !hits}<p>Reading the names of Britain. The first search takes about 15 seconds.</p>
      {:else}{#each hits as r, i (i)}<button type="button" class={{ on: i === at }} onclick={() => go(r)}><span><b>{r.n}</b>{r.alt ? ` (${r.alt})` : ""}</span><small>{[r.kind, r.area].filter(Boolean).join(", ")}</small></button>{:else}<p>Nothing by that name in Britain.</p>{/each}{/if}
    </div>
  {/if}
</div>
