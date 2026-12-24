import { mount } from "svelte";
import Page from "./Page.svelte";
import Past from "./Past.svelte";
import { app } from "./app.svelte";
import "./style.css";

const past = () => location.hash.startsWith("#past");
const first = past();
mount(first ? Past : Page, { target: document.body });
addEventListener("hashchange", () => past() !== first && location.reload());

// For the browser console and scripted checks.
Object.assign(window, { palimpsest: app });
