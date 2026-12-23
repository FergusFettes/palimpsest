// Starting a new world.
import { app } from "./app.svelte";
import { ask } from "./server";

export type Wanted = { world?: string; size?: number; model?: string; precision?: string; water?: string; weather?: string; seed: number; box?: number[]; name?: string; from?: string };

/** This world again from year 0. The old one stays open, one step back in the browser. */
export function again() {
  app.setPlay(false);
  app.during("Going back to year 0", async () => {
    const { id } = await ask<{ id: string }>(app.at("again"));
    app.open(id);
    app.serial(() => app.say("Back at year 0. The browser's Back button returns to the world you left."));
  });
}

export function fresh(o: Wanted, then: "play" | "paint") {
  const cut = o.world === "place" && o.size! < 1000;
  app.waiting = cut
    ? { title: `Cutting the ground of ${o.name}`, text: "Terrain, rivers, rock and climate, from files on this machine. 10 to 40 seconds the first time, quick after that." }
    : { title: "Building the world", text: "The first years take a few seconds." };
  app.setPlay(false);
  app.serial(async () => app.open((await ask<{ id: string }>("/new", o)).id, then));
}
