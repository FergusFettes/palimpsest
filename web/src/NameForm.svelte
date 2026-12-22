<script lang="ts">
  let { button, placeholder, done }: { button: string; placeholder: string; done: (name: string) => void } = $props();
  let name = $state("");
</script>

<form class="name" onsubmit={(e) => { e.preventDefault(); done(name); }}>
  <!-- svelte-ignore a11y_autofocus -->
  <input class="txt" {placeholder} pattern="[a-z0-9][a-z0-9\-]*" required autofocus aria-label="Name: small letters, digits and dashes" bind:value={name}><button class="b go">{button}</button>
</form>
