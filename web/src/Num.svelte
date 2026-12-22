<script lang="ts">
  // A number typed by hand. What is in the box stays as typed until the box is left, and then shows the value in use.
  import type { HTMLInputAttributes } from "svelte/elements";
  let { value, set, ...rest }: { value: number | null; set: (v: number | null) => void } & Omit<HTMLInputAttributes, "value"> = $props();
  let box: HTMLInputElement;
  const show = () => (box.value = value === null ? "" : String(value));
  $effect(() => { void value; if (document.activeElement !== box) show(); });
</script>

<input class="txt" type="number" bind:this={box} {...rest} onblur={show}
  oninput={() => set(box.value.trim() === "" || !Number.isFinite(+box.value) ? null : +box.value)}>
