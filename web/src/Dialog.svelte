<script lang="ts">
  import type { Snippet } from "svelte";
  let { open = $bindable(), title, id, children }: { open: boolean; title: string; id: string; children: Snippet } = $props();
  let box: HTMLDialogElement;
  $effect(() => { if (open && !box.open) box.showModal(); else if (!open && box.open) box.close(); });
</script>

<dialog {id} bind:this={box} onclose={() => { open = false; document.getElementById("top")!.focus({ preventScroll: true }); }}>
  <header><h2>{title}</h2><button class="b sm" data-close onclick={() => (open = false)}>Close</button></header>
  {@render children()}
</dialog>
