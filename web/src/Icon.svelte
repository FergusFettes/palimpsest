<script lang="ts" module>
  const PATHS: Record<string, string> = {
    tree: '<path d="M12 21v-7M12 3c4 0 6 3 5.500 5.500C20 9.500 20 15 15 15H9c-5 0-5-5.500-2.500-6.500C6 6 8 3 12 3z"/>',
    folk: '<circle cx="9" cy="8" r="3.500"/><path d="M2.500 20c0-4 3-6 6.500-6s6.500 2 6.500 6M16 5a3.500 3.500 0 010 6.500M18 14.500c2.200.8 3.500 2.700 3.500 5.500"/>',
    play: '<path d="M7 4.500v15l12-7.500z"/>',
    pause: '<path d="M7 5h3v14H7zM14 5h3v14h-3z"/>',
    dial: '<path d="M10 4.500a2 2 0 014 0v9a4 4 0 11-4 0zM12 9v8"/>',
    save: '<path d="M12 4v11M7.500 11L12 15.500 16.500 11M4 20h16"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.500M12 7.500v.1"/>',
    full: '<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/>',
    globe: '<path d="M3 6.500l6-2.500 6 2.500 6-2.500v13.500L15 20l-6-2.500L3 20zM9 4v13.500M15 6.500V20"/>',
    look: '<circle cx="10.500" cy="10.500" r="6.500"/><path d="M15.500 15.500L21 21"/>',
    clear: '<path d="M5 20L15 8M12 4c4 0 7 3 8 7l-5 1.500L10.500 8z"/>',
    plant: '<path d="M12 21v-9M12 13C12 8 9 6 4 6c0 5 3 7 8 7zM12 11c0-4 2.500-6.500 8-6.500 0 4.500-3 6.500-8 6.500z"/>',
    paint: '<path d="M20 3.500c-5 2.500-9 6.500-10.500 9.500l2 2C14.500 13.500 18.500 9 20 3.500zM8.500 14c-2.500 0-3.500 1.500-3.500 3.500 0 1.200-.8 2-2 2.500 3.500 1.500 8 .5 8-3.500z"/>',
    seed: '<path d="M12 21v-9M12 12L5.500 6M12 12V4M12 12l6.500-6M3.500 5.500h.1M12 2.500h.1M20.500 5.500h.1M8 3.500h.1M16 3.500h.1"/>',
  };
</script>

<script lang="ts">
  let { name }: { name: string } = $props();
</script>

<svg class="i" viewBox="0 0 24 24" aria-hidden="true">{@html PATHS[name] ?? ""}</svg>
