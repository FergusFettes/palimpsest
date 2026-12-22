import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import { defineConfig, type Plugin } from "vite";

/** Leaves a hash of the source beside the built page, so a test can tell when it was not built again. */
const mark: Plugin = {
  name: "source-hash",
  generateBundle() {
    const h = createHash("sha256");
    for (const f of ["index.html", "package-lock.json", ...readdirSync("src").sort().map((f) => `src/${f}`)]) h.update(f + "\0").update(readFileSync(f)).update("\0");
    this.emitFile({ type: "asset", fileName: "source.txt", source: h.digest("hex") + "\n" });
  },
};

// The built page is kept in git, so running palimpsest needs no Node.
export default defineConfig({
  plugins: [svelte(), mark],
  build: {
    outDir: "../src/palimpsest/page", emptyOutDir: true, modulePreload: false,
    rollupOptions: { output: { entryFileNames: "app.js", assetFileNames: "style[extname]" } },
  },
});
