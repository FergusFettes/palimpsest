<script lang="ts">
  // From one profile to another.
  let { who }: { who: string } = $props();
  const ALL = [["deer", "Red deer"], ["oak", "Oak"]];
</script>

<div class="who" role="group" aria-label="Profiles">{#each ALL as [k, name] (k)}<button aria-current={k === who} onclick={() => k !== who && location.replace("#who=" + k)}>{name}</button>{/each}</div>
