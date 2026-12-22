<script lang="ts">
  let { values }: { values: number[] } = $props();
  const points = $derived.by(() => { const m = Math.max(1, ...values); return values.length < 2 ? "" : values.map((v, j) => `${1 + (j * 62) / (values.length - 1)},${15.5 - (14 * v) / m}`).join(" "); });
</script>

<svg class="spark" viewBox="0 0 64 17" aria-hidden="true"><polyline {points} /></svg>
