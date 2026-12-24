import { mount } from "svelte";
import Shell from "./Shell.svelte";
import { app } from "./app.svelte";
import { nav } from "./nav.svelte";
import "./style.css";

mount(Shell, { target: document.body });

// For the browser console and scripted checks.
Object.assign(window, { palimpsest: app, nav });
