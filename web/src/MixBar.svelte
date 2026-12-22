<script lang="ts">
  import { colour } from "./cells";
  let { parts }: { parts: [string, number][] } = $props();
</script>

<div class="mixbar" aria-hidden="true">{#each parts.filter((p) => p[1] > 0) as [name, share], i (i)}<i style:background={colour(name)} style:flex={share}></i>{/each}</div>
